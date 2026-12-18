# -*- coding: utf-8 -*-
"""PM_FWX_01 S1, 500 kHz. Run in Maxwell 3D 2026 R1 with Tools > Run Script.

Save the original refined project and activate Foils_188a98455a86. Put this
file, 02_read_foil_results_retry.py and 09_check_foil_diffusion.py together
in a short writable path. Leave 01_build_foil_circuit.py with the original
project or beside this file. It is read as text only for the 02 core check.

THICKNESS restores a fresh archive without results, seeds only the end foils,
solves the existing Setup1 and runs both readers. The source stays open.
LOSS_CONTROL is an optional separate run from the ORIGINAL. It changes only
the exposed Setup1 loss weighting to 0.5 and adds no mesh operation.
MESH_ONLY stops after mesh generation and plot attempts, before analysis.
Check experiment.txt and inspect the vertical mesh before accepting results.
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

MODE = "THICKNESS"                   # or "LOSS_CONTROL" in a separate run
MESH_ONLY = False
DESIGN = "Foils_188a98455a86"
SETUP = "Setup1"
OP = "PM10_EndFoils"
BODIES = ("Foil_L01", "Foil_L11")
Z_MM = (("1.970mm", "2.040mm"), ("0.000mm", "0.070mm"))
READER = "02_read_foil_results_retry.py"
PROBE = "09_check_foil_diffusion.py"
BUILDER = "01_build_foil_circuit.py"
BASELINE_MW = 3.211801594
# Use the documented default of 20% of the broad face's 19.05 mm span.
# A sub-mm cap would add a second, substantial in-plane refinement.
SURFACE_LIMIT = "3.81mm"
# The original 01 declares 0. Do not assume the current project kept it.
BETA = ("Tools > Options > General Options > Desktop Configuration > "
        "Beta Options > Maxwell 3D AC Magnetic Solution Refinement Control")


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
             "percentrefinementperpass", "minimumnumberofconvergedpasses")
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


def set_mixed(design, initial, log):
    node, name, old, _ = initial
    require(name and old is not None, "LossAdaptiveCtrl is hidden. Check " + BETA)
    require(abs(old - 0.5) > 1.e-9, "Setup1 is already mixed at 0.5. No comparison needed.")
    # Only this exposed leaf may be written. Never reconstruct or partially EditSetup.
    log("Changing the copy's Setup1 loss control only to 0.5.")
    node.SetPropValue(name, "0.5")
    compare_setup(initial, inspect_setup(design, "After setting", log), 0.5)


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
    for op in mesh_names(mesh, "Skin Depth Based", log) or []:
        require(op != OP and not assignment(mesh, op).intersection(faces),
                "Existing skin-depth seed on the target faces. Use the original project.")
    # For a 70 um foil, each broad face supplies half the total thickness.
    # SurfTriMaxLength affects in-plane seeding. It is NOT a CAD facet tolerance.
    log("Request 3 graded layers over 35 um per face. Surface limit " + SURFACE_LIMIT)
    mesh.AssignSkinDepthOp(["NAME:" + OP, "Faces:=", faces, "RestrictElem:=", False,
                            "NumMaxElem:=", 1000000, "SkinDepth:=", "0.035mm",
                            "SurfTriMaxLength:=", SURFACE_LIMIT, "NumLayers:=", 3])
    require(assignment(mesh, OP) == set(faces), "Skin-depth face readback mismatch.")
    log("Four face assignments verified. Actual layer count requires visual inspection.")
    return faces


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


def summarize_csv(path, baseline, log):
    with io.open(path, encoding="utf-8-sig") as f:
        rows = [x.strip().split(",") for x in list(f)[1:] if x.strip()]
    require(len(rows) == 11 and [int(r[2]) for r in rows] == list(range(1, 12)),
            "Expected all 11 layers from 02.")
    currents = dict((int(r[2]), complex(float(r[3]), float(r[4]))) for r in rows)
    total = float(rows[0][6])
    heat = sum(float(r[5]) for r in rows)
    require(total > 0 and abs(heat / total - 1.) < 0.005,
            "Foil sum differs from SolidLoss by 0.5% or more. Review 02.")
    log("02  SolidLoss %.10g mW   change vs source %+.5f%%" %
        (total, 100 * (total / baseline - 1.)))
    for i in (1, 11, 2, 6):
        log("L%02d  %.6f uW  %.7g A peak" % (i, 1000 * float(rows[i-1][5]), abs(currents[i])))
    a = sum(currents[i] for i in (1, 5, 9))
    b = sum(currents[i] for i in (3, 7, 11))
    p = max(abs(currents[i]) for i in (2, 4, 6, 8, 10))
    log("S1 turn sums %s  %s A peak. Max P1 %.6g A peak." % (a, b, p))
    require(abs(a-b) < .01 and abs(abs(a)-1) < .01 and abs(abs(b)-1) < .01 and p < .01,
            "Check S1 excitation, P1 current and external circuit before comparison.")


def postprocess(desktop, path, folder, helpers, baseline, log):
    problems = []
    for label, helper in zip(("02", "09"), helpers):
        active(desktop, path)
        try:
            result = helper["run"](desktop, folder)
            log(label + "  " + result)
            if label == "02":
                summarize_csv(result, baseline, log)
            else:
                log("09 compares J with the old 03/08 baseline. A difference is expected.")
                with io.open(result, encoding="utf-8-sig") as stream:
                    log(stream.read())
        except Exception:
            log(traceback.format_exc())
            problems.append(label)
    require(not problems, "Solve saved. Check logs for " + ", ".join(problems) +
            ". Rerun affected readers on the copy in a fresh folder.")


def experiment(desktop, here, folder, log):
    require(MODE in ("THICKNESS", "LOSS_CONTROL"), "Invalid experiment mode.")
    source = desktop.GetActiveProject()
    require(source and not source.GetName().upper().startswith("PM10_"),
            "Activate the original solved project. Do not stack 10 runs.")
    src = project_path(source)
    require(os.path.isfile(src), "Save your original project first.")
    active(desktop, src)
    log("Mode %s   mesh only %s   source %s" % (MODE, MESH_ONLY, src))
    helpers = [runpy.run_path(join(here, name)) for name in (READER, PROBE)]
    reader, probe = helpers
    require(reader["CASE"]["design"] == DESIGN == probe["DESIGN"]
            and reader["SOLUTION"] == probe["SOLUTION"] == SETUP + " : LastAdaptive",
            "Use the matching 02 retry and 09 scripts for PM_FWX_01.")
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
    if MODE == "LOSS_CONTROL":
        require(before[2] is not None, "LossAdaptiveCtrl is hidden. Check " + BETA)
        require(abs(before[2] - 0.5) > 1.e-9, "Source is already at 0.5. No change needed.")
    elif before[2] is None:
        log("No solver edit. Verify Setup1 > Solver manually if needed. See " + BETA)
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
    if MODE == "THICKNESS":
        faces = seed(mesh, editor, log)
    else:
        set_mixed(d, initial, log)
        expected = 0.5
    if surf is not None:
        require(mesh_names(mesh, "Surface Approximation", log) == surf,
                "Surface approximation operation list changed.")
    active(desktop, path)
    copy.Save()
    compare_setup(initial, inspect_setup(d, "Saved before mesh", log), expected)
    saved_hint = stored_control(path, log)
    saved_target = source_hint if MODE == "THICKNESS" else expected
    if saved_target is not None and saved_hint is not None:
        require(abs(saved_hint - saved_target) < 1.e-9,
                "Saved LossAdaptiveCtrl differs from the intended setting. Review Setup1.")
    log("Generating initial mesh.")
    active(desktop, path)
    status = d.GenerateMesh([SETUP])
    require(status is not None and int(status) == 0, "GenerateMesh failed (%s)." % status)
    mesh_stats(d, folder, "initial", log)
    if not MESH_ONLY:
        active(desktop, path)
        compare_setup(initial, inspect_setup(d, "Before solve", log), expected)
        log("Analyzing the restored Setup1.")
        status = d.Analyze(SETUP)
        require(status is None or status is True or
                (status is not False and int(status) == 0), "Analyze failed (%s)." % status)
        active(desktop, path)
        copy.Save()
        mesh_stats(d, folder, "final", log)
    active(desktop, path)
    compare_setup(initial, inspect_setup(d, "Final", log), expected)
    if MODE == "THICKNESS":
        require(assignment(mesh, OP) == set(faces), "End foil assignments changed.")
    log("REVIEW actual layers on both foils at r=5,7,9 mm and near the rims. "
        "Check Mesh Feedback success by area. Plot creation alone cannot verify the count.")
    try:
        mesh_plot(d, editor, folder, log)
        active(desktop, path)
        copy.Save()
    except Exception:
        log("Plot or plot save failed. Use the manual vertical clip procedure.")
        log(traceback.format_exc())
    if MESH_ONLY:
        log("MESH_ONLY stopped before solution. No 02 or 09.")
        return
    postprocess(desktop, path, folder, helpers, baseline, log)


def run(desktop, here):
    folder = tempfile.mkdtemp(prefix="PM10_", dir=os.path.abspath(here))
    report = join(folder, "experiment.txt")

    def log(message):
        with io.open(report, "a", encoding="utf-8") as stream:
            stream.write(u"%s\n" % message)

    try:
        experiment(desktop, here, folder, log)
    except Exception as exc:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, u"10 stopped. %s See %s" % (exc, report))
        raise
    msg = "10 mesh preview" if MESH_ONLY else "10 solved and exported 02 and 09"
    log(msg)
    desktop.AddMessage("", "", 0, msg + ". Inspect both foil sections. See " + report)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop, os.path.dirname(os.path.abspath(__file__)))
