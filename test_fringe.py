"""Low-frequency open self must not silently replace magnetizing inductance."""
import importlib.util
import unittest
from unittest.mock import patch
import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
from planar_magnetics_fringe import low_frequency_inductance
import planar_magnetics_toolkit as pm


def compare(d, **changes):
    settings = dict(gap_mm=d.gap_mm, t_adh_um=d.adhesive_um, temp_C=100.)
    settings.update(changes)
    return low_frequency_inductance(d.geometry, d.plan, d.stack, d.core, d.material, **settings)


class LowFrequencyTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
    def test_gapped_parallel_inductor_agrees_with_low_frequency_limit(self):
        d = load_design(INDUCTOR)
        result = compare(d)
        # Check the frequency choice against the same field solver a decade lower.
        lower = d.matrix(.01, "2d")["L_field_H"][0][0]
        self.assertAlmostEqual(result.self_H["P1"] / lower, 1., delta=.001)
        self.assertAlmostEqual(1.e6 * result.self_H["P1"], 2.185, delta=.01)
        self.assertAlmostEqual(1.e6 * result.magnetizing_H["P1"], 1.7955, places=4)
        self.assertGreater(result.self_H["P1"], result.magnetizing_H["P1"])
        self.assertIn("inactive", result.report())
        self.assertIn("100 Hz", result.report())

    def test_dry_open_ports_do_not_apply_catalog_cap_to_field(self):
        d = load_design(TRANSFORMER)
        matrix = dict(names=("S1", "P1"), L_field_H=[[30.e-6, 60.e-6], [60.e-6, 210.e-6]])
        with patch.object(pm, "ac_resistance_matrix", return_value=matrix) as solve:
            dry = compare(d)
            bonded = compare(d, t_adh_um=25., mesh="fine", pcb_bottom_clearance_mm=.15)
        self.assertEqual(dry.self_H, {"P1": 210.e-6, "S1": 30.e-6})
        self.assertAlmostEqual(dry.magnetizing_H["P1"] * 1.e6, 111.5)
        self.assertGreater(dry.ideal_A_L_nH, dry.A_L_nH)
        self.assertEqual(dry.A_L_nH, dry.catalog_A_L_nH)
        self.assertEqual(bonded.ideal_A_L_nH, bonded.A_L_nH)
        self.assertIn("ceiling", dry.report())
        self.assertLessEqual(max(map(len, dry.report().splitlines())), 76)
        kwargs = solve.call_args.kwargs
        self.assertEqual(kwargs["solver"], "2d")
        self.assertEqual(kwargs["mesh"], "fine")
        self.assertEqual(kwargs["mating"], "ideal")
        self.assertEqual(kwargs["t_adh_um"], 25.)
        self.assertEqual(kwargs["pcb_bottom_clearance_mm"], .15)

    def test_invalid_estimate_is_not_used_for_voltage_ramp(self):
        d = load_design(INDUCTOR)
        with patch.object(pm, "ac_resistance_matrix") as solve:
            solve.side_effect = ModuleNotFoundError("scipy missing", name="scipy.sparse")
            with self.assertRaisesRegex(ValueError, "SciPy"):
                compare(d)
            solve.side_effect = None
            solve.return_value = dict(names=["P1"], L_field_H=[[float("nan")]])
            with self.assertRaisesRegex(ValueError, "finite"):
                compare(d)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
    def test_harmonics_and_operating_point_agree_on_the_optional_ramp(self):
        from planar_magnetics_frequency import FrequencyStudy
        from planar_magnetics_op_field import PREVIEW, solve_operating_point

        d = load_design(INDUCTOR)
        study = FrequencyStudy(d.geometry, d.plan, d.stack, d.core, d.material,
                               gap_mm=d.gap_mm, t_adh_um=d.adhesive_um)
        v = dict(study.defaults(350., 100.), fringe=True, v="24", on="0.8", amp_P1="10")
        wave = study.excitation(v, solve_ramp=True)
        op = solve_operating_point(study, 24., .8e-6, 350.e3, {"P1": 10.}, temp_C=100.,
                                   model=PREVIEW, field_ramp=True, waveform="ripple")
        self.assertAlmostEqual(op["dI_mag_A"], 8.789, delta=.02)
        self.assertGreater(op["ramp_inductance_H"], op["L_m_H"])
        np.testing.assert_allclose(wave["segments"]["P1"], op["waveform"]["segments"]["P1"])
