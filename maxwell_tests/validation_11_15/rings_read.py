# -*- coding: utf-8 -*-
"""Saved-field readback for PM_FWX_01 experiments 13 and 14 (AEDT IronPython).

The earlier 02, 03, and 09 files supply field operations and reductions.
Their standalone entry points and old case-specific comparisons are unused.
All 11 section sheets are at +Y in these experiments. Positive phi is -X there.
"""
from __future__ import division
import io
import math
import os
import runpy
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(filename):
    for base in (HERE, os.path.join(HERE, '..', 'foil_circuit')):
        path = os.path.join(base, filename)
        if os.path.isfile(path):
            return runpy.run_path(path)
    raise IOError('Missing %s. Extract the complete campaign kit.' % filename)


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _check_section(editor, label):
    sheet = 'Section_' + label
    faces = list(editor.GetFaceIDs(sheet) or [])
    _check(len(faces) == 1, 'Expected one face on ' + sheet)
    z = (11 - int(label[1:])) * 0.197 + 0.035
    # A sheet and a ring share the same coordinates, so query the sheet by name.
    try:
        center = [float(a) for a in editor.GetFaceCenter(int(faces[0]))]
        if len(center) != 3:
            raise ValueError('Missing face center')
    except Exception:
        hit = editor.GetFaceByPosition([
            'NAME:FaceParameters', 'BodyName:=', sheet, 'XPosition:=', '0mm',
            'YPosition:=', '7mm', 'ZPosition:=', '%.9fmm' % z])
        ok = int(hit) == int(faces[0]) and int(hit) > 0
    else:
        # Some AEDT interfaces return SI distances even with mm model units.
        ok = any(max(abs(x*scale - t) for x, t in zip(center, (0., 7., z))) < 1.e-5
                 for scale in (1., 1000.))
    _check(ok, sheet + ' must be at +Y, centered at r = 7 mm, z = %.6f mm' % z)


def _verify(design, spec, reader, log, warn):
    key = reader['key']
    _check(design and design.GetDesignType() == 'Maxwell 3D' and
           key(design.GetSolutionType()) in ('acmagnetic', 'eddycurrent',
               'acmagnetictomega', 'eddycurrenttomega'), 'Expected Maxwell 3D T-Omega')
    _check(list(design.GetModule('AnalysisSetup').GetSetups() or []) == ['Setup1'],
           'Expected only Setup1')
    editor = design.SetActiveEditor('3D Modeler')
    _check(editor.GetActiveCoordinateSystem() == 'Global' and key(editor.GetModelUnits()) == 'mm',
           'Use Global coordinates and mm')
    labels = ['L%02d' % i for i in range(1, 12)]
    copper = set('Foil_' + label for label in labels)
    solids = set(editor.GetObjectsInGroup('Solids') or [])
    experiment = (spec or {}).get('experiment', 14 if 'PCB' in solids else 13)
    expected = copper.union(('CORE_BOT', 'CORE_TOP', 'Region'))
    if experiment == 14:
        expected.add('PCB')
    _check(experiment in (13, 14) and solids == expected and
           set(editor.GetObjectsInGroup('Sheets') or []) == set('Section_' + s for s in labels),
           'Unexpected experiment or ring geometry')
    boundary = design.GetModule('BoundarySetup')
    raw = list(boundary.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    ports = set('Source_' + s for s in labels)
    _check(len(raw) == 2 * len(kinds) and ports.issubset(kinds) and
           not (set(kinds) - ports - set('CT_' + s for s in labels)) and
           all('winding' in key(kinds[p]) for p in ports), 'Unexpected external windings')
    for label in labels:
        _check_section(editor, label)
        reader['check_external'](design, 'Source_' + label, warn)
    materials = {}
    for name in ('PM_COPPER', 'FERRITE_3C95_simple'):
        try:
            materials[name] = set(editor.GetObjectsByMaterial(name) or [])
        except Exception:
            materials[name] = set()
    for body in sorted(solids):
        reader['flag'](boundary, 'GetDisplacementCurrent', body, False, warn)
        if body in copper or body in ('CORE_BOT', 'CORE_TOP'):
            reader['flag'](boundary, 'GetEddyEffect', body, body in copper, warn)
            expected_mat = 'PM_COPPER' if body in copper else 'FERRITE_3C95_simple'
            if body not in materials[expected_mat]:
                assigned = editor.GetPropertyValue('Geometry3DAttributeTab', body, 'Material')
                _check(str(assigned).strip().strip('"').lower() == expected_mat.lower(),
                       'Unexpected material on ' + body)
    log('Checked all +Y sections for experiment %d. Current reference is +phi (-X).' % experiment)


def read(design, out_dir, log, spec=None):
    """Return unrotated peak phasors and native, time-averaged mW. No solve."""
    reader = _load('02_read_foil_results_retry.py')

    def warn(message):
        log('CHECK ' + message)

    _verify(design, spec, reader, log, warn)
    # Request the optional CoreLoss check as well as the native SolidLoss.
    # The older reader integrates J dot +X, so negate all 11 readings together.
    log('02 raw log below uses +X for all sections. Output currents use +phi (-X).')
    rows = reader['measure'](design, True, log, warn)
    _check([row[2] for row in rows] == list(range(1, 12)) and
           all(row[1] == 500000 and row[5] > 0 and row[6] == rows[0][6] for row in rows),
           'Need positive copper loss on all eleven rings at 500 kHz')
    total = rows[0][6]
    heat = [r[5] for r in rows]
    _check(total > 0 and abs(sum(heat) - total) <= .001 * total,
           'Sum of native ring losses differs from independent SolidLoss by over 0.1%')
    return dict(total_mW=total, foil_mW=heat, currents=[[-r[3], -r[4]] for r in rows],
                depth_uW=None)


def _row(stream, entries):
    stream.write(u','.join(u'%.15g' % x if x is not None else u'' for x in entries) + u'\n')


def _probe_layer(fields, root, layer, log, j03, d09, native, files):
    angular, mean_j, means, stats = files
    # 09 exports Jx, Jy and all of B. Export Jz once for the 03 reduction.
    views = d09['field_means'](fields, root, layer, log)
    stem = os.path.join(root, 'L%02d' % layer)
    for part in j03['PARTS']:
        j03['export_component'](fields, stem + '.pts', stem + '_Jz_' + part + '.fld',
                                [0., 0., 1.], part, log)
    a = j03['reduce_layer'](root, layer, mean_j)
    for order in ('m0', 'm2', 'm4', 'odd', 'other_even'):
        values = a['angular_orders_mW'][order]
        angular.write(u'%d,%s,' % (layer, order))
        _row(angular, [values[k] for k in ('azimuthal', 'radial', 'axial', 'total')])
    for k, (r, z, area) in enumerate(d09['cells'](layer)):
        i, j = divmod(k, d09['NZ'])
        row = [layer, r, z, area]
        for grid in views[2]:
            value = grid[i][j]
            row.extend((value.real, value.imag))
        _row(means, row)
    left, right, m = [d09['metrics'](*view) for view in views]
    trap = d09['metrics'](views[2][0], views[2][1], views[2][2], False)
    _check(m['j'] > 0 and m['from_br'] > 0 and any(abs(v) for row in views[2][2] for v in row),
           'Missing azimuthal current or flux density on L%02d' % layer)
    _check(abs(m['j'] - 1000. * a['mean_Jphi_mW']) < 1.e-8 * m['j'] and
           abs(m['j'] - m['depth'] - m['sheet']) < 1.e-8 * m['j'],
           'Inconsistent sampled loss on L%02d' % layer)
    ref = native['foil_mW'][layer-1]
    # 09 integrates Jphi directly. The alternating section convention used by
    # the legacy 03 port summary does not apply to these new fixtures.
    port_error = abs(m['amp'] - complex(*native['currents'][layer-1]))
    err = 100. * math.sqrt(m['rms_depth_error'] / max(m['depth'], m['from_br'], 1.e-15))
    _row(stats, [layer, ref, a['sampled_mW'], 100.*(a['sampled_mW']/ref-1.),
                 a['zero_vectors'], port_error, m['amp'].real, m['amp'].imag, m['j'],
                 m['depth'], m['from_br'], m['tilt'], m['tilt_br'], err,
                 abs(left['from_br'] - right['from_br']),
                 None if m['weak'] is None else abs(m['weak']), m['sheet'], m['from_bz'],
                 m['rim'], m['rim_bz'], abs(m['rim_bz'] - trap['rim_bz'])])
    log('L%02d sampled %.8g mW, native %.8g mW, port residual %.8g A, zero vectors %d' %
        (layer, a['sampled_mW'], ref, port_error, a['zero_vectors']))


def run_probes(desktop, out_dir, log, spec):
    """Run optional 03/09 diagnostics on four rings in a new output directory."""
    design = desktop.GetActiveProject().GetActiveDesign()
    native = read(design, out_dir, log, spec)
    fields = design.GetModule('FieldsReporter')
    j03 = _load('03_probe_foil_J.py')
    d09 = _load('09_check_foil_diffusion.py')
    _check(all(j03[k] == d09[k] for k in ('LAYERS', 'NR', 'NZ', 'NA', 'SIGMA', 'SOLUTION')),
           'Mismatched probe scripts')
    root = tempfile.mkdtemp(prefix='ring_probes_', dir=out_dir)
    log('03/09 %s, %s, %s. Sampled fields only. No legacy baseline. Output %s' %
        (design.GetName(), spec['drive'], d09['SOLUTION'], root))
    path = os.path.join(root, 'diffusion_check.csv')
    with io.open(os.path.join(root, 'angular_orders.csv'), 'w', encoding='ascii') as orders, \
            io.open(os.path.join(root, 'mean_Jphi.csv'), 'w', encoding='ascii') as mean_j, \
            io.open(os.path.join(root, 'mean_fields.csv'), 'w', encoding='ascii') as means, \
            io.open(path + '.part', 'w', encoding='ascii') as stats:
        orders.write(u'layer,order,azimuthal_mW,radial_mW,axial_mW,total_mW\n')
        mean_j.write(u'layer,r_m,z_m,dr_dz_m2,mean_Jphi_real_A_m2,mean_Jphi_imag_A_m2,var_Jphi_A2_m4\n')
        means.write(u'layer,r_m,z_m,dr_dz_m2,Jphi_re_A_m2,Jphi_im_A_m2,Br_re_T,Br_im_T,Bz_re_T,Bz_im_T\n')
        stats.write(u'layer,native_mW,sampled_mW,sampled_error_pct,zero_vectors,port_error_A_peak,'
                    u'phi_real_A_peak,phi_imag_A_peak,mean_Jphi_uW,depth_uW,from_Br_uW,tilt_uW,'
                    u'tilt_Br_uW,depth_profile_error_pct,dAng_Br_uW,weak_D_mag,sheet_uW,from_Bz_uW,'
                    u'rim_uW,rim_Bz_uW,dQuad_Bz_rim_uW\n')
        for layer in d09['LAYERS']:
            _probe_layer(fields, root, layer, log, j03, d09, native, (orders, mean_j, means, stats))
    os.rename(path + '.part', path)
    return path
