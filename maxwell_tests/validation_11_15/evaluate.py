# -*- coding: utf-8 -*-
"""Numerical checks for PM_FWX_01. No AEDT, third-party imports or I/O."""
from __future__ import division
import math

DRIVES = {"S": (0j, 1+0j), "P": (1+0j, 0j),
          "OPP": (1+0j, -2.5+0j), "Q": (1+0j, 2.5j)}
GROUPS = ((0, 4, 8), (2, 6, 10))
# Current integrals in small idle foils can have a nonzero numerical residual.
# These are diagnostics in A peak, not percentages of the idle branch current.
I_TOL = .02


def number(x):
    x = float(x)
    if math.isnan(x) or math.isinf(x):
        raise ValueError("Nonfinite result")
    return x


def vector(pairs, size):
    if len(pairs) != size or any(len(pair) != 2 for pair in pairs):
        raise ValueError("Wrong number of complex phasors")
    return [complex(number(r), number(i)) for r, i in pairs]


def pairs(vec):
    return [[a.real, a.imag] for a in vec]


def delta(value, ref):
    return 100.*(value/ref-1.) if value is not None and ref else None


def align(spec, data):
    """Remove one shared sine/cosine reference. Never adjust individual foils."""
    p, s = DRIVES[spec["drive"]]
    if data.get("currents") is not None:
        v = vector(data["currents"], 11)
        groups = v[1::2] + [sum(v[i] for i in g) for g in GROUPS]
        targets = [p]*5 + [s]*2
    elif data.get("ports") is not None:
        v = vector(data["ports"], 2)
        groups, targets = v, [p, s]
    else:
        return None
    z = sum(a.conjugate()*b for a, b in zip(groups, targets))
    rotation = z/abs(z) if abs(z) else 1+0j
    aligned = [a*rotation for a in v]
    balance = max(abs(a*rotation-b) for a, b in zip(groups, targets))
    ref = spec.get("currents")
    diff = None
    if ref and len(v) == 11:
        diff = max(abs(a-b) for a, b in zip(aligned, vector(ref, 11)))
    return dict(aligned_A=pairs(aligned), max_drive_error_A=balance,
                rotation_deg=math.degrees(math.atan2(rotation.imag, rotation.real)),
                max_foil_delta_A=diff)


def evaluate(spec, data, target):
    """Mark invalid/missing excitations for review before matrix extraction."""
    problems = []
    total = number(data["total_mW"])
    if total <= 0.:
        raise ValueError("Expected positive total copper loss in mW")
    m = align(spec, data)
    if m is None:
        problems.append("Current integrals unavailable")
    elif m["max_drive_error_A"] > I_TOL:
        problems.append("Check drive magnitude, phase and polarity")
    elif spec["fixed"] and (m["max_foil_delta_A"] is None or m["max_foil_delta_A"] > I_TOL):
        problems.append("Prescribed foil currents differ from integrals")
    foil = data.get("foil_mW")
    depth = data.get("depth_uW")
    if depth is not None and (len(depth) != 11 or any(number(x) < 0 for x in depth)):
        raise ValueError("Expected eleven finite nonnegative depth estimates")
    if foil is not None:
        if len(foil) != 11 or any(number(x) < 0 for x in foil):
            raise ValueError("Expected eleven finite nonnegative foil losses")
        data["primary_mW"], data["secondary_mW"] = sum(foil[1::2]), sum(foil[::2])
        if abs(sum(foil)/total-1.) > .02:
            problems.append("Foil sum differs from native total by over 2%")
    elif spec["experiment"] != 15:
        problems.append("Missing individual foil heat")
    for key in ("primary_mW", "secondary_mW", "pcb_mW", "leads_mW"):
        if data.get(key) is not None and number(data[key]) < 0.:
            raise ValueError("Negative " + key)
    check = dict(issues=problems, phasors=m)
    if target:
        check["delta_pct"] = dict((k, delta(data.get(k), target[k]))
                                  for k in ("total_mW", "primary_mW", "secondary_mW"))
        if foil is not None:
            check["foil_delta_pct"] = [delta(a, b) for a, b in zip(foil, target["foil_mW"])]
    return check


def extremes(r, ref):
    """Percent extrema of the generalized Rayleigh quotient of two real 2x2 forms."""
    a,b,c = r[0][0],r[0][1],r[1][1]
    u,v,w = ref[0][0],ref[0][1],ref[1][1]
    disc = u*w-v*v
    if u <= 0. or disc <= 0.:
        raise ValueError("Expected positive definite reference")
    mid = (a*w+c*u-2*b*v)/(2.*disc)
    span = math.sqrt(max(0., mid*mid-(a*c-b*b)/disc))
    return [(mid-span-1.)*100, (mid+span-1.)*100]


def matrix(heat, ref=None):
    """Use P, S and opposing drives. Keep Q as an independent consistency test."""
    p,s,opp,q = [number(heat[k]) for k in ("P","S","OPP","Q")]
    if min(p,s,opp,q) <= 0.:
        raise ValueError("Empty loss in drive set")
    base = p + 6.25*s
    mutual = (base-opp)/2.5
    r = [[2*p, mutual], [mutual, 2*s]]
    issues = []
    if 4*p*s <= mutual**2:
        issues.append("Extracted matrix is not positive definite")
    if mutual <= 0:
        issues.append("Check the relative port polarity")
    if abs(delta(q, base)) > 2.:
        issues.append("Quadrature residual exceeds 2%")
    result = dict(R_mohm=r, predicted_Q_mW=base, Q_error_pct=delta(q,base), issues=issues)
    if ref and not issues:
        result["matrix_error_range_pct"] = extremes(r, ref)
    return result
