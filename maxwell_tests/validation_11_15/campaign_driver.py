# -*- coding: utf-8 -*-
"""PM_FWX_01 11-15 | saved-case dispatcher for AEDT IronPython 2.7."""
from __future__ import division
import io
import json
import os
import re
import runpy
import sys
import tempfile
import time
import traceback
import uuid
from os.path import join, dirname

HERE = dirname(os.path.abspath(__file__))
REVISION = "PM_FWX_01_11_15_r2"
LEGACY_REVISION = "PM_FWX_01_11_15_r1"
STUDIO_VERSION = "7.29.0"
BUILDERS = {11:"rz_build",12:"rz_build",13:"rings_build",14:"rings_build",15:"pcb_build"}
READERS = {11:"rz_read",12:"rz_read",13:"rings_read",14:"rings_read",15:"pcb_build"}
CONTROLS = {11:"air",12:"closed",13:"closed"}
ORDER = ("S", "P", "OPP", "Q")


def module(name):
    return runpy.run_path(join(HERE, name + ".py"))


E = module("evaluate")


def load(path):
    with io.open(path, "r", encoding="utf-8-sig") as f:
        return json.loads(f.read())


def write(path, text, mode="w"):
    with io.open(path, mode, encoding="utf-8") as f:
        f.write(u"%s\n" % text)


def save(path, data):
    write(path, json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


def studio_rows(n, mode, revision=REVISION):
    """Keep archived r1 predictions exclusively for validating original manifests."""
    if revision == LEGACY_REVISION:
        table = load(join(HERE,"studio_7_28_1.json"))
    elif revision == REVISION:
        table = load(join(HERE,"studio.json"))
        if table.get("studio_version") != STUDIO_VERSION:
            raise ValueError("Use studio.json supplied with this kit for Studio "+STUDIO_VERSION)
    else:
        raise ValueError("Unknown case revision")
    if n in CONTROLS:
        return table[CONTROLS[n]][mode]
    return table["er" if n==14 else "board"]


def config(n, settings, revision=REVISION):
    if n not in BUILDERS or set(settings) != set(("drive","mesh","rz_split","series")):
        raise ValueError("Check experiment and the four keys in settings.json")
    drive, mesh = settings["drive"],settings["mesh"]
    if drive not in ORDER or mesh not in ("standard", "fine"):
        raise ValueError("Use drive S, P, OPP or Q and mesh standard or fine")
    if settings["rz_split"] not in ("fixed","free"):
        raise ValueError("rz_split must be fixed or free")
    series = settings["series"]
    if not re.match(r"^[A-Za-z0-9_-]{1,16}\Z",series):
        raise ValueError("Use a short series label with letters, numbers, _ or -")
    mode = settings["rz_split"] if n < 13 else ("free" if n < 15 else "board")
    core = CONTROLS.get(n)
    ref = load(join(HERE,"reference.json"))[core] if core else None
    target = ref["cases"][drive] if ref else None
    studio = studio_rows(n, mode, revision)[drive]
    return dict(studio=studio, revision=revision, experiment=n, drive=drive, mesh=mesh, mode=mode,
                fixed=mode=="fixed", series=series, frequency_hz=500000, temp_C=100,
                ports=E["pairs"](E["DRIVES"][drive]),
                currents=target["currents"] if target else None,
                target=target, R_target_mohm=ref["R_mohm"] if ref else None,
                design="PM%d_%s_%s_%s" % (n,drive,mode,mesh))


def group(spec):
    return "PM%d_%s_%s" % (spec["experiment"],spec["mode"],spec["mesh"])


def verify(spec):
    cfg = dict(drive=spec["drive"], mesh=spec["mesh"], series=spec["series"],
               rz_split=spec["mode"] if spec["experiment"] < 13 else "fixed")
    if config(spec["experiment"],cfg,spec.get("revision")) != spec:
        raise ValueError("Case is inconsistent with this version of the kit")


def project_dir(project):
    return os.path.normcase(os.path.realpath(os.path.abspath(project.GetPath())))


def active(desktop, root, name, design):
    project = desktop.GetActiveProject()
    if (not project or project.GetName() != name or
            project_dir(project) != os.path.normcase(os.path.realpath(root))):
        raise ValueError("Unexpected project. Open the original campaign project in place.")
    d = project.GetActiveDesign()
    if not d or d.GetName().split(";")[-1] != design:
        raise ValueError("Activate Maxwell design " + design)
    return d


def check_weight(d, spec, log):
    """Read the live 3D property only if AEDT exposes it. Never infer it from a file."""
    if spec["experiment"] < 13:
        return None
    try:
        node = d.GetChildObject("Analysis").GetChildObject("Setup1")
        names = [k for k in node.GetPropNames()
                 if re.sub("[^a-z]","",k.lower()) in ("lossadaptivectrl","lossadaptivecontrol")]
        if len(names) != 1:
            raise ValueError("no unique visible property")
        raw = node.GetPropValue(names[0])
        weight = E["number"](raw)
    except Exception as exc:
        log("CHECK LossAdaptiveCtrl requested 0, live value unknown. %s" % exc)
        return None
    log("LossAdaptiveCtrl requested 0, exposed value %.9g" % weight)
    if abs(weight) > 1.e-9:
        log("REVIEW The live weight differs from the builder request.")
    return weight


def build(desktop, root, spec, log):
    name = os.path.basename(root)
    path = join(root, name+".aedt")
    if os.path.exists(path):
        raise ValueError("Expected a fresh project path.")
    save(join(root,"request.json"),spec)
    log("Creating "+path)
    project = desktop.NewProject()
    if not project:
        raise RuntimeError("Could not create a blank project")
    project.SaveAs(path,False)
    if (project.GetName() != name or project_dir(project) != os.path.normcase(os.path.realpath(root))):
        raise ValueError("New project was not saved in the requested folder")
    builder = module(BUILDERS[spec["experiment"]])["build"]
    builder(desktop,project,spec["design"],spec,root,log)
    project.SetActiveDesign(spec["design"])
    d = active(desktop,root,name,spec["design"])
    project.Save()
    check_weight(d,spec,log)
    if int(d.ValidateDesign()) != 1:
        for msg in desktop.GetMessages(name,spec["design"],2) or []:
            log(msg)
        raise RuntimeError("Validation failed. See Message Manager before solving.")
    # Reassert the intended design after a Maxwell Circuit export.
    project.SetActiveDesign(spec["design"])
    project.Save()
    save(join(root,"case.json"),spec)
    log("Validated. Check geometry and excitations. Analyze Setup1, save, then run 16_read_active.py.")
    return path


def optional(value, fmt="%.8g"):
    return "" if value is None else fmt % value


def foil_csv(path, spec, data, check):
    if not data.get("foil_mW"):
        return
    ref = spec["target"] or {}
    head = ("foil,winding,loss_mW,reference_mW,delta_pct,raw_re_A,raw_im_A,"
            "aligned_re_A,aligned_im_A,reference_re_A,reference_im_A,"
            "sample_depth_uW,from_Br_uW,reference_sample_depth_uW,reference_integrated_depth_uW,"
            "studio_mW,studio_vs_maxwell_pct,studio_re_A,studio_im_A")
    lines = [head]
    def get(key, i, source, default=None):
        return source[key][i] if source.get(key) is not None else default
    for i, power in enumerate(data["foil_mW"]):
        row = [power, get("foil_mW",i,ref), get("foil_delta_pct",i,check)]
        for key,source in (("currents",data),("aligned_A",check["phasors"] or {}),
                           ("currents",ref)):
            row += list(get(key,i,source,[None,None]))
        row += [get("depth_uW",i,data),get("Br_depth_uW",i,data),get("sample_depth_uW",i,ref),
                get("depth_uW",i,ref)]
        model = get("foil_mW",i,spec["studio"])
        row += [model, E["delta"](model,power)]
        row += list(get("currents",i,spec["studio"],[None,None]))
        lines.append("L%02d,%s," % (i+1, "P1" if i%2 else "S1") +
                     ",".join(optional(a,"%.12g") for a in row))
    write(path,"\n".join(lines))


def details(spec, data, check):
    out = [spec["design"]+"   Setup1 LastAdaptive   500 kHz   100 C   peak phasors",
           "P1, S1 requests [real, imag] A   "+str(spec["ports"]),
           "Copper loss in mW      Maxwell       RZ target     delta"]
    for key,label in (("total_mW","Total"),("primary_mW","P1"),("secondary_mW","S1"),
                      ("pcb_mW","Board"),("leads_mW","Leads")):
        if data.get(key) is not None:
            out.append("%-18s %12.7f   %12s  %9s" % (label,data[key],
                optional((spec["target"] or {}).get(key),"%.7f"),
                optional(check.get("delta_pct",{}).get(key),"%+.3f%%")))
    out += ["","Studio vs Maxwell     Studio mW       delta     v"+STUDIO_VERSION]
    for key,label in (("total_mW","Total"),("primary_mW","P1"),("secondary_mW","S1"),
                      ("pcb_mW","Board"),("leads_mW","Leads")):
        if data.get(key) is not None and key in spec["studio"]:
            model = spec["studio"][key]
            diff = optional(E["delta"](model,data[key]),"%+.3f%%")
            out.append("%-18s %12.7f   %9s" % (label,model,diff))
    if spec["revision"] == LEGACY_REVISION:
        out.append("Comparing the original 7.28.1 case with current predictions.")
    if spec["experiment"] in (11, 12):
        out += ["", "RZ readback",
                "Foil heat       " + (data.get("foil_source") or "unavailable"),
                "Foil currents   " + (data.get("current_source") or "unavailable")]
        if not data.get("depth_uW"):
            out.append("REVIEW Six-slice depth unavailable. See this read folder's run.log.")
        elif not (data.get("Br_depth_uW") and data.get("Bz_sheet_uW")):
            out.append("REVIEW Jphi slices available. B reconstruction unavailable. See run.log.")
        else:
            out.append("Six-slice Jphi and Br/Bz reconstruction available.")
        if data.get("current_source") == "48 x 6 sampled Jphi quadrature":
            out.append("REVIEW Using sampled currents because section integrals were unavailable.")
    if data.get("depth_uW") and spec["target"]:
        out.append("Depth from six samples in uW      Maxwell       RZ sampled     RZ integrated")
        for i in (0,10,1,5):
            out.append("L%02d                          %12.6f  %12.6f  %12.6f" % (
                i+1,data["depth_uW"][i],spec["target"]["sample_depth_uW"][i],
                spec["target"]["depth_uW"][i]))
    if check["phasors"]:
        ph = check["phasors"]
        out.append("Common phase adjustment %.6f deg. Max drive error %.7g A." %
                   (ph["rotation_deg"],ph["max_drive_error_A"]))
        if ph["max_foil_delta_A"] is not None:
            out.append("Max foil current difference vs RZ target %.7g A." % ph["max_foil_delta_A"])
    if "foil_delta_pct" in check:
        errors = check["foil_delta_pct"]
        i = max(range(11),key=lambda k: abs(errors[k]))
        out.append("Maxwell vs RZ   Largest foil loss difference L%02d  %+.3f%%." % (i+1, errors[i]))
        out.append("Maxwell vs RZ   Foils within 5 percent   %d / 11" % sum(abs(x)<=5 for x in errors))
        if spec["experiment"] in (11, 12):
            errors = [E["delta"](s, m) for s,m in zip(spec["studio"]["foil_mW"],data["foil_mW"])]
            if len(errors) == 11 and None not in errors:
                i = max(range(11),key=lambda k: abs(errors[k]))
                out.append("Studio vs Maxwell   Largest foil loss difference L%02d  %+.3f%%." %
                           (i+1, errors[i]))
                out.append("Studio vs Maxwell   Foils within 5 percent   %d / 11" %
                           sum(abs(x)<=5 for x in errors))
    if spec["fixed"]:
        out.append("Prescribed complex currents. This test bypasses current sharing.")
    if spec["experiment"] == 13:
        out.append("Closed RZ target. 3D box and formulation differ.")
    if spec["experiment"] >= 14:
        out.append("No independent RZ target for this geometry. Studio uses its ER approximation.")
    if spec["experiment"] == 15:
        out.append("Terminal total includes external leads. Board and leads are spatial integrals.")
    if spec["experiment"] >= 13:
        out.append("3D loss weight requested 0, readback  "+(optional(data["loss_weight"]) or "unknown"))
    out += ["REVIEW "+s for s in check["issues"]]
    out.append("Review pass history, build and read logs before using any comparison.")
    return out


def combine(root, spec, current):
    """Use the most recent completed read per drive in the same explicit series."""
    parent = dirname(root)
    latest = {}
    for project in os.listdir(parent):
        path = join(parent,project)
        if not os.path.isfile(join(path,"case.json")):
            continue
        for folder in os.listdir(path):
            filename = join(path,folder,"result.json")
            if not folder.startswith("read_") or not os.path.isfile(filename):
                continue
            record = load(filename)
            case = record["case"]
            if group(case) != group(spec) or case["series"] != spec["series"]:
                continue
            verify(case)
            if record["project"] != project or load(join(path,"case.json")) != case:
                raise ValueError("Inconsistent result provenance in "+path)
            key = case["drive"]
            if key not in latest or record["time"] > latest[key]["time"]:
                latest[key] = record
    latest[spec["drive"]] = current
    rows = ["Most recent reads in series %s, %s" % (spec["series"],group(spec))]
    for key in ORDER:
        if key in latest:
            rec = latest[key]
            rows.append("%-4s %.8g mW   %s/%s" % (key, rec["data"]["total_mW"],
                                                 rec["project"],rec["folder"]))
    missing = [k for k in ORDER if k not in latest]
    invalid = [k for k in ORDER if k in latest and latest[k]["checks"]["issues"]]
    if invalid:
        rows.append("REVIEW drive checks for " + ", ".join(invalid))
    if missing:
        rows.append("Additional drives for a matrix   " + ", ".join(missing))
    if invalid or missing:
        return rows, None
    weights = set(latest[k]["data"].get("loss_weight") for k in ORDER)
    if len(weights) != 1:
        rows.append("REVIEW inconsistent or partially visible 3D adaptive weights")
        return rows, None
    if spec["experiment"]>=13 and None in weights:
        rows.append("Live LossAdaptiveCtrl unavailable. Verify common settings manually.")
    m = E["matrix"](dict((k,latest[k]["data"]["total_mW"]) for k in ORDER), spec["R_target_mohm"])
    # An r1 solution may be acquired alongside r2 solutions. Reduce all
    # Maxwell totals as saved and compare with one consistent Studio version.
    predictions = studio_rows(spec["experiment"],spec["mode"])
    studio = E["matrix"](dict((k,predictions[k]["total_mW"]) for k in ORDER))
    m["studio_version"] = STUDIO_VERSION
    m["studio_R_mohm"] = studio["R_mohm"]
    if spec["fixed"]:
        # Prescribing currents from a separate model can give a complex
        # Hermitian off-diagonal. Do not put a real-only bound on that heat.
        m.pop("matrix_error_range_pct",None)
    if not spec["fixed"] and not m["issues"] and not studio["issues"]:
        m["studio_vs_maxwell_range_pct"] = E["extremes"](studio["R_mohm"],m["R_mohm"])
    m["sources"] = dict((k,latest[k]["project"]+"/"+latest[k]["folder"]) for k in ORDER)
    a,b = m["R_mohm"]
    rows += ["Copper R estimate in mOhm, P1 then S1, common positive circulation",
             "[%.8f  %.8f]" % tuple(a), "[%.8f  %.8f]" % tuple(b),
             "Q residual vs P + 6.25 S   %+.4f%%" % m["Q_error_pct"]]
    rows += ["REVIEW "+s for s in m["issues"]]
    if "matrix_error_range_pct" in m:
        rows.append("Matrix-implied total loss range vs RZ   %+.4f%% to %+.4f%%" %
                    tuple(m["matrix_error_range_pct"]))
    if "studio_vs_maxwell_range_pct" in m:
        rows.append("Matrix-implied Studio vs Maxwell range   %+.4f%% to %+.4f%%" %
                    tuple(m["studio_vs_maxwell_range_pct"]))
    rows.append("Separate meshes. Check convergence. Fixed-mode matrix uses imposed foil currents.")
    return rows, m


def export(d, path, spec, log):
    for method,args in (("ExportConvergence",("Setup1","",join(path,"setup.conv"))),
                        ("ExportMeshStats",("Setup1","",join(path,"mesh.ms"),False))):
        try:
            if getattr(d,method)(*args) is False:
                raise ValueError("rejected")
        except Exception as exc:
            log("Optional "+method+" unavailable. "+str(exc))
    data = module(READERS[spec["experiment"]])["read"](d,path,log,spec)
    data["loss_weight"] = check_weight(d,spec,log)
    check = E["evaluate"](spec,data,spec["target"])
    # Never rewrite the old manifest. Keep measured data and predictions
    # separately so a new read can compare old solves without reanalysis.
    prediction = studio_rows(spec["experiment"],spec["mode"])[spec["drive"]]
    comparison = dict(spec,studio=prediction)
    foil_csv(join(path,"foils.csv"),comparison,data,check)
    root = dirname(path)
    record = dict(case=spec, studio_version=STUDIO_VERSION, studio=prediction,
                  data=data, checks=check, time=time.time(),
                  project=os.path.basename(root),folder=os.path.basename(path))
    lines = details(comparison,data,check)
    write(join(path,"summary.txt"),"\n".join(lines))
    try:
        rows,matrix = combine(root,spec,record)
        if matrix:
            save(join(path,"matrix.json"),matrix)
        lines += [""]+rows
    except Exception as exc:
        log("REVIEW matrix assembly failed. "+str(exc))
        lines.append("REVIEW matrix unavailable. Check the read log.")
    write(join(path,"summary.txt"),"\n".join(lines))
    save(join(path,"result.json"),record)
    return join(path,"summary.txt"), any(line.startswith("REVIEW ") for line in lines)


def run(desktop, action):
    # AEDT may reuse the IronPython interpreter across multiple extracted kits.
    old = sys.path[:]
    cached = dict((k,v) for k,v in list(sys.modules.items())
                  if k=="rings_lib" or k.startswith("rings_lib."))
    root = None
    def log(msg):
        if root:
            write(join(root,"run.log"),msg,"a")
    def notify(level, msg):
        try:
            desktop.AddMessage("", "", level, "PM_FWX_01   "+msg)
        except Exception:
            pass
    try:
        sys.path.insert(0,HERE)
        for key in cached:
            sys.modules.pop(key,None)
        if action in BUILDERS:
            spec = config(action,load(join(HERE,"settings.json")))
            folder = join(HERE,"runs","series_"+spec["series"],group(spec))
            if not os.path.isdir(folder):
                os.makedirs(folder)
            name = "PM%d_%s_%s" % (action,spec["drive"],uuid.uuid4().hex[:8])
            root = join(folder,name)
            os.mkdir(root)
            log(REVISION+"   "+spec["design"])
            output = build(desktop,root,spec,log)
            notify(0,"Build complete. No solve started. "+output)
        elif action in ("read","probe"):
            p = desktop.GetActiveProject()
            if not p or not os.path.isfile(join(p.GetPath(),"case.json")):
                raise ValueError("Open a validated 11-15 project beside its original case.json")
            project = os.path.abspath(p.GetPath())
            spec = load(join(project,"case.json"))
            verify(spec)
            if (os.path.basename(dirname(project)) != group(spec)
                    or os.path.basename(dirname(dirname(project))) != "series_"+spec["series"]):
                raise ValueError("Keep the original series folder structure.")
            d = active(desktop,project,os.path.basename(project),spec["design"])
            if action == "probe" and spec["experiment"] not in (13,14):
                raise ValueError("17 is for the 3D ring designs in 13 and 14 only")
            root = tempfile.mkdtemp(prefix=action+"_",dir=project)
            log(REVISION+"   "+spec["design"])
            review = False
            if action=="read":
                output, review = export(d,root,spec,log)
            else:
                output = module("rings_read")["run_probes"](desktop,root,log,spec)
            if review:
                notify(1,"Read finished with items to review. See run.log beside "+output)
            else:
                notify(0,"Read complete. "+output)
        else:
            raise ValueError("Unknown campaign action")
        log("Output "+output)
        return output
    except Exception as exc:
        log(traceback.format_exc())
        notify(2,u"%s  %s" % (exc,join(root,"run.log") if root else ""))
        raise
    finally:
        sys.path[:] = old
        for key in list(sys.modules):
            if key=="rings_lib" or key.startswith("rings_lib."):
                sys.modules.pop(key,None)
        sys.modules.update(cached)
