"""Independent checks of coupled barrels and PM_FWX_01 power accounting."""
import unittest
import importlib.util
import numpy as np

from benchmark_boundary import PCB_MW, TRANSFORMER, load_design, predict, reconstruct
from planar_magnetics_barrels import partial_inductance, barrel_network
from types import SimpleNamespace
import planar_magnetics_toolkit as pm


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
