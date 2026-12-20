# -*- coding: utf-8 -*-
"""One drive of the extreme validation campaign. IronPython 2.7 and Python 3.

All port currents use peak A and the same circulation as Studio. Matrix
entries include the pins. A PASS concerns this drive and its tested metrics.
"""
from __future__ import division
import math


def _number(x):
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    if isinstance(x, bool) or math.isnan(v) or math.isinf(v):
        return None
    return v


def _size(x, n):
    return isinstance(x, (list, tuple)) and len(x) == n


def _vector(values, n):
    if not _size(values, n):
        return [None]*n
    return [_number(v) for v in values]


def _phasors(values, n):
    if not _size(values, n):
        return None
    pairs = [_vector(v, 2) for v in values]
    if any(None in pair for pair in pairs):
        return None
    return [complex(*pair) for pair in pairs]


def _sum(seq):
    return None if None in seq else sum(seq)


def _fmt(v, pattern="%.8g", missing="--"):
    return missing if v is None else pattern % v


def _history(raw, passes, total, issues):
    """Use the final two SolidLoss steps. Energy convergence can differ."""
    history = [_vector(row, 2) for row in raw] if isinstance(raw, (tuple, list)) else []
    if (len(history) < 3 or any(None in row or row[1] <= 0. for row in history)
            or sorted(row[0] for row in history) != list(range(1, len(history)+1))):
        issues.append("Missing, incomplete or invalid SolidLoss pass history.")
        return []
    if len(history) != passes:
        issues.append("Expected %d passes, found %d." % (passes, len(history)))
    a, b, c = [row[1] for row in sorted(history)[-3:]]
    if total is not None and abs(c-total) > .0001*abs(total):
        issues.append("Last pass differs from LastAdaptive by over 0.01%.")
    steps = [100.*(b-a)/a, 100.*(c-b)/b]
    if max(map(abs, steps)) > .5+1.e-10:
        issues.append("SolidLoss changed by over 0.5% in a final step.")
    return steps


def _matrix(raw, n, label, issues):
    """Test reciprocity and nonnegative energy in diagonal-scaled units."""
    if _size(raw, n):
        matrix = [_vector(row, n) for row in raw]
        if not any(None in row for row in matrix):
            if any(matrix[i][i] <= 0 for i in range(n)):
                issues.append(label+" has a nonpositive diagonal.")
                return matrix
            scales = [math.sqrt(matrix[i][i]) for i in range(n)]
            a = [[v/scales[i]/scales[j] for j, v in enumerate(row)]
                 for i, row in enumerate(matrix)]
            if any(abs(a[i][j]-a[j][i]) > .001 for i in range(n) for j in range(i)):
                issues.append(label+" fails reciprocity at 0.1% of the geometric mean of the self terms.")
            # Cholesky on the symmetric part. Tolerate a zero eigenvalue
            # caused by ideal coupling or roundoff in a printed matrix.
            lower = [[0.]*n for _ in range(n)]
            for i in range(n):
                for j in range(i+1):
                    p = .5*(a[i][j]+a[j][i])-sum(lower[i][k]*lower[j][k] for k in range(j))
                    if i == j:
                        if p + 1.e-9 <= 0.:
                            issues.append(label+" fails passivity.")
                            return matrix
                        lower[i][j] = math.sqrt(p+1.e-9)
                    else:
                        lower[i][j] = p/lower[j][j]
            return matrix
    issues.append(label+" missing or invalid.")
    return [[None]*n for _ in range(n)]


def _form(matrix, amps):
    """Real part of I^H M I with no RMS scaling."""
    if amps is None or matrix[0][0] is None:
        return None
    return sum((a.conjugate()*b).real*matrix[i][j]
               for i, a in enumerate(amps) for j, b in enumerate(amps))


def _check(source, label, names, amps, issues):
    """Check each spatial partition independently of the error target."""
    n = len(names)
    heat = {}
    total = _number(source.get("total_mW"))
    if total is None or total <= 0.:
        issues.append(label+" terminal loss missing or nonpositive.")
    heat["total_mW"] = total
    for key in ("whole_mW", "pcb_mW", "leads_mW"):
        vec = _vector(source.get(key), n)
        if any(v is None or v < 0. for v in vec):
            issues.append(label+" "+key+" has missing, invalid or negative loss.")
        heat[key] = vec
    for key in ("R_mohm", "L_uH"):
        heat[key] = _matrix(source.get(key), n, label+" "+key, issues)
    form = _form(heat["R_mohm"], amps)
    heat["matrix_mW"] = .5*form if form is not None else None

    def closure(v, ref, text):
        if v is not None and ref is not None and abs(v-ref) > max(.02*abs(ref), 1.e-12):
            issues.append(label+" "+text+" differs by over 2%.")

    closure(heat["matrix_mW"], total, "matrix power vs terminal loss")
    closure(_sum(heat["whole_mW"]), total, "winding sum vs terminal loss")
    closure(_sum(heat["pcb_mW"]+heat["leads_mW"]), total, "PCB plus leads vs terminal loss")
    for i, name in enumerate(names):
        closure(_sum([heat["pcb_mW"][i], heat["leads_mW"][i]]),
                heat["whole_mW"][i], name+" PCB plus leads vs winding")
    return heat


def score(spec, data):
    """Return a JSON-ready report and CSV rows. No I/O or AEDT dependency."""
    names = spec["names"]
    n = len(names)
    target = _phasors(spec["ports"], n)
    if not target or not any(target) or len(set(names)) != n:
        raise ValueError("Expected distinct names and a nonzero peak current vector.")
    active = next(i for i, a in enumerate(target) if a)
    issues = list(data.get("flags") or [])
    measured = _phasors(data.get("ports"), n)
    rotation_deg = peak_error = None
    if measured is None:
        issues.append("Measured port currents unavailable or invalid.")
    else:
        dot = sum(a.conjugate()*b for a, b in zip(measured, target))
        rotation = dot/abs(dot) if dot else 1.+0j
        rotation_deg = math.degrees(math.atan2(rotation.imag, rotation.real))
        measured = [a*rotation for a in measured]
        errors = [abs(a-b) for a, b in zip(measured, target)]
        peak_error = max(errors)
        idle_limit = min(.02, .02*max(map(abs, target)))
        for name, error, value in zip(names, errors, target):
            if error > (.02*abs(value) if value else idle_limit):
                issues.append(name+" port magnitude, phase or polarity mismatch.")
    ref = _check(data, "Maxwell", names, measured, issues)
    model = _check(spec["studio"], "Studio", names, target, issues)
    steps = _history(data.get("history_mW"), spec["passes"], ref["total_mW"], issues)
    drift = max(map(abs, steps)) if steps else None

    rows = [["metric", "unit", "maxwell", "studio", "studio_minus_maxwell",
             "error_pct", "role", "result"]]
    lines = ["%-17s %-5s %13s %13s %10s  %s" %
             ("Metric", "Unit", "Maxwell", "Studio", "Error %", "Check")]
    missed, errors_pct = [], []
    floor = max(1.e-12, 1.e-6*abs(ref["total_mW"] or 0.))

    def compare(metric, unit, a, b, tiny, gate=True, show=True):
        difference = pct = None
        result = "N/A"
        if a is not None and b is not None:
            difference = b-a
            if abs(a) <= tiny:
                fail = abs(difference) > tiny
                result = "ABS"
            else:
                pct = 100.*difference/abs(a)
                fail = abs(pct) > 5.+1.e-10
                result = "OK"
                if gate:
                    errors_pct.append(abs(pct))
            if gate and fail:
                missed.append(metric)
                result = "MISS"
            if not gate:
                result = "DIAG"
        rows.append([metric, unit]+[_fmt(x, "%.12g", "") for x in (a, b, difference, pct)]
                    + ["target" if gate else "diagnostic", result])
        if show or result == "MISS":
            lines.append("%-17s %-5s %13s %13s %10s  %s" %
                         (metric, unit, _fmt(a), _fmt(b), _fmt(pct, "%+.3f"), result))

    compare("Terminal", "mW", ref["total_mW"], model["total_mW"], floor)
    for i, name in enumerate(names):
        compare(name, "mW", ref["whole_mW"][i], model["whole_mW"][i], floor)
    for key, title in (("pcb_mW", "PCB"), ("leads_mW", "Leads")):
        compare(title, "mW", _sum(ref[key]), _sum(model[key]), floor, key == "pcb_mW")
        if n > 1:
            for i, name in enumerate(names):
                compare(title+" "+name, "mW", ref[key][i], model[key][i], floor, False)
    for key, unit in (("R_mohm", "mohm"), ("L_uH", "uH")):
        a, b = ref[key], model[key]
        for i, rname in enumerate(names):
            for j, cname in enumerate(names):
                scale = math.sqrt(abs((a[i][i] or 0.)*(a[j][j] or 0.)))
                compare(key[0]+" "+rname+" "+cname, unit, a[i][j], b[i][j],
                        max(1.e-12, 1.e-6*scale), show=(i <= j))
        if n > 1:
            def projected(m):
                value = _form(m, target)
                return None if value is None else value/abs(target[active])**2
            compare(key[0]+" drive/"+names[active], unit,
                    projected(a), projected(b), max(1.e-12, 1.e-6*abs(a[active][active] or 0.)), False)

    status = "REVIEW" if issues else ("MISS" if missed else "PASS")
    worst = max(errors_pct) if errors_pct else None
    title = ["%s   Target 5%%   Largest relative target error %s%%" % (status, _fmt(worst, "%.3f")),
             "Errors use 100*(Studio-Maxwell)/abs(Maxwell). DIAG rows are informational.",
             "Terminal and winding losses include the external leads."]
    if n > 1:
        title.append("Drive projections use I^H M I divided by |I(%s)|^2." % names[active])
    if any(row[-1] == "ABS" or (row[4] and not row[5]) for row in rows[1:]):
        title.append("Near zero, use the absolute difference in CSV. The tolerance is 1 ppm of scale.")
    checks = ["", "Peak current in A   Common rotation %s deg   Max residual %s A" %
              (_fmt(rotation_deg), _fmt(peak_error))]
    for i, name in enumerate(names):
        actual = "--" if measured is None else "%.8g%+.8gj" % (measured[i].real, measured[i].imag)
        checks.append("%s   Requested %.8g%+.8gj   Aligned %s" %
                      (name, target[i].real, target[i].imag, actual))
    checks += ["Peak-drive matrix heat (mW)   Maxwell %s   Studio %s" %
               (_fmt(ref["matrix_mW"]), _fmt(model["matrix_mW"])),
               "Requested %d passes. Last two SolidLoss changes (%%)   %s" %
               (spec["passes"], "  ".join("%+.4f" % x for x in steps) or "--")]
    if data.get("loss_weight") is None:
        checks.append("Verify LossAdaptiveCtrl manually. Live readback unavailable.")
    checks += [u"REVIEW   %s" % issue for issue in issues]
    return dict(status=status, summary=u"\n".join(title+[""]+lines+checks), rows=rows,
                issues=issues, missed=missed, max_error_pct=worst,
                rotation_deg=rotation_deg, max_drive_error_A=peak_error,
                aligned_A=[[v.real, v.imag] for v in measured] if measured else None,
                pass_drift_pct=drift, pass_changes_pct=steps,
                matrix_mW=ref["matrix_mW"], studio_matrix_mW=model["matrix_mW"])
