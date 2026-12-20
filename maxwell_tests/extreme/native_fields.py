# -*- coding: utf-8 -*-
"""T-Omega saved field helpers for AEDT 2026 R1, embedded IronPython 2.7.

Use the PM15 real SI data, full Matrix1 expression discovery and volume
integrals from native_pair/_measure and aphi_2026/_read_matrix. Generalize
the winding count, volumes and pin positions. Always remove temporary objects.
"""
from contextlib import contextmanager
import math
import re
import uuid

SOLUTION = "Setup1 : LastAdaptive"
TABLE = "Data Table"
ENTRY = re.compile(r"^\s*(R|L|Resistance|Inductance)\s*\(([^,()]+),([^,()]+)\)\s*$", re.I)


def _discover(report, names, context, log):
    keys = [(q, a, b) for q in ("r", "l") for a in names for b in names]
    matches = []
    kinds = list(report.GetAvailableReportTypes() or [])
    log("Available report types " + str(kinds))
    for kind in kinds:
        tag = re.sub("[^a-z0-9]", "", str(kind).lower())
        if not any(word in tag for word in ("eddycurrent", "acmagnetic", "aphi", "matrix")):
            continue
        if (TABLE not in list(report.GetAvailableDisplayTypes(kind) or []) or
                SOLUTION not in list(report.GetAvailableSolutions(kind) or [])):
            continue
        args = (kind, TABLE, SOLUTION, context)
        groups = list(report.GetAllCategories(*args) or [])
        log("%s Matrix1 groups %s" % (kind, groups))
        entries = {}
        for group in groups:
            tag = str(group).lower()
            if tag not in ("r", "l", "rl") and not any(
                    term in tag for term in ("matrix", "resistance", "inductance")):
                continue
            expressions = list(report.GetAllQuantities(*(args + (group,))) or [])
            log("%s %s quantities %s" % (kind, group, expressions))
            for expr in expressions:
                match = ENTRY.match(str(expr))
                if match:
                    op, a, b = [v.strip().lower() for v in match.groups()]
                    key = ("l" if op == "inductance" else op[0], a, b)
                    if key in keys:
                        entries.setdefault(key, set()).add(str(expr))
        if all(key in entries for key in keys):
            if any(len(entries[key]) != 1 for key in keys):
                raise ValueError("Ambiguous Matrix1 expressions")
            matches.append((kind, [next(iter(entries[key])) for key in keys]))
    if len(matches) != 1:
        raise ValueError("Found %d complete RL reports for %s" % (len(matches), names))
    return matches[0]


def _values(row, expressions, size):
    count = size * size
    if len(expressions) != 2 * count:
        raise ValueError("Incomplete Matrix1 data")
    frequencies = list(row.GetSweepValues("Freq", True))
    hits = [i for i, f in enumerate(frequencies) if abs(float(f) - 500000.) < .5]
    if len(hits) != 1 or len(frequencies) != 1:
        raise ValueError("Expected a single 500 kHz point for Matrix1")
    index = hits[0]
    result = []
    for j, expr in enumerate(expressions):
        # True requests SI regardless of the display units in the GUI.
        values = list(row.GetRealDataValues(expr, True))
        if len(values) != len(frequencies):
            raise ValueError("Unexpected data length for " + expr)
        if row.IsDataComplex(expr):
            imag = list(row.GetImagDataValues(expr, True))
            if len(imag) != len(frequencies) or float(imag[index]) != 0.:
                raise ValueError("Unexpected complex data for " + expr)
        value = float(values[index]) * (1.e3 if j < count else 1.e6)
        diagonal = (j % count) % (size + 1) == 0
        if math.isnan(value) or math.isinf(value) or (diagonal and value <= 0.):
            raise ValueError("Invalid value for " + expr)
        result.append(value)
    return result[:count], result[count:]


def matrix(design, signals, log):
    """Return full R in mOhm and L in uH, in the requested port order."""
    names = [str(n).lower() for n in signals]
    n = len(names)
    report = design.GetModule("ReportSetup")
    context = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    kind, expressions = _discover(report, names, context, log)
    log("Matrix1 ordered RL expressions %s" % expressions)
    rows = list(report.GetSolutionDataPerVariation(
        kind, SOLUTION, context, ["Freq:=", ["All"]], expressions) or [])
    try:
        if len(rows) != 1:
            raise ValueError("Expected a single Matrix1 variation")
        return tuple([a[i:i+n] for i in range(0, n*n, n)]
                     for a in _values(rows[0], expressions, n))
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def _finite(value):
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        raise ValueError("Nonfinite sample")
    return value


def _series(report, kind, solution, context, expr, axis):
    """Retrieve real SI values for one nominal variation. Never infer display units."""
    families = [axis + ":=", ["All"]]
    if kind == "Fields":
        families.extend(["Phase:=", ["0deg"]])
    rows = list(report.GetSolutionDataPerVariation(kind, solution, context, families, [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("Expected a single nominal variation for " + expr)
        row = rows[0]
        x = [_finite(v) for v in row.GetSweepValues(axis, True)]
        real = list(row.GetRealDataValues(expr, True))
        if not x or len(real) != len(x) or len(set(x)) != len(x):
            raise ValueError("Missing or ambiguous " + axis + " data for " + expr)
        if row.IsDataComplex(expr):
            imag = list(row.GetImagDataValues(expr, True))
            if len(imag) != len(x) or any(_finite(v) != 0. for v in imag):
                raise ValueError("Expected real data for " + expr)
        if axis == "Freq" and (len(x) != 1 or abs(x[0]-500000.) >= .5):
            raise ValueError("Expected a single 500 kHz sample for " + expr)
        if axis == "Pass" and any(p < 1 or p != int(p) for p in x):
            raise ValueError("Invalid pass number")
        return dict((int(p) if axis == "Pass" else p, _finite(v)) for p, v in zip(x, real))
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def _key(name):
    return re.sub("[^a-z0-9]", "", str(name).lower())


def _solid(report, axis, log):
    """Maxwell versions differ in report type and context for the same loss."""
    try:
        kinds = [k for k in report.GetAvailableReportTypes()
                 if any(s in _key(k) for s in ("acmagnetic", "eddycurrent", "aphi"))]
    except Exception:
        kinds = []
    for kind in kinds or ("AC Magnetic", "EddyCurrent"):
        solution = SOLUTION
        if axis == "Pass":
            try:
                solution = next(s for s in report.GetAvailableSolutions(kind)
                                if _key(s) == "setup1adaptivepass")
            except Exception:
                solution = "Setup1 : AdaptivePass"
        for context in (["Domain:=", "Sweep"], ["Context:=", "Matrix1", "Domain:=", "Sweep"]):
            args = (kind, "Data Table", solution, context)
            try:
                names = [str(expr) for g in report.GetAllCategories(*args)
                         if "loss" in _key(g)
                         for expr in report.GetAllQuantities(*(args + (g,)))
                         if _key(expr) in ("solidloss", "totalsolidloss")]
            except Exception:
                names = []
            try:
                if len(set(names)) > 1:
                    raise ValueError("Ambiguous Solid Loss expressions")
                expr = names[0] if names else "SolidLoss"
                loss = _series(report, kind, solution, context, expr, axis)
                if min(loss.values()) <= 0.:
                    raise ValueError("Expected positive total solid loss")
                log("%s %s %s %s in W: %s" % (kind, solution, context, expr, loss))
                return dict((x, 1000.*y) for x, y in loss.items())
            except Exception as exc:
                log("Solid Loss unavailable for %s %s %s. %s" % (kind, solution, context, exc))
    raise ValueError("Check Solution Data > Loss for " + axis)


def _mm(x):
    return "%.9fmm" % x


@contextmanager
def volume(editor, low, high, box=None, pin=None):
    """Temporary PM15 non-model integration box for a layer range or pin."""
    name = "PM_cut_" + uuid.uuid4().hex[:12]
    attrs = ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
             "Color:=", "(100 160 195)", "Transparency:=", .95,
             "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
             "SolveInside:=", False]
    if pin is None:
        # The Studio boundary fixture is centered and padded to three
        # times the device width. Stay clear of the lateral walls.
        left, front, _, right, back, _ = [v/2. for v in box]
    else:
        # The two leads can be on the same side of both coordinate axes.
        x, y, half = pin
        left, front, right, back = x-half, y-half, x+half, y+half
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", _mm(left),
                      "YPosition:=", _mm(front), "ZPosition:=", _mm(low),
                      "XSize:=", _mm(right-left), "YSize:=", _mm(back-front),
                      "ZSize:=", _mm(high-low)], attrs)
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model") or []):
            raise ValueError("Missing non-model volume " + name)
        yield name
    finally:
        editor.Delete(["NAME:Selections", "Selections:=", name])


def power_or_cut(design, body, sigma, slab=None, part=None):
    """Copper heat in mW, or signed -Jz averaged across a 1 mm slice in A."""
    fields = design.GetModule("FieldsReporter")
    expr = "PM_loss_" + uuid.uuid4().hex[:12]
    added = False
    fields.CalcStack("clear")
    try:
        fields.EnterQty("J")
        if part:
            fields.EnterVector([0., 0., -1.])
            fields.CalcOp("Dot")
            fields.CalcOp(part)
        else:
            fields.EnterQty("J")
            for op in ("Conj", "Dot", "Real"):
                fields.CalcOp(op)
        fields.EnterVol(body)
        if slab is not None:
            fields.CalcOp("Domain")
            fields.EnterVol(slab)
        fields.CalcOp("Integrate")
        fields.AddNamedExpression(expr, "Fields")
        added = True
        values = _series(design.GetModule("ReportSetup"), "Fields", SOLUTION, [], expr, "Freq")
        if part:
            return next(iter(values.values())) / .001
        mw = 500.*next(iter(values.values()))/sigma
        if mw < 0.:
            raise ValueError("Negative integrated loss")
        return mw
    finally:
        try:
            if added:
                fields.DeleteNamedExpr(expr)
        finally:
            fields.CalcStack("clear")
