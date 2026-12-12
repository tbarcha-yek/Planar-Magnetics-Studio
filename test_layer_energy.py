"""Independent paper benchmark, energy identities, and Studio layer-network regressions."""
from dataclasses import replace
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_layer_energy import solve_layer_foils
import planar_magnetics_toolkit as pm


class CoupledLayerPhysicsTests(unittest.TestCase):
    def test_pniak_table_ii_at_300_khz(self):
        # Pniak et al., DOI 10.1109/TPEL.2022.3203515 (Tables I–II).
        # 58 MS/m copper and 100 mm core path are assumptions; the paper
        # gives rounded t/delta=1.6 and does not specify the mean core path.
        sigma, f_hz = 58e6, 300e3
        length, width, thick = 176e-3, 19.5e-3, 190e-6
        spacers = 1e-3 * np.array([.31, .22, .33, .22, .33, .22, .33, .22, .31])
        al = pm.MU0 * 310e-6 / (0.100 / 3000 + 180e-6)
        field = solve_layer_foils(length, width, thick, spacers, 1/sigma, f_hz, al,
                                  exterior_m=(5e-3, 5e-3))
        resistance = field.region_resistance.sum(axis=0)
        # Subtract just the core term to recover the paper's leakage energy;
        # the ideal 0-V short on B allows a small residual common MMF.
        leakage = field.impedance.imag / (2 * np.pi * f_hz) - al
        # Five primary series turns, secondary five foils in parallel referred
        # to the primary at a ratio of five. Thus 5 + 25/5 = 10 foil resistances.
        dc_ref = 10 * length / (sigma * width * thick)
        for stack, loss_ratio, leakage_nH in (
                ("ABABABABAB", 1.16, 12.1), ("ABBAABBAAB", 1.44, 24.6),
                ("AABBBAAABB", 2.53, 43.5), ("AAAAABBBBB", 11.0, 271.0)):
            with self.subTest(stack=stack):
                primary = np.array(list(stack)) == "A"
                sec = ~primary
                curr = np.ones(10, dtype=complex)
                z = field.impedance
                curr[sec] = -np.linalg.solve(z[np.ix_(sec, sec)], z[np.ix_(sec, primary)] @ curr[primary])
                loss = np.vdot(curr, resistance @ curr).real
                L = np.vdot(curr, leakage @ curr).real
                self.assertAlmostEqual(loss/dc_ref, loss_ratio, delta=loss_ratio * .012)
                self.assertAlmostEqual(L*1e9, leakage_nH, delta=leakage_nH * .005)

    def test_spacer_energy_matches_uniform_field_and_dc_internal_energy(self):
        w, length, thick = .01, .10, 70e-6
        gap, rho = .2e-3, 2.0e-8
        # For opposite 1-A currents the MMF in the gap is 1 A-turn,
        # and the field ramps linearly across each copper thickness at DC.
        expected_space = pm.MU0 * length * gap / w
        expected_internal = pm.MU0 * length * thick / (3*w)
        drive = np.array([1., -1.])
        for f in (0., 1e-8):
            field = solve_layer_foils(length, w, thick, [gap], rho, f, 8e-6,
                                      return_above=[.3, .7])
            np.testing.assert_allclose(drive @ field.spacer_inductance_H[0] @ drive, expected_space,
                                       rtol=1e-12, atol=0.)
            np.testing.assert_allclose(drive @ field.foil_inductance_H @ drive, expected_internal,
                                       rtol=1e-9)
            np.testing.assert_allclose(field.impedance.real, np.eye(2)*rho*length/w/thick,
                                       atol=1e-14)

    def test_thick_foil_limit_is_finite_and_passive(self):
        field = solve_layer_foils(.1, .012, 190e-6, [1e-5], 1.7e-8, 1e11, 5e-6,
                                  return_above=[.4, .6])
        self.assertTrue(np.isfinite(field.impedance).all())
        self.assertGreater(np.min(np.linalg.eigvalsh(field.impedance.real)), 0.)
        self.assertGreater(np.min(np.linalg.eigvalsh(field.impedance.imag)), 0.)

    def test_network_connects_parallel_foils_and_accounts_for_links_and_blanks(self):
        design = load_design(TRANSFORMER)
        stack = replace(design.stack, layer_windings=design.stack.layer_windings[:2] + ["-"]
                        + design.stack.layer_windings[2:],
                        layer_turns=design.stack.layer_turns[:2] + [None] + design.stack.layer_turns[2:])
        report = pm.ac_resistance_matrix(design.geometry, design.plan, stack, 5e5, 100.,
                                         core=design.core, mat=design.material, solver="layers")
        def gram(key, imag):
            return np.array(report[key]) + 1j*np.array(report[imag])
        currents = gram("sheet_current_real", "sheet_current_imag")
        heat = gram("foil_regions_ohm", "foil_regions_imag_ohm")
        foil_L = gram("foil_L_H", "foil_L_imag_H")
        space_L = gram("spacer_L_H", "spacer_L_imag_H")
        self.assertEqual(report["spacer_layer_pairs"][1], [1, 3])
        self.assertAlmostEqual(report["spacer_thickness_mm"][1],
                               2*stack.dielectric_mm + pm.CU_WEIGHTS_UM[stack.cu_weight]/1e3)
        np.testing.assert_allclose(space_L, space_L.swapaxes(-1, -2).conj())
        self.assertGreaterEqual(np.linalg.eigvalsh(space_L).min(), -1e-19)
        links = sum(np.array(report["via_regions_ohm"][n]) + 1j*np.array(report["via_regions_imag_ohm"][n])
                    for n in report["names"])
        np.testing.assert_allclose(heat.sum(axis=0) + links, report["R_ohm"], atol=1e-11)
        active = report["active_layer_indices"]
        for widx, winding in enumerate(design.plan.windings):
            for turn in range(1, winding.turns + 1):
                group = [j for j, k in enumerate(active) if
                         (stack.layer_windings[k], stack.layer_turns[k]) == (winding.name, turn)]
                np.testing.assert_allclose(currents[group].sum(axis=0), np.eye(2)[widx], atol=1e-10)
        secondary = [j for j,k in enumerate(active) if stack.layer_windings[k] == "S1"]
        self.assertGreater(np.max(np.abs(currents[secondary, 0])), 0.01)
        # With net ampere-turns cancelled, core + exterior window energy vanishes.
        drive = np.array([1., -2.5])
        internal = np.vdot(drive, (foil_L.sum(axis=0)+space_L.sum(axis=0)) @ drive).real
        np.testing.assert_allclose(internal, drive @ np.asarray(report["L_field_H"]) @ drive,
                                   rtol=1e-8, atol=1e-16)

    def test_single_foil_has_no_internal_spacers(self):
        field = solve_layer_foils(.07, .006, 70e-6, [], 1.7e-8, 500e3, 3e-6)
        self.assertEqual(field.spacer_inductance_H.shape, (0, 1, 1))
        self.assertGreater(field.impedance[0, 0].real, field.dc_resistance_ohm[0])


if __name__ == "__main__":
    unittest.main()
