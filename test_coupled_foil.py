"""Physical invariants and PM_FWX_01 regression for the coupled foil model."""
import importlib.util
import unittest
from unittest.mock import patch

import numpy as np

import benchmark_boundary as bench
import planar_magnetics_fixture as fixture
import planar_magnetics_toolkit as pm


class ArcCurrentTests(unittest.TestCase):
    def test_arc_dc_limit_and_cross_section_refinement(self):
        design = bench.load_design(bench.TRANSFORMER)
        d = design.geometry
        meta = pm.assemble_stack3d(d, design.plan, design.stack)[2]
        dc = fixture.closure_resistances(d, design.plan, meta, 0., 100.)
        for winding in design.plan.windings:
            angle = np.deg2rad(2*winding.turns*pm.via_pitch_deg(d))
            dimensions = meta["via_ring_r"], 2*meta["via_cyl_r"], angle, pm._rho_cu(100.)
            low = fixture._arc_resistance(*dimensions, 1.e-3)
            ac = fixture._arc_resistance(*dimensions, bench.F_HZ)
            fine = fixture._arc_resistance(*dimensions, bench.F_HZ, nr=60, nz=10)
            self.assertAlmostEqual(low / dc[winding.name]["arc_dc_ohm"], 1., places=9)
            self.assertGreater(ac, low)
            self.assertAlmostEqual(ac/fine, 1., delta=.01)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class CoupledTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = bench.load_design(bench.TRANSFORMER)
        # Any accidental use of the legacy entry correction would poison R.
        with patch.object(pm, "VIA_ENTRY_FACTOR", float("nan")):
            cls.pcb = cls.design.matrix(500, "coupled", terminal_feed="maxwell_top")
            cls.rings = cls.design.matrix(500, "rings")

    def test_depth_kernel_uniform_current_and_orthogonality(self):
        from planar_magnetics_coupled import _depth_kernel
        k = np.array([0., .1, 1., 4.])
        a = (0., 1.)
        self_term = _depth_kernel(k, a, a, 4)
        cross = _depth_kernel(k, (1.5, 2.5), a, 4)
        for matrix in (self_term, cross):
            unit = np.zeros((4, 4))
            unit[0, 0] = 1.
            np.testing.assert_allclose(matrix[0], unit, atol=1.e-13)
        x = k[1:]
        np.testing.assert_allclose(self_term[1:, 0, 0], 2*(x+np.expm1(-x))/x**2)
        np.testing.assert_allclose(cross[1:, 0, 0], np.exp(-.5*x)*(np.expm1(-x)/x)**2)
        np.testing.assert_allclose(self_term, self_term.transpose(0, 2, 1), atol=1.e-13)

    def test_reciprocal_passive_and_complex_current_conservation(self):
        for report in (self.rings, self.pcb):
            z = bench.port_z(report)
            for matrix in (z.real, z.imag):
                np.testing.assert_allclose(matrix, matrix.T, atol=1.e-12)
                self.assertGreater(np.linalg.eigvalsh(matrix).min(), 0.)
            grams = [np.array(report["regions_ohm"][name])
                     + 1j*np.array(report["regions_imag_ohm"][name]) for name in report["names"]]
            for gram in grams:
                self.assertGreaterEqual(np.linalg.eigvalsh(gram).min(), -1.e-12)
            np.testing.assert_allclose(sum(grams), z.real, atol=1.e-10)
            drive = np.array([.2+.7j, -1.8+.4j])
            currents = (np.array(report["sheet_current_real"])
                        + 1j*np.array(report["sheet_current_imag"])) @ drive
            for group in ([0, 4, 8], [2, 6, 10]):
                self.assertAlmostEqual(currents[group].sum(), drive[1])
                self.assertGreater(np.std(currents[group]), .001)
            np.testing.assert_allclose(currents[1::2], drive[0], atol=1.e-11)

    def test_standard_mesh_maxwell_reference_planes(self):
        # Specific regression at 500 kHz and 100 °C. An elementwise R bound
        # does not imply the same bound on differential or regional losses.
        pcb = bench.port_z(self.pcb)
        np.testing.assert_allclose(pcb.real*1e3, bench.reconstruct(bench.PCB_MW.sum(axis=1)), rtol=.05)
        heat = bench.predict(self.pcb)
        np.testing.assert_allclose(bench.reconstruct(heat.sum(axis=1)), pcb.real*1e3, atol=1.e-9)
        wall = pcb + bench.lead_impedance(self.design, self.pcb["sheet_current_real"])
        for result, ref in ((bench.port_z(self.rings), bench.RINGS), (wall, bench.WALL)):
            np.testing.assert_allclose(result.real, ref.real, rtol=.05)
            np.testing.assert_allclose(result.imag, ref.imag, rtol=.05)
        self.assertAlmostEqual(bench.short_z(bench.port_z(self.rings)).imag /
                               bench.short_z(bench.RINGS).imag, 1., delta=.02)
        with self.assertRaisesRegex(ValueError, "ideal"):
            self.design.matrix(500, "rings", terminal_feed="maxwell_top")


if __name__ == "__main__":
    unittest.main()
