# -*- coding: utf-8 -*-
"""Extreme PCB campaign. Use with the kit's launchers in AEDT 2026 R1.

The PM15 T-Omega winding convention is common positive azimuth for all ports.
Current phasors are peak A. R and L include the external wall pins. Copper
heat comes from LastAdaptive and independent spatial integrals in the same
saved fields. No methods here initiate analysis or save a project.
"""
import math
import os
import re
import runpy

_FIELDS = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "native_fields.py"))


def _inputs(spec, geom):
    names, ports = spec["names"], spec["ports"]
    if spec["f_hz"] != 500000 or spec["passes"] not in (12, 16):
        raise ValueError("Expected 500 kHz with 12 or 16 passes")
    if not names or len(set(names)) != len(names) or len(ports) != len(names):
        raise ValueError("Inconsistent port and winding lists")
    expected = set(name+"_"+end for name in names for end in ("IN", "OUT"))
    tags = [tag for tag, _, _ in geom["WALL_PINS"]]
    if (len(tags) != len(expected) or set(tags) != expected or
            geom["POSITIVE_END"] not in ("IN", "OUT") or
            not set(names).issubset(geom["SOLIDS"])):
        raise ValueError("Winding and wall geometry disagree")
    if (geom["WALL_Z_MM"]-geom["BOARD_Z_MM"] <= 1. or
            min(geom["BOARD_Z_MM"], geom["PIN_RADIUS_MM"], geom["SIGMA_CU"]) <= 0.):
        raise ValueError("Expected a positive pin radius and at least 1 mm of exposed pin")
    drives = []
    for body, (x, y) in zip(names, ports):
        x, y = _FIELDS["_finite"](x), _FIELDS["_finite"](y)
        angle = math.degrees(math.atan2(y, x)) % 360. if x or y else 0.
        drives.append((body, "w_"+body, math.hypot(x, y), angle))
    if not any(amps for _, _, amps, _ in drives):
        raise ValueError("At least one winding must be driven")
    return drives


def simple(s):
    s = (u"%s" % s).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z0-9]", "", s.replace(u"\u03c9", "omega"))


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


def check_faces(boundary, name, faces, log):
    """AEDT 2026 returns the face IDs as strings on some installations."""
    try:
        actual = [int(i) for i in boundary.GetAssignment(name)]
    except Exception as exc:
        log("CHECK %s on faces %s in Boundary Display. Readback unavailable: %s" %
            (name, faces, exc))
        return
    if sorted(actual) != sorted(faces):
        raise RuntimeError("%s faces %s differ from expected %s." % (name, actual, faces))


def _check_phase(design, name, degrees, log):
    try:
        node = design.GetChildObject("Excitations").GetChildObject(name)
        key = next(k for k in node.GetPropNames() if simple(k) == "phase")
        theta = float(node.GetPropSIValue(key))
    except Exception:
        log("CHECK Verify %s phase = %g deg in Excitations." % (name, degrees))
        return
    # Use radians for SI angles and accept equivalent wrapped phases.
    if not abs((theta - math.radians(degrees) + math.pi) % (2.*math.pi) - math.pi) < 1.e-6:
        if abs((theta-degrees+180.) % 360.-180.) < 1.e-6:
            log("CHECK %s phase readback appears in degrees. Verify %g deg." % (name, degrees))
        else:
            raise ValueError("Expected %s phase %g deg, got %g SI." % (name, degrees, theta))



def _loss_weight(d, log):
    """Read the actual property only where exposed. Never guess it from the request."""
    try:
        node = d.GetChildObject("Analysis").GetChildObject("Setup1")
        names = [k for k in node.GetPropNames()
                 if simple(k) in ("lossadaptivectrl", "lossadaptivecontrol")]
        if len(names) != 1:
            raise ValueError("no unique visible property")
        weight = _FIELDS["_finite"](node.GetPropValue(names[0]))
    except Exception as exc:
        log("CHECK LossAdaptiveCtrl requested 0, live value unknown. %s" % exc)
        return None
    log("LossAdaptiveCtrl requested 0, exposed value %.9g" % weight)
    return weight


def _verify(d, spec, geom, drives, log):
    if (d.GetDesignType() != "Maxwell 3D" or simple(d.GetSolutionType()) not in
            ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega")):
        raise ValueError("Select the original Maxwell 3D T-Omega design")
    ed = d.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or simple(ed.GetModelUnits()) != "mm":
        raise ValueError("Use Global coordinates and mm")
    if (set(ed.GetObjectsInGroup("Solids") or []) != set(geom["SOLIDS"]) or
            list(ed.GetObjectsInGroup("Sheets") or [])):
        raise ValueError("Expected original solids and no sheets")
    if list(d.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]:
        raise ValueError("Expected only Setup1")
    numeric(d, "Analysis", "Setup1", "Frequency", spec["f_hz"], log)
    ids = geom["walls"](ed)
    b = d.GetModule("BoundarySetup")
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    valid = set(name+s for _, name, _, _ in drives for s in ("", "_IN", "_OUT"))
    if len(raw) != 2*len(kinds) or set(kinds) - valid:
        raise ValueError("Unexpected winding or terminal assignments")
    for body, name, amps, phase in drives:
        if "winding" not in simple(kinds.get(name, "")):
            raise ValueError("Missing winding " + name)
        verify_winding_drive(d, name, log)
        choice(d, name, "Is Solid", ("solid", "true", "1"), log)
        numeric(d, "Excitations", name, "Current", amps, log)
        _check_phase(d, name, phase, log)
        for tag in ("_IN", "_OUT"):
            if name+tag in kinds:
                check_faces(b, name+tag, [ids[body+tag]], log)
            else:
                log("CHECK Verify terminal %s on %s." % (name+tag, body+tag))
    for body in geom["SOLIDS"]:
        checks = [("GetDisplacementCurrent", False)]
        if body in spec["names"] or body in ("CORE_TOP", "CORE_BOT"):
            checks.append(("GetEddyEffect", body in spec["names"]))
        for method, expected in checks:
            flag = state(b, method, body)
            if flag is None:
                log("CHECK Verify %s on %s = %s." % (method, body, expected))
            elif flag != expected:
                raise ValueError("Unexpected %s on %s." % (method, body))
    return ed


def build(project, design_name, spec, geom, log):
    """Insert one native PCB design into a new project managed by the launcher."""
    drives = _inputs(spec, geom)
    project.InsertDesign("Maxwell 3D", design_name, "AC Magnetic", "")
    d = project.SetActiveDesign(design_name)
    ed = d.SetActiveEditor("3D Modeler")
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    geom["boundary_model"](project, ed)
    faces = geom["walls"](ed)
    b = d.GetModule("BoundarySetup")
    entries = ["NAME:MatrixEntry"]
    pos = "_"+geom["POSITIVE_END"]
    neg = "_IN" if pos == "_OUT" else "_OUT"
    for body, name, amps, angle in drives:
        log("%s enters %s face %d, exits %s face %d. %.12g A peak, %.12g deg." %
            (name, body+pos, faces[body+pos], body+neg, faces[body+neg], amps, angle))
        b.AssignWindingGroup(["NAME:"+name, "Type:=", "Current", "IsSolid:=", True,
                              "Current:=", "%.15gA" % amps, "Phase:=", "%.15gdeg" % angle,
                              "Resistance:=", "0ohm", "Inductance:=", "0nH",
                              "Voltage:=", "0mV", "ParallelBranchesNum:=", "1"])
        for tag, outward in ((pos, False), (neg, True)):
            b.AssignCoilTerminal(["NAME:"+name+tag, "Faces:=", [faces[body+tag]],
                                  "Conductor number:=", "1", "Point out of terminal:=", outward])
        b.AddWindingTerminals(name, [name+pos, name+neg])
        entries.append(["NAME:MatrixEntry", "Source:=", name])
    vec = ["NAME:EddyEffectVector"]
    for body in geom["SOLIDS"]:
        vec.append(["NAME:Data", "Object Name:=", body, "Eddy Effect:=", body in spec["names"],
                    "Displacement Current:=", False])
    b.SetEddyEffect(["NAME:Eddy Effect Setting", vec])
    b.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)
    passes = spec["passes"]
    d.GetModule("AnalysisSetup").InsertSetup("AC Magnetic", [
        "NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
        "MaximumPasses:=", passes, "MinimumPasses:=", passes, "MinimumConvergedPasses:=", 2,
        "PercentRefinement:=", 15, "PercentError:=", .2, "SolveFieldOnly:=", False,
        "SolveMatrixAtLast:=", True, "UseNonLinearIterNum:=", False, "NonLinearResidual:=", .0001,
        "Frequency:=", "500000Hz", "HasSweepSetup:=", False, "SaveAllFields:=", True,
        "LossAdaptiveCtrl:=", "0"])
    log("Requested %d passes, 15%% refinement, 0.2%% energy target and LossAdaptiveCtrl=0." % passes)
    d.GetModule("MaxwellParameterSetup").AssignMatrix(["NAME:Matrix1", entries])
    _verify(d, spec, geom, drives, log)
    weight = _loss_weight(d, log)
    if weight is not None and abs(weight) > 1.e-9:
        raise ValueError("LossAdaptiveCtrl differs from the requested zero")
    return d


def _ports(d, ed, spec, geom, log, flag):
    # Integrate downward J over a 1 mm height centered between board and wall.
    z = .5*(geom["BOARD_Z_MM"]+geom["WALL_Z_MM"])
    r = geom["PIN_RADIUS_MM"]
    centers = dict((tag, (float(x[:-2]), float(y[:-2]))) for tag, x, y in geom["WALL_PINS"])
    values = []
    for name,port in zip(spec["names"],spec["ports"]):
        xy = [centers[name+"_"+end] for end in ("IN", "OUT")]
        # A separating coordinate must exist for the rectangular cut.
        # EnterVol/Domain restricts J to this winding alone.
        gap = max(abs(a-b) for a, b in zip(*xy))-2.*r
        if gap < 1.e-6:
            raise ValueError("No axis-aligned cut separates the two pins of " + name)
        half = r+min(.2*r, gap*.25)
        signed = {}
        for end, (x, y) in zip(("IN", "OUT"), xy):
            with _FIELDS["volume"](ed, z-.5, z+.5, pin=(x, y, half)) as cut:
                a, b = [_FIELDS["power_or_cut"](d, name, geom["SIGMA_CU"], cut, op)
                        for op in ("Real", "Imag")]
            signed[end] = complex(a, b)
            log("Downward %s_%s = %.9g %+.9gj A peak." % (name, end, a, b))
        # Bound the discrepancy by 2% of drive, keeping the 20 mA cap
        # for strong drives and the absolute limit on open windings.
        drive = abs(complex(*port))
        limit = min(.02,.02*drive) if drive else .02
        mismatch = abs(signed["IN"]+signed["OUT"])
        if mismatch > limit + 1.e-12:
            flag("%s lead current mismatch %.7g A exceeds %.7g A"%(name,mismatch,limit))
        positive = signed[geom["POSITIVE_END"]]
        values.append([positive.real, positive.imag])
    return values


def read(d, spec, geom, log):
    """Use LastAdaptive. Preserve independent results if a channel is missing."""
    drives = _inputs(spec, geom)
    ed = _verify(d, spec, geom, drives, log)
    names = spec["names"]
    flags = []
    def flag(message):
        flags.append(message)
        log("CHECK " + message)

    weight = _loss_weight(d, log)
    if weight is not None and abs(weight) > 1.e-9:
        flag("LossAdaptiveCtrl differs from the requested zero")
    result = dict(total_mW=None, R_mohm=None, L_uH=None, ports=None, history_mW=[],
                  flags=flags, loss_weight=weight)
    report = d.GetModule("ReportSetup")
    try:
        native = _FIELDS["_solid"](report, "Freq", log)
        result["total_mW"] = next(iter(native.values()))
    except Exception as exc:
        flag("LastAdaptive SolidLoss unavailable. "+str(exc))
    try:
        passes = _FIELDS["_solid"](report, "Pass", log)
        result["history_mW"] = [[i, passes[i]] for i in sorted(passes)]
    except Exception as exc:
        flag("SolidLoss history unavailable. "+str(exc))
    try:
        result["R_mohm"], result["L_uH"] = _FIELDS["matrix"](d, [a[1] for a in drives], log)
    except Exception as exc:
        flag("Matrix1 unavailable. "+str(exc))
    try:
        result["ports"] = _ports(d, ed, spec, geom, log, flag)
    except Exception as exc:
        flag("Signed lead currents unavailable. "+str(exc))

    def region(key, slab):
        for i, body in enumerate(names):
            try:
                value = _FIELDS["power_or_cut"](d, body, geom["SIGMA_CU"], slab)
                result[key][i] = value
                log("%s %s %.12g" % (key, body, value))
            except Exception as exc:
                flag("%s %s unavailable. %s" % (key, body, exc))
    for key in ("whole_mW", "pcb_mW", "leads_mW"):
        result[key] = [None]*len(names)
    region("whole_mW", None)
    board = geom["BOARD_Z_MM"]
    for key, low, high in (("pcb_mW", 0., board), ("leads_mW", board, geom["WALL_Z_MM"])):
        try:
            with _FIELDS["volume"](ed, low, high, box=geom["REGION_MM"]) as slab:
                region(key, slab)
        except Exception as exc:
            flag(key+" integration unavailable. "+str(exc))
    return result
