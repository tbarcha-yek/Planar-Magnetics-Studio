# -*- coding: utf-8 -*-
"""PM_FWX_01, saved secondary-only boundary solution. Standalone AEDT IronPython.

Open PM_FWX_01_secondary_only_*.aedt and activate pm_fwx_01_eddy_boundary.
Leave its results alongside the project. Use Global coordinates and mm.
Start with an empty field calculator stack. Tools > Run Script > this file.
Reads Setup1 LastAdaptive at 500 kHz. No Analyze, Save or source changes.
Temporary non-model masks and calculator expressions are removed after use.
"""
from __future__ import print_function

import io
import math
import os
import re
import tempfile
import uuid
from contextlib import contextmanager

SOLUTION = "Setup1 : LastAdaptive"
TOP, WALL = 2.040, 11.820
R_BODY = 9.525
LAYERS = ("L02", "L04", "L06", "L08", "L10")
# Heights in global mm, ordered from the lead entry face down.
LEVELS = ((1.773, 1.843), (1.379, 1.449), (.985, 1.055), (.591, .661), (.197, .267))
GAPS = ("top_stub", "gap02_04", "gap04_06", "gap06_08", "gap08_10", "bottom_stub")
# pm_fwx_01_boundary_secondary_only.py. Sites 0 and 5 are the two terminals.
# Full-height copper is already bored to r=.215 mm in the saved P1 solid.
SITES = (
    ((-6.731990, -8.793232), (-5.556476, -9.579468), (-5.751115, -8.598593), (-6.537351, -9.774107)),
    ((-4.491384,-10.122653), (-3.164716,-10.612502), (-3.583125, -9.704243), (-4.072975,-11.030911)),
    ((-2.002198,-10.891824), (-0.597802,-11.058176), (-1.216824,-10.272802), (-1.383176,-11.677198)),
    (( 0.597802,-11.058176), ( 2.002198,-10.891824), ( 1.216824,-10.272802), ( 1.383176,-11.677198)),
    (( 3.164716,-10.612502), ( 4.491384,-10.122653), ( 3.583125, -9.704243), ( 4.072975,-11.030911)),
    (( 5.556476, -9.579468), ( 6.731990, -8.793232), ( 5.751115, -8.598593), ( 6.537351, -9.774107)),
)
# Target of the integration checks, independent of the 5% model target.
TOL_PCT = 2.0


def milliwatts(report, expression, field=False):
    families = ["Freq:=", ["All"], "N_pri:=", ["Nominal"], "N_sec:=", ["Nominal"]]
    context = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    if field:
        families += ["Phase:=", ["0deg"]]
        context = []
    data = list(report.GetSolutionDataPerVariation(
        "Fields" if field else "EddyCurrent", SOLUTION, context, families, [expression]) or [])
    if len(data) != 1:
        raise ValueError("Expected one nominal saved variation for " + expression)
    row = data[0]
    frequencies = list(row.GetSweepValues("Freq", True))
    values = list(row.GetRealDataValues(expression, True))
    hits = [i for i, f in enumerate(frequencies) if abs(float(f)-500000.) < .5]
    if len(hits) != 1 or len(values) != len(frequencies):
        raise ValueError("Expected one saved 500 kHz value for " + expression)
    i = hits[0]
    q = 1000. * float(values[i])
    if (math.isnan(q) or math.isinf(q) or q < 0. or
            (row.IsDataComplex(expression) and float(row.GetImagDataValues(expression, True)[i]) != 0.)):
        raise ValueError("Invalid time-average power for " + expression)
    return q


def power(calc, report, mask=None):
    # Same SI cycle-average density as pm_fwx_01_boundary_winding_loss.py.
    # Restrict the field to P1 BEFORE applying each sampling volume.
    name = "PM_P1_heat_" + uuid.uuid4().hex[:12]
    calc.CalcStack("clear")
    calc.EnterQty("OhmicLoss")
    calc.EnterVol("P1")
    if mask:
        calc.CalcOp("Domain")
        calc.EnterVol(mask)
    calc.CalcOp("Integrate")
    calc.AddNamedExpression(name, "Fields")
    try:
        return milliwatts(report, name, True)
    finally:
        calc.DeleteNamedExpr(name)


def bounds(ed, name):
    try:
        box = tuple(map(float, ed.GetObjectBoundingBox(name)))
        if len(box) == 6:
            return box
    except Exception:
        pass
    pts = [list(map(float, ed.GetVertexPosition(int(v)))) for v in ed.GetVertexIDsFromObject(name)]
    if not pts:
        raise ValueError("No geometry for " + name)
    axes = list(zip(*pts))
    return tuple(min(a) for a in axes) + tuple(max(a) for a in axes)


def check_case(project, design, log):
    label = str(design.GetName()).split(";")[-1].lower()
    if (label != "pm_fwx_01_eddy_boundary" or design.GetDesignType() != "Maxwell 3D" or
            str(design.GetSolutionType()).lower().replace(" ", "") not in ("eddycurrent", "acmagnetic")):
        raise ValueError("Activate pm_fwx_01_eddy_boundary in the solved secondary-only project.")
    ed = design.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or str(ed.GetModelUnits()).lower() != "mm":
        raise ValueError("Use the original Global coordinates and mm.")
    if not set(("PCB", "P1", "S1")).issubset(ed.GetObjectsInGroup("Solids") or []):
        raise ValueError("Expected PCB and united P1 and S1 solids.")
    for name, top in (("PCB", TOP), ("P1", WALL), ("S1", WALL)):
        b = bounds(ed, name)
        if not (abs(b[2]) < .002 and abs(b[5]-top) < .002 and
                max(abs(b[i]) for i in (0, 1, 3, 4)) < 14.):
            raise ValueError("Unexpected PM_FWX_01 boundary geometry at " + name)
    # Some versions do not expose the winding current property. The two
    # independent winding report readings below provide a second case check.
    verified = True
    for name, expected in (("pri", 0.), ("sec", 1.)):
        try:
            node = design.GetChildObject("Excitations").GetChildObject(name)
            if "Current" not in list(node.GetPropNames() or []):
                raise ValueError("No Current property")
            current = float(node.GetPropSIValue("Current"))
        except Exception:
            verified = False
            continue
        if not abs(current-expected) < 1.e-8:
            raise ValueError("Wrong drive on %s. Expected pri=0 A and sec=1 A peak." % name)
    if not verified:
        if not str(project.GetName()).lower().startswith("pm_fwx_01_secondary_only"):
            raise ValueError("Cannot verify sources. Open the original PM_FWX_01_secondary_only_* project.")
        log("CHECK current readback unavailable. Verify 0 A pri, 1 A peak sec in the saved case.")
    return ed, verified


def mm(value):
    return "%.7fmm" % value


@contextmanager
def sample(ed, z0, z1, y0=-14., y1=14., disk=None):
    if not (0. <= z0 < z1 <= WALL and -14. <= y0 < y1 <= 14.):
        raise ValueError("Invalid sampling limits.")
    name = "PM_P1_mask_" + uuid.uuid4().hex[:12]
    attrs = ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#", "Color:=", "(100 160 195)",
             "Transparency:=", .95, "PartCoordinateSystem:=", "Global",
             "MaterialValue:=", '"vacuum"', "SolveInside:=", False]
    if disk:
        x, y, r = disk
        ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", mm(x), "YCenter:=", mm(y),
                           "ZCenter:=", mm(z0), "Radius:=", mm(r), "Height:=", mm(z1-z0),
                           "WhichAxis:=", "Z", "NumSides:=", "0"], attrs)
    else:
        ed.CreateBox(["NAME:BoxParameters", "XPosition:=", "-14mm", "YPosition:=", mm(y0),
                      "ZPosition:=", mm(z0), "XSize:=", "28mm", "YSize:=", mm(y1-y0),
                      "ZSize:=", mm(z1-z0)], attrs)
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise RuntimeError("Temporary mask was not recognized as non-model.")
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def regions():
    # Write the box samples first so that the layer heat survives a failed
    # cylinder read. No barrel heat can appear above the y=0 cut.
    yield "board", 0., TOP, -14., 14., None
    yield "leads", TOP, WALL, -14., 14., None
    yield "opposite", 0., TOP, 0., 14., None
    yield "facing_all", 0., TOP, -14., 0., None
    for key, (lo, hi) in zip(LAYERS, LEVELS):
        yield key, lo, hi, -14., 14., None
        yield key+"_opp", lo, hi, 0., 14., None
        yield key+"_end", lo, hi, -14., 0., None
    lower = [pair[1] for pair in LEVELS] + [0.]
    upper = [TOP] + [pair[0] for pair in LEVELS]
    for key, lo, hi in zip(GAPS, lower, upper):
        yield key, lo, hi, -14., 14., None
    yield "body", 0., TOP, -14., 14., (0., 0., R_BODY)
    for key, (lo, hi) in zip(LAYERS, LEVELS):
        yield key+"_body", lo, hi, -14., 14., (0., 0., R_BODY)
    for site, holes in enumerate(SITES):
        for hole, (x, y) in enumerate(holes):
            yield "via%d_%d" % (site, hole), 0., TOP, -14., 14., (x, y, .250)


def convergence(design, folder):
    """Export native pass history when available. Never request more passes."""
    path = os.path.join(folder, "Setup1.conv")
    try:
        design.ExportConvergence("Setup1", "", path)
        with io.open(path, "rb") as f:
            data = f.read()
        if not data:
            raise ValueError("Empty convergence export")
    except Exception:
        return "Convergence unavailable. See Setup1 > Convergence."
    text = data.replace(b"\x00", b"").decode("ascii", "ignore")
    counts = re.search(r"Completed\s*:\s*(\d+)", text, re.I)
    pairs = [re.search(label + r"\s*:\s*\(([^()\r\n]{1,45})\)", text, re.I)
             for label in ("Current", "Target")]
    if counts and all(pairs):
        return "Passes %s   Energy error / delta (%%)  %s   target %s" % (
            counts.group(1), pairs[0].group(1), pairs[1].group(1))
    return "See Setup1.conv for the native pass history."


def pct(q, ref):
    if ref <= 0.:
        raise ValueError("Nonpositive reference for a required integration check.")
    return 100.*(q-ref)/ref


def partition(v):
    """Check independent integrals, then derive nonoverlapping regions in mW."""
    checks = [pct(v["whole"], v["report"]), pct(v["board"]+v["leads"], v["whole"]),
              pct(v["opposite"]+v["facing_all"], v["board"])]
    gap_sum = sum(v[k] for k in GAPS)
    checks += [pct(sum(v[k] for k in LAYERS)+gap_sum, v["board"]),
               pct(sum(v[k+"_opp"] for k in LAYERS), v["opposite"]),
               pct(sum(v[k+"_end"] for k in LAYERS)+gap_sum, v["facing_all"]),
               pct(sum(v[k+"_body"] for k in LAYERS), v["body"])]
    nonnegative = []
    for key in LAYERS:
        checks.append(pct(v[key+"_opp"]+v[key+"_end"], v[key]))
        v[key+"_tips"] = v[key]-v[key+"_body"]
        v[key+"_front"] = v[key+"_body"]-v[key+"_opp"]
        nonnegative.extend([v[key+"_tips"], v[key+"_front"]])
    for i in range(6):
        v["site%d"%i] = sum(v["via%d_%d"%(i, j)] for j in range(4))
    v["terminals"] = v["site0"]+v["site5"]
    v["links"] = sum(v["site%d"%i] for i in range(1, 5))
    v["barrels"] = v["terminals"]+v["links"]
    v["front"] = v["body"]-v["opposite"]
    v["tabs"] = v["board"]-v["body"]-v["barrels"]
    v["inner_gaps"] = sum(v[k] for k in GAPS[1:-1])
    v["at_levels"] = v["barrels"]-gap_sum
    nonnegative.extend([v["front"], v["at_levels"], v["tabs"]])
    checks.append(pct(sum(v[k+"_tips"] for k in LAYERS)+gap_sum, v["board"]-v["body"]))
    worst = max(map(abs, checks))
    drift = abs(pct(v["repeat"], v["whole"]))
    ok = (worst <= TOL_PCT and drift <= .0001 and min(nonnegative) >= 0.
          and min(v["via%d_%d"%(s, j)] for s in range(6) for j in range(4)) > 0.)
    return ok, worst, drift


# Comparison only. Standard plated solution at b1520e9, top-fed PCB, S1 1 A
# peak. The sheet bond lengths are clipped to the same circular cut as Maxwell.
# The numbers never enter field extraction, normalization or closure checks.
STUDIO = {
    "board": 0.542130482430, "opposite": 0.241858174880,
    "front": 0.238711742262, "body": 0.480569917142,
    "facing_all": 0.300272307550, "tabs": 0.022655744740,
    "terminals": 0.037388563194, "links": 0.001516257355,
    "barrels": 0.038904820549, "inner_gaps": 0.009452442711,
    "at_levels": 0.005225242789, "L02": 0.160196823758,
    "L02_opp": 0.072640514274, "L02_body": 0.144770747451,
    "L02_end": 0.087556309484, "L02_tips": 0.015426076307,
    "L02_front": 0.072130233177, "L04": 0.072828045765,
    "L04_opp": 0.035817280499, "L04_body": 0.070018005247,
    "L04_end": 0.037010765267, "L04_tips": 0.002810040518,
    "L04_front": 0.034200724749, "L06": 0.058828167973,
    "L06_opp": 0.027782559765, "L06_body": 0.056076015987,
    "L06_end": 0.031045608208, "L06_tips": 0.002752151986,
    "L06_front": 0.028293456222, "L08": 0.071452366386,
    "L08_opp": 0.035095353241, "L08_body": 0.068776221028,
    "L08_end": 0.036357013145, "L08_tips": 0.002676145358,
    "L08_front": 0.033680867787, "L10": 0.145145500788,
    "L10_opp": 0.070522467101, "L10_body": 0.140928927427,
    "L10_end": 0.074623033686, "L10_tips": 0.004216573360,
    "L10_front": 0.070406460326, "top_stub": 0.023933466826,
    "gap02_04": 0.005938051917, "gap04_06": 0.001183957543,
    "gap06_08": 0.001101764569, "gap08_10": 0.001228668682,
    "bottom_stub": 0.000293668222, "via0_0": 0.008209969161,
    "via0_1": 0.002954060366, "via0_2": 0.001932743531,
    "via0_3": 0.001481474010, "site0": 0.014578247068,
    "via1_0": 0.000073712654, "via1_1": 0.000080772498,
    "via1_2": 0.000060451347, "via1_3": 0.000076353682,
    "site1": 0.000291290182, "via2_0": 0.000115863503,
    "via2_1": 0.000110582033, "via2_2": 0.000087361859,
    "via2_3": 0.000135601409, "site2": 0.000449408805,
    "via3_0": 0.000108190132, "via3_1": 0.000113994768,
    "via3_2": 0.000087868203, "via3_3": 0.000132711517,
    "site3": 0.000442764621, "via4_0": 0.000079098441,
    "via4_1": 0.000088464816, "via4_2": 0.000083718496,
    "via4_3": 0.000081511994, "site4": 0.000332793748,
    "via5_0": 0.003921825188, "via5_1": 0.010504328127,
    "via5_2": 0.004822376384, "via5_3": 0.003561786426,
    "site5": 0.022810316125,
}


def summarize(v, folder, log, compare):
    ok, worst, drift = partition(v)
    compare = compare and ok
    log("P1 mW   PCB %.6f    leads %.6f    whole %.6f    report %.6f" %
        (v["board"], v["leads"], v["whole"], v["report"]))
    log("Partition %s   worst closure %.5f%%   repeat %.4g%%" %
        ("OK" if ok else "REVIEW", worst, drift))
    if not compare:
        log("Raw values only. Check case and partition before comparing.")
    log("Layer      All mW    Opposite   Facing      Tabs+vias    Body mW   StudioBody   M-S body")
    for k in LAYERS:
        delta = ("%10.6f  %+10.6f" % (STUDIO[k+"_body"], v[k+"_body"]-STUDIO[k+"_body"])
                 if compare else "        --          --")
        log("%s    %10.6f  %10.6f  %10.6f  %10.6f  %10.6f   %s" %
            (k, v[k], v[k+"_opp"], v[k+"_front"], v[k+"_tips"], v[k+"_body"], delta))
    log("Opposite + facing = body. Layer rows include plating at those heights.")
    log("P1 inside PCB (mW)       Maxwell      Studio         M-S")
    rows = (("Foil bodies", "body"), ("Tabs / pads", "tabs"), ("All via walls", "barrels"),
            ("Board total", "board"), ("  Terminal vias", "terminals"), ("  Interturn vias", "links"),
            ("  Top stub", "top_stub"), ("  Four inner gaps", "inner_gaps"),
            ("  Bottom stub", "bottom_stub"), ("  At foil levels", "at_levels"))
    for label, k in rows:
        diff = "%10.6f  %+10.6f"%(STUDIO[k], v[k]-STUDIO[k]) if compare else "        --          --"
        log("%-22s %10.6f  %s"%(label, v[k], diff))
    log("Via groups by site and by height overlap. Body radius 9.525 mm, opposite y >= 0.")
    log("Tabs = PCB minus bodies and via walls. Leads excluded from PCB heat.")
    if compare:
        log("M-S = Maxwell minus Studio plated Standard. Positive means more heat in Maxwell.")
    log("Closure checks integration only. Assess mesh convergence separately.")
    with io.open(os.path.join(folder, "regions.csv"), "w", encoding="utf-8") as out:
        out.write(u"region,Maxwell_mW,Studio_mW,Maxwell_minus_Studio_mW,Studio_error_pct\n")
        for k in sorted(STUDIO):
            q = v[k]
            model = STUDIO[k]
            err = "%.9g"%pct(model, q) if q > 0 else ""
            details = "%.12g,%.12g,%s"%(model, q-model, err) if compare else ",,"
            out.write(u"%s,%.12g,%s\n"%(k, q, details))
    return compare


def run(desktop):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if design is None or not project.GetPath() or not os.path.isdir(project.GetPath()):
        raise ValueError("Open the saved secondary-only project with its matching .aedtresults folder.")
    folder = tempfile.mkdtemp(prefix="PM_P1_heat_", dir=project.GetPath())
    path = os.path.join(folder, "summary.txt")
    desktop.AddMessage("", "", 0, "P1 heat output " + path)
    v = {}
    stage = "checking the design"
    with io.open(path, "w", encoding="utf-8") as txt:
        def log(msg):
            txt.write(u"%s\n"%msg)
            txt.flush()
        try:
            log(u"%s   %s   AEDT %s"%(project.GetName(), SOLUTION, desktop.GetVersion()))
            log("PM_FWX_01 boundary   500 kHz   expected 100 C   pri 0 A   sec 1 A peak")
            ed, verified = check_case(project, design, log)
            report = design.GetModule("ReportSetup")
            calc = design.GetModule("FieldsReporter")
            stage = "reading the saved winding reports"
            v = {"report": milliwatts(report, "PerWindingSolidLoss(pri)"),
                 "sec_report": milliwatts(report, "PerWindingSolidLoss(sec)")}
            # Secondary-only saved case, both winding reports including leads.
            # If source readback fails, withhold Studio columns on other runs.
            match = (abs(pct(v["report"], 1.043153)) <= TOL_PCT and
                     abs(pct(v["sec_report"], 3.025664)) <= TOL_PCT)
            if not verified and not match:
                raise ValueError("Drive unavailable and winding reports differ from the secondary-only run.")
            if v["report"] <= 0. or v["sec_report"] <= 0.:
                raise ValueError("Both saved winding loss reports must be positive for this test.")
            if not match:
                log("CHECK winding totals differ from the previous run. Verify the unmodified fixture.")
            log(convergence(design, folder))
            stage = "reading P1 saved fields (check the matching .aedtresults folder)"
            with io.open(os.path.join(folder, "raw_areas.csv"), "w", encoding="utf-8") as raw:
                raw.write(u"region,shape,z_min_mm,z_max_mm,y_min_mm,y_max_mm,cx_mm,cy_mm,r_mm,P1_mW\n")
                def record(key, spec, q):
                    v[key] = q
                    raw.write(u"%s,%s,%.12g\n"%(key, spec, q))
                    raw.flush()
                record("whole", "whole,,,,,,,", power(calc, report))
                if v["whole"] <= 0.:
                    raise ValueError("No positive P1 loss for the saved case.")
                for key, lo, hi, y0, y1, disk in regions():
                    stage = key
                    with sample(ed, lo, hi, y0, y1, disk) as mask:
                        q = power(calc, report, mask)
                    spec = ("disk,%.6f,%.6f,,,%.6f,%.6f,%.6f"%((lo, hi)+disk) if disk else
                            "box,%.6f,%.6f,%.6f,%.6f,,,"%(lo, hi, y0, y1))
                    record(key, spec, q)
                stage = "rechecking the whole P1 field"
                record("repeat", "whole,,,,,,,", power(calc, report))
            stage = "checking partitions"
            ok = summarize(v, folder, log, match)
        except Exception as exc:
            log(u"INCOMPLETE at %s. %s"%(stage, exc))
            if all(key in v for key in LAYERS+GAPS):
                log("Partial P1 samples (mW), unchecked. See raw_areas.csv.")
                log("PCB %.6f    leads %.6f    whole %.6f"%(v["board"], v["leads"], v["whole"]))
                for key in LAYERS:
                    log("%s   all %.6f    opposite %.6f    terminal side %.6f"%
                        (key, v[key], v[key+"_opp"], v[key+"_end"]))
                log("Barrels outside foil heights %.6f"%sum(v[key] for key in GAPS))
                if all(key+"_body" in v for key in LAYERS):
                    log("Foil bodies %.6f    tabs with vias %.6f"%(v["body"], v["board"]-v["body"]))
            desktop.AddMessage("", "", 2, "Incomplete P1 heat export. See " + path)
            raise
    desktop.AddMessage("", "", 0 if ok else 1, ("P1 heat complete. " if ok else "Review P1 heat. ")+path)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
