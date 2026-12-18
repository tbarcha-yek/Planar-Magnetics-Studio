# -*- coding: utf-8 -*-
"""Optional native AEDT IronPython field export for the solved PM_FWX_01 S1 kit.
Place beside the matching reader 02 CSV. Activate the saved Maxwell 3D design
in Global coordinates and mm. Tools > Run Script clears the calculator stack.
The script samples LastAdaptive into a new folder without solving or saving.
Offline reprocessing of valid SI field files only
    python 03_probe_foil_J.py --reduce <export folder>
"""
from __future__ import division
import io
import json
import math
import os
import re
import shutil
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


def export_component(fields, pts, path, vector, part, log):
    log('Export ' + os.path.basename(path))
    fields.CalcStack('clear')
    try:
        fields.EnterQty('J')
        fields.EnterVector(vector)
        fields.CalcOp('Dot')
        fields.CalcOp(part)
        fields.ExportToFile(path, pts, SOLUTION, ['Freq:=', '500000Hz', 'Phase:=', '0deg'],
            ['NAME:ExportOption', 'IncludePtInOutput:=', True,
             'RefCSName:=', 'Global', 'PtInSI:=', True, 'FieldInRefCS:=', False])
        check(os.path.isfile(path) and os.path.getsize(path), 'Missing export ' + path)
    finally:
        fields.CalcStack('clear')


def export_layer(fields, root, n, log):
    stem = join(root, 'L%02d' % n)
    pts = stem + '.pts'
    write_points(pts, grid_points(n))
    for axis, vector in AXES:
        for part in PARTS:
            path = stem + '_J' + axis + '_' + part + '.fld'
            export_component(fields, pts, path, vector, part, log)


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


def check_export(fields, root, log):
    # Test in the interior of the driven L01 foil, far from faceted rims.
    # Jx has a substantial real component across the +Y section for this case.
    pilot = join(root, 'check')
    os.mkdir(pilot)
    pts = join(pilot, 'L01.pts')
    path = join(pilot, 'L01_Jx_Real.fld')
    points = [(r*math.cos(a), r*math.sin(a), 10*.000197 + h*THICK)
              for r in (.005, .007, .009) for h in (.25, .75)
              for a in (.4*math.pi, .6*math.pi)]
    write_points(pts, points)
    log('L01 check. Input mm, expected first XYZ in m = %s' % (points[0],))
    export_component(fields, pts, path, AXES[0][1], 'Real', log)
    values = matched_values(path, points)
    peak = max(abs(v) for v in values)
    log('L01 XYZ verified at %d points. Max abs(real Jx) = %.12g A/m^2' % (len(values), peak))
    check(peak > 1., 'Negligible L01 real Jx at all test points. Check copper and saved S1 fields.')


def references(root):
    path = join(root, REF)
    if not os.path.exists(path):
        return {}
    result = {}
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        check(f.readline().strip() == HEADER, 'Unexpected measurements header')
        total = None
        for line in f:
            if not line.strip():
                continue
            case_id, hz, layer, real, imag, loss, solid = line.strip().split(',')
            n = int(layer)
            check(case_id == CASE_ID and number(hz) == 500000 and n not in result,
                  'Wrong case, frequency, or duplicate layer')
            result[n] = complex(number(real), number(imag)), number(loss)
            check(number(loss) > 0 and (total is None or total == number(solid)), 'Invalid heat')
            total = number(solid)
    check(set(result) == set(range(1, 12)) and
          abs(sum(row[1] for row in result.values()) - total) < 0.001 * total,
          'Expected 11 layers and agreement with SolidLoss to 0.1 percent')
    return result


def csv_row(f, values):
    f.write(u','.join(u'%.12g' % x for x in values) + u'\n')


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


def reduce_layer(root, n, out):
    paths = [join(root, 'L%02d_J%s_%s.fld' % (n, axis, part)) for axis, _ in AXES for part in PARTS]
    points = list(grid_points(n))
    components = [matched_values(path, points) for path in paths]
    angles = list(directions())
    basis = angular_basis(angles)
    orders = dict((key, dict(azimuthal=0., radial=0., axial=0.))
                  for key in ('m0', 'm2', 'm4', 'odd', 'other_even'))
    current = [0j] * NA
    heat = [0.] * NA
    mean_heat = var_heat = jr_heat = jz_heat = 0.
    port_sign = -1 if n % 2 else 1  # Section odd at +Y, even at -Y, read +X
    zeros = 0
    count = 0
    for r, z, area in cells(n):
        w = 500. * TAU * r * area / (NA * SIGMA)
        az, jr, jz = [], [], []
        for j, c, s in angles:
            values = [component[count] for component in components]
            count += 1
            x, y, ax = [complex(values[k], values[k+1]) for k in (0, 2, 4)]
            phi, radial = y*c - x*s, x*c + y*s
            if x == y == ax == 0j:
                zeros += 1
            az.append(phi)
            jr.append(radial)
            jz.append(ax)
            current[j] += port_sign * area * phi
            jr_heat += w * abs(radial)**2
            jz_heat += w * abs(ax)**2
            heat[j] += w * (abs(x)**2 + abs(y)**2 + abs(ax)**2)
        for name, values in (('azimuthal', az), ('radial', jr), ('axial', jz)):
            add_orders(orders, name, values, w*NA, basis)
        mean = sum(az) / NA
        variance = sum(abs(v-mean)**2 for v in az) / NA
        mean_heat += w * NA * abs(mean)**2
        var_heat += w * NA * variance
        csv_row(out, [n, r, z, area, mean.real, mean.imag, variance])
    check(count == len(points), 'Incomplete layer reduction')
    total = sum(heat)
    check(total > 0 and abs(total - (mean_heat + var_heat + jr_heat + jz_heat)) < 1e-8 * total,
          'Invalid power decomposition')
    for entry in orders.values():
        entry['total'] = entry['azimuthal'] + entry['radial'] + entry['axial']
    for key, target in (('azimuthal', mean_heat + var_heat), ('radial', jr_heat),
                        ('axial', jz_heat), ('total', total)):
        check(abs(sum(entry[key] for entry in orders.values()) - target) < 1e-8 * total,
              'Angular projection failed to close for ' + key)
    avg = sum(current) / NA
    return dict(layer=n, sampled_mW=total, mean_Jphi_mW=mean_heat, angular_variance_mW=var_heat,
                angular_orders_mW=orders,
                radial_mW=jr_heat, axial_mW=jz_heat, zero_vectors=zeros,
                mean_port_real_A_peak=avg.real, mean_port_imag_A_peak=avg.imag,
                max_slice_deviation_A=max(abs(i - avg) for i in current),
                interleaved_angle_difference_pct=200.*abs(sum(heat[::2])-sum(heat[1::2]))/total,
                sector_mW=[sum(heat[k:k + NA//SECTORS]) for k in range(0, NA, NA//SECTORS)])


def reduce_exports(root, output=None):
    output = output or root
    refs = references(root)
    results = []
    with io.open(join(output, 'mean_Jphi.csv'), 'w', encoding='ascii') as profiles, \
            io.open(join(output, 'sectors.csv'), 'w', encoding='ascii') as sectors:
        profiles.write(u'layer,r_m,z_m,dr_dz_m2,mean_Jphi_real_A_m2,mean_Jphi_imag_A_m2,var_Jphi_A2_m4\n')
        sectors.write(u'layer,start_deg,end_deg,sector_mW,relative_to_uniform\n')
        for n in LAYERS:
            data = reduce_layer(root, n, profiles)
            p = data['sampled_mW']
            for j, value in enumerate(data['sector_mW']):
                csv_row(sectors, [n, j*360./SECTORS, (j+1)*360./SECTORS, value, SECTORS*value/p])
            data['status'] = 'UNVERIFIED: no reader CSV'
            if refs:
                current, ref = refs[n]
                delta = complex(data['mean_port_real_A_peak'], data['mean_port_imag_A_peak']) - current
                data.update(reader_mW=ref, heat_error_pct=100*(p/ref-1), port_error_A_peak=abs(delta),
                            reader_real_A_peak=current.real, reader_imag_A_peak=current.imag)
                ok = (abs(data['heat_error_pct']) <= 1.0 and abs(delta) <= .002 and
                      data['max_slice_deviation_A'] <= .005 and data['zero_vectors'] == 0 and
                      data['interleaved_angle_difference_pct'] <= 1.)
                data['status'] = 'SCREENED' if ok else 'REVIEW'
            results.append(data)
    summary = dict(design=DESIGN, case_id=CASE_ID, solution=SOLUTION, frequency_hz=500000,
                   sigma_S_m=SIGMA, nr=NR, nz=NZ, ntheta=NA, layers=results)
    with io.open(join(output, 'summary.json'), 'w', encoding='ascii') as f:
        f.write(u'%s\n' % json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))
    return results


def run(desktop, folder):
    root = tempfile.mkdtemp(prefix='foil_probe_', dir=folder)
    def log(message):
        with io.open(join(root, 'probe.log'), 'a', encoding='utf-8') as f:
            f.write(u'%s\n' % message)
    try:
        fields = verify(desktop)
        log('Active design ' + DESIGN + ', ' + SOLUTION + ', 500000 Hz')
        if os.path.isfile(join(folder, REF)):
            shutil.copyfile(join(folder, REF), join(root, REF))
            references(root)
        check_export(fields, root, log)
        for n in LAYERS:
            export_layer(fields, root, n, log)
        log('All raw exports complete. Starting reduction.')
        results = reduce_exports(root)
        for data in results:
            log('L%02d %.9g mW %s' % (data['layer'], data['sampled_mW'], data['status']))
        review = any(row['status'] != 'SCREENED' for row in results)
        desktop.AddMessage('', '', 1 if review else 0, 'Review foil probe summary.json in ' + root)
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage('', '', 2, 'Probe stopped. Check probe.log and retained raw files in ' + root)
        raise
    return root


if __name__ == '__main__':
    if '--reduce' in getattr(sys, 'argv', []):
        source = os.path.abspath(sys.argv[sys.argv.index('--reduce') + 1])
        destination = tempfile.mkdtemp(prefix='reduction_', dir=source)
        reduce_exports(source, destination)
        print(destination)
    else:
        import ScriptEnv
        ScriptEnv.Initialize('Ansoft.ElectronicsDesktop')
        run(oDesktop, os.path.dirname(os.path.abspath(__file__)))
