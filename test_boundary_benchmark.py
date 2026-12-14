"""Independent checks of coupled barrels and PM_FWX_01 power accounting."""
import unittest
import importlib.util
import numpy as np

from benchmark_boundary import (
    JUMPER, LEADS_MW, OLD_SHEETS, OMEGA, PCB_MW, RINGS, TRANSFORMER, WALL, balanced_mw,
    lead_impedance, load_design, predict, reconstruct, short_z,
)
from planar_magnetics_barrels import partial_inductance, barrel_network
from types import SimpleNamespace
import planar_magnetics_toolkit as pm


class ReferenceTests(unittest.TestCase):
    def test_peak_drive_and_secondary_polarity(self):
        # Independent Balanced copper loss table rounded to six decimal watts.
        for z, mw in ((RINGS, 12.805), (WALL, 23.419), (JUMPER, 23.543)):
            self.assertAlmostEqual(balanced_mw(z), mw, delta=.0005)
            self.assertGreater(np.linalg.eigvalsh(z.real).min(), 0.)
            self.assertGreater(np.linalg.eigvalsh(z.imag).min(), 0.)

    def test_terminal_conditions_stay_distinct(self):
        # Port reversal changes both mutual signs and leaves the short invariant.
        reverse = np.diag([1., -1.])
        for z, nh in ((RINGS, 4.06254), (WALL, 74.71254), (JUMPER, 29.50266)):
            self.assertAlmostEqual(short_z(z), short_z(reverse @ z @ reverse))
            self.assertAlmostEqual(short_z(z).imag*1e9/OMEGA, nh, places=5)
        np.testing.assert_allclose(reconstruct(PCB_MW.sum(axis=1)),
                                   [[49.405516, 10.710872], [10.710872, 7.317528]])
        # Whole-field balanced heat is from the same solve as the wall matrix.
        whole = PCB_MW + LEADS_MW
        np.testing.assert_allclose(whole[-1], [10.444892, 12.973887], atol=1e-6)
        self.assertAlmostEqual(whole[-1].sum(), balanced_mw(WALL), delta=3e-6)
        # Single-drive meshes were solved independently.
        diff = reconstruct(whole.sum(axis=1))*1e-3 / WALL.real - 1
        self.assertTrue(.019 < np.max(abs(diff)) < .021)


class SegmentTests(unittest.TestCase):
    def test_floating_link_conserves_each_barrel(self):
        design = load_design(TRANSFORMER)
        d = design.geometry
        foils = [SimpleNamespace(turn=t, z_mm=2-t, rot_deg=2*t*pm.via_pitch_deg(d),
                                 winding="W") for t in (1, 2)]
        transform, paths, lengths, owners, _ = barrel_network(
            d, foils, {"chirality": "CW"}, [slice(0, 7), slice(7, 14)], False)
        self.assertEqual(owners, [("W", False)]*4)
        np.testing.assert_allclose(lengths, 1.)
        # One series amp plus independent differential currents at the link.
        x = np.linspace(.01, .15, transform.shape[1])
        x[:2] = 1.
        modes = transform @ x
        np.testing.assert_allclose(modes[4:7], -modes[8:11])
        np.testing.assert_allclose(paths @ x, .25 + np.r_[-sum(modes[8:11]), modes[8:11]])

    def test_segment_subdivision(self):
        segments = [(0, 0, 0, 1, .25), (0, 0, 1, 2, .25), (1, 0, 0, 2, .25)]
        split = partial_inductance(segments)
        self.assertGreater(np.linalg.eigvalsh(split).min(), 0)
        whole = partial_inductance([(0, 0, 0, 2, .25), segments[-1]])
        mapping = np.array([[1, 0], [1, 0], [0, 1]])
        np.testing.assert_allclose(mapping.T @ split @ mapping, whole, atol=1e-22)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class BoundaryTests(unittest.TestCase):
    def test_boundary_series_terms(self):
        from planar_magnetics_fixture import _round_skin_factor

        # Radius and length from the exported boundary script. Cross-check
        # the skin factor with the independent continued-fraction algorithm.
        radius, length = .9775, 9.78
        expected = (2*length*pm._rho_cu(100.)/(np.pi*radius**2)
                    * _round_skin_factor(radius/pm.skin_depth_mm(500e3, 100.)))
        design = load_design(TRANSFORMER)
        z = lead_impedance(design, OLD_SHEETS)
        finer = lead_impedance(design, OLD_SHEETS, depth=128)
        np.testing.assert_allclose(z.imag/OMEGA, finer.imag/OMEGA, atol=1.e-13)
        np.testing.assert_allclose(z.real, expected*np.eye(2), rtol=1e-10)
        np.testing.assert_allclose(z, z.T)
        self.assertGreater(np.linalg.eigvalsh(z.imag).min(), 0.)
        self.assertLess(z[0, 1].imag, 0.)
        self.assertGreater(z[0, 0].imag, z[1, 1].imag)

    def test_pcb_loss_and_parallel_currents(self):
        report = load_design(TRANSFORMER).matrix(500, "horseshoe", terminal_feed="maxwell_top")
        matrix = np.asarray(report["R_ohm"])*1e3
        heat = predict(report)
        np.testing.assert_allclose(reconstruct(heat.sum(axis=1)), matrix, atol=1e-8)
        np.testing.assert_allclose(reconstruct(heat), np.stack(
            [report["regions_ohm"][w] for w in ("P1", "S1")], axis=-1)*1e3, atol=1e-8)
        # Regression bounds on this dataset, not general accuracy guarantees.
        reference = reconstruct(PCB_MW.sum(axis=1))
        previous = np.array([[55.713807, 12.255697], [12.255697, 8.115196]])  # 7.19.0
        self.assertTrue(np.all(abs(matrix-reference) < abs(previous-reference)))
        np.testing.assert_allclose(heat.sum(axis=1), PCB_MW.sum(axis=1), rtol=.11)
        relative = np.abs(heat/PCB_MW-1)
        self.assertTrue(np.all(relative < [[.12, .10], [.34, .27], [.06, .11]]), relative)
        currents = np.array(report["sheet_current_real"]) + 1j*np.array(report["sheet_current_imag"])
        for group in ([0, 4, 8], [2, 6, 10]):
            np.testing.assert_allclose(currents[group].sum(axis=0), [0, 1], atol=1e-10)
            self.assertGreater(np.std(currents[group, 0]), 1e-3)
