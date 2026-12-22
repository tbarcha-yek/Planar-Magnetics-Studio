# -*- coding: utf-8 -*-
"""Light profile summaries and optional comparisons. Never import an AEDT project."""
from __future__ import division
import json, os, re, tempfile, uuid, zipfile
from os.path import dirname, isfile, join


def baseline(here, expected, record, log):
    """Only the original Phase 2B X01_FIX result, rechecked against this kit."""
    explicit = join(here,"runs","base","reports.zip")
    paths = [join(dirname(here),p,"runs","base","reports.zip") for p in ("er23_phase2b","PM2B")]
    found = [explicit] if isfile(explicit) else [p for p in paths if isfile(p)]
    if len(found)!=1:
        log("No unique base report. Optional local location is runs/base/reports.zip.")
        return None
    try:
        with zipfile.ZipFile(found[0],"r") as z:
            entries = [i for i in z.infolist() if i.filename=="X01_FIX.json"]
            if len(entries)!=1 or entries[0].file_size > 2000000:
                raise ValueError("Expected one original X01_FIX record")
            raw = json.loads(z.read("X01_FIX.json").decode("utf-8-sig"))
        if (raw["spec"]!=expected or raw["qa"]["status"]!="READ" or
                not re.match(r"^ER2B_X01_FIX_[0-9a-f]{8}\Z",raw["project"])):
            raise ValueError("Original BASE profile, excitation or quality mismatch")
        base = record(raw["project"],expected,raw["data"])
        if base["qa"]["status"]!="READ":
            raise ValueError("Saved measurements failed recheck")
        log("Matched the local base report "+found[0])
        return base
    except Exception as exc:
        log(u"Skipping unmatched base. %s"%exc)
        return None


def contrasts(old, new, tables):
    if not old or not new or old["qa"]["status"]!="READ" or new["qa"]["status"]!="READ":
        return []
    if old["spec"]["currents"]!=new["spec"]["currents"]:
        return []
    before = dict(((k,unit),v) for k,unit,v in tables["_metrics"](old))
    rows = []
    for name,unit,value in tables["_metrics"](new):
        start = before[(name,unit)]
        delta = tables["_minus"](value,start)
        change = tables["_pct"](value,start)
        rows.append([old["spec"]["profile"],new["spec"]["profile"],name,unit,
                     start,value,delta,change,None if change is None else abs(change)<1.,
                     old["project"],new["project"]])
    return rows


HEAD = ["from_profile","to_profile","metric","unit","before","after","difference",
        "signed_change_pct","below_1pct","from_project","to_project"]


def overview(rec, base, pairs, tables):
    s,qa = rec["spec"],rec["qa"]
    title = "ER23   X01_FIX   "+s["profile"]+"   "+qa["status"]
    seed = ", ".join(s["depth_labels"]) or "none"
    summary = [title, "500 kHz    100 C    +1 A primary    -2 A secondary    peak",
               "FoilLength %.2f mm    RingDepth on %s    %d faces"%(s["length_mm"],seed,
                                                          len(rec["data"]["seed_faces"])),
               "Project "+rec["project"], "READ covers extraction checks. Inspect mesh coverage separately.",
               "REVIEW leaves mesh comparisons and 5% screens ungraded.", ""]
    summary.extend(u"Check  %s"%v for v in qa["issues"])
    if base:
        summary.append("BASE is "+base["project"])
    else:
        summary.append("No verified BASE. Optional original file goes in runs/base/reports.zip.")
    summary.extend(["Step changes use 100 x (new / earlier - 1). A dash means unavailable.",
                    "", "Quantity Unit     Maxwell        BASE     vs BASE %      vs R2 %"])
    b = dict((r[2],r) for r in pairs if r[0]=="base")
    second = dict((r[2],r) for r in pairs if r[0]=="R2")
    cell = tables["_cell"]
    for name,unit,v in tables["_metrics"](rec):
        a = b.get(name,[None]*8)
        x = second.get(name,[None]*8)
        summary.append("%-8s %-5s %11s %11s %13s %12s"%(name,unit,cell(v),cell(a[4]),
                                                          cell(a[7],"%+.4f"),cell(x[7],"%+.4f")))
    summary.extend(["", "Compare BASE with R1 for length, BASE with R2 for L04 and R2 with R3 for L03.",
                    "R1 and R2 change two settings. They are separate tests.",
                    "Check quality.csv and convergence.csv before interpreting loss differences.",
                    "See comparisons.csv for signed differences in mW, mOhm, uH and nH."])
    return u"\n".join(summary)+u"\n"


def move_report(tmp, out, name, io, log):
    try:
        io["publish"](join(tmp,name),join(out,name))
    except Exception as exc:
        alt = join(out,"copy_"+uuid.uuid4().hex[:6]+"_"+name)
        os.rename(join(tmp,name),alt)
        log(u"Report locked. Latest copy %s. %s"%(alt,exc))


def publish(out,row,rec,base,other,tables,ref,io,log,refresh=False):
    profile = rec["spec"]["profile"]
    job = "X01_FIX"
    _,files = tables["tables"](profile,[row],{job:rec},ref,"FINISHED")
    pairs = contrasts(base,rec,tables)
    if pairs:
        tables["_mesh"](files["mesh_changes.csv"],[profile,job,"X01","FIX","READ"],rec,{job:base})
    if profile=="R3":
        try:
            prior = other("R2")
        except Exception as exc:
            log(u"Skipping R2 comparison. %s"%exc)
            prior = None
        pairs += contrasts(prior,rec,tables)
    files["comparisons.csv"] = [HEAD]+pairs
    fields = ["profile","job","status","action","project","seconds","detail"]
    files["status.csv"] = [fields,[row[k] for k in fields]]
    tmp = tempfile.mkdtemp(prefix="snapshot_",dir=out)
    try:
        for name,data in files.items():
            io["csv"](join(tmp,name),data)
        io["write"](join(tmp,"overview.txt"),overview(rec,base,pairs,tables))
        reports = list(files)+["overview.txt"]
        with zipfile.ZipFile(join(tmp,"reports.zip"),"w",zipfile.ZIP_STORED) as z:
            for name in sorted(reports):
                z.write(join(tmp,name),name)
            z.writestr(job+".json",json.dumps(rec,sort_keys=True,allow_nan=False,indent=2).encode("ascii"))
        for name in reports+["reports.zip"]:
            if refresh and name=="status.csv":
                continue
            move_report(tmp,out,name,io,log)
    finally:
        for name in os.listdir(tmp):
            os.remove(join(tmp,name))
        os.rmdir(tmp)


def compare(out,profiles,other,base,tables,ref,io,log):
    rows = [HEAD]
    saved = {}
    for tag in profiles:
        try:
            saved[tag] = other(tag)
        except Exception as exc:
            log(u"Skipping %s. %s"%(tag,exc))
    for tag in profiles:
        rec = saved.get(tag)
        if rec:
            row = dict(profile=tag,job="X01_FIX",project=rec["project"],status=rec["qa"]["status"],
                       action="SAVED",seconds=rec["seconds"],detail=u" | ".join(rec["qa"]["issues"]))
            publish(join(out,tag),row,rec,base,saved.get,tables,ref,io,log,refresh=True)
            rows.extend(contrasts(base,rec,tables))
    rows.extend(contrasts(saved.get("R2"),saved.get("R3"),tables))
    tmp = tempfile.mkdtemp(prefix="comparison_",dir=out)
    try:
        io["csv"](join(tmp,"comparison.csv"),rows)
        move_report(tmp,out,"comparison.csv",io,log)
    finally:
        for name in os.listdir(tmp):
            os.remove(join(tmp,name))
        os.rmdir(tmp)
    log("Saved %d accepted comparison rows under %s"%(len(rows)-1,out))
