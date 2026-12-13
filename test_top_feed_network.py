"""Checks for the top-pin reference plane of a Studio Maxwell export."""
from unittest import TestCase, mock
import unittest

import numpy as np

from benchmark_winding_field import load_design, TRANSFORMER
import planar_magnetics_toolkit as pm
from planar_magnetics_field_network import _port_currents, _winding_network, solve_winding_matrix


class BarrelLadderTests(TestCase):
    def test_two_parallel_sheets_with_both_pins_fed_above_the_stack(self):
        winding = pm.Winding("P1", "primary", 1, 2)
        plan = pm.WindingPlan("inductor", [winding])
        # Top face at relative z=3; sheets at 2 and 0. Each pin has a common
        # one-mm section, then another two mm carrying only the lower sheet.
        foils = [pm.CoilPlacement(i, "P1", 1, 0., z) for i, z in enumerate((2., 0.))]
        _, equal, loops, link, terminal = _winding_network(plan, foils, 3.)
        np.testing.assert_array_equal(link["P1"], np.zeros((2, 2)))
        np.testing.assert_array_equal(terminal["P1"], [[2., 2.], [2., 6.]])
        # 1 ohm per sheet and 0.1 ohm/mm barrels. The parallel paths are
        # 1 and 1.4 ohm downstream of the common 0.2 ohm.
        z = np.eye(2) + terminal["P1"] * .1
        amps = _port_currents(z, equal, loops)
        np.testing.assert_allclose(amps[:, 0], [7./12., 5./12.])
        np.testing.assert_allclose(equal.T @ z @ amps, .2 + 7./12.)

    def test_single_top_sheet_needs_zero_vertical_access(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 1)])
        foil = pm.CoilPlacement(0, "P1", 1, 0., .75)
        _, _, _, _, terminal = _winding_network(plan, [foil], .75)
        self.assertEqual(terminal["P1"][0, 0], 0.)


class TopFeedBenchTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(TRANSFORMER)
        d = cls.design
        cls.args = (d.geometry, d.plan, d.stack, 5e5, 100.)
        cls.options = {"core": d.core, "mat": d.material, "solver": "layers",
                       "mating": "ideal", "R_turn_dc": .003}

    def test_both_reference_planes_use_one_field_solve(self):
        from planar_magnetics_layer_energy import solve_layer_foils
        with mock.patch("planar_magnetics_layer_energy.solve_layer_foils", wraps=solve_layer_foils) as field:
            orig = solve_winding_matrix(*self.args, **self.options, include_top_feed=True)
            field.assert_called_once()
        top = orig["maxwell_top_board"]
        single = solve_winding_matrix(*self.args, **self.options, terminal_feed="maxwell_top")
        self.assertEqual(top["terminal_feed"], "maxwell_top")
        self.assertNotIn("maxwell_top_board", top)
        np.testing.assert_allclose(single["R_ohm"], top["R_ohm"])
        np.testing.assert_allclose(single["L_field_H"], top["L_field_H"])
        # The old factor also lumps terminal effects. Matched-board axial
        # barrel heat uses actual plating area on the links and terminals.
        g = self.design.geometry
        self.assertAlmostEqual(top["barrel_ohm_per_mm"], pm._rho_cu(100.) /
                               (g.vias_per_site * np.pi * (g.via_drill_mm - .035)*.035))
        self.assertAlmostEqual(orig["barrel_ohm_per_mm"] / top["barrel_ohm_per_mm"],
                               pm.VIA_ENTRY_FACTOR)
        self.assertGreater(np.max(abs(np.array(top["sheet_current_real"]) -
                                      np.array(orig["sheet_current_real"]))), .001)
        with self.assertRaisesRegex(ValueError, "terminal_feed"):
            solve_winding_matrix(*self.args, **self.options, terminal_feed="bottom")

    def test_complex_port_heat_partitions_and_kcl(self):
        result = solve_winding_matrix(*self.args, **self.options, terminal_feed="maxwell_top")
        drive = np.array([.23 + .9j, -2.3 - .29j])
        owners = np.array(self.design.stack.layer_windings)
        turns = np.array(self.design.stack.layer_turns)
        currents = (np.array(result["sheet_current_real"]) + 1j*np.array(result["sheet_current_imag"])) @ drive
        grams = np.array(result["foil_regions_ohm"]) + 1j*np.array(result["foil_regions_imag_ohm"])
        foil_heat = (drive.conj() @ grams @ drive).real
        total = 0.
        for j, name in enumerate(result["names"]):
            for turn in range(1, self.design.plan.windings[j].turns + 1):
                np.testing.assert_allclose(currents[(owners == name) & (turns == turn)].sum(), drive[j])
            def heat(kind):
                region = (np.array(result[kind + "_ohm"][name])
                          + 1j * np.array(result[kind + "_imag_ohm"][name]))
                return (drive.conj() @ region @ drive).real
            link, terminal = heat("link_via_regions"), heat("terminal_via_regions")
            self.assertGreaterEqual(link, 0.)
            self.assertGreaterEqual(terminal, 0.)
            self.assertAlmostEqual(link + terminal, heat("via_regions"))
            self.assertAlmostEqual(foil_heat[owners == name].sum() + link + terminal, heat("regions"))
            total += heat("regions")
        self.assertAlmostEqual(total, (drive.conj() @ result["R_ohm"] @ drive).real)


if __name__ == "__main__":
    unittest.main()
