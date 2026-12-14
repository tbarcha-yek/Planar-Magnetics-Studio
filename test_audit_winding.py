"""Cross-check field limits, power accounting and through-thickness coupling."""
from dataclasses import replace
import importlib.util
from types import SimpleNamespace
import unittest

import numpy as np

import planar_magnetics_toolkit as pm
from benchmark_winding_field import TRANSFORMER, load_design


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field calculations require SciPy")
class WindingAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = load_design(TRANSFORMER)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                               pm.Winding("S1", "secondary", 1)])
        stack = replace(base.stack, layer_windings=["P1", "-", "S1"],
                        layer_turns=[1, None, 1])
        cls.design = replace(base, plan=plan, stack=stack, gap_mm=0., adhesive_um=0.)
        cls.air = replace(cls.design, material={"A_L_model": "mu_i_chain", "mu_i": 1.})

    def test_air_reference_has_no_ferrite_boundary(self):
        # With mu_r=1 the matching part outlines have no magnetic influence.
        # One foil per winding and no links let the same circular turns be
        # compared to the full air field after a known DC substitution.
        rings = self.air.matrix(500, "rings")
        air = self.air.matrix(500, "2d", R_turn_dc=rings["R_turn_dc"])
        self.assertFalse(rings["model_parts"]["core_3d"])
        for key in ("L_field_H", "R_ohm"):
            np.testing.assert_allclose(rings[key], air[key], rtol=1.e-10, atol=1.e-14)
        self.assertFalse(self.air.matrix(500, "coupled")["model_parts"]["core_3d"])

    def test_dual_terminal_request_requires_device_base(self):
        from planar_magnetics_field_network import solve_winding_matrix
        d = self.design
        with self.assertRaisesRegex(ValueError, "include_top_feed"):
            solve_winding_matrix(d.geometry, d.plan, d.stack, 500.e3, 100.,
                                 terminal_feed="maxwell_top", include_top_feed=True)

    def test_angular_depth_order_by_direct_integration(self):
        from planar_magnetics_coupled import _angular_inductance
        # One spatial mode, unit Fourier weight. Evaluate the kernel for
        # two separated sheets and sum all reflected paths up to 20 bounces.
        # The first odd depth mode is positive toward the top of each foil.
        top, bottom = (5.e-4, 7.e-4), (1.e-4, 3.e-4)
        k = 1500.
        grid = np.array([k]), None, [0], [1], None
        g = SimpleNamespace(plate_z_mm=((-1., 0.), (1., 2.)), mu_r=6.)
        profiles = [("top", (np.ones((1, 1)),)), ("bottom", (np.ones((1, 1)),))]
        slices = [slice(0, 2), slice(2, 4)]
        t, weights = np.polynomial.legendre.leggauss(24)
        basis = .5*weights[:, None]*np.column_stack((np.ones_like(t), np.sqrt(3)*t))
        z_top = np.mean(top) + t*1.e-4
        z_bottom = np.mean(bottom) + t*1.e-4
        direct = np.exp(-k*abs(z_bottom[:, None] - z_top))
        reflected = np.zeros_like(direct)
        for first in (0, 1):
            image = z_top
            for bounce in range(20):
                plane = (first + bounce) % 2 * .001
                image = 2*plane - image
                reflected += (5/7)**(bounce+1) * np.exp(-k*abs(z_bottom[:, None] - image))
        for closed, kernel in ((1, direct), (0, direct + reflected)):
            matrix = _angular_inductance(profiles, slices, grid, [top, bottom], 2, g, closed)
            np.testing.assert_allclose(matrix[2:, :2], basis.T @ kernel @ basis,
                                       rtol=1.e-10, atol=1.e-13)

    def test_shorted_power_and_blank_spacer(self):
        for solver in ("layers", "2d", "rings", "coupled"):
            with self.subTest(solver=solver):
                report = self.design.matrix(500, solver, include_top_feed=solver != "rings")
                for terminal in [report] + ([report["maxwell_top_board"]] if solver != "rings" else []):
                    short = pm.shorted_winding_impedance(terminal, "P1", "S1")
                    z = np.asarray(terminal["R_ohm"]) + 2j*np.pi*5.e5*np.asarray(terminal["L_field_H"])
                    i = np.array([1., short["current_ratio"]])
                    np.testing.assert_allclose(z @ i, [short["Z_ohm"], 0.], atol=1.e-11)
                    profile = pm.stackup_field_profile(terminal, short["currents"])
                    loss = sum(row["P_W"] for row in profile["foils"])
                    loss += sum(profile["link_loss_W"].values())
                    self.assertAlmostEqual(loss, short["R_ohm"], delta=1.e-10)
                    self.assertEqual(len(profile["spacers"]), 1)
                    self.assertGreater(profile["spacer_energy_J"], 0.)
                    self.assertLessEqual(profile["spacer_energy_J"], .5*short["L_H"])


if __name__ == "__main__":
    unittest.main()
