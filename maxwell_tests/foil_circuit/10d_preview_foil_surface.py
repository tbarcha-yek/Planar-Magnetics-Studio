# -*- coding: utf-8 -*-
"""PM_FWX_01 S1, 500 kHz. Experiment 10d, initial mesh only.

Place beside 02_read_foil_results_retry.py from test 10 in a writable folder.
Activate the original saved Foils_188a98455a86 with 3.211801594 mW solid loss
in Maxwell 3D. Use Tools > Run Script. Keep the 01 builder in the original
project folder or here for the copper and core checks.

Compared with 10c, change only the surface triangle limit from 0.50 mm
to 0.25 mm on the four broad faces. Keep three graded layers over 30 um
per face in continuous 70 um copper. No setup edits or field solve.

Review Model Analysis > Mesh Feedback > Classic skin depth seeding report.
Read the layer number in Mesh Issue Description. Inspect both XZ sections.
Plot creation is optional. If LastAdaptive is unavailable, view the initial
mesh manually on the copy. Review the mesh size before any later solution.
"""
from __future__ import division

import io
import os
import re
import runpy
import shutil
import tempfile
import traceback
from os.path import join

DESIGN = "Foils_188a98455a86"
SETUP = "Setup1"
OP = "PM10_EndFoils"
BODIES = ("Foil_L01", "Foil_L11")
Z_MM = (("1.970mm", "2.040mm"), ("0.000mm", "0.070mm"))
READER = "02_read_foil_results_retry.py"
BUILDER = "01_build_foil_circuit.py"
BASELINE_MW = 3.211801594
# The cap applies to the four selected broad faces only.
SURFACE_LIMIT = "0.25mm"
SEED_DEPTH = "0.030mm"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def norm(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def project_path(project):
    return norm(join(project.GetPath(), project.GetName() + ".aedt"))


def designs(project):
    return sorted(n.split(";")[-1] for n in project.GetTopDesignList())


def active(desktop, expected, check_design=True):
    p = desktop.GetActiveProject()
    require(p and project_path(p) == norm(expected),
            "Active project does not match " + expected)
    if check_design:
        d = p.GetActiveDesign()
        require(d and d.GetName().split(";")[-1] == DESIGN,
                "Activate the 3D field design " + DESIGN)
    return p


def duplicate(desktop, source, folder, log):
    original = project_path(source)
    names = designs(source)
    require(DESIGN in names and "Foil_Circuit" in names,
            "Expected both the field and Maxwell Circuit designs.")
    new_name = os.path.basename(folder)
    archive = join(folder, "source.aedtz")
    path = join(folder, new_name + ".aedt")
    require(norm(path) != original and not os.path.exists(path),
            "Expected an unused project path.")
    active(desktop, original)
    # Include external files, exclude mesh and results. Never SaveAs the open source.
    source.SaveProjectArchive(archive, True, False, [], "")
    require(os.path.getsize(archive) > 0, "Empty project archive.")
    desktop.RestoreProjectArchive(archive, path, False, True)
    require(os.path.getsize(path) > 0, "No restored project.")
    desktop.SetActiveProject(new_name)
    copy = active(desktop, path, False)
    require(designs(copy) == names, "The restored design list differs from the source.")
    copy.SetActiveDesign(DESIGN)
    active(desktop, path)
    log("Restored without solutions  " + path)
    return copy, path


def key(label):
    return re.sub("[^a-z0-9]", "", (u"%s" % label).lower())


def stored_control(path, log):
    """Advisory only. Some versions expose a text record even when the UI is gated."""
    pattern = re.compile(br'''^\s*LossAdaptiveCtrl\s*=\s*['"]?([0-9.+\-Ee]+)['"]?\s*$''')
    hits = []
    try:
        with open(path, "rb") as stream:
            for line in stream:
                match = pattern.match(line)
                if match:
                    hits.append(float(match.group(1)))
    except Exception as exc:
        log(u"Saved setting unavailable  %s" % exc)
    if len(hits) == 1 and 0 <= hits[0] <= 1:
        log("Single saved LossAdaptiveCtrl record = %g (file hint only)" % hits[0])
        return hits[0]
    log("No unique text record for LossAdaptiveCtrl. No saved value inferred.")
    return None


def inspect_setup(design, stage, log):
    """Return the actual exposed property and a snapshot of visible controls."""
    watch = ("frequency", "adaptivefrequency", "maximumnumberofpasses",
             "maximumpasses", "minimumpasses", "minimumnumberofpasses",
             "minimumconvergedpasses", "percentrefinement", "percenterror",
             "saveallfields", "hassweepsetup", "useiterativesolver", "enabled",
             "usehighordershapefunc", "solvematrixatlast", "solvefieldonly",
             "percentrefinementperpass", "minimumnumberofconvergedpasses",
             # Display names exposed by Maxwell 2026 R1.4.
             "Frequency Setup", "Max. Number of Passes", "Min. Number of Passes",
             "Min. Converged Passes", "Percent Refine", "Use higher order shape functions",
             "Use Nonlinear Iteration", "Smooth BH Curve")
    keys = set(key(x) for x in watch)
    loss_keys = ("lossadaptivectrl", "lossadaptivecontrol")
    try:
        setup = design.GetChildObject("Analysis").GetChildObject(SETUP)
        names = list(setup.GetPropNames() or [])
    except Exception as exc:
        log(u"%s setup properties unavailable  %s" % (stage, exc))
        setup, names = None, []
    props = {}
    field, value = None, None
    for name in names:
        k = key(name)
        if k not in keys and k not in loss_keys:
            continue
        try:
            raw = setup.GetPropValue(name)
        except Exception as exc:
            log(u"%s unreadable %s  %s" % (stage, name, exc))
            continue
        if k in loss_keys:
            require(field is None, "Ambiguous loss control on Setup1.")
            try:
                value = float(raw)
            except (TypeError, ValueError):
                log(u"Unrecognized LossAdaptiveCtrl value %s" % raw)
                continue
            require(0 <= value <= 1, "Unexpected LossAdaptiveCtrl range.")
            field = name
        else:
            if raw is None:
                log(u"%s no value for %s. Compare manually." % (stage, name))
                continue
            props[k] = u"%s" % raw
    log(u"%s  LossAdaptiveCtrl=%s  %s" %
        (stage, "UNKNOWN (not exposed)" if value is None else value, sorted(props.items())))
    if value is None:
        log(u"Visible Setup1 property names  %s" % names)
    return setup, field, value, props


def compare_setup(before, now, expected):
    for name, value in before[3].items():
        require(now[3].get(name) == value, "Setup1 changed or lost property " + name)
    if expected is not None:
        require(now[2] is not None and abs(now[2] - expected) < 1.e-9,
                "LossAdaptiveCtrl readback failed. Expected %s, got %s." %
                (expected, now[2]))


def broad_faces(editor, log):
    faces = []
    for body, levels in zip(BODIES, Z_MM):
        members = set(int(i) for i in editor.GetFaceIDs(body))
        for z in levels:
            # Two points safely inside the annulus, clear of rims and terminals.
            hits = [int(editor.GetFaceByPosition([
                "NAME:FaceParameters", "BodyName:=", body,
                "XPosition:=", x, "YPosition:=", y, "ZPosition:=", z]))
                for x, y in (("6mm", "2mm"), ("-6mm", "-2mm"))]
            fid = hits[0]
            require(fid > 0 and fid == hits[1] and fid in members and fid not in faces,
                    "Cannot uniquely identify the broad face of %s at %s" % (body, z))
            faces.append(fid)
            log("%s  z=%s  face=%d" % (body, z, fid))
    return faces


def assignment(mesh, op):
    try:
        ids = mesh.GetAssignment(op)
    except Exception:
        ids = mesh.GetMeshOpAssignment(op)
    return set(int(i) for i in (ids or []))


def mesh_names(mesh, kind, log):
    try:
        names = sorted(mesh.GetOperationNames(kind) or [])
        log(u"%s operations  %s" % (kind, names))
        return names
    except Exception as exc:
        log(u"Cannot enumerate %s operations  %s" % (kind, exc))
        return None


def seed(mesh, editor, log):
    faces = broad_faces(editor, log)
    existing = mesh_names(mesh, "Skin Depth Based", log)
    require(existing is not None, "Cannot verify existing skin-depth assignments on the copy.")
    for op in existing:
        require(op != OP and not assignment(mesh, op).intersection(faces),
                "Existing skin-depth seed on the target faces. Use the original project.")
    # The two requested depths end 10 um apart inside the same 70 um foil.
    log("Request 3 graded layers over " + SEED_DEPTH + " per face. Surface limit " + SURFACE_LIMIT)
    log("Nominal separation between innermost target planes is 10 um. Copper remains continuous.")
    mesh.AssignSkinDepthOp(["NAME:" + OP, "Faces:=", faces, "RestrictElem:=", False,
                            "NumMaxElem:=", 1000000, "SkinDepth:=", SEED_DEPTH,
                            "SurfTriMaxLength:=", SURFACE_LIMIT, "NumLayers:=", 3])
    require(assignment(mesh, OP) == set(faces), "Skin-depth face readback mismatch.")
    log("Four face assignments verified. Actual layer count requires visual inspection.")
    return faces


def check_seed_settings(design, log):
    """Compare unambiguous readbacks and flag unavailable controls for inspection."""
    targets = {"depth": 0.030, "limit": 0.25, "layers": 3}
    aliases = {"skindepth": "depth", "surftrimaxlength": "limit",
               "surfacetrianglelength": "limit", "numlayers": "layers",
               "numberoflayers": "layers", "numberoflayersofelements": "layers"}
    units = {"mm": 1., "um": .001, "m": 1000., "cm": 10., "mil": .0254}
    try:
        obj = design.GetChildObject("Mesh").GetChildObject(OP)
        labels = list(obj.GetPropNames() or [])
    except Exception as exc:
        log(u"Mesh property readback unavailable  %s" % exc)
        labels = []
    checked = set()
    for label in labels:
        field = aliases.get(key(label))
        if not field:
            continue
        try:
            raw = u"%s" % obj.GetPropValue(label)
        except Exception as exc:
            log(u"Cannot read %s  %s" % (label, exc))
            continue
        log(u"%s  %s = %s" % (OP, label, raw))
        clean = raw.lower().strip().replace(u"\u00b5", "u").replace(u"\u03bc", "u")
        m = re.match(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*([a-z]*)$", clean)
        if not m:
            continue
        unit = m.group(2)
        if field == "layers":
            if unit:
                continue
            value = float(m.group(1))
        else:
            if unit not in units:
                continue
            value = float(m.group(1)) * units[unit]
        require(abs(value - targets[field]) < 1.e-9,
                u"Unexpected %s readback for %s = %s" % (OP, label, raw))
        checked.add(field)
    missing = sorted(set(targets) - checked)
    if missing:
        log("CHECK manually in " + OP + " (unverified " + ", ".join(missing) +
            "): 0.030 mm depth, 3 layers, 0.25 mm surface triangle length.")


def mesh_stats(d, folder, label, log):
    path = join(folder, label + ".ms")
    try:
        d.ExportMeshStats(SETUP, "", path, False)
        require(os.path.getsize(path) > 0, "Empty statistics")
        log("Mesh statistics  " + path)
    except Exception as exc:
        log(u"Mesh statistics unavailable for %s  %s" % (label, exc))


def plot_args(name, solution, geometry, filters, surface):
    return ["NAME:" + name, "SolutionName:=", solution,
            "UserSpecifyName:=", 1, "UserSpecifyFolder:=", 1,
            "QuantityName:=", "Mesh", "PlotFolder:=", "MeshPlots",
            "StreamlinePlot:=", False, "AdjacentSidePlot:=", False,
            "FullModelPlot:=", False, "IntrinsicVar:=", "Freq='500000Hz' Phase='0deg'",
            "PlotGeomInfo:=", geometry, "FilterBoxes:=", filters,
            "Real time mode:=", True,
            ["NAME:MeshSettings", "Scale factor:=", 100, "Transparency:=", 0,
             "Mesh type:=", "Shaded", "Surface only:=", surface, "Add grid:=", True,
             "Refinement:=", 0, "Use geometry color:=", False,
             "Mesh line color:=", [0, 0, 150], "Filled color:=", [255, 255, 255]],
            "EnableGaussianSmoothing:=", False, "SurfaceOnly:=", surface]


def mesh_plot(design, editor, folder, log):
    """Use an interior vertical plane. Fall back to existing sheets or a clip-ready volume."""
    fields = design.GetModule("FieldsReporter")
    solution = SETUP + " : LastAdaptive"
    views = [("PM10_XZ", [1, "Surface", "CutPlane", 1, "Global:XZ"], [2] + list(BODIES))]
    try:
        ids = [str(i) for s in ("Section_L01", "Section_L11") for i in editor.GetFaceIDs(s)]
        if len(set(ids)) == len(ids) == 2:
            views.append(("PM10_Sections", [1, "Surface", "FacesList", 2] + ids, [0]))
    except Exception as exc:
        log(u"Section IDs unavailable  %s" % exc)
    views.append(("PM10_Volumes", [1, "Volume", "ObjList", 2] + list(BODIES), [0]))
    created = []
    for name, geom, filters in views:
        surface = geom[1] == "Surface"
        if not surface and created:
            return created
        try:
            result = fields.CreateFieldPlot(plot_args(name, solution, geom, filters, surface), "Field")
            require(result is not False, "Mesh plot rejected")
            try:
                names = list(fields.GetMeshPlotNames() or [])
            except Exception:
                names = None
            if names is not None:
                require(name in names, "Mesh plot missing from mesh plot list")
            else:
                log("Mesh plot list unavailable. Verify creation in Field Overlays.")
        except Exception as exc:
            log(u"%s unavailable  %s" % (name, exc))
            continue
        log("Mesh plot requested  " + name)
        if not surface:
            break
        created.append(name)
        try:
            fields.ExportFieldPlot(name, False, join(folder, name + ".aedtplt"))
        except Exception as exc:
            log(u"Optional mesh export unavailable  %s" % exc)
        for orientation in ("front", "right"):
            try:
                png = join(folder, name + "_" + orientation + ".png")
                editor.ExportModelImageToFile(png, 6144, 2800 if name == "PM10_Sections" else 1100, [
                    "NAME:SaveImageParams", "ShowAxis:=", "False", "ShowGrid:=", "False",
                    "ShowRuler:=", "True", "ShowRegion:=", "False",
                    "Selections:=", "Section_L01,Section_L11", "FieldPlotSelections:=", name,
                    "FitToSelections:=", "", "FitToFieldPlotSelections:=", name,
                    "AutoFit:=", "True", "Orientation:=", orientation])
                require(os.path.getsize(png) > 0, "Empty image")
                log("Check image orientation and visibility  " + png)
            except Exception as exc:
                log(u"Optional %s image unavailable  %s" % (orientation, exc))
    log("Use a volume mesh plot on both end foils and clip at y=0, normal (0,1,0).")
    return None



def experiment(desktop, here, folder, log):
    log("10d mesh preview only. No solve. Surface cap " + SURFACE_LIMIT)
    source = desktop.GetActiveProject()
    require(source and not source.GetName().upper().startswith("PM10_"),
            "Activate the original solved project. Do not stack 10 runs.")
    src = project_path(source)
    require(os.path.isfile(src), "Save your original project first.")
    active(desktop, src)
    log("Original project  " + src)
    helper = join(here, READER)
    require(os.path.isfile(helper), "Place this script beside " + READER)
    reader = runpy.run_path(helper)
    require(reader["CASE"]["design"] == DESIGN
            and reader["SOLUTION"] == SETUP + " : LastAdaptive",
            "Use the matching 02 retry reader from test 10.")
    for base in (source.GetPath(), here):
        builder = join(base, BUILDER)
        if os.path.isfile(builder):
            shutil.copyfile(builder, join(folder, BUILDER))
            break

    def warn(message):
        log(u"CHECK %s" % message)

    original, legacy = reader["verify"](desktop, folder, log, warn)
    source_hint = stored_control(src, log)
    before = inspect_setup(original, "Source", log)
    if before[2] is None:
        log("Live loss control unavailable. No setup changes requested.")
    baseline = reader["solid_mw"](original.GetModule("ReportSetup"), legacy, log, warn)
    require(abs(baseline - BASELINE_MW) < 0.00001,
            "Expected refined pass 16 (3.211801594 mW). The active saved solution differs.")
    surf = mesh_names(original.GetModule("MeshSetup"), "Surface Approximation", log)
    mesh_stats(original, folder, "source", log)
    copy, path = duplicate(desktop, source, folder, log)
    d, new_legacy = reader["verify"](desktop, folder, log, warn)
    require(legacy == new_legacy and d.GetSolutionType() == original.GetSolutionType(),
            "Unexpected change to core flags or solver type.")
    editor = d.SetActiveEditor("3D Modeler")
    mesh = d.GetModule("MeshSetup")
    initial = inspect_setup(d, "Restored", log)
    compare_setup(before, initial, before[2])
    expected = initial[2]
    active(desktop, path)
    faces = seed(mesh, editor, log)
    check_seed_settings(d, log)
    if surf is not None:
        require(mesh_names(mesh, "Surface Approximation", log) == surf,
                "Surface approximation operation list changed.")
    active(desktop, path)
    copy.Save()
    compare_setup(initial, inspect_setup(d, "Saved before mesh", log), expected)
    saved_hint = stored_control(path, log)
    if source_hint is not None and saved_hint is not None:
        require(abs(saved_hint - source_hint) < 1.e-9,
                "Saved LossAdaptiveCtrl differs from the intended setting. Review Setup1.")
    log("Generating initial mesh.")
    active(desktop, path)
    status = d.GenerateMesh([SETUP])
    require(status is not None and int(status) == 0, "GenerateMesh failed (%s)." % status)
    mesh_stats(d, folder, "initial", log)
    active(desktop, path)
    copy.Save()
    compare_setup(initial, inspect_setup(d, "After meshing", log), expected)
    require(assignment(mesh, OP) == set(faces), "End foil assignments changed.")
    check_seed_settings(d, log)
    log("Inspect the initial mesh in the copy. Read the Layer label in Mesh Issue Description.")
    log("10c reference, Layers 1, 2, 3 from the face inward. Success by area 62%, 42%, 17%.")
    log("10c count per layer was 12005, 8482, 3677 of 18179. Combined 44% by count and 40% by area.")
    log("Compare success by area and initial.ms with 10c. Triangle counts depend on surface density.")
    log("PM10_XZ is the y=0 cut looking along Y. PM10_Sections uses the winding sheets on +Y.")
    log("Compare actual thickness bands on L01 and L11 at r = 5, 7 and 9 mm and at both rims.")
    try:
        mesh_plot(d, editor, folder, log)
        active(desktop, path)
        copy.Save()
    except Exception:
        log("Plot or plot save failed. Use the manual vertical clip procedure.")
        log(traceback.format_exc())
    log("10d preview finished without analysis. No 02 or 09 output expected.")


def run(desktop, here):
    folder = tempfile.mkdtemp(prefix="PM10_D025_", dir=os.path.abspath(here))
    report = join(folder, "experiment.txt")

    def log(message):
        with io.open(report, "a", encoding="utf-8") as stream:
            stream.write(u"%s\n" % message)

    try:
        experiment(desktop, here, folder, log)
    except Exception as exc:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, u"10d stopped. %s See %s" % (exc, report))
        raise
    desktop.AddMessage("", "", 0, "10d mesh preview ready. No solve. Inspect Mesh Feedback and both foil sections. " + report)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop, os.path.dirname(os.path.abspath(__file__)))
