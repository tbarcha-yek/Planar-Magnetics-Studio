# -*- coding: utf-8 -*-
"""PM_FWX_01 S1, 500 kHz. Check the saved pass-16 foil edges.

Put 06 beside foil_check.txt and 04's 20 .fld files, one level below 03's
summary.json and J exports. In the SAME solved design use Tools > Run Script.
Save any calculator work first. Reads LastAdaptive and clears the Fields
Calculator stack. Does not edit geometry, re-mesh, solve or save the project.
See bore_check_.../bore_check.txt, bore_angles.csv and the retained raw files.
Offline option: python 06_check_foil_bore.py --outer-only  (no AEDT required).

Tests polygon hypotheses against sample classifications, not mesh connectivity.
The bore scan measures the field inside the nominal hole independently of any
hypothesis. All new integrals are diagnostics, never applied to the 02 results.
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
    # A 1 um radial scan can have repeated rounded XY coordinates.
    # Do a true tolerance-neighbour search if the rows are reordered.
    bins = None
    name = os.path.basename(path)
    def key(pt):
        return tuple(int(math.floor(x/XYZ_TOL_M)) for x in pt)
    def close(a,b):
        return max(abs(a[i]-b[i]) for i in range(3)) <= XYZ_TOL_M
    count = 0
    for i,row in enumerate(samples(path)):
        check(i<len(points),'Extra XYZ in '+name)
        k = i
        if not close(row,points[i]):
            if bins is None:
                bins = dict((key(pt),j) for j,pt in enumerate(points))
                check(len(bins)==len(points),'Ambiguous XYZ grid')
            x,y,z = key(row[:3])
            near = [bins.get((x+u,y+v,z+w)) for u in (-1,0,1)
                    for v in (-1,0,1) for w in (-1,0,1)]
            good = [j for j in near if j is not None and close(row,points[j])]
            check(len(good)==1, 'Unexpected XYZ in %s at row %d. Verify mm model and SI output.' % (name,i+1))
            k = good[0]
        check(values[k] is None, 'Duplicate XYZ in '+name)
        values[k] = row[3]
        count += 1
    check(count==len(points),'Incomplete XYZ file '+name)
    return values


def summary(folder):
    path = join(folder, 'summary.json')
    check(os.path.isfile(path), 'Expected 03 summary.json one directory above 06.')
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
def read_report(folder):
    path = join(folder, 'foil_check.txt')
    check(os.path.isfile(path), 'Place 06 alongside foil_check.txt, inside the 04 output folder.')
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


# Every file has 27,648 points, the same size as one 03 export.
# First radial row repeats the first row of 03 for a field identity check.
ND = 47
STEP = 1.e-6
PLANE = NZ*NA
SHIFTS = (0., -1./3., 1./3.)
AX = list(directions())


def radius(n, radius_m, sides, side, section, shift):
    # side = +/-1 selects a vertex on +/-X. The extra terminal vertex, if
    # present, lies on +Y for odd layers and -Y for even layers.
    phase = 0. if side==1 else math.pi
    nodes = [(phase + TAU*i/sides)%TAU for i in range(sides)]
    if section:
        vertex = TAU*(.25 if n%2 else .75)
        if min(abs(a-vertex) for a in nodes)>1.e-10:
            nodes.append(vertex)
    nodes.sort()
    out = []
    for j in range(NA):
        a = TAU*(j+.5+shift)/NA
        lo = max([q for q in nodes if q<=a] or [nodes[-1]-TAU])
        hi = min([q for q in nodes if q>a] or [nodes[0]+TAU])
        out.append(radius_m*math.cos(.5*(hi-lo))/math.cos(a-.5*(hi+lo)))
    return out


def od(folder,n,row,expect):
    bounds = [radius(n,RO,25,sign,True,0.) for sign in (1,-1)]
    errors = [0,0]
    powers = []
    count = 0
    first = None
    for tag,x,y in GRIDS:
        pts,w = batch(n,x,y)
        values = matched_values(join(folder,'L%02d_%s.fld'%(n,tag)),pts)
        if tag=='same':
            first = values[:PLANE]
        powers.append(1.e6*sum(a*b for a,b in zip(values,w)))
        for i,v in enumerate(values):
            flagged = v<=0.
            count += int(flagged)
            if i%NA==0:
                r = math.hypot(pts[i][0],pts[i][1])
            for k in (0,1):
                errors[k] += int(flagged != (r>bounds[k][i%NA]))
    fine = sum(powers[1:])*.25
    check(count==expect[4] and all(abs(a-b)<.00051 for a,b in zip(
          [1000.*row['reader_mW'],1000.*row['sampled_mW'],powers[0],fine],expect[:4])),
          '04 totals disagree on L%02d. Keep 03 and 04 together.'%n)
    return dict(errors=errors, flags=count, anchor=first, same=powers[0], fine=fine)


def points(n,shift):
    z0 = (11-n)*.000197
    anchor = next(cells(n))[0]
    radii = [anchor] + [RI-(d+.5)*STEP for d in range(ND)]
    angles = [TAU*(j+.5+shift)/NA for j in range(NA)]
    return [(r*math.cos(a),r*math.sin(a),z0+(k+.5)*THICK/NZ)
            for r in radii for k in range(NZ) for a in angles]


def export(fields,stem,pts,xyz,axis=None,part=None):
    path = stem+'.fld'
    fields.CalcStack('clear')
    try:
        if axis is None:
            fields.EnterQty('OhmicLoss')
        else:
            fields.EnterQty('J')
            fields.EnterVector(axis)
            fields.CalcOp('Dot')
            fields.CalcOp(part)
        fields.ExportToFile(path,pts,SOLUTION,['Freq:=','500000Hz','Phase:=','0deg'],
            ['NAME:ExportOption','IncludePtInOutput:=',True,'RefCSName:=','Global',
             'PtInSI:=',True,'FieldInRefCS:=',False])
    finally:
        fields.CalcStack('clear')
    return matched_values(path,xyz)


def validate(old,new,label):
    scale = max(abs(v) for v in old[:PLANE])
    err = max(abs(a-b) for a,b in zip(old[:PLANE],new[:PLANE]))
    check(err<=max(1.e-6,scale*1.e-5),'Anchor mismatch for '+label+
          '. Confirm the original LastAdaptive, design, drive and frequency.')
    return err/max(1.e-12,scale)


def current(data,n,rings):
    # rings contains (start offset, dr*dz). Same section polarity as 03.
    v = [0j]*NA
    sign = -1 if n%2 else 1
    xr,xi,yr,yi = data
    for k,area in rings:
        for j,c,s in AX:
            i = k+j
            v[j] += sign*area*(c*complex(yr[i],yi[i])-s*complex(xr[i],xi[i]))
    return v


def avg(a):
    return sum(a)/len(a)


def rms(a):
    return math.sqrt(avg([abs(v)**2 for v in a]))


def spectrum(a):
    mean = avg(a)
    ripple = rms([v-mean for v in a])
    def mode(m):
        coeff = [complex(math.cos(TAU*m*(j+.5)/NA),math.sin(TAU*m*(j+.5)/NA)) for j in range(NA)]
        f = avg([x*q.conjugate() for x,q in zip(a,coeff)])
        b = avg([x*q for x,q in zip(a,coeff)])
        return math.sqrt(abs(f)**2+abs(b)**2)
    return [1000.*x for x in (ripple,mode(24),mode(25))]


def bore(fields,parent,root,n,row,old,angles_out):
    stem = join(root,'L%02d'%n)
    trials = [(24,1,False),(25,1,True),(25,-1,True)]
    errors = [0]*len(trials)
    heat = []
    depths = []
    clipped = holes = neg = 0
    area = STEP*THICK/NZ
    original = list(grid_points(n))
    base = []
    add = []
    for g,shift in enumerate(SHIFTS):
        name = stem+'_bore%d'%g
        pts = name+'.pts'
        xyz = points(n,shift)
        write_points(pts,xyz)
        oh = export(fields,name+'_OH',pts,xyz)
        if g==0:
            validate(old['anchor'],oh,'L%02d OhmicLoss'%n)
            for axis,vector in AXES[:2]:
                for part in PARTS:
                    suffix = '_J%s_%s'%(axis,part)
                    a = matched_values(join(parent,'L%02d%s.fld'%(n,suffix)),original)
                    b = export(fields,name+suffix,pts,xyz,vector,part)
                    validate(a,b,'L%02d%s'%(n,suffix))
                    base.append(a)
                    add.append(b)
        bounds = [radius(n,RI,k,sign,section,shift) for k,sign,section in trials]
        depth = [0.]*NA
        watts = 0.
        for d in range(ND):
            r = RI-(d+.5)*STEP
            k0 = (d+1)*PLANE
            watts += sum(oh[k0:k0+PLANE])*area*r*TAU/NA
            for i in range(PLANE):
                j = i%NA
                value = oh[k0+i]
                active = value>0.
                neg += int(value<0.)
                if active:
                    depth[j] += STEP*1.e6/NZ
                    if d==ND-1:
                        clipped += 1
                    if oh[k0+i-PLANE]<=0.:
                        holes += 1
                for h,bound in enumerate(bounds):
                    errors[h] += int(active != (r>bound[j]))
        for j in range(NA):
            angles_out.write(u'L%02d,%.8f,%.8f,%.8f,%.8f,%.8f\n' %
                         tuple([n,360.*(j+.5+shift)/NA,depth[j]]+[(RI-b[j])*1.e6 for b in bounds]))
        heat.append(watts*1.e6)
        depths.extend(depth)
    before = current(base,n,((k*NA,area0) for k,(r,z,area0) in enumerate(cells(n))))
    extra = current(add,n,((k*NA,area) for k in range(NZ,(ND+1)*NZ)))
    after = [x+y for x,y in zip(before,extra)]
    ref = complex(row['reader_real_A_peak'],row['reader_imag_A_peak'])
    check(abs(avg(before)-complex(row['mean_port_real_A_peak'],row['mean_port_imag_A_peak']))<1.e-8,
          'Original 03 mean current failed on L%02d'%n)
    return dict(errors=errors,mean=avg(depths),peak=max(depths),clip=clipped,
                holes=holes,neg=neg,heat=heat,pre=spectrum(before),post=spectrum(after),
                err0=1000.*abs(avg(before)-ref),err1=1000.*abs(avg(after)-ref))


def report(log,rows,old,data):
    log('')
    log('Bore scan from 0 to 47 um inside nominal ID. Step 1 um, 288 angles, 6 depths.')
    log('Positive OH width in um and point mismatches by inner polygon hypothesis.')
    log('      mean    max     ID24    ID25+X    ID25-X    clip  gaps   neg')
    for n in LAYERS:
        b = data[n]
        log('L%02d %6.2f %6.2f %8d %9d %9d %7d %5d %5d' %
            tuple([n,b['mean'],b['peak']]+b['errors']+[b['clip'],b['holes'],b['neg']]))
    log('Clip = active at last bin. Gaps = nonpositive to positive moving inward.')
    log('Loss in uW. Added strip only, then remaining signed errors vs native 02.')
    log('         02    strip96  strip288   03+96 err   04fine+288 err    err %')
    for n in LAYERS:
        h = data[n]['heat']
        native = 1000.*rows[n]['reader_mW']
        delta = old[n]['fine']+avg(h)-native
        log('L%02d %9.3f %8.3f %9.3f %11.3f %16.3f %9.3f' %
            (n,native,h[0],avg(h),old[n]['same']+h[0]-native,delta,100.*delta/native))
    log('03+96 uses 04 same for the original grid. 04fine+288 is a mixed quadrature.')
    log('Peak mA. 03 before and after adding only the 96-angle bore scan.')
    log('       mean phasor error    slice RMS       m24 RMS          m25 RMS')
    log('         old     new       old     new       old     new       old     new')
    for n in LAYERS:
        b = data[n]
        log('L%02d  %7.3f %7.3f   %7.3f %7.3f   %7.3f %7.3f   %7.3f %7.3f' %
            tuple([n,b['err0'],b['err1']]+[x for pair in zip(b['pre'],b['post']) for x in pair]))
    if any(data[n][k] for n in LAYERS for k in ('clip','holes','neg')):
        log('REVIEW scan extent or discontinuities before interpreting the totals.')
    log('These are tests of point sampling. No 02 loss or Studio result was adjusted.')
    log('Complete.')


def run(desktop,folder):
    folder = os.path.abspath(folder)
    parent = os.path.dirname(folder)
    root = tempfile.mkdtemp(prefix='bore_check_',dir=folder)
    path = join(root,'bore_check.txt')
    def log(message):
        with io.open(path,'a',encoding='utf-8') as f:
            f.write(u'%s\n'%message)
    try:
        log('PM_FWX_01   06   S1   500 kHz   saved solution edge test')
        expect = read_report(folder)
        rows = summary(parent)
        log('OD flags and point mismatches out of %d per layer. Zero means exact support match.'%(5*N))
        log('25+X and 25-X use a regular 25-gon with a vertex on +X or -X,')
        log('plus a section vertex at +Y for odd layers, -Y for even layers.')
        log('      OD flags   OD25+X   OD25-X')
        old = {}
        for n in LAYERS:
            a = old[n] = od(folder,n,rows[n],expect[n])
            log('L%02d  %7d %8d %8d'%(n,a['flags'],a['errors'][0],a['errors'][1]))
        if desktop is None:
            log('Offline OD check only. No new field data.')
        else:
            fields = verify(desktop)
            data = {}
            with io.open(join(root,'bore_angles.csv'),'w',encoding='ascii') as angles_out:
                angles_out.write(u'layer,angle_deg,positive_width_um,id24_um,id25_plus_x_um,id25_minus_x_um\n')
                for n in LAYERS:
                    data[n] = bore(fields,parent,root,n,rows[n],old[n],angles_out)
            report(log,rows,old,data)
            desktop.AddMessage('','',0,'Foil bore check complete. See '+path)
    except Exception:
        log(traceback.format_exc())
        if desktop is not None:
            desktop.AddMessage('','',2,'Foil bore check stopped. See '+path)
        raise
    return path


if __name__ == '__main__':
    folder = os.path.dirname(os.path.abspath(__file__))
    if '--outer-only' in getattr(sys,'argv',[]):
        print(run(None,folder))
    else:
        import ScriptEnv
        ScriptEnv.Initialize('Ansoft.ElectronicsDesktop')
        run(oDesktop,folder)
