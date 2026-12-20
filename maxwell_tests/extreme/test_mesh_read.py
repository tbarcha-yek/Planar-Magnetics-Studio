"""Offline tests of native Maxwell report and field extraction for the matched rings."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parent
N = runpy.run_path(str(ROOT/'native.py'))
M = runpy.run_path(str(ROOT/'06_run_mesh_study.py'))
READ = M['read_control']
SOLUTION = 'Setup1 : LastAdaptive'


class Calculator:
    def __init__(self, rz):
        self.rz = rz
        self.exprs = {}
        self.stack = []
        self.no_dot = self.no_volume = self.generic = False
        self.failed = None
        self.heat_gain = 1

    def CalcStack(self, operation):
        assert operation == 'clear'
        self.stack.clear()

    def EnterQty(self, qty): self.stack.append(qty)
    def EnterSurf(self, name): self.stack.append(('S',name))
    def EnterVol(self, name): self.stack.append(('V',name))
    def EnterVector(self, vector): self.stack.append(vector)

    def CalcOp(self, operation):
        if operation == 'Dot':
            if self.no_dot:
                raise ValueError('No Dot')
            assert self.stack.pop() == ([0,1,0] if self.rz else [1,0,0])
            operation = 'ScalarY' if self.rz else 'ScalarX'
        if operation == 'RZIntegrate' and self.generic:
            raise ValueError('Legacy')
        self.stack.append(operation)

    def AddNamedExpression(self, name, kind):
        assert kind == 'Fields' and not self.rz
        self.exprs[name] = self.stack[:]

    def CopyNamedExprToStack(self, name): self.stack = self.exprs[name][:]
    def DeleteNamedExpr(self, name): del self.exprs[name]

    def ClcEval(self, solution, options):
        assert solution == SOLUTION and options == ['Freq:=','500000Hz','Phase:=','0deg']

    def value(self, stack):
        select, label = stack[-2]
        layer = int(label[-2:])
        if self.failed == layer:
            raise ValueError('Missing')
        if select == 'V':
            if self.no_volume: raise ValueError('No volume')
            assert stack == ['OhmicLoss', ('V','Foil_L%02d'%layer),
                             'RZIntegrate' if self.rz and not self.generic else 'Integrate']
            return layer*.001*self.heat_gain
        assert label == (('Foil_' if self.rz else 'Section_')+'L%02d'%layer)
        assert stack[:2] == ['J','ScalarY' if self.rz else 'ScalarX'] and stack[-1]=='Integrate'
        return (layer*.1 if stack[2]=='Real' else -.2)*(1 if self.rz else -1)

    def GetTopEntryValue(self,solution,options):
        self.ClcEval(solution,options)
        v = self.value(self.stack)
        if self.stack[0] == 'J':
            return ['%.15g mA'%(1000.*v)]
        return ['%.15g µW'%(1.e6*v)]


class ReadControl(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.missing = self.bare_only = self.no_pass = False
        self.freq = 500000
        self.rows = []
        self.layers = [1,2,3,4,8,9,10,11]
        self.design = d = MagicMock()
        d.GetSolutionType.return_value = 'AC Magnetic'
        d.GetName.return_value = 'Maxwell;Study'
        d.GetGeometryMode.return_value='about Z'
        e = d.SetActiveEditor.return_value
        e.GetModelUnits.return_value = 'mm'
        e.GetActiveCoordinateSystem.return_value='Global'
        self.r = r = MagicMock()
        r.GetAvailableReportTypes.return_value = ['AC Magnetic','Fields']
        r.GetAvailableSolutions.return_value = [SOLUTION, 'Setup1 : AdaptivePass']
        r.GetAllCategories.return_value = ['Loss']
        r.GetAllQuantities.return_value = ['SolidLoss']
        r.GetSolutionDataPerVariation.side_effect=self.report
        self.boundary = b = MagicMock()
        b.GetExcitations.return_value = [v for i in self.layers for v in
                                         ('Source_L%02d'%i,'Winding Group')]
        a = MagicMock()
        a.GetSetups.return_value=['Setup1']
        self.calc=Calculator(True)
        d.GetModule.side_effect={'BoundarySetup':b,'AnalysisSetup':a,
                                 'ReportSetup':r,'FieldsReporter':self.calc}.__getitem__

    def report(self,kind,solution,context,families,expressions):
        axis = families[0][:-2]
        if context and self.bare_only: return []
        expr, = expressions
        row=MagicMock()
        row.IsDataComplex.return_value=False
        if axis=='Pass':
            if self.no_pass: return []
            assert solution=='Setup1 : AdaptivePass' and expr=='SolidLoss'
            row.GetSweepValues.return_value=[2,1]
            row.GetRealDataValues.return_value=[sum(self.layers)*.001, .05]
        else:
            assert axis=='Freq' and solution==SOLUTION
            row.GetSweepValues.return_value=[self.freq]
            if kind=='Fields':
                if self.missing: return []
                assert families[-2:]==['Phase:=',['0deg']]
                watts = self.calc.value(self.calc.exprs[expr])
            else:
                watts = (.001*sum(self.layers) if expr=='SolidLoss'
                         else .001*int(expr[-3:-1]))
            row.GetRealDataValues.return_value=[watts]
        self.rows.append(row)
        return [row]

    def read(self,exp):
        self.calc.rz=(exp<8)
        self.design.GetDesignType.return_value = 'Maxwell 2D' if exp<8 else 'Maxwell 3D'
        return READ(self.design,dict(design='Study',experiment=exp,layers=self.layers),N,self.logs.append)

    def good(self,exp):
        record=self.read(exp)
        self.assertFalse(record['flags'],self.logs)
        self.assertAlmostEqual(record['total_mW'],sum(self.layers))
        self.assertEqual(len(record['history_mW']),2)
        self.assertEqual(record['history_mW'][0],[1,50])
        for j,n in enumerate(self.layers):
            self.assertAlmostEqual(record['foil_mW'][j],n)
            amp=complex(*record['currents'][j])
            self.assertAlmostEqual(amp,complex(.1*n,-.2))
        self.assertFalse(self.calc.exprs)
        self.assertFalse(self.calc.stack)
        for row in self.rows:
            row.ReleaseData.assert_called_once_with()
        self.design.Analyze.assert_not_called()
        self.design.Save.assert_not_called()
        return record

    def test_applied_layers_axis_phase_units_and_3d_sign(self):
        for layers in ([1,2,3,4,8,9,10,11], list(range(1,9))):
            self.layers=layers
            self.boundary.GetExcitations.return_value = [v for i in layers for v in
                                                         ('Source_L%02d'%i,'Winding Group')]
            for exp in (6,7,8):
                with self.subTest(exp=exp, layers=layers):
                    self.good(exp)

    def test_component_fallback_bare_context_and_calc(self):
        self.calc.no_dot = self.bare_only = self.missing = True
        self.good(6)
        self.good(8)

    def test_generic_heat_requires_closure(self):
        self.calc.generic=True
        self.good(7)
        self.calc.heat_gain=2
        data=self.read(7)
        self.assertEqual(data['foil_mW'],[None]*8)
        self.assertTrue(data['flags'])

    def test_winding_heat_by_name(self):
        self.calc.no_volume = True
        self.r.GetAllQuantities.return_value += ['SolidLoss(Source_L%02d)'%j for j in reversed(self.layers)]
        data=self.good(6)
        self.assertEqual(data['heat_source'][-1],'SolidLoss(Source_L11)')

    def test_partial_missing(self):
        self.calc.failed=8
        self.no_pass=True
        for exp in (6,8):
            data=self.read(exp)
            for k in ('foil_mW','currents'):
                self.assertIsNone(data[k][4])
                self.assertEqual(data[k].count(None),1)
            self.assertEqual(data['history_mW'],[])
            self.assertTrue(data['flags'])
            self.assertFalse(self.calc.exprs)

    def test_winding_heat_when_field_module_is_missing(self):
        self.r.GetAllQuantities.return_value += ['SolidLoss(Source_L%02d)'%i for i in self.layers]
        modules = self.design.GetModule.side_effect
        self.design.GetModule.side_effect = lambda name: None if name == 'FieldsReporter' else modules(name)
        result = self.read(8)
        for value, expected in zip(result['foil_mW'], self.layers):
            self.assertAlmostEqual(value, expected)
        self.assertEqual(result['currents'], [None]*8)
        self.assertTrue(result['flags'])

    def test_no_native_total_at_another_frequency(self):
        self.freq = 400000
        result = self.read(6)
        self.assertIsNone(result['total_mW'])
        for value, expected in zip(result['foil_mW'], self.layers):
            self.assertAlmostEqual(value, expected)
        self.assertTrue(result['flags'])

    def test_require_winding_on_each_physical_foil(self):
        self.boundary.GetExcitations.return_value[-2] = 'Source_L07'
        with self.assertRaises(ValueError):
            self.read(7)

    def test_scalar_units_and_invalid_samples(self):
        fields = MagicMock()
        for text, expected in [(' -45e-3 ', -.045), ('1.25 mW', .00125), ('1.0 W', 1),
                               ('+1.0 μW', 1.e-6), ('1.0 µW', 1.e-6), ('-.50E3 nW', -5.e-7)]:
            with self.subTest(text=text):
                fields.GetTopEntryValue.return_value = [text]
                self.assertAlmostEqual(M['cr_scalar'](fields, 'W', SOLUTION), expected, places=14)
        for values in [[], ['1', '2'], ['1.2 mA'], ['1 W/m'], ['NaN'], ['inf'], ['1e999 W']]:
            with self.subTest(values=values):
                fields.GetTopEntryValue.return_value = values
                with self.assertRaises(ValueError):
                    M['cr_scalar'](fields, 'W', SOLUTION)

    def test_reject_xy(self):
        self.design.GetGeometryMode.return_value='XY'
        with self.assertRaises(ValueError): self.read(6)

class ControlChecks(unittest.TestCase):
    def setUp(self):
        self.spec = dict(experiment=6, passes=8, weight=None, **M['REFERENCE']['X02'])
        self.current = [complex(*v) for v in self.spec['currents']]
        # Deliberately independent of the target. READ certifies extraction only.
        self.data = dict(total_mW=36., foil_mW=list(range(1,9)),
                         history_mW=[[n,36.] for n in range(1,9)], flags=[])

    def check(self, currents):
        self.data['currents'] = [[x.real,x.imag] for x in currents]
        return M['grade']({}, self.spec, self.data)

    def test_one_global_phase_preserves_raw_and_rejects_one_reversed_foil(self):
        for rotation in (-1., 1j, .6-.8j):
            rotated = [rotation*x for x in self.current]
            result = self.check(rotated)
            self.assertEqual(result['status'], 'READ', result['issues'])
            self.assertLess(result['max_drive_error_A'], 1e-12)
            self.assertEqual([complex(*x) for x in self.data['currents']], rotated)
            for aligned, target in zip(result['aligned_A'], self.current):
                self.assertAlmostEqual(complex(*aligned), target)
            rotated[-1] *= -1.
            self.assertEqual(self.check(rotated)['status'], 'REVIEW')

    def test_reject_rms_scaling_and_wrong_phase_convention(self):
        for readings in ([x/2**.5 for x in self.current], [x.conjugate() for x in self.current]):
            self.assertEqual(self.check(readings)['status'], 'REVIEW')

    def test_reject_power_factor_error_missing_pass_or_drift(self):
        for update in [dict(foil_mW=[.5*x for x in range(1,9)]),
                       dict(history_mW=self.data['history_mW'][1:]),
                       dict(history_mW=[[n,35. if n == 6 else 36.] for n in range(1,9)]),
                       dict(history_mW=[[n,36.1] for n in range(1,9)])]:
            with self.subTest(update=update):
                original = self.data
                self.data = dict(original, **update)
                self.assertEqual(self.check(self.current)['status'], 'REVIEW')
                self.data = original


if __name__=='__main__':
    unittest.main()
