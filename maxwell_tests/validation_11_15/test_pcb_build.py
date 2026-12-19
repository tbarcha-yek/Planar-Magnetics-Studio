"""Exercise the native PCB driver and saved-field reader without AEDT."""
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
import runpy

PCB = runpy.run_path(str(Path(__file__).with_name('pcb_build.py')))


def value(args, key):
    return args[args.index(key+':=') + 1]


def spec(drive='S', mesh='standard'):
    return dict(experiment=15, drive=drive, mesh=mesh, fixed=False)


class NativePCB(TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)
        self.logs = []
        self.project = MagicMock()
        self.d = self.project.SetActiveDesign.return_value
        self.d.GetDesignType.return_value = 'Maxwell 3D'
        self.d.GetSolutionType.return_value = 'AC Magnetic'
        self.ed = self.d.SetActiveEditor.return_value
        self.ed.GetActiveCoordinateSystem.return_value = 'Global'
        self.ed.GetModelUnits.return_value = 'mm'
        def group(which):
            if which == 'Non Model':
                return [value(self.ed.CreateBox.call_args.args[1], 'Name')]
            return PCB['_SOLIDS'] if which == 'Solids' else []
        self.ed.GetObjectsInGroup.side_effect = group
        self.ed.GetFaceIDs.side_effect = {'P1': [1, 2], 'S1': [3, 4]}.__getitem__
        self.ed.GetFaceByPosition.side_effect = lambda a: (
            (1 if value(a, 'BodyName') == 'P1' else 4) if value(a, 'XPosition').startswith('-')
            else (2 if value(a, 'BodyName') == 'P1' else 3))
        self.bc, self.an, self.fr, self.report, self.mat = [MagicMock() for i in range(5)]
        self.d.GetModule.side_effect = {
            'BoundarySetup': self.bc, 'AnalysisSetup': self.an, 'FieldsReporter': self.fr,
            'ReportSetup': self.report, 'MaxwellParameterSetup': self.mat}.__getitem__
        self.bc.GetEddyEffect.side_effect = lambda name: name in ('P1', 'S1')
        self.bc.GetDisplacementCurrent.return_value = False
        self.bc.GetExcitations.return_value = [
            'pri','Winding Group','sec','Winding Group','pri_IN','CoilTerminal',
            'pri_OUT','CoilTerminal','sec_IN','CoilTerminal','sec_OUT','CoilTerminal']
        self.bc.GetAssignment.side_effect = {'pri_IN':[1], 'pri_OUT':[2],
                                             'sec_IN':[3], 'sec_OUT':[4]}.__getitem__
        self.an.GetSetups.return_value = ['Setup1']
        self.props = {'Setup1': {'Frequency': 500000.}}
        def assigned(entry):
            self.props[entry[0][5:]] = {
                'Current': float(value(entry, 'Current')[:-1]),
                'Phase': math.radians(float(value(entry, 'Phase')[:-3])),
                'Type': 'Winding Group', 'Winding Type': 'Current', 'Is Solid': 'Solid'}
        self.bc.AssignWindingGroup.side_effect = assigned
        def child(name):
            node = MagicMock()
            node.GetPropNames.return_value = list(self.props[name])
            node.GetPropValue.side_effect = self.props[name].__getitem__
            node.GetPropSIValue.side_effect = self.props[name].__getitem__
            return node
        self.d.GetChildObject.return_value.GetChildObject.side_effect = child

    def build(self, settings):
        return PCB['build'](None, self.project, 'PCB15', settings, str(self.path), self.logs.append)

    def read(self, settings):
        return PCB['read'](self.d, str(self.path), self.logs.append, settings)

    def test_native_geometry_and_terminals(self):
        self.assertIs(self.build(spec()), self.d)
        calls = self.ed.CreateCylinder.call_args_list
        self.assertEqual(sum(value(c.args[0], 'Radius')=='0.250000mm' for c in calls), 36)
        self.assertEqual(sum(value(c.args[0], 'Radius')=='0.215000mm' for c in calls), 36)
        self.assertEqual(sum(value(c.args[0], 'Height')=='9.780000mm' for c in calls), 4)
        self.assertEqual(sum(value(c.args[1], 'SweepVectorZ')=='0.070000mm'
                             for c in self.ed.SweepAlongVector.call_args_list), 11)
        self.assertEqual([(value(c.args[0], 'Faces'), value(c.args[0], 'Point out of terminal'))
                          for c in self.bc.AssignCoilTerminal.call_args_list],
                         [([2], False), ([1], True), ([4], False), ([3], True)])
        self.assertEqual([v[6] for v in self.bc.SetEddyEffect.call_args.args[0][1][1:]], [False]*6)
        self.assertEqual(self.an.InsertSetup.call_args.args[0], 'AC Magnetic')
        setup = self.an.InsertSetup.call_args.args[1]
        for k, expected in [('Frequency', '500000Hz'), ('MaximumPasses', 8), ('MinimumPasses', 4),
                            ('PercentRefinement', 15), ('PercentError', .5), ('LossAdaptiveCtrl','0')]:
            self.assertEqual(value(setup, k), expected)
        self.mat.AssignMatrix.assert_called_once()
        self.d.Analyze.assert_not_called()
        self.project.Save.assert_not_called()
        self.assertFalse(any(s.startswith('CHECK') for s in self.logs), self.logs)

    def test_both_peak_phasors_and_fine(self):
        for drive, primary, secondary, phase in [
                ('S', 0, 1, 0), ('P', 1, 0, 0), ('OPP', 1, 2.5, 180), ('Q', 1, 2.5, 90)]:
            with self.subTest(drive=drive):
                self.build(spec(drive, 'fine'))
                self.assertEqual(self.props['pri']['Current'], primary)
                self.assertEqual(self.props['sec']['Current'], secondary)
                self.assertAlmostEqual(self.props['sec']['Phase'], math.radians(phase))
                setup = self.an.InsertSetup.call_args.args[1]
                self.assertEqual(value(setup, 'MaximumPasses'), 12)
                self.assertEqual(value(setup, 'MinimumPasses'), 6)
                self.assertEqual(value(setup, 'PercentError'), .2)

    def test_bad_spec_does_not_build(self):
        for wrong in [dict(spec(), fixed=True), spec('UNKNOWN'), spec(mesh='bad'), dict(spec(), experiment=14)]:
            with self.assertRaises(ValueError):
                self.build(wrong)
        self.project.InsertDesign.assert_not_called()

    def test_reject_wrong_drive_or_solver(self):
        self.build(spec('Q'))
        with self.assertRaisesRegex(ValueError, 'phase'):
            self.read(spec('OPP'))
        self.bc.GetDisplacementCurrent.return_value = True
        with self.assertRaisesRegex(ValueError, 'Displacement'):
            self.read(spec('Q'))
        self.d.GetSolutionType.return_value = 'AC Magnetic APhi'
        with self.assertRaisesRegex(ValueError, 'T-Omega'):
            self.read(spec('Q'))

    def test_read_q(self):
        s = spec('Q')
        self.build(s)
        # Signed downward x+ cuts P1_OUT,S1_IN then x- cuts P1_IN,S1_OUT.
        field = iter([.001,0., 0.,-.0025, -.001,0., 0.,.0025]+[
            x*PCB['_MEASURE']['SIGMA']/500 for x in (1., 3., .9, 2.7, .1, .3)])
        def query(kind, solution, context, families, expressions):
            row = MagicMock()
            row.IsDataComplex.return_value = False
            row.GetSweepValues.return_value = [500000.]
            if kind == 'Fields':
                v = next(field)
                row.GetRealDataValues.return_value = [v]
            elif solution.endswith('AdaptivePass'):
                row.GetSweepValues.return_value = [7., 8.]
                row.GetRealDataValues.return_value = [.00395, .004]
            else:
                row.GetRealDataValues.return_value = [.004]
            return [row]
        self.report.GetAvailableReportTypes.return_value = ['AC Magnetic']
        self.report.GetSolutionDataPerVariation.side_effect = query
        with patch.dict(PCB['_MEASURE'], _matrix=lambda *a: ([1.75, .2, .2, 1.], [10., 3., 3., 1.])):
            result = self.read(s)
        self.assertEqual(result['ports'], [[1.,0.],[0.,2.5]])
        for k, v in [('total_mW',4.), ('primary_mW',1.), ('secondary_mW',3.),
                     ('pcb_mW',3.6), ('leads_mW',.4)]:
            self.assertAlmostEqual(result[k], v)
        self.assertFalse(any(s.startswith('CHECK') for s in self.logs), self.logs)
        self.assertTrue((self.path/'native_matrix.csv').is_file())
        self.assertTrue((self.path/'solid_loss_by_pass.csv').is_file())
        self.assertEqual(self.ed.Delete.call_count, 4)
        self.assertEqual(self.fr.DeleteNamedExpr.call_count, 14)
        self.d.Analyze.assert_not_called()

    def test_require_native_loss(self):
        self.build(spec())
        self.report.GetSolutionDataPerVariation.return_value = []
        with self.assertRaisesRegex(ValueError, 'Loss'):
            self.read(spec())

    def test_missing_fields_keep_native_total(self):
        self.build(spec())
        def fail(*args):
            raise RuntimeError('No fields saved')
        with patch.dict(PCB['_MEASURE'], _solid=lambda *a: {500000.: 4.},
                        _power_or_cut=fail, _matrix=fail):
            data = self.read(spec())
        self.assertEqual(data['total_mW'], 4.)
        for k in ('primary_mW', 'secondary_mW', 'pcb_mW', 'leads_mW', 'ports'):
            self.assertIsNone(data[k])
        self.assertEqual(self.ed.Delete.call_count, 3)
