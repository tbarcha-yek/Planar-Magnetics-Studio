"""Synthetic Maxwell RZ calculator checks. Run in ordinary Python, no AEDT."""
import math
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock

READ = runpy.run_path(str(Path(__file__).with_name('rz_read.py')))['read']
AREA, T, SIGMA = .00505*.00007, .00007, 44130128.1
SCALE = math.pi*.007/(SIGMA*AREA)  # W per A_peak squared
SLOPE = .23


def current(n):
    return (2.5j/3 if n % 2 else 1.+0j)


def watts(n):
    return SCALE*(abs(current(n))**2+SLOPE**2/12.)


class Fields:
    """Jphi is uniform in radius and has a linear tilt in z."""
    no_heat = no_current = no_export = wrong_xyz = False
    heat_scale = 1.
    generic_only = False

    def __init__(self):
        self.stack = []
        self.rejected = []
        self.no_dot = False
        self.components = []

    def CalcStack(self, command):
        assert command == 'clear'
        self.stack = []

    def EnterQty(self, quantity):
        self.stack.append(quantity)

    def EnterVol(self, body):
        self.stack.append(('volume', body))

    def EnterSurf(self, body):
        self.stack.append(('section', body))

    def EnterVector(self, vector):
        self.stack.append(tuple(vector))

    def CalcOp(self, op):
        if op in ('ScalarPhi', 'ScalarR') or (self.no_dot and op == 'Dot'):
            self.rejected.append(op)
            raise RuntimeError('Unknown calculator operation ' + op)
        if op == 'Dot':
            op = {(1.,0.,0.):'ScalarX', (0.,1.,0.):'ScalarY',
                  (0.,0.,1.):'ScalarZ'}[self.stack.pop()]
        if op.startswith('Scalar'):
            self.components.append(op)
        self.stack.append(op)

    def ClcEval(self, sol, args):
        assert sol == 'Setup1 : LastAdaptive' and args == ['Freq:=','500000Hz','Phase:=','0deg']

    def GetTopEntryValue(self, sol, args):
        self.ClcEval(sol,args)
        domain, body = self.stack[-2]
        n = int(body[-2:])
        assert body == 'Foil_L%02d' % n
        if domain == 'volume':
            if self.no_heat:
                raise RuntimeError('Volume tool unavailable')
            if self.generic_only and self.stack[-1]=='RZIntegrate':
                raise RuntimeError('Use geometry-aware Integrate')
            op = 'Integrate' if self.generic_only else 'RZIntegrate'
            assert self.stack == ['OhmicLoss',('volume',body),op]
            return ['%.16g uW' % (1.e6*watts(n)*self.heat_scale)]
        if self.no_current:
            raise RuntimeError('No surface integral')
        assert self.stack[:2] == ['J','ScalarY'] and self.stack[-1] == 'Integrate'
        value = getattr(current(n), self.stack[2].lower())
        return ['%.16g mA' % (1.e3*value)]

    def ExportToFile(self, filename, pts, sol, args, opts):
        self.ClcEval(sol,args)
        if self.no_export:
            raise RuntimeError('No export on this build')
        quantity, component, part = self.stack
        assert (quantity,component) in [('J','ScalarY'), ('B','ScalarX'), ('B','ScalarZ')]
        xyz = Path(pts).read_text().splitlines()
        assert xyz[0] == 'Unit=mm' and len(xyz)==1+48*6*11
        with open(filename,'w') as stream:
            stream.write('# x y z scalar\n')
            for point in xyz[1:]:
                r,y,z = [float(x)*1.e-3 for x in point.split()]
                assert .004475 < r < .009525 and y == 0.
                n = 6-round(z/.000197)
                t = (z-(6-n)*.000197)/T
                assert abs(t)<.5
                field = {'ScalarY': (current(n)+SLOPE*t)/AREA,
                         'ScalarX': SLOPE/(AREA*T*1j*math.tau*500000*SIGMA),
                         'ScalarZ': 1.e-5j}[component]
                x = 1000*r if self.wrong_xyz else r
                stream.write('%.12g 0 %.12g %.12g\n' % (x,z,getattr(field,part.lower())))


class ReadRZ(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        self.logs = []
        self.design = d = MagicMock()
        d.GetDesignType.return_value = 'Maxwell 2D'
        d.GetGeometryMode.return_value = 'about Z'
        d.GetSolutionType.return_value = 'AC Magnetic'
        e = d.SetActiveEditor.return_value
        e.GetActiveCoordinateSystem.return_value = 'Global'
        e.GetModelUnits.return_value = 'mm'
        self.foils = ['Foil_L%02d'%n for n in range(1,12)]
        e.GetObjectsInGroup.side_effect = {'Solids': [], 'Sheets': self.foils + ['Region']}.__getitem__
        e.GetObjectsByMaterial.return_value = self.foils
        b = MagicMock()
        b.GetExcitations.return_value = [v for n in range(1,12)
                                          for v in ('Source_L%02d'%n,'Winding Group')]
        b.GetEddyEffect.return_value = True
        self.report = r = MagicMock()
        r.GetAvailableReportTypes.return_value = ['AC Magnetic', 'Fields']
        r.GetAvailableSolutions.return_value = []
        r.GetAllCategories.return_value = ['Loss']
        r.GetAllQuantities.return_value = ['SolidLoss','CoreLoss']
        r.GetSolutionDataPerVariation.side_effect = self.data
        self.fields = Fields()
        setup = MagicMock()
        setup.GetSetups.return_value = ['Setup1']
        d.GetModule.side_effect = {'ReportSetup':r, 'AnalysisSetup':setup,
                                    'FieldsReporter':self.fields, 'BoundarySetup':b}.__getitem__
        self.hz, self.core = 500000., 0.
        self.total = sum(watts(n) for n in range(1,12))
        self.spec = dict(experiment=11, drive='Q', fixed=True)

    def data(self, kind, sol, context, families, expressions):
        self.assertEqual(sol, 'Setup1 : LastAdaptive')
        self.assertEqual(families, ['Freq:=',['All']])
        key, = expressions
        value = watts(int(key[-3:-1])) if '(' in key else {'SolidLoss': self.total, 'CoreLoss': self.core}[key]
        row = MagicMock()
        row.GetSweepValues.return_value = [self.hz]
        row.GetRealDataValues.return_value = [value]
        row.IsDataComplex.return_value = False
        return [row]

    def read(self):
        return READ(self.design,self.folder,self.logs.append,self.spec)

    def test_cylindrical_loss_planar_current_and_tilt(self):
        data = self.read()
        self.assertEqual(self.fields.rejected, [])
        self.assertEqual(self.fields.components, ['ScalarY']*24+['ScalarX']*2+['ScalarZ']*2)
        self.assertEqual(data['foil_source'],'OhmicLoss RZIntegrate')
        self.assertAlmostEqual(data['total_mW'],1000*self.total)
        self.assertEqual(len(data['depth_uW']),11)
        for n in range(1,12):
            self.assertAlmostEqual(data['foil_mW'][n-1],1000*watts(n))
            self.assertAlmostEqual(complex(*data['currents'][n-1]),current(n))
            self.assertAlmostEqual(complex(*data['sampled_currents'][n-1]),current(n))
            target = 1.e6*SCALE*SLOPE**2*(1-1./36)/12
            self.assertAlmostEqual(data['depth_uW'][n-1],target)
            self.assertAlmostEqual(data['Br_depth_uW'][n-1],target)
            self.assertAlmostEqual(sum(data['slices_uW'][n-1]),data['sampled_uW'][n-1])
        self.assertEqual(self.fields.stack,[])
        self.design.Analyze.assert_not_called()
        self.design.Save.assert_not_called()
        self.assertEqual(len(list(Path(self.folder).glob('rz_fields_*/six_slices.csv'))),1)

    def test_component_fallback_keeps_complex_currents_and_depth(self):
        first = self.read()
        self.fields.no_dot = True
        retry = self.read()
        self.assertIn('Dot', self.fields.rejected)
        for key in ('currents','sampled_currents','depth_uW','Br_depth_uW','Bz_sheet_uW'):
            self.assertEqual(len(retry[key]), 11)
            self.assertEqual(first[key], retry[key])
        self.assertTrue(any('ScalarY' in line for line in self.logs))

    def test_closed_free_and_legacy_integrate(self):
        self.spec.update(experiment=12,fixed=False)
        editor = self.design.SetActiveEditor.return_value
        cores = ['Core_Post','Core_Return','Core_Lower','Core_Upper']
        editor.GetObjectsInGroup.side_effect = {'Solids': self.foils+cores+['Region'], 'Sheets': []}.__getitem__
        editor.GetObjectsByMaterial.side_effect = {'PM_COPPER': self.foils, 'PM_FERRITE': cores}.__getitem__
        node = self.design.GetChildObject.return_value.GetChildObject.return_value
        node.GetPropNames.return_value = ['Winding Type','IsSolid']
        node.GetPropValue.side_effect = {'Winding Type':'External', 'IsSolid':True}.__getitem__
        self.fields.generic_only = self.fields.no_export = True
        data = self.read()
        self.assertEqual(data['foil_source'],'OhmicLoss Integrate')
        self.assertAlmostEqual(data['total_mW'],1000*self.total)
        self.assertIsNone(data['depth_uW'])
        node.GetPropValue.side_effect = {'Winding Type':'Current', 'IsSolid':True}.__getitem__
        with self.assertRaisesRegex(ValueError,'Expected External'):
            self.read()

    def test_per_winding_native_backup(self):
        self.fields.no_heat = self.fields.no_export = True
        self.report.GetAllQuantities.return_value += ['SolidLoss(Source_L%02d)'%n for n in range(11,0,-1)]
        data = self.read()
        self.assertEqual(data['foil_source'],'Per-winding SolidLoss')
        self.assertAlmostEqual(data['foil_mW'][0],1000*watts(1))
        self.assertIsNone(data['depth_uW'])

    def test_sample_current_backup(self):
        self.fields.no_current = True
        data = self.read()
        self.assertIn('sampled',data['current_source'])
        self.assertAlmostEqual(complex(*data['currents'][0]),current(1))

    def test_wrong_coordinate_units_discard_only_sampled_channels(self):
        self.fields.wrong_xyz = True
        result = self.read()
        self.assertIsNone(result['depth_uW'])
        self.assertEqual(len(result['currents']),11)
        self.assertEqual(self.fields.stack,[])

    def test_reject_xy_wrong_core_and_frequency(self):
        self.design.GetGeometryMode.return_value = 'XY'
        with self.assertRaisesRegex(ValueError, 'cylindrical'):
            self.read()
        self.design.GetGeometryMode.return_value = 'about Z'
        self.spec['experiment'] = 12
        with self.assertRaisesRegex(ValueError,'geometry'):
            self.read()
        self.spec['experiment'] = 11
        self.hz = 600000.
        with self.assertRaisesRegex(ValueError,'500000 Hz'):
            self.read()

    def test_no_synthetic_total_or_inconsistent_power(self):
        self.fields.heat_scale = .5
        with self.assertRaisesRegex(ValueError,'disagrees'):
            self.read()
        self.fields.no_heat = True
        with self.assertRaisesRegex(ValueError,'eleven foil'):
            self.read()
        self.core = .01
        with self.assertRaisesRegex(ValueError,'CoreLoss'):
            self.read()
        self.total = float('nan')
        with self.assertRaisesRegex(ValueError,'SolidLoss'):
            self.read()

    def test_bad_sample_heat_suppresses_partial_csv(self):
        self.fields.heat_scale = 1.2
        self.total *= self.fields.heat_scale
        result = self.read()
        self.assertIsNone(result['depth_uW'])
        self.assertFalse(list(Path(self.folder).glob('rz_fields_*/six_slices.csv')))
        self.assertEqual(len(result['currents']),11)

    def test_missing_currents_and_samples_are_never_imputed(self):
        self.fields.no_current = self.fields.no_export = True
        result = self.read()
        self.assertIsNone(result['currents'])
        self.assertIsNone(result['depth_uW'])
        self.assertEqual(len(result['foil_mW']),11)


if __name__ == '__main__':
    unittest.main()
