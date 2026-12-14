"""Engineering checks on operating-point power, energy and charge accounting."""
from pathlib import Path
import unittest

import numpy as np

from benchmark_winding_field import load_design
import planar_magnetics_toolkit as pm


EXAMPLES = Path(__file__).resolve().parent / "examples"


class OperatingPointAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.forward = load_design(EXAMPLES / "01_forward_ungapped.json")

    def test_displayed_ac_resistance_explains_ac_watts_after_user_scaling(self):
        d = self.forward
        for shape in ("sine", "pulse"):
            params = (d.geometry, d.plan, d.stack, d.core, d.material, 28., 1.e-6,
                      350.e3, {"P1": 1., "S1": 2.5})
            base = pm.operating_point(*params, waveform=shape)
            op = pm.operating_point(*params, waveform=shape, acr_3d_factor=1.4)
            for name, w in op["windings"].items():
                self.assertAlmostEqual(w["P_ac_W"], w["I_ac_rms"]**2 * w["R_ac_ohm"], places=12)
                self.assertAlmostEqual(w["P_dc_W"], w["I_dc"]**2 * w["R_dc_ohm"], places=12)
                self.assertAlmostEqual(w["P_ac_W"], 1.4 * base["windings"][name]["P_ac_W"])
                self.assertEqual(w["P_dc_W"], base["windings"][name]["P_dc_W"])
            self.assertAlmostEqual(op["dB_mT"], 28.e-6/(5*d.core.A_e_mm2*1.e-6)*1000)
            self.assertEqual(op["core_loss"], base["core_loss"])

    def test_material_reference_density_converts_to_watts(self):
        d = self.forward
        material = pm.CORE_MATERIALS["ER23/3.6/13"]["3F36"]
        for freq, flux, expected_kw_m3 in material["loss_pts_100C"]:
            predicted = pm.core_loss_W(material, d.core, freq, flux, T_C=100.)
            # A density of 1 kW/m³ is 1 µW/mm³.
            self.assertAlmostEqual(predicted["P_W"], expected_kw_m3*d.core.V_e_mm3*1.e-6)

    def test_phase_sensitive_scalar_layers_match_independent_matrix(self):
        d = self.forward
        args = (d.geometry, d.plan, d.stack)
        opts = dict(core=d.core, mat=d.material, R_turn_dc=.002)
        drive = {"P1": 1., "S1": -1.5j}
        r = pm.ac_resistance_matrix(*args, 500.e3, solver="1d", **opts)
        currents = np.array(list(drive.values()))
        expected = (currents.conj() @ r["R_ohm"] @ currents).real
        cases = pm.ac_resistance(*args, 500.e3, winding_currents=drive, **opts)
        spec = pm.ac_resistance_spectrum(*args, 500.e3, {1: 1.}, winding_currents=drive, **opts)
        for name, w in cases["windings"].items():
            self.assertTrue(np.isreal(w["P_cu_W"]))
            self.assertGreater(w["P_cu_W"], 0.)
            self.assertAlmostEqual(w["P_cu_W"], spec[name]["P_loss_W"])
        self.assertAlmostEqual(sum(w["P_loss_W"] for w in spec.values()), expected)

    def test_balanced_complex_leakage_is_real_energy(self):
        d = self.forward
        plan = pm.WindingPlan("transformer", [pm.Winding("P", "primary", 2),
                                               pm.Winding("A", "secondary", 1),
                                               pm.Winding("B", "secondary", 1)])
        stack = pm.Stackup(["P", "A", "P", "B"])
        amps = {"P": 1., "A": -.5 + .6j, "B": -1.5 - .6j}
        i = np.array(list(amps.values()))
        result = pm.leakage_inductance(d.geometry, plan, stack, amps, reference_winding="B")
        g = pm.leakage_matrix(d.geometry, plan, stack)["G_H"]
        self.assertTrue(result["mmf_balanced"])
        self.assertGreater(result["L_lk_H"], 0.)
        self.assertAlmostEqual(result["L_lk_H"], (i.conj() @ g @ i).real / abs(amps["B"])**2, places=18)

    def test_resistive_grid_cannot_short_across_a_subcell_slit(self):
        d = pm.derive(self.forward.core, pm.Margins(cu2cu=.04))
        # The slit lies between default sample locations at 50 µm pitch.
        # A single conductive bond across it would bypass the entire turn.
        resistance, fields = pm.turn_dcr_fdm(d, "2 oz", 100., return_fields=True)
        full_ring = pm.turn_dcr_analytic(d, "2 oz", 100.)["classic"]
        self.assertGreater(resistance, .95*full_ring)
        self.assertAlmostEqual(resistance*fields["V_total_current"], 1., places=12)
        left, right, bottom, top = fields["extent"]
        self.assertAlmostEqual(left, -right)
        y = np.linspace(bottom, top, fields["mask"].shape[0], endpoint=False) + .025
        self.assertFalse(fields["mask"][y > 0, fields["mask"].shape[1]//2].any())

    def test_bad_clearance_cannot_hide_under_a_blank_layer(self):
        d = self.forward
        self.assertEqual(d.stack.layer_windings[-1], pm.BLANK_LAYER)
        for c in (-.1, d.core.window_total_nom):
            with self.assertRaises(ValueError):
                pm.stray_capacitances(d.geometry, d.plan, d.stack, d.core, pcb_bottom_clearance_mm=c)
            with self.assertRaises(ValueError):
                pm.mmf_return_above(d.stack, d.core, pcb_bottom_clearance_mm=c)

    def test_return_shares_must_be_finite_physical_fractions(self):
        d = self.forward
        for bad in (np.nan, -.01, 1.01):
            shares = [.5] * len(d.stack.layer_windings)
            shares[0] = bad
            options = dict(mmf_return=shares, R_turn_dc=.002)
            for fn in (pm.ac_resistance, pm.ac_resistance_matrix):
                with self.assertRaisesRegex(ValueError, "share"):
                    fn(d.geometry, d.plan, d.stack, 500.e3, **options)
            with self.assertRaisesRegex(ValueError, "share"):
                pm.copper_loss_waveforms(d.geometry, d.plan, d.stack, 500.e3, {}, **options)

    def test_narrow_ramp_area_and_phase_and_rejection_of_overlap(self):
        for width in (1.e-10, 1.e-7):
            got = pm.waveform_spectrum([(0., width, 0., 1.)], 1)
            # Unit ramp area width/2 and centroid 2 width/3.
            expected = width/2 * np.exp(-2j*np.pi*(2*width/3))
            self.assertAlmostEqual(abs(got["c"][0]/expected - 1), 0., delta=1.e-12)
        with self.assertRaisesRegex(ValueError, "overlap"):
            pm.waveform_spectrum([(.4, 1., 1., 1.), (0., .8, 1., 1.)], 10)
        for bad in (-1, 2.5):
            with self.assertRaisesRegex(ValueError, "harmonics"):
                pm.waveform_spectrum([], bad)

    def test_floating_capacitance_and_inductance_are_passive_on_all_examples(self):
        for source in EXAMPLES.glob("*.json"):
            d = load_design(source)
            with self.subTest(source=source.name):
                c = pm.winding_capacitance_network(d.geometry, d.plan, d.stack, core=d.core)["C_pF"]
                np.testing.assert_allclose(c, c.T, atol=1.e-10)
                np.testing.assert_allclose(c.sum(axis=1), 0., atol=1.e-10)
                self.assertGreaterEqual(np.linalg.eigvalsh(c).min(), -1.e-10)
                al = pm.resolve_A_L_nH(d.material, d.core, d.gap_mm, d.adhesive_um)
                l = pm.coupling(d.geometry, d.plan, d.stack, A_L_nH=al, core=d.core)["L_H"]
                np.testing.assert_allclose(l, l.T)
                self.assertGreater(np.linalg.eigvalsh(l).min(), 0.)


if __name__ == "__main__":
    unittest.main()
