"""Run beside the application with python -m unittest -v test_engineering_audit."""
import math
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

import planar_magnetics_toolkit as pm


class EngineeringAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(pm.__file__).resolve().parent
        cores = pm.load_core_library(directory / 'planar_magnetics_cores.json')
        cls.materials = pm.load_material_library(directory / 'planar_magnetics_materials.json')
        cls.entry = cores['ER23/3.6/13']
        cls.core = pm.core_from_json(cls.entry)
        cls.ei_core = pm.core_from_json(next(e for n, e in cores.items() if n.startswith('EIR 23 ')))
        cls.material = pm.mat_adapter(cls.entry, cls.materials['3F36_simple'])
        cls.geometry = pm.derive(cls.core, pm.Margins())
        cls.plan = pm.WindingPlan('transformer', [
            pm.Winding('P', 'primary', 4), pm.Winding('S', 'secondary', 2)])
        cls.stack = pm.Stackup(['P', 'P', 'S', 'S', 'P', 'P'])
        cls.inductor = pm.WindingPlan('inductor', [pm.Winding('L', 'primary', 3, 2)])
        cls.choke_stack = pm.Stackup(['L'] * 6, layer_turns=[1, 1, 2, 2, 3, 3])

    def op(self, **kwargs):
        inputs = dict(d=self.geometry, plan=self.plan, stack=self.stack, core=self.core,
                      mat=self.material, V_on=24.0, t_on_s=0.8e-6, f_sw_hz=350e3,
                      I_rms={'P': 1.25, 'S': 2.5}, temp_C=25.0)
        inputs.update(kwargs)
        return pm.operating_point(**inputs)

    def test_numpy_currents_cannot_mask_a_failed_operating_point(self):
        import planar_magnetics_visuals as visuals
        result = self.op(V_on=np.float64(24.), waveform="sine",
                         I_rms={"P": np.float64(0.), "S": np.float64(12.)})
        self.assertIs(result["windings"]["S"]["J_ok"], False)
        self.assertTrue(all(value is None or type(value) is bool for _, value in result["checks"]))
        summary = visuals.summarize_op(result, self.plan, pm.winding_colors(self.plan))
        self.assertIn("S foil current density", summary["over"])
        self.assertEqual(summary["badge"][1], "bad")

    def test_ungapped_forward_zero_start_is_explicitly_conditional(self):
        result = self.op(t_adh_um=5)
        self.assertEqual(result['flux_basis'], 'assumed_zero')
        self.assertIn('reset', result['flux_note'])
        self.assertAlmostEqual(result['dB_mT'], 24 * 0.8 / (4 * 50.2) * 1000)
        self.assertEqual(result['dB_mT'], result['B_peak_mT'])
        self.assertTrue(result['B_ok'])

    def test_gapped_flyback_needs_initial_flux_and_obeys_volt_seconds(self):
        unground = self.op()
        ground = self.op(gap_mm=.2)
        self.assertEqual(ground['dB_mT'], unground['dB_mT'])
        self.assertLess(ground['L_m_H'], unground['L_m_H'])
        self.assertAlmostEqual(ground['dI_mag_A'] * ground['L_m_H'], 24 * .8e-6)
        self.assertEqual(ground['flux_basis'], 'unknown')
        for key in ('B_peak_mT', 'B_start_mT', 'B_end_mT', 'B_utilization', 'B_ok'):
            self.assertIsNone(ground[key])
        self.assertEqual(ground['B_limit_mT'], 520)

    def test_both_pulse_endpoints_and_explicit_dcm_start(self):
        dcm = self.op(gap_mm=.2, B_start_mT=0)
        self.assertEqual(dcm['flux_basis'], 'entered')
        self.assertTrue(dcm['B_ok'])
        for start, limiting_endpoint in ((455, 'end'), (-550, 'start')):
            with self.subTest(start=start):
                result = self.op(gap_mm=.2, B_start_mT=start)
                expected_end = start + dcm['dB_mT']
                self.assertAlmostEqual(result['B_end_mT'], expected_end)
                self.assertAlmostEqual(result['B_peak_mT'],
                                       abs(expected_end if limiting_endpoint == 'end' else start))
                self.assertFalse(result['B_ok'])
                self.assertEqual(dcm['core_loss']['P_W'], result['core_loss']['P_W'])

    def test_inductor_bias_is_independent_of_ripple(self):
        inputs = dict(plan=self.inductor, stack=self.choke_stack, gap_mm=.30,
                      I_rms={'L':3.2856}, V_on=7, t_on_s=(5/12)/350e3)
        blank = self.op(**inputs)
        self.assertIsNone(blank['B_ok'])
        inductance, area = blank['L_m_H'], self.core.A_e_mm2 * 1e-6
        delta = blank['dI_mag_A']
        start = 1000 * inductance * (3 - delta / 2) / (3 * area)
        end = 1000 * inductance * (3 + delta / 2) / (3 * area)
        biased = self.op(**inputs, B_start_mT=start)
        self.assertAlmostEqual(biased['dB_mT'], 55.334219, places=5)
        self.assertAlmostEqual(biased['B_peak_mT'], 63.433947, places=5)
        self.assertAlmostEqual(biased['B_end_mT'], end)

    def test_known_peak_and_missing_material_reference(self):
        result = self.op(temp_C=150, B_start_mT=25)
        self.assertIsNone(result['B_limit_mT'])
        self.assertIsNone(result['B_ok'])
        self.assertGreater(result['B_peak_mT'], result['dB_mT'])

    def test_flux_amplitude_and_temperature_extrapolation_are_independent(self):
        mat = pm.mat_adapter(self.entry, self.materials['N97_simple'])
        p = mat['loss_reference_points'][0]
        outside = pm.core_loss_W(mat, self.core, p['f_kHz'] * 1e3, .1, p['T_C'])
        self.assertTrue(outside['B_out_of_range'])
        self.assertFalse(outside['T_out_of_range'])
        inside = pm.core_loss_W(mat, self.core, p['f_kHz'] * 1e3, p['B_mT'], p['T_C'] - 30)
        self.assertFalse(inside['B_out_of_range'])
        self.assertTrue(inside['T_out_of_range'])

    def test_three_reluctances_and_gap_depth_for_e_e_and_e_i(self):
        for c, halves in ((self.core, 2), (self.ei_core, 1)):
            self.assertAlmostEqual(c.window_total_nom, halves * c.window_h_nom)
            for g, glue in ((0, 0), (.20, 10), (.31, 23)):
                reduced_reluctance = (c.l_e_mm / (1600 * c.A_e_mm2)
                                      + (g + glue/1000) / c.center_post_area_mm2
                                      + glue/1000 / c.outer_legs_area_mm2)
                expected = 1e6 * (4e-7 * math.pi) / reduced_reluctance
                self.assertAlmostEqual(pm.resolve_A_L_nH(self.material, c, g, glue, mating='ideal'),
                                       expected)
                # v7.9.1: the design value is never above the catalog A_L of the set
                self.assertAlmostEqual(pm.resolve_A_L_nH(self.material, c, g, glue),
                                       min(expected, self.material['A_L0_nH']))
            for g in (c.window_total_nom, c.window_total_nom+.01, -1, float('nan')):
                with self.subTest(assembly=c.assembly_type, gap=g), self.assertRaises(ValueError):
                    pm.resolve_A_L_nH(self.material, c, g)

    def test_unphysical_pulse_current_or_start_inputs(self):
        for field in (dict(t_on_s=1/350e3), dict(B_start_mT=float('nan')),
                      dict(I_rms={'typo':1}), dict(gap_mm=self.core.window_total_nom)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.op(**field)

        with self.assertRaisesRegex(ValueError, 'unknown winding'):
            pm.via_current_check(self.geometry,self.plan,self.stack,{'winding_typo':1.0})

    def test_three_to_two_harmonic_losses_scale_with_winding_current(self):
        plan = pm.WindingPlan('transformer',[pm.Winding('S','secondary',2),pm.Winding('P','primary',3)])
        stack = pm.Stackup(['P','S','P','S','P'])
        params = dict(d=self.geometry, plan=plan, stack=stack)
        dc = pm.winding_dcr(**params, R_turn=.002)['windings']
        harmonics = {0:2., 1:1., 3:.4}
        for currents in (None, {'P':3.,'S':-9.}):
            kw = dict(R_turn_dc=.002, winding_currents=currents)
            spectrum = pm.ac_resistance_spectrum(**params, f0_hz=350e3, harmonics=harmonics, **kw)
            ratio = 1.5 if currents is None else 3.
            ac = {n:pm.ac_resistance(**params, f_hz=n*350e3, **kw)['windings'] for n in (1,3)}
            for winding, scale in (('S', ratio), ('P', 1.)):
                total = 4 * dc[winding]['R_total'] + sum(
                    harmonics[n]**2 * ac[n][winding]['R_ac'] for n in (1,3))
                self.assertAlmostEqual(spectrum[winding]['P_loss_W'], total * scale**2)
                self.assertAlmostEqual(spectrum[winding]['R_eff'], total / (4+1+.16))

    def test_distinct_current_phases_change_multiterminal_heat(self):
        # The operating-point sine model uses the same legacy layer equations.
        r = np.array(pm.ac_open_r_matrix(self.geometry, self.plan, self.stack, 1e6,
                                         R_turn_dc=.002, solver='1d')['R_ohm'])
        opposed, quadrature = np.array([1.,-2.]), np.array([1.,-2j])
        self.assertGreater(abs((opposed @ r @ opposed) - (quadrature.conj() @ r @ quadrature).real), 1e-4)
        # v7.9.1: "sine" is this single-frequency treatment; the default resolves the waveform
        rc = self.op(f_sw_hz=1e6, t_on_s=.3e-6, I_rms={'P':1, 'S':2}, R_turn_dc=.002, temp_C=20,
                     waveform='sine')
        self.assertAlmostEqual(rc['P_cu_W'], opposed @ r @ opposed)
        pulses = self.op(f_sw_hz=1e6, t_on_s=.3e-6, I_rms={'P':1, 'S':2}, R_turn_dc=.002, temp_C=20)
        self.assertEqual(pulses['waveform']['shape'], 'pulse')
        self.assertGreater(abs(pulses['P_cu_W'] - rc['P_cu_W']), 1e-4)

    def test_scalar_override_and_dielectric_loss_range(self):
        for kw in (dict(R_turn=-.01), dict(R_turn=float('nan')),dict(R_turn=.002,plating_um=0)):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                pm.winding_dcr(self.geometry,self.plan,self.stack,**kw)
        for f in (-1, float('inf')):
            with self.subTest(f=f), self.assertRaises(ValueError):
                pm.winding_capacitances(self.geometry,self.plan,self.stack,f_hz=f)
        wide = replace(self.stack, dielectric_mm=200.)
        tall = replace(self.geometry, max_stack_mm=2000.)
        with self.assertRaisesRegex(ValueError, 'Palmer'):
            pm.interface_capacitances(tall,self.plan,wide,grid_mm=.2)
        self.assertTrue(all(row['C_pF'] > 0 for row in
                            pm.interface_capacitances(tall,self.plan,wide,grid_mm=.2,palmer=False)))

    def test_gap_sensitivity_plot_within_nominal_post_height(self):
        fig = Figure()
        pm.render_coupling_fig(fig, self.geometry, self.inductor, self.choke_stack,
                               '3F36', self.material, self.core.window_total_nom-.001, self.core)
        gap_curve = fig.axes[1].lines[0].get_xdata()
        self.assertGreater(len(gap_curve), 5)
        self.assertGreaterEqual(min(gap_curve), 0)
        self.assertLess(max(gap_curve), self.core.window_total_nom)


if __name__ == '__main__':
    unittest.main()
