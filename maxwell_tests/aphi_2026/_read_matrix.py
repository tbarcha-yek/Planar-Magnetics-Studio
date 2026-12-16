# -*- coding: utf-8 -*-
"""Read the saved Matrix1 winding or contact RL report. AEDT IronPython 2.7."""
import io
import math
import os
import re
import runpy


HERE = os.path.dirname(os.path.abspath(__file__))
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
        value = float(values[index]) * (1.e3 if j < count else 1.e6)
        diagonal = (j % count) % (size + 1) == 0
        if math.isnan(value) or math.isinf(value) or (diagonal and value <= 0.):
            raise ValueError("Invalid value for " + expr)
        result.append(value)
    return result[:count], result[count:]


def _save_contacts(directory, labels, r, l):
    path = os.path.join(directory, "matrix_contacts.csv")
    with io.open(path, "w", encoding="utf-8") as stream:
        stream.write(u"row_signal,col_signal,R_mOhm,L_uH\n")
        for k, (rv, lv) in enumerate(zip(r, l)):
            i, j = divmod(k, len(labels))
            stream.write(u'"%s","%s",%.17g,%.17g\n' %
                         (labels[i].replace('"', '""'), labels[j].replace('"', '""'), rv, lv))
    return path


def read(design, signals, log, directory=None):
    """Return R in mOhm and L in uH, each [11, 12, 21, 22]. P1 signals precede S1."""
    labels = [str(name).strip() for name in signals]
    names = [name.lower() for name in labels]
    size = len(names)
    if size not in (2, 8) or not all(names) or len(set(names)) != size:
        raise ValueError("Expected two or eight distinct Matrix1 signals in P1, S1 order.")
    try:
        report = design.GetModule("ReportSetup")
        context = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
        kind, expressions = _discover(report, names, context, log)
        log("Matrix1 ordered RL expressions %s" % expressions)
        rows = list(report.GetSolutionDataPerVariation(
            kind, SOLUTION, context, ["Freq:=", ["All"]], expressions) or [])
        if len(rows) != 1:
            raise ValueError("Expected exactly one saved variation")
        r, l = _values(rows[0], expressions, size)
    except Exception as exc:
        raise ValueError("Matrix1 read failed (%s). Open Setup1 > Solutions > Matrix, "
                         "LastAdaptive, Matrix1 at 500 kHz. Capture the complete %dx%d R and L "
                         "tables at full precision with row and column labels and units." %
                         (exc, size, size))
    if size == 2:
        return r, l
    if directory:
        log("Saved raw 8x8 R and L contact matrices in " + _save_contacts(directory, labels, r, l))
    reduce_contacts = runpy.run_path(os.path.join(HERE, "_parallel.py"))["reduce_contacts"]
    result = reduce_contacts(r, l)
    log("Reduced 8x8 contact impedance to 2x2 winding impedance. "
        "P1 contacts %s. S1 contacts %s." % (labels[:4], labels[4:]))
    return result
