# -*- coding: utf-8 -*-
"""ER23 model and native readback. Uses the 06-08 terminal and field conventions."""
from __future__ import division
import math
import os
import re
import runpy
import uuid
HERE = os.path.dirname(os.path.abspath(__file__))
def helper(name):
    return runpy.run_path(os.path.join(HERE, name+".py"))
CORE = helper("core")
REGIONS = helper("regions")
REPORT = helper("matrix_reader")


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


def read_weight(d, log):
    """Return only a unique numeric live readback. Never substitute a request."""
    try:
        setup = d.GetChildObject("Analysis").GetChildObject("Setup1")
        props = list(setup.GetPropNames() or [])
        keys = [p for p in props if re.sub("[^a-z0-9]", "", (u"%s"%p).split("/")[-1].lower())
                in ("lossadaptivectrl","lossadaptivecontrol")]
        if len(keys)!=1:
            raise ValueError(u"No unique control among %s"%props)
        for method in ("GetPropValue","GetPropSIValue"):
            try:
                raw = getattr(setup,method)(keys[0])
                if isinstance(raw,bool):
                    continue
                value = float(raw)
                if 0. <= value <= 1.:
                    log("Live LossAdaptiveCtrl = %g"%value)
                    return value
            except Exception:
                pass
        raise ValueError("No usable numeric property")
    except Exception as exc:
        log(u"CHECK No confirmed live loss weighting. %s"%exc)
    return None


def cb_mm(value):
    return "%.9fmm" % value


def cb_attrs(name, material):
    region = name == "Region"
    color = {"PM_COPPER": "(182 80 59)", "PM_FERRITE": "(68 93 140)"}.get(
        material, "(184 204 220)" if region else "(255 255 0)")
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "Wireframe#" if region else "",
            "Color:=", color, "Transparency:=", .8 if region else 0.,
            "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"' + material + '"',
            "SolveInside:=", True, "UseMaterialAppearance:=", False]


def cb_region(ed):
    params = ["NAME:RegionParameters"]
    for axis, value in [("+X",120), ("-X",-120),
                        ("+Y",120), ("-Y",-120),
                        ("+Z",120), ("-Z",-120)]:
        key = axis + "Padding"
        params.extend([key+"Type:=", "Absolute Position", key+":=", cb_mm(value)])
    ed.CreateRegion(params, cb_attrs("Region", "vacuum"))


def cb_3d(ed, labels, foils, centers, log):
    def cylinder(name, r, z, height, material):
        ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm",
                           "ZCenter:=", cb_mm(z), "Radius:=", cb_mm(r), "Height:=", cb_mm(height),
                           "WhichAxis:=", "Z", "NumSides:=", "0"], cb_attrs(name, material))

    def ring(name, r0, r1, z, height, material):
        cylinder(name, r1, z, height, material)
        cylinder(name+"_Hole", r0, z, height, "vacuum")
        ed.Subtract(["NAME:Selections", "Blank Parts:=", name, "Tool Parts:=", name+"_Hole"],
                    ["NAME:SubtractParameters", "KeepOriginals:=", False])

    for label, name, z in zip(labels, foils, centers):
        ring(name, 4.475, 9.525, z-.035, .070, "PM_COPPER")
        # Each coil terminal cuts the +Y side. Positive phi is -X there.
        ed.CreateRectangle(["NAME:RectangleParameters", "IsCovered:=", True, "XStart:=", "0mm",
                            "YStart:=", cb_mm(4.475), "ZStart:=", cb_mm(z-.035),
                            "Width:=", cb_mm(5.050), "Height:=", cb_mm(.070), "WhichAxis:=", "X"],
                           cb_attrs("Section_"+label, "vacuum"))
    cores = CORE["make_core"](ed, log)
    cb_region(ed)
    solids = foils + cores + ["Region"]
    if (set(ed.GetObjectsInGroup("Solids") or []) != set(solids)
            or set(ed.GetObjectsInGroup("Sheets") or []) != set("Section_"+s for s in labels)):
        raise RuntimeError("Unexpected ER23 solids or terminal sheets")
    return solids


def cb_sources(b, labels, foils, solids, currents, log):
    for label, name, pair in zip(labels, foils, currents):
        winding = "Source_"+label
        amp = complex(*pair)
        phase = math.degrees(math.atan2(amp.imag, amp.real)) % 360. if amp else 0.
        b.AssignWindingGroup(["NAME:"+winding, "Type:=", "Current", "IsSolid:=", True,
            "Current:=", "%.15gA" % abs(amp), "Phase:=", "%.15gdeg" % phase,
            "Resistance:=", "0ohm", "Inductance:=", "0nH", "Voltage:=", "0mV",
            "ParallelBranchesNum:=", "1"])
        b.AssignCoilTerminal(["NAME:CT_"+label, "Objects:=", ["Section_"+label],
                              "Conductor number:=", "1", "Point out of terminal:=", False])
        b.AddWindingTerminals(winding, ["CT_"+label])
        log("%s  %.12g A peak  %.12g deg" % (winding, abs(amp), phase))
    vector = ["NAME:EddyEffectVector"]
    for obj in solids:
        row = ["NAME:Data", "Object Name:=", obj, "Eddy Effect:=", obj in foils]
        row.extend(["Displacement Current:=", False])
        vector.append(row)
    b.SetEddyEffect(["NAME:Eddy Effect Setting", vector])
    b.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    if any("winding" not in str(kinds.get("Source_"+s, "")).lower() for s in labels):
        raise RuntimeError("Maxwell did not register all eight control windings")


def verify(d, spec, log):
    if (d.GetName().split(";")[-1] != spec["design"] or d.GetDesignType() != "Maxwell 3D" or
            simple(d.GetSolutionType()) not in ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega") or
            list(d.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]):
        raise ValueError("Expected the generated 3D AC magnetic design and Setup1")
    ed = d.SetActiveEditor("3D Modeler")
    labels = spec["labels"]
    solids = ["Foil_"+s for s in labels] + ["CORE_BOT","CORE_TOP","Region"]
    if (ed.GetActiveCoordinateSystem() != "Global" or simple(ed.GetModelUnits()) != "mm" or
            set(ed.GetObjectsInGroup("Solids") or []) != set(solids) or
            set(ed.GetObjectsInGroup("Sheets") or []) != set("Section_"+s for s in labels)):
        raise ValueError("Unexpected model, coordinates or units")
    b = d.GetModule("BoundarySetup")
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2],raw[1::2]))
    if set(k for k in kinds if "winding" in simple(kinds[k])) != set("Source_"+s for s in labels):
        raise ValueError("Expected exactly eight winding groups")
    numeric(d, "Analysis", "Setup1", "Frequency", 500000., log)
    for label, pair in zip(labels, spec["currents"]):
        name = "Source_"+label
        verify_winding_drive(d, name, log)
        choice(d, name, "Is Solid", ("solid","true","1"), log)
        numeric(d, "Excitations", name, "Current", abs(complex(*pair)), log)
        _check_phase(d, name, math.degrees(math.atan2(pair[1],pair[0]))%360., log)
    for obj in solids:
        if state(b, "GetDisplacementCurrent", obj) is True:
            raise ValueError("Displacement current enabled on "+obj)
        value = state(b, "GetEddyEffect", obj)
        if obj != "Region" and value is not None and value != obj.startswith("Foil_"):
            raise ValueError("Eddy effect mismatch on "+obj)


def build_control(project, spec, log):
    project.InsertDesign("Maxwell 3D", spec["design"], "AC Magnetic", "")
    d = project.SetActiveDesign(spec["design"])
    ed = d.SetActiveEditor("3D Modeler")
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    manager = project.GetDefinitionManager()
    for material, sigma, mu in [("PM_COPPER","44130128.1","1"), ("PM_FERRITE","0","3000")]:
        manager.AddMaterial(["NAME:"+material, "CoordinateSystemType:=", "Cartesian",
                             "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
                             "conductivity:=", sigma, "permeability:=", mu])
    labels = ["L%02d" % n for n in spec["layers"]]
    foils = ["Foil_"+s for s in labels]
    b = d.GetModule("BoundarySetup")
    solids = cb_3d(ed, labels, foils, spec["centers_mm"], log)
    cb_sources(b, labels, foils, solids, spec["currents"], log)
    length = cb_mm(spec["length_mm"])
    mesh = d.GetModule("MeshSetup")
    if mesh.AssignLengthOp(["NAME:FoilLength", "RefineInside:=", True, "Enabled:=", True,
            "Objects:=", list(foils), "RestrictElem:=", False, "RestrictLength:=", True,
            "MaxLength:=", length, "ApplyToInitialMesh:=", True]) is False:
        raise RuntimeError("Rejected the control foil mesh")
    log("FoilLength %s on %s" % (length, ", ".join(foils)))
    try:
        ids = set(str(v) for v in mesh.GetAssignment("FoilLength") or [])
    except Exception as exc:
        log("CHECK FoilLength assignment readback unavailable. %s" % exc)
    else:
        if len(ids) != len(foils):
            raise RuntimeError("Expected eight FoilLength assignments, got %d" % len(ids))
        try:
            expected = set(str(int(ed.GetObjectIDByName(obj))) for obj in foils)
        except Exception as exc:
            log("CHECK Unable to match FoilLength IDs to objects. %s" % exc)
        else:
            if ids != expected and ids != set(foils):
                raise RuntimeError("FoilLength does not cover exactly the eight copper rings")
        log("FoilLength assignments "+", ".join(sorted(ids)))
    faces = []
    if spec["profile"] == "refined":
        # Request a depth mesh at both broad faces of each foil. Check assignment separately.
        for name, center in zip(foils, spec["centers_mm"]):
            members = set(int(v) for v in ed.GetFaceIDs(name))
            for z in (center-.035,center+.035):
                hits = [int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", name,
                        "XPosition:=", x, "YPosition:=", "0mm", "ZPosition:=", cb_mm(z)])) for x in ("7mm","-7mm")]
                if hits[0]!=hits[1] or hits[0]<=0 or hits[0] not in members or hits[0] in faces:
                    raise ValueError("Broad-face query failed for "+name)
                faces.append(hits[0])
        if mesh.AssignSkinDepthOp(["NAME:RingDepth","Faces:=",faces,"RestrictElem:=",False,
                 "NumMaxElem:=",1000000,"SkinDepth:=","0.030mm",
                 "SurfTriMaxLength:=","0.25mm","NumLayers:=",3]) is False:
            raise ValueError("RingDepth was rejected")
        for method in ("GetAssignment","GetMeshOpAssignment"):
            try:
                observed = set(int(v) for v in getattr(mesh,method)("RingDepth") or [])
            except Exception:
                continue
            if observed:
                if observed!=set(faces):
                    raise ValueError("RingDepth assignment mismatch")
                break
        else:
            raise ValueError("Cannot verify RingDepth assignment")
        log("Verified 16 depth-mesh face assignments. Check layer coverage with Mesh Feedback.")
    setup = d.GetModule("AnalysisSetup")
    params = ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink","ImportMesh:=",False],
              "MaximumPasses:=",spec["passes"],"MinimumPasses:=",spec["passes"],
              "MinimumConvergedPasses:=",2,"PercentRefinement:=",15,"PercentError:=",.2,
              "SolveFieldOnly:=",False,"SolveMatrixAtLast:=",True,
              "Frequency:=","500000Hz","HasSweepSetup:=",False,"SaveAllFields:=",True,
              "LossAdaptiveCtrl:=","0"]
    if setup.InsertSetup("AC Magnetic",params) is False:
        raise RuntimeError("Setup1 rejected")
    entries = ["NAME:MatrixEntry"] + [["NAME:MatrixEntry","Source:=","Source_"+s] for s in labels]
    if d.GetModule("MaxwellParameterSetup").AssignMatrix(["NAME:Matrix1",entries]) is False:
        raise RuntimeError("Matrix1 rejected")
    verify(d,spec,log)
    ed.FitAll()
    return d,faces


def cr_scalar(fields, unit, solution):
    point = ["Freq:=", "500000Hz", "Phase:=", "0deg"]
    fields.ClcEval(solution, point)
    values = list(fields.GetTopEntryValue(solution, point) or [])
    if len(values) != 1:
        raise ValueError("Expected one calculator scalar in "+unit)
    m = re.match(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(\S*)$",
                 (u"%s" % values[0]).strip())
    scales = {"": 1., unit: 1., "m"+unit: .001, "u"+unit: 1.e-6,
              u"\u00b5"+unit: 1.e-6, u"\u03bc"+unit: 1.e-6, "n"+unit: 1.e-9,
              "p"+unit: 1.e-12}
    if not m or m.group(2) not in scales:
        raise ValueError("Expected SI or explicit %s units, got %s" % (unit, values))
    value = float(m.group(1))*scales[m.group(2)]
    if math.isinf(value) or math.isnan(value):
        raise ValueError("Non-finite field value")
    return value


def cr_field(fields, report, lib, label, part, op, log):
    # Signed azimuthal current through the +Y cut, or native time-average heat.
    solution = lib["SOLUTION"]
    try:
        fields.CalcStack("clear")
        if part:
            fields.EnterQty("J")
            if op == "Dot":
                fields.EnterVector([1.,0.,0.])
            fields.CalcOp(op)
            fields.CalcOp(part)
            fields.EnterSurf("Section_"+label)
            fields.CalcOp("Integrate")
        else:
            fields.EnterQty("OhmicLoss")
            fields.EnterVol("Foil_"+label)
            fields.CalcOp(op)
        name = "PM_ring_"+uuid.uuid4().hex[:12]
        fields.AddNamedExpression(name,"Fields")
        try:
            try:
                series = lib["_series"](report,"Fields",solution,[],name,"Freq")
                value = next(iter(series.values()))
            except Exception as exc:
                log("Fields report unavailable, using calculator for %s. %s" % (label, exc))
                fields.CalcStack("clear")
                fields.CopyNamedExprToStack(name)
                value = cr_scalar(fields, "A" if part else "W", solution)
        finally:
            fields.DeleteNamedExpr(name)
        # Increasing azimuth points along -X at this cut.
        if part:
            return -value
        if value < 0.:
            raise ValueError("Negative integrated loss")
        return 1000.*value
    finally:
        fields.CalcStack("clear")


def cr_report(report, lib, axis, log):
    # Some builds only expose losses in an empty context.
    try:
        return lib["_solid"](report,axis,log)
    except Exception as exc:
        log("Trying an empty report context for %s. %s" % (axis,exc))
    solution = lib["SOLUTION"] if axis == "Freq" else "Setup1 : AdaptivePass"
    for kind in ("AC Magnetic", "EddyCurrent"):
        for name in ("SolidLoss", "TotalSolidLoss"):
            try:
                values = lib["_series"](report,kind,solution,[],name,axis)
                if min(values.values()) > 0.:
                    return dict((k,1000.*v) for k,v in values.items())
            except Exception:
                continue
    raise ValueError("No positive native SolidLoss for "+axis)


def cr_winding_loss(report, lib, label):
    # Only a winding explicitly named after this layer can replace a missing
    # volume integral. Never infer response order or apportion the total.
    for kind in ("AC Magnetic", "EddyCurrent"):
        for context in (["Domain:=", "Sweep"], []):
            solution = lib["SOLUTION"]
            args = (kind, "Data Table", solution, context)
            try:
                names = set(str(x) for g in report.GetAllCategories(*args)
                            if "loss" in lib["_key"](g)
                            for x in report.GetAllQuantities(*(args+(g,)))
                            if lib["_key"](x) == "solidlosssource"+label.lower())
                if len(names) == 1:
                    v = lib["_series"](report,kind,solution,context,next(iter(names)),"Freq")
                    return 1000.*next(iter(v.values()))
            except Exception:
                continue
    return None


def read_control(d, spec, log):
    verify(d, spec, log)
    lib = REPORT
    labels = spec["labels"]
    data = dict(total_mW=None, history_mW=[], foil_mW=[], currents=[], heat_source=[],
                flags=[], loss_weight=None)
    def warn(message):
        data["flags"].append(message)
        log("CHECK "+message)
    data["loss_weight"] = read_weight(d,log)
    if data["loss_weight"] is not None and abs(data["loss_weight"]) > 1.e-9:
        warn("Expected zero loss weight for the 3D ring control.")
    report = d.GetModule("ReportSetup")
    try:
        data["total_mW"] = next(iter(cr_report(report,lib,"Freq",log).values()))
    except Exception as exc:
        warn("Native SolidLoss unavailable. %s" % exc)
    try:
        history = cr_report(report,lib,"Pass",log)
        data["history_mW"] = [[n,history[n]] for n in sorted(history)]
    except Exception as exc:
        warn("Adaptive SolidLoss unavailable. %s" % exc)
    try:
        fields = d.GetModule("FieldsReporter")
    except Exception as exc:
        log("No FieldsReporter. %s" % exc)
        fields = None
    for label in labels:
        current = heat = source = None
        if fields is not None:
            for op in ("Dot","ScalarX"):
                try:
                    current = [cr_field(fields,report,lib,label,part,op,log)
                               for part in ("Real","Imag")]
                    break
                except Exception as exc:
                    log("%s section current via %s unavailable. %s" % (label,op,exc))
        if current is None:
            warn("No signed section current on "+label)
        if fields is not None:
            op = "Integrate"
            try:
                heat = cr_field(fields,report,lib,label,None,op,log)
                source = "OhmicLoss "+op
            except Exception as exc:
                log("%s %s unavailable. %s" % (label,op,exc))
        if heat is None:
            heat = cr_winding_loss(report,lib,label)
            if heat is not None:
                source = "SolidLoss(Source_"+label+")"
        if heat is None or heat <= 0.:
            warn("No positive copper heat on "+label)
        data["foil_mW"].append(heat)
        data["heat_source"].append(source)
        data["currents"].append(current)
        log("%s peak A %s, mW %s via %s" % (label,current,heat,source))
    try:
        data["R_mohm"], data["L_uH"] = REPORT["matrix"](d,["Source_"+n for n in labels],log)
    except Exception as exc:
        warn("Incomplete Matrix1. %s" % exc)
    data["regions"] = []
    for i,label in enumerate(labels):
        r = REGIONS["measure"](d, "Foil_"+label, 44130128.1, log, spec["centers_mm"][i])
        power = data["foil_mW"][i]
        if power and r["whole_mW"] and abs(r["whole_mW"]/power-1.)>.01:
            r["flags"].append(label+" current-density and native power differ by more than 1%")
        data["regions"].append(r)
    return data
