# -*- coding: utf-8 -*-
"""One ER23 fixed-current experiment at a time. Native AEDT IronPython 2.7."""
from __future__ import division
import os, re, time, uuid, runpy, traceback, json
from os.path import abspath, join, dirname, basename, isfile, isdir

HERE = dirname(abspath(__file__))
# Released ZIP embeds the common runtime. A repository checkout already has it.
COMMON = join(HERE,"shared")
if not isdir(COMMON) and isfile(join(HERE,"build_kit.py")):
    COMMON = join(dirname(HERE),"er23_phase2b")
RUNS = join(HERE,"runs")
STOP = join(HERE,"STOP.txt")
HEAD = ["profile","job","status","action","project","seconds","detail"]
JOB_RE = r"^ER23L_(R[123])_X01_FIX_[0-9a-f]{8}\Z"


def module(name, source=COMMON):
    return runpy.run_path(join(source,name+".py"))


IO = module("storage")
MX = module("maxwell")
QA = module("checks")
MESH = module("mesh",HERE)
REPORT = module("report",HERE)
TABLES = module("tables")
load, save, atomic = IO["load"], IO["save"], IO["atomic"]
EXC = load(join(COMMON,"excitation.json"))
REF = load(join(COMMON,"references.json"))
PROFILES = MESH["PROFILES"]


def message(desktop,level,text):
    try:
        desktop.AddMessage("","",level,u"ER23 Light   "+text)
    except Exception:
        # queue.log remains authoritative when Message Manager is unavailable.
        pass


def spec_for(profile):
    layers = list(range(1,9))
    spec = dict(revision="ER23_LIGHT_01", profile=profile, case="X01", job="X01_FIX", drive="FIX",
                source="", labels=["L%02d"%n for n in layers], layers=layers, currents=EXC["X01"],
                centers_mm=[round((4.5-n)*.197,7) for n in layers],
                design="ER23_"+profile+"_X01_FIX", f_hz=500000, temp_C=100, passes=12, loss_weight=0.)
    spec.update(MESH["controls"](profile))
    QA["check_spec"](spec)
    ref = REF["X01"]
    if spec["labels"]!=ref["labels"]:
        raise ValueError("Reference layer order mismatch")
    for key in ("foil_mW","studio_mW","currents","studio_currents","exposed_pct"):
        if len(ref["FIX"][key])!=8:
            raise ValueError("Incomplete X01 reference")
    if max(abs(a-b) for a,b in zip(QA["phasors"](spec["currents"]),
                                   QA["phasors"](ref["FIX"]["currents"])))>1.e-8:
        raise ValueError("Excitation disagrees with the original X01 FIX control")
    return json.loads(json.dumps(spec,allow_nan=False))


def base_spec():
    spec = spec_for("R1")
    for k in MESH["controls"]("R1"):
        del spec[k]
    spec.update(profile="base",revision="ER23_2B_01",design="ER23_X01_FIX",length_mm=.5)
    return spec


def record(name,spec,data):
    qa = QA["assess"](spec,data)
    seeds = data.get("seed_faces")
    if (seeds is None or len(seeds)!=len(set(seeds)) or
            len(seeds)!=2*len(spec.get("depth_labels",[])) or any(int(n)<=0 for n in seeds)):
        qa["issues"].append("Expected the prescribed number of distinct broad faces")
        qa["status"] = "REVIEW"
    qa["usable"] = qa["status"]=="READ"
    return dict(project=name,spec=spec,data=data,qa=qa,time=IO["stamp"]())


def verify_folder(root,spec):
    m = re.match(JOB_RE,basename(root))
    if (not m or m.group(1)!=spec["profile"] or
            IO["canonical"](dirname(root))!=IO["canonical"](join(RUNS,spec["profile"])) or
            not isfile(join(root,basename(root)+".aedt")) or load(join(root,"case.json"))!=spec or
            load(join(root,"solved.json"))!=dict(project=basename(root),spec=spec)):
        raise ValueError("Generated project, completed solve or case identity mismatch")


def saved(spec):
    """A completed solve without a valid read must never trigger another Analyze."""
    out = join(RUNS,spec["profile"])
    if not isdir(out):
        return None
    found = []
    for name in os.listdir(out):
        m = re.match(JOB_RE,name)
        if not m or m.group(1)!=spec["profile"]:
            continue
        root = join(out,name)
        result = join(root,"result.json")
        if not isfile(join(root,"solved.json")) and not isfile(result):
            continue
        verify_folder(root,spec)
        if not isfile(result):
            raise ValueError("Solve completed. Open "+name+" and run READ_ACTIVE.py before retrying.")
        raw = load(result)
        if raw["spec"]!=spec or raw["project"]!=name:
            raise ValueError("Saved ER23 Light result identity mismatch")
        item = record(name,spec,raw["data"])
        item["time"] = raw["time"]
        item["seconds"] = raw.get("seconds","")
        found.append(item)
    if len(found)>1:
        raise ValueError("Several completed jobs found. Keep one result per experimental folder.")
    return found[0] if found else None


def read_one(desktop, root, spec, log):
    verify_folder(root,spec)
    d = IO["active"](desktop,root,spec)
    setup = load(join(root,"setup.json"))
    MESH["verify"](d,spec,setup["seed_faces"])
    data = MX["read_control"](d,spec,log)
    data.update(seed_faces=setup["seed_faces"],weight_before=setup["weight_before"])
    IO["active"](desktop,root,spec)
    rec = record(basename(root),spec,data)
    rec["seconds"] = load(join(root,"timing.json"))["seconds"]
    save(join(root,"read_"+uuid.uuid4().hex[:8]+".json"),rec)
    atomic(join(root,"result.json"),save,rec)
    return rec


def one(desktop,out,spec,row,stage,log,preview):
    started = time.time()
    before = IO["projects"](desktop)
    name = "ER23L_"+spec["profile"]+"_X01_FIX_"+uuid.uuid4().hex[:8]
    root = join(out,name)
    if name.lower() in before:
        raise ValueError("Project name collision")
    os.mkdir(root)
    row["project"] = name
    save(join(root,"case.json"),spec)

    def detail(text):
        IO["write"](join(root,"run.log"),u"%s   %s\n"%(IO["stamp"](),text),"a")

    stage("BUILD")
    p = desktop.NewProject()
    if not p or p.SaveAs(join(root,name+".aedt"),False) is False:
        raise RuntimeError("Failed to save new project")
    if p.GetName()!=name or IO["canonical"](p.GetPath())!=IO["canonical"](root):
        raise ValueError("Unexpected project path")
    # The shared Phase 2B builder applies all-face depth seeds only for "refined".
    # Our three distinct profile names use only its common geometry and FoilLength.
    MESH["check"](spec)
    d, faces = MX["build_control"](p,spec,detail)
    if faces:
        raise ValueError("Unexpected pre-existing depth operation")
    p.SetActiveDesign(spec["design"])
    d = IO["active"](desktop,root,spec)
    seeds = MESH["seed"](d,spec,detail)
    weight = MX["read_weight"](d,detail)
    if weight is not None and abs(weight)>1.e-8:
        raise ValueError("Loss weighting differs from zero")
    save(join(root,"setup.json"),dict(seed_faces=seeds,weight_before=weight))
    if p.Save() is False:
        raise RuntimeError("Cannot save generated model")
    stage("VALIDATE")
    if int(d.ValidateDesign())!=1:
        for msg in desktop.GetMessages(name,spec["design"],2) or []:
            detail(msg)
        raise ValueError("Design validation failed")
    IO["active"](desktop,root,spec)
    MESH["verify"](d,spec,seeds)
    if p.Save() is False:
        raise RuntimeError("Cannot save validated design")
    if isfile(STOP):
        row.update(status="STOPPED",detail="STOP.txt before mesh or solve")
        return None

    stage("MESH" if preview else "SOLVE")
    old = IO["errors"](desktop,name,detail)
    IO["active"](desktop,root,spec)
    result = d.GenerateMesh(["Setup1"]) if preview else IO["solve"](d)
    IO["checked_design"](p,root,spec)
    stage("SAVE")
    if p.Save() is False:
        raise RuntimeError("Cannot save generated solution or mesh")
    new = IO["new_errors"](old,IO["errors"](desktop,name,detail))
    for msg in new:
        detail(msg)
    if preview:
        success = result is not None and not isinstance(result,bool) and result==0
    else:
        success = result is None or result is True or (result is not False and result==0)
    if not success or new:
        raise RuntimeError(u"Mesh or solve returned %s. %s"%(result,new[:1]))
    if preview:
        IO["active"](desktop,root,spec)
        MESH["verify"](d,spec,seeds)
        path = MESH["stats"](d,root,"initial",detail)
        row.update(status="MESH_ONLY",action="PREVIEW",
                   detail="Inspect Mesh Feedback and "+("initial.ms" if path else "Maxwell Mesh Statistics"))
        save(join(root,"preview.json"),dict(project=name,spec=spec,statistics=path,seed_faces=seeds))
        return None
    atomic(join(root,"timing.json"),save,dict(seconds=round(time.time()-started,1)))
    atomic(join(root,"solved.json"),save,dict(project=name,spec=spec))
    stage("READ")
    IO["active"](desktop,root,spec)
    MESH["stats"](d,root,"final",detail)
    rec = read_one(desktop,root,spec,detail)
    IO["close_owned"](desktop,root,before,log)
    return rec


def run(desktop, profile="R1", mode="solve"):
    if mode not in ("solve","mesh","read","compare"):
        raise ValueError("Unknown action")
    if mode=="read":
        p = desktop.GetActiveProject()
        if not p:
            raise ValueError("Activate an original solved ER23 Light project")
        root = abspath(p.GetPath())
        m = re.match(JOB_RE,basename(root))
        if not m:
            raise ValueError("Activate an original solved ER23 Light project")
        profile = m.group(1)
    spec = spec_for(profile)
    with IO["queue_lock"](join(HERE,"ER23Light.lock")):
        if mode=="read":
            verify_folder(root,spec)
            IO["active"](desktop,root,spec)
        if mode in ("mesh","solve") and isfile(STOP):
            message(desktop,1,"STOP.txt is present. No project was launched.")
            return
        out = (RUNS if mode=="compare" else join(RUNS,"preview",profile)
               if mode=="mesh" else join(RUNS,profile))
        if not isdir(out):
            os.makedirs(out)

        def log(text):
            line = u"%s  %s"%(IO["stamp"](),text)
            IO["write"](join(out,"queue.log"),line+u"\n","a")
            message(desktop,0,line)

        def update():
            try:
                atomic(join(out,"status.csv"),IO["csv"],[HEAD,[row[k] for k in HEAD]])
            except Exception as exc:
                log(u"Check locked status.csv. %s"%exc)

        def stage(action):
            row.update(status="RUNNING",action=action)
            log(profile+"  "+action+"  "+row["project"])
            update()

        def other(k):
            return saved(spec_for(k))

        def baseline():
            return REPORT["baseline"](HERE,base_spec(),record,log)

        if mode=="compare":
            REPORT["compare"](out,PROFILES,other,baseline(),TABLES,REF,IO,log)
            return out
        start = time.time()
        row = dict(profile=profile,job="X01_FIX",status="START",action="",project="",seconds="",detail="")
        try:
            if mode=="read":
                row["project"] = basename(root)
                stage("READ")
                rec = read_one(desktop,root,spec,log)
            else:
                rec = saved(spec) if mode=="solve" else None
                if rec:
                    row["action"] = "SAVED"
                else:
                    rec = one(desktop,out,spec,row,stage,log,mode=="mesh")
            row["seconds"] = round(time.time()-start,1)
            if rec:
                row.update(project=rec["project"],status=rec["qa"]["status"],seconds=rec["seconds"],
                           detail=u" | ".join(rec["qa"]["issues"]))
                REPORT["publish"](out,row,rec,baseline(),other,TABLES,REF,IO,log)
            else:
                update()
            log(profile+"  "+row["status"]+"  "+out)
            if row["status"]!="READ":
                message(desktop,1,row["detail"])
        except Exception as exc:
            row.update(status="ERROR",detail=u" ".join((u"%s"%exc).split())[:300],
                       seconds=round(time.time()-start,1))
            update()
            log(traceback.format_exc())
            raise
        return out
