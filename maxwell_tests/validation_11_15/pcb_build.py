# -*- coding: utf-8 -*-
"""Experiment 15. PM_FWX_01 native wall geometry, IronPython 2.7 / AEDT 2026 R1.

Use the campaign launcher. The OUT pins are the positive terminals for
both windings. That changes the sign of the old native pair's sec reference.
No lead subtraction is applied to the native total or RL matrix.
"""
import io
import math
import os
import runpy

_HERE = os.path.dirname(os.path.abspath(__file__))


def _helper(file_name):
    # The release package carries exact copies of the repository helpers.
    path = os.path.join(_HERE, "pcb_lib", file_name)
    if not os.path.isfile(path):
        path = os.path.join(_HERE, "..", "native_pair", file_name)
    return runpy.run_path(path)


_PAIR = _helper("_pair.py")
_MEASURE = _helper("_measure.py")
_GEOM = _PAIR["GEOM"]
_SOLIDS = _PAIR["SOLIDS"]
_PORTS = (("P1", "pri"), ("S1", "sec"))
# Winding current magnitudes in peak amperes and phasor angles in degrees.
# Native winding Phase is a direct phase, unlike a Maxwell Circuit delay.
_DRIVES = {
    "S":   ((0., 0.), (1., 0.)),
    "P":   ((1., 0.), (0., 0.)),
    "OPP": ((1., 0.), (2.5, 180.)),
    "Q":   ((1., 0.), (2.5, 90.)),
}
_SETTINGS = {"standard": (4, 8, .5), "fine": (6, 12, .2)}


def _drive(spec):
    if (spec["experiment"] != 15 or spec.get("fixed") or
            spec["mesh"] not in _SETTINGS or spec["drive"] not in _DRIVES):
        raise ValueError("15 needs a terminal drive S, P, OPP or Q and standard or fine mesh.")
    return _DRIVES[spec["drive"]]


def _assign(design, ed, drive, log):
    faces = _PAIR["walls"](ed)
    b = design.GetModule("BoundarySetup")
    for (body, name), (amps, phase) in zip(_PORTS, drive):
        log("%s +phi enters %s_OUT face %d, exits %s_IN face %d. %g A peak, %g deg." %
            (name, body, faces[body+"_OUT"], body, faces[body+"_IN"], amps, phase))
        b.AssignWindingGroup(["NAME:"+name, "Type:=", "Current", "IsSolid:=", True,
                              "Current:=", "%gA" % amps, "Phase:=", "%gdeg" % phase,
                              "Resistance:=", "0ohm", "Inductance:=", "0nH",
                              "Voltage:=", "0mV", "ParallelBranchesNum:=", "1"])
        for suffix, outward in (("_OUT", False), ("_IN", True)):
            b.AssignCoilTerminal(["NAME:"+name+suffix, "Faces:=", [faces[body+suffix]],
                                  "Conductor number:=", "1", "Point out of terminal:=", outward])
        b.AddWindingTerminals(name, [name+"_OUT", name+"_IN"])
    vec = ["NAME:EddyEffectVector"]
    for body in _SOLIDS:
        vec.append(["NAME:Data", "Object Name:=", body, "Eddy Effect:=", body in ("P1", "S1"),
                    "Displacement Current:=", False])
    b.SetEddyEffect(["NAME:Eddy Effect Setting", vec])
    # False requests no field feedback. CoreLoss may still be reported.
    b.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)
    log("Use the native 1 S/m material threshold for the 0.2 S/m ferrite. "
        "CoreLoss is excluded from all copper comparisons.")


def _check_phase(design, name, degrees, log):
    try:
        node = design.GetChildObject("Excitations").GetChildObject(name)
        key = next(k for k in node.GetPropNames() if _PAIR["simple"](k) == "phase")
        theta = float(node.GetPropSIValue(key))
    except Exception:
        log("CHECK Verify %s phase = %g deg in Excitations." % (name, degrees))
        return
    # Use radians for SI angles and accept equivalent wrapped phases.
    if not abs((theta - math.radians(degrees) + math.pi) % (2.*math.pi) - math.pi) < 1.e-6:
        if degrees and abs(theta-degrees) < 1.e-6:
            log("CHECK %s phase readback appears in degrees. Verify %g deg." % (name, degrees))
        else:
            raise ValueError("Expected %s phase %g deg, got %g SI." % (name, degrees, theta))


def _verify(d, spec, log):
    clean = _PAIR["simple"]
    if (d.GetDesignType() != "Maxwell 3D" or clean(d.GetSolutionType()) not in
            ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega")):
        raise ValueError("Select the 15 Maxwell 3D T-Omega design.")
    ed = d.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or clean(ed.GetModelUnits()) != "mm":
        raise ValueError("The board and lead integrals require Global coordinates and mm.")
    if (set(ed.GetObjectsInGroup("Solids") or []) != set(_SOLIDS) or
            list(ed.GetObjectsInGroup("Sheets") or [])):
        raise ValueError("Expected the original native wall solids and no sheets.")
    if list(d.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]:
        raise ValueError("Expected only Setup1.")
    _PAIR["numeric"](d, "Analysis", "Setup1", "Frequency", 500000., log)
    drive = _drive(spec) if spec is not None else None
    b = d.GetModule("BoundarySetup")
    ids = _PAIR["walls"](ed)
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    valid = set(name+s for body, name in _PORTS for s in ("", "_IN", "_OUT"))
    if len(raw) != 2*len(kinds) or set(kinds) - valid:
        raise ValueError("Unexpected wall excitations in 15.")
    for i, (body, name) in enumerate(_PORTS):
        if "winding" not in clean(kinds.get(name, "")):
            raise ValueError("Missing winding " + name)
        _PAIR["verify_winding_drive"](d, name, log)
        _PAIR["choice"](d, name, "Is Solid", ("solid", "true", "1"), log)
        if drive:
            _PAIR["numeric"](d, "Excitations", name, "Current", drive[i][0], log)
            _check_phase(d, name, drive[i][1], log)
        for tag in ("_IN", "_OUT"):
            if name+tag in kinds:
                _GEOM["check_faces"](b, name+tag, [ids[body+tag]], log)
            else:
                log("CHECK Verify the terminal %s on %s." % (name+tag, body+tag))
    for body in _SOLIDS:
        flags = [("GetDisplacementCurrent", False)]
        if body in ("P1", "S1", "CORE_TOP", "CORE_BOT"):
            flags.append(("GetEddyEffect", body in ("P1", "S1")))
        for method, expected in flags:
            flag = _PAIR["state"](b, method, body)
            if flag is None:
                log("CHECK Verify %s on %s = %s." % (method, body, expected))
            elif flag != expected:
                raise ValueError("Unexpected %s on %s." % (method, body))
    return ed


def build(desktop, project, design_name, spec, out_dir, log):
    """Create the board in the launcher's new project. The launcher saves it."""
    drive = _drive(spec)
    low, high, target = _SETTINGS[spec["mesh"]]
    project.InsertDesign("Maxwell 3D", design_name, "AC Magnetic", "")
    d = project.SetActiveDesign(design_name)
    ed = d.SetActiveEditor("3D Modeler")
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    _GEOM["boundary_model"](project, ed)
    _assign(d, ed, drive, log)
    d.GetModule("AnalysisSetup").InsertSetup("AC Magnetic", [
        "NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
        "MaximumPasses:=", high, "MinimumPasses:=", low, "MinimumConvergedPasses:=", 2,
        "PercentRefinement:=", 15, "PercentError:=", target, "SolveFieldOnly:=", False,
        "SolveMatrixAtLast:=", True, "UseNonLinearIterNum:=", False, "NonLinearResidual:=", .0001,
        "Frequency:=", "500000Hz", "HasSweepSetup:=", False, "SaveAllFields:=", True,
        "LossAdaptiveCtrl:=", "0"])
    log("15 requested %d to %d passes, 15%% refinement, %g%% energy target and "
        "LossAdaptiveCtrl=0. Verify the actual settings where exposed." % (low, high, target))
    _PAIR["matrix"](d, _PAIR["TW"])
    _verify(d, spec, log)
    return d


def _ports(d, ed, log):
    # Downward -Jz through a straight 1 mm segment of each lead.
    # The OUT pin is on +x for P1 and -x for S1.
    signed = {}
    for left, pins in ((0., ("P1_OUT", "S1_IN")), (-14., ("P1_IN", "S1_OUT"))):
        with _MEASURE["_slab"](ed, 6., 7., left, 14.) as slab:
            for pin in pins:
                a = _MEASURE["_power_or_cut"](d, pin[:2], slab, "Real")
                b = _MEASURE["_power_or_cut"](d, pin[:2], slab, "Imag")
                signed[pin] = complex(a, b)
                log("Downward %s = %.9g %+.9gj A peak" % (pin, a, b))
    values = []
    for body, name in _PORTS:
        current = signed[body+"_OUT"]
        if abs(current + signed[body+"_IN"]) > .02:
            raise ValueError(body+" lead current mismatch exceeds 0.02 A.")
        values.append([current.real, current.imag])
    return values


def _history(d, out_dir, total, log):
    passes = _MEASURE["_solid"](d.GetModule("ReportSetup"), "Pass", log)
    with io.open(os.path.join(out_dir, "solid_loss_by_pass.csv"), "w", encoding="utf-8") as f:
        f.write(u"pass,SolidLoss_mW\n")
        for i in sorted(passes):
            f.write(u"%d,%.12g\n" % (i, passes[i]))
    if abs(passes[max(passes)]/total - 1.) > 1.e-4:
        log("CHECK Final pass and LastAdaptive SolidLoss differ.")


def _matrix(d, out_dir, log):
    r, l = _MEASURE["_matrix"](d, log)
    with io.open(os.path.join(out_dir, "native_matrix.csv"), "w", encoding="utf-8") as f:
        f.write(u"row,col,R_mohm,L_uH\n")
        for k, (res, ind) in enumerate(zip(r, l)):
            f.write(u"%s,%s,%.12g,%.12g\n" % (_PORTS[k//2][0], _PORTS[k%2][0], res, ind))
    if min(r[1:3]+l[1:3]) <= 0.:
        log("CHECK Nonpositive mutual terms. Verify both OUT faces point inward.")
    return r


def read(design, out_dir, log, spec=None):
    """Use LastAdaptive SolidLoss. Optional field partitions leave no model objects."""
    ed = _verify(design, spec, log)
    values = _MEASURE["_solid"](design.GetModule("ReportSetup"), "Freq", log)
    total = next(iter(values.values()))
    result = dict(total_mW=total, primary_mW=None, secondary_mW=None,
                  pcb_mW=None, leads_mW=None, ports=None)
    try:
        _history(design, out_dir, total, log)
    except Exception as exc:
        log("CHECK Pass history unavailable. "+str(exc))
    try:
        measured = _ports(design, ed, log)
        result["ports"] = measured
        if spec:
            for (amps, angle), pair in zip(_drive(spec), measured):
                ref = amps*complex(math.cos(math.radians(angle)), math.sin(math.radians(angle)))
                if abs(complex(*pair)-ref) > .02:
                    log("CHECK Terminal current differs from the requested phasor by over 0.02 A.")
    except Exception as exc:
        log("CHECK Lead phasors unavailable. "+str(exc))
    try:
        r = _matrix(design, out_dir, log)
        if result["ports"] is not None:
            p, s = [complex(*pair) for pair in result["ports"]]
            heat = .5*(r[0]*abs(p)**2 + r[3]*abs(s)**2 + (r[1]+r[2])*(p.conjugate()*s).real)
            if abs(heat/total-1.) > .02:
                log("CHECK Matrix heat %.9g mW differs from SolidLoss by over 2%%." % heat)
    except Exception as exc:
        log("CHECK Matrix1 unavailable. "+str(exc))

    def region(label, slab):
        losses = [_MEASURE["_power_or_cut"](design, body, slab) for body, name in _PORTS]
        log("%s P1 %.9g mW, S1 %.9g mW." % (label, losses[0], losses[1]))
        return losses

    try:
        losses = region("Whole", None)
        if abs(sum(losses)/total-1.) > .02:
            log("CHECK Whole winding integrals differ from SolidLoss by over 2%.")
        else:
            result["primary_mW"], result["secondary_mW"] = losses
    except Exception as exc:
        log("CHECK Winding losses unavailable. "+str(exc))
    for label, lo, hi in (("pcb_mW", 0., 2.04), ("leads_mW", 2.04, 11.82)):
        try:
            with _MEASURE["_slab"](ed, lo, hi) as slab:
                result[label] = sum(region(label, slab))
        except Exception as exc:
            log("CHECK %s unavailable. %s" % (label, exc))
    if None not in (result["pcb_mW"], result["leads_mW"]):
        if abs((result["pcb_mW"]+result["leads_mW"])/total-1.) > .02:
            log("CHECK Board and lead sum differs from SolidLoss by over 2%.")
            result["pcb_mW"] = result["leads_mW"] = None
    return result
