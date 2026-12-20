# -*- coding: utf-8 -*-
"""Ideal series/parallel reduction of a native eight-source Maxwell Matrix1.

Use the *unreduced* full-turn R (mOhm) and L (uH) in occupied-layer
order. All sources have the same positive circulation, exp(+j omega t).
Returned phasors are peak [real, imag] pairs. This module has no AEDT,
filesystem or reference-data dependencies and works in IronPython 2.7.
"""
from __future__ import division
import math

_X = 2.0 * math.pi * 500000.0 * 1.e-3  # mOhm / uH
_PAIRS = ((4, 6), (5, 7))               # indices in occupied positions
_EPS = 1.e-9


def _number(x):
    if isinstance(x, bool):
        raise ValueError("Boolean is not a valid matrix or current sample")
    try:
        y = float(x)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("A numeric matrix or current sample is required")
    if math.isinf(y) or math.isnan(y):
        raise ValueError("Nonfinite input or calculation")
    return y


def _checked(z):
    return complex(_number(z.real), _number(z.imag))


def _currents(samples):
    if len(samples) != 8 or any(len(v) != 2 for v in samples):
        raise ValueError("Expected eight peak [real, imag] foil currents")
    return [complex(_number(a), _number(b)) for a, b in samples]


def _json(z):
    return [[_number(x.real), _number(x.imag)] for x in z]


def _matrix(m, size):
    if len(m) != size or any(len(row) != size for row in m):
        raise ValueError("Expected a %d by %d matrix" % (size, size))
    return [[_number(v) for v in row] for row in m]


def _passive(m, label):
    # Test the normalized Hermitian form by Cholesky, with a tiny diagonal
    # tolerance for semidefinite modes. Never modify the supplied matrix.
    n = len(m)
    if any(m[k][k].real <= 0. for k in range(n)):
        raise ValueError(label + " has a nonpositive self term")
    scale = [math.sqrt(m[k][k].real) for k in range(n)]
    c = [[0j]*n for k in range(n)]
    for i in range(n):
        for j in range(i+1):
            s = (m[i][j]+complex(m[j][i]).conjugate())*.5 / scale[i] / scale[j]
            v = _checked(s - sum(c[i][k]*c[j][k].conjugate() for k in range(j)))
            if i == j:
                if v.real + _EPS <= 0.:
                    raise ValueError(label + " fails passivity")
                c[i][j] = complex(math.sqrt(v.real + _EPS))
            else:
                c[i][j] = _checked(v / c[j][j])


def _reciprocity(m, label):
    # Same normalization as the PM06 campaign, including near-zero mutuals.
    _passive(m, label)
    miss = _number(max(100.*abs(m[i][j]-m[j][i]) /
                       math.sqrt(m[i][i]) / math.sqrt(m[j][j])
                       for i in range(len(m)) for j in range(i)))
    if miss > .1:
        raise ValueError("%s reciprocity error %.7g%% exceeds 0.1%% of the self-term geometric mean" %
                         (label, miss))
    return miss


def _inputs(R, L):
    r, l = _matrix(R, 8), _matrix(L, 8)
    dr = _reciprocity(r, "Matrix1 R")
    dl = _reciprocity(l, "Matrix1 L")
    z = [[_checked(complex(a, _X*b)) for a, b in zip(rr, ll)] for rr, ll in zip(r, l)]
    # Even small asymmetry in an inductance matrix can matter for an
    # opposing load. Also check passivity of the full complex impedance.
    _passive(z, "Matrix1 Z")
    return z, dr, dl


def _mv(m, curr):
    return [_checked(sum(a*b for a, b in zip(row, curr))) for row in m]


def _power(z, curr):
    return _number(.5 * sum((a.conjugate()*b).real for a, b in zip(curr, _mv(z, curr))))


def power_mW(R, L, current):
    """Terminal time-average power in mW for arbitrary eight peak currents."""
    return _power(_inputs(R, L)[0], _currents(current))


def _reduce(z, dr, dl):
    # B has columns e4-e6 and e5-e7. The two differential loop voltages
    # B^T Z i vanish at equal sharing voltage. Subtract common terms first.
    rows = [[a-b for a, b in zip(z[p], z[q])] for p, q in _PAIRS]
    m = [[row[p]-row[q] for p, q in _PAIRS] for row in rows]
    scale = max(abs(x) for row in m for x in row)
    if not scale:
        raise ValueError("Zero differential loop impedance")
    (a, b), (c, d) = [[v/scale for v in row] for row in m]
    det = _checked(a*d-b*c)
    if not abs(det):
        raise ValueError("Singular differential loop impedance")
    cond = _number(max(abs(a)+abs(b), abs(c)+abs(d)) *
                   max(abs(d)+abs(b), abs(c)+abs(a)) / abs(det))
    if cond > 1.e10:
        raise ValueError("Ill-conditioned differential loop impedance")

    def drive(ip, isec):
        i = [complex(ip)]*4 + [complex(.5*isec)]*4
        u, v = [-x/scale for x in _mv(rows, i)]
        loops = ((d*u-b*v)/det, (a*v-c*u)/det)
        for (p, q), loop in zip(_PAIRS, loops):
            i[p] += loop
            i[q] -= loop
        w = _mv(z, i)
        # Mean of equal voltages in each pair. Add the two turns in series.
        port = [sum(w[:4]), .5*sum(w[4:])]
        if max(abs(x) for x in _mv(rows, i)) > 1.e-8 * max(abs(y) for y in w):
            raise ValueError("Differential loop solution residual exceeds tolerance")
        return i, port

    p, vp = drive(1., 0.)
    s, vs = drive(0., 1.)
    opp = [x-2.*y for x, y in zip(p, s)]
    zz = [list(pair) for pair in zip(vp, vs)]
    rr = _matrix([[v.real for v in row] for row in zz], 2)
    ll = _matrix([[v.imag/_X for v in row] for row in zz], 2)
    rr_err = _reciprocity(rr, "Two-port R")
    ll_err = _reciprocity(ll, "Two-port L")
    _passive(zz, "Two-port Z")
    lo = _number(1000.*(ll[0][0]-2.*(ll[0][1]+ll[1][0])+4.*ll[1][1]))
    if lo <= 0.:
        raise ValueError("Nonpositive opposing inductance")
    return dict(R_mohm=rr, L_uH=ll, P=_json(p), S=_json(s), OPP=_json(opp),
                Lopp_nH=lo, loop_condition=cond, R_reciprocity_pct=rr_err,
                L_reciprocity_pct=ll_err, raw_R_reciprocity_pct=dr,
                raw_L_reciprocity_pct=dl)


def reduce_ports(R, L):
    """Return two-port matrices, equal-voltage currents and validation metrics.

    Reciprocity errors are maximum absolute pair differences in percent
    of the geometric mean of the corresponding diagonal entries.
    loop_condition uses the infinity norm.
    """
    return _reduce(*_inputs(R, L))


def check_drive(R, L, current):
    """Check an applied OPP phasor set against the matrix from its own solve.

    Use currents in the commanded phase reference. A FIX excitation can
    legitimately have unequal voltages. Apply free-sharing gates only to
    the matrix-derived replay after independently checking field currents.
    """
    z, dr, dl = _inputs(R, L)
    t = _reduce(z, dr, dl)
    curr = _currents(current)
    target = _currents(t["OPP"])
    volt = _mv(z, curr)
    dv = [_number(abs(volt[p]-volt[q])*1.e-3) for p, q in _PAIRS]
    kcl = [abs(x-1.) for x in curr[:4]] + [abs(curr[p]+curr[q]+2.) for p, q in _PAIRS]
    return dict(max_delta_A=_number(max(abs(x-y) for x, y in zip(curr, target))),
                max_voltage_mismatch_V=max(dv), pair_voltage_mismatch_V=dv,
                max_kcl_error_A=_number(max(kcl)), expected_mW=_power(z, curr),
                reduced_OPP_mW=_power(z, target), implied_OPP=t["OPP"])
