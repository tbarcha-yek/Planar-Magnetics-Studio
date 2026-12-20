# -*- coding: utf-8 -*-
"""Independent terminal R from peak-current drive losses. AEDT IronPython 2.7."""
from __future__ import division
import math


def _number(value):
    if isinstance(value, bool):
        raise ValueError("Invalid numeric input")
    x = float(value)
    if math.isnan(x) or math.isinf(x):
        raise ValueError("Nonfinite input")
    return x


def _plan(names, turns):
    """Generate the planned vectors independently of the saved prediction."""
    n = len(names)
    if len(turns) != n or any(t <= 0 or int(t) != t for t in turns):
        raise ValueError("Invalid turns")
    if names == ("P1",):
        return ["P"], {}, {"P": [.1]}
    if names == ("P1", "S1"):
        labels = ["P", "S"]
        ratio = turns[0]/turns[1]
        vectors = {"Q": [1., 1j*ratio], "AID": [1., ratio]}
    elif names == ("P1", "P2", "S1", "S2") and turns == (2, 2, 1, 1):
        labels = list(names)
        vectors = {"MIX": [1., 1j, -2., -2j], "LOAD": [1., 1., -2., -2.]}
    else:
        raise ValueError("Unexpected winding order or turns")
    pairs = {}
    for i, label in enumerate(labels):
        v = vectors[label] = [0.]*n
        v[i] = 1.
        for j in range(i+1, n):
            key = "OPP" if n == 2 else "D%d%d" % (i+1, j+1)
            pairs[key] = (i, j)
            opposing = vectors[key] = list(v)
            opposing[j] = -turns[i]/turns[j]
    return labels, pairs, vectors


def _positive(r):
    """Positive-definite check on the symmetric fit, including mixed modes."""
    lower = [[0.]*len(r) for row in r]
    for i, row in enumerate(r):
        for j in range(i+1):
            x = row[j]-sum(lower[i][k]*lower[j][k] for k in range(j))
            if i == j:
                if x <= 1.e-10*row[i]:
                    return False
                lower[i][j] = math.sqrt(x)
            else:
                lower[i][j] = x/lower[j][j]
    return True


def _table(r, n):
    if len(r) != n or any(len(row) != n for row in r):
        raise ValueError("Wrong matrix dimensions")
    return [[_number(x) for x in row] for row in r]


def _check(rows):
    head = rows[0]["spec"]
    names, turns = tuple(head["names"]), tuple(head["turns"])
    n = len(names)
    labels, pairs, vectors = _plan(names, turns)
    model = _table(head["studio"]["R_mohm"], n)
    heat, native, weights = {}, {}, set()
    for record in rows:
        spec, data = record["spec"], record["data"]
        if (any(spec.get(k) != head.get(k) for k in ("case", "series", "passes", "f_hz"))
                or tuple(spec["names"]) != names or tuple(spec["turns"]) != turns
                or _table(spec["studio"]["R_mohm"], n) != model):
            raise ValueError("Inconsistent case, series, mesh or prediction")
        key = spec["drive"]
        if key not in vectors or key in heat:
            raise ValueError("Unknown or duplicate drive")
        ports = spec["ports"]
        if len(ports) != n or any(len(p) != 2 or abs(complex(_number(p[0]), _number(p[1]))-v)
                                  > 1.e-9*max(1., abs(v)) for p, v in zip(ports, vectors[key])):
            raise ValueError("Unexpected " + key + " drive vector")
        heat[key] = _number(data["total_mW"])
        if heat[key] <= 0.:
            raise ValueError("Expected positive terminal loss")
        if data.get("R_mohm") is not None:
            native[key] = _table(data["R_mohm"], n)
        weights.add(data.get("loss_weight"))
    if len(weights) != 1:
        raise ValueError("Inconsistent adaptive weight or partial readback")
    basis = labels+sorted(pairs)
    missing = [k for k in basis if k not in heat]
    if missing:
        return ["Terminal R incomplete. Additional independent drives needed   "+", ".join(missing)]
    # With mW, mOhm and peak A, 2P = I^H R I. R is real and symmetric.
    # A pair (1, -a) contributes P_i + a^2 P_j - a R_ij.
    r = [[0.]*n for i in range(n)]
    for i, key in enumerate(labels):
        r[i][i] = 2.*heat[key]/abs(vectors[key][i])**2
    for key, (i, j) in pairs.items():
        a = -vectors[key][j]
        r[i][j] = r[j][i] = (heat[labels[i]]+a*a*heat[labels[j]]-heat[key])/a

    lines = ["Terminal R from measured losses including leads, common positive circulation.",
             "Pair          Fit (mOhm)    Studio (mOhm)    Studio minus fit / |fit|"]
    if not _positive(r):
        lines.append("REVIEW   Reconstructed R is singular or nonpassive. Check drives and mesh.")
    for i in range(n):
        for j in range(i, n):
            fit = r[i][j]
            diff = model[i][j]-fit
            if abs(fit) <= max(1.e-12, 1.e-6*math.sqrt(r[i][i]*r[j][j])):
                delta = "%+.6g mOhm" % diff
            else:
                delta = "%+.3f%%" % (100.*diff/abs(fit))
            lines.append("%-9s %14.8g %16.8g    %s" %
                         (names[i]+"/"+names[j], fit, model[i][j], delta))
    if native:
        error, key, i, j = max((100.*abs(matrix[i][j]-r[i][j])/math.sqrt(r[i][i]*r[j][j]),
                                key, i, j) for key, matrix in native.items()
                               for i in range(n) for j in range(n))
        lines.append("%sMax native vs fit difference %.3f%% of sqrt(Rii Rjj), %s %s/%s." %
                     ("REVIEW   " if error > 2. else "", error, key, names[i], names[j]))
    for key in sorted(set(vectors)-set(basis)):
        if key not in heat:
            lines.append("%s independent residual unavailable." % key)
            continue
        v = vectors[key]
        expected = .5*sum((complex(x).conjugate()*y).real*r[i][j]
                          for i, x in enumerate(v) for j, y in enumerate(v))
        if expected <= 0.:
            lines.append("REVIEW   Nonpositive fitted "+key+" loss.")
            continue
        residual = 100.*(heat[key]-expected)/expected
        lines.append("%s%s residual %+.4f%%   measured %.8g mW   fit %.8g mW" %
                     ("REVIEW   " if abs(residual) > 2. else "", key, residual, heat[key], expected))
    if n > 1:
        lines.append("Separate adaptive meshes. Check convergence before interpreting small differences.")
    return lines


def crosscheck(records):
    """Return diagnostics only. A per-drive MISS remains usable for the fit."""
    rows = [r for r in records if r.get("status") in ("PASS", "MISS")]
    if not rows:
        return ["Terminal R incomplete. No usable drive measurements."]
    lines = ["Excluded %d unverified reads." % (len(records)-len(rows))] if len(rows) < len(records) else []
    try:
        return lines+_check(rows)
    except (KeyError, ValueError, TypeError, ArithmeticError) as exc:
        return lines+["REVIEW   Terminal R fit withheld. %s" % exc]
