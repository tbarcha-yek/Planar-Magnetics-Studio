# -*- coding: utf-8 -*-
"""QA for measured fields, source phasors and the equal-voltage replay."""
from __future__ import division
import math
import os
import runpy
S = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)),"sharing.py"))


def phasors(values):
    if len(values)!=8 or any(v is None or len(v)!=2 for v in values):
        raise ValueError("Expected eight complete phasors")
    z = [complex(*v) for v in values]
    if not all(abs(v)<1.e5 for v in z):
        raise ValueError("Invalid current")
    return z


def check_spec(spec):
    k = spec["case"]
    if k not in ("X01","X02") or spec["drive"] not in ("FIX","FREE"):
        raise ValueError("Unexpected case or excitation")
    layers = [1,2,3,4]+([5,6,7,8] if k=="X01" else [8,9,10,11])
    if (spec["layers"]!=layers or spec["labels"]!=["L%02d"%j for j in layers] or
            len(spec["centers_mm"])!=8 or any(abs(z-((layers[-1]+1)*.5-i)*.197)>1.e-8
                                            for i,z in zip(layers,spec["centers_mm"]))):
        raise ValueError("Check layer placement")
    amps = phasors(spec["currents"])
    if max([abs(z-1) for z in amps[:4]]+[abs(amps[j]+amps[j+2]+2) for j in (4,5)])>1.e-8:
        raise ValueError("Expected +1 A on each primary and -2 A summed within each secondary pair")
    if spec["f_hz"]!=500000 or spec["temp_C"]!=100 or spec["passes"]!=12:
        raise ValueError("Unexpected operating point or pass count")


def assess(spec, data):
    check_spec(spec)
    problems = list(data["flags"])
    qa = dict(issues=problems, aligned_A=None, drift_pct=None, max_error_A=None,
              closure_pct=None, balance_pct=None, ports=None, split=None)
    for weight in ("weight_before","loss_weight"):
        if data.get(weight) is not None and abs(data[weight])>1.e-8:
            problems.append("Unexpected loss control at "+weight)
    if spec["profile"]=="refined" and len(set(data.get("seed_faces") or []))!=16:
        problems.append("Check depth-mesh assignments")
    total, foil = data.get("total_mW"), data.get("foil_mW") or []
    if total is None or not 0.<total<float("inf"):
        problems.append("No independent native total")
    elif len(foil)!=8 or any(v is None or not 0.<v<float("inf") for v in foil):
        problems.append("Incomplete foil heat")
    else:
        qa["closure_pct"] = 100.*(sum(foil)/total-1.)
        if abs(qa["closure_pct"])>.1:
            problems.append("Foil sum differs from total by over 0.1%")
    try:
        measured = phasors(data["currents"])
        target = phasors(spec["currents"])
        dot = sum(x.conjugate()*y for x,y in zip(measured,target))
        rot = dot/abs(dot) if dot else 1.+0j
        qa["aligned_A"] = [[v.real,v.imag] for v in (x*rot for x in measured)]
        qa["max_error_A"] = max(abs(x*rot-y) for x,y in zip(measured,target))
        if qa["max_error_A"]>.020:
            problems.append("Signed cut current error exceeds 20 mA after common phase alignment")
    except Exception as exc:
        problems.append(u"Cut current check failed. %s"%exc)
    h = data.get("history_mW") or []
    if ([v[0] for v in h]!=list(range(1,spec["passes"]+1)) or any(not 0.<v[1]<float("inf") for v in h)):
        problems.append("Expected full adaptive pass history")
    else:
        qa["drift_pct"] = max(abs(100.*(h[j][1]/h[j-1][1]-1)) for j in (-1,-2))
        if qa["drift_pct"]>.5:
            problems.append("Total loss drift exceeds 0.5%")
        if total and abs(h[-1][1]/total-1)>.0001:
            problems.append("Final pass and native total differ by over 0.01%")
    try:
        r,l = data["R_mohm"],data["L_uH"]
        qa["ports"] = S["reduce_ports"](r,l)
        ck = qa["split"] = S["check_drive"](r,l,spec["currents"])
        if total and total>0.:
            qa["balance_pct"] = 100.*(ck["expected_mW"]/total-1.)
            if abs(qa["balance_pct"])>1.:
                problems.append("Matrix input power differs from measured loss by over 1%")
    except Exception as exc:
        problems.append(u"Matrix unavailable or failed physical checks. %s"%exc)
    qa["usable"] = not problems
    qa["needs_replay"] = False
    if qa["usable"] and spec["drive"]=="FREE":
        ck = qa["split"]
        if ck["max_delta_A"]>.005 or ck["max_voltage_mismatch_V"]>.0001:
            problems.append("Replay differs from its own equal-voltage solution by >5 mA or >100 uV")
            qa["needs_replay"] = spec["job"].endswith("_FREE")
            qa["usable"] = False
    regions = data.get("regions") or []
    if len(regions)!=8:
        problems.append("Regional measurements incomplete")
    for r in regions:
        problems.extend(r["flags"])
        if not r["flags"] and any(r.get(k) is None for k in
                ("exposed_pct","whole_mW","north_mW","south_mW","covered_mW")):
            problems.append("Missing regional integral")
    qa["status"] = "REVIEW" if problems else "READ"
    return qa
