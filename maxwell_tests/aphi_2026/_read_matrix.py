# -*- coding: utf-8 -*-
"""Read the saved Matrix1 RL report in P1, S1 order. AEDT IronPython 2.7."""
import math
import re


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


def _values(row, expressions):
    frequencies = list(row.GetSweepValues("Freq", True))
    hits = [i for i, f in enumerate(frequencies) if abs(float(f) - 500000.) < .5]
    if len(hits) != 1:
        raise ValueError("Missing or ambiguous 500 kHz point")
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
        value = float(values[index]) * (1.e3 if j < 4 else 1.e6)
        if math.isnan(value) or math.isinf(value) or (j in (0, 3, 4, 7) and value <= 0.):
            raise ValueError("Invalid value for " + expr)
        result.append(value)
    return result[:4], result[4:]


def read(design, signals, log):
    """Return R in mOhm and L in uH, each [11, 12, 21, 22]. No report edits."""
    try:
        names = [str(name).strip().lower() for name in signals]
        if len(names) != 2 or not all(names) or names[0] == names[1]:
            raise ValueError("Expected two distinct Matrix1 signals")
        report = design.GetModule("ReportSetup")
        context = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
        kind, expressions = _discover(report, names, context, log)
        log("Matrix1 ordered RL expressions %s" % expressions)
        rows = list(report.GetSolutionDataPerVariation(
            kind, SOLUTION, context, ["Freq:=", ["All"]], expressions) or [])
        if len(rows) != 1:
            raise ValueError("Expected exactly one saved variation")
        return _values(rows[0], expressions)
    except Exception as exc:
        raise ValueError("Matrix1 read failed (%s). Open Setup1 > Solutions > Matrix, "
                         "LastAdaptive, Matrix1 at 500 kHz. Capture both R and L "
                         "tables with signal labels and units." % exc)
