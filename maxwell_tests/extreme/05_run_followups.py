# -*- coding: utf-8 -*-
"""Three targeted follow-ups for the PM_EXT_01 revision 4 kit, IronPython 2.7.

Place next to 04_run_overnight.py in the kit used for series A. In a dedicated
AEDT session use Tools > Run Script. This starts the solves immediately.
No edits to settings.json. Same STOP.txt and locking as the overnight runner.
A subsequent launch skips verified PASS and MISS results at matching passes.
Reports go into a fresh runs/series_A/followup_*/ folder on each invocation.
"""
from __future__ import division
import os
from os.path import dirname, join, isfile, isdir
import runpy
import tempfile
import time
import traceback
import zipfile

HERE = dirname(os.path.abspath(__file__))
JOBS = (("X03", "OPP", 12), ("X04", "OPP", 16), ("X01", "S", 12))
SERIES = "A"


def collect(c, runner, out, rows, records, cols, log):
    # Recreate numerical tables from checked results even if an old CSV is open.
    # Include related series-A reads for the gap test and resistance reconstruction.
    # An open Excel instance can lock the live status.csv. Archive a fresh copy.
    c["csv"](join(out,"final_status.csv"),[cols]+[[r[k] for k in cols] for r in rows])
    files = ["final_status.csv", "overview.txt"]
    text = [u"PM Extreme r4 follow-ups / series A", runner["counts"](rows), u""]
    for row in rows:
        text.append(u"%s %s   p%d   %s   %s   %s" % (
            row["case"], row["drive"], row["passes"], row["status"],
            row["action"], row["detail"]))
    p12 = records[12]
    c["pairs"](p12, out)
    files.append("paired_p12.csv")
    os.rename(join(out, "paired.csv"), join(out, files[-1]))
    text += [u"", u"X01 series A, 12 passes / diagnostic from independent drives"]
    group = [p12[k] for k in (("X01","P"), ("X01","S"), ("X01","OPP")) if k in p12]
    text += c["CROSSCHECK"](group)
    text += [u"", u"Included reads (earlier reference runs are excluded from counts)"]
    for passes in sorted(records):
        for key, rec in sorted(records[passes].items()):
            name = "p%d_%s_%s" % (passes, key[0], key[1])
            text.append(u"%s  %s  %s/%s" % (name, rec["status"], rec["project"], rec["folder"]))
            dest = join(out, name)
            os.mkdir(dest)
            c["write_metrics"](dest, rec["spec"], rec["data"], rec["grade"])
            files += [name+"/"+f for f in sorted(os.listdir(dest))]
    c["write"](join(out,"overview.txt"), u"\n".join(text)+u"\n")
    temp = join(out, "reports.tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_STORED) as z:
        for f in files:
            z.write(join(out, f), "status.csv" if f=="final_status.csv" else f)
    archive = join(out, "reports.zip")
    os.rename(temp, archive)
    log("Report   "+archive)


def execute(desktop, runner, c, base):
    out = tempfile.mkdtemp(prefix="followup_"+time.strftime("%Y%m%d_%H%M%S")+"_",
                           dir=base)
    def log(msg):
        line = u"%s   %s" % (runner["stamp"](), msg)
        runner["append_log"](desktop, c, join(out, "followup.log"), line)
        runner["message"](desktop, 0, line)
    log("Three follow-ups. Series A.   "+out)
    rows = []
    cols = ["run", "case", "drive", "passes"]+runner["COLUMNS"][3:]
    for i,(code,drive,passes) in enumerate(JOBS):
        rows.append(dict(run=i+1, case=code, drive=drive, passes=passes,
                         status="PENDING", action="", seconds="", project="",
                         read_folder="", detail=""))
    def update():
        try:
            c["csv"](join(out,"status.csv"),[cols]+[[r[k] for k in cols] for r in rows])
        except Exception as exc:
            log(u"CHECK Cannot write status.csv. %s" % exc)
    update()
    paths = {}
    records = {12:{}, 16:{}}
    for passes in (12,16):
        path = paths[passes] = c["series_path"](SERIES,passes)
        if not isdir(path):
            os.makedirs(path)
        recent = c["latest"](path,log)
        selected = [(a,b) for a,b,n in JOBS if n==passes]
        wanted = list(selected)
        if passes==12:
            wanted += [("X01","P"),("X01","OPP"),("X03","P"),("X04","OPP")]
        for key in wanted:
            if key in recent:
                records[passes][key] = recent[key]
            elif key not in selected:
                log("CHECK Missing 12-pass baseline %s %s. Some comparisons unavailable."%key)
    for row in rows:
        key = row["case"],row["drive"]
        passes = row["passes"]
        rec = records[passes].get(key)
        if rec and rec["status"] in runner["COMPLETE"]:
            runner["describe"](row,rec,"SKIP")
            log("Reusing %s %s p%d   %s" % (key[0],key[1],passes,row["status"]))
        else:
            # Never present a previous REVIEW as the result of a failed attempt.
            records[passes].pop(key,None)
    for passes in (12,16):
        group = [r for r in rows if r["passes"]==passes]
        runner["preflight"](c,group,SERIES,passes,log)
    log("Preflight complete. Pending jobs use the original r4 geometry and scoring.")
    update()
    for row in rows:
        if row["status"]!="PENDING":
            continue
        if isfile(join(HERE,"STOP.txt")):
            log("STOP.txt found. Remove it and run 05 again to resume.")
            break
        key = row["case"],row["drive"]
        passes = row["passes"]
        spec = c["request"](key[0],key[1],SERIES,passes)
        row.update(status="RUNNING",action="BUILD")
        update()
        start = time.time()
        def stage(msg):
            # The r4 helper labels its stages with the original screen length.
            prefix = "%d/9 " % row["run"]
            if msg.startswith(prefix):
                msg = "%d/3 p%d "%(row["run"],passes)+msg[len(prefix):]
            log(msg)
        try:
            rec = runner["one"](desktop,c,paths[passes],spec,row,update,stage)
            runner["describe"](row,rec,"READ")
            records[passes][key] = rec
        except Exception as exc:
            row.update(status="ERROR", detail=u" ".join((u"%s"%exc).split())[:400])
            log(row.pop("_trace",None) or traceback.format_exc())
        row["seconds"] = round(time.time()-start,1)
        update()
        log("%d/3  %s %s  p%d  %s   %.1f s" % (row["run"],key[0],key[1],passes,
                                                row["status"],row["seconds"]))
    try:
        collect(c,runner,out,rows,records,cols,log)
    except Exception:
        log("CHECK Report incomplete. Use the individual read folders. "+traceback.format_exc())
        raise
    state = "STOPPED" if any(r["status"]=="PENDING" for r in rows) else "FINISHED"
    log(state+"   "+runner["counts"](rows))
    return out


def run(desktop):
    runner = runpy.run_path(join(HERE,"04_run_overnight.py"))
    c = runpy.run_path(join(HERE,"campaign.py"))
    if ("preflight" not in runner or list(map(tuple,c["BOOK"]["screen"])) != runner["SCREEN"] or
        not all(k in c for k in ("check_inputs","checked_design","write_metrics"))):
        raise ValueError("Use the matching revision 4 extreme kit.")
    with runner["queue_lock"](join(HERE,"overnight.lock")):
        if isfile(join(HERE,"STOP.txt")):
            runner["message"](desktop,1,"STOP.txt present. No follow-ups started.")
            return None
        path = c["series_path"](SERIES,12)
        if not isdir(path):
            raise ValueError("Place 05 inside the original r4 kit containing runs/series_A/p12.")
        return execute(desktop,runner,c,dirname(path))


if __name__=="__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        run(oDesktop)
    except Exception:
        oDesktop.AddMessage("","",2,u"PM follow-ups stopped. "+traceback.format_exc())
        raise
