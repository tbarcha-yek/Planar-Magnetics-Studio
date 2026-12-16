# -*- coding: utf-8 -*-
"""PM_FWX_01 Case C | AEDT 2026 R1 | Run Script on the saved PM_C_Pads design.

Standalone report reader for an interrupted solve. No analysis, design edits,
project saves or Fields Calculator operations. For an optional comparison,
place this file next to the matching 03 export's summary.txt and board_boxes.csv.
Output is a new C_check_* folder beside this script. The two input files
are never overwritten. An empty or invalid report is never treated as zero.
"""
from __future__ import print_function
import io
import math
import os
import re
import tempfile
import traceback

LAST = "Setup1 : LastAdaptive"
KIND = "AC Magnetic"
MATRIX = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
PLAIN = ["Domain:=", "Sweep"]
CONTACT = re.compile(r"(?:^|_)PM_W0([12])_(IN|OUT)_0([1-4])(_ref)?$", re.I)
DIAG = re.compile(r"^(R|L|Resistance|Inductance)\s*\(([^,]+),\s*([^,]+)\)$", re.I)


def number(x):
    v = float(x)
    if math.isnan(v) or math.isinf(v):
        raise ValueError("nonfinite value %s" % x)
    return v


def simple(name):
    return re.sub("[^a-z0-9]", "", str(name).lower())


def fetch(report, sol, ctx, expr, axis, log):
    """Request exactly one quantity, preserving the native value and SI scale."""
    rows = list(report.GetSolutionDataPerVariation(
        KIND, sol, ctx, [axis + ":=", ["All"]], [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("expected one variation, got %d" % len(rows))
        row = rows[0]
        x = [number(v) for v in row.GetSweepValues(axis, True)]
        real = list(row.GetRealDataValues(expr, True))
        imag = (list(row.GetImagDataValues(expr, True)) if row.IsDataComplex(expr)
                else [0.] * len(real))
        if not x or len(real) != len(x) or len(imag) != len(x) or len(set(x)) != len(x):
            raise ValueError("ambiguous or missing sweep")
        try:
            units = row.GetDataUnits(expr)
            display = list(row.GetRealDataValues(expr, False))
        except Exception:
            units, display = "unknown", []
        out = {}
        for k, a in enumerate(x):
            log(u"%s | %s | %s=%s | %s | SI real,imag=%s,%s | displayed real=%s %s" %
                (sol, ctx, axis, a, expr, real[k], imag[k],
                 display[k] if k < len(display) else "?", units))
            try:
                out[a] = complex(number(real[k]), number(imag[k]))
            except (TypeError, ValueError, OverflowError):
                log("Invalid sample at %s=%s" % (axis, a))
        if axis == "Pass":
            if not out or any(a != int(a) or a < 1 for a in out):
                raise ValueError("no usable pass series")
            return out
        hits = [out[a] for a in out if abs(a - 500000.) < .5]
        if len(hits) != 1:
            raise ValueError("missing, nonfinite or ambiguous 500 kHz data")
        return hits[0]
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def quantities(report, sol, ctx, log):
    args = (KIND, "Data Table", sol, ctx)
    groups = list(report.GetAllCategories(*args) or [])
    log("%s | %s | groups %s" % (sol, ctx, groups))
    for group in groups:
        key = simple(group)
        if "loss" in key:
            tag = "W"
        elif "terminal" in key and "current" in key:
            tag = "A"
        elif "terminal" in key and "voltage" in key:
            tag = "V"
        elif key in ("l", "r", "rl", "resistance", "inductance") and ctx == MATRIX:
            tag = "matrix"
        else:
            continue
        if sol != LAST and tag != "W":
            continue
        try:
            found = list(report.GetAllQuantities(*(args + (group,))) or [])
        except Exception as exc:
            log("Cannot enumerate %s: %s" % (group, exc))
            continue
        for name in found:
            name = str(name).strip()
            if tag == "W" and simple(name) not in ("solidloss", "totalsolidloss", "coreloss"):
                continue
            if tag == "matrix":
                m = DIAG.match(name)
                if not m or m.group(2).strip().lower() != m.group(3).strip().lower():
                    continue
                pin = CONTACT.search(m.group(2).strip())
                if not pin or pin.group(2).upper() != "IN" or pin.group(3) != "1":
                    continue
            yield tag, name


def read_context(report, sol, ctx, log):
    data = {}
    try:
        for tag, expr in quantities(report, sol, ctx, log):
            try:
                value = fetch(report, sol, ctx, expr, "Freq" if sol == LAST else "Pass", log)
                if tag == "matrix" and (value.real <= 0 or value.imag != 0):
                    raise ValueError("invalid diagonal sample %s" % value)
                data[(tag, expr)] = value
            except Exception as exc:
                log("Unavailable %s: %s" % (expr, exc))
    except Exception as exc:
        log("Unavailable %s / %s: %s" % (sol, ctx, exc))
    return data


def solid(values):
    hits = [z for (tag, expr), z in values.items()
            if tag == "W" and simple(expr) in ("solidloss", "totalsolidloss")]
    return hits[0] if len(hits) == 1 else None


def valid_loss(z):
    return z is not None and z.imag == 0. and z.real > 0.


def contact_summary(values):
    # Only combine the actual 16 pin names. Never sum a proxy total with its pins.
    pins = {}
    for (tag, expr), z in values.items():
        if tag not in ("A", "V") or "(" not in expr or not expr.endswith(")"):
            continue
        node = expr.split("(", 1)[1][:-1].strip()
        m = CONTACT.search(node)
        if not m:
            continue
        winding, side, idx, ref = m.groups()
        if (side.upper() == "OUT") != bool(ref):
            continue
        key = (tag, winding, side.upper(), idx)
        if key in pins:
            return ["Ambiguous contact names. See details.txt."]
        pins[key] = z
    lines = []
    watts = 0.
    for winding, label in (("1", "P1"), ("2", "S1")):
        for side in ("IN", "OUT"):
            keys = [(winding, side, str(i)) for i in range(1, 5)]
            if all(("A",)+k in pins for k in keys):
                i = sum(pins[("A",)+k] for k in keys)
                lines.append("%s %-3s  four-pin current sum  %+.8g %+.8gj A" %
                             (label, side, i.real, i.imag))
            if all((tag,)+k in pins for tag in ("V", "A") for k in keys):
                watts += .5 * sum((pins[("V",)+k]*pins[("A",)+k].conjugate()).real for k in keys)
    if len(pins) == 32:
        lines.append("All 16 contacts, 0.5 Re sum(V conj(I)) = %.10g W (peak, inward positive)" % watts)
    else:
        lines.append("Incomplete individual V/I data. No terminal power inferred. See details.txt.")
    return lines


def previous(folder, project, lines):
    """Only compare an adjacent complete 03 export matching the active project."""
    path = os.path.join(folder, "summary.txt")
    if not os.path.isfile(path):
        return None
    with io.open(path, "r", encoding="utf-8-sig") as f:
        summary = f.read().splitlines()
    left, sep, right = summary[0].partition("|")
    if not sep or left.strip() != project + " / PM_C_Pads" or right.strip() != LAST:
        raise ValueError("adjacent summary belongs to a different project or solution")
    pcb = [line.split() for line in summary if line.split()[:1] == ["PCB"]]
    if len(pcb) != 1 or len(pcb[0]) != 4:
        raise ValueError("missing 03 PCB row")
    reference = [number(x) for x in pcb[0][1:]]
    expected = set("L%02d_%s_%d" % (layer, owner, n) for layer in range(1, 12)
                   for owner in ("P1","S1") for n in range(5 if layer % 2 else 1))
    boxes = {}
    with io.open(os.path.join(folder,"board_boxes.csv"), "r", encoding="utf-8-sig") as f:
        if f.readline().strip() != "zone,winding,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,mW":
            raise ValueError("unknown box format")
        for row in f:
            items = row.strip().split(",")
            name = items[0]
            if (len(items) != 9 or name not in expected or name in boxes or
                    items[1] != name.split("_")[1] or number(items[-1]) < 0):
                raise ValueError("invalid or duplicate box")
            boxes[name] = number(items[-1])
    if set(boxes) != expected:
        raise ValueError("incomplete 70-box export")
    sums = [sum(v for k,v in boxes.items() if k.split("_")[1] == owner) for owner in ("P1","S1")]
    if any(abs(a-b) > 2.e-6 + 1.e-9*abs(b) for a,b in zip(sums+[sum(sums)],reference)):
        raise ValueError("box/summary mismatch")
    top = sorted(boxes, key=boxes.get, reverse=True)[:4]
    lines.append("Previous 03 field integral, mW  P1 %.9g  S1 %.9g  total %.9g" % tuple(reference))
    lines.append("Largest zones, mW  " + "  ".join("%s %.7g" % (k,boxes[k]) for k in top))
    return reference[2]*.001


def run(desktop):
    project = desktop.GetActiveProject()
    d = project.GetActiveDesign() if project else None
    if not d or str(d.GetName()).split(";")[-1] != "PM_C_Pads":
        raise ValueError("Activate the saved Case C design PM_C_Pads first.")
    solution_type = (u"%s" % d.GetSolutionType()).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    if "aphi" not in simple(solution_type):
        raise ValueError("Expected an A-Phi design.")
    folder = os.path.dirname(os.path.abspath(__file__))
    target = tempfile.mkdtemp(prefix="C_check_", dir=folder)
    desktop.AddMessage("", "", 0, "Case C report folder " + target)
    title = str(project.GetName())
    lines = [title+" / PM_C_Pads   |   Saved reports only   |   500 kHz target",
             "Diagnostic only. LastAdaptive identity and convergence require verification."]
    with io.open(os.path.join(target, "details.txt"), "w", encoding="utf-8") as notes:
        def log(text):
            notes.write(u"%s\n" % text)
            notes.flush()
        try:
            report = d.GetModule("ReportSetup")
            try:
                names = [str(s) for s in report.GetAvailableSolutions(KIND)]
            except Exception:
                names = []
            log("Available solutions: %s" % names)
            sol = next((s for s in names if simple(s) == "setup1adaptivepass"), None)
            series = None
            for ctx in ((PLAIN, MATRIX, []) if sol else ()):
                trial = solid(read_context(report, sol, ctx, log))
                if trial and (not series or len(trial) > len(series)):
                    series = trial
                if series and len(series) > 1:
                    break
            if series:
                lines.append("AdaptivePass | Solid Loss (mW), last available passes")
                lines.append("  ".join("%d = %.9g" % (p, 1000.*series[p].real)
                                      if valid_loss(series[p]) else "%d = invalid" % p
                                      for p in sorted(series)[-5:]))
            else:
                lines.append("Pass history unavailable via reports. Check Solutions > Loss.")
            try:
                old = previous(folder, title, lines)
            except Exception as exc:
                old = None
                log("03 files skipped: %s" % exc)
                lines.append("Adjacent 03 files could not be verified. See details.txt.")
            found = []
            prior = None
            for label, ctx in (("Sweep", PLAIN), ("Matrix1", MATRIX)):
                values = read_context(report, LAST, ctx, log)
                z = solid(values)
                if valid_loss(z):
                    found.append(z.real)
                    lines.append("%s | Native Solid Loss %.10g W = %.10g mW" %
                                 (label, z.real, z.real*1000.))
                    if old is not None:
                        lines.append("03 / native Solid Loss = %.9g (same project, verify same pass)" %
                                     (old/z.real))
                else:
                    lines.append(label+" | No usable native Solid Loss in this context.")
                contacts = contact_summary(values)
                if contacts != prior:
                    lines.extend(contacts)
                else:
                    lines.append("Same terminal check as Sweep.")
                prior = contacts
                if label == "Matrix1" and not any(tag == "matrix" for tag, expr in values):
                    lines.append("No valid sampled contact diagonals. Check Solutions > Matrix.")
                for (tag, expr), value in sorted(values.items()):
                    if tag == "matrix":
                        first = expr.split("(")[1].split(",")[0].strip()
                        unit = "ohm" if simple(expr.split("(")[0]).startswith("r") else "H"
                        lines.append("Contact sample only  %s %s  %.9g %+.9gj %s" %
                                     (expr.split("(")[0], first[-12:], value.real, value.imag, unit))
            if not found:
                lines.append("Read Solid Loss and its units in Solutions > Loss, including passes 12 and 13 if present.")
            lines.append("Contact samples do not establish a complete winding matrix.")
        except Exception:
            log(traceback.format_exc())
            lines.append("Report query interrupted. See details.txt and the native Loss tab.")
    path = os.path.join(target,"native_check.txt")
    with io.open(path,"w",encoding="utf-8") as stream:
        stream.write(u"\n".join(lines)+u"\n")
    desktop.AddMessage("", "", 0, "Saved Case C diagnostic: " + path)
    return path


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
