"""Offline tests for 13/14 field operations. No AEDT installation needed."""
import csv
import math
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock, call, patch

MOD = runpy.run_path(str(Path(__file__).with_name("rings_read.py")))
READ = MOD["read"]
PROBES = MOD["run_probes"]


class RingsRead(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        self.desktop = MagicMock()
        self.design = d = self.desktop.GetActiveProject().GetActiveDesign()
        d.GetName.return_value = 'Maxwell 3D;Test13S'
        d.GetDesignType.return_value = 'Maxwell 3D'
        d.GetSolutionType.return_value = 'AC Magnetic'
        self.editor = e = d.SetActiveEditor.return_value
        e.GetActiveCoordinateSystem.return_value = 'Global'
        e.GetModelUnits.return_value = 'mm'
        self.labels = ['L%02d' % n for n in range(1, 12)]
        self.solids = ['CORE_BOT', 'CORE_TOP', 'Region'] + ['Foil_' + s for s in self.labels]
        e.GetObjectsInGroup.side_effect = {'Solids': self.solids,
            'Sheets': ['Section_' + s for s in self.labels]}.__getitem__
        e.GetPropertyValue.side_effect = lambda tab, body, key: (
            '"PM_COPPER"' if body.startswith("Foil_") else '"FERRITE_3C95_simple"')
        e.GetFaceIDs.side_effect = lambda body: [int(body[-2:])]
        e.GetFaceCenter.side_effect = lambda n: [0, '7', (11-n)*.197+.035]
        node = d.GetChildObject.return_value.GetChildObject.return_value
        node.GetPropNames.return_value = ['Winding Type', 'IsSolid']
        node.GetPropValue.side_effect = {'Winding Type':'External', 'IsSolid':True}.__getitem__
        self.boundary = b = MagicMock()
        self.report = r = MagicMock()
        self.fields = f = MagicMock()
        setup = MagicMock()
        setup.GetSetups.return_value = ['Setup1']
        d.GetModule.side_effect = {'BoundarySetup': b, 'ReportSetup': r,
            'FieldsReporter': f, 'AnalysisSetup': setup}.__getitem__
        b.GetExcitations.return_value = [x for s in self.labels for x in
            ('Source_' + s, 'Winding Group', 'CT_' + s, 'Coil')]
        b.GetEddyEffect.side_effect = lambda body: body.startswith('Foil_')
        b.GetDisplacementCurrent.return_value = False
        r.GetAvailableReportTypes.return_value = ['AC Magnetic', 'Fields']
        r.GetAvailableSolutions.return_value = []
        r.GetAllCategories.return_value = ['Loss']
        r.GetAllQuantities.return_value = ['SolidLoss', 'CoreLoss']
        self.hz = 500000
        self.solid = .011001
        self.core = 0.
        self.data = iter([v for n in range(1, 12) for v in (n/100, -.1, .001)])
        r.GetSolutionDataPerVariation.side_effect = self.report_data
        self.log = []

    def report_data(self, kind, solution, context, families, exprs):
        self.assertEqual(solution, 'Setup1 : LastAdaptive')
        self.assertEqual(families[0], 'Freq:=')
        if kind == 'Fields':
            self.assertEqual(families[2:], ['Phase:=', ['0deg']])
            value = next(self.data)
        else:
            value = {'SolidLoss':self.solid, 'CoreLoss':self.core}[exprs[0]]
        row = MagicMock()
        row.GetSweepValues.return_value = [self.hz]
        row.GetRealDataValues.return_value = [value]
        row.IsDataComplex.return_value = False
        return [row]

    def read(self, experiment=13, drive='S'):
        return READ(self.design, self.folder, self.log.append, dict(experiment=experiment, drive=drive))

    def test_native_total_and_phi_sign(self):
        result = self.read()
        self.assertAlmostEqual(result['total_mW'], 11.001)
        self.assertEqual(result['foil_mW'], [1.]*11)
        self.assertEqual(result['currents'], [[-i/100, .1] for i in range(1, 12)])
        self.assertIsNone(result['depth_uW'])
        self.assertEqual(self.fields.EnterSurf.call_args_list,
                         [call('Section_' + label) for label in self.labels for _ in range(2)])
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 33)
        self.design.Analyze.assert_not_called()
        self.design.Save.assert_not_called()

    def test_er_and_unsupported_face_center(self):
        self.solids.append('PCB')
        self.editor.GetFaceCenter.side_effect = AttributeError()
        self.editor.GetFaceByPosition.side_effect = lambda params: int(params[2][-2:])
        self.assertEqual(len(self.read(14, 'Q')['currents']), 11)

    def test_wrong_geometry_does_not_read(self):
        with self.assertRaisesRegex(ValueError, 'geometry'):
            self.read(14)
        self.editor.GetFaceCenter.side_effect = lambda n: [0, -7 if n == 2 else 7, (11-n)*.197+.035]
        with self.assertRaisesRegex(ValueError, 'Section_L02'):
            self.read()
        self.fields.CalcStack.assert_not_called()

    def test_fail_on_missing_solution_frequency_or_core_loss(self):
        for val in (None, float('nan'), 0., -1.):
            self.solid = val
            with self.assertRaises(ValueError):
                self.read()
        self.solid = .011
        self.hz = 100000
        with self.assertRaisesRegex(ValueError, '500000 Hz'):
            self.read()
        self.hz = 500000
        self.core = .00001
        with self.assertRaisesRegex(ValueError, 'CoreLoss'):
            self.read()
        self.fields.CalcStack.assert_not_called()

    def test_closure_and_invalid_field_cleanup(self):
        self.solid = .0113
        with self.assertRaisesRegex(ValueError, '0.1%'):
            self.read()
        self.data = iter([0., float('nan')])
        with self.assertRaisesRegex(ValueError, 'non-finite'):
            self.read()
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 35)
        self.assertEqual(self.fields.CalcStack.call_args, call('clear'))

    def test_combined_probes_from_synthetic_cartesian_field(self):
        # Use 24 angles on one ring for a fast test. The full kit uses 96 on four.
        origin = MOD['_load']
        def short_grid(filename):
            mod = origin(filename)
            if 'LAYERS' in mod:
                mod.update(NA=24, LAYERS=(1,))
                mod['grid_points'].__globals__.update(NA=24)
            return mod

        def fake_export(path, pts, solution, intrinsic, settings):
            is_j, axis, real = Path(path).stem[4], Path(path).stem[5], path.endswith('Real.fld')
            with open(pts) as src, open(path, 'w') as dest:
                self.assertEqual(next(src).strip(), 'Unit=mm')
                for row in src:
                    x, y, z = [float(a)/1000. for a in row.split()]
                    r = math.hypot(x, y)
                    if is_j == 'J':
                        value = {'x': -y/r, 'y': x/r, 'z':0}[axis] * 1.e6
                    else:
                        value = {'x': x/r, 'y': y/r, 'z':1}[axis] * .0001
                    dest.write('%.16g %.16g %.16g %.16g\n' % (x,y,z,value if real else 0.))
        self.fields.ExportToFile.side_effect = fake_export
        with patch.dict(PROBES.__globals__, _load=short_grid):
            path = PROBES(self.desktop, self.folder, self.log.append, dict(experiment=13, drive='S'))
        with open(path) as f:
            item, = list(csv.DictReader(f))
        self.assertAlmostEqual(float(item['phi_real_A_peak']), .00505 * 70.e-6 * 1.e6)
        self.assertAlmostEqual(float(item['depth_uW']), 0)
        self.assertGreater(float(item['from_Br_uW']), 0)
        self.assertEqual(self.fields.ExportToFile.call_count, 12)
        self.assertFalse(Path(path + '.part').exists())
        with Path(path).with_name('angular_orders.csv').open() as f:
            m0, m2, m4, odd, higher = list(csv.DictReader(f))
        self.assertAlmostEqual(float(m0['total_mW']), float(item['sampled_mW']))
        self.assertAlmostEqual(float(odd['total_mW']), 0)


if __name__ == '__main__':
    unittest.main()
