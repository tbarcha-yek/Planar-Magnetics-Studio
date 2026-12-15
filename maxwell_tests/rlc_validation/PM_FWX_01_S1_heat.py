# -*- coding: utf-8 -*-
"""PM_FWX_01 wall pair, 500 kHz. Standalone AEDT IronPython 2.7 postprocessor.

Run from Tools > Run Script with PM_WALL_FINE_OFF active. Optionally repeat
with the matching ON design. Works on the original PM_WALL_OFF/ON names too.
Only the active design is read. Select Global coordinates and mm first.
Use the supplied unmodified ER23 A-Phi geometry at 100 C, 1 A peak, S1 open.
Keep the saved project and results together. Start with an empty field
calculator stack. This script clears the stack, creates and removes temporary
non-model boxes and field expressions, and never solves or saves the project.
A new folder beside the script contains summary.txt and raw_areas.csv.
"""
from __future__ import print_function
import io
import os
import math
import re
import tempfile
import uuid
from contextlib import contextmanager

SOL = "Setup1 : LastAdaptive"
SIGMA = 44130128.1
LABELS = ("PM_WALL_OFF", "PM_WALL_ON", "PM_WALL_FINE_OFF", "PM_WALL_FINE_ON")
SOLIDS = ("P1", "S1", "PCB", "CORE_TOP", "CORE_BOT", "Region")
LEVELS = (1, 3, 5, 7, 9, 11)
# Copper-domain partition for this S1. The minimum via y is 9.808351 mm.
ZONES = (("back", -14., 0.), ("front", 0., 9.525), ("tabs_vias", 9.525, 14.))
# v7.24.0 Coupled foil, standard, maxwell_top, P1=1 Apk, S1 open.
# Columns are the opposing and terminal-facing sheet areas only, mW.
# These predictions are only valid OFF. No model number enters field extraction.
OFF = ((1.685783514, 1.835367233), (0.366733133, 0.363039003),
       (0.590334849, 0.686058704), (0.589199891, 0.684603946),
       (0.364636547, 0.362554990), (1.689716611, 1.835370426))
OFF_TOTAL = 11.884731815
Z_TOP = 2.040
TOL = 2.0  # integration closure screen in percent, separate from model accuracy


def plane(layer):
    z = (11-layer)*0.197
    return (round(z, 6), round(z + 0.070, 6))


def regions():
    for key, a, b in ZONES:
        yield key, a, b, 0., Z_TOP
    for i, n in enumerate(LEVELS):
        low, high = plane(n)
        key = "L%02d" % n
        yield key, -14., 14., low, high
        for zone, a, b in ZONES:
            yield key + "_" + zone, a, b, low, high
        if i:
            yield "gap%02d_%02d" % (n-2, n), -14., 14., high, plane(n-2)[0]


def guard(d, ed, label, log):
    if label not in LABELS or str(d.GetDesignType()) != "Maxwell 3D":
        raise ValueError("Select PM_WALL_FINE_OFF or its matching PM_WALL design.")
    mode = (u"%s" % d.GetSolutionType()).lower().replace(u"\u03c6","phi").replace(u"\u03d5","phi")
    mode = re.sub("[^a-z]", "", mode)
    if mode not in ("eddycurrentaphi","eddycurrentaphiformulation",
                    "acmagneticaphi","acmagneticaphiformulation"):
        raise ValueError("Expected AC Magnetic / Eddy Current A-Phi.")
    if ed.GetActiveCoordinateSystem() != "Global" or str(ed.GetModelUnits()).lower() != "mm":
        raise ValueError("Select Global coordinates and mm.")
    if set(ed.GetObjectsInGroup("Solids") or []) != set(SOLIDS) or list(ed.GetObjectsInGroup("Sheets") or []):
        raise ValueError("Expected original wall fixture with six solids and no sheets.")
    if "Setup1" not in list(d.GetModule("AnalysisSetup").GetSetups() or []):
        raise ValueError("Missing Setup1.")
    bd = d.GetModule("BoundarySetup")
    exc = list(bd.GetExcitations() or [])
    src = dict(zip(exc[::2], exc[1::2]))
    if len(exc)!=4 or "current" not in str(src.get("pri","")).lower() or "voltage" not in str(src.get("pri_ref","")).lower():
        raise ValueError("Expected only pri current and pri_ref voltage. Leave S1 open.")
    verified = True
    for name in SOLIDS:
        try:
            state = str(bd.GetDisplacementCurrent(name)).strip().lower()
        except Exception:
            state = ""
        if state not in ("true","false","1","-1","0"):
            verified = False
        elif (state in ("true","1","-1")) != label.endswith("ON"):
            raise ValueError("Unexpected displacement flag for " + name)
    for tag, prop, target in (("pri","Current",1.), ("pri_ref","Voltage",0.)):
        try:
            node = d.GetChildObject("Excitations").GetChildObject(tag)
            if prop not in list(node.GetPropNames() or []):
                raise ValueError("Property not exposed.")
            val = float(node.GetPropSIValue(prop))
        except Exception:
            verified = False
            continue
        if math.isnan(val) or math.isinf(val) or abs(val-target)>1e-8:
            raise ValueError("Unexpected source value for " + tag)
    if not verified:
        log("CHECK source or displacement unavailable. Studio columns suppressed.")
    log("Assumes unchanged supplied wall geometry, lead faces, 1 A peak and 0 V return.")
    return verified


@contextmanager
def mask(ed, y1, y2, z1, z2):
    name = "PMzone_" + uuid.uuid4().hex[:12]
    if not (-14. <= y1 < y2 <= 14. and 0. <= z1 < z2 <= Z_TOP):
        raise ValueError("Bad box limits.")
    ed.CreateBox(["NAME:BoxParameters","XPosition:=","-14mm","YPosition:=","%.8fmm"%y1,
                  "ZPosition:=","%.8fmm"%z1,"XSize:=","28mm","YSize:=","%.8fmm"%(y2-y1),
                  "ZSize:=","%.8fmm"%(z2-z1)],
                 ["NAME:Attributes","Name:=",name,"Flags:=","NonModel#",
                  "Color:=","(80 150 190)","Transparency:=",.95,"PartCoordinateSystem:=","Global",
                  "MaterialValue:=",'"vacuum"',"SolveInside:=",False])
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise RuntimeError("Could not verify non-model mask.")
        yield name
    finally:
        ed.Delete(["NAME:Selections","Selections:=",name])


def power(d, volume=None):
    # Average mW from peak complex J phasors. Domain restricts to united S1.
    calc = d.GetModule("FieldsReporter")
    rep = d.GetModule("ReportSetup")
    expr = "PMloss_" + uuid.uuid4().hex[:12]
    calc.CalcStack("clear")
    calc.EnterQty("J")
    calc.EnterQty("J")
    calc.CalcOp("Conj")
    calc.CalcOp("Dot")
    calc.CalcOp("Real")
    calc.EnterVol("S1")
    if volume:
        calc.CalcOp("Domain")
        calc.EnterVol(volume)
    calc.CalcOp("Integrate")
    calc.AddNamedExpression(expr, "Fields")
    try:
        data = list(rep.GetSolutionDataPerVariation("Fields", SOL, [],
                     ["Freq:=",["All"],"Phase:=",["0deg"]], [expr]) or [])
        if len(data)!=1:
            raise ValueError("Expected one nominal LastAdaptive solution.")
        r = data[0]
        freq = list(r.GetSweepValues("Freq", True))
        real = list(r.GetRealDataValues(expr, True))
        if len(freq)!=1 or len(real)!=1 or not abs(float(freq[0])-500000.) < .001:
            raise ValueError("Expected one saved 500 kHz solution.")
        if r.IsDataComplex(expr):
            imag = list(r.GetImagDataValues(expr,True))
            if len(imag)!=1 or float(imag[0])!=0.:
                raise ValueError("Expected real Joule power.")
        value = 500.*float(real[0])/SIGMA
        if math.isnan(value) or math.isinf(value) or value < 0.:
            raise ValueError("Invalid J integral.")
        return value
    finally:
        calc.DeleteNamedExpr(expr)


def summarize(v, log, compare):
    checks = []
    def ratio(ref, parts):
        if ref<=0.:
            raise ValueError("Zero power in a required reference.")
        e = 100.*(sum(parts)/ref - 1.)
        checks.append(abs(e))
        return e
    base = v["whole"]
    rows = []
    for n in LEVELS:
        key = "L%02d"%n
        parts = [v[key+"_"+zone[0]] for zone in ZONES]
        rows.append([v[key]]+parts+[ratio(v[key],parts)])
    bar = sum(v["gap%02d_%02d"%(n,n+2)] for n in LEVELS[:-1])
    zones = [v[z[0]] for z in ZONES]
    eq_y = ratio(base, zones)
    eq_z = ratio(base, [r[0] for r in rows]+[bar])
    for i in range(3):
        ratio(zones[i], [r[i+1] for r in rows]+[bar if i==2 else 0.])
    drift = abs(v["repeat"]/base - 1.)*100.
    ok = max(checks)<=TOL and drift<=.0001 and min(zones)>0 and bar>0
    log("S1 mW   whole %.6f    between-level barrels %.6f"%(base,bar))
    log("Closure y %+.4f%%    z %+.4f%%    worst %.4f%%    repeat %.3g%%"%(eq_y,eq_z,max(checks),drift))
    log("Partition check " + ("OK" if ok else "REVIEW - do not score regional losses"))
    log("Layer   level_mW     back    front   tabs+vias  closure%  body_gap_mW*")
    for j,row in enumerate(rows):
        diff = "%+.5f"%(row[1]+row[2]-sum(OFF[j])) if compare and ok else "--"
        log("L%02d    %9.5f  %8.5f %8.5f %8.5f  %+8.4f    %s"%((LEVELS[j],)+tuple(row)+(diff,)))
    log("Back y<0. Front 0..9.525 mm. Tabs+vias y>9.525 mm.")
    log("Each level includes plated intersections. Five gap slices contain S1 barrels only.")
    log("The full-height tabs+vias row includes the gaps. Do not add gaps again.")
    ref = [sum(x[0] for x in OFF),sum(x[1] for x in OFF)]
    ref += [OFF_TOTAL-sum(ref), OFF_TOTAL]
    log("Full height     Maxwell_mW    Studio_mW    Maxwell-Studio_mW")
    for name,value,pred in zip(("Back","Front","Tabs+vias","Total"),zones+[base],ref):
        detail = "%10.5f     %+10.5f"%(pred,value-pred) if compare and ok else "--             --"
        log("%-12s   %10.5f    %s"%(name,value,detail))
    log("* Body gap = Maxwell minus Studio in back + front only. Positive means more heat in Maxwell.")
    if compare and ok:
        log("Studio 7.24.0 Coupled foil, standard, top feed, OFF. Geometry and fixture differences remain.")
    else:
        log("Raw field results only. Model comparison requires confirmed OFF and successful checks.")
    log("Closure checks integration only. Mesh convergence requires a separate comparison.")
    return ok


def run(desktop):
    p = desktop.GetActiveProject()
    d = p.GetActiveDesign() if p else None
    if d is None:
        raise ValueError("Open the PM_FWX_01 project with saved fields.")
    label = str(d.GetName()).split(";")[-1]
    if label not in LABELS:
        raise ValueError("Activate PM_WALL_FINE_OFF, PM_WALL_FINE_ON or the standard wall pair.")
    folder = tempfile.mkdtemp(prefix="S1_heat_",dir=os.path.dirname(os.path.abspath(__file__)))
    desktop.AddMessage("","",0,"S1 heat folder " + folder)
    with io.open(os.path.join(folder,"summary.txt"),"w",encoding="utf-8") as txt:
        def log(msg):
            txt.write(u"%s\n"%msg)
            txt.flush()
        log(u"%s    %s    AEDT export %s"%(label,SOL,desktop.GetVersion()))
        log(u"Project %s   500 kHz   J peak   sigma 44.1301281 MS/m"%p.GetName())
        try:
            ed = d.SetActiveEditor("3D Modeler")
            checked = guard(d,ed,label,log)
            try:
                d.ExportConvergence("Setup1","",os.path.join(folder,label+".conv"))
            except Exception:
                log("Convergence export unavailable. Read the Analysis convergence table.")
            v = {}
            with io.open(os.path.join(folder,"raw_areas.csv"),"w",encoding="utf-8") as raw:
                raw.write(u"mask,y_min_mm,y_max_mm,z_min_mm,z_max_mm,S1_mW\n")
                def record(key,q,bounds=None):
                    v[key]=q
                    box = (",".join("%.6f"%a for a in bounds) if bounds else ",,,")
                    raw.write(u"%s,%s,%.12g\n"%(key,box,q))
                    raw.flush()
                record("whole",power(d))
                if v["whole"]<=0.:
                    raise ValueError("No positive S1 loss from J at LastAdaptive.")
                for spec in regions():
                    key = spec[0]
                    try:
                        with mask(ed,*spec[1:]) as vol:
                            result = power(d,vol)
                        record(key,result,spec[1:])
                    except Exception:
                        log("Incomplete at " + key + ". Earlier samples are in raw_areas.csv.")
                        raise
                record("repeat",power(d))
            ok = summarize(v,log,checked and label.endswith("OFF"))
        except Exception as exc:
            log(u"INCOMPLETE  %s"%exc)
            desktop.AddMessage("","",2,"Incomplete S1 heat check. See " + os.path.join(folder,"summary.txt"))
            raise
    desktop.AddMessage("","",0 if ok else 1,"S1 heat output " + os.path.join(folder,"summary.txt"))
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
