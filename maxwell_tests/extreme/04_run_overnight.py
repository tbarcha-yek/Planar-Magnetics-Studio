# -*- coding: utf-8 -*-
"""Run all nine extreme screen drives in AEDT 2026 R1.4, one at a time.

Place beside campaign.py in the extracted PM_Extreme kit. Tools > Run Script
starts the queue immediately. Leave STOP.txt beside this file for a clean
stop between drives. Remove it and rerun to resume. Never launches AEDT
from the command line, saves another project or deletes previous solutions.
"""
from __future__ import division
from contextlib import contextmanager
import os
from os.path import join, dirname, basename
import runpy
import shutil
import sys
import tempfile
import time
import traceback
import uuid

HERE = dirname(os.path.abspath(__file__))
SCREEN = [("X01","OPP"), ("X02","OPP"), ("X01","P"), ("X03","P"),
          ("X04","OPP"), ("X08","OPP"), ("X05","MIX"), ("X06","P"), ("X07","P")]
COLUMNS = ["run","case","drive","status","action","seconds","project","read_folder","detail"]
COMPLETE = ("PASS","MISS")


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def message(desktop, level, text):
    try:
        desktop.AddMessage("", "", level, u"PM Extreme   "+text)
    except Exception:
        pass


@contextmanager
def queue_lock(path):
    # OS-level exclusion releases automatically even after a crashed process.
    if sys.platform == "cli" or (os.name == "nt" and "IronPython" in sys.version):
        from System.IO import File, FileAccess, FileMode, FileShare
        try:
            f = File.Open(path, FileMode.OpenOrCreate, FileAccess.ReadWrite,
                          getattr(FileShare, "None"))
        except Exception as exc:
            raise RuntimeError(u"Queue busy or lock inaccessible. %s" % exc)
        try:
            yield
        finally:
            f.Dispose()
    else:
        with open(path,"a+b") as f:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (IOError,OSError):
                raise RuntimeError("Another overnight queue holds the lock.")
            yield


def projects(desktop):
    return set((u"%s"%v).lower() for v in (desktop.GetProjectList() or []))


def close_owned(desktop, c, root, before, log):
    # Only discard temporary calculator changes in a project this run created.
    name = basename(root)
    try:
        p = desktop.GetActiveProject()
        if (name.lower() in before or not p or p.GetName()!=name or
                c["canonical"](p.GetPath()) != c["canonical"](root)):
            log("No matching active batch project to close.")
            return
        desktop.CloseProjectNoForce(name)
        if name.lower() in projects(desktop):
            log("CHECK Project stayed open. No force-close attempted.")
    except Exception as exc:
        log(u"CHECK Could not close the generated project. %s" % exc)


def solve(desktop, design, name, log):
    # native.build verifies the design has exactly one setup, Setup1.
    # Both entry points block by default. Never issue a second solve on failure.
    def errors():
        return [u"%s"%v for v in (desktop.GetMessages(name, "", 2) or [])]
    before = errors()
    try:
        analyze = design.Analyze
    except AttributeError:
        analyze = None
    try:
        result = analyze("Setup1") if analyze is not None else design.AnalyzeAll()
    finally:
        new = errors()
        for old in before:
            if old in new:
                new.remove(old)
        for entry in new:
            log(u"AEDT error   "+entry)
    log("Analyze returned %s." % result)
    # Some automation bindings return a success boolean instead of an integer.
    # False and integer 0 compare equal in Python but have opposite meanings.
    if result is False or (result is not None and result is not True and result != 0):
        raise RuntimeError("Setup1 returned %s." % result)
    if new:
        raise RuntimeError(u"Setup1 reported an error. "+new[0])


def one(desktop, c, path, spec, row, update, log):
    before = projects(desktop)
    name = "%s_%s_%s" % (spec["case"],spec["drive"],uuid.uuid4().hex[:8])
    if name.lower() in before:
        raise RuntimeError("Project name is already in use.")
    root = join(path,name)
    os.mkdir(root)
    row["project"] = name
    def build_log(line):
        c["write"](join(root,"run.log"),u"%s\n"%line,"a")
    def stage(label):
        row["action"] = label
        log("%d/9   %s   %s" % (row["run"],name,label))
        update()
    saved = False
    try:
        stage("BUILD")
        c["build"](desktop,root,spec,build_log)
        saved_spec = c["check_manifest"](root)
        design = c["active"](desktop,root,saved_spec)
        stage("SOLVE")
        solve(desktop,design,name,build_log)
        stage("SAVE")
        c["active"](desktop,root,saved_spec)
        p = desktop.GetActiveProject()
        if p.Save() is False:
            raise RuntimeError("Could not save the solved project.")
        saved = True
        stage("READ")
        design = c["active"](desktop,root,saved_spec)
        folder = tempfile.mkdtemp(prefix="read_",dir=root)
        row["read_folder"] = basename(folder)
        def read_log(line):
            c["write"](join(folder,"run.log"),u"%s\n"%line,"a")
        summary,status,_ = c["read"](design,saved_spec,folder,read_log)
        read_log("Output "+summary)
        rec = c["load"](join(folder,"result.json"))
        if (rec["spec"] != saved_spec or rec["project"] != name or
                rec["folder"] != basename(folder)):
            raise ValueError("Results do not match the solved project.")
        grade = c["SCORE"](saved_spec,rec["data"])
        if grade["status"] != status:
            raise ValueError("Saved result differs from reader grade.")
        rec.update(grade=grade,status=status)
        return rec
    except Exception:
        build_log(traceback.format_exc())
        raise
    finally:
        if row["action"] == "SAVE" and not saved:
            log("CHECK Save failed. Leaving this project open for recovery.")
        else:
            close_owned(desktop,c,root,before,log)


def counts(rows):
    return "   ".join("%s %d" % (key,sum(r["status"]==key for r in rows))
                      for key in ("PASS","MISS","REVIEW","ERROR","RUNNING","PENDING"))


def describe(row,record,action):
    grade = record["grade"]
    row.update(status=record["status"],action=action,project=record["project"],
               read_folder=record["folder"],
               detail=u" | ".join(grade["issues"]+grade["missed"]))


def reports(c, path, out, rows, records, state, log):
    # Build each snapshot in a new directory. Keep per-case reads independent
    # of these convenience copies, even if a user opens an older CSV in Excel.
    temp = tempfile.mkdtemp(prefix="snapshot_",dir=out)
    try:
        c["plan"](records,temp)
        c["csv"](join(temp,"status.csv"),[COLUMNS]+[[r[k] for k in COLUMNS] for r in rows])
        summary = join(temp,"overview.txt")
        with open(summary,"rb") as f:
            table = f.read().decode("utf-8").splitlines()[:4+len(SCREEN)]
        details = []
        for i,row in enumerate(rows):
            status = row["status"]
            if status in ("ERROR","RUNNING","PENDING"):
                table[4+i] = "%s %-4s %-7s %s"%(row["case"],row["drive"],status,row["action"])
            if row["detail"]:
                details.append(u"%s %-4s %s  %s"%(row["case"],row["drive"],status,row["detail"]))
        lines = ["PM Extreme   "+state+"   "+stamp(),counts(rows),""]+table
        lines += ["","REVIEW or ERROR requires investigation. MISS marks a measured target outside 5%."]+details
        c["write"](summary,u"\n".join(lines)+u"\n")
        names = sorted(os.listdir(temp))
        try:
            import zipfile
            with zipfile.ZipFile(join(temp,"reports.zip"),"w",zipfile.ZIP_STORED) as z:
                for f in names:
                    z.write(join(temp,f),f)
                for key,r in sorted(records.items()):
                    src = join(path,r["project"],r["folder"])
                    for f in ("summary.txt","comparison.csv","native_matrix.csv","solid_loss_by_pass.csv"):
                        if os.path.isfile(join(src,f)):
                            z.write(join(src,f),"%s_%s/%s"%(key[0],key[1],f))
            names.append("reports.zip")
        except Exception as exc:
            log(u"CHECK Report ZIP unavailable. Individual reports retained. %s"%exc)
        for f in names:
            try:
                shutil.copyfile(join(temp,f),join(out,f))
            except Exception as exc:
                log(u"CHECK Could not refresh %s. %s"%(f,exc))
    finally:
        shutil.rmtree(temp,ignore_errors=True)


def execute(desktop, c, path, out, series, passes):
    def log(text):
        line = u"%s   %s"%(stamp(),text)
        c["write"](join(out,"overnight.log"),line+u"\n","a")
        message(desktop,0,line)
    log("Starting nine-drive queue. Series %s, %d passes."%(series,passes))
    rows = []
    latest = c["latest"](path,log)
    records = {}
    for index,key in enumerate(SCREEN):
        row = dict(run=index+1,case=key[0],drive=key[1],action="",seconds="",
                   project="",read_folder="",detail="",status="PENDING")
        if key in latest and latest[key]["status"] in COMPLETE:
            records[key]=latest[key]
            describe(row,latest[key],"SKIP")
        rows.append(row)

    def update():
        try:
            c["csv"](join(out,"status.csv"),[COLUMNS]+[[r[k] for k in COLUMNS] for r in rows])
        except Exception as exc:
            log(u"CHECK status.csv unavailable. %s"%exc)

    def snapshot(state):
        try:
            reports(c,path,out,rows,records,state,log)
        except Exception:
            log(u"CHECK Snapshot failed. See original reads. "+traceback.format_exc())

    update()
    snapshot("STARTED")
    state="FINISHED"
    for row,key in zip(rows,SCREEN):
        if row["status"] in COMPLETE:
            log("%d/9   %s %s   SKIP %s"%(row["run"],key[0],key[1],row["status"]))
            continue
        if os.path.isfile(join(HERE,"STOP.txt")):
            state="STOPPED"
            log("STOP.txt found. Remove the file and run 04 again to resume.")
            break
        row.update(status="RUNNING",action="BUILD")
        start=time.time()
        try:
            spec=c["request"](key[0],key[1],series,passes)
            rec=one(desktop,c,path,spec,row,update,log)
            describe(row,rec,"READ")
            records[key]=rec
        except Exception as exc:
            row.update(status="ERROR",detail=u" ".join((u"%s"%exc).split())[:400])
            log(u"%s %s   ERROR during %s\n%s"%(key[0],key[1],row["action"],traceback.format_exc()))
        row["seconds"]=round(time.time()-start,1)
        log("%d/9   %s %s   %s   %.1f s"%(row["run"],key[0],key[1],row["status"],row["seconds"]))
        update()
        snapshot("IN PROGRESS")
    snapshot(state)
    log(state+"   "+counts(rows))
    message(desktop,1 if any(r["status"]!="PASS" for r in rows) else 0,
            state+"   "+counts(rows)+"   "+out)
    return out


def run(desktop):
    try:
        c = runpy.run_path(join(HERE,"campaign.py"))
        if list(map(tuple,c["BOOK"]["screen"])) != SCREEN:
            raise ValueError("Wrong campaign. Use the original nine-drive catalog.")
        cfg = c["load"](join(HERE,"settings.json"))
        series,passes = cfg["series"],cfg["passes"]
        path = c["series_path"](series,passes)
        out = join(path,"overnight")
        if not os.path.isdir(out):
            os.makedirs(out)
        with queue_lock(join(HERE,"overnight.lock")):
            return execute(desktop,c,path,out,series,passes)
    except Exception as exc:
        message(desktop,2,u"Overnight launcher stopped. %s"%exc)
        raise


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
