# -*- coding: utf-8 -*-
"""Native PM_FWX_01 wall comparison. AEDT IronPython 2.7 and Python 3."""
from __future__ import print_function
import io
import math
import os
import re
import runpy
import tempfile
import traceback
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TW, AP = "PM_Wall_TOmega", "PM_Wall_APhi"
DESIGNS = (TW, AP)
TYPES = {TW: "AC Magnetic", AP: "AC Magnetic APhi"}
SOLIDS = ("P1", "S1", "PCB", "CORE_BOT", "CORE_TOP", "Region")
# Winding, matrix name, +X inward face, -X outward face, peak A.
# Preserve the existing T-Omega R2 polarity, including the P1 reversal.
DRIVES = (("P1", "pri", "P1_OUT", "P1_IN", 0),
          ("S1", "sec", "S1_IN", "S1_OUT", 1))


def load(name):
    path = os.path.join(HERE, name + ".py")
    if not os.path.isfile(path):
        path = os.path.join(HERE, "..", "aphi_2026", name + ".py")
    return runpy.run_path(path)


GEOM = load("_r2_geometry")


def simple(s):
    s = (u"%s" % s).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z0-9]", "", s.replace(u"\u03c9", "omega"))


def names(project):
    return set(v.split(";")[-1] for v in (project.GetTopDesignList() or []))


def editor(d, label):
    expected = ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega")
    if label == AP:
        expected = ("acmagneticaphi", "eddycurrentaphi", "acmagneticaphiformulation",
                    "eddycurrentaphiformulation")
    if (d is None or d.GetDesignType() != "Maxwell 3D" or
            d.GetName().split(";")[-1] != label or simple(d.GetSolutionType()) not in expected):
        raise ValueError("Expected Maxwell 3D " + TYPES[label] + " in " + label)
    ed = d.SetActiveEditor("3D Modeler")
    if str(ed.GetModelUnits()).lower() != "mm" or ed.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Use Global coordinates and mm in " + label)
    if set(ed.GetObjectsInGroup("Solids") or []) != set(SOLIDS) or list(ed.GetObjectsInGroup("Sheets") or []):
        raise ValueError("Expected the original six native solids and no sheets in "+label)
    return ed


def walls(ed):
    result = {}
    for pin, x, y in GEOM["WALL_PINS"]:
        body = pin[:2]
        fid = int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", body,
                  "XPosition:=", x, "YPosition:=", y, "ZPosition:=", GEOM["WALL_Z"]]) or 0)
        if fid <= 0 or fid in result.values() or fid not in set(map(int, ed.GetFaceIDs(body) or [])):
            raise ValueError("Missing, duplicate or incorrect terminal face for " + pin)
        result[pin] = fid
    return result


def geometry(project, log):
    # Copy before assigning any excitations, boundaries, parameters or setups.
    project.InsertDesign("Maxwell 3D", TW, TYPES[TW], "")
    d = project.SetActiveDesign(TW)
    ed = d.SetActiveEditor("3D Modeler")
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    GEOM["boundary_model"](project, ed)
    walls(editor(d, TW))
    project.CopyDesign(TW)
    project.Paste()
    added = names(project) - set([TW])
    if len(added) != 1:
        raise ValueError("Unable to identify a unique geometry copy.")
    pasted = added.pop()
    if pasted != AP:
        project.SetActiveDesign(pasted).RenameDesignInstance(pasted, AP)
    project.SetActiveDesign(AP).SetSolutionType(TYPES[AP])
    shape = None
    for label in DESIGNS:
        d = project.SetActiveDesign(label)
        ed = editor(d, label)
        if (list(d.GetModule("BoundarySetup").GetExcitations() or []) or
                list(d.GetModule("AnalysisSetup").GetSetups() or [])):
            raise ValueError("Expected bare native geometry in "+label)
        counts = [len(list(ed.GetFaceIDs(s) or [])) for s in SOLIDS]
        if shape is not None and counts != shape:
            raise ValueError("Face counts changed on copy or formulation switch.")
        shape = counts
        log("%s   %s   face counts %s   wall IDs %s" %
            (label, d.GetSolutionType(), counts, walls(ed)))


def excite(d, label, ed, log):
    ids = walls(ed)
    b = d.GetModule("BoundarySetup")
    if label == AP:
        # A-Phi's default exterior admits normal flux. Match T-Omega explicitly.
        GEOM["outer_flux"](d, ed, log, ids.values())
    for body, name, signal, ret, amps in DRIVES:
        fi, fo = ids[signal], ids[ret]
        log("%s %s %d A peak 0 deg   inward %s face %d   return %s face %d" %
            (label, body, amps, signal, fi, ret, fo))
        if label == TW:
            b.AssignWindingGroup(["NAME:"+name, "Type:=", "Current", "IsSolid:=", True,
                "Current:=", "%dA" % amps, "Phase:=", "0deg", "Resistance:=", "0ohm",
                "Inductance:=", "0nH", "Voltage:=", "0mV", "ParallelBranchesNum:=", "1"])
            for pin, out in ((signal, False), (ret, True)):
                b.AssignCoilTerminal(["NAME:"+name+pin[2:], "Faces:=", [ids[pin]],
                    "Conductor number:=", "1", "Point out of terminal:=", out])
            b.AddWindingTerminals(name, [name+"_IN", name+"_OUT"])
        else:
            b.AssignVoltage(["NAME:"+name+"_ref", "Faces:=", [fo], "Voltage:=", "0V",
                "Phase:=", "0deg", "VoltageAphiExcitationModel:=", "Single Potential",
                "VoltageAPhi_Point_out_of_terminal:=", False])
            b.AssignCurrent(["NAME:"+name, "Faces:=", [fi], "Current:=", "%dA" % amps,
                "Phase:=", "0deg", "CurrentExcitationModel:=", "Single Potential",
                "Point out of terminal:=", False])
    vec = ["NAME:EddyEffectVector"]
    if label == TW:
        for body in SOLIDS:
            vec.append(["NAME:Data", "Object Name:=", body, "Eddy Effect:=", body in ("P1", "S1"),
                        "Displacement Current:=", False])
    else:
        vec.extend(["Displacement Current:=", False])
    b.SetEddyEffect(["NAME:Eddy Effect Setting", vec])
    try:
        b.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)
    except Exception as exc:
        log("CHECK %s verify core loss disabled. %s" % (label, exc))


def matrix(d, label):
    entry = ["NAME:MatrixEntry"]
    for body, name, signal, ret, amps in DRIVES:
        row = ["NAME:MatrixEntry", "Source:=", name]
        if label == AP:
            row.extend(["NumberOfTurns:=", "1"])
        entry.append(row)
    args = ["NAME:Matrix1"]
    if label == TW:
        args.append(entry)
    else:
        args += [["NAME:RLMatrix", entry, ["NAME:MatrixGroup"],
                  "GroundSources:=", ",".join(row[1]+"_ref" for row in DRIVES)],
                 ["NAME:GCMatrix", ["NAME:MatrixEntry"], ["NAME:MatrixGroup"], "GroundSources:=", ""]]
    d.GetModule("MaxwellParameterSetup").AssignMatrix(args)


def setup(d, label, log):
    # One adaptation policy, no fixture-specific mesh operations.
    args = ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
            "MaximumPasses:=", 15, "MinimumPasses:=", 5, "MinimumConvergedPasses:=", 2,
            "PercentRefinement:=", 30, "PercentError:=", 0.5, "SolveFieldOnly:=", False,
            "SolveMatrixAtLast:=", True, "UseNonLinearIterNum:=", False,
            "NonLinearResidual:=", .0001, "Frequency:=", "500000Hz",
            "HasSweepSetup:=", False, "SaveAllFields:=", True]
    if label == TW:
        # This T-Omega-only setting requests energy-based adaptation.
        args += ["LossAdaptiveCtrl:=", "0"]
        log("T-Omega Loss Adaptive Control requested at 0. Verify if exposed in this build.")
    d.GetModule("AnalysisSetup").InsertSetup(TYPES[label], args)
    try:
        matrix(d, label)
    except Exception as exc:
        log("CHECK %s Matrix1 assignment failed. Create Matrix1 manually before solving. %s" %
            (label, exc))


def numeric(d, group, name, key, target, log):
    try:
        node = d.GetChildObject(group).GetChildObject(name)
        prop = next(p for p in node.GetPropNames() if simple(p) == simple(key))
        value = float(node.GetPropSIValue(prop))
        if math.isnan(value) or math.isinf(value):
            raise ValueError("indeterminate")
    except Exception:
        log("CHECK %s %s %s expected %g SI. No numerical readback." %
            (d.GetName(), name, key, target))
        return
    if abs(value-target) > 1.e-8 * max(1., abs(target)):
        raise ValueError("%s %s %s is %g, expected %g SI" % (d.GetName(), name, key, value, target))


def choice(d, name, prop, allowed, log):
    try:
        node = d.GetChildObject("Excitations").GetChildObject(name)
        key = next(k for k in node.GetPropNames() if simple(k) == simple(prop))
        value = node.GetPropValue(key)
        if value is None or not str(value).strip():
            raise ValueError("unavailable")
    except Exception:
        log("CHECK Verify %s %s on %s." % (name, prop, d.GetName()))
        return
    log("%s %s %s = %s" % (d.GetName(), name, key, value))
    if simple(value) not in allowed:
        raise ValueError("Unexpected %s %s on %s: %s" % (name, prop, d.GetName(), value))


def verify_winding_drive(d, name, log):
    # AssignWindingGroup takes Type:=Current, but the tree's Type can be
    # the object category. GetExcitations already checks that separately.
    try:
        node = d.GetChildObject("Excitations").GetChildObject(name)
        keys = list(node.GetPropNames() or [])
    except Exception:
        keys = []
    confirmed = False
    for key in keys:
        if simple(key) not in ("windingtype", "excitationtype", "type"):
            continue
        try:
            value = node.GetPropValue(key)
        except Exception:
            continue
        if value is None or not str(value).strip():
            continue
        log("%s %s %s = %s" % (d.GetName(), name, key, value))
        mode = simple(value)
        if mode in ("windinggroup", "winding"):
            continue
        if mode not in ("current", "0"):
            raise ValueError("Unexpected %s %s on %s: %s. Expected Current." %
                             (name, key, d.GetName(), value))
        confirmed = True
    if not confirmed:
        log("CHECK Verify %s winding drive is Current under Excitations in %s. "
            "No drive mode readback. Properties %s" % (name, d.GetName(), keys))


def state(b, method, body):
    try:
        value = str(getattr(b, method)(body)).lower().strip()
    except Exception:
        return None
    if value in ("true", "1", "-1"):
        return True
    if value in ("false", "0"):
        return False
    return None


def verify(d, label, log):
    ed = editor(d, label)
    ids = walls(ed)
    b = d.GetModule("BoundarySetup")
    if list(d.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]:
        raise ValueError("Expected only Setup1 in "+label)
    numeric(d, "Analysis", "Setup1", "Frequency", 500000., log)
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    if label == AP:
        flux_faces = [int(i) for i in ed.GetFaceIDs("Region")]
        GEOM["check_faces"](b, "PM_OuterFlux", flux_faces, log)
        if set(kinds) != set(["pri", "sec", "pri_ref", "sec_ref"]):
            raise ValueError("Unexpected A-Phi wall excitations: %s" % raw)
    else:
        expected = set(["pri", "sec", "pri_IN", "pri_OUT", "sec_IN", "sec_OUT"])
        if not set(["pri", "sec"]).issubset(kinds) or set(kinds) - expected:
            raise ValueError("Unexpected T-Omega winding assignments: %s" % raw)
    for body, name, signal, ret, amps in DRIVES:
        numeric(d, "Excitations", name, "Current", amps, log)
        numeric(d, "Excitations", name, "Phase", 0., log)
        if label == AP:
            if "current" not in simple(kinds[name]) or "voltage" not in simple(kinds[name+"_ref"]):
                raise ValueError("Use the original current and voltage reference on "+body)
            numeric(d, "Excitations", name+"_ref", "Voltage", 0., log)
            for tag, pin in ((name, signal), (name+"_ref", ret)):
                GEOM["check_faces"](b, tag, [ids[pin]], log)
                choice(d, tag, "Excitation Model", ("singlepotential", "0"), log)
        else:
            if "winding" not in simple(kinds[name]):
                raise ValueError("Expected a T-Omega winding on "+body)
            verify_winding_drive(d, name, log)
            # AEDT can return the displayed conductor label for IsSolid:=True.
            choice(d, name, "Is Solid", ("solid", "true", "1"), log)
            for pin in (signal, ret):
                tag = name+pin[2:]
                if tag in kinds:
                    GEOM["check_faces"](b, tag, [ids[pin]], log)
                else:
                    log("CHECK Verify %s terminal on %s in Solver View." % (tag, pin))
            eddy = state(b, "GetEddyEffect", body)
            if eddy is False:
                raise ValueError("Eddy effect off on "+body)
            if eddy is None:
                log("CHECK Verify T-Omega eddy effects ON for "+body)
    dc = [state(b, "GetDisplacementCurrent", obj) for obj in SOLIDS]
    if True in dc:
        raise ValueError("Displacement current enabled in "+label+" on "+str(
            [obj for obj, flag in zip(SOLIDS, dc) if flag]))
    if None in dc:
        log("CHECK %s verify displacement OFF in Set Eddy Effects. Incomplete readback." % label)
    try:
        params = list(d.GetChildObject("Parameters").GetChildNames() or [])
    except Exception:
        params = []
    if "Matrix1" not in params:
        log("CHECK %s verify or assign Matrix1 before solving. See README." % label)
    return ed


def build(desktop, folder, log):
    p = desktop.NewProject()
    path = os.path.join(folder, "FWX_Wall_"+uuid.uuid4().hex[:8]+".aedt")
    p.SaveAs(path, False)
    log("New project "+path)
    geometry(p, log)
    p.Save()
    for label in DESIGNS:
        d = p.SetActiveDesign(label)
        ed = editor(d, label)
        excite(d, label, ed, log)
        setup(d, label, log)
        p.Save()
    for label in DESIGNS:
        d = p.SetActiveDesign(label)
        verify(d, label, log)
        if int(d.ValidateDesign()) != 1:
            for item in desktop.GetMessages(p.GetName(), label, 2) or []:
                log(u"%s" % item)
            raise RuntimeError("Validation failed in "+label+". See Message Manager.")
        log("Validated "+label)
    p.SetActiveDesign(TW)
    p.Save()
    log("Check both Matrix1 definitions, conductor settings and wall arrows per README.")
    log("No solve started. Analyze Setup1 in each design, save, then run 16_compare_native_pair.py.")


def metrics_order():
    for symbol, units in (("R", "mOhm"), ("L", "uH")):
        for ij in ("11", "12", "21", "22"):
            yield symbol+ij+"_"+units
    for scope in ("PCB", "Leads", "Whole"):
        for obj in ("P1", "S1", "total"):
            yield scope+"_"+obj+"_mW"
    yield "SolidLoss_mW"
    yield "LastPassChange_pct"
    for pin, x, y in GEOM["WALL_PINS"]:
        for component in ("real", "imag"):
            yield pin+"_"+component+"_A"


def report(folder, results, issues):
    lines = ["PM_FWX_01   Native Maxwell 3D   Setup1 LastAdaptive   500 kHz",
             "P1 0 A   S1 1 A peak   0 deg   copper at 100 C   displacement OFF",
             "Matrix includes leads. Heat is from the secondary-only drive.",
             "Delta % = 100*(A-Phi / T-Omega - 1). Inspect convergence separately.",
             "Lead current is positive downward. S1_IN +1 A, S1_OUT -1 A, P1 both 0 A.", "",
             "%-22s%15s%15s%13s" % ("Quantity", "T-Omega", "A-Phi", "Delta %")]
    path = os.path.join(folder, "comparison.txt")
    with io.open(os.path.join(folder, "comparison.csv"), "w", encoding="utf-8") as f:
        f.write(u"quantity,T_Omega,A_Phi,A_Phi_minus_T_Omega,delta_pct_of_T_Omega\n")
        for key in metrics_order():
            a, b = [results.get(label, {}).get(key) for label in DESIGNS]
            delta = None if None in (a,b) else b-a
            pct = None
            if delta is not None and a and not key.endswith(("_pct", "_A")):
                pct = 100.*delta/a
            f.write(u"%s,%s\n" % (key, ",".join("" if x is None else "%.12g" % x
                                                     for x in (a, b, delta, pct))))
            lines.append("%-22s%15s%15s%13s" % (key, "n/a" if a is None else "%.7g" % a,
                         "n/a" if b is None else "%.7g" % b, "-" if pct is None else "%+.3f" % pct))
    lines += ["", "Review the two convergence histories and the setup checks in run_log.txt."]
    lines += issues
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(u"\n".join(lines)+u"\n")
    return path


def compare(desktop, folder, log):
    p = desktop.GetActiveProject()
    if not p or not set(DESIGNS).issubset(names(p)):
        raise ValueError("Activate the paired project created by script 15.")
    original = p.GetActiveDesign()
    before = original.GetName().split(";")[-1] if original else TW
    reader = load("_measure")
    results, issues = {}, []
    try:
        for label in DESIGNS:
            sub = os.path.join(folder, label)
            os.makedirs(sub)
            def note(msg):
                log(label+" "+msg)
                if msg.startswith("CHECK"):
                    issues.append(label+" "+msg)
            try:
                d = p.SetActiveDesign(label)
                ed = verify(d, label, note)
                try:
                    d.ExportConvergence("Setup1", "", os.path.join(sub, "Setup1.conv"))
                except Exception as exc:
                    note("CHECK Keep a screenshot of convergence. "+str(exc))
                values, warnings = reader["measure"](d, ed, sub, note)
                results[label] = values
                try:
                    cuts, errors = reader["currents"](d, ed, DRIVES, note)
                    values.update(cuts)
                    for error in errors:
                        note("CHECK "+error)
                except Exception as exc:
                    note("CHECK Lead current check unavailable. "+str(exc))
                for warning in warnings:
                    line = label+" CHECK "+warning
                    if line not in issues:
                        issues.append(line)
            except Exception as exc:
                note("CHECK Extraction incomplete. "+str(exc))
                log(traceback.format_exc())
    finally:
        p.SetActiveDesign(before)
    path = report(folder, results, issues)
    missing = [label for label in DESIGNS if not any(
        k.endswith(("_mW", "_mOhm", "_uH")) for k in results.get(label, {}))]
    if missing:
        raise RuntimeError("No usable data for "+", ".join(missing)+". Inspect "+path)
    return path, bool(issues)


def run(desktop, action):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    folder = tempfile.mkdtemp(prefix=action+"_native_", dir=root)
    logfile = os.path.join(folder, "run_log.txt")
    warnings = []
    def log(msg):
        with io.open(logfile, "a", encoding="utf-8") as stream:
            stream.write(u"%s\n" % msg)
        if msg.startswith("CHECK"):
            warnings.append(msg)
    try:
        version = str(desktop.GetVersion())
        log("Native Maxwell 3D PM_FWX_01   "+version)
        log("Target 500 kHz, 100 C, displacement OFF, S1 1 A peak, P1 0 A.")
        log("Setup1 targets 5 to 15 passes, at least 2 converged passes, 30% refinement, "
            "0.5% energy error and matrix extraction at the last pass.")
        year = re.search(r"20[0-9][0-9]", version)
        if year and int(year.group(0)) < 2026:
            raise ValueError("Use AEDT 2026 R1 for this comparison.")
        if action == "build":
            build(desktop, folder, log)
            message = "Pair built. Check settings before Analyze. See "+logfile
            warn = bool(warnings)
        elif action == "compare":
            path, warn = compare(desktop, folder, log)
            message = "Native comparison "+path
        else:
            raise ValueError("Unknown action.")
        desktop.AddMessage("", "", 1 if warn else 0, message)
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "Native "+action+" incomplete. See "+logfile)
        raise
    return folder
