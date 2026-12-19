# -*- coding: utf-8 -*-
"""Read saved Maxwell 2D, cylindrical about Z. No geometry edits or named expressions.

This clears the Fields Calculator stack. Native heat integrates OhmicLoss
over the full revolved volume. Current integrates Jphi on the planar section.
See Ansys Maxwell Getting Started, Lecture 04, p.19:
https://innovationspace.ansys.com/courses/wp-content/uploads/2021/07/MAXW_GS_2020R2_EN_LE04.pdf
The optional 48 x 6 diagnostic uses the same cell weights as script 09.
"""
from __future__ import division

import io
import math
import os
import re
import runpy
import tempfile

SOLUTION = 'Setup1 : LastAdaptive'
LAYERS = range(1, 12)
HERE = os.path.dirname(os.path.abspath(__file__))


def _peer(name):
    path = os.path.join(HERE, name)
    if not os.path.isfile(path):
        path = os.path.join(HERE, '..', 'foil_circuit', name)
    return runpy.run_path(path)


def _frequency():
    return ['Freq:=', '500000Hz', 'Phase:=', '0deg']


def _scalar(fields, unit):
    fields.ClcEval(SOLUTION, _frequency())
    entries = list(fields.GetTopEntryValue(SOLUTION, _frequency()) or [])
    if len(entries) != 1:
        raise ValueError('Expected one real calculator value, got %s' % entries)
    s = (u'%s' % entries[0]).strip()
    m = re.match(r'^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(\S*)$', s)
    scales = {'': 1., unit: 1., 'm'+unit: .001, 'u'+unit: 1.e-6,
              u'\u00b5'+unit: 1.e-6, u'\u03bc'+unit: 1.e-6, 'n'+unit: 1.e-9,
              'p'+unit: 1.e-12}
    if not m or m.group(2) not in scales:
        raise ValueError('Expected SI or explicit %s units, got %s' % (unit, s))
    value = float(m.group(1))*scales[m.group(2)]
    if math.isnan(value) or math.isinf(value):
        raise ValueError('Non-finite calculator value')
    return value


def _winding_heat(report, reader):
    # A single turn and a single solid foil per winding. Only accept explicitly
    # enumerated per-winding quantities, never a positional report ordering.
    key = reader['key']
    try:
        kinds = [k for k in report.GetAvailableReportTypes()
                 if key(k) in ('acmagnetic', 'eddycurrent')]
    except Exception:
        kinds = []
    for kind in kinds or ('AC Magnetic', 'EddyCurrent'):
        for context in (['Domain:=', 'Sweep'], []):
            args = (kind, 'Data Table', SOLUTION, context)
            try:
                expressions = set(str(expr) for category in report.GetAllCategories(*args)
                                  if 'loss' in key(category)
                                  for expr in report.GetAllQuantities(*(args + (category,))))
            except Exception:
                continue
            names = []
            for n in LAYERS:
                names_n = [e for e in expressions if key(e) == 'solidlosssourcel%02d' % n]
                if len(names_n) > 1:
                    raise ValueError('Ambiguous per-winding SolidLoss on L%02d' % n)
                names.extend(names_n)
            if len(names) == len(LAYERS):
                try:
                    return [1.e3*reader['sample'](report, kind, context, expr) for expr in names]
                except reader['MissingSample']:
                    continue
    return None


def _check_heat(heat, total, source, log):
    if len(heat) != 11 or min(heat) <= 0.:
        raise ValueError('Expected positive copper loss in all eleven foils from ' + source)
    error = sum(heat)/total - 1.
    log('%s sum %.10g mW, difference from SolidLoss %+.6g%%' %
        (source, sum(heat), 100.*error))
    if abs(error) > .001:
        raise ValueError(source + ' disagrees with native SolidLoss by more than 0.1 percent')


def _foil_heat(fields, report, reader, total, log):
    winding = _winding_heat(report, reader)
    if winding is not None:
        _check_heat(winding, total, 'Per-winding SolidLoss', log)
    # Explicit RZ first. Some interfaces dispatch Integrate by geometry.
    # A planar integral of W/m^3 is not power and cannot pass sum closure.
    # Prefer an available, independently checked winding sum over generic
    # Integrate if the explicit RZ command is unavailable.
    for op in (('RZIntegrate',) if winding is not None else ('RZIntegrate', 'Integrate')):
        heat = []
        try:
            for n in LAYERS:
                fields.CalcStack('clear')
                fields.EnterQty('OhmicLoss')
                fields.EnterVol('Foil_L%02d' % n)
                fields.CalcOp(op)
                heat.append(1.e3*_scalar(fields, 'W'))
        except Exception as exc:
            log('Volume %s unavailable on L%02d. %s' % (op, n, exc))
            continue
        finally:
            fields.CalcStack('clear')
        _check_heat(heat, total, op, log)
        if winding is not None and max(abs(a/b-1.) for a, b in zip(heat, winding)) > .001:
            raise ValueError('Foil and winding heat differ by more than 0.1 percent. Check sources.')
        return heat, 'OhmicLoss ' + op
    if winding is not None:
        log('Using the eleven native winding losses. Volume integrals unavailable.')
        return winding, 'Per-winding SolidLoss'
    raise ValueError('Need a saved RZ solution with eleven foil or winding losses. See read log.')


# The foil section and all sample points lie on x = r > 0, y = 0.
# In this plane the cylindrical basis (r, phi, z) is exactly (+X, +Y, +Z).
# Use the vector projection from 09. Keep the Cartesian calculator buttons
# as an alternative. Cylindrical expression labels need not be CalcOp names.
AXES = {'Phi': ('ScalarY', [0., 1., 0.]), 'R': ('ScalarX', [1., 0., 0.]),
        'Z': ('ScalarZ', [0., 0., 1.])}


def _select(fields, quantity, component, part, use_dot):
    button, vector = AXES[component]
    fields.EnterQty(quantity)
    if use_dot:
        fields.EnterVector(list(vector))
        fields.CalcOp('Dot')
    else:
        fields.CalcOp(button)
    fields.CalcOp(part)


def _currents(fields, log):
    for use_dot in (True, False):
        method = 'Y projection' if use_dot else AXES['Phi'][0]
        try:
            rows = []
            for n in LAYERS:
                parts = []
                for part in ('Real', 'Imag'):
                    fields.CalcStack('clear')
                    _select(fields, 'J', 'Phi', part, use_dot)
                    fields.EnterSurf('Foil_L%02d' % n)
                    fields.CalcOp('Integrate')  # XY, no 2*pi*r
                    parts.append(_scalar(fields, 'A'))
                rows.append(parts)
            # All four drives have >= 1 A peak in at least one turn.
            turns = [complex(*x) for x in rows]
            largest = max(abs(i) for i in turns[1::2] + [sum(turns[0::4]), sum(turns[2::4])])
            if not .5 < largest < 3.:
                raise ValueError('Implausible turn peak %.9g A. Check XY integration.' % largest)
            log('Jphi section integrals via %s. All eleven foils read.' % method)
            return rows
        except Exception as exc:
            log('Jphi section integral via %s unavailable on L%02d (%s). %s' %
                (method, n, part, exc))
        finally:
            fields.CalcStack('clear')
    return None


def _export(fields, directory, pts, points, probe, quantity, component, log):
    label = quantity + component
    button = AXES[component][0]
    # Keep the working ScalarZ export. Use direct projections for Jphi and Br.
    first_dot = component != 'Z'
    for use_dot in (first_dot, not first_dot):
        method = 'Dot' if use_dot else button
        try:
            data = []
            for part in ('Real', 'Imag'):
                name = label + ('_dot_' if use_dot else '_') + part + '.fld'
                path = os.path.join(directory, name)
                fields.CalcStack('clear')
                _select(fields, quantity, component, part, use_dot)
                fields.ExportToFile(path, pts, SOLUTION, _frequency(),
                    ['NAME:ExportOption', 'IncludePtInOutput:=', True, 'RefCSName:=', 'Global',
                     'PtInSI:=', True, 'FieldInRefCS:=', False])
                data.append(probe['matched_values'](path, points))
            vals = [complex(a,b) for a,b in zip(*data)]
            if not any(vals):
                raise ValueError('All %s samples were zero' % label)
            log('%s via %s. Read %d complex samples.' % (label, method, len(vals)))
            return vals
        except Exception as exc:
            log('%s via %s unavailable (%s). %s' % (label, method, part, exc))
            if use_dot != first_dot:
                raise
            log('Retrying %s with %s.' % (label, button if use_dot else 'Dot'))
        finally:
            fields.CalcStack('clear')


def _sample(fields, out_dir, foil_mW, currents, log):
    probe = _peer('09_check_foil_diffusion.py')
    nr, nz = probe['NR'], probe['NZ']
    if (nr, nz) != (48, 6) or probe['SIGMA'] != 44130128.1:
        raise ValueError('Incompatible 09 grid or copper conductivity')
    # 09 used bottom of the stack as z=0. The RZ designs are centered.
    cells = [(r, z-.00102, area) for n in LAYERS for r,z,area in probe['cells'](n)]
    points = [(r, 0., z) for r,z,area in cells]
    directory = tempfile.mkdtemp(prefix='rz_fields_', dir=out_dir)
    log('Sampling saved fields into ' + directory)
    pts = os.path.join(directory, 'grid.pts')
    probe['write_points'](pts, points)
    j = _export(fields, directory, pts, points, probe, 'J', 'Phi', log)
    # Br/Bz are optional. A J-only run still resolves six slices.
    br = bz = None
    try:
        br = _export(fields, directory, pts, points, probe, 'B', 'R', log)
        bz = _export(fields, directory, pts, points, probe, 'B', 'Z', log)
    except Exception as exc:
        log('No independent B reconstruction. %s' % exc)

    def matrix(v, start):
        return [v[k:k+nz] for k in range(start, start+nr*nz, nz)]

    sampled, amps, depth, slices, inferred = [], [], [], [], []
    sheet, inferred_sheet = [], []
    path = os.path.join(directory, 'six_slices.csv')
    with io.open(path + '.pending', 'w', encoding='ascii') as stream:
        stream.write(u'layer,sampled_uW,depth_uW,Br_depth_uW,real_A_peak,imag_A_peak,'
                     u'low_uW,slice2_uW,slice3_uW,slice4_uW,slice5_uW,high_uW,sheet_uW,Bz_sheet_uW\n')
        for n in LAYERS:
            start = (n-1)*nr*nz
            current = matrix(j, start)
            w = probe['W']  # pi*r*dr*dz/sigma, expressed in uW per (A/m^2)^2
            sl = [sum(a*abs(row[k])**2 for a,row in zip(w,current)) for k in range(nz)]
            power = sum(sl)
            loss = sum(a*sum(abs(v)**2 for v in probe['centered'](row))
                       for a,row in zip(w,current))
            amp = sum(j[i]*cells[i][2] for i in range(start,start+nr*nz))
            if not (0. <= loss <= power*(1.+1.e-9) and
                    abs(power/(1.e3*foil_mW[n-1])-1.) <= .05):
                raise ValueError('L%02d sampled heat %.9g uW inconsistent with %.9g mW. '
                                 'Check coordinates, units and 48 x 6 resolution.' %
                                 (n, power, foil_mW[n-1]))
            br_text = bz_text = ''
            if br is not None and bz is not None:
                metrics = probe['metrics'](current, matrix(br,start), matrix(bz,start))
                inferred.append(metrics['from_br'])
                inferred_sheet.append(metrics['from_bz'])
                br_text = '%.12g' % inferred[-1]
                bz_text = '%.12g' % inferred_sheet[-1]
            sheet.append(power-loss)
            amps.append([amp.real,amp.imag])
            sampled.append(power)
            depth.append(loss)
            slices.append(sl)
            stream.write(u'L%02d,%.12g,%.12g,%s,%.12g,%.12g,%s,%.12g,%s\n' %
                         (n,power,loss,br_text,amp.real,amp.imag,
                          ','.join('%.12g'%v for v in sl),sheet[-1],bz_text))
    if currents is not None:
        diff = max(abs(complex(*a)-complex(*b)) for a,b in zip(currents, amps))
        log('Max sampled vs integrated foil current difference %.8g A peak' % diff)
        if diff > .015:
            raise ValueError('Sampled peak currents disagree with section integrals by >15 mA')
    os.rename(path + '.pending', path)
    return dict(sampled_uW=sampled, sampled_currents=amps, depth_uW=depth,
                slices_uW=slices, Br_depth_uW=inferred or None,
                sheet_uW=sheet, Bz_sheet_uW=inferred_sheet or None)


def _verify(design, reader, spec, log):
    key = reader['key']
    if (design.GetDesignType() != 'Maxwell 2D'
            or key(design.GetGeometryMode()) not in ('aboutz', 'cylindricalaboutz', 'rz')
            or key(design.GetSolutionType()) not in ('eddycurrent', 'acmagnetic')
            or list(design.GetModule('AnalysisSetup').GetSetups() or []) != ['Setup1']):
        raise ValueError('Expected the Maxwell 2D cylindrical AC Magnetic design with Setup1')
    editor = design.SetActiveEditor('3D Modeler')
    if editor.GetModelUnits() != 'mm' or editor.GetActiveCoordinateSystem() != 'Global':
        raise ValueError('Select Global coordinates and mm before reading RZ fields')
    names = set()
    for group in ('Solids', 'Sheets'):
        try:
            names.update(editor.GetObjectsInGroup(group) or [])
        except Exception:
            pass
    copper = set('Foil_L%02d' % n for n in LAYERS)
    cores = set('Core_' + k for k in ('Post', 'Return', 'Upper', 'Lower'))
    experiment = (spec or {}).get('experiment', 12 if names & cores else 11)
    if experiment not in (11, 12) or names != copper | {'Region'} | (cores if experiment == 12 else set()):
        raise ValueError('Unexpected RZ geometry. Verify air/closed choice, eleven foils and region.')
    for material, bodies in [('PM_COPPER', copper), ('PM_FERRITE', cores & names)]:
        if not bodies:
            continue
        try:
            assigned = set(editor.GetObjectsByMaterial(material) or [])
        except Exception:
            assigned = set()
        for body in sorted(bodies - assigned):
            value = editor.GetPropertyValue('Geometry3DAttributeTab', body, 'Material')
            if str(value).strip().strip('"').upper() != material:
                raise ValueError('Expected %s on %s' % (material, body))
    boundary = design.GetModule('BoundarySetup')
    raw = list(boundary.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    ports = set('Source_L%02d' % n for n in LAYERS)
    if (len(raw) != 2*len(kinds) or not ports.issubset(kinds)
            or any('winding' not in key(kinds[p]) for p in ports)):
        raise ValueError('Expected all eleven RZ winding assignments.')
    if spec and spec.get('fixed') is False:
        for port in sorted(ports):
            reader['check_external'](design, port, lambda s: log('CHECK ' + s))
    for body in sorted(copper):
        reader['flag'](boundary, 'GetEddyEffect', body, True, lambda s: log('CHECK ' + s))


def read(design, out_dir, log, spec=None):
    """Return native mW, +phi peak current pairs, optional sampled diagnostics."""
    reader = _peer('02_read_foil_results_retry.py')
    _verify(design, reader, spec, log)
    report = design.GetModule('ReportSetup')
    fields = design.GetModule('FieldsReporter')
    total = reader['solid_mw'](report, True, log, log)
    heat, source = _foil_heat(fields, report, reader, total, log)
    currents = _currents(fields, log)
    result = dict(total_mW=total, foil_mW=heat, foil_source=source, currents=currents,
                  current_source='Jphi section integral' if currents else None, depth_uW=None)
    try:
        sample = _sample(fields, out_dir, heat, currents, log)
        if currents is None:
            result.update(currents=sample['sampled_currents'],
                          current_source='48 x 6 sampled Jphi quadrature')
            log('REVIEW using sampled peak currents. Surface integrals unavailable.')
        result.update(sample)
    except Exception as exc:
        log('Optional RZ samples unavailable. %s' % exc)
    if result['currents'] is None:
        log('REVIEW missing current data. Verify excitation and saved fields.')
    return result
