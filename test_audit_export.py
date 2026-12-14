"""Check reference consistency at the Q3D export boundary."""
import ast
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


class Q3DReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(TRANSFORMER)

    def export(self, **options):
        d = self.design
        with tempfile.TemporaryDirectory() as out:
            script = Path(out) / "transformer.py"
            pm.export_q3d_script(script, d.geometry, d.plan, d.stack, core=d.core,
                                 mat=d.material, material_grade="3C95_simple",
                                 adaptive_freq_hz=500e3, temp_C=100., **options)
            code = script.read_text(encoding="utf-8")
            ast.parse(code)
            return code, next(Path(out).glob("*_expected_*.txt")).read_text(encoding="utf-8")

    @staticmethod
    def matrix(report, name):
        lines = report.split(name, 1)[1].splitlines()
        return np.array([row.split()[1:] for row in lines[2:4]], float)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Reference solve requires SciPy")
    def test_bare_board_l_and_k_use_the_same_air_field_as_r(self):
        script, report = self.export(include_core=False)
        self.assertIn('"Selections:=", "CORE_TOP,CORE_BOT"', script)
        self.assertNotIn("1A excitations", script)
        self.assertNotIn("A_L", report)
        self.assertNotIn("cored assembly", report)
        air = self.design
        reference = pm.ac_resistance_matrix(
            air.geometry, air.plan, air.stack, 500e3, 100., core=air.core,
            mat={"mu_i": 1., "A_L_model": "mu_i_chain"}, solver="2d")
        expected = np.array(reference["L_field_H"])
        inductance = self.matrix(report, "AC L Matrix") * 1e-6
        k = self.matrix(report, "AC Coupling Coefficient Matrix")
        np.testing.assert_allclose(inductance, expected, rtol=0., atol=5.1e-14)
        np.testing.assert_allclose(k, expected / np.sqrt(np.outer(expected.diagonal(), expected.diagonal())),
                                   rtol=0., atol=5.1e-7)
        self.assertTrue(np.all(np.linalg.eigvalsh(inductance) > 0.))

    def test_q3d_material_guidance_follows_the_actual_export_mode(self):
        script, _ = self.export(core_conductivity_S_m=.125)
        self.assertIn("Q3D ferrite conductivity is 0.125 S/m", script)
        self.assertIn('"conductivity:=", "0.125"', script)
        layers, _ = self.export(layers_as_nets=True)
        self.assertIn("conducting core for electrostatics", layers)
        self.assertNotIn("1/rho from the material spec", layers)
        self.assertIn('"NAME:PM_CORE_CONDUCTOR"', layers)


class EddySweepTests(unittest.TestCase):
    def test_band_warnings_never_extend_past_the_requested_stop(self):
        # A step from 450 to 550 kHz would exceed the 520 kHz stop.
        result = pm._eddy_sweep_bands(150e3, 520e3, 100e3, (100e3, 499999.), (100e3, 1200e3))
        self.assertEqual(result, (4, 0, [], []))
        # Inclusive endpoint even for a non-integer decimal step.
        result = pm._eddy_sweep_bands(1., 2., .2, (1.4, 1.8), (1.2, 1.8))
        self.assertEqual(result, (6, 3, [1.2], [1., 2.]))

    def test_dense_sweep_warning_keeps_endpoints_and_counts_without_enumeration(self):
        count, outside, other, beyond = pm._eddy_sweep_bands(
            10e3, 1e6, .001, (300e3, 400e3), (20e3, 800e3))
        self.assertEqual((count, outside), (990000001, 890000000))
        self.assertEqual((other[0], other[-1]), (20e3, 800e3))
        self.assertEqual((beyond[0], beyond[-1]), (10e3, 1e6))
        self.assertLessEqual(max(len(other), len(beyond)), 20)
