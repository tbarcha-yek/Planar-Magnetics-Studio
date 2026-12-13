# -*- coding: utf-8 -*-
"""Compare S1 copper loss in-plane on the saved 500 kHz PM_FWX_01 direct short.

Run from AEDT with pm_fwx_01_short_breakdown.py and pm_fwx_01_direct_short.py
in the same folder. All coordinates are in the builder's global mm frame.
"""
from __future__ import print_function

import io
import os
import sys
import tempfile
import uuid

if globals().get("__file__"):
    folder = os.path.dirname(os.path.abspath(__file__))
    if folder not in sys.path:
        sys.path.insert(0, folder)
import pm_fwx_01_short_breakdown as bd


OUTER_RADIUS_MM = 9.525
LIMIT_MM = 14.0
SLICE_KEYS = ("opposite", "facing", "tab_tips")
CONTROL_KEYS = ("mirror_minus", "mirror_plus")
CLOSURE_LIMIT_PCT = 2.0


def boxes(low_z, high_z):
    """The three slices tile the reference; the mirror windows overlap two slices."""
    lo, hi = -LIMIT_MM, LIMIT_MM
    regions = [
        ("whole", lo, lo, hi, hi),
        ("opposite", lo, lo, hi, 0.0),
        ("facing", lo, 0.0, hi, OUTER_RADIUS_MM),
        ("tab_tips", lo, OUTER_RADIUS_MM, hi, hi),
        ("mirror_minus", 5.0, -4.0, 6.0, -3.0),
        ("mirror_plus", 5.0, 3.0, 6.0, 4.0)]
    return [(name, (x1, y1, low_z, x2, y2, high_z)) for name, x1, y1, x2, y2 in regions]


def assess(values):
    """An absent or inconsistent sample is visible in the CSV and text report."""
    required = ("whole",) + SLICE_KEYS
    if any(k not in values for k in required) or values["whole"] <= 0:
        return None, "incomplete_partition"
    delta = 100 * (sum(values[k] for k in SLICE_KEYS) / values["whole"] - 1.)
    if abs(delta) > CLOSURE_LIMIT_PCT:
        return delta, "check_closure"
    if any(k not in values for k in CONTROL_KEYS):
        return delta, "controls_unavailable"
    for win, parent in zip(CONTROL_KEYS, ("opposite", "facing")):
        if values[win] > values[parent] * (1 + CLOSURE_LIMIT_PCT / 100.) + 1e-15:
            return delta, "check_controls"
    return delta, "ok"


def write_secondary_regions(design, directory):
    """Read average watts; write secondary_regions.csv and secondary_regions.txt."""
    explanation = [
        "PM_FWX_01 | S1 own foil levels | direct short, 500 kHz | mW average",
        "whole: independent integral over all S1 copper at that layer height.",
        "opposite: y<0; facing: 0<=y<=9.525 mm; tips: y>9.525 mm.",
        "tips is beyond the nominal annulus. Some of the root and pads lie in facing.",
        "Mirror windows at x=5..6 mm and y=-4..-3 or +3..+4 mm are equal-size",
        "patches of continuous foil. Read these separately from the three slices.",
        "All regions can contain fields from every winding. Closure target: 2%.",
        "",
        "layer   whole    opposite    facing      tips   mirror-   mirror+   closure%  status"]
    txt = os.path.join(directory, "secondary_regions.txt")
    prefix = "PMsec_" + uuid.uuid4().hex[:12]
    keys = ("whole",) + SLICE_KEYS + CONTROL_KEYS
    diagnostics = []
    issues = False
    try:
        editor = design.SetActiveEditor("3D Modeler")
        bd.validate(design, editor)
        # Studio's two-turn secondary opens toward +Y; the unslit back arc
        # reaches -Rout. The opposite-side fixture would reverse the labels.
        sb = bd.bbox(editor, "S1")
        if abs(sb[1] + OUTER_RADIUS_MM) > 0.15 or sb[4] <= OUTER_RADIUS_MM + 1.0:
            raise ValueError("S1 does not have the expected +Y terminal extent and opposite ring radius.")
        fields = design.GetModule("FieldsReporter")
        report = design.GetModule("ReportSetup")
        before = bd.measure(fields, report, prefix, "S1")
        if before <= 0:
            raise ValueError("Positive whole-body S1 heat is required at LastAdaptive.")
        with io.open(os.path.join(directory, "secondary_regions.csv"), "w", encoding="utf-8") as out:
            out.write(u"layer,turn,whole_mW,opposite_mW,facing_mW,tab_tips_mW,mirror_minus_mW,mirror_plus_mW,closure_pct,status\n")
            for kind, layer, a, b in reversed(bd.slabs()):
                if kind != "foil_level" or bd.layer_port(layer) != "S1":
                    continue
                turn = 1 if layer in (1, 5, 9) else 2
                values = {}
                for key, bounds in boxes(a, b):
                    name = "%s_%02d_%s" % (prefix, layer, key)
                    try:
                        with bd.sample_box(editor, name, bounds) as volume:
                            values[key] = bd.measure(fields, report, prefix, "S1", volume)
                    except Exception as error:
                        diagnostics.append("L%02d %s unavailable: %s" % (layer, key, error))
                delta, status = assess(values)
                issues = issues or status != "ok"
                numbers = [1000 * values[k] if k in values else None for k in keys] + [delta]
                formatted = [u"" if x is None else u"%.12g" % x for x in numbers]
                out.write(u",".join([u"%d" % layer, u"%d" % turn] + formatted + [status]) + u"\n")
                out.flush()
                columns = ["%8s" % ("--" if x is None else "%.4f" % x) for x in numbers]
                explanation.append("L%02d %s  %s" % (layer, " ".join(columns), status))
        after = bd.measure(fields, report, prefix, "S1")
        if abs(after - before) > max(1e-12, 1e-6 * before):
            raise ValueError("The independent whole-body integral changed during sampling.")
        if issues:
            raise ValueError("One or more rows are flagged. Treat them as incomplete; see the diagnostics.")
        explanation.append("All six partitions closed within the stated tolerance.")
    except Exception as error:
        diagnostics.append("Review incomplete: %s" % error)
        raise
    finally:
        with io.open(txt, "w", encoding="utf-8") as out:
            out.write(u"\n".join(explanation + diagnostics) + u"\n")
    return txt


def run(desktop):
    project = desktop.GetActiveProject()
    if project is None or project.GetActiveDesign() is None:
        raise ValueError("Open the solved PM_FWX_01_short.aedt project.")
    path = project.GetPath()
    if not path or not os.path.isdir(path):
        raise ValueError("Reopen the saved project and its results directory.")
    directory = tempfile.mkdtemp(prefix="PM_Secondary_Regions_", dir=path)
    desktop.AddMessage("", "", 0, "Secondary saved-field output: " + directory)
    try:
        result = write_secondary_regions(project.GetActiveDesign(), directory)
    except Exception:
        desktop.AddMessage("", "", 1, "Incomplete secondary field review: " + directory)
        raise
    desktop.AddMessage("", "", 0, "Secondary field review complete: " + result)
    return result


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
