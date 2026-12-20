"""Independent checks of core loss normalization and reset timing."""
import math
from pathlib import Path
import unittest

from scipy.integrate import quad

from benchmark_winding_field import load_design
from planar_magnetics_igse import igse_ratio, operating_core_loss
import planar_magnetics_toolkit as pm


class CoreWaveformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.design = load_design(root / "PM_FWX_01_Q3D_layers_sample" / "PM_FWX_01_settings.json")
        cls.inductor = load_design(root / "examples" / "03_inductor_gapped.json")
        cls.flyback = load_design(root / "examples" / "02_flyback_gapped.json")

    def op(self, design=None, duty=.3, **kwargs):
        d = design or self.design
        inputs = dict(f_sw_hz=350e3, V_on=25., I_rms={"P1": 1.}, gap_mm=d.gap_mm, harmonics=3)
        inputs.update(kwargs)
        return pm.operating_point(d.geometry, d.plan, d.stack, d.core, d.material,
                                  t_on_s=duty / inputs["f_sw_hz"], **inputs)

    def test_ratio_recovers_integrated_sine(self):
        # Numerically integrate |dB/dt|^alpha over a unit peak-to-peak sine.
        for alpha in (1., 1.43902, 2.055):
            sine = quad(lambda t: abs(math.pi * math.cos(2 * math.pi * t)) ** alpha,
                        0, 1, points=[.25, .75])[0]
            for up, down in ((.5, .5), (.2, .2), (.625, .125)):
                integral = up * (1 / up) ** alpha + down * (1 / down) ** alpha
                self.assertAlmostEqual(igse_ratio(alpha, up, down), integral / sine, places=9)
        self.assertLess(igse_ratio(2.055, .5, .5), 1)

    def test_two_switch_forward_at_constant_volt_seconds(self):
        for volts, expected_mW in ((25, 138.6063), (30, 168.0039), (35, 197.6734)):
            result = self.op(duty=8.25 / volts, V_on=volts)
            loss = result["core_loss"]
            self.assertEqual(loss["method"], "iGSE")
            self.assertIn("Assumes", loss["method_note"])
            self.assertAlmostEqual(loss["sine_P_W"] * 1000, 111.9004, places=4)
            self.assertAlmostEqual(loss["P_W"] * 1000, expected_mW, places=4)
            self.assertAlmostEqual(loss["P_W"], loss["Pv_kW_m3"] * self.design.core.V_e_mm3 * 1e-6)
            self.assertAlmostEqual(result["P_total_W"], loss["P_W"] + result["P_cu_W"])
            self.assertAlmostEqual(loss["dwell_duty"], 1 - 2 * result["duty"])

    def test_explicit_reset_balances_voltage_and_does_not_change_copper(self):
        ref = self.op()
        changed = self.op(reset_duty=.15, B_start_mT=25.)
        loss = changed["core_loss"]
        self.assertAlmostEqual(loss["reset_V"], -50.)
        self.assertAlmostEqual(loss["reset_V"] * loss["reset_duty"] + 25 * changed["duty"], 0.)
        self.assertGreater(loss["P_W"], ref["core_loss"]["P_W"])
        self.assertEqual(ref["P_cu_W"], changed["P_cu_W"])
        self.assertEqual(loss, self.op(reset_duty=.15, B_start_mT=-75.)["core_loss"])

    def test_unknown_timing_retains_sine_reference(self):
        long = self.op(duty=.6)
        self.assertIsNone(long["B_ok"])
        self.assertEqual(self.op(duty=.6, reset_duty=.4)["core_loss"]["method"], "iGSE")
        for result in [long, self.op(waveform="sine"), self.op(self.inductor, I_rms={"P1": 0.})]:
            loss = result["core_loss"]
            self.assertEqual(loss["method"], "Steinmetz")
            self.assertEqual(loss["P_W"], loss["sine_P_W"])
            self.assertIsNone(loss["reset_V"])

    def test_ideal_flyback_and_choke_timing(self):
        # A one-ampere ramp with 30% rise, 20% return and 50% dwell.
        L = 25 * .3 / 350e3
        choke = self.op(self.inductor, ramp_inductance_H=L, I_rms={"P1": math.sqrt(.5 / 3)})
        fly = self.op(self.flyback, ramp_inductance_H=L,
                      I_rms={"P1": math.sqrt(.3 / 3), "S1": 2 * math.sqrt(.2 / 3)})
        for op in (choke, fly):
            self.assertTrue(op["currents_ok"])
            self.assertAlmostEqual(op["core_loss"]["reset_duty"], .2)
            self.assertAlmostEqual(op["core_loss"]["dwell_duty"], .5)
            self.assertAlmostEqual(op["dI_mag_A"], 1.)
            self.assertEqual(op["ramp_inductance_H"], L)
            self.assertNotEqual(op["L_m_H"], L)
            self.assertIsNone(op["B_peak_mT"])
        ccm = self.op(self.inductor, ramp_inductance_H=L, I_rms={"P1": 2.})
        self.assertAlmostEqual(ccm["core_loss"]["reset_duty"], .7)
        mismatch = self.op(self.inductor, ramp_inductance_H=L, I_rms={"P1": 2.}, reset_duty=.2)
        self.assertFalse(mismatch["currents_ok"])
        self.assertIn("Entered reset", mismatch["waveform"]["mismatch"][0])

    def test_roundoff_does_not_create_an_impulsive_reset(self):
        wave = pm.ideal_winding_waveforms(self.inductor.plan, "ripple", .3,
                                           {"P1": math.sqrt(.3 / 3)}, 1.)
        wave["shape"] = "ripple"
        sine = {"P_W": 1., "Pv_kW_m3": 100., "fit": {"alpha": 2.}}
        loss = operating_core_loss(sine, wave, .3, 25.)
        self.assertEqual(loss["method"], "Steinmetz")
        self.assertIsNone(loss["reset_V"])
        missing = dict(P_W=None, Pv_kW_m3=None, fit=None, note="No loss data.")
        loss = operating_core_loss(missing, wave, .3, 25.)
        self.assertEqual(loss["method"], "Unavailable")
        self.assertIsNone(loss["P_W"])

    def test_boundary_conduction_flyback_resets_in_the_full_off_time(self):
        for duty in (.25, .4, .5):
            currents = {"P1": math.sqrt(duty / 3), "S1": 2 * math.sqrt((1 - duty) / 3)}
            op = self.op(self.flyback, duty=duty, ramp_inductance_H=25 * duty / 350e3,
                         I_rms=currents)
            loss = op["core_loss"]
            self.assertEqual(loss["method"], "iGSE")
            self.assertAlmostEqual(loss["reset_duty"], 1 - duty)
            self.assertAlmostEqual(loss["dwell_duty"], 0)
            self.assertAlmostEqual(loss["reset_V"] * loss["reset_duty"] + 25 * duty, 0)
        currents["S1"] *= 1.01  # now the ideal secondary ramp really would overrun
        clipped = self.op(self.flyback, duty=.5, ramp_inductance_H=25 * .5 / 350e3,
                          I_rms=currents)
        self.assertEqual(clipped["core_loss"]["method"], "Steinmetz")

    def test_matched_reset_at_half_cycle_is_stable_under_time_roundoff(self):
        half = self.op(duty=.5000000000000001, f_sw_hz=390e3)
        self.assertEqual(half["flux_basis"], "assumed_zero")
        self.assertEqual(half["core_loss"]["method"], "iGSE")
        self.assertAlmostEqual(half["core_loss"]["reset_duty"], .5)
        self.assertAlmostEqual(half["core_loss"]["reset_V"], -25.)
        long = self.op(duty=.500001, f_sw_hz=390e3)
        self.assertEqual(long["flux_basis"], "unknown")
        self.assertEqual(long["core_loss"]["method"], "Steinmetz")

    def test_material_join_uses_each_bands_own_exponent(self):
        for f in (290e3, 310e3):
            core = self.op(f_sw_hz=f)["core_loss"]
            near = core["near_join"]
            other = next(b for b in self.design.material["core_loss"]["bands"]
                         if b["f_min_Hz"] == near["other_band_Hz"][0])
            B = 25 * .3 / f / (5 * self.design.core.A_e_mm2 * 1e-6) / 2
            pv = (other["Cm"] * f ** other["x"] * B ** other["y"]
                  * (other["Ct2"] * 100**2 - other["Ct1"] * 100 + other["Ct"]) / 1000)
            expected = pv * igse_ratio(other["x"], .3, .3)
            self.assertAlmostEqual(near["Pv_other_kW_m3"], expected)
            self.assertAlmostEqual(near["ratio"], expected / core["Pv_kW_m3"])

    def test_invalid_timing_or_ramp_inductance(self):
        for value in (0., -.1, float("inf"), float("nan")):
            with self.assertRaisesRegex(ValueError, "Reset duty"):
                self.op(reset_duty=value)
            with self.assertRaisesRegex(ValueError, "Ramp inductance"):
                self.op(ramp_inductance_H=value)
        with self.assertRaisesRegex(ValueError, "off-time"):
            self.op(reset_duty=.71)


if __name__ == "__main__":
    unittest.main()
