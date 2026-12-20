# -*- coding: utf-8 -*-
"""06-10 mesh study. Run once from AEDT 2026 R1.4 after 04/05 exits.

Place beside 04_run_overnight.py in the original extreme r4 folder. No edits
to settings.json. Tools > Run Script starts ten new solves in series A.
Before running, enable Maxwell 3D AC Magnetic Solution Refinement Control
under Tools > Options > General Options > Desktop Configuration > Beta Options.
Uses the existing queue lock. STOP.txt pauses between jobs. Remove it and
rerun to resume. Only projects created by this launcher can be saved/closed.
Output: runs/series_A/mesh_06_10/reports.zip and individual project folders.
Use a dedicated session and save any Fields Calculator work first.
"""
from __future__ import division
import json
import math
import os
from os.path import join, dirname, basename, isfile, isdir
import re
import runpy
import shutil
import tempfile
import time
import traceback
import uuid
import zipfile

HERE = dirname(os.path.abspath(__file__))
SERIES = "A"
REVISION = "PM_MESH_01"
JOBS = [(e,k) for e in (6,7,8,9,10) for k in ("X01","X02")]
LABELS = {6:"RZ fine", 7:"RZ ultra-fine", 8:"3D annular", 9:"PCB face seed", 10:"PCB loss adaptive"}
CRCS = {"X01": ("53b359aa","0ccb50fc"), "X02": ("8b7dab4a","adc0c66c")}

# Independent annular FEM reference. See generate_mesh_reference.py.
# Only currents drive AEDT. No reference heat is used to fill missing data.
REFERENCE = {'X01': {'currents': [[1.0, 0.0],
                      [1.0, 0.0],
                      [1.0, 0.0],
                      [1.0, 0.0],
                      [-2.71328310433674, -0.8783435184909545],
                      [-1.618941710699128, 0.14239350188450106],
                      [0.7132831043367398, 0.8783435184909545],
                      [-0.38105828930087204, -0.14239350188450106]],
         'foil_mW': [1.565828512029804,
                     1.6385389909782617,
                     1.7996842731412297,
                     2.1444603180064274,
                     11.572462702922705,
                     3.792126269438548,
                     1.8296625585719297,
                     0.28024234365528383],
         'total_mW': 24.623005968744188},
 'X02': {'currents': [[1.0, 0.0],
                      [1.0, 0.0],
                      [1.0, 0.0],
                      [1.0, 0.0],
                      [-2.6663595850934847, -0.8557041539873962],
                      [-1.6035046408643874, 0.13381917913768931],
                      [0.6663595850934847, 0.8557041539873962],
                      [-0.3964953591356126, -0.13381917913768931]],
         'foil_mW': [1.6696550596474034,
                     1.747961788965822,
                     1.9189080936095482,
                     2.182277492440238,
                     11.443986967719464,
                     3.8747106901067876,
                     1.7586267052351314,
                     0.3345527400610681],
         'total_mW': 24.930679537785462}}


def job_spec(c, e, code):
    if (e, code) not in JOBS:
        raise ValueError("Unknown experiment or device")
    base = c["request"](code,"OPP",SERIES,12)
    if ((base["settings_crc"],base["geometry_crc"]) != CRCS[code] or
            base["ports"] != [[1,0],[-2,0]] or base["turns"] != [4,2] or
            base["names"] != ["P1","S1"] or base["f_hz"] != 500000 or base["temp_C"] != 100):
        raise ValueError("Expected the original X01/X02 OPP campaign")
    layers = [1,2,3,4]+([5,6,7,8] if code=="X01" else [8,9,10,11])
    spec = dict(base, experiment=e, study=REVISION, design="PM_E%02d_%s_OPP"%(e,code),
                layers=layers, centers_mm=[round(((layers[-1]+1)*.5-n)*.197,7) for n in layers],
                weight=None if e<8 else (1. if e==10 else 0.))
    if e <= 8:
        del spec["studio"]   # No PCB prediction belongs in an annular control.
        spec.update(REFERENCE[code])
        spec["passes"] = 8 if e<8 else 12
        spec["length_mm"] = {6:.0115, 7:.00575, 8:.50}[e]
    return spec


def label(e,code):
    return "E%02d_%s" % (e,code)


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


def check_weight(d, spec, log):
    value = read_weight(d, log)
    if value is not None and abs(value-spec["weight"])>1.e-8:
        raise ValueError("Live LossAdaptiveCtrl %g disagrees with requested %g"%(value,spec["weight"]))
    return value


def interface_seed(d, spec, geom, log):
    """Seed both broad faces on each side of the interwinding space."""
    editor = d.SetActiveEditor("3D Modeler")
    faces = []
    for index, body in [(3,"P1"),(4,"S1")]:
        z0 = geom["BOARD_Z_MM"] / 2. + spec["centers_mm"][index]
        members = set(int(i) for i in editor.GetFaceIDs(body))
        for z in [z0-.035,z0+.035]:
            hits = [int(editor.GetFaceByPosition(
                ["NAME:FaceParameters","BodyName:=",body,"XPosition:=",x,
                 "YPosition:=","0mm","ZPosition:=",cb_mm(z)]))
                    for x in ("7mm","-7mm")]
            face = hits[0]
            if face<=0 or face!=hits[1] or face not in members or face in faces:
                raise ValueError("Check %s broad face at z=%.6f mm. IDs %s"%(body,z,hits))
            log("Interface L%02d %s z=%.6f mm face %d"%(spec["layers"][index],body,z,face))
            faces.append(face)
    mesh = d.GetModule("MeshSetup")
    name = "InterfaceDepth"
    if mesh.AssignSkinDepthOp(["NAME:"+name,"Faces:=",faces,"RestrictElem:=",False,
            "NumMaxElem:=",1000000,"SkinDepth:=","0.030mm",
            "SurfTriMaxLength:=","0.25mm","NumLayers:=",3]) is False:
        raise RuntimeError("InterfaceDepth mesh request rejected")
    for method in ("GetAssignment","GetMeshOpAssignment"):
        try:
            actual = set(int(v) for v in getattr(mesh,method)(name) or [])
        except Exception:
            continue
        if actual:
            if actual!=set(faces):
                raise ValueError("InterfaceDepth face assignment mismatch")
            log("Four faces verified. Actual layer coverage needs Mesh Feedback.")
            return faces
    raise RuntimeError("Cannot verify InterfaceDepth face assignments")


# Experiments 06-08. Keep dimensions in mm and sources in peak amperes.
# The annuli use the same precomputed current split in all three controls.
def cb_check(spec):
    case = spec["case"]
    if case not in ("X01", "X02") or spec["experiment"] not in (6, 7, 8):
        raise ValueError("Expected X01/X02, experiment 06, 07 or 08")
    layers = [1, 2, 3, 4] + ([5, 6, 7, 8] if case == "X01" else [8, 9, 10, 11])
    centers = spec["centers_mm"]
    if list(spec["layers"]) != layers or len(centers) != 8 or any(
            not abs(z - ((layers[-1]+1)*.5-n)*.197) < 1.e-8 for n, z in zip(layers, centers)):
        raise ValueError("Check physical layers, blank slots and centered 197 um pitch")
    amps = [complex(x, y) for x, y in spec["currents"]]
    if (len(amps) != 8 or any(not abs(i-1.) < 1.e-7 for i in amps[:4])
            or any(not abs(amps[k]+amps[k+2]+2.) < 1.e-7 for k in (4, 5))):
        raise ValueError("Expected +1 A in each primary foil and -2 A per secondary pair")
    if not 0. < spec["length_mm"] < 1. or spec["passes"] < 3:
        raise ValueError("Invalid control mesh parameters")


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


def cb_region(ed, rz):
    params = ["NAME:RegionParameters"]
    for axis, value in [("+X",120), ("-X",0 if rz else -120),
                        ("+Y",0 if rz else 120), ("-Y",0 if rz else -120),
                        ("+Z",120), ("-Z",-120)]:
        key = axis + "Padding"
        params.extend([key+"Type:=", "Absolute Position", key+":=", cb_mm(value)])
    ed.CreateRegion(params, cb_attrs("Region", "vacuum"))


def cb_rz(ed, b, foils, centers):
    def rect(name, r0, r1, z0, z1, material):
        # Specify XZ vertices to avoid the width/height convention of Y-normal sheets.
        pts = ["NAME:PolylinePoints"]
        for r, z in [(r0,z0), (r0,z1), (r1,z1), (r1,z0), (r0,z0)]:
            pts.append(["NAME:PLPoint", "X:=", cb_mm(r), "Y:=", "0mm", "Z:=", cb_mm(z)])
        seg = ["NAME:PolylineSegments"]
        for i in range(4):
            seg.append(["NAME:PLSegment", "SegmentType:=", "Line", "StartIndex:=", i,
                        "NoOfPoints:=", 2])
        obj = ed.CreatePolyline(
            ["NAME:PolylineParameters", "IsPolylineCovered:=", True, "IsPolylineClosed:=", True,
             pts, seg, ["NAME:PolylineXSection", "XSectionType:=", "None",
                        "XSectionOrient:=", "Auto", "XSectionWidth:=", "0mm",
                        "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
                        "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
            cb_attrs(name, material))
        if obj and str(obj) != name:
            raise RuntimeError("Unexpected RZ object %s for %s" % (obj, name))

    for name, z in zip(foils, centers):
        rect(name, 4.475, 9.525, z-.035, z+.035, "PM_COPPER")
    rect("Core_Post", 0., 4., -1.6, 1.6, "PM_FERRITE")
    rect("Core_Return", 10.1, 11.6, -1.6, 1.6, "PM_FERRITE")
    rect("Core_Lower", 0., 11.6, -3.6, -1.6, "PM_FERRITE")
    rect("Core_Upper", 0., 11.6, 1.6, 3.6, "PM_FERRITE")
    cb_region(ed, True)
    edges = []
    # Maxwell supplies the r=0 regularity condition. Apply A_phi=0 elsewhere.
    for r, z in [(60,-120), (120,0), (60,120)]:
        result = ed.GetEdgeByPosition(["NAME:EdgeParameters", "BodyName:=", "Region",
            "XPosition:=", cb_mm(r), "YPosition:=", "0mm", "ZPosition:=", cb_mm(z)])
        try:
            edge = int(result)
        except (TypeError, ValueError):
            edge, = [int(x) for x in result]
        if edge <= 0 or edge in edges:
            raise RuntimeError("Could not locate distinct outer RZ edges")
        edges.append(edge)
    b.AssignVectorPotential(["NAME:Outer_A0", "Edges:=", edges, "Phase:=", "0deg",
                             "Value:=", "0", "CoordinateSystem:=", ""])


def cb_3d(ed, labels, foils, centers):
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
    for side, plate, wall in [("BOT",-3.6,-1.6), ("TOP",1.6,0.)]:
        core = "CORE_"+side
        cylinder(core, 11.6, plate, 2., "PM_FERRITE")
        cylinder("Post_"+side, 4., wall, 1.6, "PM_FERRITE")
        ring("Wall_"+side, 10.1, 11.6, wall, 1.6, "PM_FERRITE")
        ed.Unite(["NAME:Selections", "Selections:=", core+",Post_"+side+",Wall_"+side],
                 ["NAME:UniteParameters", "KeepOriginals:=", False])
    cb_region(ed, False)
    solids = foils + ["CORE_BOT", "CORE_TOP", "Region"]
    if (set(ed.GetObjectsInGroup("Solids") or []) != set(solids)
            or set(ed.GetObjectsInGroup("Sheets") or []) != set("Section_"+s for s in labels)):
        raise RuntimeError("Unexpected annular solids or terminal sheets")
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
        if solids is None:
            b.AssignCoil(["NAME:Coil_"+label, "Objects:=", [name], "Conductor number:=", "1",
                          "PolarityType:=", "positive"])
            b.AddWindingCoils(winding, ["Coil_"+label])
        else:
            b.AssignCoilTerminal(["NAME:CT_"+label, "Objects:=", ["Section_"+label],
                                  "Conductor number:=", "1", "Point out of terminal:=", False])
            b.AddWindingTerminals(winding, ["CT_"+label])
        log("%s  %.12g A peak  %.12g deg" % (winding, abs(amp), phase))
    vector = ["NAME:EddyEffectVector"]
    for obj in solids or foils:
        row = ["NAME:Data", "Object Name:=", obj, "Eddy Effect:=", obj in foils]
        if solids is not None:
            row.extend(["Displacement Current:=", False])
        vector.append(row)
    b.SetEddyEffect(["NAME:Eddy Effect Setting", vector])
    if solids is not None:
        b.SetCoreLoss([], False)
    raw = list(b.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    if any("winding" not in str(kinds.get("Source_"+s, "")).lower() for s in labels):
        raise RuntimeError("Maxwell did not register all eight control windings")


def build_control(project, spec, log):
    """Create one unsolved solid-foil control in a new project."""
    cb_check(spec)
    rz = spec["experiment"] != 8
    project.InsertDesign("Maxwell 2D" if rz else "Maxwell 3D", spec["design"], "AC Magnetic", "")
    d = project.SetActiveDesign(spec["design"])
    if rz:
        d.SetSolutionType("AC Magnetic", "about Z")
        if str(d.GetGeometryMode()).strip().lower() != "about z":
            raise RuntimeError("Maxwell 2D must be cylindrical about Z")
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
    if rz:
        cb_rz(ed, b, foils, spec["centers_mm"])
        solids = None
    else:
        solids = cb_3d(ed, labels, foils, spec["centers_mm"])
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
    setup = d.GetModule("AnalysisSetup")
    params = ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
              "MaximumPasses:=", spec["passes"], "MinimumPasses:=", spec["passes"],
              "MinimumConvergedPasses:=", 2, "PercentRefinement:=", 15,
              "PercentError:=", .1 if rz else .2, "SolveFieldOnly:=", False,
              "Frequency:=", "500000Hz", "HasSweepSetup:=", False]
    if not rz:
        params.extend(["SaveAllFields:=", True, "LossAdaptiveCtrl:=", "0"])
    setup.InsertSetup("AC Magnetic", params)
    if list(setup.GetSetups() or []) != ["Setup1"]:
        raise RuntimeError("Expected Setup1 only")
    ed.FitAll()
    return d


# Annular controls. Use the r4 SI report helpers, the experiment 12 RZ
# calculator convention and the experiment 13 positive-Y winding cuts.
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


def cr_field(fields, report, lib, rz, label, part, op, log):
    # Current is the planar integral through the cut in both solvers.
    # Only the axisymmetric heat integral uses the 2*pi*r factor.
    solution = lib["SOLUTION"]
    try:
        fields.CalcStack("clear")
        if part:
            fields.EnterQty("J")
            if op == "Dot":
                fields.EnterVector([0.,1.,0.] if rz else [1.,0.,0.])
            fields.CalcOp(op)
            fields.CalcOp(part)
            fields.EnterSurf(("Foil_" if rz else "Section_")+label)
            fields.CalcOp("Integrate")
        else:
            fields.EnterQty("OhmicLoss")
            fields.EnterVol("Foil_"+label)
            fields.CalcOp(op)
        if rz:
            value = cr_scalar(fields, "A" if part else "W", solution)
        else:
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
        # Positive phi points along +Y at the RZ plane and -X at the 3D cut.
        if part:
            return value if rz else -value
        if value < 0.:
            raise ValueError("Negative integrated loss")
        return 1000.*value
    finally:
        fields.CalcStack("clear")


def cr_report(report, lib, axis, log):
    # RZ has no Matrix1. Some builds only expose losses in an empty context.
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


def read_control(d, spec, native, log):
    """Read independent native total, adaptive history and per-foil fields."""
    lib = native["_FIELDS"]
    rz = spec["experiment"] in (6,7)
    if (spec["experiment"] not in (6,7,8) or
            d.GetName().split(";")[-1] != spec["design"] or
            d.GetDesignType() != ("Maxwell 2D" if rz else "Maxwell 3D") or
            native["simple"](d.GetSolutionType()) not in
            ("acmagnetic","eddycurrent","acmagnetictomega","eddycurrenttomega") or
            (rz and native["simple"](d.GetGeometryMode()) not in ("aboutz","cylindricalaboutz","rz")) or
            list(d.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]):
        raise ValueError("Unexpected control design, solver, geometry mode or setup")
    editor = d.SetActiveEditor("3D Modeler")
    if editor.GetActiveCoordinateSystem() != "Global" or native["simple"](editor.GetModelUnits()) != "mm":
        raise ValueError("Expected Global coordinates and mm")
    labels = ["L%02d" % n for n in spec["layers"]]
    boundary = d.GetModule("BoundarySetup")
    raw = list(boundary.GetExcitations() or [])
    types = dict(zip(raw[::2],raw[1::2]))
    if any("winding" not in native["simple"](types.get("Source_"+s,"")) for s in labels):
        raise ValueError("Missing a control foil winding")
    data = dict(total_mW=None, history_mW=[], foil_mW=[], currents=[], heat_source=[],
                flags=[], loss_weight=None)
    def warn(message):
        data["flags"].append(message)
        log("CHECK "+message)
    for label in labels:
        body = "Foil_"+label
        if native["state"](boundary,"GetEddyEffect",body) is False:
            warn("Eddy effect disabled on "+body)
        if not rz and native["state"](boundary,"GetDisplacementCurrent",body) is True:
            warn("Displacement current enabled on "+body)
    if not rz:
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
            for op in (("Dot","ScalarY","ScalarPhi") if rz else ("Dot","ScalarX")):
                try:
                    current = [cr_field(fields,report,lib,rz,label,part,op,log)
                               for part in ("Real","Imag")]
                    break
                except Exception as exc:
                    log("%s section current via %s unavailable. %s" % (label,op,exc))
        if current is None:
            warn("No signed section current on "+label)
        if fields is not None:
            op = "RZIntegrate" if rz else "Integrate"
            try:
                heat = cr_field(fields,report,lib,rz,label,None,op,log)
                source = "OhmicLoss "+op
            except Exception as exc:
                log("%s %s unavailable. %s" % (label,op,exc))
        if heat is None:
            heat = cr_winding_loss(report,lib,label)
            if heat is not None:
                source = "SolidLoss(Source_"+label+")"
            elif rz and fields is not None:
                try:
                    heat = cr_field(fields,report,lib,True,label,None,"Integrate",log)
                    source = "OhmicLoss Integrate"
                except Exception as exc:
                    log("%s generic heat integral unavailable. %s" % (label,exc))
        if heat is None or heat <= 0.:
            warn("No positive copper heat on "+label)
        data["foil_mW"].append(heat)
        data["heat_source"].append(source)
        data["currents"].append(current)
        log("%s peak A %s, mW %s via %s" % (label,current,heat,source))
    # Require an independent sum check before accepting geometry-dependent
    # Integrate in RZ. A planar volume density integral is not a power.
    heat = data["foil_mW"]
    if rz and "OhmicLoss Integrate" in data["heat_source"] and (
            not data["total_mW"] or None in heat or abs(sum(heat)/data["total_mW"]-1.) > .001):
        warn("Cannot verify the 2D generic heat integral against total SolidLoss.")
        for i, source in enumerate(data["heat_source"]):
            if source == "OhmicLoss Integrate":
                heat[i] = None
    return data


# Native PCB calls parallel the original r4 setup. The old reader requires
# zero weight. Set the requested value on insertion and check it separately.
def build_pcb(project, spec, geom, native, log):
    """Insert one native PCB design into a new project managed by the launcher."""
    design_name = spec["design"]
    drives = native["_inputs"](spec, geom)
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
        "LossAdaptiveCtrl:=", "%g"%spec["weight"]])
    log("Requested %d passes, 15%% refinement, 0.2%% energy target and LossAdaptiveCtrl=%g." % (passes,spec["weight"]))
    d.GetModule("MaxwellParameterSetup").AssignMatrix(["NAME:Matrix1", entries])
    native["_verify"](d, spec, geom, drives, log)
    return d


def read_pcb(d, spec, geom, native, log):
    """Retain independent channels even if one region or report is unavailable."""
    drives = native["_inputs"](spec, geom)
    ed = native["_verify"](d, spec, geom, drives, log)
    lib = native["_FIELDS"]
    result = dict(total_mW=None, R_mohm=None, L_uH=None, ports=None, history_mW=[],
                  flags=[], slab_mW=[])
    def flag(msg):
        result["flags"].append(msg)
        log("CHECK "+msg)
    report = d.GetModule("ReportSetup")
    try:
        result["total_mW"] = next(iter(lib["_solid"](report,"Freq",log).values()))
    except Exception as exc:
        flag(u"LastAdaptive SolidLoss unavailable. %s"%exc)
    try:
        history = lib["_solid"](report,"Pass",log)
        result["history_mW"] = [[i,history[i]] for i in sorted(history)]
    except Exception as exc:
        flag(u"SolidLoss history unavailable. %s"%exc)
    try:
        result["R_mohm"],result["L_uH"] = lib["matrix"](d,[a[1] for a in drives],log)
    except Exception as exc:
        flag(u"Matrix1 unavailable. %s"%exc)
    try:
        result["ports"] = native["_ports"](d, ed, spec, geom, log, flag)
    except Exception as exc:
        flag(u"Signed lead currents unavailable. %s"%exc)

    def heat(body, slab):
        return lib["power_or_cut"](d,body,geom["SIGMA_CU"],slab)
    board = geom["BOARD_Z_MM"]
    for key, low, high in (("whole_mW",None,None),("pcb_mW",0.,board),
                           ("leads_mW",board,geom["WALL_Z_MM"])):
        result[key] = []
        for body in spec["names"]:
            value = None
            try:
                if low is None:
                    value = heat(body,None)
                else:
                    with lib["volume"](ed,low,high,box=geom["REGION_MM"]) as slab:
                        value = heat(body,slab)
                log("%s %s %.12g mW"%(body,key,value))
            except Exception as exc:
                flag(u"%s %s unavailable. %s"%(body,key,exc))
            result[key].append(value)
    # These are 70 um slices of the united winding, including same-body
    # via and land metal at that height. They do not partition all board heat.
    for idx,z in enumerate(spec["centers_mm"]):
        mid = .5*board + z
        body = spec["names"][int(idx>=4)]
        value = None
        try:
            with lib["volume"](ed,mid-.035,mid+.035,box=geom["REGION_MM"]) as slab:
                value = heat(body,slab)
        except Exception as exc:
            flag(u"L%02d slice unavailable. %s"%(spec["layers"][idx],exc))
        result["slab_mW"].append(value)
    return result


def pct(value, base):
    if value is None or base is None or abs(base)<1.e-12:
        return None
    return 100.*(value-base)/abs(base)


def grade(c, spec, data):
    e = spec["experiment"]
    issues = list(data["flags"])
    total = data["total_mW"]
    if spec["weight"] is not None:
        for field in ("weight_before","loss_weight"):
            v = data.get(field)
            if v is not None and abs(v-spec["weight"])>1.e-8:
                issues.append("Loss control mismatch at "+field)
            elif v is None and e==10:
                issues.append("Cannot verify loss control at "+field)
    if e==9:
        faces = data.get("seed_faces") or []
        if len(faces)!=4 or len(set(faces))!=4 or min(faces)<=0:
            issues.append("InterfaceDepth assignment unavailable.")
    if e>=9:
        slices = data["slab_mW"]
        if len(slices)!=8 or any(v is None or not 0.<v<float("inf") for v in slices):
            issues.append("Expected eight positive, finite winding slice losses.")
        else:
            # A slice can include lands or barrels at the foil height, but
            # these disjoint subsets cannot contain more than the board.
            for i, name in enumerate(spec["names"]):
                board = data["pcb_mW"][i]
                if board is not None and sum(slices[4*i:4*i+4])>1.02*board:
                    issues.append(name+" slice sum exceeds winding PCB loss by over 2%.")
        result = c["SCORE"](spec,dict(data,flags=issues))
        issues = list(result["issues"])
        result["studio_grade"] = result["status"]
        drift = result["pass_drift_pct"]
    else:
        result = dict(studio_grade="",missed=[])
        turns = data["currents"]
        heat = data["foil_mW"]
        if total is None or total<=0.:
            issues.append("No positive native copper loss.")
        elif len(heat)!=8 or any(x is None or x<=0 for x in heat) or abs(sum(heat)/total-1.)>.001:
            issues.append("Check foil heat closure to 0.1%.")
        if len(turns)!=8 or None in turns:
            issues.append("Incomplete foil currents.")
        else:
            # An arbitrary common phase includes global polarity reversal.
            # Never fix an individual winding sign.
            actual = [complex(*v) for v in turns]
            target = [complex(*v) for v in spec["currents"]]
            dot = sum(x.conjugate()*y for x,y in zip(actual,target))
            rotate = dot/abs(dot) if dot else 1.+0j
            result["aligned_A"] = [[v.real,v.imag] for v in (x*rotate for x in actual)]
            peak = max(abs(x*rotate-y) for x,y in zip(actual,target))
            result["max_drive_error_A"] = peak
            if peak>.02:
                issues.append("Foil current residual exceeds 20 mA peak.")
        h = data["history_mW"]
        drift = None
        if ([v[0] for v in h]!=list(range(1,spec["passes"]+1)) or
                any(v[1]<=0 for v in h)):
            issues.append("Check pass history.")
        else:
            drift = max(abs(pct(h[i][1],h[i-1][1])) for i in (-1,-2))
            if drift>.5:
                issues.append("Final SolidLoss step exceeds 0.5%.")
            if total and abs(pct(h[-1][1],total))>.01:
                issues.append("LastAdaptive differs from final pass by over 0.01%.")
    result.update(status="REVIEW" if issues else "READ", issues=issues, pass_drift_pct=drift)
    return result


def write_job(c, folder, spec, data, check):
    csv = c["csv"]
    history = data["history_mW"]
    if spec["experiment"]>=9:
        c["write_metrics"](folder,spec,data,check)
        ports = data["ports"] or [None,None]
        aligned = check.get("aligned_A") or [None,None]
        csv(join(folder,"ports.csv"),[["winding","target_re_A","target_im_A","raw_re_A",
                "raw_im_A","aligned_re_A","aligned_im_A"]]+[
            [name]+spec["ports"][i]+list(ports[i] or [None,None])+list(aligned[i] or [None,None])
            for i,name in enumerate(spec["names"])])
        csv(join(folder,"slices.csv"),[["layer","body","winding_slice_mW"]]+[
            ["L%02d"%layer, spec["names"][int(i>=4)], data["slab_mW"][i]]
            for i,layer in enumerate(spec["layers"])])
    else:
        csv(join(folder,"solid_loss_by_pass.csv"),[["pass","SolidLoss_mW"]]+history)
        rows = [["layer","center_mm","target_re_A","target_im_A","raw_re_A","raw_im_A",
                 "aligned_re_A","aligned_im_A","native_mW","reference_mW","delta_pct","heat_source"]]
        for i,n in enumerate(spec["layers"]):
            heat = data["foil_mW"][i]
            ref = spec["foil_mW"][i]
            rows.append(["L%02d"%n,spec["centers_mm"][i]]+spec["currents"][i]+
                        (data["currents"][i] or [None,None])+
                        check.get("aligned_A",[[None,None]]*8)[i]+
                        [heat,ref,pct(heat,ref),data["heat_source"][i]])
        csv(join(folder,"foils.csv"),rows)
    lines = [u"%s  %s  %s"%(label(spec["experiment"],spec["case"]),LABELS[spec["experiment"]],check["status"]),
             "Native total (mW) %s   Final drift (%%) %s"%(data["total_mW"],check["pass_drift_pct"]),
             "Max current residual (A peak) %s"%check.get("max_drive_error_A"),
             "Loss weight requested / pre-solve / post-solve  %s / %s / %s"%
             (spec["weight"],data.get("weight_before"),data.get("loss_weight"))]
    if spec["experiment"]>=9:
        lines += ["", "Studio comparison   "+check["studio_grade"],check["summary"]]
    else:
        lines += ["Annular FEM reference (mW) %s   Maxwell difference (%%) %s"%
                  (spec["total_mW"],pct(data["total_mW"],spec["total_mW"]))]
        lines += [u"REVIEW  "+s for s in check["issues"]]
    output = join(folder,"summary.txt")
    c["write"](output,u"\n".join(lines)+u"\n")
    return output


def make_adapter(c, native, spec, parent):
    """Plug mesh-study build and read into 04's guarded solve/save workflow."""
    def manifest(root):
        saved = c["load"](join(root,"case.json"))
        if (saved!=json.loads(json.dumps(spec,allow_nan=False)) or
                c["canonical"](dirname(root))!=c["canonical"](parent) or
                not re.match(r"^"+spec["case"]+r"_OPP_[0-9a-f]{8}\Z",basename(root))):
            raise ValueError("Mismatched job, study version or project path")
        return saved

    def build(desktop, root, s, log):
        if s!=spec:
            raise ValueError("Unexpected job")
        path = join(root,basename(root)+".aedt")
        if os.path.exists(path):
            raise ValueError("Expected a fresh project folder")
        c["save"](join(root,"case.json"),s)
        project = desktop.NewProject()
        if not project or project.SaveAs(path,False) is False:
            raise RuntimeError("Failed to create project")
        if (project.GetName()!=basename(root) or
                c["canonical"](project.GetPath())!=c["canonical"](root)):
            raise ValueError("Unexpected project path")
        e = s["experiment"]
        if e<9:
            d = build_control(project,s,log)
        else:
            geom = c["geometry"](s)
            d = build_pcb(project,s,geom,native,log)
        evidence = dict(weight_before=None, seed_faces=[])
        if e==9:
            evidence["seed_faces"] = interface_seed(d,s,geom,log)
        project.SetActiveDesign(s["design"])
        d = c["active"](desktop,root,s)
        if project.Save() is False:
            raise RuntimeError("Unable to save for validation")
        if int(d.ValidateDesign())!=1:
            for msg in desktop.GetMessages(project.GetName(),s["design"],2) or []:
                log(msg)
            raise ValueError("Maxwell validation failed")
        if project.Save() is False:
            raise RuntimeError("Unable to save validated design")
        if e>=8:
            evidence["weight_before"] = check_weight(d,s,log)
        c["save"](join(root,"controls.json"),evidence)

    def read(d, s, folder, log):
        exports = []
        for op,args in [("ExportConvergence",("Setup1","",join(folder,"setup.conv"))),
                        ("ExportMeshStats",("Setup1","",join(folder,"mesh.ms"),False))]:
            try:
                if getattr(d,op)(*args) is False:
                    raise ValueError("rejected")
                if not isfile(args[2]) or not os.path.getsize(args[2]):
                    raise ValueError("missing or empty export")
                exports.append(basename(args[2]))
            except Exception as exc:
                log(u"Optional %s unavailable. %s"%(op,exc))
        if s["experiment"]<9:
            data = read_control(d,s,native,log)
        else:
            data = read_pcb(d,s,c["geometry"](s),native,log)
        data.update(c["load"](join(dirname(folder),"controls.json")))
        data["exports"] = exports
        if s["experiment"]>=9:
            data["loss_weight"] = read_weight(d,log)
        check = grade(c,s,data)
        output = write_job(c,folder,s,data,check)
        record = dict(spec=s,project=basename(dirname(folder)),folder=basename(folder),
                      time=time.time(),data=data)
        c["save"](join(folder,"result.json"),record)
        return output,check["status"],None

    return dict(c, build=build, check_manifest=manifest, read=read,
                SCORE=lambda s,data: grade(c,s,data))


def reusable(adapter, path, log):
    found = []
    for name in os.listdir(path):
        root = join(path,name)
        if not isfile(join(root,"case.json")):
            continue
        try:
            spec = adapter["check_manifest"](root)
            for sub in os.listdir(root):
                f = join(root,sub,"result.json")
                if not sub.startswith("read_") or not isfile(f):
                    continue
                rec = adapter["load"](f)
                json.dumps(rec,allow_nan=False)
                if rec["spec"]!=spec or (rec["project"],rec["folder"])!=(name,sub):
                    raise ValueError("Mismatched read")
                if not isinstance(rec["time"],float) or rec["time"]<=0:
                    raise ValueError("Missing read timestamp")
                rec["grade"] = adapter["SCORE"](spec,rec["data"])
                found.append(rec)
        except Exception as exc:
            log(u"CHECK Ignoring %s. %s"%(name,exc))
    if found:
        best = max(found,key=lambda r:r["time"])
        if best["grade"]["status"]=="READ":
            return best


def metrics(rec):
    d,s = rec["data"], rec["spec"]
    values = {"total_mW":d["total_mW"]}
    if s.get("experiment",9)<9:
        for n,mw in zip(s["layers"],d["foil_mW"]):
            values["L%02d_mW"%n] = mw
        for i,name in enumerate(s["names"]):
            group = d["foil_mW"][4*i:4*i+4]
            values[name+"_mW"] = sum(group) if None not in group else None
    else:
        for n,mw in zip(s.get("layers",[]),d.get("slab_mW",[])):
            values["L%02d_slice_mW"%n] = mw
        for key in ("pcb_mW","leads_mW","whole_mW"):
            vv = d.get(key) or [None,None]
            for name,v in zip(s["names"],vv):
                values[name+"_"+key] = v
            if key!="whole_mW":
                values[key] = sum(vv) if None not in vv else None
        for prefix,unit in [("R","mohm"),("L","uH")]:
            matrix = d.get(prefix+"_"+unit)
            if matrix:
                for i,j in [(0,0),(0,1),(1,1)]:
                    values["%s%d%d_%s"%(prefix,i+1,j+1,unit)] = matrix[i][j]
                if prefix=="L":
                    values["L_OPP_nH"] = 1000.*(matrix[0][0]-2.*(matrix[1][0]+matrix[0][1])+4.*matrix[1][1])
    return values


def comparisons(records):
    rows = [["case","base","test","metric","base_value","test_value","change_pct","qualification"]]
    for code in ("X01","X02"):
        for a,b in [(6,7),(7,8),(0,9),(0,10),(9,10)]:
            left,right = records.get((a,code)),records.get((b,code))
            if not left or not right:
                continue
            reasons = []
            for r in (left,right):
                if r["grade"]["status"]=="REVIEW":
                    reasons.append("REVIEW")
                exp = r["spec"].get("experiment",0)
                if (exp not in (6,7) and (r["data"].get("loss_weight") is None or
                        (exp and r["data"].get("weight_before") is None))):
                    reasons.append("weight unknown")
            if 9 in (a,b):
                reasons.append("check seed coverage")
            if a==9:
                reasons.append("both seed and weight change")
            if b==8:
                reasons.append("different far boundaries")
            v,w = metrics(left),metrics(right)
            for m in sorted(set(v).intersection(w)):
                delta = pct(w[m],v[m])
                note = " / ".join(sorted(set(reasons)))
                if delta is None:
                    note = "unavailable"
                elif abs(delta)>=1.:
                    note = ("change >=1% "+note).strip()
                rows.append([code,"E%02d"%a if a else "overnight p12","E%02d"%b,m,v[m],w[m],delta,note])
    return rows


def comparison_summary(rows):
    """Keep data quality, mesh sensitivity and model error separate."""
    lines = ["", "Relative change in measured loss (test minus base, % of base)"]
    for code,base,test,metric,v,w,delta,note in rows[1:]:
        if metric not in ("total_mW","pcb_mW"):
            continue
        change = "--" if delta is None else "%+.4f%%"%delta
        lines.append("%s   %s to %s   %s   %s   %s"%(code,base,test,metric,change,note))
    lines += ["", "RZ refinement check   E06 to E07   target below 1% for total and each foil"]
    for code in ("X01","X02"):
        pair = [r for r in rows[1:] if r[:3]==[code,"E06","E07"] and
                (r[3]=="total_mW" or r[3].startswith("L"))]
        if len(pair)!=9 or any(r[6] is None or "REVIEW" in r[7] for r in pair):
            lines.append(code+"   INCOMPLETE or REVIEW")
            continue
        worst = max(pair,key=lambda r:abs(r[6]))
        state = "BELOW 1%" if abs(worst[6])<1. else "REFINE"
        lines.append("%s   %s   largest change %+.4f%% on %s"%(code,state,worst[6],worst[3]))
    return lines


def snapshot(c, runner, out, rows, records, state, log):
    """Publish only complete files. Keep generated projects and raw logs private."""
    stage = tempfile.mkdtemp(prefix="report_",dir=out)
    try:
        cols = ["job","status","action","seconds","project","read_folder","detail"]
        c["csv"](join(stage,"status.csv"),[cols]+[[r[k] for k in cols] for r in rows])
        table = [["job","source","quality","studio_grade","total_mW","drift_pct",
                  "weight_requested","weight_before","weight_after","max_current_error_A",
                  "ring_reference_mW","ring_error_pct","mesh_stats","convergence"]]
        lines = ["PM mesh study   "+state+"   "+runner["stamp"](), "Series "+SERIES+"   500 kHz   100 C   OPP",
                 "READ means extraction checks passed. REVIEW requires inspection.",
                 "Studio grades only apply to full PCBs. See comparisons.csv for mesh changes.",
                 "Seed coverage requires Mesh Feedback. Unknown weights cannot establish a loss-control effect.",
                 "","Job       Quality   Total mW       Studio PCB grade"]
        for e,code in sorted(records):
            rec = records[e,code]
            s,d,g = rec["spec"],rec["data"],rec["grade"]
            key = label(e,code) if e else "p12_"+code
            sub = join(stage,key)
            os.mkdir(sub)
            if e:
                write_job(c,sub,s,d,g)
                c["save"](join(sub,"mesh.json"),dict(experiment=e,passes=s["passes"],
                         length_mm=s.get("length_mm"),seed_face_ids=d.get("seed_faces"),
                         seed_depth_mm=.030 if e==9 else None,seed_layers=3 if e==9 else None,
                         seed_surface_max_mm=.25 if e==9 else None,
                         weight_requested=s["weight"],weight_before=d.get("weight_before"),
                         weight_after=d.get("loss_weight")))
                src = join(out,key,rec["project"],rec["folder"])
            else:
                c["write_metrics"](sub,s,d,g)
                src = join(c["series_path"](SERIES,12),rec["project"],rec["folder"])
            for filename in ("mesh.ms","setup.conv"):
                try:
                    path = join(src,filename)
                    if isfile(path) and os.path.getsize(path)>0:
                        shutil.copyfile(path,join(sub,filename))
                except Exception as exc:
                    log(u"CHECK Cannot include %s for %s. %s"%(filename,key,exc))
            studio = g.get("studio_grade",g["status"])
            table.append([key,rec["project"]+"/"+rec["folder"],g["status"] if e else "baseline",studio,
                          d["total_mW"],g["pass_drift_pct"],s.get("weight",0.),d.get("weight_before"),
                          d.get("loss_weight"),g.get("max_drive_error_A"),s.get("total_mW"),
                          pct(d["total_mW"],s.get("total_mW")),isfile(join(sub,"mesh.ms")),
                          isfile(join(sub,"setup.conv"))])
            lines.append("%-9s %-9s %-14s %s"%(key,table[-1][2],d["total_mW"],studio))
        changes = comparisons(records)
        lines += comparison_summary(changes)
        lines += [""]+[u"%s  %s  %s"%(r["job"],r["status"],r["detail"]) for r in rows]
        for code in ("X01","X02"):
            if (0,code) not in records:
                lines.append("Missing usable series A p12 OPP baseline for "+code)
        c["write"](join(stage,"overview.txt"),u"\n".join(lines)+u"\n")
        c["csv"](join(stage,"results.csv"),table)
        c["csv"](join(stage,"comparisons.csv"),changes)
        tmp = join(stage,"reports.tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED) as z:
            for root,dirs,files in os.walk(stage):
                for f in sorted(files):
                    full = join(root,f)
                    if full!=tmp:
                        z.write(full,os.path.relpath(full,stage).replace(os.sep,"/"))
        for f in ["status.csv","overview.txt","results.csv","comparisons.csv"]:
            try:
                runner["publish"](join(stage,f),join(out,f))
            except Exception as exc:
                log(u"CHECK See ZIP for updated %s. %s"%(f,exc))
        dest = join(out,"reports.zip")
        try:
            runner["publish"](tmp,dest)
        except Exception:
            if state=="IN PROGRESS":
                log("CHECK reports.zip busy. Will retry.")
                return None
            dest = join(out,"reports_"+uuid.uuid4().hex[:8]+".zip")
            os.rename(tmp,dest)
        return dest
    finally:
        shutil.rmtree(stage,ignore_errors=True)


def execute(desktop, c, native, runner, out):
    def log(msg):
        line = u"%s   %s"%(runner["stamp"](),msg)
        runner["append_log"](desktop,c,join(out,"mesh_study.log"),line)
        runner["message"](desktop,0,line)
    log("Starting mesh study 06-10. Series "+SERIES)
    records = {}
    original = c["series_path"](SERIES,12)
    if isdir(original):
        for key, rec in c["latest"](original,log).items():
            if (key[0] in ("X01","X02") and key[1]=="OPP" and
                    rec["status"] in ("PASS","MISS")):
                records[0,key[0]] = rec
    rows = [dict(run=i+1,job=label(e,code),status="PENDING",action="",project="",
                 read_folder="",detail="",seconds="") for i,(e,code) in enumerate(JOBS)]
    def publish(state):
        try:
            return snapshot(c,runner,out,rows,records,state,log)
        except Exception:
            log(u"CHECK Snapshot unavailable. Individual reports retained. "+traceback.format_exc())
    def update():
        try:
            cols = ["job","status","action","seconds","project","read_folder","detail"]
            c["csv"](join(out,"status.csv"),[cols]+[[r[k] for k in cols] for r in rows])
        except Exception as exc:
            log(u"CHECK Live status unavailable. %s"%exc)
    pending = {}
    for row,key in zip(rows,JOBS):
        try:
            spec = job_spec(c,*key)
            if spec["experiment"]<9:
                cb_check(spec)
            c["check_inputs"](spec)
            # Normalize floats through the same local JSON writer used by r4.
            spec = json.loads(json.dumps(spec,allow_nan=False))
            path = join(out,row["job"])
            if not isdir(path):
                os.makedirs(path)
            adapter = make_adapter(c,native,spec,path)
            rec = reusable(adapter,path,log)
            if rec:
                records[key] = rec
                row.update(status="READ",action="SKIP",project=rec["project"],read_folder=rec["folder"])
            else:
                pending[key] = (spec,path,adapter)
        except Exception as exc:
            row.update(status="ERROR",action="INPUTS",detail=u"%s"%exc)
            log(row["job"]+" preflight failed. "+traceback.format_exc())
    log("Preflight complete. %d jobs pending."%len(pending))
    update()
    publish("STARTED")
    for row,key in zip(rows,JOBS):
        if isfile(join(HERE,"STOP.txt")):
            break
        if key not in pending:
            continue
        spec,path,adapter = pending[key]
        row.update(status="RUNNING",action="BUILD")
        start = time.time()
        def stage(msg):
            prefix = "%d/9 " % row["run"]
            tail = msg[len(prefix):] if msg.startswith(prefix) else msg
            log(u"%d/10 %s %s"%(row["run"],row["job"],tail))
        try:
            record = runner["one"](desktop,adapter,path,spec,row,update,stage)
            records[key] = record
            row.update(status=record["status"],detail=u" | ".join(record["grade"]["issues"]))
        except Exception as exc:
            row.update(status="ERROR",detail=u" ".join((u"%s"%exc).split())[:300])
            stage(row.pop("_trace",None) or traceback.format_exc())
        row["seconds"] = round(time.time()-start,1)
        stage(u"%s  %.1f s  %s"%(row["status"],row["seconds"],row["detail"]))
        update()
        publish("IN PROGRESS")
    state = "STOPPED" if any(r["status"]=="PENDING" for r in rows) else "FINISHED"
    archive = publish(state)
    counts = "  ".join("%s %d"%(status,sum(r["status"]==status for r in rows))
                       for status in ("READ","REVIEW","ERROR","PENDING"))
    log(state+"  "+counts)
    runner["message"](desktop,1 if not archive or any(r["status"]!="READ" for r in rows) else 0,
                      state+"  "+counts+"  "+(archive or "CHECK individual results in "+out))
    return out


def run(desktop):
    runner = runpy.run_path(join(HERE,"04_run_overnight.py"))
    if "preflight" not in runner or "one" not in runner:
        raise ValueError("Use the complete PM Extreme revision 4 kit.")
    with runner["queue_lock"](join(HERE,"overnight.lock")):
        if isfile(join(HERE,"STOP.txt")):
            runner["message"](desktop,1,"STOP.txt present. Remove it and run 06 to resume.")
            return None
        c = runpy.run_path(join(HERE,"campaign.py"))
        native = runpy.run_path(join(HERE,"native.py"))
        if not all(k in c for k in ("check_inputs","checked_design","write_metrics")):
            raise ValueError("Restore the matching r4 campaign.py.")
        out = join(dirname(c["series_path"](SERIES,12)),"mesh_06_10")
        if not isdir(out):
            os.makedirs(out)
        return execute(desktop,c,native,runner,out)


if __name__=="__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        run(oDesktop)
    except Exception:
        oDesktop.AddMessage("","",2,u"Mesh study stopped. "+traceback.format_exc())
        raise
