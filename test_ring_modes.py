"""Regression and independent physical checks for finite-return ring currents."""
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import load_design, TRANSFORMER
from planar_magnetics_field_geometry import build_geometry


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class RingModesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from planar_magnetics_core_flux import joint_midplane_mm
        design = load_design(TRANSFORMER)
        cls.geometry = build_geometry(design.geometry, design.stack, design.core, design.material)
        cls.joint = joint_midplane_mm(cls.geometry)

    def test_projection_rejects_mean_and_respects_the_physical_joint(self):
        from planar_magnetics_ring_modes import _trace
        r = np.linspace(.004, .009, 13)
        z = (self.joint + np.linspace(-1.5, 1.5, 9))*.001

        def potential(points):
            height, y, x = points
            return 4. * np.hypot(x, y) + height*np.cos(4*np.arctan2(y, x))

        coeff = _trace(self.geometry, r, z, [potential], 8)
        np.testing.assert_allclose(coeff[[0, 2, 3, 4, 5, 6, 7]], 0., atol=2.e-13)
        np.testing.assert_allclose(coeff[1, :len(z)-2, 0],
                                   z[1:-1]*1.e3 - self.joint, atol=2.e-13)
        np.testing.assert_allclose(coeff[1, -len(r):, 0], 1.5, atol=2.e-13)

    def test_mode_flux_continuity_scale_law_and_independent_copper_integrals(self):
        from planar_magnetics_ring_modes import _assemble, _condense

        def solve(scale):
            r = np.linspace(3., 9., 16)*1.e-3*scale
            z = np.linspace(0., 2., 18)*1.e-3*scale
            layer = np.zeros((15, 17), int)
            layer[1:-1, 3:7] = 1
            layer[1:-1, 9:13] = 2
            omega = 2*np.pi*500.e3/scale**2
            matrix, wall, forms, _ = _assemble(r, z, 2, layer, 2.e-8, omega)
            values = np.zeros((len(wall), 2))
            values[-len(r):, 0] = np.linspace(0., 1., len(r))
            values[:len(z)-2, 1] = np.sin(np.pi*z[1:-1]/z[-1])
            impedance, h = _condense(matrix, wall, values)
            np.testing.assert_allclose(impedance, impedance.T, atol=1.e-13)
            self.assertGreater(np.linalg.eigvalsh(impedance.real).min(), 0.)
            total = np.zeros_like(impedance)
            for i, (curl, labels, resistance) in enumerate(forms):
                currents = curl @ h
                region = labels.ravel()
                np.testing.assert_allclose(currents[region == 0], 0., atol=1.e-12)
                for foil in (1, 2):
                    part = currents[region == foil]
                    if i == 0:
                        # The azimuthal current integrated over a cross-section
                        # is zero separately on each ring at every angle.
                        np.testing.assert_allclose(part.sum(axis=0), 0., atol=1.e-12)
                    weighted = part * np.sqrt(np.pi*resistance.ravel()[region == foil, None])
                    total += weighted.conj().T @ weighted
            np.testing.assert_allclose(total, impedance.real, atol=1.e-13)
            return impedance

        # At fixed thickness/skin-depth ratio, all impedances scale as 1/s.
        np.testing.assert_allclose(solve(2.)*2., solve(1.), rtol=1.e-9, atol=1.e-13)

    def test_secondary_against_independent_prismatic_return(self):
        # The separate 07 solve uses a conforming exterior prismatic mesh
        # (0.25 mm), a centered half-stack and even orders through m=48.
        # Inputs are geometry and drive only. Its symmetric six foil heat
        # values run from the top to the center of the 11-sheet stack.
        from planar_magnetics_foil_prediction import predict_foils
        d = load_design(TRANSFORMER)
        rows = predict_foils(d.geometry, d.plan, d.stack, core=d.core, mat=d.material,
                             frequency_hz=5.e5, temp_C=100., drive="S1", peak_A=1.)
        heat = 1000*np.array([row["loss_mW"] for row in rows])
        independent = np.array([1140.507871, 170.006089, 159.040931,
                                66.458506, 68.633509, 52.408007])
        np.testing.assert_allclose(heat[:6], independent, rtol=.05)
        np.testing.assert_allclose(heat.sum(), 2*independent.sum()-independent[-1], rtol=.02)
        current = [complex(r["real_A_peak"], r["imag_A_peak"]) for r in rows[:6:2]]
        np.testing.assert_allclose(current, [.71856683+.12914699j, .18971780-.09992587j,
                                             .09171537-.02922112j], rtol=.03)

    def test_complete_ring_problem_conserves_power_and_reflection(self):
        from planar_magnetics_field import solve_foils
        from planar_magnetics_toolkit import _rho_cu
        sol = solve_foils(self.geometry, 5.e5, _rho_cu(100.)*.001, core_mesh="standard")
        z = sol.impedance
        heat = sol.region_resistance
        spaces = sol.spacer_inductance_H
        np.testing.assert_allclose(heat.sum(axis=0), z.real, atol=1.e-11)
        np.testing.assert_allclose(z, z.T, atol=1.e-12)
        np.testing.assert_allclose(heat, heat[::-1, ::-1, ::-1], rtol=1.e-7, atol=1.e-11)
        np.testing.assert_allclose(spaces, spaces[::-1, ::-1, ::-1], rtol=1.e-7, atol=1.e-16)
        self.assertGreater(np.linalg.eigvalsh(heat).min(), -1.e-13)
        self.assertGreater(np.linalg.eigvalsh(spaces).min(), -1.e-17)
        self.assertGreater(np.linalg.eigvalsh(z.imag/(2*np.pi*5.e5) - spaces.sum(axis=0)).min(), -1.e-16)
        self.assertFalse(heat.flags.writeable)
        self.assertFalse(spaces.flags.writeable)


if __name__ == "__main__":
    unittest.main()
