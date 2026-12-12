"""Regression checks for the 2D copper-loss solver on physical winding ports."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


@unittest.skipUnless(importlib.util.find_spec("scipy"), "2D winding field requires SciPy")
class WindingFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transformer = load_design(TRANSFORMER)
        cls.ac = cls.transformer.matrix(500)

    def test_each_turn_obeys_kcl_for_each_port_excitation(self):
        report = self.ac
        currents = np.asarray(report["sheet_current_real"]) + 1j * np.asarray(report["sheet_current_imag"])
        indices = report["active_layer_indices"]
        stack = self.transformer.stack
        self.assertEqual(len(indices), len(stack.layer_windings))
        for port, winding in enumerate(self.transformer.plan.windings):
            for turn in range(1, winding.turns + 1):
                layers = [j for j, i in enumerate(indices)
                          if stack.layer_windings[i] == winding.name and stack.layer_turns[i] == turn]
                self.assertEqual(len(layers), winding.parallel)
                required = np.eye(len(self.transformer.plan.windings))[port]
                np.testing.assert_allclose(currents[layers].sum(axis=0), required, atol=1e-8)
        # The net secondary current is zero for column 0. The nonzero individual
        # sheet currents expose circulation in the interleaved secondary.
        secondary = [j for j, i in enumerate(indices) if stack.layer_windings[i] == "S1"]
        self.assertGreater(np.max(abs(currents[secondary, 0])), 0.02)

    def test_region_powers_and_reciprocity_for_complex_drive(self):
        report = self.ac
        r = np.asarray(report["R_ohm"])
        names = report["names"]
        np.testing.assert_allclose(r, r.T, atol=1e-10)
        self.assertGreater(np.linalg.eigvalsh(r)[0], 0.0)
        regions = {name: np.asarray(report["regions_ohm"][name])
                   + 1j * np.asarray(report["regions_imag_ohm"][name]) for name in names}
        np.testing.assert_allclose(sum(regions.values()), r, atol=1e-8)
        # Reactive inter-sheet currents can shift where heat is dissipated when
        # the external currents are in quadrature, even if total heat is equal.
        self.assertGreater(max(abs(h.imag).max() for h in regions.values()), 1e-8)
        drive = np.array([0.8 + 0.4j, -0.6 + 1.4j])
        losses = pm.matrix_copper_loss(report, dict(zip(names, drive)))
        for name, h in regions.items():
            np.testing.assert_allclose(h, h.T.conj(), atol=1e-10)
            self.assertGreaterEqual(np.linalg.eigvalsh(h)[0], -1e-10)
            expected = np.vdot(drive, h @ drive).real
            self.assertAlmostEqual(expected, losses["windings"][name]["P_W"], places=9)
        total = sum(losses["windings"][name]["P_W"] for name in names)
        self.assertAlmostEqual(total, losses["P_W"], places=9)

    def test_port_permutation_preserves_terminal_and_regional_physics(self):
        tr = self.transformer
        order = list(reversed(tr.plan.windings))
        swapped = replace(tr, plan=replace(tr.plan, windings=order)).matrix(500)
        self.assertEqual(tuple(swapped["names"]), tuple(reversed(self.ac["names"])))
        for field in ("R_ohm", "L_field_H"):
            np.testing.assert_allclose(np.asarray(swapped[field])[::-1, ::-1],
                                       self.ac[field], rtol=1e-6, atol=1e-11)
        for name in self.ac["names"]:
            for key in ("regions_ohm", "regions_imag_ohm"):
                np.testing.assert_allclose(np.asarray(swapped[key][name])[::-1, ::-1],
                                           self.ac[key][name], rtol=1e-6, atol=1e-10)

    def test_concentrated_gap_increases_resistance_with_series_sheets(self):
        coil = load_design(INDUCTOR, six_series=True)
        gapped = coil.matrix(500)
        ungapped = replace(coil, gap_mm=0.0).matrix(500)
        for solution in (gapped, ungapped):
            np.testing.assert_allclose(solution["sheet_current_real"], np.ones((6, 1)), atol=1e-9)
            np.testing.assert_allclose(solution["sheet_current_imag"], 0, atol=1e-9)
        # The measured ratio is ~4.52. This guards against accidentally using
        # a spatially uniform MMF return or dropping the discrete gap.
        self.assertGreater(gapped["R_ohm"][0][0] / ungapped["R_ohm"][0][0], 2)
        self.assertLess(gapped["L_field_H"][0][0], ungapped["L_field_H"][0][0])

    def test_three_ports_and_a_blank_layer(self):
        design = load_design(INDUCTOR)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                              pm.Winding("S1", "secondary", 1),
                                              pm.Winding("S2", "secondary", 1, 2)])
        stack = replace(design.stack, layer_windings=["P1", "S2", "-", "S1", "S2", "P1"],
                        layer_turns=[1, 1, None, 1, 1, 2])
        report = replace(design, plan=plan, stack=stack).matrix(500)
        self.assertEqual(tuple(report["active_layer_indices"]), (0, 1, 3, 4, 5))
        self.assertEqual(tuple(report["names"]), ("P1", "S1", "S2"))
        r = np.array(report["R_ohm"])
        self.assertEqual(r.shape, (3, 3))
        self.assertGreater(np.linalg.eigvalsh(r)[0], 0.)
        i = np.array(report["sheet_current_real"]) + 1j * np.array(report["sheet_current_imag"])
        np.testing.assert_allclose(i[1] + i[3], [0, 0, 1], atol=1e-8)

    def test_dc_and_low_frequency_limits_of_parallel_network(self):
        tr = self.transformer
        low = tr.matrix(1e-4)  # 0.1 Hz
        r_dc = np.diag([self.ac["R_dc_ohm"][name] for name in self.ac["names"]])
        r_low = np.asarray(low["R_ohm"])
        np.testing.assert_allclose(r_dc, r_low, rtol=5e-5, atol=1e-9)
        self.assertLess(r_dc[0, 0], self.ac["R_ohm"][0][0])
        self.assertLess(r_dc[1, 1], self.ac["R_ohm"][1][1])


class ReturnGeometryTests(unittest.TestCase):
    def test_angular_ferrite_fractions_preserve_the_exported_cross_sections(self):
        from planar_magnetics_field_geometry import build_geometry
        design = load_design(INDUCTOR)
        g = build_geometry(design.geometry, design.stack, design.core, design.material)
        # Integrate effective ferrite area on rings. The geometry for an ER
        # winding plane contains one round pole and two physical return legs.
        dr = max(g.radial_breaks_mm) / 2400
        r = (np.arange(2400) + 0.5) * dr

        def integrated_area(z):
            fraction = (g.permeability(r, z) - 1) / (g.mu_r - 1)
            return (2 * np.pi * r * dr * fraction).sum()

        def polygon_area(p):
            x, y = np.asarray(p).T
            return abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2

        self.assertAlmostEqual(integrated_area(np.mean(g.plate_z_mm[0])),
                               polygon_area(g.plate_polygon_mm), delta=0.15)
        pole_and_legs = np.pi * g.pole_radius_mm**2 + 2 * polygon_area(g.one_leg_polygon_mm)
        self.assertAlmostEqual(integrated_area(np.mean(g.pole_z_mm[0])), pole_and_legs, delta=0.15)

    def test_er_and_i_plate_preserve_center_gap_and_return_bondline(self):
        from planar_magnetics_field_geometry import build_geometry
        from planar_magnetics_studio import CORE_LIBRARY
        design = load_design(INDUCTOR)
        core = next(core for key, core in CORE_LIBRARY.items() if key.startswith("EIR 23"))
        shape = pm.derive(core, pm.Margins())
        g = build_geometry(shape, design.stack, core, design.material, gap_mm=0.25, t_adh_um=35)
        self.assertEqual(len(g.pole_z_mm), 1)
        self.assertEqual(len(g.plate_z_mm), 2)
        upper_plate_bottom = g.plate_z_mm[1][0]
        self.assertAlmostEqual(upper_plate_bottom - g.leg_z_mm[0][1], .035, places=10)
        self.assertAlmostEqual(upper_plate_bottom - g.pole_z_mm[0][1], .285, places=10)


if __name__ == "__main__":
    unittest.main()
