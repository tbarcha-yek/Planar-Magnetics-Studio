# -*- coding: utf-8 -*-
"""PM_FWX_01, S1, pass-16 investigation. Offline Python 2.7/3, no AEDT calls.

Place this script INSIDE the foil_check_... directory containing foil_check.txt
and the 20 OhmicLoss .fld files from 04. Its parent must contain the original
03 summary.json and the 24 J .fld files. Run python 05_check_foil_edges.py
or select the file in AEDT Tools > Run Script. No active design is needed.
Read edge_check_.../edge_check.txt. All inputs are left untouched.

A nonpositive OhmicLoss sample is a flag, not proof of a point outside copper.
All losses below use the raw data. Nothing is fitted, filled, or rescaled.
"""
from __future__ import division
import io
import json
import math
import os
import re
import sys
import tempfile
import traceback

DESIGN = 'Foils_188a98455a86'
CASE_ID = 'af836ec1bbaec680cb17'
SOLUTION = 'Setup1 : LastAdaptive'
SIGMA = 44130128.1   # S/m, PM_COPPER in the original 100 C builder
RI, RO, THICK = 0.004475, 0.009525, 0.000070
LAYERS = (1, 11, 2, 6)
NR, NZ, NA = 48, 6, 96
SECTORS = 24
TAU = 2.0 * math.pi
AXES = (('x', [1., 0., 0.]), ('y', [0., 1., 0.]), ('z', [0., 0., 1.]))
PARTS = ('Real', 'Imag')
XYZ_TOL_M = 2.e-8
join = os.path.join


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(token):
    x = float(token)
    check(not (math.isnan(x) or math.isinf(x)), 'Nonfinite sample: ' + token)
    return x


def cells(layer):
    # z is the BOTTOM of each CAD cylinder. Use midpoints of cosine-spaced
    # radial cells, with exact radial area weights for the annular volume.
    z0 = (11 - layer) * 0.000197
    dz = THICK / NZ
    left = RI
    for i in range(NR):
        right = RI + 0.5 * (RO - RI) * (1.0 - math.cos(math.pi * (i + 1) / NR))
        for k in range(NZ):
            yield (left + right) / 2, z0 + (k + 0.5) * dz, (right - left) * dz
        left = right


def directions():
    check(NA % SECTORS == 0 and NA % 2 == 0, 'Check angle and sector count')
    for j in range(NA):
        angle = TAU * (j + 0.5) / NA
        yield j, math.cos(angle), math.sin(angle)


def grid_points(n):
    angles = list(directions())
    for r, z, area in cells(n):
        for j, c, s in angles:
            yield r*c, r*s, z


def samples(path):
    # Only XYZ in SI + one real scalar, checked against every requested point.
    # Never infer component order, complex layout, unit conversion or missing data.
    started = False
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            words = line.replace(',', ' ').split()
            try:
                float(words[0])
            except (ValueError, IndexError):
                if not started and line_no <= 12 and re.match(r'^[A-Za-z#%/!\[]', line):
                    continue
                raise ValueError('Unexpected content in %s:%d' % (path, line_no))
            started = True
            check(len(words) == 4, 'Need XYZ and one scalar in %s:%d' % (path, line_no))
            yield tuple(number(w) for w in words)


def matched_values(path, points):
    """Require a bijection in SI. Never repair bad field samples by scaling XYZ."""
    values = [None] * len(points)
    lookup = None
    name = os.path.basename(path)
    def key(xyz):
        # This grid's nearest points are over 10 um apart. A 1 um rounded
        # index only locates candidates. The original 20 nm check still applies.
        return tuple(int(round(v*1.e6)) for v in xyz)
    def error(a, b):
        return max(abs(a[0]-b[0]), abs(a[1]-b[1]), abs(a[2]-b[2]))
    count = 0
    for i, row in enumerate(samples(path)):
        if i >= len(points):
            raise ValueError('Extra sample in ' + name)
        xyz = row[:3]
        k = i
        if error(xyz, points[i]) > XYZ_TOL_M:
            if lookup is None:
                lookup = dict((key(pt), j) for j, pt in enumerate(points))
                check(len(lookup) == len(points), 'Ambiguous point grid')
            k = lookup.get(key(xyz))
            if k is None or error(xyz, points[k]) > XYZ_TOL_M:
                raise ValueError('%s row %d has XYZ %s m. Expected %s m at this row. '
                                 'Check the mm point file and SI export. Resample the saved solution.'
                                 % (name, i+1, xyz, points[i]))
        if values[k] is not None:
            raise ValueError('Duplicate XYZ in %s at row %d' % (name, i+1))
        values[k] = row[3]
        count += 1
    check(count == len(points), '%s has %d samples, expected %d' % (name, count, len(points)))
    return values


def angular_basis(angles):
    # Half the circle spans a period of every even order. Both signs are
    # required for complex phasors, which need not be conjugate-symmetric.
    check(NA > 8 and NA % 2 == 0, 'Need independent positive and negative modes')
    u = [complex(c, s) for _, c, s in angles[:NA//2]]
    return [('m%d' % m, [x**m for x in u]) for m in (2, 4)]


def add_orders(orders, name, values, weight, basis):
    # weight includes the entire 2*pi ring. Work in the local cylindrical
    # basis at each angle before adding/subtracting opposing samples.
    count = len(values) // 2
    mean = sum(values) / len(values)
    orders['m0'][name] += weight * abs(mean)**2
    odd = [(values[i] - values[i+count]) * .5 for i in range(count)]
    orders['odd'][name] += weight * sum(abs(v)**2 for v in odd) / count
    remaining = [(values[i] + values[i+count]) * .5 - mean for i in range(count)]
    for key, mode in basis:
        plus = sum(v * u.conjugate() for v, u in zip(remaining, mode)) / count
        minus = sum(v * u for v, u in zip(remaining, mode)) / count
        orders[key][name] += weight * (abs(plus)**2 + abs(minus)**2)
        remaining = [v - plus*u - minus*u.conjugate() for v, u in zip(remaining, mode)]
    orders['other_even'][name] += weight * sum(abs(v)**2 for v in remaining) / count


GROUPS = ('m0', 'm2', 'm4', 'other_even', 'odd')
NAMES = ('azimuthal', 'radial', 'axial')


def summary(folder):
    path = join(folder, 'summary.json')
    check(os.path.isfile(path), 'Put 05 beside foil_check.txt in the 04 output folder directly below the 03 folder.')
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        info = json.loads(f.read())
    check(info['case_id'] == CASE_ID and info['design'] == DESIGN and
          info['solution'] == SOLUTION and info['frequency_hz'] == 500000 and
          abs(info['sigma_S_m'] - SIGMA) < 1 and
          (info['nr'], info['nz'], info['ntheta']) == (NR, NZ, NA),
          'Expected the original 03 grid, S1 drive and 500 kHz case.')
    rows = dict((a['layer'], a) for a in info['layers'])
    check(len(info['layers']) == 4 and set(rows) == set(LAYERS), 'Unexpected layers')
    for row in rows.values():
        check(row.get('reader_mW', 0) > 0 and row['sampled_mW'] > 0,
              'Use the successful 03 run with matching reader 02 measurements.')
    return rows


def raw(folder, n):
    points = list(grid_points(n))
    return [matched_values(join(folder, 'L%02d_J%s_%s.fld' % (n, axis, part)), points)
            for axis, vector in AXES for part in PARTS]


def cylindrical(data, start, angles, mirror):
    a, b, c = [], [], []
    for j, cs, sn in angles:
        k = start + j
        x = complex(data[0][k], data[1][k])
        y = complex(data[2][k], data[3][k])
        z = complex(data[4][k], data[5][k])
        a.append(y*cs - x*sn)
        b.append(x*cs + y*sn)
        c.append(-z if mirror else z)
    return a, b, c


def batch(n, fr, fz):
    # Coordinates in m and weights in SI units (m^3).
    # Each of four shifted grids is one node per original cell. Their mean
    # is a tensor-product two-point Gauss rule in r,z. Angles are unchanged.
    dz = THICK / NZ
    angles = list(directions())
    points, weights = [], []
    for r, z, area in cells(n):
        rr = r + fr*.5*(area/dz)
        zz = z + fz*.5*dz
        for j, c, s in angles:
            points.append((rr*c, rr*s, zz))
            weights.append(rr*area*TAU/NA)
    return points, weights


U = 1. / math.sqrt(3.)
GRIDS = (('same', 0., 0.), ('gauss0', -U, -U), ('gauss1', -U, U),
         ('gauss2', U, -U), ('gauss3', U, U))
N = NR*NZ*NA
VOL = math.pi * (RO*RO - RI*RI) * THICK
BAND = 100.e-6  # fixed diagnostic band on each rim, not a mesh assumption


def read_report(folder):
    path = join(folder, 'foil_check.txt')
    check(os.path.isfile(path), 'Place 05 alongside foil_check.txt, inside the 04 output folder.')
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    expected = {}
    for line in lines:
        w = line.split()
        if len(w) == 8 and re.match(r'^L[0-9][0-9]$', w[0]) and w[5].endswith('%'):
            n = int(w[0][1:])
            check(n not in expected, 'Duplicate row in foil_check.txt')
            expected[n] = [number(x) for x in w[1:5]] + [int(w[7])]
    check(set(expected) == set(LAYERS), 'A completed 04 export with four layers is required.')
    return expected


def grid_stats(folder, n, tag, fr, fz, detail):
    pts, weights = batch(n, fr, fz)
    vals = matched_values(join(folder, 'L%02d_%s.fld' % (n, tag)), pts)
    bad = set(i for i, v in enumerate(vals) if v <= 0.)
    neg = sum(v < 0. for v in vals)
    vol_pct = 100.*sum(weights[i] for i in bad)/VOL
    heat = 1.e6 * sum(v*w for v,w in zip(vals,weights))
    idx = [0, 0, 0]
    reach = [0., 0.]
    for i in bad:
        r = math.hypot(pts[i][0], pts[i][1])
        inner, outer = r-RI, RO-r
        idx[0 if inner <= BAND else 1 if outer <= BAND else 2] += 1
        side = 0 if inner < outer else 1
        reach[side] = max(reach[side], min(inner, outer)*1.e6)
    # Midpoint XY and the two shifted radial grids each have six depth
    # samples. Count XY locations where only some depths are flagged.
    mixed = 0
    for i in range(NR):
        for j in range(NA):
            ids = [(i*NZ+k)*NA+j for k in range(NZ)]
            cnt = sum(p in bad for p in ids)
            if not cnt:
                continue
            mixed += int(cnt != NZ)
            x,y,z = pts[ids[0]]
            zmask = ''.join('N' if vals[p]<0 else '0' if vals[p]==0 else '+' for p in ids)
            detail.write(u'L%02d,%s,%d,%d,%.6f,%.6f,%.6f,%.6f,%s\n' %
                         (n, tag, i, j, math.hypot(x,y)*1.e6, (j+.5)*360./NA,
                          z*1.e6, 1.e6*THICK/NZ, zmask))
    return dict(tag=tag, mask=bad, neg=neg, vol=vol_pct, heat=heat, bins=idx,
                reach=reach, mixed=mixed, vals=vals if tag=='same' else None)


def read_heat(folder, n, row, exp, detail):
    grids = [grid_stats(folder, n, tag, fr, fz, detail) for tag, fr, fz in GRIDS]
    fine = sum(x['heat'] for x in grids[1:])*.25
    calc = [row['reader_mW']*1000., row['sampled_mW']*1000., grids[0]['heat'], fine]
    check(all(abs(a-b)<.00051 for a,b in zip(calc,exp[:4])) and
          sum(len(x['mask']) for x in grids)==exp[4],
          'L%02d does not reproduce 04. Keep the original 03 and 04 folders paired.' % n)
    return grids


def harmonics(port, detail, n):
    # RMS over angle of each +/-m pair of the peak phasor, in mA.
    # Both signed orders are needed for complex fields. Count Nyquist once.
    out = []
    for m in range(NA//2+1):
        plus = minus = 0j
        for j,v in enumerate(port):
            a = TAU*(j+.5)*m/NA
            p = complex(math.cos(a),math.sin(a))
            plus += v*p.conjugate()
            minus += v*p
        power = abs(plus/NA)**2
        if m not in (0,NA//2):
            power += abs(minus/NA)**2
        out.append(1000.*math.sqrt(power))
        detail.write(u'L%02d,%d,%.9g\n' % (n, m, out[-1]))
    check(abs(sum(v*v for v in out)-1.e6*sum(abs(p)**2 for p in port)/NA) < 1.e-5,
          'Port spectrum failed its power check')
    return out


def split(parent, n, row, grids, rings, spectrum):
    data = raw(parent, n)
    angles = list(directions())
    basis = angular_basis(angles)
    base = grids[0]
    mask = base['mask']
    port = [0j]*NA
    def empty():
        return dict((g, 0.) for g in GROUPS)
    all_power, touched, rim = empty(), empty(), empty()
    pairs = [0., 0., 0.]
    j_bad = abs_diff = 0.
    for k,(r,z,area) in enumerate(cells(n)):
        start = k*NA
        comps = cylindrical(data, start, angles, False)
        w = 1.e6*TAU*r*area/(2.*SIGMA*NA)
        flags = [start+j in mask for j in range(NA)]
        hit = sum(flags)
        edge = min(r-RI, RO-r) <= BAND
        # No angle is dropped from a Fourier projection. Partition full
        # rings (fixed r,z) only AFTER taking the projection.
        b = dict((g,dict((axis,0.) for axis in NAMES)) for g in GROUPS)
        for name,values in zip(NAMES,comps):
            add_orders(b,name,values,w*NA,basis)
        heat = [sum(b[g].values()) for g in GROUPS]
        for g,p in zip(GROUPS,heat):
            all_power[g] += p
            if hit:
                touched[g] += p
            if edge:
                rim[g] += p
        for j in range(NA):
            port[j] += area*comps[0][j]*(-1 if n%2 else 1)
            sq = sum(abs(v[j])**2 for v in comps)
            if flags[j]:
                j_bad += w*sq
            abs_diff += w*abs(sq-2.*SIGMA*base['vals'][start+j])
        # The squared norm of (J(theta)-J(theta+pi))/2 on both angles,
        # in a co-rotating orthonormal basis. Each pair is counted once.
        pair = [0.,0.,0.]
        for j in range(NA//2):
            h = j+NA//2
            count = int(flags[j])+int(flags[h])
            pair[count] += .5*w*sum(abs(v[j]-v[h])**2 for v in comps)
        for j in range(3):
            pairs[j] += pair[j]
        values = [r*1.e6,z*1.e6,hit] + heat + pair
        rings.write(u'L%02d,%s\n' % (n, ','.join('%.10g'%x for x in values)))
    for g in GROUPS:
        ref = 1000.*row['angular_orders_mW'][g]['total']
        check(abs(all_power[g]-ref)<1.e-5, '03 J mismatch L%02d %s' % (n,g))
    check(abs(sum(pairs)-all_power['odd'])<1.e-6, 'Pair split does not close')
    mean = sum(port)/NA
    check(abs(mean-complex(row['mean_port_real_A_peak'],row['mean_port_imag_A_peak']))<1.e-8,
          '03 slice current mismatch for L%02d' % n)
    modes = harmonics(port, spectrum, n)
    return dict(total=all_power, touched=touched, rim=rim, pairs=pairs,
                j_bad=j_bad, abs_diff=abs_diff, modes=modes)


def report(log, info, splits):
    log('PM_FWX_01   S1   500 kHz   05 edge check   |   losses in uW')
    log('Flag = exported OhmicLoss <= 0. Negative counts are included in flags.')
    log('      same   G0   G1   G2   G3   total   neg   inner   outer  middle  mixedXY')
    masks = {}
    for n in LAYERS:
        a = info[n]
        counts = [len(x['mask']) for x in a]
        bins = [sum(x['bins'][i] for x in a) for i in range(3)]
        log('L%02d  %5d %4d %4d %4d %4d %7d %5d %7d %7d %7d %7d' %
            tuple([n]+counts+[sum(counts),sum(x['neg'] for x in a)]+bins+[sum(x['mixed'] for x in a)]))
        masks[n] = set(g*N+i for g,x in enumerate(a) for i in x['mask'])
    common = set.intersection(*[masks[n] for n in LAYERS])
    union = set.union(*[masks[n] for n in LAYERS])
    log('Same grid, r, angle and local depth. Flagged on all four = %d, any = %d.' %
        (len(common),len(union)))
    log('Inner and outer bands each extend 100 um from the CAD rim. MixedXY counts')
    log('locations per grid flagged at some but not all of the six depths.')
    log('      flagged volume % (same / fine)   max inward reach from ID / OD (um)')
    for n in LAYERS:
        a = info[n]
        log('L%02d           %8.4f / %8.4f                     %8.2f / %8.2f' %
            (n,a[0]['vol'],.25*sum(x['vol'] for x in a[1:]),
             max(x['reach'][0] for x in a),max(x['reach'][1] for x in a)))
    log('Volume is a quadrature weight fraction, not a loss correction.')
    log('')
    log('03 midpoint losses in uW. Odd split by flags on each opposite angle pair.')
    log('      odd total   neither   one end      both   J on flags   abs(J loss - OH)')
    for n in LAYERS:
        a = splits[n]
        log('L%02d  %9.4f %9.4f %9.4f %9.4f   %10.4g    %10.4g' %
            tuple([n,a['total']['odd']]+a['pairs']+[a['j_bad'],a['abs_diff']]))
    log('Last column integrates the absolute pointwise loss density difference.')
    log('      m2+m4    on hit rings   in rim bands   odd on hit rings   odd in bands')
    for n in LAYERS:
        a = splits[n]
        p = [a[k]['m2']+a[k]['m4'] for k in ('total','touched','rim')]
        log('L%02d %8.3f    %8.3f       %8.3f        %8.3f         %8.3f' %
            tuple([n]+p+[a['touched']['odd'],a['rim']['odd']]))
    log('A hit ring has at least one flag at fixed r,z. Bands and hit rings overlap.')
    log('Slice current variation in mA peak, RMS over angle. Uniform current gives 0.')
    log('          m1       m2       m3       m4       m5      all m>0    largest m>0')
    for n in LAYERS:
        d = splits[n]['modes']
        log('L%02d %8.4f %8.4f %8.4f %8.4f %8.4f    %8.4f          %2d' %
            tuple([n]+d[1:6]+[math.sqrt(sum(v*v for v in d[1:])),1+d[1:].index(max(d[1:]))]))
    log('Positive OH alone does not certify a point. No data have been corrected.')
    log('Complete.')


def run(folder):
    folder = os.path.abspath(folder)
    parent = os.path.dirname(folder)
    exp = read_report(folder)
    rows = summary(parent)
    root = tempfile.mkdtemp(prefix='edge_check_', dir=folder)
    path = join(root, 'edge_check.txt')
    def log(s):
        with io.open(path,'a',encoding='utf-8') as out:
            out.write(u'%s\n' % s)
    def csv(name):
        return io.open(join(root,name+'.csv'),'w',encoding='ascii')
    try:
        info, splits = {}, {}
        with csv('flag_locations') as detail, csv('ring_loss') as rings, csv('slice_current') as spectrum:
            detail.write(u'layer,grid,radial_index,angle_index,r_um,angle_deg,first_z_um,dz_um,depth_signs_low_to_high_N_negative_0_zero_plus_positive\n')
            rings.write(u'layer,r_um,z_um,flag_count,m0_uW,m2_uW,m4_uW,other_even_uW,odd_uW,odd_neither_uW,odd_one_uW,odd_both_uW\n')
            spectrum.write(u'layer,order,angular_rms_mA_peak\n')
            for n in LAYERS:
                info[n] = read_heat(folder,n,rows[n],exp[n],detail)
                splits[n] = split(parent,n,rows[n],info[n],rings,spectrum)
        report(log,info,splits)
    except Exception:
        log(traceback.format_exc())
        raise
    return path


if __name__ == '__main__':
    print(run(os.path.dirname(os.path.abspath(__file__))))
