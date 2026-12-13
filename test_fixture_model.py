"""Maxwell closure geometry, skin factors, and terminal-referred copper accounting."""

import math
import unittest

import numpy as np

import planar_magnetics_fixture as fixture
import planar_magnetics_toolkit as pm
from benchmark_winding_field import TRANSFORMER, load_design


class ClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(TRANSFORMER)
        _, cls.vias, cls.meta = pm.assemble_stack3d(cls.design.geometry, cls.design.plan, cls.design.stack)

    def closures(self, hz):
        return fixture.closure_resistances(self.design.geometry, self.design.plan, self.meta, hz, 100)

    def test_cross_sections_and_series_lengths_match_ports(self):
        results = self.closures(0.)
        for name, row in results.items():
            ends = [v.angle_deg for v in self.vias if v.winding == name and v.kind in ('in', 'out')]
            angle = math.radians(abs(ends[1] - ends[0]))
            R, a, t = self.meta['via_ring_r'], self.meta['via_cyl_r'], .32
            rho = pm._rho_cu(100)
            self.assertAlmostEqual(row['arc_between_axes_mm'], R * angle)
            self.assertAlmostEqual(row['arc_dc_ohm'], rho * angle / (t * math.log((R+a)/(R-a))))
            self.assertAlmostEqual(row['pins_dc_ohm'], 2 * rho * .98 / (math.pi * a**2))
            self.assertAlmostEqual(row['R_ohm'], row['arc_dc_ohm'] + row['pins_dc_ohm'])
        self.assertGreater(self.closures(500e3)['S1']['R_ohm'], results['S1']['R_ohm'])

    def test_round_wire_matches_bessel_reference_from_dc_to_surface_current(self):
        # Precomputed independently from the scaled complex Bessel functions.
        samples = [(0, 1.), (.5, 1.0013007285557947), (1, 1.0204923888556228),
                   (10, 5.259301857510798), (100, 50.2509374374103),
                   (100.1, 50.30093650103531), (500, 250.25018749950613)]
        for r_delta, target in samples:
            self.assertAlmostEqual(fixture._round_skin_factor(r_delta) / target, 1.0, places=8)

    def test_short_and_nontrivial_regional_heats_reconcile(self):
        matrix = self.design.matrix(500, solver='layers')
        old_r = np.array(matrix['R_ohm']).copy()
        closures = self.closures(500e3)
        report = fixture.shorted_copper_comparison(matrix, 'P1', 'S1', closures)
        short, loss = report['short'], report['loss']
        self.assertAlmostEqual(short['R_ohm'], loss['P_total_W'])
        self.assertAlmostEqual(sum(row['P_total_W'] for row in loss['windings'].values()), loss['P_total_W'])
        row = loss['windings']['S1']
        self.assertAlmostEqual(row['P_arc_W'], abs(short['current_ratio'])**2 * closures['S1']['arc_ohm'])
        self.assertAlmostEqual(row['P_pins_W'], abs(short['current_ratio'])**2 * closures['S1']['pins_ohm'])
        np.testing.assert_array_equal(old_r, matrix['R_ohm'])
        zero_secondary = fixture.copper_loss_comparison(matrix, {'P1': 1j, 'S1': 0.}, closures)
        self.assertEqual(zero_secondary['windings']['S1']['P_fixture_W'], 0.)
        self.assertGreater(zero_secondary['windings']['S1']['P_pcb_W'], 0.)
        for bad in ({'P1': closures['P1']}, self.closures(400e3)):
            with self.assertRaises(ValueError):
                fixture.shorted_copper_comparison(matrix, 'P1', 'S1', bad)


if __name__ == '__main__':
    unittest.main()
