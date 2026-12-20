# -*- coding: utf-8 -*-
"""Read-only summaries of saved Maxwell measurements. Embedded IronPython 2.7."""
from __future__ import division
import math


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def _at(seq, index):
    if seq is not None and index < len(seq):
        return seq[index]


def _pct(x, ref):
    if x is not None and ref:
        return _num(100.*(x/ref-1.))


def _minus(x, ref):
    if x is not None and ref is not None:
        return x-ref


def _cell(x, fmt="%.5f"):
    return "-" if x is None else fmt % x


def _notes(values):
    if isinstance(values, (list, tuple)):
        return u" | ".join(u"%s" % v for v in values)
    return values or ""


def _screen(delta, quality):
    if quality != "READ" or delta is None:
        return ""
    return "PASS" if abs(delta) <= 5.+1.e-10 else "OUTSIDE"


def _powers(values):
    result = [_num(_at(values, k)) for k in range(8)]
    # No extrapolation or implicit zero for an unavailable foil.
    for group in (result[:4], result[4:8], result[:8]):
        result.append(sum(group) if None not in group else None)
    return result


def _phasor(samples, k):
    p = _at(samples, k)
    if p is not None and len(p) == 2:
        a, b = _num(p[0]), _num(p[1])
        if a is not None and b is not None:
            return complex(a, b)


def _parts(z):
    return [z.real, z.imag, abs(z)] if z is not None else [None]*3


def _gap(a, b):
    if a is not None and b is not None:
        return abs(a-b)


def _matrix(data, field, i, j):
    return _num(_at(_at(data.get(field), i), j))


def _entries(ports):
    for field, prefix, unit in (("R_mohm", "R", "mOhm"), ("L_uH", "L", "uH")):
        for i in range(2):
            for j in range(2):
                yield prefix + str(i+1) + str(j+1), unit, _matrix(ports, field, i, j)
    yield "Lopp", "nH", _num(ports.get("Lopp_nH"))


def _heads():
    key = ["profile", "job", "case", "drive", "quality"]
    comp = ["Maxwell_vs_Elmer_pct", "Maxwell_vs_Studio_pct", "Elmer_screen_5pct", "Studio_screen_5pct"]
    currents = ["foil", "center_mm"]
    for name in ("command", "raw_cut", "aligned_cut", "equal_V_from_this_matrix", "Elmer", "Studio"):
        currents.extend([name+"_re_A", name+"_im_A", name+"_peak_A"])
    currents.extend(["abs_cut_minus_command_A", "abs_cut_minus_equal_V_A", "abs_cut_minus_Elmer_A",
                     "abs_cut_minus_Studio_A", "cut_peak_vs_Elmer_pct", "cut_peak_vs_Studio_pct"])
    heads = {
        "losses": ["region", "Maxwell_mW", "Elmer_mW", "Studio_mW", "Maxwell_minus_Elmer_mW",
                   "Maxwell_minus_Studio_mW"] + comp + ["source"],
        "currents": currents,
        "regions": ["foil", "native_mW", "whole_mW", "north_mW", "south_mW", "covered_mW",
                    "exposed_mW", "exposed_pct", "Elmer_exposed_pct", "exposed_minus_Elmer_pp",
                    "closure_pct", "asymmetry_pct", "whole_vs_native_pct", "flags"],
        "raw_matrix": ["row_foil", "column_foil", "R_mOhm", "L_uH"],
        "matrices": ["entry", "unit", "Maxwell", "Elmer", "Studio"] + comp,
        "convergence": ["pass", "total_mW", "change_from_previous_pass_pct"],
        "quality": ["project", "usable", "needs_replay", "passes_requested", "passes_read", "native_total_mW",
                    "sum_foils_mW", "drift_pct", "max_error_A", "closure_pct", "balance_pct",
                    "weight_before", "weight_after", "seed_face_count", "loop_condition",
                    "raw_R_reciprocity_pct", "raw_L_reciprocity_pct", "R_reciprocity_pct", "L_reciprocity_pct",
                    "max_delta_A", "max_voltage_mismatch_V", "max_kcl_error_A", "expected_mW", "reduced_OPP_mW",
                    "issues", "region_flags"],
        "mesh_changes": ["base_job", "base_quality", "metric", "unit", "base", "refined",
                         "refined_vs_base_pct", "max_command_change_A", "interpretation"]}
    return dict((name+".csv", [key+fields]) for name, fields in heads.items())


def _compare(x, elmer, studio, q):
    a, b = _pct(x, elmer), _pct(x, studio)
    return [a, b, _screen(a, q), _screen(b, q)]


def _metrics(rec):
    s = rec.get("spec") or {}
    p = _powers((rec.get("data") or {}).get("foil_mW"))
    for k, label in enumerate(list(s.get("labels", []))+["P1", "S1", "Total"]):
        yield label, "mW", p[k]
    for item in _entries((rec.get("qa") or {}).get("ports") or {}):
        yield item


def _mesh(out, key, rec, base):
    code, mode = key[2:4]
    jobs = [code+"_FIX"] if mode == "FIX" else [code+"_FREE2", code+"_FREE"]
    job = next((n for n in jobs if n in base and base[n]["qa"].get("status") == "READ"), None)
    if job is None:
        return
    b = base[job]
    s, t = rec["spec"], b["spec"]
    if s["labels"] != t["labels"] or t["drive"] != mode:
        return
    changes = [_gap(_phasor(s.get("currents"), i), _phasor(t.get("currents"), i)) for i in range(8)]
    shift = max(changes) if None not in changes else None
    note = "current commands unknown" if shift is None else (
        "mesh and branch currents differ" if shift > 1.e-9 else "same current commands")
    old = dict(((k, unit), val) for k, unit, val in _metrics(b))
    for k, unit, val in _metrics(rec):
        out.append(key+[job, "READ", k, unit, old.get((k, unit)), val, _pct(val, old.get((k, unit))), shift, note])


def tables(profile, rows, records, reference, state, base_records=None):
    """Return Unicode overview and CSV tables, including partial and superseded reads."""
    out = _heads()
    queue = [r["job"] for r in rows]
    queue.extend(sorted(set(records)-set(queue)))
    by_job = dict((r["job"], r) for r in rows)
    overview = [u"ER23 closed rings    %s    %s" % (profile, state),
                u"500 kHz    100 C    +1 A primary    -2 A secondary    peak",
                u"FIX holds all eight currents. FREE replays the split from Maxwell Matrix1.",
                u"FREE2, if present, is a second replay. Each row retains its own quality.",
                u"READ means extraction checks passed. REVIEW remains ungraded.",
                u"Signed error (%) = 100 x (Maxwell / reference - 1). A dash means unavailable.",
                u"Both errors and the exposed share in this first table refer to the last foil.",
                u"", u"Job          Quality     Total mW    Last foil    mW        Elmer %    Studio %    Exposed %"]
    checks = [u"Job          Within 5% of Elmer / Studio      R12 mOhm   Elmer %    Studio %    Last foil A peak",
              u"             (individual foil losses)"]
    notes = []
    for job in queue:
        rec = records.get(job)
        row = by_job.get(job, {})
        if not rec:
            overview.append(u"%-12s %-11s %s" % (job, row.get("status", "PENDING"),
                                                 row.get("action") or ""))
            if row.get("detail"):
                notes.append(u"%s  %s" % (job, row["detail"]))
            continue
        s, d, qa = rec["spec"], rec.get("data") or {}, rec.get("qa") or {}
        code, mode, labels = s["case"], s["drive"], list(s["labels"])
        if len(labels) != 8 or len(set(labels)) != 8:
            raise ValueError("Expected eight distinct occupied foils for " + job)
        q = qa.get("status") or "REVIEW"
        if row.get("status") in ("REVIEW", "ERROR"):
            q = row["status"]
        key = [profile, job, code, mode, q]
        ref = reference.get(code) or {}
        if ref.get("labels") and list(ref["labels"]) != labels:
            raise ValueError("Reference order differs from the model for " + job)
        drive = ref.get(mode) or {}
        ports, split = qa.get("ports") or {}, qa.get("split") or {}
        watts = _powers(d.get("foil_mW"))
        elmer, studio = _powers(drive.get("foil_mW")), _powers(drive.get("studio_mW"))
        flags = []
        for i, name in enumerate(labels + ["P1", "S1", "Total"]):
            x, a, b = watts[i], elmer[i], studio[i]
            source = _at(d.get("heat_source"), i) if i < 8 else "sum of foils"
            out["losses.csv"].append(key + [name, x, a, b, _minus(x, a), _minus(x, b)] +
                                     _compare(x, a, b, q) + [source])
            if i >= 8:
                continue
            line = key + [name, _at(s.get("centers_mm"), i)]
            values = [_phasor(v, i) for v in (s.get("currents"), d.get("currents"), qa.get("aligned_A"),
                      ports.get("OPP"), drive.get("currents"), drive.get("studio_currents"))]
            for v in values:
                line.extend(_parts(v))
            current = values[2]
            line.extend([_gap(current, values[j]) for j in (0, 3, 4, 5)])
            line.extend([_pct(_parts(current)[2], _parts(values[j])[2]) for j in (4, 5)])
            out["currents.csv"].append(line)
            r = _at(d.get("regions"), i) or {}
            notes_i = _notes(r.get("flags"))
            if notes_i:
                flags.append(name+" "+notes_i)
            fields = [_num(r.get(t)) for t in ("whole_mW", "north_mW", "south_mW", "covered_mW",
                                                 "exposed_mW", "exposed_pct")]
            ar = _num(_at(drive.get("exposed_pct"), i))
            out["regions.csv"].append(key+[name, x]+fields+[ar, _minus(fields[-1], ar),
                r.get("closure_pct"), r.get("asymmetry_pct"), _pct(fields[0], x), notes_i])
            for j, other in enumerate(labels):
                out["raw_matrix.csv"].append(key + [name, other, _matrix(d,"R_mohm",i,j), _matrix(d,"L_uH",i,j)])
        for entry, unit, val in _entries(ports):
            pair = (ref.get("matrix") or {}).get(entry)
            a, b = _num(_at(pair, 0)), _num(_at(pair, 1))
            out["matrices.csv"].append(key+[entry, unit, val, a, b]+_compare(val, a, b, q))
        history = d.get("history_mW") or []
        previous = None
        for n, v in history:
            x = _num(v)
            out["convergence.csv"].append(key+[n, x, _pct(x, previous)])
            previous = x
        seeds = d.get("seed_faces")
        out["quality.csv"].append(key+[rec.get("project"), qa.get("usable"), qa.get("needs_replay"),
            s.get("passes"), len(history), d.get("total_mW"), watts[10], qa.get("drift_pct"),
            qa.get("max_error_A"), qa.get("closure_pct"), qa.get("balance_pct"), d.get("weight_before"),
            d.get("loss_weight"), len(seeds) if seeds is not None else None] +
            [ports.get(k) for k in ("loop_condition","raw_R_reciprocity_pct","raw_L_reciprocity_pct",
                                   "R_reciprocity_pct","L_reciprocity_pct")] +
            [split.get(k) for k in ("max_delta_A","max_voltage_mismatch_V","max_kcl_error_A",
                                    "expected_mW","reduced_OPP_mW")] + [_notes(qa.get("issues")), _notes(flags)])
        if profile == "refined" and base_records:
            _mesh(out["mesh_changes.csv"], key, rec, base_records)
        last = _at(d.get("regions"), 7) or {}
        overview.append(u"%-12s %-11s %-11s %-12s %-9s %-10s %-11s %s" % (
            job, q, _cell(watts[10]), labels[7], _cell(watts[7]),
            _cell(_pct(watts[7], elmer[7]), "%+.2f"), _cell(_pct(watts[7], studio[7]), "%+.2f"),
            _cell(_num(last.get("exposed_pct")), "%.2f")))
        def score(target):
            deltas = [_pct(x, y) for x, y in zip(watts[:8], target[:8])]
            if q != "READ" or None in deltas:
                return "-"
            return "%d/8" % sum(_screen(v, q) == "PASS" for v in deltas)
        r12 = _matrix(ports, "R_mohm", 0, 1)
        pair = (ref.get("matrix") or {}).get("R12")
        checks.append(u"%-12s %-9s %-21s %-10s %-10s %-11s %s" % (
            job, score(elmer), score(studio), _cell(r12),
            _cell(_pct(r12, _num(_at(pair, 0))), "%+.2f"),
            _cell(_pct(r12, _num(_at(pair, 1))), "%+.2f"),
            _cell(_parts(_phasor(qa.get("aligned_A"), 7))[2])))
        if qa.get("issues"):
            notes.append(u"%s  %s" % (job, _notes(qa["issues"])))
        if flags:
            notes.append(u"%s  Check regional measurements in regions.csv." % job)
        if qa.get("needs_replay"):
            notes.append(u"%s  Sharing changed. Check %s_FREE2 for the corrected replay." % (job, code))
    if records:
        overview.extend([u""] + checks)
    overview.extend([u"", u"Compare X01 L08 and X02 L11 in FIX first, then check the branch currents in FREE.",
                     u"X02 L08 can dominate the absolute loss change. Compare mW as well as percentages.",
                     u"Total mW is the sum of eight measured foils. quality.csv lists independent SolidLoss.",
                     u"matrices.csv reduces the full 8 by 8 Matrix1 using ideal parallel pairs and series links.",
                     u"regions.csv compares the share at |y| > 6.25 mm in percentage points."])
    if profile == "refined":
        overview.append(u"Check mesh_changes.csv against accepted base records. FREE can also change the current split.")
    if notes:
        overview += [u"", u"Checks"]+notes
    if state == "RUNNING":
        action = u"Leave AEDT running and wait for completion."
    elif state in ("STOPPED", "PAUSED"):
        action = u"Check status.csv and the log. Remove STOP.txt before resuming this profile."
    else:
        action = u"Check status.csv and quality.csv before interpreting any comparisons."
    overview.extend([u"", action, u"Return reports.zip from this output folder for review."])
    return u"\n".join(overview)+u"\n", out
