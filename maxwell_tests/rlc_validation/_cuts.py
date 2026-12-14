# -*- coding: utf-8 -*-
"""PM_FWX_01 four-section current probes. Import from the AEDT driver.

Global non-model boxes intersect the complete copper section. Each signed
measurement is the complex integral of Jy over copper in the box, divided
by the 0.20 mm cut width in y. Results are phasors in RMS amperes. The four
samples estimate the mean coil current with the external port open.

Coordinates are valid only for the supplied CW PM_FWX_01. In the +z view,
S1 starts near +y and goes clockwise. For either turn, each y=+/-3.5 mm
half-plane cut lies wholly within one of the four 90-degree Studio sections.
At the foil radii 4.475..9.525 mm these cuts span about 21..54 degrees from
the x axis, clear of the +/-6.755 degree slit offsets. The same offsets are
clear of all vias. P1 L02 starts at 242.979 degrees; its +x cut is section 3.
"""
from __future__ import print_function

import io
import math
import uuid

WIDTH_MM = 0.2
S1 = ((1, 5, 9), (3, 7, 11))  # top-counted layers, grouped by turn
SECTIONS = ((1, 3.5), (1, -3.5), (-1, -3.5), (-1, 3.5))  # x sign, y in mm
HEADER = (u"sample,winding,turn,layer,section,x_side,y_mm,positive_component,"
          u"real_A_rms,imag_A_rms,abs_A_rms,status\n")


def _probe(editor, fields, read_field, body, layer, side, y, quantity, scale):
    # The margin in z fits in the dielectric. Domain clips the integral to
    # the specified winding, excluding the surrounding dielectric and air.
    z0 = (11 - layer) * 0.197 - 0.02
    name = "PMCut_" + uuid.uuid4().hex[:12]
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", "0mm" if side > 0 else "-14mm",
                      "YPosition:=", "%.8fmm" % (y - WIDTH_MM/2.),
                      "ZPosition:=", "%.8fmm" % z0,
                      "XSize:=", "14mm", "YSize:=", "%.8fmm" % WIDTH_MM, "ZSize:=", "0.11mm"],
                     ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
                      "Color:=", "(100 160 195)", "Transparency:=", 0.95,
                      "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
                      "SolveInside:=", False])
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model")):
            raise RuntimeError("The sampling box is not listed as Non Model.")
        parts = []
        for op in ("Real", "Imag"):
            fields.CalcStack("clear")
            fields.EnterQty(quantity)
            fields.CalcOp("ScalarY")
            fields.CalcOp(op)
            fields.EnterVol(body)
            fields.CalcOp("Domain")
            fields.EnterVol(name)
            fields.CalcOp("Integrate")
            expr = name + "_" + op
            fields.AddNamedExpression(expr, "Fields")
            try:
                value = complex(read_field(expr))
                if value.imag or math.isnan(value.real) or math.isinf(value.real):
                    raise ValueError("Invalid field integral for " + expr)
                parts.append(value.real)
            finally:
                fields.DeleteNamedExpr(expr)
        # +x side has current in -y, -x side in +y for the CW design.
        return -side * complex(*parts) * scale / (WIDTH_MM * 1e-3)
    finally:
        editor.Delete(["NAME:Selections", "Selections:=", name])


def _row(out, label, body, turn, layer, section, side, y, current):
    if side:
        orient = ("right" if side == 1 else "left", "%.3f" % y, "-Jy" if side == 1 else "+Jy")
    else:
        orient = ("", "", "")
    out.write(u"%s,%s,%s,%s,%s,%s,%s,%s,%.12g,%.12g,%.12g,OK\n" %
              ((label, body, turn, layer, section) + orient +
               (current.real, current.imag, abs(current))))


def _sample(out, probe):
    # This independent P1 sample is a polarity and peak/RMS check on the
    # displacement-off control. With capacitance enabled it may differ from Iin.
    p = probe("P1", 2, 3, 1, 0.)
    _row(out, "control", "P1", 1, 2, 3, 1, 0., p)
    if abs(p) == 0.:
        raise ValueError("Zero P1 control cut. Verify the saved fields and drive.")
    total = 0j
    for section, (side, y) in enumerate(SECTIONS, 1):
        for turn, layers in enumerate(S1, 1):
            current = 0j
            for layer in layers:
                value = probe("S1", layer, section, side, y)
                _row(out, "foil", "S1", turn, layer, section, side, y, value)
                current += value
            _row(out, "turn_sum", "S1", turn, "", section, side, y, current)
            total += current
        out.flush()
    # Studio sums parallel paths, then averages all series turns and sections.
    mean = total / (len(SECTIONS) * len(S1))
    _row(out, "coil_mean", "S1", "", "", "", None, None, mean)
    return mean


def measure(design, read_field, output_csv, peak_to_rms=1./math.sqrt(2.), quantity="J"):
    """Write measurements and return the signed equivalent S1 RMS phasor.

    read_field(expr) reads an SI scalar from a single saved Fields sample.
    For a different source phasor use the complex scaling from the actual
    source peak phasor to the desired P1 RMS phasor. If extraction fails,
    retain partial data and an ERROR row, and return None. File I/O errors
    propagate. The script never changes excitations, solves, or saves.
    """
    with io.open(output_csv, "w", encoding="utf-8") as out:
        out.write(HEADER)
        try:
            editor = design.SetActiveEditor("3D Modeler")
            if (str(editor.GetModelUnits()).lower() != "mm" or
                    str(editor.GetActiveCoordinateSystem()) != "Global"):
                raise ValueError("Select Global coordinates and millimetres.")
            if not set(("P1", "S1")).issubset(editor.GetObjectsInGroup("Solids")):
                raise ValueError("Expected united P1 and S1 copper solids.")
            fields = design.GetModule("FieldsReporter")
            scale = complex(peak_to_rms)
            if not abs(scale) or math.isnan(abs(scale)) or math.isinf(abs(scale)):
                raise ValueError("Invalid current normalization.")
            def probe(body, layer, section, side, y):
                return _probe(editor, fields, read_field, body, layer, side, y, quantity, scale)
            return _sample(out, probe)
        except (IOError, OSError):
            raise
        except Exception as exc:
            message = (u"%s" % exc).replace(u'"', u'""').replace(u"\n", u" ").replace(u"\r", u" ")
            out.write(u'ERROR,,,,,,,,,,,"Incomplete current extraction. %s"\n' % message)
            return None
