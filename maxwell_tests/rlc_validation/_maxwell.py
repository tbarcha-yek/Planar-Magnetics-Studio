# -*- coding: utf-8 -*-
"""PM_FWX_01 paired open-secondary tests. Native AEDT IronPython 2.7."""
from __future__ import print_function
import io
import math
import os
import re
import runpy
import uuid
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
GEOM = runpy.run_path(os.path.join(HERE, "_geometry.py"))
CUTS = runpy.run_path(os.path.join(HERE, "_cuts.py"))
PATHS = runpy.run_path(os.path.join(HERE, "00_show_Maxwell_paths.py"))
SOLN = "Setup1 : LastAdaptive"
NAMES = {"pair": ("PM_WALL_OFF", "PM_WALL_ON"), "fine": ("PM_WALL_FINE_OFF", "PM_WALL_FINE_ON"),
         "diagnostic": ("PM_TW_OFF", "PM_TW_PCB"), "sweep": ("PM_WALL_SWEEP",)}
EPS = 8.8541878128e-12
SIGMA = 44130128.1
WANTED = ("P1", "S1", "PCB", "CORE_BOT", "CORE_TOP", "Region")


def _release(tag):
    m = re.search(r"(?:20)?(\d\d)\s*(?:[.\-]|[rR])\s*([12])\b", tag)
    return (2000+int(m.group(1)), int(m.group(2))) if m else None


def _solver(raw):
    value = (u"%s" % raw).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z]", "", value)


def _is_aphi(d):
    return (d.GetDesignType() == "Maxwell 3D" and _solver(d.GetSolutionType()) in
            ("eddycurrentaphi", "eddycurrentaphiformulation",
             "acmagneticaphi", "acmagneticaphiformulation"))


def _blank(d):
    ed = d.SetActiveEditor("3D Modeler")
    return (not any(list(ed.GetObjectsInGroup(g) or []) for g in ("Solids", "Sheets", "Lines"))
            and not list(d.GetModule("BoundarySetup").GetExcitations() or [])
            and not list(d.GetModule("AnalysisSetup").GetSetups() or []))


def template(desktop, note):
    """Only a selected empty, frequency-domain A-Phi design is eligible."""
    try:
        p = desktop.GetActiveProject()
        d = p.GetActiveDesign() if p else None
    except Exception as exc:
        note("No active design available for inspection. "+str(exc))
        return None
    if not d or d.GetDesignType() != "Maxwell 3D":
        note("No active Maxwell 3D design.")
        return None
    note(u"Active Maxwell 3D solution type = %s" % d.GetSolutionType())
    if not _is_aphi(d):
        note("Active design does not report a frequency-domain A-Phi solution type.")
        return None
    if not _blank(d):
        note("Active A-Phi design is populated. It will not be copied.")
        return None
    note("Blank Maxwell 3D A-Phi template available.")
    return p, d.GetName().split(";")[-1]


def _names(p):
    return set(s.split(";")[-1] for s in (p.GetTopDesignList() or []))


def _paste_blank(project, label, note):
    before = _names(project)
    if label in before:
        raise ValueError("A design with the requested name already exists in the new project.")
    project.Paste()
    added = _names(project)-before
    if len(added) != 1:
        raise ValueError("Could not identify a single copied design.")
    name = added.pop()
    d = project.SetActiveDesign(name)
    if not _is_aphi(d) or not _blank(d):
        raise ValueError("Paste did not preserve a blank Maxwell 3D frequency-domain A-Phi design.")
    if name != label:
        d.RenameDesignInstance(name, label)
        d = project.SetActiveDesign(label)
    if d.GetName().split(";")[-1] != label or not _is_aphi(d):
        raise ValueError("Could not verify the copied A-Phi design "+label)
    note(u"Copied %s using native solver %s." % (label,d.GetSolutionType()))


def _insert(project, label, base, formulation, note):
    """Try native insertion first. Verify the solver even if the API reports success."""
    ap = base != formulation
    try:
        project.InsertDesign("Maxwell 3D", label, formulation, "")
    except Exception as exc:
        if not ap:
            raise
        note("Direct insertion failed. "+str(exc))
        if label not in _names(project):
            project.InsertDesign("Maxwell 3D", label, base, "")
    d = project.SetActiveDesign(label)
    if not ap:
        return
    if not _is_aphi(d) and _solver(d.GetSolutionType()) == _solver(base):
        try:
            d.SetSolutionType(formulation)
        except Exception as exc:
            note("SetSolutionType failed. "+str(exc))
    note(u"%s solution readback = %s" % (label, d.GetSolutionType()))
    if not _is_aphi(d):
        raise ValueError("AEDT did not select frequency-domain A-Phi. No test geometry was built. "
            "Open Solution Type in an empty Maxwell 3D design, select Eddy Current or AC Magnetic "
            "with A-Phi and rerun the builder with that design active. If unavailable, check Beta "
            "Options and restart AEDT. Run 00_check_Maxwell.py for the active solver details.")


def _new_project(desktop, labels, base, formulation, note):
    source = template(desktop,note) if base != formulation else None
    if source:
        # Copy before the new project becomes active. Never change the source
        # design or rely on script-visible solver aliases to switch its type.
        source[0].CopyDesign(source[1])
    project = desktop.NewProject()
    for i, label in enumerate(labels):
        if source:
            if i:
                project.CopyDesign(labels[0])
            _paste_blank(project, label, note)
        else:
            _insert(project, label, base, formulation, note)
    return project


def _bool(v):
    if str(v).lower() in ("true", "1", "-1"):
        return True
    if str(v).lower() in ("false", "0"):
        return False
    raise ValueError("No Boolean readback from Maxwell")


def _read_si(design, group, item, prop):
    """Query only advertised properties. The beta exposes a subset of the tree."""
    try:
        folder = design.GetChildObject(group)
        if item not in list(folder.GetChildNames() or []):
            return None
        node = folder.GetChildObject(item)
        if prop not in list(node.GetPropNames() or []):
            return None
        value = float(node.GetPropSIValue(prop))
        if not math.isnan(value) and not math.isinf(value):
            return value
    except Exception:
        pass
    return None


def check_design(d, label, note=None):
    actual = _solver(d.GetSolutionType())
    if d.GetDesignType() != "Maxwell 3D" or not (_is_aphi(d) or actual in ("eddycurrent","acmagnetic")):
        raise ValueError("Expected a Maxwell 3D AC design.")
    if _is_aphi(d) != ("_TW_" not in label):
        raise ValueError("Wrong formulation for " + label + " (" + actual + ").")
    ed = d.SetActiveEditor("3D Modeler")
    if str(ed.GetModelUnits()).lower() != "mm" or ed.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Restore Global coordinates and mm before extraction.")
    if set(ed.GetObjectsInGroup("Solids")) != set(WANTED):
        raise ValueError("Unexpected solids. Use the original PM open-S1 model.")
    sheets = set(ed.GetObjectsInGroup("Sheets") or [])
    b = d.GetModule("BoundarySetup")
    exc = list(b.GetExcitations() or [])
    if "_TW_" in label:
        if sheets != set(["ISECT_P1"]) or "pri" not in exc[::2] or set(exc[::2]) - set(["pri", "priT"]):
            raise ValueError("Expected the T-Omega primary bridge with no S1 excitation.")
    else:
        if sheets:
            raise ValueError("Expected two P1 wall faces with no internal sheets. Rebuild with 01.")
        sources = dict(zip(exc[::2], exc[1::2]))
        if (len(exc) != 4 or "current" not in str(sources.get("pri","")).lower()
                or "voltage" not in str(sources.get("pri_ref","")).lower()):
            raise ValueError("Expected only pri (current) and pri_ref (voltage) on P1. Found "+str(exc))
        # Some releases expose only the body, or no assignment IDs. A known
        # face on the wrong pin or another conductor must never pass silently.
        faces = GEOM["wall_faces"](ed)
        for name, expected in zip(("pri", "pri_ref"), faces):
            try:
                ids = [int(i) for i in (b.GetBoundaryAssignment(name) or [])]
            except Exception:
                ids = []
            if ids == [expected]:
                continue
            if ids:
                try:
                    body = int(ed.GetObjectIDByName("P1"))
                except Exception:
                    body = None
                if ids != [body] or ids[0] in faces:
                    raise ValueError("Unexpected "+name+" assignment. Verify both top faces on P1.")
            if note:
                note("CHECK "+label+" "+name+" face ID unavailable. Verify the P1 lead tops manually.")
    if "Setup1" not in list(d.GetModule("AnalysisSetup").GetSetups() or []):
        raise ValueError("Setup1 is missing in "+label+". Inspect the Analysis tree before solving.")
    expected_values = [("Analysis","Setup1","Frequency",1800000. if label.endswith("SWEEP") else 500000.)]
    if "_TW_" not in label:
        expected_values += [("Excitations","pri","Current",1.), ("Excitations","pri_ref","Voltage",0.)]
    for group, item, prop, target in expected_values:
        value = _read_si(d, group, item, prop)
        if note:
            note("%s %s %s SI readback %s." % (label, item, prop, value if value is not None else "unavailable"))
        if value is not None and abs(value-target) > 1.e-8*max(1.,abs(target)):
            raise ValueError("%s %s in %s reads %g SI. Expected %g." % (item,prop,label,value,target))
    return ed


def _status(boundary, label, note):
    """The legacy APhi API may not expose the domain flag through per-object getters."""
    want = not label.endswith("OFF")
    tw = "_TW_" in label
    state = {}
    for body in WANTED:
        try:
            state[body] = _bool(boundary.GetDisplacementCurrent(body))
        except Exception as exc:
            note("Cannot read " + body + " displacement setting. " + str(exc))
            state[body] = None
    note(label + " displacement readback " + str(sorted(state.items())))
    if tw:
        for body in ("P1", "S1"):
            if not _bool(boundary.GetEddyEffect(body)):
                raise ValueError("Eddy effect is required on " + body)
        for body in WANTED:
            expected = body in ("P1", "S1") or (body == "PCB" and want)
            if state[body] != expected:
                raise ValueError("Unexpected displacement setting for " + body + ". Check Set Eddy Effects.")
    elif any(state[k] != want for k in WANTED):
        opposite = all(state[k] == (not want) for k in WANTED)
        reason = ("All object flags disagree." if opposite else "Object flags are mixed or unavailable.")
        note("CHECK MANUALLY. "+label+". "+reason+" Confirm global Displacement Current is "+
             ("ON" if want else "OFF")+" under Excitations > Set Eddy Effects.")
        return False if opposite else None
    return True


def _region(editor, radius, wall=False):
    # Both primary lead ends must coincide with the outer boundary.
    args = ["NAME:RegionParameters"]
    for axis, center in (("X", 0.), ("Y", 0.), ("Z", 1.02)):
        for sign in ("+", "-"):
            key = sign + axis + "Padding"
            x = center + (radius if sign == "+" else -radius)
            if wall and key == "+ZPadding":
                x = GEOM["WALL_TOP_MM"]
            args += [key+"Type:=", "Absolute Position", key+":=", "%.6fmm" % x]
    editor.CreateRegion(args, ["NAME:Attributes", "Name:=", "Region", "Flags:=", "Wireframe#",
        "Color:=", "(200 200 200)", "Transparency:=", 1, "PartCoordinateSystem:=", "Global",
        "MaterialValue:=", '"vacuum"', "SolveInside:=", True])


def _excite(design, label, newer, note):
    b = design.GetModule("BoundarySetup")
    on = not label.endswith("OFF")
    if "_TW_" in label:
        b.AssignWindingGroup(["NAME:pri", "Type:=", "Current", "IsSolid:=", True,
            "Current:=", "1A", "Phase:=", "0deg", "Resistance:=", "0ohm", "Inductance:=", "0nH",
            "Voltage:=", "0V", "ParallelBranchesNum:=", "1"])
        b.AssignCoilTerminal(["NAME:priT","Objects:=",["ISECT_P1"],"Conductor number:=","1",
                              "Point out of terminal:=",False])
        b.AddWindingTerminals("pri", ["priT"])
        vec = ["NAME:EddyEffectVector"]
        for name in WANTED:
            metal = name in ("P1","S1")
            vec.append(["NAME:Data", "Object Name:=", name, "Eddy Effect:=", metal,
                        "Displacement Current:=", metal or (name == "PCB" and on)])
        b.SetEddyEffect(["NAME:Eddy Effect Setting",vec])
        return
    # Frequency-domain A-Phi in 2024 R2 requires a separate voltage source.
    # Its terminals use the AC conduction syntax. Later releases expose a
    # model selector for these external faces. AssignVoltageAPhi is transient.
    feed, ret = GEOM["wall_faces"](design.SetActiveEditor("3D Modeler"))
    note("%s P1 wall faces IN %d (pri, 1 A peak), OUT %d (pri_ref, 0 V). S1 open." %
         (label, feed, ret))
    voltage = ["NAME:pri_ref", "Faces:=", [ret], "Voltage:=", "0V", "Phase:=", "0deg"]
    current = ["NAME:pri", "Faces:=", [feed], "Current:=", "1A", "Phase:=", "0deg"]
    if newer:
        voltage += ["VoltageAphiExcitationModel:=", "Single Potential",
                    "VoltageAPhi_Point_out_of_terminal:=", False]
        current += ["CurrentExcitationModel:=", "Single Potential"]
    current += ["Point out of terminal:=", False]
    # Preserve the geometry, other terminal and Setup1 if the beta rejects
    # a command. check_design requires both sources before validation/export.
    for command, args, target in (("AssignVoltage", voltage, "P1 OUT, +X, 0 V"),
                                  ("AssignCurrent", current, "P1 IN, -X, 1 A peak")):
        try:
            getattr(b, command)(args)
        except Exception as exc:
            note("CHECK "+label+" "+command+" failed. Inspect "+args[0][5:]+" on "+target+". "+str(exc))
    try:
        b.SetEddyEffect(["NAME:Eddy Effect Setting",
                         ["NAME:EddyEffectVector","Displacement Current:=",on]])
    except Exception as exc:
        note("CHECK MANUALLY. Global displacement setter unavailable in this build. Set " +
             label + " to " + str(on) + " under Excitations > Set Eddy Effects. " + str(exc))


def _setup(d, formulation, mode, sweep):
    fine = mode == "fine"
    f = 1800000 if mode == "sweep" else 500000
    args = ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink","ImportMesh:=",False],
            "MaximumPasses:=", 24 if fine else 16, "MinimumPasses:=", 9 if fine else 5,
            "MinimumConvergedPasses:=", 3 if fine else 2, "PercentRefinement:=", 30,
            "SolveFieldOnly:=", False, "PercentError:=", .1 if fine else .35,
            "Frequency:=", "%dHz" % f, "HasSweepSetup:=", mode == "sweep"]
    if mode == "sweep":
        lo, hi, step = sweep
        if lo <= 0 or hi <= lo or step <= 0 or not 4 <= (hi-lo)/float(step) <= 100:
            raise ValueError("Choose 5 to 101 positive frequency samples.")
        args += [["NAME:SweepRanges", ["NAME:Subrange", "RangeType:=", "LinearStep",
                  "RangeStart:=", "%dHz"%lo, "RangeEnd:=", "%dHz"%hi, "RangeStep:=", "%dHz"%step]]]
    args += ["SaveAllFields:=", True]
    d.GetModule("AnalysisSetup").InsertSetup(formulation, args)


def _validate_setups(desktop, project, labels, note):
    """Validate each saved design even if a sibling fails native path checks."""
    passed = []
    pending = []
    for label in labels:
        d = project.SetActiveDesign(label)
        try:
            check_design(d, label, note)
            confirmed = _status(d.GetModule("BoundarySetup"), label, note)
            if int(d.ValidateDesign()) != 1:
                raise RuntimeError("See Message Manager for the native validation error.")
        except Exception as exc:
            note("INCOMPLETE "+label+" failed validation. "+str(exc))
            try:
                for message in desktop.GetMessages(project.GetName(), label, 2) or []:
                    note(u"%s AEDT error %s" % (label, message))
            except Exception as log_error:
                note("Could not copy Message Manager errors. "+str(log_error))
            if "_TW_" not in label:
                note("CHECK "+label+" for pri (1 A) and pri_ref (0 V) on different P1 lead tops. "
                     "Keep S1 open. See PATH and SOURCE in the run log.")
            continue
        finally:
            PATHS["report"](d, note)
        passed.append(label)
        if not confirmed:
            pending.append(label)
        note(label+" passed design validation.")
    if not passed:
        raise RuntimeError("No setup passed validation. See Message Manager. No solve was started.")
    project.SetActiveDesign(passed[0])
    project.Save()
    if pending:
        note("CHECK before solving. Native validation passed for "+", ".join(passed)+
             ". Verify the global displacement switch manually in "+", ".join(pending)+
             ". Solve only verified designs.")
    elif len(passed) < len(labels):
        note("INCOMPLETE pair. Only "+passed[0]+" passed. Verify its settings and analyze only its "
             "Setup1. Save and run 02_export_Maxwell.py for partial results.")
    else:
        note("READY. Validation passed for "+", ".join(passed)+". Verify displacement and sources, "
             "analyze Setup1 in each listed design, save and run 02_export_Maxwell.py.")


def build(desktop, directory, mode, note, sweep=None, radius=80.):
    """Only build. User can inspect displacement flags before either solve."""
    if float(radius) < 40:
        raise ValueError("Use at least 40 mm half width.")
    tag = str(desktop.GetVersion())
    year = _release(tag)
    newer = bool(year and year >= (2025,2))
    base = "AC Magnetic" if newer else "EddyCurrent"
    ap = mode != "diagnostic"
    if ap and year and year < (2024, 2):
        raise ValueError("Frequency-domain Maxwell 3D A-Phi requires 2024 R2 or later. Found "+tag)
    formulation = ("AC Magnetic APhi" if newer else "EddyCurrentAPhiFormulation") if ap else base
    note("Requested formulation "+formulation)
    project = _new_project(desktop, NAMES[mode], base, formulation, note)
    path = os.path.join(directory, "PM_FWX_01_" + mode + "_" + uuid.uuid4().hex[:8] + ".aedt")
    note("New project " + path)
    # Populate the displacement case first. Keep the export order OFF, ON.
    labels = NAMES[mode][::-1] if mode in ("pair", "fine") else NAMES[mode]
    for i, label in enumerate(labels):
        d = project.SetActiveDesign(label)
        if ap and not _is_aphi(d):
            raise ValueError("The A-Phi solver was not preserved for " + label)
        if i == 0:
            project.SaveAs(path, False)
            GEOM["materials"](project, lossless=ap)
        editor = d.SetActiveEditor("3D Modeler")
        editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
        GEOM["board"](editor)
        GEOM["wall_leads" if ap else "bridge"](editor)
        _region(editor, float(radius), wall=ap)
        note("Assigning the P1 excitation for "+label)
        _excite(d, label, bool(year and year >= (2025,1)), note)
        setup_type = d.GetSolutionType() if ap else formulation
        note(u"Creating Setup1 using %s." % setup_type)
        _setup(d, setup_type, mode, sweep)
        project.Save()
        note(label + " built. Half width %.1f mm. Verify displacement %s before solving." %
             (radius, "OFF" if label.endswith("OFF") else "ON"))
    _validate_setups(desktop, project, labels, note)


def series(report, expr, kind="Fields", ctx=None, solution=SOLN):
    families = ["Freq:=", ["All"]]
    if kind == "Fields":
        families += ["Phase:=", ["0deg"]]
    data = list(report.GetSolutionDataPerVariation(kind, solution, ctx or [], families, [expr]))
    if len(data) != 1:
        raise ValueError("Expected one nominal solution for "+expr)
    result = data[0]
    freq = list(result.GetSweepValues("Freq", True))
    real = list(result.GetRealDataValues(expr, True))
    imag = list(result.GetImagDataValues(expr, True)) if result.IsDataComplex(expr) else [0.]*len(real)
    if not freq or len(freq) != len(real) or len(imag) != len(real):
        raise ValueError("Inconsistent nominal samples for "+expr)
    out = {}
    for f, x, y in zip(freq,real,imag):
        f, z = float(f), complex(float(x),float(y))
        if any(math.isnan(a) or math.isinf(a) for a in (f,z.real,z.imag)) or f <= 0:
            raise ValueError("Nonfinite data for "+expr)
        key = round(f,3)
        if key in out:
            raise ValueError("Duplicate frequency for "+expr)
        out[key] = z
    return out


def _single(values):
    if len(values) != 1 or 500000. not in values:
        raise ValueError("Expected exactly one 500 kHz saved point.")
    return values[500000.]


def integral(d, kind, volume, mask=None):
    """Series of real integrals in SI. B, H, E and J here are peak phasors."""
    calc, rep = d.GetModule("FieldsReporter"), d.GetModule("ReportSetup")
    calc.CalcStack("clear")
    if kind == "OhmicLoss":
        calc.EnterQty(kind)
    else:
        a,b = {"Wm":("B","H"), "E2":("E","E"), "J2":("J","J"), "EJ":("E","J")}[kind]
        calc.EnterQty(a)
        calc.EnterQty(b)
        calc.CalcOp("Conj")
        calc.CalcOp("Dot")
        calc.CalcOp("Real")
    calc.EnterVol(volume)
    if mask:
        calc.CalcOp("Domain")
        calc.EnterVol(mask)
    calc.CalcOp("Integrate")
    name = "PMvh_" + uuid.uuid4().hex[:12]
    calc.AddNamedExpression(name, "Fields")
    try:
        values = series(rep,name)
        # Pure displacement current is in quadrature. Allow sub-pW roundoff
        # in its real power for this 1 A peak test, never a negative loss.
        floor = -2.e-12 if kind == "EJ" else 0.
        if any(z.imag or z.real < floor for z in values.values()):
            raise ValueError("Invalid " + kind + " integral in " + volume)
        scale = {"Wm":.25, "J2":.5/SIGMA, "E2":1., "EJ":.5, "OhmicLoss":1.}[kind]
        return dict((f,max(0.,z.real)*scale) for f,z in values.items())
    finally:
        calc.DeleteNamedExpr(name)


@contextmanager
def _box(editor, bottom, top):
    name = "PMslab_"+uuid.uuid4().hex[:12]
    editor.CreateBox(["NAME:BoxParameters","XPosition:=","-14mm","YPosition:=","-14mm",
        "ZPosition:=","%.6fmm"%bottom,"XSize:=","28mm","YSize:=","28mm",
        "ZSize:=","%.6fmm"%(top-bottom)], ["NAME:Attributes","Name:=",name,"Flags:=","NonModel#",
        "Color:=","(120 100 200)","Transparency:=",.95,"PartCoordinateSystem:=","Global",
        "MaterialValue:=",'"vacuum"',"SolveInside:=",False])
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model")):
            raise RuntimeError("Expected non-model sampling slab.")
        yield name
    finally:
        editor.Delete(["NAME:Selections","Selections:=",name])


def _terminal_series(d, note):
    """Only a terminal voltage is usable. Exclude induced EMF and flux linkage."""
    report = d.GetModule("ReportSetup")
    observed = {}
    for category in report.GetAvailableReportTypes():
        if str(category).lower() == "fields":
            continue
        try:
            if (SOLN not in list(report.GetAvailableSolutions(category) or [])
                    or "Data Table" not in list(report.GetAvailableDisplayTypes(category) or [])):
                continue
        except Exception as exc:
            note("Optional report discovery unavailable for "+str(category)+". "+str(exc))
            continue
        for context in (["Domain:=", "Sweep"], []):
            try:
                groups = report.GetAllCategories(category, "Data Table", SOLN, context)
                for group in groups:
                    if not any(k in str(group).lower() for k in ("current","voltage","terminal","winding")):
                        continue
                    names = list(report.GetAllQuantities(category,"Data Table",SOLN,context,group))
                    note("Available in "+str(group)+" "+str(names))
                    for expr in names:
                        key = str(expr).lower()
                        if key in ("terminalvoltage(pri)","inputvoltage(pri)","terminalcurrent(pri)",
                                   "inputcurrent(pri)","current(pri)") and key not in observed:
                            observed[key] = series(report,expr,category,context)
                if observed:
                    break
            except Exception as exc:
                note("Optional terminal reports unavailable. " + str(exc))
    return observed


def _read_fields(d, label, note):
    # Only this function depends on named field quantities. Recover each series
    # independently. Do not use total input watts as a proxy for copper heat.
    values = {}
    def get(name, kind, body, mask=None):
        try:
            rows = integral(d, kind, body, mask)
            if not label.endswith("SWEEP"):
                _single(rows)
            values[name] = rows
        except Exception as exc:
            note(label + " missing " + name + " (" + kind + "). " + str(exc))
    def copper(name, body, mask=None):
        get(name,"J2",body,mask)
        if name in values and max(values[name].values()) > 0.:
            return
        if "_TW_" in label:
            get(name,"OhmicLoss",body,mask)
        else:
            # 2024 R2 A-Phi exposes E and J. OhmicLoss is not guaranteed.
            note(label+" using peak E for copper loss in "+name+".")
            values.pop(name, None)
            get(name,"E2",body,mask)
            if name in values:
                values[name] = dict((f,.5*SIGMA*q) for f,q in values[name].items())
    get("mag_J","Wm","AllObjects")
    for body in ("P1","S1"):
        copper(body,body)
    on = not label.endswith("OFF")
    if on:
        get("pcb_E2","E2","PCB")
    if "_TW_" not in label:
        if on:
            get("all_E2","E2","AllObjects")
        # The material threshold may exclude the nominal 0.2 S/m. Only
        # in-phase current in the solved field dissipates electrical power.
        for body in ("CORE_TOP","CORE_BOT"):
            get(body+"_W","EJ",body)
    if not label.endswith("SWEEP") and "P1" in values:
        editor = d.SetActiveEditor("3D Modeler")
        fixture_top = GEOM["WALL_TOP_MM"] if label.startswith("PM_WALL_") else 3.45
        for name,lo,hi in (("board",0.,2.04),("fixture",2.04,fixture_top)):
            try:
                with _box(editor,lo,hi) as slab:
                    copper(name,"P1",slab)
            except Exception as exc:
                note("Incomplete P1 partition "+name+". "+str(exc))
    try:
        values.update(_terminal_series(d,note))
    except Exception as exc:
        note("No terminal report available. "+str(exc))
    return values


def _point(values, f, ap, on, confirmed=True):
    """Return SI scalars. Reconstruct impedance by complex power in the closed box."""
    r = dict((k,arr[f]) for k,arr in values.items() if f in arr)
    omega = 2*math.pi*f
    if not on and confirmed:
        r["electric_J"] = r["board_J"] = r["die_W"] = 0.
    elif "pcb_E2" in r:
        r["board_J"] = .25*EPS*3.4*r["pcb_E2"]
        if ap:
            if "all_E2" in r and r["all_E2"] >= .999*r["pcb_E2"]:
                # All other regions have epsilon_r = 1.
                r["electric_J"] = .25*EPS*(r["all_E2"] + 2.4*r["pcb_E2"])
            r["die_W"] = 0.
        else:
            r["electric_J"] = r["board_J"]
            r["die_W"] = 2.*omega*.002*r["board_J"]
    if not ap:
        r["core_W"] = 0.
    elif "CORE_TOP_W" in r and "CORE_BOT_W" in r:
        r["core_W"] = r["CORE_TOP_W"]+r["CORE_BOT_W"]
    if ((confirmed or on) and all(k in r for k in ("mag_J","electric_J","P1","S1","core_W","die_W"))
            and min(r["P1"],r["S1"],r["mag_J"]) > 0. and (not on or r.get("board_J",0.) > 0.)):
        p = r["P1"]+r["S1"]+r["core_W"]+r["die_W"]
        # Peak 1 A. Q = 2 omega (Wm - We) with time-average energies.
        r["energy_Z"] = complex(2*p,4*omega*(r["mag_J"]-r["electric_J"]))
    for key in ("terminalcurrent(pri)","inputcurrent(pri)","current(pri)"):
        if key in r:
            r["reported_Apk"] = r[key]
            break
    if "reported_Apk" in r and abs(abs(r["reported_Apk"])-1.) > .001:
        r.pop("energy_Z", None)
    for key in ("terminalvoltage(pri)","inputvoltage(pri)"):
        if key in r and abs(r[key]) > 0. and abs(r.get("reported_Apk",1.)) > 0.:
            r["terminal_Z"] = r[key]/r.get("reported_Apk",1.)
            break
    return r


def _num(x):
    if x is None:
        return ""
    return "%.12g" % x


def _csv(path, headings, rows):
    with io.open(path,"w",encoding="utf-8") as out:
        out.write(u",".join(headings)+u"\n")
        for row in rows:
            cells = [x if isinstance(x, str) else _num(x) for x in row]
            out.write(u",".join(cells)+u"\n")


def _response(directory, label, points, note, confirmed=True):
    fixture_col = "P1_leads_W" if label.startswith("PM_WALL_") else "bridge_W"
    headers = ["Hz","P1_with_fixture_W","S1_W","P1_board_W",fixture_col,"mag_J","electric_J",
               "PCB_electric_J","PCB_dielectric_W","ferrite_conduction_W","reported_Ipk_A",
               "field_Zre_ohm","field_Zim_ohm","field_Zabs_ohm",
               "terminal_Zre_ohm","terminal_Zim_ohm","terminal_Zabs_ohm"]
    rows = []
    for f,p in sorted(points.items()):
        row = [f]+[p.get(k) for k in ("P1","S1","board","fixture","mag_J","electric_J",
                                          "board_J","die_W","core_W")]
        row += [abs(p["reported_Apk"]) if "reported_Apk" in p else None]
        for k in ("energy_Z","terminal_Z"):
            v = p.get(k)
            row += [v.real,v.imag,abs(v)] if v is not None else [None]*3
        rows.append(row)
    _csv(os.path.join(directory,label+"_fields.csv"),headers,rows)
    if label.endswith("SWEEP"):
        fs = sorted(points)
        if not confirmed:
            note("CHECK. Displacement unconfirmed. Raw sweep saved without a resonance estimate.")
            return
        if (len(fs) < 5 or any(abs((f-fs[0])-i*(fs[1]-fs[0])) > .1 for i,f in enumerate(fs))
                or any(p.get("board_J",0.) <= 0. or abs(abs(p.get("reported_Apk",1.))-1.) > .001
                       for p in points.values())):
            raise ValueError("Incomplete grid, missing PCB electric energy or incorrect drive. Raw sweep saved.")
        usable = False
        for key in ("terminal_Z","energy_Z"):
            zs = [(f,p[key]) for f,p in sorted(points.items()) if p.get(key)]
            if len(zs) != len(fs):
                note("No complete sweep for " + key)
                continue
            usable = True
            fmax,zmax = max(zs,key=lambda x:abs(x[1]))
            note("%s highest sampled |Z| %.7g ohm at %.9g Hz across %d samples." %
                 (key,abs(zmax),fmax,len(zs)))
            hits = []
            for (f,z),(g,q) in zip(zs,zs[1:]):
                a,b = (1./z).imag,(1./q).imag
                if a < 0 <= b:
                    hits.append((f,g,f-a*(g-f)/(b-a)))
            if hits:
                note("%s first negative-to-positive Im(Y) bracket %.9g to %.9g Hz, interpolated %.9g Hz." %
                     ((key,)+hits[0]))
            else:
                note("No bracket for "+key+". Do not assign a resonance.")
        if not usable:
            raise ValueError("No complete impedance series. Inspect the saved fields and sweep grid.")


def _extract(design, label, directory, note):
    check_design(design,label,note)
    PATHS["report"](design, note)
    ok = _status(design.GetModule("BoundarySetup"),label,note)
    try:
        design.ExportConvergence("Setup1","",os.path.join(directory,label+".conv"))
    except Exception as exc:
        note("Please include the convergence screenshot. "+str(exc))
    v = _read_fields(design,label,note)
    fs = sorted(set(f for series_ in v.values() for f in series_))
    ap = "_TW_" not in label
    on = not label.endswith("OFF")
    points = dict((f,_point(v,f,ap,on,ok)) for f in fs)
    if not points:
        raise ValueError("No saved fields. Analyze Setup1, save, and check the .aedtresults folder.")
    if ap:
        if any("core_W" not in p for p in points.values()):
            note("CHECK "+label+" missing ferrite power. Field impedance withheld at affected frequencies.")
        else:
            peak = max(p["core_W"] for p in points.values())
            note("%s ferrite 0.5 Re(integral E dot conj(J)), maximum %.8g W." % (label,peak))
            if peak > 1.e-12:
                note("CHECK "+label+" nonzero ferrite power. Verify Material Thresholds before using field impedance. "
                     "A 1 S/m insulator threshold excludes the nominal 0.2 S/m ferrite.")
    _response(directory,label,points,note,ok)
    if label.endswith("SWEEP"):
        return None
    p = _single(points)
    if "reported_Apk" in p and abs(abs(p["reported_Apk"])-1)>.001:
        raise ValueError("Unexpected terminal current. Use 1 A peak.")
    if on and p.get("board_J",0.) <= 0.:
        note("CHECK. No positive PCB electric energy confirmed. Do not treat this as a displacement test.")
    if "energy_Z" in p and "terminal_Z" in p:
        zt,ze = p["terminal_Z"],p["energy_Z"]
        note("Terminal/energy |Z| difference %.4g%%."%(100*(abs(zt)/abs(ze)-1.)) if ze else "Zero field Z.")
        if not ze or abs(abs(zt)-abs(ze)) > .02*abs(zt):
            note("CHECK. Terminal and energy impedance magnitudes disagree by more than 2%.")
    metrics = {}
    if not ok:
        metrics["_review"] = "check_displacement"
        note("CHECK "+label+" global switch. Raw values retained. Percentages and paired change withheld.")
    if all(k in p for k in ("P1","S1","board","fixture")) and p["P1"] > 0:
        split = (p["board"]+p["fixture"])/p["P1"]-1.
        note("%s P1 partition residual %+.6g percent. Fixture %.7g mW." %
             (label,100*split,p["fixture"]*1e3))
        if abs(split) <= .02 and min(p["board"],p["fixture"],p["S1"]) > 0:
            metrics["P1_board_mW"] = 1e3*p["board"]
            metrics["Cu_board_mW"] = 1e3*(p["board"]+p["S1"])
        else:
            note("CHECK. Split invalid or outside 2%. Board total withheld.")
    if "S1" in p and p["S1"] > 0:
        metrics["S1_mW"] = 1e3*p["S1"]
    if not ap and "die_W" in p:
        metrics["Pdie_mW"] = 1e3*p["die_W"]
    if "terminal_Z" in p or "energy_Z" in p:
        metrics["Zin_abs_ohm"] = abs(p.get("terminal_Z",p.get("energy_Z")))
        note(label+" input impedance from "+("terminal V/I." if "terminal_Z" in p else
                                           "field power and energy. No terminal V/I available."))
    rep = design.GetModule("ReportSetup")
    def read(expr):
        return _single(series(rep,expr))
    cuts = os.path.join(directory,label+"_cuts.csv")
    current = CUTS["measure"](design, read, cuts) if "P1" in p or "S1" in p else None
    if current is not None:
        metrics["S1_mean_mA"] = abs(current)*1.e3
        with io.open(cuts,encoding="utf-8") as f:
            data = [line.strip().split(",") for line in f.readlines()[1:]]
        control = float(data[0][10])
        residual = max(float(row[10]) for row in data if row[0]=="turn_sum")
        note("%s P1 control %.7g A RMS. S1 signed four-cut mean %.8g %+.8gj mA RMS." %
             (label,control,current.real*1000,current.imag*1000))
        if not on:
            note("OFF largest S1 turn-sum residual %.5g mA RMS."%(1000.*residual))
            if abs(control*math.sqrt(2)-1.)>.02:
                metrics["_review"] = "check_P1_control"
                note("CHECK. OFF P1 control differs from 0.7071 A RMS by more than 2%. Verify the drive and mesh.")
            if residual>.0015:
                metrics.pop("S1_mean_mA",None)
                note("CHECK. OFF turn residual exceeds 1.5 mA RMS. Inspect the raw cuts before comparing S1.")
    else:
        note("CHECK. Incomplete section probes. Inspect "+label+"_cuts.csv.")
    if "Cu_board_mW" not in metrics:
        note("CHECK. Incomplete copper partition. See fields CSV and log.")
    if on and p.get("board_J",0.) <= 0.:
        return None
    return metrics


def _references():
    with io.open(os.path.join(HERE,"reference","studio.csv"),encoding="utf-8") as f:
        columns = f.readline().strip().split(",")
        refs = {}
        for line in f:
            if not line.strip():
                continue
            row = line.strip().split(",")
            refs[str(row[0])] = dict(zip(map(str,columns[1:]),map(float,row[1:])))
    for name in ("Top_OFF","Top_ON","Top_PCB"):
        for key in ("P1_board_mW","S1_mW","Cu_board_mW","S1_mean_mA","Pdie_mW","Zin_abs_ohm"):
            value = refs[name][key]
            if math.isnan(value) or math.isinf(value):
                raise ValueError("Invalid Studio reference "+name+" "+key)
    return refs


def _compare(directory, results, note):
    try:
        refs = _references()
    except (IOError, OSError, ValueError, KeyError) as exc:
        note("INCOMPLETE comparison. Restore reference/studio.csv and rerun 02. Raw exports retained. "+str(exc))
        return
    rows, previous = [], None
    for label,observed in results:
        fixture = "P1_wall_0V_return" if label.startswith("PM_WALL_") else "P1_bridge"
        ref = "Top_OFF" if label.endswith("OFF") else ("Top_PCB" if "_TW_" in label else "Top_ON")
        if observed is None:
            continue
        review = observed.get("_review", "")
        for key in sorted(k for k in observed if not k.startswith("_")):
            flag = review
            if (key == "S1_mean_mA" and not label.endswith("OFF") and
                    (not previous or key not in previous or previous.get("_review"))):
                flag = flag or "check_OFF_current"
            value = observed[key]
            calc = refs[ref][key]
            delta = None if flag else calc-value
            pct = 100*delta/value if not flag and abs(value)>1e-9 and abs(calc)>1e-9 else None
            rows.append((label,ref,key,value,calc,delta,pct,fixture,flag))
            note("%s %s Maxwell %.8g, Studio %.8g."%(label,key,value,calc))
        if label.endswith("OFF"):
            previous = observed
        elif (previous and not review and not previous.get("_review")
              and "Cu_board_mW" in observed and "Cu_board_mW" in previous):
            gain = observed["Cu_board_mW"]-previous["Cu_board_mW"]
            predicted = refs[ref]["Cu_board_mW"]-refs["Top_OFF"]["Cu_board_mW"]
            rows.append(("ON_minus_OFF",ref,"Cu_board_mW",gain,predicted,predicted-gain,
                         100*(predicted-gain)/gain if abs(gain)>1.e-9 else None,fixture,""))
            note("Change in board copper %.8g mW measured, %.8g mW predicted."%(gain,predicted))
    _csv(os.path.join(directory,"comparison.csv"),
        ["case","studio_model","metric","AEDT","Studio","Studio_minus_AEDT","signed_percent_of_AEDT",
         "AEDT_fixture","review"],rows)


def export(desktop,directory,note):
    p = desktop.GetActiveProject()
    active = p.GetActiveDesign() if p else None
    if active is None:
        raise ValueError("Open the solved Maxwell test project.")
    initial = str(active.GetName()).split(";")[-1]
    modes = [key for key, names in NAMES.items() if initial in names]
    if len(modes) != 1:
        raise ValueError("Activate one of the new open-S1 designs. Old boundary experiments cannot be reused.")
    labels = NAMES[modes[0]]
    note("Project "+str(p.GetName())+". "+SOLN+". Inspect adaptive convergence before comparing.")
    if initial.startswith("PM_WALL_"):
        note("P1 has two 9.78 mm leads and a 0 V return. Board heat excludes the leads. "
             "Impedance includes them. Studio uses a floating differential drive without leads. "
             "Differences include fixture effects and cannot establish intrinsic model accuracy alone.")
    results = []
    try:
        for label in labels:
            try:
                d = p.SetActiveDesign(label)
                if str(d.GetName()).split(";")[-1] != label:
                    raise ValueError("Missing "+label)
                # A partial build leaves both designs available for inspection.
                # Do not run field integrations on the failed sibling.
                if len(labels) == 2 and int(d.ValidateDesign()) != 1:
                    raise ValueError("Validation failed. Skipping field extraction for this case.")
                results.append((label,_extract(d,label,directory,note)))
            except Exception as exc:
                note("INCOMPLETE "+label+". "+str(exc))
    finally:
        p.SetActiveDesign(initial)
    if len(labels)==2:
        _compare(directory,results,note)
    if not results:
        raise RuntimeError("No usable solve. See run_log.txt.")
