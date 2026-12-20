# -*- coding: utf-8 -*-
"""Postprocess ER23 concentric rings at 500 kHz in embedded AEDT IronPython.

The yoke extends to |y|=6.25 mm. Its end fillets start at |x|=10.8 mm,
beyond the 9.525 mm outer radius of every foil. Each regional integral uses
a temporary non-model volume while the original conductor remains intact.
"""
from __future__ import division
import math
import uuid

_ER_SOL = "Setup1 : LastAdaptive"
_ER_EDGE = 6.25
_ER_OUTER = 9.90  # beyond both foil rims
_ER_CLOSE_PCT = 1.0
_ER_SYM_PCT = 5.0


def _er_number(value):
    v = float(value)
    if math.isnan(v) or math.isinf(v):
        raise ValueError("Nonfinite regional datum")
    return v


def _er_si(report, expr):
    """Read exactly one real SI sample. Display units are never assumed."""
    point = ["Freq:=", ["All"], "Phase:=", ["0deg"]]
    rows = list(report.GetSolutionDataPerVariation(
        "Fields", _ER_SOL, [], point, [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("Expected one nominal field variation")
        row = rows[0]
        freqs = list(row.GetSweepValues("Freq", True))
        if len(freqs) != 1 or abs(_er_number(freqs[0]) - 500000.) >= .5:
            raise ValueError("Expected one 500 kHz field sample")
        data = list(row.GetRealDataValues(expr, True))
        if len(data) != 1:
            raise ValueError("Missing or ambiguous field integral")
        if row.IsDataComplex(expr):
            imag = list(row.GetImagDataValues(expr, True))
            if len(imag) != 1 or _er_number(imag[0]) != 0.:
                raise ValueError("Unexpected imaginary part in a real integral")
        return _er_number(data[0])
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def _er_integrate(fields, report, body, sigma, box=None):
    """Integral of real(J dot conj(J)) / (2 sigma), peak phasors, in mW."""
    expr = "ER23_J_" + uuid.uuid4().hex[:12]
    added = False
    fields.CalcStack("clear")
    try:
        fields.EnterQty("J")
        fields.EnterQty("J")
        for op in ("Conj", "Dot", "Real"):
            fields.CalcOp(op)
        fields.EnterVol(body)
        if box is not None:
            fields.CalcOp("Domain")
            fields.EnterVol(box)
        fields.CalcOp("Integrate")
        if fields.AddNamedExpression(expr, "Fields") is False:
            raise ValueError("Cannot create regional field expression")
        added = True
        mw = _er_number(500. * _er_si(report, expr) / sigma)
        if mw <= 0.:
            raise ValueError("Expected positive foil heat")
        return mw
    finally:
        try:
            if added and fields.DeleteNamedExpr(expr) is False:
                raise ValueError("Could not remove " + expr)
        finally:
            fields.CalcStack("clear")


def _er_mm(x):
    return "%.9fmm" % x


def _er_strip(editor, fields, report, body, sigma, y0, y1, z0, z1):
    name = "ER23_cut_" + uuid.uuid4().hex[:12]
    attrs = ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
             "Color:=", "(100 160 195)", "Transparency:=", .95,
             "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
             "SolveInside:=", False]
    params = ["NAME:BoxParameters", "XPosition:=", _er_mm(-_ER_OUTER),
              "YPosition:=", _er_mm(y0), "ZPosition:=", _er_mm(z0),
              "XSize:=", _er_mm(2.*_ER_OUTER), "YSize:=", _er_mm(y1-y0),
              "ZSize:=", _er_mm(z1-z0)]
    if editor.CreateBox(params, attrs) is False:
        raise ValueError("Cannot create non-model inspection volume")
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model") or []):
            raise ValueError("Missing non-model inspection volume " + name)
        return _er_integrate(fields, report, body, sigma, name)
    finally:
        if editor.Delete(["NAME:Selections", "Selections:=", name]) is False:
            raise ValueError("Could not remove " + name)


def measure(design, body, sigma, log, z_mm=None):
    """Return measured mW and diagnostics for one body. An empty flag list
    indicates complete, positive fields passing closure and mirror checks.
    Partial data are retained for diagnosis. Never infer a missing integral
    by symmetry, subtraction or an area fraction.
    """
    result = dict(whole_mW=None, covered_mW=None, north_mW=None, south_mW=None,
                  exposed_mW=None, exposed_pct=None, closure_pct=None,
                  asymmetry_pct=None, flags=[])

    def warn(reason):
        text = "%s regional loss: %s" % (body, reason)
        result["flags"].append(text)
        log("CHECK " + text)

    try:
        sigma = _er_number(sigma)
        if sigma <= 0.:
            raise ValueError("Expected positive copper conductivity in S/m")
        editor = design.SetActiveEditor("3D Modeler")
        if (str(editor.GetActiveCoordinateSystem()) != "Global" or
                str(editor.GetModelUnits()).strip().lower() != "mm"):
            raise ValueError("Expected Global coordinates in mm")
        if body not in list(editor.GetObjectsInGroup("Solids") or []):
            raise ValueError("Expected a named solid foil")
        fields = design.GetModule("FieldsReporter")
        report = design.GetModule("ReportSetup")
        result["whole_mW"] = _er_integrate(fields, report, body, sigma)
        # A selected foil has 35 um half-thickness and 197 um pitch. The
        # optional tight strip also excludes both of its nearest neighbors.
        if z_mm is None:
            z0, z1 = -1.1, 1.1
        else:
            z = _er_number(z_mm)
            z0, z1 = z-.080, z+.080
    except Exception as exc:
        warn(str(exc))
        return result

    for key, lo, hi in (("north_mW", _ER_EDGE, _ER_OUTER),
                        ("south_mW", -_ER_OUTER, -_ER_EDGE),
                        ("covered_mW", -_ER_EDGE, _ER_EDGE)):
        try:
            result[key] = _er_strip(editor, fields, report, body, sigma, lo, hi, z0, z1)
        except Exception as exc:
            warn("%s unavailable. %s" % (key, exc))
    north, south = result["north_mW"], result["south_mW"]
    whole, covered = result["whole_mW"], result["covered_mW"]
    if north is not None and south is not None:
        exposed = north + south
        result["exposed_mW"] = exposed
        result["exposed_pct"] = 100. * exposed / whole
        result["asymmetry_pct"] = 100. * abs(north - south) / exposed
        if exposed >= whole:
            warn("Exposed heat equals or exceeds the full foil heat")
        if result["asymmetry_pct"] > _ER_SYM_PCT:
            warn("North-south imbalance exceeds %.1f%% of exposed heat" % _ER_SYM_PCT)
        if covered is not None:
            result["closure_pct"] = 100. * ((covered + exposed) / whole - 1.)
            if abs(result["closure_pct"]) > _ER_CLOSE_PCT:
                warn("Regional sum differs from the full foil by more than %.1f%%" % _ER_CLOSE_PCT)
    log("%s regional heat %s" % (body, result))
    return result
