# -*- coding: utf-8 -*-
"""PM_FWX_01, AEDT 2026 R1, IronPython 2.7. Saved C1 fields only.

Place beside 03_export_active.py in the extracted kit. Activate the original
PM_C1_OpenP1 design, Global/mm, clear the Fields Calculator stack and use
Tools > Run Script. Read runs/contact_*/contacts.txt. No solve or project save.
Temporary non-model boxes and expressions use the same helpers as script 03.
All windows include real copper. Use them for localization only.
"""
from __future__ import print_function
import io
import math
import os
import runpy
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = (.15, .30, .60)
ZFOIL = 1.970  # L01 spans 1.970-2.040 mm in the supplied fixture.


def square(x, y, width):
    h = width / 2.
    return (x-h, x+h, y-h, y+h, ZFOIL, 2.040)


def remainder(box, window):
    """Five nonoverlapping volumes fill the original box outside the window."""
    a, b, c, d, e, f = box
    l, r, s, t, z, top = window
    if not (a < l < r < b and c < s < t < d and e < z < top == f):
        raise ValueError("Window must lie within the L01 strip and end at the top.")
    return [(a,b,c,d,e,z), (a,l,c,d,z,f), (r,b,c,d,z,f),
            (l,r,c,s,z,f), (l,r,t,d,z,f)]


def locations(spec, zones):
    if spec.get("port_pins") != {"S1": (1,)}:
        raise ValueError("The C1 kit must select S1 pin 01 only.")
    for index, kind, key in [(6, "in", "L01_S1_3"), (8, "out", "L01_S1_2")]:
        site = spec["sites"][index]
        if site["kind"] != kind or site["winding"] != "S1":
            raise ValueError("Unexpected C1 layout.")
        centers = [(x + spec["contact_offset_mm"], y)
                   for x, y in site["barrels"][:2]]
        # The kit offsets both contacts toward +X, including the return.
        remainder(zones[key], square(centers[0][0], centers[0][1], SIZES[-1]))
        yield kind.upper(), key, zones[key], centers[0], centers[1]


def measure(spec, zones, read):
    rows = []
    for side, key, parent, active, control in locations(spec, zones):
        x, y = active
        boxes = [square(x, y, w) for w in SIZES]
        total = read(key, parent)
        if not total > 0.:
            raise ValueError("No measurable field in " + key)
        samples = [read("%s_%.2f" % (side, w), box) for w, box in zip(SIZES, boxes)]
        other = read(side + "_pin02_location", square(control[0], control[1], .30))
        parts = [read("%s_outside_%d" % (side, i), box)
                 for i, box in enumerate(remainder(parent, boxes[1]))]
        delta = samples[1] + math.fsum(parts) - total
        rows.append((side, key, active, total, samples, other, math.fsum(parts), delta))
    return rows


def summarize(rows, native):
    lines = ["All losses in mW. Nested squares on the 70 um L01 copper. Do not add columns.",
             "Side  Full strip    0.15 mm    0.30 mm    0.60 mm   pin02*    Outside**   Error**"]
    warnings = []
    for side, key, xy, total, values, other, outside, delta in rows:
        lines.append("%-4s %11.6f %10.6f %10.6f %10.6f %9.6f %11.6f %+10.6f" %
                     ((side, total) + tuple(values) + (other, outside, delta)))
        series = [0.] + values + [total]
        if any(a > b + .001 for a, b in zip(series, series[1:])):
            warnings.append(side + " nested loss decreases by more than 0.001 mW.")
        if abs(delta) > .01:
            warnings.append(side + " partition mismatch exceeds 0.01 mW. Inspect the samples.")
    pair = math.fsum(row[4][1] for row in rows)
    lines.extend(["Native Solid Loss %.6f mW. Both 0.30 mm windows %.6f mW (%.4f%% of native)." %
                  (native, pair, 100. * pair / native),
                  "* Same 0.30 mm square on the unexcited 02 land, at the same offset.",
                  "** Rest of each strip integrated separately. Error = 0.30 mm + outside - full strip."])
    for side, key, xy, total, values, other, outside, delta in rows:
        lines.append("%s  %s  center (%.6f, %.6f) mm" % (side, key, xy[0], xy[1]))
    if math.fsum(row[3] for row in rows) > native + .01:
        warnings.append("The two full strips exceed native loss. Verify the saved fields.")
    lines.extend("CHECK " + item for item in warnings)
    lines.append("Windows include actual copper. Localization alone cannot establish cause or convergence.")
    return lines, warnings


def evaluate(desktop, directory, log):
    kit = runpy.run_path(os.path.join(HERE, "_case.py"))
    load = kit["load"]
    pads, ex, reader = load("_pads"), load("_export"), load("04_check_C_saved")
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    ed = kit["check"](design, "C1", log)
    ports = pads["check_ports"](design, log, case="C1")
    signals, _ = kit["report_sources"]("C1", ports)
    spec = pads["layout_spec"](case="C1")
    zones = dict((key, box) for key, owner, box in ex["REGIONS"]() if owner == "S1")
    solution = ex["SOLUTION"]
    values = reader["read_context"](design.GetModule("ReportSetup"), solution, reader["PLAIN"], log)
    native = reader["solid"](values)
    if not reader["valid_loss"](native):
        raise ValueError("Missing saved 500 kHz Solid Loss for C1.")
    details, issues = [], []
    terminal = ex["_contacts"](values, reader["CONTACT"], "C1", signals, details, issues)
    if issues:
        raise ValueError("Check the C1 active contacts. " + " ".join(issues))
    path = os.path.join(directory, "windows.csv")
    with io.open(path, "w", encoding="utf-8") as out:
        out.write(u"sample,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,mW\n")

        def read(name, bounds):
            with ex["mask"](ed, bounds) as volume:
                mw = ex["power"](design, volume)
            out.write(u"%s,%s,%.12g\n" % (name, ",".join("%.8f" % x for x in bounds), mw))
            return mw

        rows = measure(spec, zones, read)
    lines, warnings = summarize(rows, 1000. * native.real)
    if terminal is None or abs(terminal / (1000. * native.real) - 1.) > ex["TOL"]:
        warnings.append("Terminal and native power disagree by over 2% or terminal power is unavailable.")
        lines.append("CHECK " + warnings[-1])
    result = os.path.join(directory, "contacts.txt")
    with io.open(result, "w", encoding="utf-8") as out:
        out.write(u"%s / PM_C1_OpenP1 | %s | 500 kHz | S1 1 A peak\n" %
                  (project.GetName(), solution))
        out.write(u"\n".join(lines + details) + u"\n")
    return result, warnings


def run(desktop):
    if not os.path.isfile(os.path.join(HERE, "_case.py")):
        raise ValueError("Place this file beside 03_export_active.py in the extracted C1 kit.")
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    directory = tempfile.mkdtemp(prefix="contact_", dir=root)
    path = os.path.join(directory, "run_log.txt")

    def log(msg):
        with io.open(path, "a", encoding="utf-8") as f:
            f.write(u"%s\n" % msg)
        if msg.startswith("CHECK"):
            desktop.AddMessage("", "", 1, msg)

    desktop.AddMessage("", "", 0, "C1 contact check " + directory)
    try:
        result, warnings = evaluate(desktop, directory, log)
        desktop.AddMessage("", "", 1 if warnings else 0, "C1 contact results " + result)
        return result
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "C1 contact check incomplete. See " + path)
        raise


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
