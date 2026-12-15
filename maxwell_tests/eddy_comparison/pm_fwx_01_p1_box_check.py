# -*- coding: utf-8 -*-
"""PM_FWX_01 secondary-only boundary | standalone AEDT IronPython check.

Use Tools > Run Script on the same solved pm_fwx_01_eddy_boundary design
in the original PM_FWX_01_secondary_only_* project. Use mm and Global.
Start with an empty calculator stack. This script reads LastAdaptive and
removes its temporary non-model boxes and named expressions. No source edits,
save or analysis. The P1 geometry and drive match the supplied 100 C case.
See the new PM_P1_boxes_* folder beside the project for summary.txt.
"""
from __future__ import print_function

import io
import math
import os
import tempfile
import uuid
from contextlib import contextmanager

SOLUTION = "Setup1 : LastAdaptive"
TOP, WALL = 2.040, 11.820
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


# Each rectangular cut is at least 0.02 mm beyond the foil body.
EDGES = (0., 2., 3.4, 4.4, 5.2, 5.9, 6.5, 7.1, 14.)
def strips():
    for i, (a, b) in enumerate(zip(EDGES, EDGES[1:])):
        y = -math.ceil(1000.*math.sqrt(9.545**2-a*a))/1000.
        if a == 0.:
            yield "C", -b, b, y
        else:
            yield "L%d"%i, -b, -a, y
            yield "R%d"%i, a, b, y


# Global X, Y in mm and independent Standard predictions in mW.
SITES = (
    (-6.144233, -9.186350, 0.021575330439),
    (-3.828050, -10.367577, 0.001328024538),
    (-1.300000, -10.975000, 0.001304392852),
    (1.300000, -10.975000, 0.001291096291),
    (3.828050, -10.367577, 0.001313461332),
    (6.144233, -9.186350, 0.024104076878),
)
OUTER_MW = 0.058539247699


@contextmanager
def box(ed, x0, x1, y0, y1, z0, z1):
    if not (-14. <= x0 < x1 <= 14. and -14. <= y0 < y1 <= 14. and 0. <= z0 < z1 <= WALL):
        raise ValueError("Invalid P1 box limits.")
    name = "P1box_" + uuid.uuid4().hex[:12]
    ed.CreateBox(["NAME:BoxParameters", "XPosition:=", mm(x0), "YPosition:=", mm(y0),
                  "ZPosition:=", mm(z0), "XSize:=", mm(x1-x0), "YSize:=", mm(y1-y0),
                  "ZSize:=", mm(z1-z0)],
                 ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#", "Color:=", "(100 160 195)",
                  "Transparency:=", .95, "PartCoordinateSystem:=", "Global",
                  "MaterialValue:=", '"vacuum"', "SolveInside:=", False])
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise RuntimeError("AEDT did not recognize a non-model box.")
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def boxes():
    yield "board", (-14., 14., -14., 14., 0., TOP)
    yield "leads", (-14., 14., -14., 14., TOP, WALL)
    for i, (x, y, _) in enumerate(SITES):
        yield "site%d"%i, (x-1., x+1., y-1., y+1., 0., TOP)
    for k, lo, hi, cut in strips():
        yield k+"_outer", (lo, hi, -14., cut, 0., TOP)
        yield k+"_rest", (lo, hi, cut, 14., 0., TOP)


def relative(x, ref):
    if ref <= 0.:
        raise ValueError("No positive P1 reference.")
    return abs(x/ref-1.)*100.


def summarize(v, log, match):
    outer = sum(v[k+"_outer"] for k, _, _, _ in strips())
    rest = sum(v[k+"_rest"] for k, _, _, _ in strips())
    groups = [v["site%d"%i] for i in range(6)]
    s = [p for x, y, p in SITES]
    worst = max(relative(v["whole"], v["report"]), relative(v["board"]+v["leads"], v["whole"]),
                relative(outer+rest, v["board"]))
    drift = relative(v["repeat"], v["whole"])
    ok = worst <= TOL_PCT and drift <= .0001 and min(groups) > 0. and 0. < outer <= v["board"] and sum(groups) <= v["board"]
    log("P1 board %.6f mW    leads %.6f    whole %.6f    report %.6f" %
        (v["board"], v["leads"], v["whole"], v["report"]))
    log("Box partition %s    worst closure %.6f%%    repeat %.6f%%" %
        ("OK" if ok else "REVIEW", worst, drift))
    same = match and relative(v["board"], .992118) <= .01 and relative(v["leads"], .051035) <= .1
    compare = ok and same
    if not compare:
        log("CHECK case, original saved totals and field integration before comparison.")
    log("Direct P1 boxes (mW)     Maxwell      Studio         M-S")
    def row(label, a, b):
        last = "%10.6f  %+10.6f"%(b, a-b) if compare else "        --          --"
        log("%-22s %10.6f  %s"%(label, a, last))
    row("Outer strips", outer, OUTER_MW)
    row("Remaining PCB", rest, .542130482430-OUTER_MW)
    row("Six sites", sum(groups), sum(s))
    row("  End sites 0,5", groups[0]+groups[5], s[0]+s[5])
    row("  Interturn 1-4", sum(groups[1:5]), sum(s[1:5]))
    for i, label in enumerate(("P1 IN", "L02-L04", "L04-L06", "L06-L08", "L08-L10", "P1 OUT")):
        row("  Site %d  %s"%(i, label), groups[i], s[i])
    log("Outer strips and sites overlap. Each includes all 24 P1 via walls.")
    log("Each set independently samples a subset of the copper beyond r=9.525 mm.")
    if compare:
        log("Previous outside estimate 0.439623 mW, including 0.062413 mW via walls.")
        log("Prior estimate minus outer strips %+.6f mW, minus sites %+.6f mW." %
            (.439623-outer, .439623-sum(groups)))
        if max(outer, sum(groups)) > .439623 + .000002:
            log("CHECK a subset exceeds the earlier estimate. Review the mask integrations.")
            compare = False
        log("M-S = Maxwell minus Studio plated Standard. Compare each row separately.")
    log("Closure checks accounting only. This is the same mesh as the original solve.")
    return compare


def run(desktop):
    pr = desktop.GetActiveProject()
    d = pr.GetActiveDesign() if pr else None
    if d is None or not pr.GetPath() or not os.path.isdir(pr.GetPath()):
        raise ValueError("Open the saved secondary-only project with its matching .aedtresults folder.")
    folder = tempfile.mkdtemp(prefix="PM_P1_boxes_", dir=pr.GetPath())
    path = os.path.join(folder, "summary.txt")
    desktop.AddMessage("", "", 0, "P1 contact boxes output " + path)
    stage = "checking the design"
    with io.open(path, "w", encoding="utf-8") as out:
        def log(msg):
            out.write(u"%s\n"%msg)
            out.flush()
        try:
            log(u"%s   %s   AEDT %s"%(pr.GetName(), SOLUTION, desktop.GetVersion()))
            log("Boundary P1 boxes   500 kHz   expected 100 C   pri 0 A   sec 1 A peak")
            ed, verified = check_case(pr, d, log)
            report = d.GetModule("ReportSetup")
            calc = d.GetModule("FieldsReporter")
            stage = "reading winding reports"
            v = {"report": milliwatts(report, "PerWindingSolidLoss(pri)"),
                 "sec_report": milliwatts(report, "PerWindingSolidLoss(sec)")}
            match = relative(v["report"], 1.043153) <= TOL_PCT and relative(v["sec_report"], 3.025664) <= TOL_PCT
            if not verified and not match:
                raise ValueError("Unverified drive and mismatched winding reports.")
            stage = "reading P1 saved fields"
            v["whole"] = power(calc, report)
            with io.open(os.path.join(folder, "boxes.csv"), "w", encoding="utf-8") as raw:
                raw.write(u"box,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,P1_mW\n")
                for key, limits in boxes():
                    stage = key
                    with box(ed, *limits) as volume:
                        v[key] = power(calc, report, volume)
                    raw.write(u"%s,%s,%.12g\n"%(key, ",".join("%.6f"%n for n in limits), v[key]))
                    raw.flush()
            stage = "verifying P1 power"
            v["repeat"] = power(calc, report)
            ok = summarize(v, log, match)
        except Exception as exc:
            log(u"INCOMPLETE at %s. %s"%(stage, exc))
            desktop.AddMessage("", "", 2, "Incomplete P1 boxes. See " + path)
            raise
    desktop.AddMessage("", "", 0 if ok else 1, ("P1 box check complete. " if ok else "Review P1 boxes. ")+path)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
