# -*- coding: utf-8 -*-
"""Tools > Run Script on the saved PM_FWX_01 boundary design (AEDT 2024 R2)."""
from __future__ import print_function

import io
import math
import os
import tempfile
import uuid
from contextlib import contextmanager


SOLUTION = "Setup1 : LastAdaptive"
FREQ_HZ = 500000.
# Global mm, from pm_fwx_01_eddy_boundary.py. Both S1 leads leave the top face.
PCB_TOP = 2.040
WALL_TOP = 11.820
HALF_WIDTH = 14.0  # encloses the 27.403450 mm square board and both leads


def read_watts(report, category, context, expression):
    families = ["Freq:=", ["All"], "N_pri:=", ["Nominal"], "N_sec:=", ["Nominal"]]
    if category == "Fields":
        families += ["Phase:=", ["0deg"]]
    values = report.GetSolutionDataPerVariation(category, SOLUTION, context, families, [expression])
    if len(values) != 1:
        raise ValueError("Expected one saved nominal solution for " + expression)
    data = values[0]
    indices = [i for i, f in enumerate(data.GetSweepValues("Freq", True))
               if abs(float(f) - FREQ_HZ) < 0.5]
    if len(indices) != 1:
        raise ValueError("Expected one saved 500 kHz sample for " + expression)
    i = indices[0]
    watts = float(data.GetRealDataValues(expression, True)[i])  # SI, irrespective of table units
    if (math.isnan(watts) or math.isinf(watts) or watts < 0 or
            (data.IsDataComplex(expression) and float(data.GetImagDataValues(expression, True)[i]) != 0)):
        raise ValueError("Invalid average power for " + expression)
    return watts


def bounds(editor, name):
    try:
        box = list(editor.GetObjectBoundingBox(name))
        if len(box) == 6:
            return tuple(map(float, box))
    except Exception:
        pass
    points = [list(map(float, editor.GetVertexPosition(int(v))))
              for v in editor.GetVertexIDsFromObject(name)]
    if not points:
        raise ValueError("Cannot read the dimensions of " + name)
    axes = list(zip(*points))
    return tuple(min(a) for a in axes) + tuple(max(a) for a in axes)


def boundary_editor(design):
    if design.GetDesignType() != "Maxwell 3D" or str(design.GetSolutionType()).lower().replace(" ", "") not in (
            "eddycurrent", "acmagnetic"):
        raise ValueError("Activate the solved Maxwell 3D Eddy Current boundary design.")
    editor = design.SetActiveEditor("3D Modeler")
    if str(editor.GetModelUnits()).lower() != "mm" or editor.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Use the boundary export's millimetre units and Global coordinate system.")
    if not set(["PCB", "S1"]).issubset(editor.GetObjectsInGroup("Solids")):
        raise ValueError("Activate the boundary design with the united S1 winding solid.")
    pcb, sec = bounds(editor, "PCB"), bounds(editor, "S1")
    if (max(abs(pcb[2]), abs(pcb[5] - PCB_TOP), abs(sec[2]), abs(sec[5] - WALL_TOP)) > 0.002
            or max(abs(sec[i]) for i in (0, 1, 3, 4)) >= HALF_WIDTH):
        raise ValueError("PCB or S1 dimensions differ from the bundled PM_FWX_01 boundary export.")
    return editor


@contextmanager
def sampling_slab(editor, low, high):
    name = "PM_S1_slab_" + uuid.uuid4().hex[:12]
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", "-%.6fmm" % HALF_WIDTH,
                      "YPosition:=", "-%.6fmm" % HALF_WIDTH, "ZPosition:=", "%.6fmm" % low,
                      "XSize:=", "%.6fmm" % (2 * HALF_WIDTH), "YSize:=", "%.6fmm" % (2 * HALF_WIDTH),
                      "ZSize:=", "%.6fmm" % (high - low)],
                     ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#", "Color:=", "(100 160 195)",
                      "Transparency:=", 0.95, "PartCoordinateSystem:=", "Global",
                      "MaterialValue:=", '"vacuum"', "SolveInside:=", False])
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model")):
            raise RuntimeError("AEDT did not recognize the non-model sampling box.")
        yield name
    finally:
        editor.Delete(["NAME:Selections", "Selections:=", name])


def secondary_watts(fields, report, slab=None):
    fields.CalcStack("clear")
    fields.EnterQty("OhmicLoss")  # Maxwell already supplies cycle-average loss density
    fields.EnterVol("S1")
    if slab is not None:
        fields.CalcOp("Domain")   # restrict to copper before integrating over the slab
        fields.EnterVol(slab)
    fields.CalcOp("Integrate")
    expr = "PM_S1_heat_" + uuid.uuid4().hex[:12]
    fields.AddNamedExpression(expr, "Fields")
    try:
        return read_watts(report, "Fields", [], expr)
    finally:
        fields.DeleteNamedExpr(expr)


def run(desktop):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if design is None:
        raise ValueError("Open the saved PM_FWX_01 boundary project and activate its solved design.")
    editor = boundary_editor(design)
    project_path = project.GetPath()
    if not project_path or not os.path.isdir(project_path):
        raise ValueError("Open the saved boundary project alongside its .aedtresults folder.")
    directory = tempfile.mkdtemp(prefix="PM_Boundary_S1_", dir=project_path)
    path = os.path.join(directory, "secondary_loss.txt")
    desktop.AddMessage("", "", 0, "Boundary secondary loss output: " + path)
    lines = [u"PM_FWX_01 boundary secondary copper | 500 kHz | cycle-average mW",
             u"%s / %s | %s | nominal saved excitation" % (project.GetName(), design.GetName(), SOLUTION)]
    try:
        report = design.GetModule("ReportSetup")
        fields = design.GetModule("FieldsReporter")
        winding = read_watts(report, "EddyCurrent", ["Context:=", "Matrix1", "Domain:=", "Sweep"],
                             "PerWindingSolidLoss(sec)")
        try:
            whole = secondary_watts(fields, report)  # preflight before creating any sampling boxes
        except Exception as error:
            raise RuntimeError("Cannot read the saved S1 field. Check that the matching .aedtresults "
                               "folder is beside the project. AEDT reported: %s" % error)
        if min(whole, winding) <= 0:
            raise ValueError("Expected positive whole-secondary loss for the driven boundary case.")
        with sampling_slab(editor, 0., PCB_TOP) as slab:
            board = secondary_watts(fields, report, slab)
        with sampling_slab(editor, PCB_TOP, WALL_TOP) as slab:
            leads = secondary_watts(fields, report, slab)
        after = secondary_watts(fields, report)
        if abs(after - whole) > max(1e-12, 1e-6 * whole):
            raise RuntimeError("Saved whole-secondary field integral changed during sampling.")
        for label, value in (("Inside PCB (foils, pads and via copper)", board),
                             ("External IN and OUT leads together", leads), ("Sum of both regions", board + leads),
                             ("Whole S1 field integral", whole), ("PerWindingSolidLoss(sec)", winding)):
            lines.append(u"%-40s %12.6f mW" % (label, 1000 * value))
        split_err = 100 * ((board + leads) / whole - 1)
        total_err = 100 * (whole / winding - 1)
        lines.append(u"Split vs whole S1: %+.4f%% | Whole S1 vs winding report: %+.4f%%" % (split_err, total_err))
        if max(abs(split_err), abs(total_err)) > 2.:
            raise ValueError("Loss totals differ by more than 2%; review the split before using it.")
        lines.append(u"Both totals agree within 2%.")
    except Exception as error:
        lines.append(u"INCOMPLETE: %s" % error)
        desktop.AddMessage("", "", 2, "Boundary loss extraction incomplete: %s. See %s" % (error, path))
        raise
    finally:
        with io.open(path, "w", encoding="utf-8") as out:
            out.write(u"\n".join(lines) + u"\n")
    desktop.AddMessage("", "", 0, "Secondary PCB %.6f mW; external leads %.6f mW. %s" %
                       (1000 * board, 1000 * leads, path))
    return path


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
