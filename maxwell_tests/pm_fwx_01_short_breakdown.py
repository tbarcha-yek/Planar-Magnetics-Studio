# -*- coding: utf-8 -*-
"""Run in AEDT on the solved PM_FWX_01 direct-short project. IronPython 2.7.

Integrate saved fields on temporary global, non-model measuring boxes.
The physical solids stay united. The script never edits a setup, solves, or
saves the project. Keep this file beside pm_fwx_01_direct_short.py.
"""
from __future__ import print_function

import io
import math
import os
import sys
import tempfile
import uuid
from contextlib import contextmanager

# AEDT's Tools > Run Script can run with a working directory other than the script's.
if "__file__" in globals():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pm_fwx_01_direct_short as sc
except ImportError:
    from maxwell_tests import pm_fwx_01_direct_short as sc

PORTS = ("P1", "S1")
PCB_TOP = 2.040  # mm, z=0 at underside
JUMPER_BASE = 3.020
JUMPER_TOP = 3.340
PITCH = 0.197
FOIL = 0.070
CUT_LENGTH_MM = 0.2


def layer_port(layer):
    return "P1" if layer % 2 == 0 else "S1"


def slabs():
    """Disjoint physical z intervals. The pin-jumper overlap belongs to the jumper band."""
    rows = [("bottom_pin_stubs", 0, -1.000, 0.)]
    for layer in range(11, 0, -1):
        z = round((11 - layer) * PITCH, 6)
        rows.append(("foil_level", layer, z, round(z + FOIL, 6)))
        if layer > 1:
            rows.append(("interlayer_barrels", layer, round(z + FOIL, 6),
                         round(z + PITCH, 6)))
    rows.extend([("top_access_pins", 0, PCB_TOP, JUMPER_BASE),
                 ("jumper_and_contact", 0, JUMPER_BASE, JUMPER_TOP)])
    return rows


def mm(x):
    return "%.8fmm" % x


def bbox(editor, name):
    try:
        box = list(editor.GetObjectBoundingBox(name))
    except Exception:
        box = []
    if len(box) == 6:
        return tuple(float(x) for x in box)
    xyz = [list(map(float, editor.GetVertexPosition(int(v))))
           for v in editor.GetVertexIDsFromObject(name)]
    if not xyz:
        raise ValueError("Cannot read geometry for " + name)
    axes = list(zip(*xyz))
    return tuple(min(a) for a in axes) + tuple(max(a) for a in axes)


def validate(design, editor):
    sc.validate_source(design)
    if sc.SETUP not in list(design.GetModule("AnalysisSetup").GetSetups()):
        raise ValueError("Activate the solved PM_FWX_01_short.aedt project.")
    if str(editor.GetActiveCoordinateSystem()) != "Global":
        raise ValueError("Set the working coordinate system to Global and run again.")
    if str(editor.GetModelUnits()).lower() != "mm":
        raise ValueError("This sample uses the builder's millimetre Global coordinates.")
    board = bbox(editor, "PCB")
    # Allow for CAD bounding-box tolerance, and verify both windings lie
    # inside the slab footprints. Confirm the actual layer planes after Unite.
    tolerance = 0.002
    if abs(board[2]) > tolerance or abs(board[5] - PCB_TOP) > tolerance:
        raise ValueError("The PCB does not match the supplied 2.040 mm stack.")
    for name in PORTS:
        bb = bbox(editor, name)
        if (abs(bb[2] + 1) > tolerance or abs(bb[5] - JUMPER_TOP) > tolerance
                or bb[0] < -14. or bb[1] < -14. or bb[3] > 14. or bb[4] > 14.):
            raise ValueError("The " + name + " fixture does not match the builder.")
        pending = set(z for kind, layer, a, b in slabs()
                      if kind == "foil_level" and layer_port(layer) == name for z in (a, b))
        for vertex in editor.GetVertexIDsFromObject(name):
            z = float(editor.GetVertexPosition(int(vertex))[2])
            pending = set(v for v in pending if abs(z - v) > tolerance)
            if not pending:
                break
        if pending:
            raise ValueError("Missing " + name + " foil faces at z (mm): " + str(sorted(pending)))


def attributes(name):
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
            "Color:=", "(100 160 195)", "Transparency:=", 0.95,
            "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
            "SolveInside:=", False]


@contextmanager
def sample_box(editor, name, bounds):
    """Ansys Maxwell 2024 R2 permits global-CS non-model boxes for field integration."""
    x, y, z, x2, y2, z2 = bounds
    if min(x2 - x, y2 - y, z2 - z) <= 0:
        raise ValueError("Invalid sampling box " + name)
    if str(editor.GetActiveCoordinateSystem()) != "Global":
        raise ValueError("Set the working coordinate system to Global and run again.")
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", mm(x), "YPosition:=", mm(y),
                      "ZPosition:=", mm(z), "XSize:=", mm(x2 - x), "YSize:=", mm(y2 - y),
                      "ZSize:=", mm(z2 - z)], attributes(name))
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model")):
            raise RuntimeError("AEDT did not identify the measuring box as Non Model.")
        yield name
    finally:
        editor.Delete(["NAME:Selections", "Selections:=", name])


def measure(fields, report, prefix, port, sample=None, component=None):
    """Whole-winding heat, clipped heat, or oriented peak real/imaginary current."""
    fields.CalcStack("clear")
    if component:
        fields.EnterQty("J")
        fields.CalcOp("ScalarY")
        fields.CalcOp(component)
    else:
        fields.EnterQty("OhmicLoss")
    fields.EnterVol(port)
    if sample:
        fields.CalcOp("Domain")
        fields.EnterVol(sample)
    fields.CalcOp("Integrate")
    # Unique report names also keep cached scalar results from a prior slab out.
    expr = prefix + "_Integral_" + uuid.uuid4().hex[:10]
    fields.AddNamedExpression(expr, "Fields")
    try:
        v = sc.read_si(report, "Fields", [], expr)
        if component:
            if v.imag != 0:
                raise ValueError("Expected a real integral after " + component)
            # Integral(Jy)dV [A m] divided by the cut length [m] is the
            # mean signed cross-section current through this section.
            return v.real / (CUT_LENGTH_MM * 1e-3)
        return sc.nonnegative_real(v, port + " heat")
    finally:
        fields.DeleteNamedExpr(expr)


def turn_currents(values):
    """Compare full complex branch sums within each independent series turn."""
    return [(port, n, sum(values[layer] for layer in layers))
            for port, turns in (("P1", [[2], [4], [6], [8], [10]]),
                                ("S1", [[1, 5, 9], [3, 7, 11]]))
            for n, layers in enumerate(turns, 1)]


def read_port_current(report, port):
    terminal, quantity = ("pri", "InputCurrent") if port == "P1" else ("sec", "Current")
    ctx = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    for category in sc.CATEGORIES:
        try:
            return sc.read_si(report, category, ctx, quantity + "(" + terminal + ")")
        except Exception:
            pass
    return None


def current_summary(values, references):
    lines = ["Mean signed section current over -0.1 < y < 0.1 mm, x > 0. +Jy is positive; A peak.",
             "Layer      real A      imag A     |I| A   phase deg"]
    for layer in sorted(values):
        i = values[layer]
        angle = "%.3f" % math.degrees(math.atan2(i.imag, i.real)) if abs(i) > 0 else "undefined"
        lines.append("L%02d %s  %10.6f  %10.6f  %8.5f   %s" %
                     (layer, layer_port(layer), i.real, i.imag, abs(i), angle))
    if len(values) == 11:
        sums = turn_currents(values)
        for port in PORTS:
            ref = references[port]
            if ref is None or abs(ref) == 0:
                lines.append(port + " terminal phasor unavailable; branch sums unchecked.")
                continue
            a = next(i for p, _, i in sums if p == port)
            # A single sign for all turns of one winding converts the section normal
            # to the terminal arrow. Picking a new sign on each turn would hide errors.
            sign = 1 if abs(a - ref) <= abs(a + ref) else -1
            for p, n, i in sums:
                if p == port:
                    err = 100 * abs(i - sign * ref) / abs(ref)
                    lines.append("%s turn %d: section sum %.6f %+.6fj A, closure error %.3f%%" %
                                 (p, n, i.real, i.imag, err))
                    if err > 2.:
                        lines.append("CHECK integration before using these branch currents.")
    return lines


def write_copper_breakdown(design, directory):
    """Write copper_slabs.csv, foil_currents.csv and breakdown_summary.txt to directory."""
    path = directory
    editor = design.SetActiveEditor("3D Modeler")
    validate(design, editor)
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    prefix = "PMSample_" + uuid.uuid4().hex[:12]
    lines = ["PM_FWX_01 direct short: %s at 500 kHz" % sc.SOLUTION]
    heats = dict((p, {}) for p in PORTS)
    currents = {}
    totals = {}
    problems = []
    try:
        # Establish that LastAdaptive fields exist before any temporary geometry.
        totals = dict((p, measure(fields, report, prefix, p)) for p in PORTS)
        with io.open(os.path.join(path, "copper_slabs.csv"), "w", encoding="utf-8") as out:
            out.write(u"region,top_counted_layer,z_low_mm,z_high_mm,winding,average_loss_W\n")
            for index, (kind, layer, a, b) in enumerate(slabs()):
                with sample_box(editor, prefix + "_vol%d" % index, (-14., -14., a, 14., 14., b)) as sample:
                    for port in PORTS:
                        key = (kind, layer)
                        watts = measure(fields, report, prefix, port, sample)
                        heats[port][key] = watts
                        out.write(u"%s,%d,%.6f,%.6f,%s,%.12g\n" %
                                  (kind, layer, a, b, port, watts))
        lines.append("Copper heat (mW)               P1          S1")
        for kind, label in (("foil_level", "Own foil bands incl. pads"), ("other", "Barrels at foreign foil levels"),
                            ("interlayer_barrels", "Barrels in dielectric gaps"), ("top_access_pins", "Top access pins"),
                            ("jumper_and_contact", "Jumper + pin contacts"), ("bottom_pin_stubs", "Bottom pin stubs")):
            sums = []
            for p in PORTS:
                val = 0.
                for (k, layer), w in heats[p].items():
                    category = "other" if k == "foil_level" and layer_port(layer) != p else k
                    if category == kind:
                        val += w
                sums.append(1000 * val)
            lines.append("%-30s %10.5f  %10.5f" % (label, sums[0], sums[1]))
        lines.append("%-30s %10.5f  %10.5f" % ("Independent whole-body integral", 1e3*totals["P1"], 1e3*totals["S1"]))
        for port in PORTS:
            if totals[port] <= 0:
                raise ValueError(port + " whole-winding loss is zero.")
            error = 100 * (sum(heats[port].values()) / totals[port] - 1.)
            lines.append("%s slab sum vs. whole winding: %+.3f%%" % (port, error))
            if abs(error) > 2.:
                problems.append(port + " slab integrals differ from whole-winding heat by over 2%; inspect before use.")
        # Each transverse box spans a single foil over 0.2 mm in y,
        # away from vias. Integrate the real and imaginary Jy independently.
        try:
            for kind, layer, a, b in slabs():
                if kind == "foil_level":
                    bounds = (0., -CUT_LENGTH_MM/2, a, 14., CUT_LENGTH_MM/2, b)
                    with sample_box(editor, prefix + "_cut%d" % layer, bounds) as cut:
                        currents[layer] = complex(measure(fields, report, prefix, layer_port(layer), cut, "Real"),
                                                  measure(fields, report, prefix, layer_port(layer), cut, "Imag"))
        except Exception as error:
            problems.append("Incomplete current cuts: %s" % error)
        with io.open(os.path.join(path, "foil_currents.csv"), "w", encoding="utf-8") as out:
            out.write(u"layer,winding,section_Jy_peak_real_A,section_Jy_peak_imag_A\n")
            for layer in sorted(currents):
                value = currents[layer]
                out.write(u"%d,%s,%.12g,%.12g\n" % (layer, layer_port(layer), value.real, value.imag))
        # Verify the saved solution remains readable after all geometry is gone.
        for port in PORTS:
            after = measure(fields, report, prefix, port)
            if abs(after - totals[port]) > max(1e-12, 1e-6 * totals[port]):
                raise RuntimeError("Whole-body " + port + " integral changed during extraction.")
        lines += current_summary(currents, dict((p, read_port_current(report, p)) for p in PORTS))
    except Exception as error:
        problems.append("Breakdown incomplete: %s" % error)
        raise
    finally:
        lines += problems
        with io.open(os.path.join(path, "breakdown_summary.txt"), "w", encoding="utf-8") as out:
            out.write(u"\n".join(lines) + u"\n")
    return path


def run(desktop):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if design is None:
        raise ValueError("Open the solved PM_FWX_01_short.aedt project.")
    path = tempfile.mkdtemp(prefix="PM_short_breakdown_", dir=project.GetPath())
    desktop.AddMessage("", "", 0, "Saved-field copper breakdown output: " + path)
    write_copper_breakdown(design, path)
    return path


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
