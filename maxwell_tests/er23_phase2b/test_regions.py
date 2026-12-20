"""Offline tests for the calculator call order and a uniform-J annulus.
Run with Python 3 outside AEDT. The fake field data exercise wiring only.
"""
import math
import unittest

import regions

SIGMA = 44130128.1
J_PEAK = 2.5e6
AREA = math.pi * (9.525**2 - 4.475**2)
BODY = 'Foil_L11'
CENTER = -.985


def area_under(radius, y):
    t = max(-radius, min(y, radius))
    return t * math.sqrt(radius**2 - t**2) + radius**2 * (math.asin(t/radius)+math.pi/2.)


class FakeAEDT(object):
    def __init__(self, fail=None):
        self.fail = fail
        self.boxes = {}
        self.expressions = set()
        self.items = []
        self.released = 0
        self.strips = []

    def SetActiveEditor(self, editor):
        assert editor == '3D Modeler'
        return self

    def GetActiveCoordinateSystem(self):
        return 'Global'

    def GetModelUnits(self):
        return 'mm'

    def GetObjectsInGroup(self, group):
        return {'Solids': [BODY], 'Non Model': list(self.boxes)}[group]

    def GetModule(self, module):
        assert module in ('FieldsReporter', 'ReportSetup')
        return self

    def CreateBox(self, params, attrs):
        attrs = dict(zip(attrs[1::2], attrs[2::2]))
        assert attrs['Flags:='] == 'NonModel#'
        assert attrs['PartCoordinateSystem:='] == 'Global'
        assert all(v.endswith('mm') for v in params[2::2])
        self.boxes[attrs['Name:=']] = dict(zip(params[1::2], [float(s[:-2]) for s in params[2::2]]))

    def Delete(self, args):
        del self.boxes[args[2]]

    def CalcStack(self, op):
        assert op == 'clear'
        self.items = []

    def EnterQty(self, name):
        self.items.append(name)

    def EnterVol(self, name):
        self.items.append(name)

    def CalcOp(self, name):
        self.items.append(name)

    def AddNamedExpression(self, name, kind):
        assert kind == 'Fields'
        self.expressions.add(name)

    def DeleteNamedExpr(self, name):
        self.expressions.remove(name)

    def GetSolutionDataPerVariation(self, kind, solution, context, families, expressions):
        assert (kind, solution, context, families) == (
            'Fields', 'Setup1 : LastAdaptive', [], ['Freq:=', ['All'], 'Phase:=', ['0deg']])
        assert list(self.expressions) == expressions
        assert self.items[:6] == ['J', 'J', 'Conj', 'Dot', 'Real', BODY]
        assert self.items[-1] == 'Integrate'
        if self.boxes:
            assert self.items[6:8] == ['Domain', next(iter(self.boxes))]
            box = self.boxes[self.items[7]]
            x, y, z = [box[a+'Position:='] for a in 'XYZ']
            dx, dy, dz = [box[a+'Size:='] for a in 'XYZ']
            assert x < -9.525 and x+dx > 9.525
            assert z < CENTER-.035 and z+dz > CENTER+.035
            self.strips.append((y, y+dy, dz))
            self.value = sum(k * (area_under(r, y+dy)-area_under(r, y))
                             for k, r in [(1, 9.525), (-1, 4.475)])
            if y > 0.:
                if self.fail == 'missing':
                    raise RuntimeError('fixture with no north data')
                if self.fail == 'closure':
                    self.value *= 1.5
        else:
            assert len(self.items) == 7
            self.value = AREA
        return [self]

    def GetSweepValues(self, key, si):
        assert key == 'Freq' and si is True
        return [450000.] if self.fail == 'freq' else [500000.]

    def GetRealDataValues(self, expr, si):
        assert expr in self.expressions and si is True
        if self.fail == 'nan':
            return [float('nan')]
        return [self.value * .070e-9 * J_PEAK**2]

    def IsDataComplex(self, expr):
        return self.fail == 'complex'

    def GetImagDataValues(self, expr, si):
        return [1.]

    def ReleaseData(self):
        self.released += 1


class Regions(unittest.TestCase):
    def run_measure(self, fail=None, center=CENTER):
        design = FakeAEDT(fail)
        result = regions.measure(design, BODY, SIGMA, lambda s: None, center)
        self.assertFalse(design.boxes or design.items or design.expressions)
        return design, result

    def test_heat_and_geometry(self):
        for center in [None, CENTER]:
            d, r = self.run_measure(center=center)
            self.assertEqual([], r['flags'])
            self.assertEqual(4, d.released)
            self.assertEqual(3, len(d.strips))
            for y0, y1, dz in d.strips:
                self.assertAlmostEqual(2.2 if center is None else .16, dz)
            self.assertAlmostEqual(AREA * .070e-9 * J_PEAK**2 * 500./SIGMA, r['whole_mW'])
            self.assertAlmostEqual(29.40276, r['exposed_pct'], places=4)
            self.assertAlmostEqual(r['north_mW'], r['south_mW'])
            self.assertAlmostEqual(0., r['closure_pct'])
            self.assertAlmostEqual(0., r['asymmetry_pct'])

    def test_no_synthetic_data(self):
        d, r = self.run_measure('missing')
        self.assertEqual(3, d.released)
        self.assertTrue(r['flags'])
        self.assertIsNone(r['north_mW'])
        self.assertIsNone(r['exposed_pct'])
        self.assertIsNone(r['closure_pct'])
        self.assertGreater(r['covered_mW'], 0.)
        self.assertGreater(r['south_mW'], 0.)

    def test_inconsistent_integrals(self):
        d, r = self.run_measure('closure')
        self.assertEqual(2, len(r['flags']))
        self.assertGreater(r['closure_pct'], 1.)
        self.assertGreater(r['asymmetry_pct'], 5.)

    def test_bad_data(self):
        for fail in ['freq', 'nan', 'complex']:
            d, r = self.run_measure(fail)
            self.assertEqual(1, d.released)
            self.assertIsNone(r['whole_mW'])
            self.assertTrue(r['flags'])


if __name__ == '__main__':
    unittest.main()
