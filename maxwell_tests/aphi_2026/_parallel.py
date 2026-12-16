# -*- coding: utf-8 -*-
"""Reduce the eight C signal contacts at a single frequency. AEDT IronPython 2.7."""
import math


def _number(value):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Expected a real contact matrix value.")
    if math.isnan(value) or math.isinf(value):
        raise ValueError("Nonfinite contact matrix value.")
    return value


def _solve(rows):
    """Scaled partial pivoting on ten equations with two right hand sides."""
    a = [row[:] for row in rows]
    scales = [max(map(abs, row[:10])) for row in a]
    for k in range(10):
        p = max(range(k, 10), key=lambda i: abs(a[i][k]) / scales[i])
        if abs(a[p][k]) <= 1.e-13 * scales[p]:
            raise ValueError("Singular or ill-conditioned parallel contact equations.")
        a[p], a[k] = a[k], a[p]
        scales[p], scales[k] = scales[k], scales[p]
        for i in range(k + 1, 10):
            factor = a[i][k] / a[k][k]
            for j in range(k + 1, 12):
                a[i][j] -= factor * a[k][j]
    x = [[0j, 0j] for i in range(10)]
    for i in range(9, -1, -1):
        for drive in (0, 1):
            rhs = a[i][10 + drive]
            rhs -= sum(a[i][j] * x[j][drive] for j in range(i + 1, 10))
            x[i][drive] = rhs / a[i][i]
            _number(abs(x[i][drive]))
    for row in rows:
        for drive in (0, 1):
            residual = sum(row[j] * x[j][drive] for j in range(10)) - row[10 + drive]
            if not abs(residual) < 1.e-9:
                raise ValueError("Contact voltage or total current constraint failed.")
    return x


def _contact_solution(z):
    # A is the 8 x 2 contact-to-winding map. The negative electrodes are
    # already grounded in Maxwell. Solve Z i = A v and A^T i = I for both
    # unit-current drives. Scaling Z and v together preserves current sharing.
    scale = _number(max(map(abs, z)))
    if not scale > 0.:
        raise ValueError("Empty contact impedance.")
    rows = []
    for i in range(8):
        row = [z[8*i + j] / scale for j in range(8)]
        row += [-1. if i // 4 == k else 0. for k in (0, 1)]
        rows.append(row + [0., 0.])
    for k in (0, 1):
        incidence = [1. if i // 4 == k else 0. for i in range(8)]
        rows.append(incidence + [0., 0., 1. - k, float(k)])
    x = _solve(rows)
    return x[:8], [scale * value for row in x[8:] for value in row]


def reduce_contacts(r, l, hz=500000.):
    """Flat row-major 8x8 R (mOhm), L (uH) to flat 2x2 matrices, same units.

    Both axes must list the four P1 signals followed by the four S1 signals
    with matching polarity. Preserve independent 12 and 21 terms.
    """
    if len(r) != 64 or len(l) != 64:
        raise ValueError("Expected 64 R and 64 L entries for eight signal contacts.")
    # omega * 1 uH expressed in mOhm
    factor = _number(2.e-3 * math.pi * _number(hz))
    if factor <= 0.:
        raise ValueError("Expected a positive frequency.")
    z = [complex(_number(a), _number(b) * factor) for a, b in zip(r, l)]
    if any(z[i].real <= 0. or z[i].imag <= 0. for i in range(0, 64, 9)):
        raise ValueError("Expected positive contact self resistance and inductance.")
    _, port = _contact_solution(z)
    if any(port[i].real <= 0. or port[i].imag <= 0. for i in (0, 3)):
        raise ValueError("Invalid winding self resistance or inductance after reduction.")
    return ([_number(v.real) for v in port], [_number(v.imag / factor) for v in port])
