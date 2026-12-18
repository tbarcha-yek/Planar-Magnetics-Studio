# -*- coding: utf-8 -*-
"""09 | PM_FWX_01 | S1, 500 kHz, 1 A peak, mirrored stack, 100 C.

Run in AEDT using Tools > Run Script on the saved 3D AC Magnetic solution.
Use Global and mm. Save any Fields Calculator work first. The stack is
cleared. This script never solves, changes the mesh, or saves the project.
Place in a writable folder. No inputs from scripts 02 through 08 required.
A unique foil_09_* directory retains diffusion_check.txt, a log, the raw
exports and their complex angular means. Allow about 125 MB of disk space.
Offline replay with CPython 3: python 09_check_foil_diffusion.py --replay FOLDER
where FOLDER contains the 40 raw .fld files. Replay creates a separate report.

The two integral checks use Faraday's law for the circumferential mean of
the complex field in homogeneous copper. For the exp(+i omega t) convention
    dJphi/dz = i omega sigma Br
    d(r Jphi)/dr = -i omega sigma r Bz.
The angular derivative of a periodic field integrates to zero. Integrate
the first relation only between sampled depths and subtract the thickness
mean, independently at each radius. Integrate the second over radius after
averaging over depth. One constant sets the net current to the sampled J
integral. No loss calibration or other rescaling is performed. The tilt is
the loss in the antisymmetric part of Jphi across the local foil midplane.
The depth loss includes tilt. For very small tilt compare absolute numbers.
Weak diffusion test: integrate the m=0 cylinder equation with a smooth taper
in dr, applying radial derivatives to the taper. Six samples approximate the
z curvature. Weighting and discretization are described in weak_ratio().
All results apply to sampled fields. Discretization, field recovery, angle
aliasing, rim geometry and integration can affect consistency independently
of the native total heat. This diagnostic never applies a correction.
"""
from __future__ import division
import io
import math
import os
import re
import sys
import tempfile
import traceback

DESIGN = 'Foils_188a98455a86'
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


def export_component(fields, pts, path, quantity, vector, part, log):
    log('Export ' + os.path.basename(path))
    fields.CalcStack('clear')
    try:
        fields.EnterQty(quantity)
        fields.EnterVector(vector)
        fields.CalcOp('Dot')
        fields.CalcOp(part)
        fields.ExportToFile(path, pts, SOLUTION, ['Freq:=', '500000Hz', 'Phase:=', '0deg'],
            ['NAME:ExportOption', 'IncludePtInOutput:=', True,
             'RefCSName:=', 'Global', 'PtInSI:=', True, 'FieldInRefCS:=', False])
        check(os.path.isfile(path) and os.path.getsize(path), 'Missing export ' + path)
    finally:
        fields.CalcStack('clear')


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
            cell = key(xyz)
            k = lookup.get(cell)
            if k is None or error(xyz, points[k]) > XYZ_TOL_M:
                # A valid XYZ rounded to file precision can cross a half-um
                # bin boundary. Retain the same absolute SI tolerance.
                x, y, z = cell
                candidates = (lookup.get((x+a,y+b,z+c))
                              for a in (-1,0,1) for b in (-1,0,1) for c in (-1,0,1))
                ok = [idx for idx in candidates if idx is not None and
                      error(xyz, points[idx]) <= XYZ_TOL_M]
                k = ok[0] if len(ok) == 1 else None
            if k is None:
                raise ValueError('%s row %d has XYZ %s m. Expected %s m at this row. '
                                 'Check the mm point file and SI export. Resample the saved solution.'
                                 % (name, i+1, xyz, points[i]))
        if values[k] is not None:
            raise ValueError('Duplicate XYZ in %s at row %d' % (name, i+1))
        values[k] = row[3]
        count += 1
    check(count == len(points), '%s has %d samples, expected %d' % (name, count, len(points)))
    return values


OMEGA = TAU * 500000.
MU = 4.e-7 * math.pi
DZ = THICK / NZ
RADII = list(cells(1))[::NZ]
R = [r for r, _, _ in RADII]
DR = [area / DZ for _, _, area in RADII]
W = [1.e6 * math.pi * r * area / SIGMA for r, _, area in RADII]
# 08 matched-grid reference. Each entry contains mean Jphi loss, depth,
# tilt in microwatts and the real and imaginary 03 mean port current in A.
REFINED = {1: (1080.14142, 1.220, 1.154, -.1307656, .7185970),
           11: (1078.8822, 1.470, 1.364, -.1306357, .7183661),
           2: (152.53239, .313, .212, -.00034195, .00040335),
           6: (45.04261, .100, .030, -.00013971, .00012775)}


def avg(v):
    return sum(v) / len(v)


def field_means(fields, source, n, log):
    stem = join(source, 'L%02d' % n)
    points = list(grid_points(n))
    dirs = list(directions())
    pts = stem + '.pts'
    if fields is not None:
        write_points(pts, points)
    # Project onto the local cylindrical basis BEFORE taking a complex mean.
    # Read one Cartesian component at a time. Keep interleaved angular halves.
    grids = [[[0j] * (NR*NZ) for side in range(2)] for _ in range(3)]
    for quantity, axes in [('J', AXES[:2]), ('B', AXES)]:
        for axis, vector in axes:
            data = []
            for part in PARTS:
                path = stem + '_' + quantity + axis + '_' + part + '.fld'
                if fields is not None:
                    export_component(fields, pts, path, quantity, vector, part, log)
                data.append(matched_values(path, points))
            target = grids[0 if quantity == 'J' else (2 if axis == 'z' else 1)]
            proj = [(-s if axis == 'x' else c) if quantity == 'J' else
                    (c if axis == 'x' else s if axis == 'y' else 1.) for _, c, s in dirs]
            for k in range(NR*NZ):
                start = k*NA
                for side in range(2):
                    target[side][k] += sum(
                        complex(data[0][start+j], data[1][start+j])*proj[j]
                        for j in range(side, NA, 2)) / (NA//2)
    views = []
    for side in (0, 1, 2):
        view = []
        for left, right in grids:
            v = [0.5*(x+y) for x, y in zip(left,right)] if side == 2 else (left,right)[side]
            view.append([v[i*NZ:(i+1)*NZ] for i in range(NR)])
        views.append(view)
    return views


def cumulative(x, f, cubic=True):
    # Local cubic interpolation integrated by two-point Gauss quadrature.
    # Does not extrapolate past the first or last sampled coordinate.
    out = [0j]
    for i in range(len(x)-1):
        h = x[i+1]-x[i]
        if cubic:
            lo = min(max(i-1, 0), len(x)-4)
            indices = range(lo,lo+4)
            value = 0j
            for u in (-1.,1.):
                p = x[i]+.5*h*(1.+u/math.sqrt(3.))
                for j in indices:
                    v = f[j]
                    for k in indices:
                        if j != k:
                            v *= (p-x[k])/(x[j]-x[k])
                    value += .5*v
        else:
            value = .5*(f[i]+f[i+1])
        out.append(out[-1]+h*value)
    return out


def centered(row):
    mean = avg(row)
    return [x-mean for x in row]


# A prior check using only the rounded 08 screenshot can bound |D| on
# this discrete grid. This is separate from the direct test below.
# Let U=t*J, u=(5,-1,-4,-4,-1,5)/(28*DZ^2*k), v=(0,5,9,9,5,0)/28,
# k=omega*mu*sigma, and L=(wpp-wp/r)/k. Use WATTS for S=sheet loss
# and E=depth loss minus tilt loss. I is the sampled complex net current.
# Define N(f)^2=sigma*t/pi * sum(dr*f^2/r), C(a)^2=6*sum(a^2).
# Both stencils are symmetric in z. The u stencil also has zero sum.
# By Cauchy-Schwarz a lower bound on the absolute denominator is
#   |I|-N(1-w)*sqrt(S)-C(v-1/6)*N(w)*sqrt(E).
# An upper bound on the absolute numerator is
#   C(u)*N(w)*sqrt(E)+N(L)*(sqrt(S)+C(v-1/6)*sqrt(E)).
# Divide only for a positive lower bound. Neither bound controls sampling
# error between grid points or the continuum solution.
def weak_ratio(J):
    # For F=int w J dr, F''(z)+int (w''-w'/r)J dr = i omega mu sigma F.
    # Both w and w' vanish at the rims. Weight the four centered second
    # differences by (5,9,9,5)/28. This eliminates a linear tilt. The
    # ratio is unreliable if the weighted complex current nearly cancels.
    k = OMEGA*MU*SIGMA
    d = .0005
    F, L = [0j]*NZ, [0j]*NZ
    for r, dr, row in zip(R,DR,J):
        x = min(1., min(r-RI,RO-r)/d)
        w = x**3*(10.+x*(-15.+6.*x))
        wp = 30.*x*x*(1.-x)**2/d*(1 if r < (RI+RO)/2 else -1)
        wpp = 60.*x*(1.-x)*(1.-2.*x)/d**2
        for j in range(NZ):
            F[j] += dr*w*row[j]
            L[j] += dr*(wpp-wp/r)*row[j]
    v = [0.,5.,9.,9.,5.,0.]
    q = [5.,-1.,-4.,-4.,-1.,5.]
    den = sum(a*b for a,b in zip(v,F))
    scale = sum(dr*abs(avg(row)) for dr,row in zip(DR,J))
    if abs(den) < 28.*max(1.e-15, .01*scale):
        return None
    num = sum(a*b for a,b in zip(q,F))/DZ**2 + sum(a*b for a,b in zip(v,L))
    return num/(1j*k*den)


def metrics(J, br, bz, cubic=True):
    # Weight each complex field using peak phasors, 2 pi integration
    # and the 1/2 time average. Weights are per depth sample in uW.
    def power(matrix):
        return sum(w*sum(abs(x)**2 for x in row) for w,row in zip(W,matrix))

    def tilt(matrix):
        return power([[.5*(x-y) for x,y in zip(row,row[::-1])] for row in matrix])

    def sheet(v, start=0):
        return NZ*sum(w*abs(x)**2 for w,x in zip(W[start:],v[start:]))

    z = [j*DZ for j in range(NZ)]
    c = 1j*OMEGA*SIGMA
    dep = [centered(row) for row in J]
    db = [centered([c*x for x in cumulative(z,row,cubic)]) for row in br]
    sj = [avg(row) for row in J]
    # J integral sets the one constant of integration for r*Jphi.
    amp = sum(x*dr for x,dr in zip(sj,DR))*THICK
    radial = cumulative(R, [r*avg(row) for r,row in zip(R,bz)], cubic)
    denom = sum(dr/r for dr,r in zip(DR,R))

    def infer(sign):
        g = [-sign*c*x for x in radial]
        k0 = (amp/THICK - sum(x*dr/r for x,dr,r in zip(g,DR,R)))/denom
        return [(k0+x)/r for x,r in zip(g,R)]

    sb = infer(1)
    check(abs(sum(x*dr for x,dr in zip(sb,DR))*THICK-amp)<1.e-9,
          'Reconstruction failed to conserve sampled current')
    delta = [x-y for x,y in zip(sj,sb)]
    out = dict(j=power(J), depth=power(dep), tilt=tilt(dep), from_br=power(db),
               tilt_br=tilt(db), sheet=sheet(sj), from_bz=sheet(sb),
               rim=sheet(sj,38), rim_bz=sheet(sb,38), amp=amp,
               rms_depth_error=power([[x-y for x,y in zip(a,b)] for a,b in zip(dep,db)]),
               rms_sheet_error=sheet(delta), weak=weak_ratio(J))
    # Report the alternate sign residual as a diagnostic, never select or
    # fit a convention to force agreement.
    out['reversed_depth'] = power([[x+y for x,y in zip(a,b)] for a,b in zip(dep,db)])
    out['reversed_sheet'] = sheet([x-y for x,y in zip(sj,infer(-1))])
    return out


def baseline(n, m):
    j0, d0, t0, re, im = REFINED[n]
    port = (-1 if n % 2 else 1)*m['amp']
    return (abs(m['j']-j0) < .02 and abs(m['depth']-d0) < .003 and
            abs(m['tilt']-t0) < .003 and abs(port-complex(re,im)) < .00005)


def report(data, write):
    write('PM_FWX_01    09    S1 500 kHz    LastAdaptive    angular mean Jphi    uW')
    ok = all(baseline(n,data[n][0]) for n in LAYERS)
    write('All four J profiles match the refined 03/08 summaries.' if ok else
          'REVIEW  J differs from the refined 03/08 summaries. Check the saved solution.')
    write('')
    write('Depth variation from J and radial flux density Br. Tilt is included.')
    write('     J total   J depth  Br depth   J tilt  Br tilt    err%   dAng   |D|')
    for n in LAYERS:
        m, a, b, trap = data[n]
        err = 100.*math.sqrt(m['rms_depth_error']/max(m['from_br'],m['depth'],1.e-15))
        test = '  n/a' if m['weak'] is None else '%5.3f'%abs(m['weak'])
        write('L%02d %9.3f %8.3f %9.3f %8.3f %8.3f %7.2f %6.3f %s'%
              (n,m['j'],m['depth'],m['from_br'],m['tilt'],m['tilt_br'],err,
               abs(a['from_br']-b['from_br']),test))
    write('')
    write('Thickness-averaged sheet profile from J and axial flux density Bz.')
    write('      J sheet  Bz sheet    J rim   Bz rim    err%     dAng   dQuad')
    for n in LAYERS:
        m, a, b, trap = data[n]
        err = 100.*math.sqrt(m['rms_sheet_error']/max(m['sheet'],m['from_bz'],1.e-15))
        write('L%02d %9.3f %9.3f %8.3f %8.3f %7.2f %8.3f %7.3f'%
              (n,m['sheet'],m['from_bz'],m['rim'],m['rim_bz'],err,
               abs(a['rim_bz']-b['rim_bz']),abs(trap['rim_bz']-m['rim_bz'])))
    write('Rim is the outer 522 um. Bz uses the sampled net foil current.')
    write('err% = complex RMS profile difference / larger RMS, with volume weights.')
    write('dAng = absolute Br depth or Bz rim spread between two 48-angle sets (uW).')
    write('dQuad = Bz rim change with trapezoids instead of local cubics (uW).')
    write('|D| = weak diffusion ratio from J alone. Expect near 1 for smooth fields.')
    write('')
    write('08 prototype   depth    tilt   rim sheet    weak D from this J, Re / Im')
    for n in LAYERS:
        m = data[n][0]
        v = m['weak']
        wtext = 'n/a' if v is None else '%+7.3f / %+7.3f'%(v.real,v.imag)
        p = {1:(11.156,10.422,479.097),11:(11.156,10.422,479.097),
             2:(1.601,1.541,108.646),6:(.014,0.,36.510)}[n]
        write('L%02d          %7.3f %7.3f    %8.3f             %s'%((n,)+p+(wtext,)))
    if any(m['reversed_depth'] < .5*m['rms_depth_error'] or
           m['reversed_sheet'] < .5*m['rms_sheet_error'] for m,_,_,_ in data.values()):
        write('REVIEW  Opposite phase convention reduces a residual. Check phasor signs.')
    write('These checks use sampled fields only. No native losses were changed.')


def run(desktop, folder):
    root = tempfile.mkdtemp(prefix='foil_09_',dir=folder)
    source = root if desktop is not None else folder
    path = join(root,'diffusion_check.txt')

    def log(message):
        with io.open(join(root,'probe.log'),'a',encoding='utf-8') as f:
            f.write(u'%s\n'%message)

    try:
        fields = verify(desktop) if desktop is not None else None
        check(desktop is None or fields is not None, 'FieldsReporter unavailable')
        data = {}
        log('Angular mean Jphi, Br and Bz, 48 x 6 x 96. Source '+source)
        with io.open(join(root,'mean_fields.csv'),'w',encoding='ascii') as out:
            out.write(u'layer,r_m,z_m,dr_dz_m2,Jphi_re_A_m2,Jphi_im_A_m2,Br_re_T,Br_im_T,Bz_re_T,Bz_im_T\n')
            for n in LAYERS:
                views = field_means(fields,source,n,log)
                J, br, bz = views[2]
                for k,(r,z,area) in enumerate(cells(n)):
                    i,j = divmod(k,NZ)
                    vals = [n,r,z,area]
                    for arr in (J,br,bz):
                        val = arr[i][j]
                        vals.extend((val.real,val.imag))
                    out.write(u','.join(u'%.15g'%x for x in vals)+u'\n')
                m = metrics(J,br,bz)
                check(m['j']>0 and m['from_br']>0 and any(abs(avg(row))>0 for row in bz),
                      'No usable J or B on L%02d. Check active solution and units.'%n)
                check(abs(m['j']-m['sheet']-m['depth']) < 1.e-8*m['j'],
                      'Internal power check failed on L%02d'%n)
                data[n] = (m,metrics(*views[0]),metrics(*views[1]),metrics(J,br,bz,False))
                log('L%02d   %s'%(n,m))
        lines = []
        report(data,lines.append)
        with io.open(path,'w',encoding='utf-8') as f:
            for line in lines:
                f.write(u'%s\n'%line)
        log('Complete. '+path)
        if desktop is not None:
            desktop.AddMessage('','',0,'09 complete. See '+path)
    except Exception:
        log(traceback.format_exc())
        if desktop is not None:
            desktop.AddMessage('','',2,'09 stopped. See probe.log in '+root)
        raise
    return path


if __name__ == '__main__':
    if '--replay' in getattr(sys,'argv',[]):
        print(run(None,os.path.abspath(sys.argv[sys.argv.index('--replay')+1])))
    else:
        import ScriptEnv
        ScriptEnv.Initialize('Ansoft.ElectronicsDesktop')
        run(oDesktop,os.path.dirname(os.path.abspath(__file__)))
