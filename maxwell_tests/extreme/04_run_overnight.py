# -*- coding: utf-8 -*-
"""Run all nine extreme screen drives in AEDT 2026 R1.4, one at a time.

Use the matching revision 4 PM_Extreme kit. Tools > Run Script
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
IRON = sys.platform == "cli" or (os.name == "nt" and "IronPython" in sys.version)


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
    if IRON:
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


def errors(desktop, name, log):
    try:
        return [u"%s"%v for v in (desktop.GetMessages(name, "", 2) or [])]
    except Exception as exc:
        log(u"CHECK Message Manager unavailable. %s"%exc)
        return None


def new_errors(before, after):
    # Duplicate messages can be meaningful. Subtract only the old occurrences.
    new = list(after or [])
    for old in before or []:
        if old in new:
            new.remove(old)
    return new


def solve(design):
    # native.build verifies the design has exactly one setup, Setup1.
    # Both entry points block by default. Never repeat a solve on an exception.
    try:
        analyze = design.Analyze
    except AttributeError:
        analyze = None
    return analyze("Setup1") if analyze is not None else design.AnalyzeAll()


def append_log(desktop, c, filename, line):
    # An open log viewer or a sharing violation must not prevent a save.
    try:
        c["write"](filename,u"%s\n"%line,"a")
    except Exception as exc:
        message(desktop,1,u"CHECK Cannot write %s. %s   %s"%(filename,exc,line))


def one(desktop, c, path, spec, row, update, log):
    before = projects(desktop)
    name = "%s_%s_%s" % (spec["case"],spec["drive"],uuid.uuid4().hex[:8])
    if name.lower() in before:
        raise RuntimeError("Project name is already in use.")
    root = join(path,name)
    os.mkdir(root)
    row["project"] = name
    def build_log(line):
        append_log(desktop,c,join(root,"run.log"),line)
    def stage(label):
        row["action"] = label
        log("%d/9   %s   %s" % (row["run"],name,label))
        update()
    may_close = True
    try:
        stage("BUILD")
        c["build"](desktop,root,spec,build_log)
        saved_spec = c["check_manifest"](root)
        # Keep the original generated handle. Never save whichever project
        # happens to be active when a long solve finishes.
        p = desktop.GetActiveProject()
        design = c["checked_design"](p,root,saved_spec)
        stage("SOLVE")
        before_solve = errors(desktop,name,build_log)
        may_close = False
        try:
            status = solve(design)
        except Exception:
            for line in new_errors(before_solve,errors(desktop,name,build_log)):
                build_log(u"AEDT error   "+line)
            raise
        after_solve = errors(desktop,name,build_log)
        # Save before classifying a returned solve, even on a reported error.
        # A failed save leaves this project open for manual recovery.
        row["action"] = "SAVE"
        c["checked_design"](p,root,saved_spec)
        if p.Save() is False:
            raise RuntimeError("Could not save the solved project.")
        after_save = errors(desktop,name,build_log)
        save_errors = new_errors(after_solve,after_save)
        if save_errors:
            raise RuntimeError(u"AEDT error when saving. "+save_errors[0])
        may_close = True
        row["action"] = "SOLVE"
        faults = new_errors(before_solve,after_solve)
        for line in faults:
            build_log(u"AEDT error   "+line)
        build_log("Analyze returned %s. Project saved."%status)
        # Some bindings use boolean success. Integer zero means success too.
        if status is False or (status is not None and status is not True and status != 0):
            raise RuntimeError("Setup1 returned %s."%status)
        if faults:
            raise RuntimeError(u"Setup1 reported an error. "+faults[0])
        stage("READ")
        design = c["active"](desktop,root,saved_spec)
        folder = tempfile.mkdtemp(prefix="read_",dir=root)
        row["read_folder"] = basename(folder)
        def read_log(line):
            append_log(desktop,c,join(folder,"run.log"),line)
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
        # IronPython can retain only the outer call site after a bare raise.
        row["_trace"] = traceback.format_exc()
        build_log(row["_trace"])
        raise
    finally:
        if not may_close:
            log("CHECK Solve or save not confirmed. Leaving "+name+" open for recovery.")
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


def publish(src, dest):
    """Replace a finished report in one operation on the same volume."""
    if hasattr(os,"replace"):
        os.replace(src,dest)
    elif IRON and os.path.exists(dest):
        from System.IO import File
        File.Replace(src,dest,None)
    else:
        os.rename(src,dest)


def reports(c, path, out, rows, records, state, log):
    # Build each snapshot in a new directory. Keep per-case reads independent
    # of these convenience copies, even if a user opens an older CSV in Excel.
    temp = tempfile.mkdtemp(prefix="snapshot_",dir=out)
    try:
        table = c["plan"](records,temp,rows)
        c["csv"](join(temp,"status.csv"),[COLUMNS]+[[r[k] for k in COLUMNS] for r in rows])
        summary = join(temp,"overview.txt")
        details = []
        for row in rows:
            if row["detail"]:
                details.append(u"%s %-4s %s  %s"%(row["case"],row["drive"],row["status"],row["detail"]))
        lines = ["PM Extreme   "+state+"   "+stamp(),counts(rows),""]+table
        lines += ["","REVIEW or ERROR requires investigation. MISS marks a measured target outside 5%."]+details
        c["write"](summary,u"\n".join(lines)+u"\n")
        names = sorted(os.listdir(temp))
        archive = None
        try:
            import zipfile
            with zipfile.ZipFile(join(temp,"reports.zip"),"w",zipfile.ZIP_STORED) as z:
                for f in names:
                    z.write(join(temp,f),f)
                for key,r in sorted(records.items()):
                    src = join(path,r["project"],r["folder"])
                    # Rebuild tables from the checked raw record, even if a
                    # previous CSV is open in Excel or missing on resume.
                    sub = join(temp,"%s_%s"%key)
                    os.mkdir(sub)
                    c["write_metrics"](sub,r["spec"],r["data"],r["grade"])
                    for f in sorted(os.listdir(sub)):
                        source = join(sub,f)
                        if f == "summary.txt" and os.path.isfile(join(src,f)):
                            source = join(src,f)
                        z.write(source,"%s_%s/%s"%(key[0],key[1],f))
            names.append("reports.zip")
            archive = join(out,"reports.zip")
        except Exception as exc:
            log(u"CHECK Report ZIP unavailable. Individual reports retained. %s"%exc)
        for f in names:
            try:
                publish(join(temp,f),join(out,f))
            except Exception as exc:
                log(u"CHECK Could not refresh %s. %s"%(f,exc))
                if f == "reports.zip":
                    archive = None
                    if state in ("FINISHED","STOPPED"):
                        alternate = join(out,"reports_"+uuid.uuid4().hex[:8]+".zip")
                        os.rename(join(temp,f),alternate)
                        archive = alternate
                        log(u"CHECK Use the new report archive "+archive)
        return archive
    finally:
        shutil.rmtree(temp,ignore_errors=True)


def preflight(c, rows, series, passes, log):
    """Check pending boards before creating any projects. X01 has two drives."""
    checked = {}
    for row in rows:
        if row["status"] != "PENDING":
            continue
        code = row["case"]
        if code not in checked:
            try:
                spec = c["request"](code, row["drive"], series, passes)
                c["check_inputs"](spec)
                checked[code] = None
            except Exception as exc:
                checked[code] = u"%s" % exc or type(exc).__name__
                log(u"%s   ERROR during INPUTS\n%s" % (code, traceback.format_exc()))
        if checked[code]:
            row.update(status="ERROR", action="INPUTS", detail=checked[code], seconds=0)
    if checked:
        log("INPUTS   %d/%d pending designs verified." %
            (sum(v is None for v in checked.values()), len(checked)))


def execute(desktop, c, path, out, series, passes):
    def log(text):
        line = u"%s   %s"%(stamp(),text)
        append_log(desktop,c,join(out,"overnight.log"),line)
        message(desktop,0,line)
    log("r4   Starting nine-drive queue. Series %s, %d passes."%(series,passes))
    if os.path.isfile(join(HERE,"STOP.txt")) and os.path.isfile(join(out,"status.csv")):
        log("STOP.txt found. Existing reports preserved. Remove STOP.txt to resume.")
        return out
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
            return reports(c,path,out,rows,records,state,log)
        except Exception:
            log(u"CHECK Snapshot failed. See original reads. "+traceback.format_exc())

    if not os.path.isfile(join(HERE,"STOP.txt")):
        preflight(c, rows, series, passes, log)
    update()
    snapshot("STARTED")
    state="FINISHED"
    for row,key in zip(rows,SCREEN):
        if row["status"] == "ERROR":
            continue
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
            trace = row.pop("_trace", None) or traceback.format_exc()
            log(u"%s %s   ERROR during %s\n%s"%(key[0],key[1],row["action"],trace))
        row["seconds"]=round(time.time()-start,1)
        log("%d/9   %s %s   %s   %.1f s"%(row["run"],key[0],key[1],row["status"],row["seconds"]))
        update()
        snapshot("IN PROGRESS")
    archive = snapshot(state)
    log(state+"   "+counts(rows))
    if not archive:
        log("CHECK No updated archive. Use the individual project reads.")
    message(desktop,1 if not archive or any(r["status"]!="PASS" for r in rows) else 0,
            state+"   "+counts(rows)+"   "+(archive or out))
    return out


def run(desktop):
    try:
        c = runpy.run_path(join(HERE,"campaign.py"))
        if "check_inputs" not in c or "checked_design" not in c or "write_metrics" not in c:
            raise ValueError("Extract the full r4 update beside this launcher, including campaign.py and native.py.")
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
