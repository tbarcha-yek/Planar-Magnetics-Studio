# -*- coding: utf-8 -*-
"""Planar Magnetics Studio extreme cases. AEDT IronPython 2.7 and Python 3."""
from __future__ import division
import binascii
import io
import json
import os
from os.path import join, dirname, basename
import re
import runpy
import tempfile
import time
import traceback
import uuid

HERE = dirname(os.path.abspath(__file__))


def load(path):
    with io.open(path,"r",encoding="utf-8-sig") as f:
        return json.loads(f.read())


def write(path, text, mode="w"):
    with io.open(path, mode, encoding="utf-8") as f:
        f.write(u"%s" % text)


def save(path, obj):
    write(path, json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n")


def csv(path, rows):
    def quote(value):
        s = u"" if value is None else u"%s" % value
        if any(c in s for c in (u'"', u',', u'\r', u'\n')):
            return u'"'+s.replace(u'"',u'""')+u'"'
        return s
    write(path, u"".join(u",".join(quote(x) for x in row)+u"\n" for row in rows))


def module(name):
    return runpy.run_path(join(HERE,name+".py"))


BOOK = load(join(HERE, "catalog.json"))
if BOOK["revision"] != "PM_EXT_01" or BOOK["version"] != "7.30.0":
    raise ValueError("Use the catalog supplied with this revision of the kit.")
SCORE = module("score")["score"]
CROSSCHECK = module("crosscheck")["crosscheck"]


def series_path(series, passes):
    if (not re.match(r"^[A-Z0-9_-]{1,12}\Z",series) or
            isinstance(passes,float) or passes not in (12,16)):
        raise ValueError("Use 1-12 uppercase letters, digits, - or _ for series and 12 or 16 passes.")
    return join(HERE,"runs", "series_"+series, "p%d"%passes)


def request(code, drive, series, passes):
    series_path(series,passes)
    if code not in BOOK["cases"]:
        raise ValueError("Choose case X01 through X08.")
    x = BOOK["cases"][code]
    if drive not in x["drives"]:
        raise ValueError(code+" accepts "+", ".join(sorted(x["drives"])))
    ref = dict(x["drives"][drive], R_mohm=x["R_mohm"], L_uH=x["L_uH"])
    return dict(revision=BOOK["revision"], version=BOOK["version"], case=code, drive=drive,
                series=series, passes=passes, f_hz=500000, temp_C=100,
                design="PM_"+code+"_"+drive, names=x["names"], turns=x["turns"],
                geometry_crc=x["geometry_crc"], settings_crc=x["settings_crc"],
                ports=ref.pop("ports"), studio=ref)


def input_crc(path):
    # IronPython 2's built-in binary reader can return a CLR string, while
    # b-prefixed literals are Bytes. Use a one-to-one byte mapping so both
    # runtimes replace only CRLF and preserve every other byte for the CRC.
    with io.open(path, "r", encoding="latin-1", newline="") as f:
        data = f.read().replace(u"\r\n", u"\n").encode("latin-1")
    return "%08x" % (binascii.crc32(data) & 0xffffffff)


def check_inputs(spec):
    folder = join(HERE,"cases",spec["case"])
    for name, key in (("studio.json","settings_crc"),("geometry.py","geometry_crc")):
        try:
            crc = input_crc(join(folder,name))
        except Exception as exc:
            raise ValueError(u"Cannot check %s/%s. %s" % (spec["case"], name, exc))
        if crc != spec[key]:
            raise ValueError("Changed inputs for "+spec["case"]+". Restore the original "+name)
    return folder


def geometry(spec):
    folder = check_inputs(spec)
    return runpy.run_path(join(folder,"geometry.py"))


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def checked_design(p, root, spec):
    """Check the exact project handle that the caller will operate on."""
    if (not p or canonical(p.GetPath()) != canonical(root) or p.GetName() != basename(root)
            or not os.path.isfile(join(root,basename(root)+".aedt"))):
        raise ValueError("Activate the original project in its generated folder.")
    d = p.GetActiveDesign()
    if not d or d.GetName().split(";")[-1] != spec["design"]:
        raise ValueError("Activate "+spec["design"]+" and try again.")
    return d


def active(desktop, root, spec):
    return checked_design(desktop.GetActiveProject(),root,spec)


def check_manifest(path):
    s = load(join(path,"case.json"))
    expected = request(s["case"],s["drive"],s["series"],s["passes"])
    # Compare at the precision used by the local JSON writer on both Python runtimes.
    if s != json.loads(json.dumps(expected)) or canonical(dirname(path)) != canonical(series_path(s["series"],s["passes"])):
        raise ValueError("Case manifest, kit, series or mesh mismatch.")
    if not re.match(r"^"+s["case"]+"_"+s["drive"]+r"_[a-f0-9]{8}\Z",basename(path)):
        raise ValueError("The project folder does not match the case.")
    return s


def latest(path, log):
    """Keep the latest complete read per drive. Ignore stale or unrelated cases."""
    result = {}
    # A real directory can contain '[' or ']' and must never become a glob.
    for name in sorted(os.listdir(path)):
        if not re.match(r"^X[0-9]{2}_",name):
            continue
        root = join(path,name)
        if not os.path.isfile(join(root,"case.json")):
            continue
        try:
            s = check_manifest(root)
        except Exception as exc:
            log("CHECK Skipping "+basename(root)+"  "+str(exc))
            continue
        for child in sorted(os.listdir(root)):
            if not child.startswith("read_"):
                continue
            f = join(root,child,"result.json")
            if not os.path.isfile(f):
                continue
            try:
                r = load(f)
                if r["spec"] != s or r["project"] != basename(root) or r["folder"] != basename(dirname(f)):
                    raise ValueError("Mismatched result provenance")
                key = s["case"],s["drive"]
                if key in result and result[key]["time"] >= r["time"]:
                    continue
                # Recompute the status from raw measurements, never trust a cached grade.
                grade = SCORE(s,r["data"])
                r.update(status=grade["status"],grade=grade)
                result[key] = r
            except Exception as exc:
                log("CHECK Skipping "+f+"  "+str(exc))
    return result


def next_run(results):
    for key in BOOK["screen"]:
        r = results.get(tuple(key))
        if r is None or not r["data"].get("total_mW"):
            return tuple(key)
    return None


def pairs(results, folder):
    """Compare measured changes with the frozen predictions for the same drive."""
    rows = [["change","drive","base_case","test_case","metric","unit",
             "maxwell_base","maxwell_test","studio_base","studio_test",
             "maxwell_change_pct","studio_change_pct","difference_pp",
             "base_source","test_source"]]
    for label, base, test, drive in (
            ("Three blank layers","X01","X02","OPP"),
            ("Center gap","X01","X03","P"),
            ("Four vias to one","X04","X08","OPP"),
            ("Core and material transfer","X01","X06","P"),
            ("Center gap","X01","X03","OPP")):
        runs = [results.get((code,drive)) for code in (base,test)]
        if any(not r or r["status"] not in ("PASS","MISS") for r in runs):
            continue
        if runs[0]["spec"]["ports"] != runs[1]["spec"]["ports"]:
            continue
        sources = [r["project"]+"/"+r["folder"] for r in runs]
        tables = [dict((v[0],v) for v in r["grade"]["rows"][1:]) for r in runs]
        for metric in ("Terminal","PCB","Leads","L drive/P1"):
            a,b = [t[metric] for t in tables]
            if not all((a[2],b[2],a[3],b[3])) or not float(a[2]) or not float(a[3]):
                continue
            mx,st = [100.*(float(b[k])/float(a[k])-1.) for k in (2,3)]
            rows.append([label,drive,base,test,metric,a[1],a[2],b[2],a[3],b[3],
                         mx,st,st-mx]+sources)
    csv(join(folder,"paired.csv"),rows)


def plan(results, folder, queue=None):
    keys = [tuple(k) for k in BOOK["screen"]]
    pending = dict(((r["case"],r["drive"]),r) for r in (queue or []))
    all_rows = []
    snapshot = ["PM EXT 01   Studio "+BOOK["version"]+"   500 kHz   100 C",
                "Percent errors relative to Maxwell. Leads and projected L are diagnostic.",
                "                    Total     PCB    Leads    Max R    Max L   Max coil   L drive",
                "                    error   error    error    |err|    |err|      |err|     error"]
    rows = [["screen","case","drive","status","studio_total_mW","maxwell_total_mW",
             "error_pct","max_target_error_pct","pass_drift_pct","missed","issues","source"]]
    for i,(code,drive) in enumerate(keys+sorted(set(results)-set(keys))):
        target = BOOK["cases"][code]["drives"][drive]["total_mW"]
        r = results.get((code,drive),{})
        step = pending.get((code,drive),{})
        status = r.get("status",step.get("status","PENDING"))
        grade = r.get("grade",{})
        total = r.get("data",{}).get("total_mW")
        src = r["project"]+"/"+r["folder"] if r else step.get("project","")
        if r:
            detail = grade["rows"]
            if not all_rows:
                all_rows.append(["case","drive","status","source"]+detail[0])
            all_rows.extend([[code,drive,r["status"],src]+item for item in detail[1:]])
            errors = dict((item[0],float(item[5])) for item in detail[1:] if item[5])
            def fmt(value):
                return "%+7.2f"%value if value is not None else "     --"
            def largest(keys):
                values = [abs(errors[k]) for k in keys if k in errors]
                return "%7.2f"%max(values) if values else "     --"
            def matrix(prefix):
                return largest([k for k in errors if k.startswith(prefix+" ") and "/" not in k])
            proj = next((v for k,v in errors.items() if k.startswith("L drive/")),None)
            snapshot.append("%s %-4s %-6s %s %s %s  %s  %s    %s   %s" %
                            (code,drive,r["status"],fmt(errors.get("Terminal")),
                             fmt(errors.get("PCB")),fmt(errors.get("Leads")),matrix("R"),matrix("L"),
                             largest(r["spec"]["names"]),fmt(proj)))
        elif i<len(keys):
            snapshot.append("%s %-4s %-7s %s" % (code,drive,status,step.get("action","")))
        rows.append([i+1 if i<len(keys) else "", code, drive, status,
                     target, total, (100.*(target/total-1.) if total else None),
                     grade.get("max_error_pct"),grade.get("pass_drift_pct"),
                     " | ".join(grade.get("missed",[])),
                     " | ".join(grade.get("issues",[])) if r else step.get("detail",""),src])
    csv(join(folder,"screen.csv"),rows)
    pairs(results, folder)
    nxt = next_run(results)
    text = ("Next screen run   %s %s" % nxt if nxt else
            "All nine screen drives read. Review every MISS and REVIEW before drawing conclusions.")
    csv(join(folder,"all_comparisons.csv"),all_rows or [
        ["case","drive","status","source","metric","unit","maxwell","studio",
         "studio_minus_maxwell","error_pct","role","result"]])
    if queue is not None:
        return snapshot
    write(join(folder,"overview.txt"),"\n".join(snapshot+["",text,""]))
    return text


def build(desktop, root, spec, log):
    log("Checking Studio settings and geometry for "+spec["case"])
    geom = geometry(spec)
    log("Case inputs verified and geometry loaded.")
    name = basename(root)
    path = join(root,name+".aedt")
    if os.path.exists(path):
        raise ValueError("Expected a fresh project path.")
    save(join(root,"request.json"),spec)
    log("Creating Maxwell project "+name)
    p = desktop.NewProject()
    if not p:
        raise RuntimeError("Could not create a project")
    if p.SaveAs(path,False) is False:
        raise RuntimeError("Could not create project file.")
    if canonical(p.GetPath()) != canonical(root) or p.GetName()!=name:
        raise RuntimeError("Check project location before continuing.")
    module("native")["build"](p,spec["design"],spec,geom,log)
    p.SetActiveDesign(spec["design"])
    d = active(desktop,root,spec)
    if p.Save() is False:
        raise RuntimeError("Could not save project before validation.")
    if int(d.ValidateDesign()) != 1:
        for msg in desktop.GetMessages(name,spec["design"],2) or []:
            log(msg)
        raise ValueError("Maxwell validation failed. Inspect the errors before analysis.")
    if p.Save() is False:
        raise RuntimeError("Could not save validated project.")
    save(join(root,"case.json"),spec)
    return path


def write_metrics(root, spec, data, check):
    """Produce the case reports from measurements, including on a resumed run."""
    csv(join(root,"comparison.csv"),check["rows"])
    csv(join(root,"solid_loss_by_pass.csv"),[["pass","SolidLoss_mW"]]+(data.get("history_mW") or []))
    if data.get("R_mohm") is not None and data.get("L_uH") is not None:
        csv(join(root,"native_matrix.csv"),[["row","col","R_mohm","L_uH"]]+[
            [a,b,data["R_mohm"][i][j],data["L_uH"][i][j]]
            for i,a in enumerate(spec["names"]) for j,b in enumerate(spec["names"])])
    output = join(root,"summary.txt")
    lines = ["%s   %s   Studio %s   series %s   %d passes"%(spec["case"],spec["drive"],
             spec["version"],spec["series"],spec["passes"]),
             BOOK["cases"][spec["case"]]["title"]+"   500 kHz   100 C   peak A", "",check["summary"]]
    write(output,"\n".join(lines)+"\n")
    return output,lines


def read(d, spec, root, log):
    geom = geometry(spec)
    for method,args in (("ExportConvergence",("Setup1","",join(root,"setup.conv"))),
                        ("ExportMeshStats",("Setup1","",join(root,"mesh.ms"),False))):
        try:
            if getattr(d,method)(*args) is False:
                raise ValueError("rejected")
        except Exception as exc:
            log("Optional "+method+" unavailable. "+str(exc))
    data = module("native")["read"](d,spec,geom,log)
    check = SCORE(spec,data)
    record = dict(time=time.time(),spec=spec,project=basename(dirname(root)),folder=basename(root),
                  status=check["status"],data=data)
    output,lines = write_metrics(root,spec,data,check)
    save(join(root,"result.json"),record)
    results = latest(dirname(dirname(root)),log)
    nxt = plan(results,root)
    lines += ["",nxt,"See screen.csv for the latest results in this series and mesh.",""]
    group = [results[k] for k in sorted(results) if k[0]==spec["case"]]
    lines += CROSSCHECK(group)
    lines += ["", "Source reads"]+[r["project"]+"/"+r["folder"]+"   "+r["status"] for r in group]
    write(output,"\n".join(lines)+"\n")
    return output,check["status"],nxt


def run(desktop, action):
    folder = None
    def log(msg):
        if folder:
            write(join(folder,"run.log"),u"%s\n"%msg,"a")
    def notify(level, text):
        try:
            desktop.AddMessage("", "", level, u"Studio validation   "+text)
        except Exception:
            pass
    try:
        if action in ("next","selected"):
            cfg = load(join(HERE,"settings.json"))
            if set(cfg) != set(("series","passes","case","drive")):
                raise ValueError("Expected series, passes, case and drive in settings.json.")
            path = series_path(cfg["series"],cfg["passes"])
            if not os.path.isdir(path):
                os.makedirs(path)
            if action=="next":
                key = next_run(latest(path,lambda msg: notify(1,msg)))
                if not key:
                    notify(0,"All screen drives read. Review screen.csv or use 03_build_selected.py.")
                    return None
            else:
                key = cfg["case"],cfg["drive"]
            spec = request(key[0],key[1],cfg["series"],cfg["passes"])
            name = "%s_%s_%s"%(key[0],key[1],uuid.uuid4().hex[:8])
            folder = join(path,name)
            os.mkdir(folder)
            log(spec["design"])
            out = build(desktop,folder,spec,log)
            notify(0,"Built "+spec["design"]+". Inspect, analyze Setup1, save, run 02_read_active.py. "+out)
        elif action=="read":
            p = desktop.GetActiveProject()
            if not p or not os.path.isfile(join(p.GetPath(),"case.json")):
                raise ValueError("Activate the saved extreme-case design in this kit.")
            path = os.path.abspath(p.GetPath())
            spec = check_manifest(path)
            d = active(desktop,path,spec)
            folder = tempfile.mkdtemp(prefix="read_",dir=path)
            log(spec["design"])
            out,status,nxt = read(d,spec,folder,log)
            notify(0 if status=="PASS" else 1,status+"   "+nxt+"   "+out)
        else:
            raise ValueError("Unknown action")
        log("Output "+out)
        return out
    except Exception as exc:
        log(traceback.format_exc())
        notify(2,u"%s  %s" % (exc,join(folder,"run.log") if folder else ""))
        raise
