# -*- coding: utf-8 -*-
"""PM_FWX_01. Put this file INSIDE the successful foil_probe_... output folder
from 03, with summary.json and the 24 field files. Leave the same saved
Foils_188a98455a86 design active. Save calculator work before Tools > Run Script.
Reads the saved solution and clears the transient Fields Calculator stack.
No edits, solve or project save. See the new foil_check_.../foil_check.txt.
A separate offline option is python 04_check_foil_loss.py --offline
which only computes the mirror checks from raw field samples.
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
REF = 'foil_measurements.csv'
HEADER = 'case_id,frequency_hz,layer,real_A_peak,imag_A_peak,loss_mW,solid_loss_mW'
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


def verify(desktop):
    p = desktop.GetActiveProject()
    d = p.GetActiveDesign() if p else None
    check(d and d.GetName().split(';')[-1] == DESIGN and d.GetDesignType() == 'Maxwell 3D',
          'Activate solved Maxwell 3D design ' + DESIGN)
    check(re.sub('[^a-z0-9]', '', d.GetSolutionType().lower().replace(u'\u03c9', 'omega'))
          in ('acmagnetic', 'eddycurrent', 'acmagnetictomega', 'eddycurrenttomega'),
          'Expected AC Magnetic')
    check(list(d.GetModule('AnalysisSetup').GetSetups() or []) == ['Setup1'], 'Expected Setup1')
    # Same Modeler view selection as reader 02. No model edits.
    e = d.SetActiveEditor("3D Modeler")
    check(e and e.GetModelUnits() == 'mm' and e.GetActiveCoordinateSystem() == 'Global',
          'Open the 3D Modeler view in Global coordinates and mm')
    labels = ['L%02d' % n for n in range(1, 12)]
    bodies = set('Foil_' + label for label in labels)
    check(set(e.GetObjectsInGroup('Solids') or []) ==
          bodies.union(('PCB', 'CORE_BOT', 'CORE_TOP', 'Region')), 'Unexpected solids')
    check(set(e.GetObjectsInGroup('Sheets') or []) ==
          set('Section_' + label for label in labels), 'Unexpected section sheets')
    try:
        assigned = set(e.GetObjectsByMaterial('PM_COPPER') or [])
    except Exception:
        assigned = set()
    for body in bodies - assigned:
        mat = e.GetPropertyValue('Geometry3DAttributeTab', body, 'Material')
        check(str(mat).strip().strip('"').upper() == 'PM_COPPER', 'Unexpected material on ' + body)
    return d.GetModule('FieldsReporter')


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


def write_points(pts, points_m):
    # In this mm model, Maxwell evaluated the original Unit=m input as mm.
    # Supply the numeric coordinates in the model's own units. All geometry,
    # field checks, area/volume weights and reported profiles remain SI.
    with io.open(pts, 'w', encoding='ascii') as f:
        f.write(u'Unit=mm\n')
        for x, y, z in points_m:
            f.write(u'%.15g %.15g %.15g\n' % (1000.*x, 1000.*y, 1000.*z))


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
    check(os.path.isfile(path), 'Put 04 inside the successful 03 output folder with summary.json.')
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


def mirror_test(folder, rows, log):
    # L01 and L11 are driven in the same sense. Reflect z, including the sign
    # of the axial component of J. No phase alignment or power normalization.
    top, bottom = raw(folder, 1), raw(folder, 11)
    angles = list(directions())
    basis = angular_basis(angles)
    def blank():
        return dict((key, dict((axis, 0.) for axis in NAMES)) for key in GROUPS)
    a, b, delta = blank(), blank(), blank()
    for i, (r, z, area) in enumerate(cells(1)):
        idx = (i//NZ)*NZ + NZ-1-i%NZ
        first = cylindrical(top, i*NA, angles, False)
        last = cylindrical(bottom, idx*NA, angles, True)
        weight = 500.*TAU*r*area/SIGMA
        for name, v, w in zip(NAMES, first, last):
            add_orders(a, name, v, weight, basis)
            add_orders(b, name, w, weight, basis)
            add_orders(delta, name, [x-y for x, y in zip(v, w)], weight, basis)
    def power(t, g):
        return sum(t[g].values())
    for n, t in ((1,a), (11,b)):
        for g in GROUPS:
            check(abs(power(t,g) - rows[n]['angular_orders_mW'][g]['total']) < 1.e-8,
                  'Raw L%02d disagrees with the original 03 result for %s' % (n,g))
    log('L01 vs mirrored L11   |   losses in microwatts')
    log('Order           L01       L11     similarity')
    for g in GROUPS:
        x, y, diff = [power(t, g) for t in (a, b, delta)]
        score = ('%+.4f' % (1.-diff/(x+y))) if (x+y)>1.e-14 else 'n/a'
        log('%-11s %9.3f %9.3f      %s' % (g, 1000*x, 1000*y, score))
    log('Similarity = 1 - ||A-B||^2/(||A||^2+||B||^2) with volume weighting.')
    log('+1 identical, 0 zero real overlap, -1 equal and opposite. No fitting.')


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


def density(fields, root, n, tag, fr, fz):
    pts, weights = batch(n, fr, fz)
    stem = join(root, 'L%02d_%s' % (n, tag))
    write_points(stem+'.pts', pts)
    fields.CalcStack('clear')
    try:
        fields.EnterQty('OhmicLoss')
        fields.ExportToFile(stem+'.fld', stem+'.pts', SOLUTION,
            ['Freq:=', '500000Hz', 'Phase:=', '0deg'],
            ['NAME:ExportOption', 'IncludePtInOutput:=', True, 'RefCSName:=', 'Global',
             'PtInSI:=', True, 'FieldInRefCS:=', False])
    finally:
        fields.CalcStack('clear')
    values = matched_values(stem+'.fld', pts)
    # AC Magnetic OhmicLoss is already averaged over time.
    watts = sum(v*w for v, w in zip(values, weights))
    check(watts > 0., 'No positive OhmicLoss on L%02d %s' % (n,tag))
    return 1000.*watts, sum(v <= 0 for v in values)


def compare(fields, root, rows, log):
    log('Same saved LastAdaptive as 03 required. No point values have been rescaled.')
    log('Loss in microwatts. OH = exported OhmicLoss integrated over the probe grid.')
    log('             02        03    OH same   OH refined   same-02   fine-02   nonpos')
    u = 1./math.sqrt(3.)
    for n in LAYERS:
        native, probe = rows[n]['reader_mW'], rows[n]['sampled_mW']
        coarse, zeros = density(fields, root, n, 'same', 0, 0)
        parts = []
        for j, (x, y) in enumerate(((-u,-u), (-u,u), (u,-u), (u,u))):
            part, bad = density(fields, root, n, 'gauss%d'%j, x, y)
            parts.append(part)
            zeros += bad
        fine = sum(parts)*.25
        log('L%02d  %9.3f %9.3f %9.3f %11.3f %8.3f%% %8.3f%% %6d' %
            (n, 1000*native, 1000*probe, 1000*coarse, 1000*fine,
             100.*(coarse/native-1.), 100.*(fine/native-1.), zeros))
    log('Nonpos counts nonpositive values over all five grids. Inspect high counts.')
    log('Only radial and thickness quadrature changed. The Maxwell mesh did not change.')


def run(desktop, folder):
    root = tempfile.mkdtemp(prefix='foil_check_', dir=folder)
    path = join(root, 'foil_check.txt')
    def log(message):
        with io.open(path,'a',encoding='utf-8') as out:
            out.write(u'%s\n' % message)
    try:
        log('PM_FWX_01    S1    500 kHz    04 foil loss check')
        rows = summary(folder)
        files = [join(folder, 'L%02d_J%s_%s.fld' % (n,axis,part))
                 for n in (1,11) for axis, vector in AXES for part in PARTS]
        if all(os.path.isfile(f) for f in files):
            mirror_test(folder, rows, log)
        else:
            check(desktop is not None, 'Outer foil .fld files required for offline mode')
            log('Missing 03 raw field files. Skipping mirror test.')
        if desktop is not None:
            compare(verify(desktop), root, rows, log)
            desktop.AddMessage('', '', 0, 'Foil checks complete. See ' + path)
        else:
            log('Offline only. No OhmicLoss export.')
    except Exception:
        log(traceback.format_exc())
        if desktop is not None:
            desktop.AddMessage('', '', 2, 'Check stopped. See ' + path)
        raise
    return path


if __name__ == '__main__':
    folder = os.path.dirname(os.path.abspath(__file__))
    if '--offline' in getattr(sys, 'argv', []):
        print(run(None, folder))
    else:
        import ScriptEnv
        ScriptEnv.Initialize('Ansoft.ElectronicsDesktop')
        run(oDesktop, folder)
