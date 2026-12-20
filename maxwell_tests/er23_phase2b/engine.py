# -*- coding: utf-8 -*-
"""Standalone ER23 queue. Embedded IronPython 2.7, also testable with CPython."""
from __future__ import division
import os, re, time, uuid, runpy, tempfile, traceback, json, zipfile
from os.path import abspath, join, dirname, basename, isfile, isdir
HERE = dirname(abspath(__file__))


def module(name):
    return runpy.run_path(join(HERE, name+".py"))


IO = module("storage")
MX = module("maxwell")
QA = module("checks")
TABLES = module("tables")["tables"]
load, save, atomic = IO["load"], IO["save"], IO["atomic"]
EXC = load(join(HERE,"excitation.json"))
REF = load(join(HERE,"references.json"))
REV = "ER23_2B_01"
HEAD = ["job","status","action","project","seconds","detail"]
ORDER = ["X01_FIX","X02_FIX","X01_FREE","X02_FREE"]
JOB_RE = r"^ER2B_(X0[12]_(?:FIX|FREE2?))_[0-9a-f]{8}\Z"


def spec_for(profile, job, parent=None):
    if profile not in ("base","refined") or job not in ORDER+["X01_FREE2","X02_FREE2"]:
        raise ValueError("Unknown profile or job")
    case, tag = job.split("_")
    layers = [1,2,3,4]+([5,6,7,8] if case=="X01" else [8,9,10,11])
    drive = "FIX" if tag=="FIX" else "FREE"
    if drive=="FIX":
        amps, source = EXC[case], ""
    else:
        previous = case+("_FIX" if tag=="FREE" else "_FREE")
        if (not parent or parent["spec"]["job"]!=previous or parent["spec"]["profile"]!=profile or
                not parent["qa"]["usable" if tag=="FREE" else "needs_replay"]):
            raise ValueError("Requires a verified local source matrix from "+previous)
        amps, source = parent["qa"]["ports"]["OPP"], parent["project"]
    spec = dict(revision=REV, profile=profile, case=case, job=job, drive=drive, source=source,
                labels=["L%02d"%n for n in layers], layers=layers, currents=amps,
                centers_mm=[round(((layers[-1]+1)*.5-n)*.197,7) for n in layers],
                design="ER23_"+job, f_hz=500000, temp_C=100, passes=12,
                length_mm=.50 if profile=="base" else .35, loss_weight=0.0)
    QA["check_spec"](spec)
    if spec["labels"]!=REF[case]["labels"]:
        raise ValueError("Reference layer order mismatch")
    return json.loads(json.dumps(spec,allow_nan=False))


def preflight(profile):
    for case in ("X01","X02"):
        s = spec_for(profile,case+"_FIX")
        ref = REF[case]
        for d in ("FIX","FREE"):
            for key in ("foil_mW","studio_mW","currents","studio_currents","exposed_pct"):
                if len(ref[d][key])!=8:
                    raise ValueError("Incomplete reference")
        if max(abs(complex(*a)-complex(*b)) for a,b in zip(s["currents"],ref["FIX"]["currents"]))>1.e-8:
            raise ValueError("Excitation disagrees with the Phase 2A control")


def record(root,spec,data):
    return dict(project=basename(root),spec=spec,data=data,qa=QA["assess"](spec,data),time=IO["stamp"]())


def verify_folder(root,spec):
    if (not re.match(JOB_RE,basename(root)) or not basename(root).startswith("ER2B_"+spec["job"]+"_") or
            IO["canonical"](dirname(root))!=IO["canonical"](join(HERE,"runs",spec["profile"])) or
            not isfile(join(root,basename(root)+".aedt")) or load(join(root,"case.json"))!=spec or
            load(join(root,"solved.json"))!=dict(project=basename(root),spec=spec)):
        raise ValueError("Generated project, completed solve or case identity mismatch")


def saved(out, spec, log):
    found = []
    for name in os.listdir(out):
        if not re.match(JOB_RE,name) or not name.startswith("ER2B_"+spec["job"]+"_"):
            continue
        root = join(out,name)
        f = join(root,"result.json")
        if not isfile(f):
            continue
        try:
            verify_folder(root,spec)
            raw = load(f)
            if raw["spec"]!=spec or raw["project"]!=name:
                raise ValueError("Wrong result provenance")
            item = record(root,spec,raw["data"])
            item["time"] = raw["time"]
            found.append((os.path.getmtime(f),name,item))
        except Exception as exc:
            log(u"Ignoring unmatched report %s. %s"%(name,exc))
    return sorted(found)[-1][2] if found else None


def previous(out,profile,log):
    records = {}
    if not isdir(out):
        return records
    for job in ORDER+["X01_FREE2","X02_FREE2"]:
        try:
            spec = spec_for(profile,job,records.get(parent_key(job)))
        except ValueError:
            continue
        r = saved(out,spec,log)
        if r:
            records[job] = r
    return records


def parent_key(job):
    return job[:3]+("_FREE" if job.endswith("_FREE2") else "_FIX")


def read_one(desktop,root,spec,log):
    verify_folder(root,spec)
    d = IO["active"](desktop,root,spec)
    observed = load(join(root,"setup.json"))
    data = MX["read_control"](d,spec,log)
    data.update(observed)
    IO["active"](desktop,root,spec)
    rec = record(root,spec,data)
    # Preserve earlier reads even if a subsequent re-read fails.
    save(join(root,"read_"+uuid.uuid4().hex[:8]+".json"),rec)
    atomic(join(root,"result.json"),save,rec)
    return rec


def one(desktop,out,spec,row,stage,log,preview=False):
    before = IO["projects"](desktop)
    name = "ER2B_"+spec["job"]+"_"+uuid.uuid4().hex[:8]
    root = join(out,name)
    if name.lower() in before:
        raise ValueError("Project name collision")
    os.mkdir(root)
    row["project"] = name
    save(join(root,"case.json"),spec)

    def detail(text):
        IO["write"](join(root,"run.log"),u"%s   %s\n"%(IO["stamp"](),text),"a")
    may_close = False
    try:
        stage("BUILD")
        p = desktop.NewProject()
        if not p or p.SaveAs(join(root,name+".aedt"),False) is False:
            raise RuntimeError("Failed to save new project")
        if p.GetName()!=name or IO["canonical"](p.GetPath())!=IO["canonical"](root):
            raise ValueError("Unexpected project path")
        d, faces = MX["build_control"](p,spec,detail)
        p.SetActiveDesign(spec["design"])
        d = IO["active"](desktop,root,spec)
        weight = MX["read_weight"](d,detail)
        if weight is not None and abs(weight)>1.e-8:
            raise ValueError("Loss weighting differs from zero")
        save(join(root,"setup.json"),dict(seed_faces=faces,weight_before=weight))
        if p.Save() is False:
            raise RuntimeError("Cannot save generated model")
        stage("VALIDATE")
        if int(d.ValidateDesign())!=1:
            for m in desktop.GetMessages(name,spec["design"],2) or []:
                detail(m)
            raise ValueError("Design validation failed")
        IO["active"](desktop,root,spec)
        if p.Save() is False:
            raise RuntimeError("Cannot save validated design")
        if preview:
            return None
        stage("SOLVE")
        old = IO["errors"](desktop,name,detail)
        result = IO["solve"](d)
        stage("SAVE")
        IO["checked_design"](p,root,spec)
        if p.Save() is False:
            raise RuntimeError("Cannot save solved project")
        new = IO["new_errors"](old,IO["errors"](desktop,name,detail))
        for msg in new:
            detail(msg)
        if result is False or (result is not None and result is not True and result!=0) or new:
            raise RuntimeError(u"Analyze or save returned %s. %s"%(result,new[:1]))
        atomic(join(root,"solved.json"),save,dict(project=name,spec=spec))
        stage("READ")
        rec = read_one(desktop,root,spec,detail)
        may_close = True
        return rec
    except Exception:
        detail(traceback.format_exc())
        raise
    finally:
        if may_close:
            IO["close_owned"](desktop,root,before,log)
        elif not preview:
            log("Inspect "+name+" before retry. No force-close or second Analyze attempted.")


def row_for(job):
    return dict(job=job, status="PENDING", action="", project="",seconds="", detail="")


def describe(row,r,action):
    row.update(status=r["qa"]["status"],action=action,project=r["project"],
               detail=u" | ".join(r["qa"]["issues"]))


def status(rows):
    return [HEAD]+[[r[k] for k in HEAD] for r in rows]


def snapshot(out,profile,rows,records,state,base,log):
    summary, files = TABLES(profile,rows,records,REF,state,base)
    files["status.csv"] = status(rows)
    tmp = tempfile.mkdtemp(prefix="snapshot_",dir=out)
    try:
        for name, table in files.items():
            IO["csv"](join(tmp,name),table)
        IO["write"](join(tmp,"overview.txt"),summary)
        reports = list(files)+["overview.txt"]
        with zipfile.ZipFile(join(tmp,"reports.zip"),"w",zipfile.ZIP_STORED) as z:
            for name in sorted(reports):
                z.write(join(tmp,name),name)
            for job in sorted(records):
                z.writestr(job+".json",json.dumps(records[job],sort_keys=True,allow_nan=False,indent=2).encode("ascii"))
        for name in reports+["reports.zip"]:
            try:
                IO["publish"](join(tmp,name),join(out,name))
            except Exception as exc:
                alt = join(out,"copy_"+uuid.uuid4().hex[:6]+"_"+name)
                os.rename(join(tmp,name),alt)
                log(u"Report locked. Latest copy %s. %s"%(alt,exc))
    finally:
        for name in os.listdir(tmp):
            os.remove(join(tmp,name))
        os.rmdir(tmp)


def run(desktop, profile="base", mode="solve"):
    if mode not in ("solve","build","read"):
        raise ValueError("Unknown action")
    if mode=="read":
        p = desktop.GetActiveProject()
        if not p:
            raise ValueError("Activate a generated solved ER23 project")
        root = abspath(p.GetPath())
        profile = basename(dirname(root))
        if (profile not in ("base","refined") or not re.match(JOB_RE,basename(root)) or
                IO["canonical"](dirname(root))!=IO["canonical"](join(HERE,"runs",profile))):
            raise ValueError("Activate the original generated project in this kit")
    preflight(profile)
    stop = join(HERE,"STOP.txt")
    with IO["queue_lock"](join(HERE,"ER23.lock")):
        if mode!="read" and isfile(stop):
            IO["message"](desktop,1,"Remove STOP.txt and relaunch when ready.")
            return
        out = join(HERE,"runs","preview" if mode=="build" else profile)
        if not isdir(out):
            os.makedirs(out)
        def log(text):
            line = u"%s  %s"%(IO["stamp"](),text)
            IO["write"](join(out,"queue.log"),line+u"\n","a")
            IO["message"](desktop,0,line)
        log("ER23  "+profile+"  "+mode)
        if mode=="build":
            for job in ORDER[:2]:
                if isfile(stop):
                    break
                one(desktop,out,spec_for(profile,job),row_for(job),log,log,True)
            log("Preview only. No Analyze requested.")
            return out
        records = previous(out,profile,log)
        if mode=="read":
            j = re.match(JOB_RE,basename(root)).group(1)
            spec = spec_for(profile,j,records.get(parent_key(j)))
            read_one(desktop,root,spec,log)
            records = previous(out,profile,log)
        base = previous(join(HERE,"runs","base"),"base",log) if profile=="refined" else None
        rows = [row_for(j) for j in ORDER]
        for row in rows:
            if row["job"] in records:
                describe(row,records[row["job"]],"SAVED")
        def refresh(state):
            try:
                snapshot(out,profile,rows,records,state,base,log)
            except Exception:
                log(u"Could not publish snapshot. Individual results retained. "+traceback.format_exc())
                if state!="RUNNING":
                    raise
        def update():
            try:
                atomic(join(out,"status.csv"),IO["csv"],status(rows))
            except Exception as e:
                log(u"Check locked status.csv. %s"%e)
        state = "REREAD" if mode=="read" else "FINISHED"
        # Append a single correction only when the first replay's own matrix requires one.
        def schedule():
            for code in ("X01","X02"):
                j = code+"_FREE"
                if j in records and records[j]["qa"]["needs_replay"] and not any(r["job"]==j+"2" for r in rows):
                    r = row_for(j+"2")
                    if j+"2" in records:
                        describe(r,records[j+"2"],"SAVED")
                    rows.append(r)
        schedule()
        if mode=="solve":
            refresh("RUNNING")
            for row in rows:
                job = row["job"]
                if isfile(stop):
                    state = "STOPPED"
                    break
                if job in records:
                    continue
                if "_FREE" in job and parent_key(job) not in records:
                    row.update(status="BLOCKED",detail="Missing "+parent_key(job))
                    continue
                try:
                    spec = spec_for(profile,job,records.get(parent_key(job)))
                except ValueError as e:
                    row.update(status="BLOCKED",detail=u"%s"%e)
                    continue
                t = time.time()
                def stage(s):
                    row.update(status="RUNNING",action=s)
                    log(job+"  "+s+"  "+row["project"])
                    update()
                try:
                    r = one(desktop,out,spec,row,stage,log)
                    records[job] = r
                    describe(row,r,"READ")
                    schedule()
                except Exception as e:
                    row.update(status="ERROR",detail=u" ".join((u"%s"%e).split())[:300])
                    log(traceback.format_exc())
                    state = "PAUSED"
                row["seconds"] = round(time.time()-t,1)
                log(u"%s  %s  %s"%(job,row["status"],row["detail"]))
                update()
                refresh("RUNNING")
                if state=="PAUSED":
                    break
        refresh(state)
        log(state+"   "+out)
        IO["message"](desktop,1 if any(r["status"]!="READ" for r in rows) else 0,
                      state+"   See status.csv and overview.txt in "+out)
        return out
