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
# Global mm, from pm_fwx_01_eddy_boundary.py. The P1 and S1 lead pairs leave the top face.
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


def boundary_editor(design, bodies=("S1",)):
    if design.GetDesignType() != "Maxwell 3D" or str(design.GetSolutionType()).lower().replace(" ", "") not in (
            "eddycurrent", "acmagnetic"):
        raise ValueError("Activate the solved Maxwell 3D Eddy Current boundary design.")
    editor = design.SetActiveEditor("3D Modeler")
    if str(editor.GetModelUnits()).lower() != "mm" or editor.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Use the boundary export's millimetre units and Global coordinate system.")
    if not set(("PCB",) + bodies).issubset(editor.GetObjectsInGroup("Solids")):
        raise ValueError("Activate the boundary design with the united winding solids.")
    pcb = bounds(editor, "PCB")
    if max(abs(pcb[2]), abs(pcb[5] - PCB_TOP)) > 0.002:
        raise ValueError("PCB dimensions differ from the bundled PM_FWX_01 boundary export.")
    for name in bodies:
        box = bounds(editor, name)
        if (max(abs(box[2]), abs(box[5] - WALL_TOP)) > 0.002
                or max(abs(box[i]) for i in (0, 1, 3, 4)) >= HALF_WIDTH):
            raise ValueError(name + " dimensions differ from the bundled PM_FWX_01 boundary export.")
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


def winding_watts(fields, report, body, slab=None):
    fields.CalcStack("clear")
    fields.EnterQty("OhmicLoss")  # Maxwell already supplies cycle-average loss density
    fields.EnterVol(body)
    if slab is not None:
        fields.CalcOp("Domain")   # restrict to copper before integrating over the slab
        fields.EnterVol(slab)
    fields.CalcOp("Integrate")
    expr = "PM_%s_heat_%s" % (body, uuid.uuid4().hex[:12])
    fields.AddNamedExpression(expr, "Fields")
    try:
        return read_watts(report, "Fields", [], expr)
    finally:
        fields.DeleteNamedExpr(expr)


def relative_error_pct(measured, reference):
    if reference == 0.:
        return 0. if measured == 0. else float("inf")
    return 100. * (measured - reference) / reference


def run(desktop, both_windings=False):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if design is None:
        raise ValueError("Open the saved PM_FWX_01 boundary project and activate its solved design.")
    bodies = ("P1", "S1") if both_windings else ("S1",)
    editor = boundary_editor(design, bodies)
    project_path = project.GetPath()
    if not project_path or not os.path.isdir(project_path):
        raise ValueError("Open the saved boundary project alongside its .aedtresults folder.")
    prefix = "PM_Boundary_Windings_" if both_windings else "PM_Boundary_S1_"
    directory = tempfile.mkdtemp(prefix=prefix, dir=project_path)
    filename = "winding_loss.txt" if both_windings else "secondary_loss.txt"
    path = os.path.join(directory, filename)
    subject = "winding" if both_windings else "secondary"
    desktop.AddMessage("", "", 0, "Boundary %s loss output: %s" % (subject, path))
    lines = [u"PM_FWX_01 boundary %s copper | 500 kHz | cycle-average mW" % subject,
             u"%s / %s | %s | nominal saved excitation" % (project.GetName(), design.GetName(), SOLUTION)]
    try:
        report = design.GetModule("ReportSetup")
        fields = design.GetModule("FieldsReporter")
        ctx = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
        report_expr = {"P1": "PerWindingSolidLoss(pri)", "S1": "PerWindingSolidLoss(sec)"}
        winding = dict((body, read_watts(report, "EddyCurrent", ctx, report_expr[body])) for body in bodies)
        try:
            whole = dict((body, winding_watts(fields, report, body)) for body in bodies)
        except Exception as error:
            raise RuntimeError("Cannot read the saved winding field. Check that the matching .aedtresults "
                               "folder is beside the project. AEDT reported: %s" % error)
        if min(sum(whole.values()), sum(winding.values())) <= 0.:
            raise ValueError("Expected positive winding loss for the driven boundary case.")

        # Domain restriction keeps each winding's induced heat even at zero terminal current.
        with sampling_slab(editor, 0., PCB_TOP) as slab:
            board = dict((body, winding_watts(fields, report, body, slab)) for body in bodies)
        with sampling_slab(editor, PCB_TOP, WALL_TOP) as slab:
            leads = dict((body, winding_watts(fields, report, body, slab)) for body in bodies)
        split = dict((body, board[body] + leads[body]) for body in bodies)
        for body in bodies:
            after = winding_watts(fields, report, body)
            if abs(after - whole[body]) > max(1e-12, 1e-6 * whole[body]):
                raise RuntimeError("Saved %s field integral changed during sampling." % body)

        if both_windings:
            lines.append(u"%-33s %12s %12s %12s" % ("Copper region", "P1 mW", "S1 mW", "Total mW"))
            for label, values in (("Inside PCB (foils, pads, vias)", board), ("External leads", leads),
                                  ("Sum of both regions", split), ("Whole field integral", whole),
                                  ("Winding loss report", winding)):
                lines.append(u"%-33s %12.6f %12.6f %12.6f" %
                             (label, 1000 * values["P1"], 1000 * values["S1"], 1000 * sum(values.values())))
        else:
            for label, values in (("Inside PCB (foils, pads and via copper)", board),
                                  ("External IN and OUT leads together", leads), ("Sum of both regions", split),
                                  ("Whole S1 field integral", whole), (report_expr["S1"], winding)):
                lines.append(u"%-40s %12.6f mW" % (label, 1000 * values["S1"]))

        for body in bodies:
            split_err = relative_error_pct(split[body], whole[body])
            total_err = relative_error_pct(whole[body], winding[body])
            lines.append(u"Split vs whole %s: %+.4f%% | Whole %s vs winding report: %+.4f%%" %
                         (body, split_err, body, total_err))
            if max(abs(split_err), abs(total_err)) > 2.:
                raise ValueError("%s loss totals differ by more than 2%%; review the split before using it." % body)
        lines.append(u"Both totals agree within 2%.")
    except Exception as error:
        lines.append(u"INCOMPLETE: %s" % error)
        desktop.AddMessage("", "", 2, "Boundary loss extraction incomplete: %s. See %s" % (error, path))
        raise
    finally:
        with io.open(path, "w", encoding="utf-8") as out:
            out.write(u"\n".join(lines) + u"\n")
    desktop.AddMessage("", "", 0, "%s PCB %.6f mW; external leads %.6f mW. %s" %
                       (subject.capitalize(), 1000 * sum(board.values()), 1000 * sum(leads.values()), path))
    return path


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
