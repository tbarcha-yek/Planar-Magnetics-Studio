"""Power, Fourier-phase and sampling checks of the harmonic field engine."""
from dataclasses import replace
import importlib.util
import math
from threading import Event
import unittest
from unittest.mock import patch

import numpy as np

import planar_magnetics_harmonics as harmonic
import planar_magnetics_toolkit as pm


class SpectrumTests(unittest.TestCase):
    def setUp(self):
        self.plan = pm.WindingPlan("transformer", [pm.Winding("P", "primary", 5),
                                                    pm.Winding("S", "secondary", 2)])
        self.calls = []

    def matrix(self, f):
        self.calls.append(f)
        k = f / 500e3
        # Equal real regions with conjugate imaginary terms. Their sum
        # reproduces the resistive matrix, but their heat depends on phase.
        a = k*np.array([[1., .2], [.2, .5]])
        b = k*np.array([[0., .25], [-.25, 0.]])
        return {"names": ("P", "S"), "turns": {"P": 5, "S": 2}, "f_hz": f, "temp_C": 100.,
                "R_dc_ohm": {"P": .2, "S": .1}, "R_ohm": 2*a,
                "regions_ohm": {"P": a, "S": a}, "regions_imag_ohm": {"P": b, "S": -b}}

    def solve(self, *args, **kwargs):
        return harmonic.harmonic_loss(None, self.plan, None, 500e3, *args, temp_C=100.,
                                      matrix_at=self.matrix, **kwargs)

    def test_phase_changes_regional_heat_even_with_identical_total(self):
        for phase, primary, secondary in ((1j, 1., 2.), (-1j, 2., 1.)):
            result = self.solve(phasors={1: {"P": 1., "S": phase}})
            self.assertEqual(result["P_W"], 3.)
            self.assertEqual(result["windings"]["P"]["P_ac_W"], primary)
            self.assertEqual(result["windings"]["S"]["P_ac_W"], secondary)
            self.assertEqual(result["rows"][0]["net_At"], 5 + 2*phase)
        opposed = self.solve(phasors={1: {"P": 1., "S": -1}})
        aiding = self.solve(phasors={1: {"P": 1., "S": 1}})
        self.assertAlmostEqual(opposed["P_W"], 2.2)
        self.assertAlmostEqual(aiding["P_W"], 3.8)

    def test_distinct_frequencies_dc_and_open_port(self):
        result = self.solve(phasors={1: {"P": 1j}, 3: {"P": -2}}, dc={"P": 2, "S": -1})
        self.assertEqual(self.calls, [500e3, 1.5e6])
        self.assertEqual(result["P_ac_by_harmonic_W"], [2., 0., 24.])
        self.assertAlmostEqual(result["P_dc_W"], .9)
        self.assertAlmostEqual(result["P_W"], 26.9)
        self.assertEqual(result["net_dc_At"], 8.)
        self.assertAlmostEqual(result["net_ac_rms_At"], 5 * math.sqrt(5))
        self.assertAlmostEqual(result["windings"]["P"]["I_rms"], 3.)
        self.assertEqual(result["windings"]["S"]["P_ac_W"], 13.)
        self.assertIsNone(result["windings"]["S"]["R_ac_eff_ohm"])
        self.assertEqual(result["ac_resolved"], 1.)

    def test_closed_form_flat_pulses_and_omitted_tail(self):
        result = self.solve({"P": [(0, .5, 1., 1.)], "S": [(0, .5, -2.5, -2.5)]}, harmonics=4)
        self.assertEqual(self.calls, [500e3, 1.5e6])
        self.assertAlmostEqual(result["rows"][0]["currents"]["P"], -1j * math.sqrt(2)/math.pi)
        self.assertAlmostEqual(result["net_ac_rms_At"], 0.)
        self.assertAlmostEqual(result["net_dc_At"], 0.)
        self.assertAlmostEqual(result["ac_resolved"], 8 / math.pi**2 * (1 + 1/9))
        p = result["windings"]["P"]
        self.assertAlmostEqual(p["I_tail_rms"]**2, .25*(1-result["ac_resolved"]))
        self.assertAlmostEqual(p["P_ac_W"], p["I_ac_solved_rms"]**2*p["R_ac_eff_ohm"])
        self.assertEqual(result["P_ac_rest_W"], 0.)
        self.assertAlmostEqual(result["P_ac_W"], 2/math.pi**2 * 6.25 * (1 + 1/3))
        self.assertAlmostEqual(sum(w["P_W"] for w in result["windings"].values()), result["P_W"])

    def test_flyback_transfer_ac_and_dc(self):
        # Continuous 5:2 transfer at 50% duty. Net MMF is a 4-to-6 At
        # triangle, with zero even harmonics and mean 5 At.
        r = self.solve({"P": [(0, .5, .8, 1.2)], "S": [(.5, 1., 3., 2.)]}, harmonics=8)
        self.assertAlmostEqual(r["net_dc_At"], 5.)
        self.assertAlmostEqual(r["windings"]["P"]["I_dc"], .5)
        self.assertAlmostEqual(r["windings"]["S"]["I_dc"], 1.25)
        for row in r["rows"]:
            k = row["k"]
            want = -4*math.sqrt(2)/(k*math.pi)**2 if k % 2 else 0.
            self.assertAlmostEqual(row["net_At"], want)
            self.assertGreater(row["P_W"], 0.)

    def test_many_irregular_segments_match_direct_integrals(self):
        rng = np.random.default_rng(453)
        x = np.r_[0., np.sort(rng.random(2228)), 1.]
        y = np.cos(2*np.pi*x) + 2*np.sin(8*np.pi*x) - 4.
        segments = np.column_stack((x[:-1], x[1:], y[:-1], y[1:]))
        reference = pm.waveform_spectrum(segments, 41)
        r = self.solve({"S": segments[::-1]}, harmonics=41)
        np.testing.assert_allclose([row["currents"]["S"] for row in r["rows"]],
                                   np.sqrt(2)*reference["c"], atol=1e-13)
        self.assertAlmostEqual(r["windings"]["S"]["I_rms"], reference["rms"])
        self.assertAlmostEqual(r["windings"]["S"]["I_dc"], reference["mean"])

    def test_dc_and_small_ripple_with_a_large_offset(self):
        d = self.solve({"S": [(0, 1., 5., 5.)]})
        self.assertEqual(self.calls, [500e3])
        self.assertEqual(d["P_ac_W"], 0.)
        self.assertEqual(d["P_dc_W"], 2.5)
        self.assertEqual(d["ac_resolved"], 1.)
        x = 1.e10
        r = self.solve({"P": [(0, .5, x-1, x-1), (.5, 1., x+1, x+1)]})
        self.assertAlmostEqual(r["windings"]["P"]["I_ac_rms"], 1.)
        self.assertAlmostEqual(abs(r["rows"][0]["currents"]["P"]), math.sqrt(8)/math.pi)

    def test_phasor_cutoff_measures_the_unresolved_input_without_extrapolation(self):
        r = self.solve(phasors={2: {"P": 3j}, 5: {"P": 4.}}, harmonics=3)
        self.assertEqual(self.calls, [1e6])
        self.assertEqual(r["windings"]["P"]["I_ac_solved_rms"], 3.)
        self.assertEqual(r["windings"]["P"]["I_tail_rms"], 4.)
        self.assertAlmostEqual(r["ac_resolved"], 9/25)
        self.assertEqual(r["P_ac_W"], 36.)

    def test_distributed_copper_replaces_bare_heat_and_shunt_is_separate(self):
        def network(matrix, current):
            return {"P_W": 1.5, "P_dielectric_W": .125,
                    "windings": {"P": {"P_W": 1.0}, "S": {"P_W": .5}},
                    "coil_currents": {"P": current["P"], "S": -.5j}}
        r = self.solve(phasors={1: {"P": 1.}}, distributed=network)
        self.assertEqual(r["P_W"], 1.5)
        self.assertEqual(r["P_dielectric_W"], .125)
        self.assertEqual(r["rows"][0]["P_field_W"], 2.)
        self.assertEqual(r["rows"][0]["port_net_At"], 5.)
        self.assertEqual(r["rows"][0]["net_At"], 5.-1j)

    def test_cancellation_and_progress(self):
        stop = Event()
        seen = []
        def progress(k, count, f):
            seen.append((k, count, f))
            if k == 2:
                stop.set()
        result = self.solve(phasors={1: {"P": 1}, 2: {"S": 3}}, progress=progress, stopped=stop)
        self.assertIsNone(result)
        self.assertEqual(seen, [(1, 2, 500e3), (2, 2, 1e6)])
        self.assertEqual(self.calls, [500e3])
        self.assertIsNone(self.solve(phasors={}, stopped=stop))

    def test_reject_ambiguous_or_invalid_inputs_and_stale_cache(self):
        for invalid in (dict(), dict(phasors={}, waveforms={}), dict(waveforms={}, dc={}),
                        dict(phasors={1: {"unknown": 3}}), dict(phasors={0: {"P": 0}}),
                        dict(phasors={1: {"P": np.nan}}), dict(phasors={}, dc={"P": 1j}),
                        dict(waveforms={"P": [(0., 1., 1j, 2j)]}),
                        dict(waveforms={}, harmonics=2.1), dict(waveforms={"P": [(0., 2., 1., 2.)]}),
                        dict(waveforms={"P": [(0, .5, 0, 1), (.4, .7, 1, 0)]})):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.solve(**invalid)
        self.assertFalse(self.calls)
        with self.assertRaisesRegex(ValueError, "matrix"):
            harmonic.harmonic_loss(None, self.plan, None, 500e3, phasors={1: {"P": 1j}},
                                    temp_C=100., matrix_at=lambda f: self.matrix(2*f))


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Coupled foil requires SciPy")
class CoupledHarmonicTests(unittest.TestCase):
    def test_phased_two_frequency_field_solve_reuses_no_empirical_multiplier(self):
        import benchmark_winding_field as bench
        from planar_magnetics_rlc import solve_rlc
        from planar_magnetics_rlc_caps import layer_network
        g = bench.load_design(bench.INDUCTOR)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                               pm.Winding("S1", "secondary", 1)])
        stack = replace(g.stack, layer_windings=["P1", "S1"], layer_turns=[1, 1])
        caps = layer_network(g.geometry, plan, stack, g.core, gap_mm=g.gap_mm)

        def distribute(matrix, currents):
            return solve_rlc(matrix, currents, caps, shunt_F={"S1": 100e-12})

        with patch.object(pm, "VIA_ENTRY_FACTOR", float("nan")):
            r = harmonic.harmonic_loss(
                g.geometry, plan, stack, 500e3, phasors={1: {"P1": 1., "S1": -1.},
                                                        2: {"P1": 1., "S1": 2j}},
                temp_C=100., core=g.core, mat=g.material, gap_mm=g.gap_mm,
                distributed=distribute)
        first, second = r["rows"]
        self.assertFalse(np.allclose(first["R_ohm"], second["R_ohm"]))
        z1, z2 = np.array(first["R_ohm"]), np.array(second["R_ohm"])
        self.assertAlmostEqual(first["P_field_W"], z1[0, 0] + z1[1, 1] - 2*z1[0, 1])
        self.assertAlmostEqual(second["P_field_W"], z2[0, 0] + 4*z2[1, 1])
        self.assertNotAlmostEqual(second["P_W"], second["P_field_W"])
        self.assertGreater(r["P_dielectric_W"], 0.)
        self.assertAlmostEqual(sum(row["rlc"]["P_input_W"] for row in r["rows"]),
                               r["P_W"] + r["P_dielectric_W"])
        self.assertAlmostEqual(sum(w["P_W"] for w in r["windings"].values()), r["P_W"])


if __name__ == "__main__":
    unittest.main()
