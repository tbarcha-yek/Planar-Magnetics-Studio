"""Checks for v7.10.1. Run with python -m unittest discover.

Every group starts from a fixture of the independent engineering audit of
v7.10.0 (11 December 2026): the input it used, the figure it reproduced, and
the figure that the physics gives. Where the audit gave a hand calculation it
is written out here again, so that no check rests on the code it examines.
"""
import math
import unittest
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as vis


class _Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Path(pm.__file__).resolve().parent
        cls.cores = pm.load_core_library(cls.app / "planar_magnetics_cores.json")
        cls.models = pm.load_material_library(cls.app / "planar_magnetics_materials.json")
        cls.entry = cls.cores["ER23/3.6/13"]
        cls.core = pm.core_from_json(cls.entry)
        cls.mat = pm.mat_adapter(cls.entry, cls.models["3F36_simple"])
        cls.wide = pm.derive(cls.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5))
        cls.film = dict(cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        W = pm.Winding
        # the three run-guide examples (examples/*.json), built here by hand
        cls.forward = (pm.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2, 2)]),
                       pm.Stackup(["P1", "S1"] * 4 + ["P1", "-"],
                                  layer_turns=[1, 1, 2, 1, 3, 2, 4, 2, 5, None], **cls.film), 0.0)
        cls.flyback = (pm.WindingPlan("transformer", [W("P1", "primary", 4), W("S1", "secondary", 2)]),
                       pm.Stackup(["P1", "P1", "S1", "S1", "P1", "P1"],
                                  layer_turns=[1, 2, 1, 2, 3, 4], **cls.film), 0.2)
        cls.inductor = (pm.WindingPlan("inductor", [W("P1", "primary", 3, 2)]),
                        pm.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3], **cls.film), 0.3)

    def op(self, design, V_on, t_on_s, currents, f_sw_hz=350e3, **more):
        plan, stack, gap = design
        return pm.operating_point(self.wide, plan, stack, self.core, self.mat, V_on, t_on_s, f_sw_hz,
                                  currents, temp_C=25.0, gap_mm=gap, **more)

    def badge(self, design, result):
        plan = design[0]
        return vis.summarize_op(result, plan, pm.winding_colors(plan))["badge"]

    @staticmethod
    def drawn(fig):
        FigureCanvasAgg(fig).draw()
        return [t.get_text() for t in fig.texts] + [t.get_text() for ax in fig.axes for t in ax.texts]


# ------------------------------------------------------------------------------
# 1. waveform copper loss: what the harmonic sum holds, and what the inputs allow
# ------------------------------------------------------------------------------
class NarrowPulseTests(_Bench):
    """Audit page 2: forward pulses, 28 V, P1 1 A and S1 2.5 A RMS, 25 °C."""
    DRIVE = {"P1": 1.0, "S1": 2.5}
    # frequency, on-time, AC current squared inside the sum, what v7.10.0 called the copper loss
    ROWS = ((1e3, 0.5e-6, 0.1979, 5.819), (350e3, 5.714e-9, 0.2251, 12.466), (2e6, 10e-9, 0.3882, 22.263))

    def floor(self):
        plan, stack, _gap = self.forward
        dc = pm.winding_dcr(self.wide, plan, stack, 25.0)["windings"]
        return sum(i * i * dc[n]["R_total"] for n, i in self.DRIVE.items()), dc

    def test_no_pulse_costs_less_than_its_rms_on_the_dc_resistance(self):
        floor, dc = self.floor()
        # the audit's hand value: 1² × 12.9116 + 2.5² × 2.6274 = 29.3326 mW
        self.assertAlmostEqual(floor * 1e3, 29.3326, delta=5e-4)
        for f, t_on, share, before in self.ROWS:
            with self.subTest(f=f):
                res = self.op(self.forward, 28.0, t_on, self.DRIVE, f_sw_hz=f, waveform="pulse")
                wave = res["waveform"]
                self.assertAlmostEqual(wave["ac_resolved"], share, delta=5e-5)
                # what the summed harmonics alone give is the earlier figure, below the floor
                inside = res["P_cu_W"] - wave["P_rest_W"]
                self.assertAlmostEqual(inside * 1e3, before, delta=1.5e-3)
                self.assertLess(inside, floor)
                self.assertGreaterEqual(res["P_cu_W"], floor)
                for name, w in res["windings"].items():
                    above = w["I_ac_rms"] ** 2 * (1.0 - w["ac_resolved"])
                    self.assertGreaterEqual(w["P_ac_rest_W"], above * dc[name]["R_total"])
                    self.assertGreaterEqual(w["P_cu_W"], self.DRIVE[name] ** 2 * dc[name]["R_total"])
                    self.assertAlmostEqual(w["P_cu_W"], w["P_dc_W"] + w["P_ac_W"], places=15)
                self.assertAlmostEqual(wave["P_rest_W"], sum(w["P_ac_rest_W"] for w in res["windings"].values()),
                                       places=15)

    def test_a_sum_that_holds_too_little_is_called_a_lower_estimate(self):
        for f, t_on, share, _before in self.ROWS:
            with self.subTest(f=f):
                res = self.op(self.forward, 28.0, t_on, self.DRIVE, f_sw_hz=f, waveform="pulse")
                self.assertTrue(res["copper_lower_estimate"])
                self.assertTrue(res["currents_ok"])
                self.assertEqual(self.badge(self.forward, res), ("COPPER LOSS IS A LOWER ESTIMATE", "warn"))
                tile = vis.summarize_op(res, self.forward[0], pm.winding_colors(self.forward[0]))["tiles"][3]
                self.assertEqual((tile["label"], tile["badge"]), ("Copper loss", ("LOWER BOUND", "warn")))
                note = res["waveform"]["notes"][-1]
                self.assertIn("%.0f %% of the AC current squared" % (100 * share), note)
                self.assertIn("lower estimate", note)
                fig = Figure(figsize=(10.9, 4.0))
                vis.figure_op(fig, res, self.forward[0], pm.winding_colors(self.forward[0]))
                self.assertTrue(any("lower estimate" in text and "%.0f %%" % (100 * share) in text
                                    for text in self.drawn(fig)))

    def test_the_rest_meets_the_resistance_of_the_top_harmonics(self):
        """Billed at the loss-weighted resistance of the top tenth of the sum,
        never below the skin-effect resistance at the top harmonic."""
        plan, stack, _gap = self.forward
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        segments = pm.ideal_winding_waveforms(plan, "pulse", 0.002, self.DRIVE)["segments"]
        for harmonics in (20, 57, 200):
            got = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, 25.0, core=self.core,
                                           harmonics=harmonics, R_turn_dc=r_turn, mat=self.mat)
            spectra = {n: pm.waveform_spectrum(segments[n], harmonics) for n in self.DRIVE}
            top = max(3, harmonics // 10)
            for name, w in got["windings"].items():
                c2 = 2.0 * np.abs(spectra[name]["c"]) ** 2
                above = w["I_ac_rms"] ** 2 - float(c2.sum())
                self.assertAlmostEqual(w["ac_resolved"], float(c2.sum()) / w["I_ac_rms"] ** 2, places=12)
                self.assertAlmostEqual(w["P_ac_rest_W"], above * w["R_top_ohm"], places=15)
                self.assertGreater(w["R_top_ohm"], w["R_dc_ohm"])
                # within the range the last harmonics span: the two windings carry the same
                # pulse here, so each harmonic has one effective resistance per winding
                per = []
                for k in range(harmonics - top + 1, harmonics + 1):
                    one = pm.ac_resistance(self.wide, plan, stack, k * 350e3, 25.0, core=self.core,
                                           R_turn_dc=r_turn, mat=self.mat,
                                           winding_currents={"P1": 1.0, "S1": -2.5})
                    per.append(one["windings"][name]["P_cu_W"] / self.DRIVE[name] ** 2)
                self.assertGreaterEqual(w["R_top_ohm"], min(per) * (1 - 1e-9))
                self.assertLessEqual(w["R_top_ohm"], max(per) * (1 + 1e-9))
            self.assertAlmostEqual(got["ac_resolved"], min(w["ac_resolved"] for w in got["windings"].values()),
                                   places=15)

    def test_unequal_edges_and_a_near_null_harmonic(self):
        plan, stack, _gap = self.forward
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 100.)

        def pulse(amp, edge):
            return [(0., edge, 0., amp), (edge, .5, amp, amp), (.5, .5+edge, amp, 0.)]

        def loss(segments, count):
            return pm.copper_loss_waveforms(self.wide, plan, stack, 500e3, segments, 100.,
                                             core=self.core, harmonics=count, R_turn_dc=r_turn)

        for edge in (.025, .026, .027):
            waves = {"P1": pulse(1., .005), "S1": pulse(-2.5, edge)}
            short = loss(waves, 40)
            long = loss(waves, 2000)
            for name in waves:
                estimated = short["windings"][name]["P_W"]
                resolved = long["windings"][name]["P_W"] - long["windings"][name]["P_ac_rest_W"]
                self.assertLessEqual(estimated, resolved)
                self.assertAlmostEqual(estimated / resolved, 1., delta=.02)

        # An open winding has no transport current even when the other
        # winding's high-frequency field heats it.
        waves = {"P1": iter(pulse(1., .005))}
        open_port = loss(waves, 40)["windings"]["S1"]
        self.assertEqual(open_port["I_rms"], 0.)
        self.assertGreater(open_port["P_ac_rest_W"], 0.)
        self.assertTrue(math.isfinite(open_port["R_top_ohm"]))

    def test_more_harmonics_never_lower_the_total(self):
        plan, stack, _gap = self.forward
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        segments = pm.ideal_winding_waveforms(plan, "pulse", 0.002, self.DRIVE)["segments"]
        totals = []
        for harmonics in (10, 20, 50, 100, 200):
            got = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, 25.0, core=self.core,
                                           harmonics=harmonics, R_turn_dc=r_turn, mat=self.mat)
            totals.append(sum(w["P_W"] for w in got["windings"].values()))
        self.assertTrue(all(b > a for a, b in zip(totals, totals[1:])), totals)

    def test_documented_operating_points_hold_their_current(self):
        """Audit page 2, shipped worksheet control: 99.22 %, 98.81 % and above
        99.99 % inside the sum; 10.758, 60.012 and 42.715 mW from the harmonics."""
        rows = ((self.forward, 28.0, 1e-6, {"P1": .6, "S1": 1.5}, {}, 0.9922, 10.758),
                (self.flyback, 24.0, .8e-6, {"P1": 1.2573, "S1": 2.5146}, dict(B_start_mT=0.0), 0.9881, 60.012),
                (self.inductor, 7.0, 1.190476e-6, {"P1": 3.2856}, dict(B_start_mT=8.09973), 0.99995, 42.715))
        for design, v, t_on, currents, more, share, inside in rows:
            with self.subTest(kind=design[0].kind, gap=design[2]):
                res = self.op(design, v, t_on, currents, **more)
                wave = res["waveform"]
                self.assertAlmostEqual(wave["ac_resolved"], share, delta=6e-5)
                self.assertAlmostEqual((res["P_cu_W"] - wave["P_rest_W"]) * 1e3, inside, delta=1e-3)
                self.assertGreater(wave["P_rest_W"], 0.0)
                self.assertLess(wave["P_rest_W"], 0.06 * res["P_cu_W"])
                self.assertFalse(res["copper_lower_estimate"])
                self.assertTrue(res["currents_ok"])
                self.assertEqual(wave["mismatch"], [])
                self.assertEqual(self.badge(design, res)[1], "ok")

    def test_results_show_the_share_the_rest_and_the_signed_dc(self):
        try:
            import planar_magnetics_dialogs as dialogs
        except ImportError:                                  # no tkinter on this machine
            return
        res = self.op(self.forward, 28.0, 1e-6, self.DRIVE)
        metrics, tables = dialogs._report_data("op", res)
        rows = {title: body for title, _columns, body in tables}
        quantities = {row[0]: row for row in rows["Magnetic and loss quantities"]}
        self.assertEqual(quantities["AC current squared inside the sum"][1], "99.22")
        self.assertEqual(float(quantities["Copper loss billed for the rest, in the AC part"][1]),
                         round(res["waveform"]["P_rest_W"], 4))
        copper = next(body for title, body in rows.items() if title.startswith("Copper loss:"))
        dc = {row[0]: row[2] for row in copper}
        # pulses of duty 0.35: the mean is RMS × sqrt(0.35), secondaries against primaries
        self.assertEqual(dc, {"P1": "%+.3f" % math.sqrt(.35), "S1": "%+.3f" % (-2.5 * math.sqrt(.35))})
        self.assertAlmostEqual(5 * float(dc["P1"]) + 2 * float(dc["S1"]), res["net_dc_At"], delta=3e-3)
        self.assertNotIn("Currents and volt-seconds", dict(metrics))
        # the report text carries the same sign
        fig = Figure(figsize=(10, 5))
        plan, stack, gap = self.forward
        pm.render_op_fig(fig, self.wide, plan, stack, self.core, "3F36", self.mat, 28.0, 1e-6, 350e3,
                         self.DRIVE, temp_C=25.0, gap_mm=gap)
        text = "\n".join(self.drawn(fig))
        self.assertIn("S1   2.500 A RMS: DC %+.3f, AC" % (-2.5 * math.sqrt(.35)), text)
        self.assertIn("The harmonics hold 99.22 % of the AC current squared.", text)


class DriveConsistencyTests(_Bench):
    """Audit page 2: an energized inductor entered at 0 A, and a continuous
    flyback whose secondary takes up 8 % of the primary's ampere-turns."""

    def test_energized_inductor_without_current_gets_no_pass(self):
        res = self.op(self.inductor, 7.0, 1e-6, {"P1": 0.0}, B_start_mT=0.0)
        self.assertAlmostEqual(res["dI_mag_A"], 3.899, delta=5e-4)
        self.assertAlmostEqual(res["dB_mT"], 46.481, delta=5e-4)
        self.assertEqual(res["P_cu_W"], 0.0)
        # every limit is still met, which is why v7.10.0 showed a green badge
        self.assertTrue(all(passed is not False for _name, passed in res["checks"]))
        self.assertFalse(res["currents_ok"])
        least = 3.899 * math.sqrt(0.35 / 3.0)                # the ramp alone, from zero
        (sentence,) = res["waveform"]["mismatch"]
        self.assertIn("P1 carries no current", sentence)
        self.assertIn("%.3f A RMS even from zero" % least, sentence)
        self.assertEqual(self.badge(self.inductor, res), ("CURRENTS DO NOT FIT THE VOLT-SECONDS", "warn"))
        fig = Figure(figsize=(10.9, 4.0))
        vis.figure_op(fig, res, self.inductor[0], pm.winding_colors(self.inductor[0]))
        self.assertTrue(any(text.startswith("▲  P1 carries no current") for text in self.drawn(fig)))

    def test_inductor_current_is_measured_against_the_ramp(self):
        least = 3.899 * math.sqrt(0.35 / 3.0)
        self.assertAlmostEqual(least, 1.332, delta=5e-4)
        for current, fits in ((1.0, False), (0.99 * least, False), (0.997 * least, True),
                              (1.4, True), (3.0, True)):
            with self.subTest(current=current):
                res = self.op(self.inductor, 7.0, 1e-6, {"P1": current}, B_start_mT=0.0)
                self.assertEqual(res["currents_ok"], fits)
                self.assertEqual(bool(res["waveform"]["mismatch"]), not fits)
                self.assertEqual(len(res["waveform"]["mismatch_short"]), len(res["waveform"]["mismatch"]))
                if not fits:
                    self.assertIn("%.3f A RMS cannot carry the ramp" % current, res["waveform"]["mismatch"][0])
                    self.assertIn("scaled to the RMS entered", res["waveform"]["mismatch"][0])
        # a limit over its mark still comes first
        hot = self.op(self.inductor, 7.0, 1e-6, {"P1": 1.0}, B_start_mT=0.0, J_limit_A_mm2=0.5)
        self.assertEqual(self.badge(self.inductor, hot)[1], "bad")
        # the whole RMS as a sine models no ramp, and makes no statement about it
        sine = self.op(self.inductor, 7.0, 1e-6, {"P1": 0.0}, B_start_mT=0.0, waveform="sine")
        self.assertTrue(sine["currents_ok"])

    def test_continuous_flyback_hands_its_ampere_turns_over(self):
        res = self.op(self.flyback, 24.0, .8e-6, {"P1": 2.0, "S1": 0.5}, B_start_mT=0.0)
        wave = res["waveform"]
        self.assertEqual(wave["mode"], "continuous")
        (_a, _b, _valley, peak), = wave["segments"]["P1"]
        (_c, _d, top, _low), = wave["segments"]["S1"]
        self.assertAlmostEqual(4 * peak, 22.583, delta=5e-4)
        self.assertAlmostEqual(2 * top, 1.760, delta=5e-4)
        self.assertFalse(res["currents_ok"])
        (sentence,) = wave["mismatch"]
        for part in ("P1 holds 22.583 A·turn", "pick up 1.760 (8 %)", "S1 would carry 6.414 A RMS"):
            self.assertIn(part, sentence)
        self.assertEqual(self.badge(self.flyback, res), ("CURRENTS DO NOT FIT THE VOLT-SECONDS", "warn"))
        # the RMS it names closes the gap: the secondary starts where the primary stops
        fitted = self.op(self.flyback, 24.0, .8e-6, {"P1": 2.0, "S1": 6.414}, B_start_mT=0.0)
        (_a, _b, valley, peak), = fitted["waveform"]["segments"]["P1"]
        (_c, _d, top, low), = fitted["waveform"]["segments"]["S1"]
        self.assertAlmostEqual(2 * top / (4 * peak), 1.0, delta=2e-4)
        self.assertAlmostEqual(2 * low / (4 * valley), 1.0, delta=2e-4)
        self.assertTrue(fitted["currents_ok"])
        # 6.4 A is 72 A/mm² at the crowded edge of this foil: a limit now, not a mismatch
        self.assertEqual(self.badge(self.flyback, fitted), ("1 CHECK OVER LIMIT", "bad"))
        self.assertEqual(self.badge(self.flyback, self.op(self.flyback, 24.0, .8e-6, {"P1": 2.0, "S1": 6.414},
                                                          B_start_mT=0.0, J_limit_A_mm2=100.0))[1], "ok")
        # one tenth either way is let through, more is not
        for current, fits in ((0.92 * 6.414, True), (1.08 * 6.414, True), (0.88 * 6.414, False),
                              (1.12 * 6.414, False)):
            with self.subTest(current=current):
                self.assertEqual(self.op(self.flyback, 24.0, .8e-6, {"P1": 2.0, "S1": current},
                                         B_start_mT=0.0)["currents_ok"], fits)

    def test_discontinuous_flyback_needs_the_ramp_in_its_primary(self):
        # the documented point is the ramp from zero itself: 4.1155 A over 28 % of the period
        self.assertAlmostEqual(4.1155 * math.sqrt(0.28 / 3.0), 1.2573, delta=1e-4)
        good = self.op(self.flyback, 24.0, .8e-6, {"P1": 1.2573, "S1": 2.5146}, B_start_mT=0.0)
        self.assertEqual((good["waveform"]["mode"], good["currents_ok"]), ("discontinuous", True))
        (_a, _b, _zero, peak), = good["waveform"]["segments"]["P1"]
        (_c, _d, top, _end), = good["waveform"]["segments"]["S1"]
        self.assertAlmostEqual(2 * top, 4 * peak, places=9)
        low = self.op(self.flyback, 24.0, .8e-6, {"P1": 0.6, "S1": 1.0}, B_start_mT=0.0)
        self.assertFalse(low["currents_ok"])
        self.assertIn("1.257 A RMS even from zero", low["waveform"]["mismatch"][0])
        off = self.op(self.flyback, 24.0, .8e-6, {"P1": 0.0, "S1": 1.0}, B_start_mT=0.0)
        self.assertFalse(off["currents_ok"])
        # secondaries too large to fall to zero cannot start where the primary stops
        spread = self.op(self.flyback, 24.0, .8e-6, {"P1": 1.2573, "S1": 9.0}, B_start_mT=0.0)
        self.assertFalse(spread["currents_ok"])
        self.assertIn("Ampere-turns are continuous in a flyback", spread["waveform"]["mismatch"][0])

    def test_forward_pulses_and_a_part_at_rest_raise_nothing(self):
        for design, currents in ((self.forward, {"P1": 1.0, "S1": 1.0}), (self.forward, {"P1": 0.0, "S1": 2.5}),
                                 (self.forward, {"P1": 0.0, "S1": 0.0})):
            res = self.op(design, 28.0, 1e-6, currents)
            self.assertTrue(res["currents_ok"])
            self.assertEqual(res["waveform"]["mismatch"], [])

    def test_mismatch_reaches_the_results_and_the_report(self):
        res = self.op(self.inductor, 7.0, 1e-6, {"P1": 0.0}, B_start_mT=0.0)
        plan, stack, gap = self.inductor
        fig = Figure(figsize=(10, 5))
        pm.render_op_fig(fig, self.wide, plan, stack, self.core, "3F36", self.mat, 7.0, 1e-6, 350e3,
                         {"P1": 0.0}, temp_C=25.0, gap_mm=gap, B_start_mT=0.0)
        text = "\n".join(self.drawn(fig))
        self.assertIn("CURRENTS AND VOLT-SECONDS DO NOT AGREE", text)
        self.assertIn(res["waveform"]["mismatch"][0], text)
        try:
            import planar_magnetics_dialogs as dialogs
        except ImportError:                                  # no tkinter on this machine
            return
        metrics, _tables = dialogs._report_data("op", res)
        self.assertEqual(dict(metrics)["Currents and volt-seconds"], "Do not agree")


class ResetAssumptionTests(_Bench):
    """Audit page 5: a flyback waveform chosen on an ungapped core inherited the
    forward converter's reset to zero and was given a flux pass."""

    def test_only_a_forward_drive_is_assumed_to_reset(self):
        # as a continuous flyback 0.6 A in the primary hands 6.149 A·turn to the secondary
        ripple = 28.0 * 1e-6 / (25 * pm.resolve_A_L_nH(self.mat, self.core, 0.0) * 1e-9)
        valley = (math.sqrt(4 * .6 ** 2 / .35 - ripple ** 2 / 3) - ripple) / 2
        ratio = valley / (valley + ripple)
        handed = 5 * (valley + ripple) / 2 * math.sqrt(.65 * (1 + ratio + ratio ** 2) / 3)
        for shape, basis, checked in (("auto", "assumed_zero", True), ("pulse", "assumed_zero", True),
                                      ("sine", "assumed_zero", True), ("flyback", "unknown", None)):
            currents = {"P1": .6, "S1": handed if shape == "flyback" else 1.5}
            with self.subTest(shape=shape):
                res = self.op(self.forward, 28.0, 1e-6, currents, waveform=shape)
                self.assertTrue(res["currents_ok"])
                self.assertEqual((res["flux_basis"], res["B_ok"]), (basis, checked))
                if checked is None:
                    self.assertIsNone(res["B_peak_mT"])
                    self.assertTrue(res["flux_note"].startswith("Swing only."))
                    self.assertEqual(self.badge(self.forward, res), ("FLUX PEAK NOT CHECKED", "warn"))
        entered = self.op(self.forward, 28.0, 1e-6, currents, waveform="flyback", B_start_mT=0.0)
        self.assertEqual(self.badge(self.forward, entered)[1], "ok")
        # the forward's own balanced currents are no flyback: 73 % handed over
        unfit = self.op(self.forward, 28.0, 1e-6, {"P1": .6, "S1": 1.5}, waveform="flyback", B_start_mT=0.0)
        self.assertFalse(unfit["currents_ok"])
        self.assertEqual((entered["flux_basis"], entered["B_ok"]), ("entered", True))
        # gapped parts never had the assumption
        for design, v, t_on, drive in ((self.flyback, 24.0, .8e-6, {"P1": 1.2573, "S1": 2.5146}),
                                       (self.inductor, 7.0, 1.190476e-6, {"P1": 3.2856})):
            self.assertEqual(self.op(design, v, t_on, drive)["flux_basis"], "unknown")


# ------------------------------------------------------------------------------
# 2. the Q3D layer matrix: what the reference does, and what is read at all
# ------------------------------------------------------------------------------
def q3d_table(nets, matrix, title="Capacitance Matrix", units="C Units:pF", head=()):
    rows = ["\t" + "\t".join(nets)]
    rows += [net + "\t" + "\t".join("%.12g" % v for v in row) for net, row in zip(nets, matrix)]
    return "\n".join([*head, *([units] if units else []), *([title] if title else []), *rows]) + "\n"


class _Q3dBench(_Bench):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import tempfile
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.base = Path(cls._tmp.name)
        W = pm.Winding
        # the smallest designs the reduction takes: one layer per winding, and one layer alone
        cls.pair = (pm.WindingPlan("transformer", [W("P1", "primary", 1), W("S1", "secondary", 1)]),
                    pm.Stackup(["P1", "S1"], **cls.film))
        cls.single = (pm.WindingPlan("inductor", [W("P1", "primary", 1)]), pm.Stackup(["P1"], **cls.film))

    def nets(self, design):
        placements, _, _ = pm.assemble_stack3d(self.wide, *design)
        return [pm.layer_net_name(pl) for pl in sorted(placements, key=lambda pl: pl.layer)]

    def file(self, name, text):
        path = self.base / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def reduce(self, design, nets, matrix, **options):
        return pm.reduce_layer_capacitance(nets, np.array(matrix, dtype=float), self.wide, *design, **options)


class Q3dReferenceTests(_Q3dBench):
    """Audit page 3: 10 pF between two windings and 20 pF from each to one
    isolated conductor is 20 pF across the windings by charge neutrality
    (the conductor settles at half the voltage: 10 + 20 x 0.5). v7.10.0 read
    10 pF when the conductor was the reference."""
    COUPON = [[30.0, -10.0, -20.0], [-10.0, 30.0, -20.0], [-20.0, -20.0, 40.0]]

    def test_floating_common_conductor_couples_in_series(self):
        layers = self.nets(self.pair)
        for name, options in (("GND", {}), ("CHASSIS", {}), ("CORE", {}), ("CORE", dict(core="grounded"))):
            with self.subTest(conductor=name, **options):
                got = self.reduce(self.pair, layers + [name], self.COUPON, **options)
                self.assertEqual(got["reference"]["treated_as"], "floating")
                for key in ("seen", "seen_mean"):
                    self.assertAlmostEqual(got[key]["barrier"], 20.0, places=9)
                    self.assertAlmostEqual(got[key][("P1", "S1")], 20.0, places=9)
                # one turn at 0.5 V mean with 1/12 V² of spread, facing 30 pF in all: 30 / 12
                self.assertAlmostEqual(got["seen"]["P1"], 2.5, places=9)
                self.assertAlmostEqual(got["seen_mean"]["P1"], 0.0, places=9)

    def test_grounded_reference_keeps_the_direct_and_the_guarded_values(self):
        layers = self.nets(self.pair)
        for name, options, barrier in (("GND", {}, 10.0), ("CORE", dict(core="grounded"), 10.0),
                                       # a core left floating is no part of a grounded reference
                                       ("CORE", dict(core="floating"), 20.0)):
            with self.subTest(conductor=name, **options):
                got = self.reduce(self.pair, layers + [name], self.COUPON, reference="grounded", **options)
                self.assertEqual(got["reference"]["treated_as"], "grounded")
                self.assertAlmostEqual(got["seen"]["barrier"], barrier, places=9)
                self.assertAlmostEqual(got["seen_mean"]["barrier"], barrier, places=9)
        got = self.reduce(self.pair, layers + ["GND"], self.COUPON, reference="grounded")
        # by hand: P1 rises from 0 to 1 V, S1 floats to 1/6 V, the reference is at zero.
        # 10 (1/12 + 1/9) + 20 / 3 + 20 / 36 = 55 / 6 pF; without the spread 20 / 3 pF.
        self.assertAlmostEqual(got["seen"]["P1"], 55.0 / 6.0, places=9)
        self.assertAlmostEqual(got["seen_mean"]["P1"], 20.0 / 3.0, places=9)
        # what each winding holds to the reference stays on record either way
        for mode in ("floating", "grounded"):
            held = self.reduce(self.pair, layers + ["GND"], self.COUPON, reference=mode)["to_reference_pF"]
            self.assertAlmostEqual(held["P1_IN"] + held["P1_OUT"], 20.0, places=9)
            self.assertAlmostEqual(held["S1_IN"] + held["S1_OUT"], 20.0, places=9)
        with self.assertRaises(ValueError):
            self.reduce(self.pair, layers + ["GND"], self.COUPON, reference="open")

    def test_without_a_path_to_the_reference_the_choice_changes_nothing(self):
        layers = self.nets(self.pair)
        control = [[10.0, -10.0], [-10.0, 10.0]]
        floating = self.reduce(self.pair, layers, control)
        grounded = self.reduce(self.pair, layers, control, reference="grounded")
        for key in floating["seen"]:
            self.assertAlmostEqual(floating["seen"][key], grounded["seen"][key], places=12)
        self.assertAlmostEqual(floating["seen"]["barrier"], 10.0, places=12)
        self.assertAlmostEqual(floating["seen"]["P1"], 10.0 / 12.0, places=12)
        # the toolkit's own network has no reference either: the shipped values stand
        plan, stack, _gap = self.forward
        for mode in ("floating", "grounded"):
            own = pm.layer_capacitance_matrix(self.wide, plan, stack, core=self.core)
            got = pm.reduce_layer_capacitance(own["names"], own["C_pF"], self.wide, plan, stack,
                                              reference=mode)
            caps = pm.winding_capacitances(self.wide, plan, stack, core=self.core)
            self.assertAlmostEqual(got["seen"]["barrier"], caps["C_iso_pF"], places=6)

    def test_one_layer_over_a_reference_has_a_positive_self_capacitance(self):
        """Audit page 3: 12 pF from one turn to the reference. Floating, the
        reference sits at the turn's mean and only the spread stores energy:
        12 / 12 = 1 pF. Grounded, with the turn's OUT end on it: 12 / 3 = 4 pF.
        v7.10.0 reported -2 pF."""
        layers = self.nets(self.single)
        matrix = [[12.0, -12.0], [-12.0, 12.0]]
        floating = self.reduce(self.single, layers + ["GND"], matrix)
        np.testing.assert_allclose(floating["C_pF"], [[4.0, 2.0], [2.0, 4.0]], atol=1e-12)
        self.assertAlmostEqual(floating["seen"]["P1"], 1.0, places=12)
        self.assertAlmostEqual(floating["seen_mean"]["P1"], 0.0, places=12)
        grounded = self.reduce(self.single, layers + ["GND"], matrix, reference="grounded")
        self.assertAlmostEqual(grounded["seen"]["P1"], 4.0, places=12)
        self.assertAlmostEqual(grounded["seen_mean"]["P1"], 3.0, places=12)

    def physical(self, design, seed, core_nets=1, ground=True):
        """A random network no solver made: positive capacitors between every
        two nets, and from every net to the reference."""
        rng = np.random.default_rng(seed)
        nets = self.nets(design) + ["CORE_%d" % k for k in range(core_nets)]
        n = len(nets)
        c = np.triu(rng.uniform(0.2, 9.0, (n, n)), 1)
        c = c + c.T
        to_ref = rng.uniform(0.5, 6.0, n) if ground else np.zeros(n)
        return nets, np.diag(c.sum(axis=1) + to_ref) - c, to_ref

    def test_reference_floating_is_the_reference_drawn_as_one_more_floating_conductor(self):
        """The same network with its reference written out as a net of its own,
        named as a core and left floating, has no reference left at all. Both
        must be seen alike: that is what no net charge on it means."""
        plan, stack, _gap = self.flyback
        for seed in (3, 4, 5):
            nets, M, to_ref = self.physical((plan, stack), seed)
            n = len(nets)
            drawn = np.zeros((n + 1, n + 1))
            drawn[:n, :n] = M
            drawn[:n, n] = drawn[n, :n] = -to_ref
            drawn[n, n] = to_ref.sum()
            implicit = pm.reduce_layer_capacitance(nets, M, self.wide, plan, stack)
            explicit = pm.reduce_layer_capacitance(nets + ["CORE_REFERENCE"], drawn, self.wide, plan, stack)
            np.testing.assert_allclose(explicit["C_pF"].sum(axis=1), 0.0, atol=1e-9)
            for key in ("seen", "seen_mean"):
                for name, value in implicit[key].items():
                    self.assertAlmostEqual(value, explicit[key][name], places=9, msg=(seed, key, name))
            # and it differs from what v7.10.0 did, which struck the paths out
            struck = implicit["C_pF"] - np.diag(implicit["C_pF"].sum(axis=1))
            self.assertGreater(implicit["seen"]["barrier"], -struck[:2, 2:].sum() + 0.1)

    def test_self_capacitance_is_never_negative(self):
        for design in (self.forward[:2], self.flyback[:2], self.inductor[:2]):
            for seed in range(6):
                nets, M, _to_ref = self.physical(design, 20 + seed, core_nets=seed % 3)
                for core in ("floating", "grounded"):
                    for mode in ("floating", "grounded"):
                        got = pm.reduce_layer_capacitance(nets, M, self.wide, *design, core=core,
                                                          reference=mode)
                        for key in ("seen", "seen_mean"):
                            for name, value in got[key].items():
                                self.assertGreaterEqual(value, -1e-9, msg=(seed, core, mode, key, name))

    def test_noise_below_zero_is_not_carried_into_a_series_path(self):
        # a solve that leaves one terminal 0.3 pF short of zero and the other 0.31 pF over
        layers = self.nets(self.pair)
        noisy = [[10.31, -10.0], [-10.0, 9.7]]
        got = self.reduce(self.pair, layers, noisy)
        self.assertAlmostEqual(got["seen"]["barrier"], 10.0, delta=0.2)
        self.assertGreater(got["seen"]["P1"], 0.0)

    def test_report_window_and_tables_say_what_the_reference_does(self):
        layers = self.nets(self.pair)
        path = self.file("coupon.txt", q3d_table(layers + ["GND"], self.COUPON))
        floating = pm.reduce_q3d_layer_matrix(path, self.wide, *self.pair)
        grounded = pm.reduce_q3d_layer_matrix(path, self.wide, *self.pair, reference="grounded")
        self.assertAlmostEqual(floating["fea"]["seen"]["barrier"], 20.0, places=9)
        self.assertAlmostEqual(grounded["fea"]["seen"]["barrier"], 10.0, places=9)
        self.assertIn("Reference (GND, the solver's own): left floating, no net charge on it.",
                      floating["report"])
        self.assertIn("the reference left floating", floating["report"])
        self.assertIn("Reference (GND, the solver's own): grounded.", grounded["report"])
        self.assertIn("as a guarded bridge reads it", grounded["report"])
        try:
            import planar_magnetics_dialogs as dialogs
        except ImportError:                                  # no tkinter on this machine
            return
        for result, state in ((floating, "left floating"), (grounded, "grounded")):
            titles = [title for title, _columns, _rows in dialogs._report_data("q3d", result)[1]]
            self.assertIn("Seen from outside, reference " + state, titles)


class Q3dReaderTests(_Q3dBench):
    """Audit page 6: a file headed Inductance Matrix was read as capacitance,
    an energy-indefinite matrix was reduced, and the toolkit's own expected
    file came back labelled as a solve."""
    GOOD = [[30.0, -10.0], [-10.0, 30.0]]

    def test_another_quantity_is_refused(self):
        layers = self.nets(self.pair)
        cases = (("inductance.txt", q3d_table(layers, [[120, 100], [100, 120]], "Inductance Matrix",
                                              "L Units:nH"), "Inductance Matrix"),
                 ("ac_r.txt", q3d_table(layers, [[12, 1], [1, 12]], "AC Resistance Matrix",
                                        "R Units:mOhm, L Units:nH"), "AC Resistance Matrix"),
                 ("g.txt", q3d_table(layers, self.GOOD, "Conductance Matrix", "G Units:mSie"),
                  "Conductance Matrix"),
                 # no title at all, and a unit that is not a capacitance
                 ("units_only.txt", q3d_table(layers, [[120, 100], [100, 120]], None, "L Units: nH"),
                  "L Units (nH)"))
        for name, text, said in cases:
            with self.subTest(file=name):
                with self.assertRaises(ValueError) as caught:
                    pm.read_capacitance_matrix(self.file(name, text))
                self.assertIn(said, str(caught.exception))
                with self.assertRaises(ValueError):
                    pm.reduce_q3d_layer_matrix(self.file(name, text), self.wide, *self.pair)

    def test_a_cg_export_with_its_other_sections_is_still_read(self):
        layers = self.nets(self.pair)
        text = "".join([
            "Setup1:LastAdaptive\nProblem Type:C\nC Units:pF, G Units:mSie\nFrequency: 1E+06 Hz\n\n",
            q3d_table(layers, self.GOOD, units=None), "\n",
            q3d_table(layers, [[1e-6, -1e-7], [-1e-7, 1e-6]], "Conductance Matrix", None), "\n",
            q3d_table(layers, [[1, 0.33], [0.33, 1]], "Capacitance Matrix Coupling Coefficient", None)])
        read = pm.read_capacitance_matrix(self.file("cg.txt", text))
        np.testing.assert_allclose(read["C_pF"], self.GOOD)
        self.assertEqual((read["unit"], read["unit_from"], read["form"], read["origin"]),
                         ("pF", "file", "Maxwell", "solve"))

    def test_a_matrix_no_conductors_can_have_is_refused(self):
        layers = self.nets(self.pair)
        # the audit's case: eigenvalues 11 and -9, and -18 pF to the reference in v7.10.0
        with self.assertRaises(ValueError) as caught:
            pm.read_capacitance_matrix(self.file("indefinite.txt", q3d_table(layers, [[1, -10], [-10, 1]])))
        self.assertIn("-9 pF", str(caught.exception))
        # the slack is measured against the row's own coefficient
        for short, accepted in ((0.01, True), (0.019, True), (0.03, False), (0.5, False)):
            matrix = [[10.0, -10.0 * (1 + short)], [-10.0 * (1 + short), 30.0]]
            path = self.file("short_%g.txt" % short, q3d_table(layers, matrix))
            if accepted:
                self.assertEqual(pm.read_capacitance_matrix(path)["form"], "Maxwell")
            else:
                with self.assertRaises(ValueError):
                    pm.read_capacitance_matrix(path)
        # the same holds at any size of number: the check has no absolute threshold
        scaled = np.array([[1.0, -10.0], [-10.0, 1.0]]) * 1e-9
        with self.assertRaises(ValueError):
            pm.read_capacitance_matrix(self.file("indefinite_small.txt", q3d_table(layers, scaled)))
        # SPICE form: a negative value to ground is a negative row sum
        with self.assertRaises(ValueError):
            pm.read_capacitance_matrix(self.file("spice_bad.txt", q3d_table(layers, [[-4.0, 10.0], [10.0, 5.0]])))
        spice = pm.read_capacitance_matrix(self.file("spice.txt", q3d_table(layers, [[20.0, 10.0], [10.0, 20.0]])))
        np.testing.assert_allclose(spice["C_pF"], self.GOOD)
        self.assertEqual(spice["form"], "SPICE")

    def test_a_file_without_a_unit_needs_one_from_the_user(self):
        layers = self.nets(self.pair)
        bare = self.file("bare.txt", q3d_table(layers, self.GOOD, title=None, units=None))
        self.assertEqual(pm.read_capacitance_matrix(bare)["unit_from"], "assumed")
        # the toolkit call may still fit the unit, and says that it did
        self.assertIn(pm.reduce_q3d_layer_matrix(bare, self.wide, *self.pair)["source"]["unit_from"],
                      ("assumed", "fitted"))
        with self.assertRaises(ValueError) as caught:
            pm.reduce_q3d_layer_matrix(bare, self.wide, *self.pair, unit_required=True)
        self.assertIn("does not state the unit", str(caught.exception))
        told = pm.reduce_q3d_layer_matrix(bare, self.wide, *self.pair, unit="pF", unit_required=True)
        self.assertEqual(told["source"]["unit_from"], "argument")
        stated = self.file("stated.txt", q3d_table(layers, self.GOOD))
        self.assertEqual(pm.reduce_q3d_layer_matrix(stated, self.wide, *self.pair,
                                                    unit_required=True)["source"]["unit_from"], "file")

    def test_the_toolkits_own_file_is_not_shown_as_a_solve(self):
        plan, stack, _gap = self.forward
        colors = pm.winding_colors(plan)
        own = str(self.base / "expected_layers.txt")
        pm.write_q3d_expected_layer_matrix(own, self.wide, plan, stack, core=self.core)
        self.assertTrue(Path(own).read_text(encoding="utf-8").startswith(pm.EXPECTED_FILE_MARK))
        replay = pm.reduce_q3d_layer_matrix(own, self.wide, plan, stack, core_dims=self.core,
                                            unit_required=True)
        self.assertEqual((replay["source"]["origin"], replay["source"]["column"]), ("expected", "expected"))
        report = replay["report"]
        self.assertTrue(report.startswith("Toolkit's own expected file reduced to the winding terminals"))
        self.assertIn("EXPECTED FILE, NOT A SOLVE", report)
        self.assertNotIn("Q3D", report.replace("Q3D MATRIX FORMAT", ""))
        summary = vis.summarize_q3d_layers(replay, plan, colors)
        self.assertEqual(summary["badge"], ("TOOLKIT'S OWN EXPECTED FILE, NOT A SOLVE", "warn"))
        self.assertFalse(any("Q3D" in tile["label"] for tile in summary["tiles"]))
        fig = Figure(figsize=(10.9, 4.0))
        vis.figure_q3d_layers(fig, replay, colors)
        shown = self.drawn(fig)
        self.assertTrue(any(text.startswith("dark = expected file") for text in shown))
        self.assertFalse(any("Q3D" in text for text in shown))
        legacy = Figure(figsize=(10, 5))
        pm.render_q3d_layer_fig(legacy, replay)
        self.assertIn("the toolkit's own expected file", legacy.axes[0].get_title())
        # the same numbers under a solver's header are a solve as far as a file can tell
        text = Path(own).read_text(encoding="utf-8").split("\n")
        solved = self.file("solved.txt", "\n".join(["Setup1:LastAdaptive"] + text[4:]))
        result = pm.reduce_q3d_layer_matrix(solved, self.wide, plan, stack, core_dims=self.core)
        self.assertEqual((result["source"]["origin"], result["source"]["column"]), ("solve", "Q3D"))
        self.assertTrue(result["report"].startswith("Q3D layer matrix reduced to the winding terminals"))
        self.assertIsNone(vis.summarize_q3d_layers(result, plan, colors)["badge"])
        try:
            import planar_magnetics_dialogs as dialogs
        except ImportError:                                  # no tkinter on this machine
            return
        metrics, tables = dialogs._report_data("q3d", replay)
        self.assertEqual(metrics[0], ("Source", "Toolkit's own file, not a solve"))
        self.assertFalse(any("Q3D" in str(cell) for _title, columns, _rows in tables for cell in columns))
        self.assertEqual(dialogs._report_data("q3d", result)[0][0][0], "Adjacent layers, Q3D")


# ------------------------------------------------------------------------------
# 3. inductance over the set tolerance, one core section per comparison, and
#    three windings whose leakage star is not passive
# ------------------------------------------------------------------------------
class SetToleranceTests(_Bench):
    """Audit page 5: ER23/3.6/13 in 3F36 is A_L = 2500 nH +/-25 % as a set and
    mu_i +/-20 % as a material. Three turns are 22.5 uH nominal, and the
    finished set allows 16.875 to 28.125 uH; v7.10.0 printed 18 to 27."""

    def test_the_finished_set_carries_its_own_tolerance(self):
        self.assertEqual((self.mat["A_L0_nH"], self.mat["A_L0_tol_pct"], self.mat["mu_i_tol_pct"]),
                         (2500.0, 25, 20))
        band = pm.inductance_tolerance(self.mat, self.core, 3)
        self.assertEqual((band["basis"], band["tol"]), ("set", 25))
        for key, want in (("L_H", 22.5e-6), ("L_low_H", 16.875e-6), ("L_high_H", 28.125e-6)):
            self.assertAlmostEqual(band[key] / want, 1.0, places=12)

    def test_a_small_gap_does_not_close_the_band(self):
        """At 1 um both of v7.10.0's sweeps stood at 22.500 uH: mu_i was varied
        under the nominal catalog value. The set varies as a set."""
        open_band = pm.inductance_tolerance(self.mat, self.core, 3)
        tiny = pm.inductance_tolerance(self.mat, self.core, 3, gap_mm=0.001)
        for key in ("L_H", "L_low_H", "L_high_H"):
            self.assertAlmostEqual(tiny[key] / open_band[key], 1.0, delta=1e-9)
        widths = []
        for gap in (0.0, 0.001, 0.01, 0.05, 0.3, 1.0):
            band = pm.inductance_tolerance(self.mat, self.core, 3, gap_mm=gap)
            self.assertLessEqual(band["L_low_H"], band["L_H"])
            self.assertGreaterEqual(band["L_high_H"], band["L_H"])
            widths.append((band["L_high_H"] - band["L_low_H"]) / band["L_H"])
        self.assertTrue(all(b <= a + 1e-12 for a, b in zip(widths, widths[1:])), widths)
        self.assertAlmostEqual(widths[0], 0.5, places=12)
        self.assertLess(widths[-1], 0.01)                   # a 1 mm gap leaves the core little say

    def test_through_a_gap_the_band_is_the_chain_with_the_set_varied(self):
        for gap, bond in ((0.3, 0.0), (0.3, 10.0), (0.05, 0.0)):
            band = pm.inductance_tolerance(self.mat, self.core, 3, gap_mm=gap, t_adh_um=bond)
            for key, scale in (("L_low_H", 0.75), ("L_H", 1.0), ("L_high_H", 1.25)):
                chain = pm.assembly_A_L_nH(self.mat["mu_i"] * scale, self.core, gap, bond)
                want = 9 * min(chain, 2500.0 * scale) * 1e-9
                self.assertAlmostEqual(band[key] / want, 1.0, places=12, msg=(gap, bond, key))

    def test_every_listed_set_uses_the_tolerance_of_the_set(self):
        pairs = differing = 0
        for name, entry in self.cores.items():
            core = pm.core_from_json(entry)
            for model in pm.material_models_for(entry, self.models):
                mat = pm.mat_adapter(entry, self.models[model])
                band = pm.inductance_tolerance(mat, core, 1)
                pairs += 1
                differing += str(mat["mu_i_tol_pct"]) != str(mat["A_L0_tol_pct"])
                self.assertEqual((band["basis"], band["tol"]), ("set", mat["A_L0_tol_pct"]), msg=name)
                tol = mat["A_L0_tol_pct"]
                up, down = ((30.0, 20.0) if tol == "+30/-20" else (float(tol), float(tol)))
                self.assertAlmostEqual(band["L_low_H"] * 1e9, mat["A_L0_nH"] * (1 - down / 100), places=6)
                self.assertAlmostEqual(band["L_high_H"] * 1e9, mat["A_L0_nH"] * (1 + up / 100), places=6)
        self.assertEqual((pairs, differing), (29, 11))       # the audit's count

    def test_without_a_set_tolerance_the_material_is_the_basis(self):
        bare = dict(self.mat, A_L0_tol_pct=None)
        band = pm.inductance_tolerance(bare, self.core, 3)
        self.assertEqual((band["basis"], band["tol"]), ("material", 20))
        self.assertAlmostEqual(band["L_low_H"], 0.8 * 22.5e-6, places=15)
        self.assertIsNone(pm.inductance_tolerance(dict(bare, mu_i_tol_pct=None), self.core, 3))
        self.assertIsNone(pm.inductance_tolerance(dict(self.mat, A_L0_tol_pct="about a quarter"),
                                                  self.core, 3))

    def test_report_and_results_print_the_band(self):
        plan, stack, _gap = self.inductor
        rows = ((0.0, "catalog A_L tolerance of the set +/-25%", "16.875 .. 28.125 uH"),
                (0.3, "catalog A_L tolerance of the set +/-25%, through the gap", "1.765 .. 1.815 uH"))
        for gap, first, second in rows:
            fig = Figure(figsize=(10, 5))
            res = pm.render_coupling_fig(fig, self.wide, plan, stack, "3F36", self.mat, gap_mm=gap,
                                         core=self.core)
            text = fig.axes[0].texts[0].get_text()
            self.assertIn(first, text)
            self.assertIn(second, text)
            self.assertNotIn("18.000 .. 27.000", text)
            self.assertEqual(res["tolerance"]["winding"], "P1")
            try:
                import planar_magnetics_dialogs as dialogs
            except ImportError:                              # no tkinter on this machine
                continue
            res["catalog_A_L0_nH"] = self.mat["A_L0_nH"]
            tables = {title: body for title, _columns, body in dialogs._report_data("coupling", res)[1]}
            title = "Magnetizing inductance N²·A_L over the tolerance, catalog A_L of the set ±25 %"
            self.assertEqual(tables[title][0][0], "P1")
            self.assertAlmostEqual(float(tables[title][0][1]), res["tolerance"]["L_low_H"] * 1e6, delta=6e-5)
        # a transformer names both tolerances and gives the band of its first primary
        plan, stack, _gap = self.forward
        fig = Figure(figsize=(10, 5))
        pm.render_coupling_fig(fig, self.wide, plan, stack, "3F36", self.mat, core=self.core)
        text = fig.axes[0].texts[0].get_text()
        self.assertIn("Tolerance: catalog A_L of the set +/-25%, material mu_i +/-20%.", text)
        self.assertIn("P1 magnetizing inductance N^2 A_L over the set's tolerance: 46.875 .. 78.125 uH.", text)
        self.assertIn("equal and opposite ampere-turns in the pair, the others open", text)


class FluxBarTests(_Bench):
    """Audit page 8: EEQ30 in N97 from a start flux of 417.819 mT. 484.50 mT on
    A_e = 108 mm² and 550.80 mT on A_min = 95 mm²; the bar showed 108 % beside
    485 / 510 mT."""

    def test_the_bar_reads_on_the_section_its_percentage_is_for(self):
        entry = next(e for name, e in self.cores.items() if name.startswith("EEQ 30"))
        core = pm.core_from_json(entry)
        mat = pm.mat_adapter(entry, self.models["N97_simple"])
        self.assertEqual((core.A_e_mm2, core.A_min_mm2), (108.0, 95.0))
        d = pm.derive(core, pm.Margins())
        W = pm.Winding
        plan = pm.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2)])
        stack = pm.Stackup(["P1", "S1", "P1", "S1", "P1", "P1", "P1"], layer_turns=[1, 1, 2, 2, 3, 4, 5],
                           **self.film)
        res = pm.operating_point(d, plan, stack, core, mat, 28.0, 1.286e-6, 350e3, {"P1": 1.0, "S1": 1.0},
                                 temp_C=25.0, B_start_mT=417.819)
        self.assertAlmostEqual(res["B_peak_mT"], 484.50, delta=0.01)
        self.assertAlmostEqual(res["B_peak_min_mT"], 550.80, delta=0.01)
        self.assertEqual((res["B_limit_mT"], res["B_ok"]), (510, False))
        self.assertAlmostEqual(res["B_utilization"], 550.80 / 510.0, delta=2e-5)
        colors = pm.winding_colors(plan)
        fig = Figure(figsize=(10.9, 4.0))
        vis.figure_op(fig, res, plan, colors)
        shown = self.drawn(fig)
        self.assertIn("551 / 510 mT at A_min", shown)
        self.assertIn("108 %", shown)
        self.assertFalse(any(text.startswith("485 / 510") or text.startswith("484") for text in shown))
        tile = vis.summarize_op(res, plan, colors)["tiles"][0]
        self.assertEqual(tile["sub"], "peak 550.8 mT at A_min  ·  108 %")
        # the ER23 has a smaller section too (50.0 against 50.2 mm²), and the bar names it
        plan, stack, _gap = self.forward
        drive = dict(V_on=28.0, t_on_s=1e-6, f_sw_hz=350e3, I_rms={"P1": .6, "S1": 1.5}, temp_C=25.0)
        necked = pm.operating_point(self.wide, plan, stack, self.core, self.mat, **drive)
        self.assertLess(necked["A_min_mm2"], necked["A_e_mm2"])
        # a core whose smallest section is its effective one needs no second name
        from dataclasses import replace
        even = pm.operating_point(self.wide, plan, stack, replace(self.core, A_min_mm2=self.core.A_e_mm2),
                                  self.mat, **drive)
        for res, tail in ((necked, " at A_min"), (even, "")):
            fig = Figure(figsize=(10.9, 4.0))
            vis.figure_op(fig, res, plan, pm.winding_colors(plan))
            bar = [text for text in self.drawn(fig) if "/" in text and "mT" in text]
            self.assertEqual(bar, ["%.0f / %.0f mT%s" % (res["B_peak_min_mT"], res["B_limit_mT"], tail)])


class ThreeWindingStarTests(_Bench):
    """Audit page 5: ER14.5/3/7, one turn each, P1 x 4 sheets, S1 x 3, S2 x 1,
    stacked S1/P/S1/-/P/S1/-/-/P/S2/P at 0.160 mm with a 0.9 mm gap. Every pair
    leakage is positive and the assembled star is not: v7.10.0 stopped Coupling
    and the LTspice export on it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        entry = cls.cores["ER14.5/3/7"]
        cls.small = pm.core_from_json(entry)
        cls.mat14 = pm.mat_adapter(entry, cls.models["3F36_simple"])
        cls.d14 = pm.derive(cls.small, pm.Margins())
        W = pm.Winding
        cls.plan3 = pm.WindingPlan("transformer", [W("P1", "primary", 1, 4), W("S1", "secondary", 1, 3),
                                                   W("S2", "secondary", 1, 1)])
        cls.stack3 = pm.Stackup(["S1", "P1", "S1", "-", "P1", "S1", "-", "-", "P1", "S2", "P1"],
                                cu_weight="2 oz", dielectric_mm=.160, er=3.4, tan_d=.002)

    def at(self, gap, **options):
        A_L = pm.resolve_A_L_nH(self.mat14, self.small, gap, 0.0)
        return A_L, pm.coupling(self.d14, self.plan3, self.stack3, A_L_nH=A_L, gap_mm=0.0, core=self.small,
                                **options)

    def test_a_star_that_is_not_passive_gives_way_to_the_energy_matrix(self):
        A_L, cp = self.at(0.9)
        star = cp["star"]
        self.assertEqual(star["negative_legs"], ["P1"])
        legs = np.diag([star["l_H"][n] for n in cp["names"]])
        refused = A_L * 1e-9 * np.ones((3, 3)) + legs        # what v7.10.0 assembled
        self.assertLess(np.linalg.eigvalsh(refused)[0], -0.03e-9)
        self.assertEqual((cp["leakage_form"], cp["leakage_fallback"]), ("matrix", True))
        L = np.array(cp["L_H"])
        eigen = np.linalg.eigvalsh(L) * 1e9
        # the audit's figure for the window-energy matrix on this design: +0.3068 nH
        self.assertAlmostEqual(eigen[0], 0.3068, delta=5e-4)
        self.assertTrue((eigen > 0).all())
        np.testing.assert_allclose(L, A_L * 1e-9 * np.ones((3, 3))
                                   + pm.leakage_matrix(self.d14, self.plan3, self.stack3)["G_H"], rtol=1e-12)
        self.assertTrue((np.abs(np.array(cp["k_matrix"])) <= 1.0 + 1e-12).all())

    def test_pair_and_short_circuit_results_hold_in_the_matrix_form(self):
        _A_L, cp = self.at(0.9)
        L, names = np.array(cp["L_H"]), cp["names"]
        for (a, b), leak in cp["leakage_pairs_H"].items():
            i, j = names.index(a), names.index(b)
            drive = np.zeros(3)
            drive[i], drive[j] = 1.0, -1.0                  # one turn each: equal and opposite
            self.assertAlmostEqual(float(drive @ L @ drive) / leak, 1.0, places=9)
            # the partner shorted at its terminals instead: a little less, and positive
            shorted = L[i, i] - L[i, j] ** 2 / L[j, j]
            self.assertGreater(shorted, 0.0)
            self.assertLess(shorted, leak)
        # every other winding shorted: positive as well, which the star could not promise
        for i in range(3):
            rest = [k for k in range(3) if k != i]
            seen = L[i, i] - L[i, rest] @ np.linalg.solve(L[np.ix_(rest, rest)], L[rest, i])
            self.assertGreater(seen, 0.0)

    def test_a_passive_star_is_left_alone(self):
        _A_L, cp = self.at(0.0)
        self.assertEqual((cp["leakage_form"], cp["leakage_fallback"]), ("star", False))
        K = np.array(cp["k_matrix"])
        # the values of v7.10.0 for this stack without a gap
        for (i, j), want in (((0, 1), 0.998305), ((0, 2), 0.997785), ((1, 2), 0.993040)):
            self.assertAlmostEqual(K[i, j], want, delta=5e-7)
        _A_L, forced = self.at(0.0, leakage_model="matrix")
        self.assertEqual((forced["leakage_form"], forced["leakage_fallback"]), ("matrix", True))
        for (a, b), leak in forced["leakage_pairs_H"].items():
            self.assertAlmostEqual(leak, cp["leakage_pairs_H"][(a, b)], places=18)
        with self.assertRaises(ValueError):
            self.at(0.0, leakage_model="star")
        # two windings and four keep their own forms whatever is asked
        plan, stack, _gap = self.forward
        two = pm.coupling(self.wide, plan, stack, A_L_nH=2500.0, core=self.core, leakage_model="matrix")
        self.assertEqual((two["leakage_form"], two["leakage_fallback"]), ("star", False))

    def test_coupling_report_and_gap_sweep_stay_in_one_form(self):
        for gap, form, ends in ((0.0, "star", False), (0.75, "star", True), (0.9, "matrix", False)):
            with self.subTest(gap=gap):
                fig = Figure(figsize=(10, 5))
                res = pm.render_coupling_fig(fig, self.d14, self.plan3, self.stack3, "3F36", self.mat14,
                                             gap_mm=gap, core=self.small)
                self.assertEqual(res["leakage_form"], form)
                self.assertEqual(res["sweep_end_mm"] is not None, ends)
                gaps, primary = fig.axes[1].lines[0].get_data()
                # the design gap lies on the curve, and the curve has no step in it
                self.assertLessEqual(gap, gaps[-1] + 1e-12)
                self.assertAlmostEqual(float(np.interp(gap, gaps, primary)) / (res["L_p_H"] * 1e6), 1.0,
                                       delta=2e-3)
                self.assertTrue((np.diff(primary) < 0).all())
                for line in fig.axes[2].lines:
                    self.assertLess(np.abs(np.diff(line.get_ydata())).max(), 0.02)
                text = fig.axes[0].texts[0].get_text()
                self.assertEqual("is not passive at this" in text, form == "matrix")
                if ends:
                    self.assertAlmostEqual(res["sweep_end_mm"], gaps[-1], places=12)
                    self.assertIn("not passive beyond", fig.axes[1].get_title())
                    shown = Figure(figsize=(10.9, 4.0))
                    vis.figure_coupling(shown, res, (gaps, primary), None, gap,
                                        pm.winding_colors(self.plan3))
                    self.assertTrue(any("stops being passive" in text.get_text() for text in shown.texts))

    def test_ltspice_export_is_written_for_it(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            for asked in ("inductors", "coupling"):
                out = pm.export_ltspice(str(Path(folder) / asked), self.d14, self.plan3, self.stack3,
                                        core=self.small, mat=self.mat14, gap_mm=0.9, name="tw", leakage=asked)
                model = out["model"]
                self.assertEqual((model["form"], model["leakage_form"], model["leakage_fallback"]),
                                 ("coupling", "matrix", True))
                self.assertGreater(model["bench"]["L_short_H"], 0.0)
                self.assertLess(model["bench"]["L_short_H"], model["bench"]["L_open_H"])
                readme = " ".join((Path(folder) / asked / "README.txt").read_text(encoding="utf-8").split())
                self.assertIn("not passive at this inductance", readme)
                K = np.array(model["k_matrix"])
                self.assertGreater(np.linalg.eigvalsh(K)[0], 0.0)


# ------------------------------------------------------------------------------
# 4. field and circuit exports
# ------------------------------------------------------------------------------
import json
import re
import tempfile


class _ExportBench(_Bench):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.base = Path(cls._tmp.name)

    def eddy(self, tag, d, plan, stack, core=None, mat=None, gap=0.0, grade="3F36", **options):
        path = self.base / (tag + ".py")
        pm.export_maxwell_eddy_script(str(path), d, plan, stack, core=core or self.core, gap_mm=gap,
                                      mat=mat or self.mat, material_grade=grade, f_hz=350e3, temp_C=25.0,
                                      **options)
        return path.read_text(encoding="utf-8")

    @staticmethod
    def sources(script):
        """{group: phase in degrees} of the current sources as first assigned."""
        return {name: int(phase) for name, phase in re.findall(
            r'AssignWindingGroup\(\["NAME:(\w+)", "Type:=", "Current".*?"Phase:=", "(\d+)deg"', script)}


class MaxwellDriveTests(_ExportBench):
    """Audit page 6: with both terminal sheets in one half of the ring, two
    0 deg drives aid each other: +2 A·turn where the balanced set was meant."""

    def two(self, primary_axis=None, secondary_axis=None):
        W = pm.Winding
        plan = pm.WindingPlan("transformer", [W("P1", "primary", 2, axis_deg=primary_axis),
                                              W("S1", "secondary", 2, axis_deg=secondary_axis)])
        return plan, pm.Stackup(["P1", "S1", "P1", "S1"], layer_turns=[1, 1, 2, 2], **self.film)

    @staticmethod
    def net_ampere_turns(plan, sense, phase):
        """The balanced set through the sense of each sheet and the phase of its source."""
        primary = sum(w.turns for w in plan.of_role("primary"))
        secondary = sum(w.turns for w in plan.of_role("secondary"))
        total = 0.0
        for w in plan.windings:
            current = 1.0 if w.role == "primary" else primary / secondary
            total += sense[w.name] * math.cos(math.radians(phase[w.name])) * w.turns * current
        return total

    def test_the_toolkits_own_axes_keep_every_source_at_zero_degrees(self):
        for plan, stack, _gap in (self.forward, self.flyback):
            sense, phase = pm.maxwell_drive_phases(self.wide, plan, stack)
            self.assertEqual((sense, phase), ({"P1": 1, "S1": -1}, {"P1": 0, "S1": 0}))
            self.assertAlmostEqual(self.net_ampere_turns(plan, sense, phase), 0.0, places=12)
        plan, stack, _gap = self.forward
        script = self.eddy("own_axes", self.wide, plan, stack, drive="current")
        self.assertEqual(self.sources(script), {"pri": 0, "sec": 0})
        self.assertIn("# Opposite primary/secondary terminal orientations give cancellation", script)
        self.assertIn("mutual will", script)
        self.assertNotIn("180deg", script)

    def test_sheets_in_one_half_are_driven_half_a_period_apart(self):
        for axes in ((240.0, 290.0), (290.0, 240.0)):
            with self.subTest(axes=axes):
                plan, stack = self.two(*axes)
                self.assertEqual(pm.assemble_stack3d(self.wide, plan, stack)[2]["axes_deg"],
                                 {"P1": axes[0], "S1": axes[1]})
                sense, phase = pm.maxwell_drive_phases(self.wide, plan, stack)
                self.assertEqual((sense, phase), ({"P1": 1, "S1": 1}, {"P1": 0, "S1": 180}))
                # what v7.10.0 wrote, both at 0 deg: 2 + 2 A·turn the same way
                self.assertAlmostEqual(self.net_ampere_turns(plan, sense, {"P1": 0, "S1": 0}), 4.0, places=12)
                self.assertAlmostEqual(self.net_ampere_turns(plan, sense, phase), 0.0, places=12)
                script = self.eddy("one_half_%d" % axes[0], self.wide, plan, stack, drive="current")
                self.assertEqual(self.sources(script), {"pri": 0, "sec": 180})
                self.assertIn("P1 counter-clockwise at 0 deg,  S1 counter-clockwise at 180 deg.", script)
                self.assertIn("Net ampere-turns of this drive: 0.", script)
                self.assertNotIn("Opposite primary/secondary terminal orientations", script)
                self.assertIn("The mutual of two windings in the same half is reported POSITIVE", script)

    def test_a_voltage_drive_leaves_its_loads_alone(self):
        plan, stack = self.two(240.0, 290.0)
        script = self.eddy("one_half_voltage", self.wide, plan, stack, drive="voltage", V_in_V=20.0,
                           I_load_A=1.0)
        edited = re.findall(r'EditWindingGroup\("(\w+)".*?"Phase:=", "(\d+)deg"', script)
        self.assertEqual(edited, [("pri", "0"), ("sec", "0")])     # a resistor has no phase to set


class MaxwellNoteTests(_ExportBench):
    """Audit page 6: the voltage-drive note against a circuit that carries the
    magnetizing current of the mated set, and one loss fit across a sweep."""

    @staticmethod
    def fixtures(d, plan, stack, frequency, temp):
        """Independent slab and round-wire transport resistances, with a DC annular sector."""
        from scipy.special import ive
        _, _, geometry = pm.assemble_stack3d(d, plan, stack)
        pin, radius = geometry["via_cyl_r"], geometry["via_ring_r"]
        depth = pm.skin_depth_mm(frequency, temp)
        kz = (1 + 1j) / depth
        slab = (kz * .16 / np.tanh(kz * .16)).real
        z = kz * pin
        cyl = (z * ive(0, z) / (2 * ive(1, z))).real
        angles = np.radians([2 * w.turns * pm.via_pitch_deg(d) for w in plan.windings])
        rho = pm._rho_cu(temp)
        arcs = rho * angles / (.32 * math.log((radius + pin) / (radius - pin)))
        pins = 2 * rho * .98 / (math.pi * pin**2)
        return slab * arcs + cyl * pins

    def ports(self, d, plan, stack, core, mat, gap, V, loads, mating, *, phasors=False):
        """Solve the coupled terminal equations independently for peak winding currents."""
        A_L = pm.resolve_A_L_nH(mat, core, gap, 0.0, mating=mating)
        L = np.array(pm.coupling(d, plan, stack, A_L_nH=A_L, gap_mm=0.0, core=core)["L_H"])
        names = [w.name for w in plan.windings]
        copper = pm.ac_resistance_matrix(d, plan, stack, 350e3, 25.0, core=core, mat=mat,
                                         gap_mm=gap, solver="2d", terminal_feed="maxwell_top")
        rw = np.array(copper["R_ohm"])
        load = np.array([0.0] + [V * w.turns / plan.windings[0].turns / loads[w.name]
                                 for w in plan.windings[1:]])
        Z = rw + 2j * math.pi * 350e3 * L + np.diag(load + self.fixtures(d, plan, stack, 350e3, 25.0))
        drive = np.zeros(len(names), dtype=complex)
        drive[0] = V
        current = np.linalg.solve(Z, drive)
        return dict(zip(names, current if phasors else np.abs(current)))

    @staticmethod
    def noted(script):
        return {name: float(value) for name, value in re.findall(r"#   I_(\w+) ~ ([0-9.]+) A pk", script)}

    def test_current_note_matrix_sign_and_per_winding_average_heat(self):
        amp = 0.1
        transformer, xf_stack, xf_gap = self.forward
        inductor = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 6)])
        for plan, stack, gap in ((inductor, pm.Stackup(["P1"] * 6, **self.film), 0.),
                                 (transformer, xf_stack, xf_gap)):
            with self.subTest(windings=len(plan.windings)):
                script = self.eddy("current_heat", self.wide, plan, stack, gap=gap, drive="current",
                                   I_primary_A=amp)
                field = pm.ac_resistance_matrix(self.wide, plan, stack, 350e3, 25., core=self.core,
                                                mat=self.mat, gap_mm=gap, solver="2d", include_top_feed=True)
                r = np.asarray(field["R_ohm"])
                # Reference axes for these stock designs: pri normal positive, sec negative.
                ports = ["pri", "sec"][:len(plan.windings)]
                self.assertIn("#   port order " + " ".join(ports), script)
                sign = np.array([1., -1.])[:len(ports)]
                rows = [np.fromstring(re.search(r"^#   " + n + r"  (.+)$", script, re.M)[1], sep=" ")
                        for n in ports]
                np.testing.assert_allclose(rows, r * np.outer(sign, sign) * 1e3, atol=5.1e-7)
                # All the current sources here have zero Maxwell phase. In the Studio
                # IN basis the secondary current is signed opposite to the primary.
                ipk = np.array([amp * sign[k] * plan.windings[0].turns / w.turns
                                for k, w in enumerate(plan.windings)])
                fixtures = self.fixtures(self.wide, plan, stack, 350e3, 25.)
                top = field["maxwell_top_board"]
                terminal_r = np.array(top["R_ohm"]) + np.diag(fixtures)
                terminal_rows = [np.fromstring(re.search(r"^#   fixture-port " + n + r"  (.+)$", script, re.M)[1],
                                               sep=" ") for n in ports]
                np.testing.assert_allclose(terminal_rows, terminal_r * np.outer(sign, sign) * 1e3, atol=5.1e-7)
                for i, name in enumerate(field["names"]):
                    m = re.search(r"#   P_cu_" + name + r" ~ ([0-9.]+) mW winding \+ "
                                  r"([0-9.]+) mW fixture = ([0-9.]+) mW", script)
                    self.assertIsNotNone(m, name)
                    # Real drive: the Hermitian imaginary regional terms give zero.
                    copper = .5 * ipk @ np.array(top["regions_ohm"][name]) @ ipk * 1e3
                    leads = .5 * ipk[i]**2 * fixtures[i] * 1e3
                    np.testing.assert_allclose([float(v) for v in m.groups()],
                                               [copper, leads, copper + leads], atol=5.1e-7)
                    if len(ports) == 1:
                        self.assertAlmostEqual(copper, 500 * amp**2 * top["R_ohm"][0][0], places=12)

    def test_the_note_names_the_inductance_it_rests_on(self):
        plan, stack, gap = self.forward
        script = self.eddy("light_load", self.wide, plan, stack, drive="voltage", V_in_V=20.0, I_load_A=0.1)
        built = self.ports(self.wide, plan, stack, self.core, self.mat, gap, 20.0, {"S1": 0.1}, "ideal")
        mated = self.ports(self.wide, plan, stack, self.core, self.mat, gap, 20.0, {"S1": 0.1}, "catalog")
        # the model as built, faces touching: 0.104 A; the mated set of the catalog: 0.151 A
        self.assertAlmostEqual(self.noted(script)["P1"], built["P1"], delta=6e-4)
        self.assertAlmostEqual(built["P1"], 0.104, delta=5e-4)
        self.assertAlmostEqual(mated["P1"], 0.151, delta=5e-4)
        ideal = pm.resolve_A_L_nH(self.mat, self.core, gap, 0.0, mating="ideal")
        self.assertIn("# These currents rest on A_L = %.0f nH: the core faces touching" % ideal, script)
        self.assertIn("The catalog value of the mated set, 2500 nH", script)
        self.assertIn("on it I_P1 ~ %.3f A pk." % mated["P1"], script)

    def test_a_gapped_set_has_one_inductance_and_one_figure(self):
        plan, stack, gap = self.flyback
        script = self.eddy("gapped", self.wide, plan, stack, gap=gap, drive="voltage", V_in_V=20.0,
                           I_load_A=1.0)
        self.assertNotIn("These currents rest on", script)
        solved = self.ports(self.wide, plan, stack, self.core, self.mat, gap, 20.0, {"S1": 1.0}, "catalog",
                            phasors=True)
        self.assertAlmostEqual(self.noted(script)["P1"], abs(solved["P1"]), delta=5.1e-4)
        field = pm.ac_resistance_matrix(self.wide, plan, stack, 350e3, 25., core=self.core, mat=self.mat,
                                        gap_mm=gap, solver="2d", terminal_feed="maxwell_top")
        leads = self.fixtures(self.wide, plan, stack, 350e3, 25.)
        i = np.array([solved[name] for name in field["names"]])
        for j, name in enumerate(field["names"]):
            region = np.array(field["regions_ohm"][name]) + 1j * np.array(field["regions_imag_ohm"][name])
            pcb_mw = 500 * (i.conj() @ region @ i).real
            lead_mw = 500 * abs(i[j])**2 * leads[j]
            values = re.search(r"#   P_cu_" + name + r" ~ ([0-9.]+) mW winding \+ "
                               r"([0-9.]+) mW fixture = ([0-9.]+) mW", script)
            self.assertIsNotNone(values)
            np.testing.assert_allclose([float(v) for v in values.groups()], [pcb_mw, lead_mw, pcb_mw+lead_mw],
                                       atol=5.1e-7)

    def test_three_windings_on_the_energy_matrix_are_solved_as_ports(self):
        entry = self.cores["ER14.5/3/7"]
        core, mat = pm.core_from_json(entry), pm.mat_adapter(entry, self.models["3F36_simple"])
        d = pm.derive(core, pm.Margins())
        W = pm.Winding
        plan = pm.WindingPlan("transformer", [W("P1", "primary", 1, 4), W("S1", "secondary", 1, 3),
                                              W("S2", "secondary", 1, 1)])
        stack = pm.Stackup(["S1", "P1", "S1", "-", "P1", "S1", "-", "-", "P1", "S2", "P1"],
                           cu_weight="2 oz", dielectric_mm=.160, er=3.4, tan_d=.002)
        loads = {"S1": 2.0, "S2": 1.0}
        script = self.eddy("three_ports", d, plan, stack, core=core, mat=mat, gap=0.9, drive="voltage",
                           V_in_V=1.0, I_load_A=loads)
        al = pm.resolve_A_L_nH(mat, core, .9, 0., mating="ideal")
        self.assertEqual(pm.coupling(d, plan, stack, A_L_nH=al, core=core)["leakage_form"], "matrix")
        solved = self.ports(d, plan, stack, core, mat, 0.9, 1.0, loads, "ideal")
        noted = self.noted(script)
        self.assertEqual(sorted(noted), ["P1", "S1", "S2"])
        for name, value in noted.items():
            self.assertAlmostEqual(value, solved[name], delta=5.1e-4, msg=name)

    def test_sweep_points_outside_the_loss_band_are_named(self):
        """3C95 at 350 kHz: the 300-400 kHz set gives 1.505 kW/m3 at 50 kHz and
        50 mT where the library's own 50 kHz law gives 5.834."""
        plan, stack, _gap = self.forward
        mat95 = pm.mat_adapter(self.entry, self.models["3C95_simple"])
        script = self.eddy("band", self.wide, plan, stack, mat=mat95, grade="3C95", drive="current")
        for part in ("# It is the material's 300-400 kHz band, so core loss from this sweep is VALID",
                     "# INSIDE THAT BAND ONLY: 9 of the 10 sweep points lie outside it.",
                     "#   in another band of the material: 50, 150, 250 kHz.",
                     "#   At 50 kHz and 50 mT this set gives 1.505 kW/m3; the material's own law",
                     "#   for that frequency gives 5.834.",
                     "#   beyond the range the material is tabulated in (20-400 kHz): 450, 550, 650, 750, 850, "
                     "950 kHz."):
            self.assertIn(part, script)
        # the figures again, from the coefficients the script writes and from the library
        cm, x, y = (float(v) for v in re.search(
            r'"core_loss_cm:=", "([^"]+)", "core_loss_x:=", "([^"]+)", "core_loss_y:=", "([^"]+)"',
            script).groups())
        self.assertAlmostEqual(cm * 50e3 ** x * 0.05 ** y / 1e3, 1.505, delta=5e-4)
        self.assertAlmostEqual(pm.ferroxcube_Pv_kW_m3(mat95["core_loss"], 50e3, 50.0, 25.0)["Pv_kW_m3"],
                               5.834, delta=5e-4)
        # at the solve frequency the set is the library (to the six digits it is written with)
        self.assertAlmostEqual(cm * 350e3 ** x * 0.05 ** y / 1e3
                               / pm.ferroxcube_Pv_kW_m3(mat95["core_loss"], 350e3, 50.0, 25.0)["Pv_kW_m3"],
                               1.0, delta=5e-6)
        inside = self.eddy("band_inside", self.wide, plan, stack, mat=mat95, grade="3C95", drive="current",
                           sweep_start_hz=310e3, sweep_stop_hz=390e3, sweep_step_hz=20e3)
        self.assertNotIn("INSIDE THAT BAND ONLY", inside)
        self.assertIn("# Power Ferrite loss uses this coefficient set across the sweep.", inside)


class LtspiceBenchTests(_ExportBench):
    """Audit page 4: 100 points per decade read 169.8 kohm where the model
    peaks at 199.66 Mohm, the charge note gave a magnitude without saying so,
    and a README that could not be written left four of five files replaced.
    (Those two impedances and the 129.312 pC belong to the forward example's
    network in v7.10.0. Its lower face capacitance is corrected in v7.10.1,
    which moves the resonance by a few parts in ten thousand: enough to land
    the decade sweep on another part of a peak this sharp.)"""

    def export(self, tag, design=None, **options):
        plan, stack, gap = design or self.forward
        return pm.export_ltspice(str(self.base / tag), self.wide, plan, stack, core=self.core, mat=self.mat,
                                 gap_mm=gap, name="part", material_grade="3F36", **options)

    @staticmethod
    def impedance(model, r_ground):
        """|Z| seen at the first winding of the bench, the others open: the
        nodal equations of the exported network, written out here."""
        windings = model["windings"]
        n = len(windings)
        names = [w["name"] for w in windings]
        node = {name + end: 2 * k + i for k, name in enumerate(names) for i, end in enumerate(("_IN", "_OUT"))}
        L = np.array(model["L_H"], dtype=float)
        R = np.array([w["R_dc_ohm"] for w in windings])
        C = np.zeros((2 * n, 2 * n))
        G = np.zeros((2 * n, 2 * n))

        def tie(M, a, b, value):
            M[a, a] += value
            M[b, b] += value
            M[a, b] -= value
            M[b, a] -= value
        for w in windings:
            if w["C_across_F"]:
                tie(C, node[w["name"] + "_IN"], node[w["name"] + "_OUT"], w["C_across_F"])
        for pair in model["pairs"]:
            tie(C, node[pair["a"] + "_" + pair["ends"][0]], node[pair["b"] + "_" + pair["ends"][1]], pair["C_F"])
        for name in names[1:]:
            tie(G, node[name + "_IN"], node[name + "_OUT"], 1e-9)       # RLOAD = 1G
            G[node[name + "_OUT"], node[name + "_OUT"]] += 1.0 / r_ground
        A = np.zeros((n, 2 * n))
        for k, name in enumerate(names):
            A[k, node[name + "_IN"]], A[k, node[name + "_OUT"]] = 1.0, -1.0
        free = list(range(2, 2 * n))                                    # P1_IN = 1 V, P1_OUT = 0

        def magnitude(f):
            w = 2 * math.pi * f
            Y = G + 1j * w * C
            m = len(free)
            M = np.zeros((m + n, m + n), dtype=complex)
            rhs = np.zeros(m + n, dtype=complex)
            M[:m, :m], M[:m, m:] = Y[np.ix_(free, free)], A[:, free].T
            rhs[:m] = -Y[free, 0]
            M[m:, :m], M[m:, m:] = A[:, free], -(np.diag(R) + 1j * w * L)
            rhs[m:] = -A[:, 0]
            x = np.linalg.solve(M, rhs)
            V = np.zeros(2 * n, dtype=complex)
            V[0], V[free] = 1.0, x[:m]
            return 1.0 / abs(x[m] + Y[0] @ V)
        return magnitude

    def test_the_commented_local_sweep_resolves_the_peak(self):
        out = self.export("sweep")
        bench = (self.base / "sweep" / "part_tb.asc").read_text(encoding="ascii")
        expect = out["model"]["bench"]
        # one analysis runs: the decade sweep. The local sweeps are comments.
        self.assertEqual(re.findall(r"!(\.ac [^\n]+)", bench), [".ac dec 100 1 100Meg"])
        local = re.findall(r";\.ac lin (\d+) (\S+)Meg (\S+)Meg", bench)
        self.assertEqual(len(local), 2)
        for (points, low, high), key, r_ground in zip(local, ("f_res_Hz", "f_res_grounded_Hz"), (1e9, 1e-6)):
            f0, low, high = expect[key], float(low) * 1e6, float(high) * 1e6
            self.assertEqual(int(points), 4001)
            self.assertAlmostEqual(low / f0, 1 - 5e-4, delta=2e-8)
            self.assertAlmostEqual(high / f0, 1 + 5e-4, delta=2e-8)
            z = self.impedance(out["model"], r_ground)
            decade = 10 ** (np.arange(0, 801) / 100.0)                  # .ac dec 100 1 100Meg
            sampled = max(z(f) for f in decade[np.abs(np.log10(decade / f0)) < 0.02])
            grid = np.linspace(low, high, 4001)
            shown = np.array([z(f) for f in grid])
            k = int(shown.argmax())
            self.assertTrue(0 < k < 4000)                               # the peak lies inside the bracket
            # golden-section refinement between the neighbours of the largest sample
            a, b = grid[k - 1], grid[k + 1]
            for _ in range(60):
                c, e = b - 0.618 * (b - a), a + 0.618 * (b - a)
                a, b = (a, e) if z(c) > z(e) else (c, b)
            peak = z(0.5 * (a + b))
            self.assertGreater(shown.max(), 0.98 * peak)                # the local sweep shows the peak
            self.assertLess(sampled, 0.01 * peak)                       # the decade sweep steps over it
            if key == "f_res_Hz":                                       # megohms, where the sweep read kilohms
                self.assertGreater(peak, 100e6)
                self.assertLess(sampled, 1e6)
        for text in (bench, " ".join((self.base / "sweep" / "README.txt").read_text(encoding="ascii").split())):
            self.assertIn("lower bound", text)
        readme = (self.base / "sweep" / "README.txt").read_text(encoding="ascii")
        self.assertEqual(len(re.findall(r"^  \.ac lin 4001 ", readme, re.M)), 2)

    def test_a_resonance_beyond_the_sweep_gets_no_local_sweep(self):
        W = pm.Winding
        one = (pm.WindingPlan("inductor", [W("P1", "primary", 1)]), pm.Stackup(["P1"], **self.film), 0.3)
        out = self.export("single", one)
        bench = (self.base / "single" / "part_tb.asc").read_text(encoding="ascii")
        self.assertGreater(out["model"]["bench"]["f_res_Hz"], 100e6)        # the sweep stops at 100 MHz
        self.assertNotIn(".ac lin", bench)
        self.assertNotIn("lower bound", bench)
        self.assertNotIn(".ac lin", (self.base / "single" / "README.txt").read_text(encoding="ascii"))

    def test_the_charge_is_called_a_magnitude_and_given_its_sign(self):
        out = self.export("charge")
        pushed = out["model"]["bench"]["Q_grounded_C"]["S1"]
        self.assertLess(pushed, 0.0)
        self.assertAlmostEqual(pushed * 1e12, -129.3, delta=0.1)      # the audit's -129.313 pC/V, 7.10.0
        said = "magnitude %s (the charge itself is negative)" % pm._ltspice_quantity(-pushed, "C")
        self.assertIn(said, (self.base / "charge" / "part_tb.asc").read_text(encoding="ascii"))
        self.assertIn(said, (self.base / "charge" / "README.txt").read_text(encoding="ascii"))
        self.assertEqual(pm._ltspice_charge_text(2e-12), "magnitude 2 pC (the charge itself is positive)")

    def test_a_file_that_cannot_be_written_leaves_the_earlier_export_whole(self):
        first = self.export("staged", temp_C=25.0)
        folder = self.base / "staged"
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        self.assertEqual(sorted(before), ["README.txt", "part.asc", "part.asy", "part.cir", "part_tb.asc"])
        # the last file written is the one that fails: a folder stands where README.txt goes
        (folder / "README.txt").unlink()
        (folder / "README.txt").mkdir()
        with self.assertRaises(ValueError) as caught:
            self.export("staged", temp_C=100.0)
        self.assertIn("No file was changed", str(caught.exception))
        after = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
        self.assertEqual(after, {k: v for k, v in before.items() if k != "README.txt"})
        self.assertFalse(any(p.name.endswith(".part") for p in folder.iterdir()))
        # once the way is clear the whole set is replaced together
        (folder / "README.txt").rmdir()
        second = self.export("staged", temp_C=100.0)
        self.assertEqual([Path(p).name for p in second["files"]], [Path(p).name for p in first["files"]])
        replaced = {p.name: p.read_bytes() for p in folder.iterdir()}
        self.assertTrue(all(replaced[name] != before[name] for name in ("part.asc", "part.cir", "README.txt")))
        self.assertFalse(any(name.endswith(".part") for name in replaced))


class KicadRuleTests(_ExportBench):
    """Audit page 7: under KiCad's default project rules a zone refill took
    4.09 % of the copper off each of the three boards. The copper stands
    0.3 mm from its cut-outs; the default copper-to-edge clearance is 0.5."""

    def test_the_rule_is_just_under_the_distance_as_drawn(self):
        for plan, stack, _gap in (self.forward, self.flyback, self.inductor):
            rules = pm.kicad_design_rules(self.wide, plan, stack)
            self.assertAlmostEqual(rules["as_drawn_mm"], 0.300, delta=1e-6)
            self.assertEqual(rules["min_copper_edge_clearance_mm"], 0.29)
            self.assertLess(rules["min_copper_edge_clearance_mm"], min(rules["distances_mm"].values()))
            self.assertEqual(rules["as_drawn_mm"], rules["distances_mm"][rules["at"]])
        # tighter margins give a tighter rule: it follows the artwork
        close = pm.derive(self.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5, cu2pcb_in=0.2))
        self.assertEqual(pm.kicad_design_rules(close, *self.forward[:2])["min_copper_edge_clearance_mm"], 0.19)

    def test_the_distance_is_the_one_in_the_board_file(self):
        """Measured again from the exported zones and the centre hole."""
        plan, stack, _gap = self.forward
        board = self.base / "measure.kicad_pcb"
        pm.export_kicad(str(board), self.wide, plan, stack)
        text = board.read_text(encoding="utf-8")
        hole = float(re.search(r"\(gr_circle \(center 0 0\) \(end ([0-9.]+) 0\)", text).group(1))
        # Each zone has two long circular edges concentric with the hole.
        # Identify them from their three recorded points, including rotated
        # zones, and measure the radius of the inner one on every layer.
        radii = []
        zones = re.findall(r"\(polygon \(pts ([^\n]+)\)\)", text)
        self.assertEqual(len(zones), sum(layer != "-" for layer in stack.layer_windings))
        for zone in zones:
            concentric = []
            for arc in re.findall(r"\(arc (\(start [^)]*\) \(mid [^)]*\) \(end [^)]*\))\)", zone):
                lengths = [math.hypot(float(x), float(y)) for x, y in
                           re.findall(r"\((?:start|mid|end) (-?[0-9.]+) (-?[0-9.]+)\)", arc)]
                if max(lengths) - min(lengths) < 2e-6:
                    concentric.append(sum(lengths) / len(lengths))
            self.assertEqual(len(concentric), 2)
            radii.append(min(concentric))
        nearest = min(radii)
        rules = pm.kicad_design_rules(self.wide, plan, stack)
        self.assertAlmostEqual(nearest - hole, rules["distances_mm"]["winding copper to the centre hole"],
                               delta=2e-3)
        self.assertGreater(nearest - hole, rules["min_copper_edge_clearance_mm"])
        self.assertIn('(comment 4 "Before a zone refill: Board Setup, Constraints, copper to edge clearance '
                      '0.290 mm (as drawn 0.300 mm,', text)

    def test_a_project_file_carries_the_rule_and_never_replaces_one(self):
        plan, stack, _gap = self.flyback
        board = self.base / "project.kicad_pcb"
        project = self.base / "project.kicad_pro"
        pm.export_kicad(str(board), self.wide, plan, stack)
        written = json.loads(project.read_text(encoding="utf-8"))
        self.assertEqual(written, {"board": {"design_settings": {"rules": {"min_copper_edge_clearance": 0.29}}},
                                   "meta": {"filename": "project.kicad_pro", "version": 1}})
        # a project file that is already there is the user's
        project.write_text('{"mine": true}\n', encoding="utf-8")
        pm.export_kicad(str(board), self.wide, plan, stack)
        self.assertEqual(project.read_text(encoding="utf-8"), '{"mine": true}\n')
        self.assertEqual(pm.write_kicad_project(str(board), {"min_copper_edge_clearance_mm": 0.29}),
                         {"path": str(project), "written": False})
        bare = self.base / "bare.kicad_pcb"
        pm.export_kicad(str(bare), self.wide, plan, stack, project_rules=False)
        self.assertFalse((self.base / "bare.kicad_pro").exists())
        exposed = self.base / "exposed.kicad_pcb"
        pm.export_kicad(str(exposed), self.wide, plan, stack, expose_winding_terminals=True)
        exposed_rules = json.loads(exposed.with_suffix(".kicad_pro").read_text(encoding="utf-8"))
        self.assertEqual(exposed_rules["board"], written["board"])


# ------------------------------------------------------------------------------
# 5. the cut-out as routed, the catalog, buried faces, a refused input, small windows
# ------------------------------------------------------------------------------
import time                                                         # noqa: E402
from dataclasses import replace                                     # noqa: E402
from unittest import mock                                           # noqa: E402

import matplotlib                                                   # noqa: E402
from matplotlib.backend_bases import ResizeEvent                    # noqa: E402
from matplotlib.text import Annotation, Text                        # noqa: E402


class RoutedFitTests(_Bench):
    """Audit page 8: the junction of the leg-tip flat and the window arc is
    drawn sharp, and a cutter of the corner radius leaves a fillet there. ER23,
    R0.60 cutter: 0.075 mm as drawn, 0.0595 mm as routed; at 0.020 mm margins
    the drawing clears by 0.010 mm and the cutter leaves 0.0074 mm of
    interference."""
    SIDES = ("pcb2core_bd", "pcb2core_din", "pcb2core_dout", "pcb2core_a", "pcb2core_c")

    def test_the_fit_as_routed_stands_beside_the_fit_as_drawn(self):
        d = pm.derive(self.core, pm.Margins())
        self.assertAlmostEqual(d.slot_radius_mm, 0.60, places=9)
        self.assertAlmostEqual(d.core_fit_clearance_mm, 0.0750, places=6)
        self.assertAlmostEqual(d.core_fit_routed_mm, 0.0595, delta=5e-5)
        self.assertEqual(d.core_fit_routed_at, "leg tip")
        # a smaller cutter leaves a smaller fillet (R0.50)
        self.assertAlmostEqual(self.wide.core_fit_routed_mm, 0.0624, delta=5e-5)
        self.assertLess(self.wide.core_fit_routed_mm, self.wide.core_fit_clearance_mm)

    def test_interference_as_routed_is_refused_and_named(self):
        with self.assertRaises(ValueError) as caught:
            pm.derive(self.core, pm.Margins(**{side: .02 for side in self.SIDES}))
        text = str(caught.exception)
        self.assertIn("R0.60 mm", text)
        self.assertIn("the ferrite stands 0.0074 mm inside it (leg tip)", text)
        self.assertIn("The outline as drawn clears the ferrite by 0.0100 mm", text)
        # twice the margin: clear, by a fraction of what the drawing shows
        loose = pm.derive(self.core, pm.Margins(**{side: .04 for side in self.SIDES}))
        self.assertAlmostEqual(loose.core_fit_clearance_mm, 0.0200, places=6)
        self.assertAlmostEqual(loose.core_fit_routed_mm, 0.0029, delta=5e-5)

    def test_without_a_fillet_there_is_one_figure(self):
        self.assertIsNone(pm.derive(self.core, pm.Margins(slot_radius_mm=0.0)).core_fit_routed_mm)
        # ER14.5: the window arc runs to the leg edge, with no flat to meet it
        er145 = pm.derive(pm.core_from_json(self.cores["ER14.5/3/7"]), pm.Margins(cu2cu=.16))
        self.assertIsNone(er145.core_fit_routed_mm)
        self.assertIsNone(er145.core_fit_routed_at)

    def test_every_listed_core_clears_its_routed_cut_out(self):
        seen = 0
        for name, entry in self.cores.items():
            with self.subTest(core=name):
                d = pm.derive(pm.core_from_json(entry), pm.Margins())      # raises on interference
                if d.core_fit_routed_mm is not None:
                    seen += 1
                    self.assertGreater(d.core_fit_routed_mm, 0.0)
                    self.assertLessEqual(d.core_fit_routed_mm, d.core_fit_clearance_mm + 1e-9)
        self.assertGreater(seen, 5)

    def test_the_via_check_carries_it(self):
        plan, stack, _gap = self.forward
        d = pm.derive(self.core, pm.Margins())
        res = pm.render_layer_check_fig(Figure(), d, plan, stack)
        self.assertEqual((res["core_fit_routed_mm"], res["core_fit_routed_at"]),
                         (d.core_fit_routed_mm, "leg tip"))
        self.assertTrue(res["core_fit_ok"])                           # the verdict is still the drawn fit
        tile = next(t for t in vis.summarize_via(res)["tiles"] if t["label"].startswith("MMC core"))
        self.assertEqual((tile["value"], tile["sub"]), ("0.0750 mm", "target 0.0750  ·  as routed 0.0595"))


class CatalogRefreshTests(_Bench):
    """Audit page 8 asked for the EQ25 entries to be set against the TDK sheet.
    The data sheet "EQ 25/5.6/18 with I 25/2.3/18", series B66481G and B66481K,
    edition 10/22, read again on 11 December 2026, lists these ungapped
    inductance factors, all +/-25 %. The catalog carried the 2019 product brief
    up to v7.10.0 (N87 4700, N97 4800 nH for the pair of EQ halves)."""
    SHEET = {"EEQ 25": {"N49": 4100, "N87": 5400, "N92": 4100, "N95": 5600, "N97": 5600, "PC200": 2400},
             "EIQ 25": {"N49": 4600, "N87": 5900, "N92": 4600, "N95": 6000, "N97": 5750, "PC200": 2900}}
    # effective length, area, least area and volume of the set, same sheet
    SET = {"EEQ 25": (32.95, 93.51, 86.40, 3082), "EIQ 25": (26.4, 89.7, 82.8, 2370)}

    def listed(self, prefix):
        return next(e for name, e in self.cores.items() if name.startswith(prefix))

    def test_inductance_factors_are_those_of_the_data_sheet(self):
        for prefix, listed in self.SHEET.items():
            with self.subTest(core=prefix):
                entry = self.listed(prefix)
                self.assertEqual({g: m["A_L_nH"] for g, m in entry["materials"].items()}, listed)
                self.assertEqual({m["tol_pct"] for m in entry["materials"].values()}, {25})
                record = entry["datasheet"]["A_L_document"]
                self.assertEqual((record["series"], record["edition"]), ("B66481G, B66481K", "10/22"))
                eff = entry["effective_parameters"]
                self.assertEqual((eff["l_e_mm"], eff["A_e_mm2"], eff["A_min_mm2"], eff["V_e_mm3"]),
                                 self.SET[prefix])
        # the one value the sheet marks as preliminary is marked here
        marked = {(prefix, grade) for prefix in self.SHEET
                  for grade, m in self.listed(prefix)["materials"].items() if m.get("preliminary")}
        self.assertEqual(marked, {("EIQ 25", "PC200")})

    def test_the_new_factor_reaches_the_inductance(self):
        for prefix, factor in (("EEQ 25", 5600), ("EIQ 25", 5750)):
            entry = self.listed(prefix)
            mat = pm.mat_adapter(entry, self.models["N97_simple"])
            band = pm.inductance_tolerance(mat, pm.core_from_json(entry), 3)
            self.assertEqual(band["basis"], "set")
            self.assertAlmostEqual(band["L_H"] * 1e6, 9 * factor * 1e-3, places=6)          # N^2 A_L
            self.assertAlmostEqual(band["L_low_H"] * 1e6, 0.75 * 9 * factor * 1e-3, places=6)
            self.assertAlmostEqual(band["L_high_H"] * 1e6, 1.25 * 9 * factor * 1e-3, places=6)

    def test_the_leg_opening_is_not_taken_from_the_core_depth(self):
        """The audit read 18.1 +/-0.3 mm for the leg opening. The sheet prints
        18 +/-0.3, the depth of the core, and "14.5 min." for the opening; the
        catalog keeps the smaller minimum of the same shape, 14.4 mm."""
        for prefix in self.SHEET:
            foot = self.listed(prefix)["footprint"]
            self.assertEqual((foot["bd"]["nom"], foot["c"]["mmc"]), (18.0, 14.4))
            self.assertIn("14.5 min", foot["c"]["source"])


class BuriedFaceTests(_Bench):
    """Audit page 5: a blank outer layer between the last copper and the core
    face was counted as air. The example board: 0.6785 mm of air and 0.1970 mm
    of board, 2.333 pF for the lower face where 1.963 pF was shown. Three
    blank layers over 0.2 mm of air: 4.525 pF where 2.139 pF was shown."""

    def faces(self, stack, **more):
        got = pm.stray_capacitances(self.wide, self.forward[0], stack, self.core, **more)
        as_air = pm.stray_capacitances(self.wide, self.forward[0], replace(stack, er=1.0), self.core, **more)
        return got, as_air

    def test_the_blank_layer_of_the_example_is_board_in_series(self):
        got, as_air = self.faces(self.forward[1])
        self.assertAlmostEqual(got["gap_bottom_mm"], 0.8755, places=6)       # last copper to the core face
        self.assertAlmostEqual(got["buried_bottom_mm"], 0.1970, places=6)    # one dielectric and one blank foil
        self.assertAlmostEqual(got["buried_top_mm"], 0.0, places=9)
        self.assertAlmostEqual(float(got["face_pF"][9]), 2.333, delta=5e-4)
        self.assertAlmostEqual(float(as_air["face_pF"][9]), 1.963, delta=5e-4)       # v7.10.0
        # the audit's rule by hand: the same fringe factor, the board at its permittivity
        self.assertAlmostEqual(float(got["face_pF"][9]),
                               float(as_air["face_pF"][9]) * 0.8755 / (0.6785 + 0.1970 / 3.4), delta=1e-9)
        # the top copper sees the core through air alone
        self.assertEqual(float(got["face_pF"][1]), float(as_air["face_pF"][1]))

    def test_three_blank_layers_over_a_thin_air_gap(self):
        plan, stack, _gap = self.forward
        deep = pm.Stackup(stack.layer_windings[:9] + ["-"] * 3,
                          layer_turns=list(stack.layer_turns[:9]) + [None] * 3, **self.film)
        got, as_air = self.faces(deep, pcb_bottom_clearance_mm=0.2)
        self.assertAlmostEqual(got["buried_bottom_mm"], 3 * 0.1970, places=6)
        self.assertAlmostEqual(got["gap_bottom_mm"] - got["buried_bottom_mm"], 0.2, places=6)
        self.assertAlmostEqual(float(as_air["face_pF"][9]), 2.139, delta=5e-4)
        self.assertAlmostEqual(float(got["face_pF"][9]), 4.525, delta=5e-4)

    def test_the_barrier_moves_by_three_thousandths_of_a_percent(self):
        plan, stack, _gap = self.forward
        now = float(pm.winding_capacitances(self.wide, plan, stack, 1e6, core=self.core)["C_iso_pF"])
        self.assertAlmostEqual(now, 430.9158, delta=5e-4)
        # v7.10.0 gave 430.9024 pF for this board; the audit put the change at about 0.003 %
        self.assertAlmostEqual(100 * (now / 430.9024 - 1), 0.003, delta=0.0005)


class LossTangentTests(_Bench):
    """Audit page 5: the loss tangent of the board was applied to capacitance
    that lies in air. One layer alone, coupled through air and the core, showed
    336 Mohm and 34 Mohm for tan delta 0.002 and 0.02."""

    def test_a_field_in_air_has_no_dielectric_loss(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 1)])
        for tan_d in (0.002, 0.02):
            stack = pm.Stackup(["P1"], **{**self.film, "tan_d": tan_d})
            alone = pm.winding_capacitances(self.wide, plan, stack, 1e6, core=self.core)["self"]["P1"]
            self.assertAlmostEqual(alone["C_self_pF"], 0.2361, delta=5e-4)
            self.assertLess(abs(alone["C_lossy_pF"]), 1e-9)
            self.assertIsNone(alone.get("R_p_ohm"))

    def test_the_loss_resistance_stands_on_the_part_in_the_board(self):
        plan, stack, _gap = self.forward
        f = 1e6
        both = pm.winding_capacitances(self.wide, plan, stack, f, core=self.core)
        plates = pm.winding_capacitances(self.wide, plan, stack, f)
        # plates alone: all of it is board
        self.assertAlmostEqual(plates["C_iso_lossy_pF"], float(plates["C_iso_pF"]), places=9)
        # with the far layers and the core: the part in the board is the plates, to a few fF
        self.assertLess(both["C_iso_lossy_pF"], both["C_iso_pF"])
        self.assertAlmostEqual(both["C_iso_lossy_pF"], float(plates["C_iso_pF"]), delta=0.02)
        w = 2 * math.pi * f
        self.assertAlmostEqual(both["R_p_iso_ohm"], 1 / (w * both["C_iso_lossy_pF"] * 1e-12 * stack.tan_d),
                               delta=1e-6 * both["R_p_iso_ohm"])
        for name, own in both["self"].items():
            with self.subTest(winding=name):
                self.assertLess(own["C_lossy_pF"], own["C_self_pF"])
                self.assertAlmostEqual(own["R_p_ohm"], 1 / (w * own["C_lossy_pF"] * 1e-12 * stack.tan_d),
                                       delta=1e-6 * own["R_p_ohm"])
        fig = Figure()
        pm.render_cap_fig(fig, self.wide, plan, stack, f_hz=f, core=self.core)
        said = "\n".join(self.drawn(fig))
        self.assertIn("R_p counts the part of each capacitance that lies in the board", said)
        self.assertIn("of which 0.000 / 0.197 mm is blank board (er 3.40), in series with the air", said)


class MatrixFormulaTests(_Bench):
    """Audit page 4: the line under the R matrix offered P = sum R(i,j) I(i) I(j)
    for "any drive". For phasors the product is the real part of I(i)* I(j)."""

    def test_the_line_says_which_currents_it_is_for(self):
        plan, stack, gap = self.forward
        res = pm.render_acr_fig(Figure(), self.wide, plan, stack, 350e3, 25.0, core=self.core,
                                gap_mm=gap, mat=self.mat)
        fig = Figure(figsize=(10.9, 3.9))
        vis.figure_acr(fig, res, None, plan, stack,
                       pm.winding_colors(plan), view="matrix")
        shown = self.drawn(fig)
        self.assertIn("Copper loss of any drive of signed RMS currents at this frequency: "
                      "P = Σ R(i,j) · I(i) · I(j). Amperes and mΩ give mW.", shown)
        # signed currents: the plain product is the whole of it
        matrix = res["matrix"]
        R = np.array(matrix["R_ohm"])
        signed = np.array([1.0, -2.5])
        self.assertAlmostEqual(pm.matrix_copper_loss(matrix, {"P1": 1.0, "S1": -2.5})["P_W"],
                               float(signed @ R @ signed), places=15)
        # a quarter period apart the cross term is gone, and the plain product is not the loss
        apart = pm.matrix_copper_loss(matrix, {"P1": 1.0, "S1": 2.5j})["P_W"]
        self.assertAlmostEqual(apart, R[0, 0] + 6.25 * R[1, 1], places=15)
        phasors = np.array([1.0, 2.5j])
        self.assertNotAlmostEqual(apart, float((phasors @ R @ phasors).real), places=6)


def _meet(a, b, slack=1.5):
    return (min(a.x1, b.x1) - max(a.x0, b.x0) > slack) and (min(a.y1, b.y1) - max(a.y0, b.y0) > slack)


def _survey(fig):
    """A drawn figure, measured apart from the app's own measure: the lines
    that leave it, and the pairs (line, what it lies on): another line, an
    axes that is not its own, a patch or a rule set on the figure."""
    renderer = fig.canvas.get_renderer()
    width, height = fig.bbox.width, fig.bbox.height
    arts = list(fig.texts)
    for ax in fig.axes:
        if ax.get_visible():
            arts += list(ax.texts)
            if ax.axison:
                arts += [ax.xaxis.label, ax.yaxis.label]
    lines = []
    for art in arts:
        if art.get_visible() and art.get_text().strip():
            box = Text.get_window_extent(art, renderer) if isinstance(art, Annotation) \
                else art.get_window_extent(renderer)
            if box.width > 0 and box.height > 0:
                lines.append((art, box))
    blocks = [(("axes", k), ax, ax.get_window_extent(renderer))
              for k, ax in enumerate(fig.axes) if ax.get_visible()]
    blocks += [(("mark", k), None, art.get_window_extent(renderer).padded(1.0))
               for k, art in enumerate(list(fig.patches) + list(fig.lines) + list(fig.artists))
               if art.get_visible()]
    outside, pairs = [], set()
    for i, (art, box) in enumerate(lines):
        if box.x0 < -1.5 or box.y0 < -1.5 or box.x1 > width + 1.5 or box.y1 > height + 1.5:
            outside.append(art.get_text())
        pairs.update((id(art), id(other)) for other, far in lines[i + 1:] if _meet(box, far))
        for name, owner, far in blocks:
            own = owner is not None and art.axes is not None and (
                owner is art.axes or np.allclose(owner.bbox.extents, art.axes.bbox.extents, atol=1.0))
            if not own and _meet(box, far):
                pairs.add((id(art), name))
    return outside, pairs


class SmallFigureTests(_Bench):
    """Audit page 9 left one check open in v7.10.0: labels at 510 x 420, the
    smallest analysis window, in DC resistance and Operating point. There the
    chart has 482 px of the 1,092 it was set out for, and type that stopped
    shrinking at 0.70 ran into its neighbours and off the edge."""
    # the canvas of each window at 510 x 420, 640 x 480 and 800 x 560, in inches at 100 dpi
    CANVAS = {"op": ((4.82, 2.02), (6.12, 2.77), (7.72, 1.48)),
              "dcr": ((4.82, 1.81), (6.12, 2.41), (7.72, 1.62)),
              "cap": ((4.82, 2.18), (6.12, 2.78), (7.72, 1.99)),
              "coupling": ((4.82, 2.18), (6.12, 2.78), (7.72, 2.63))}
    POINTS = {"forward": (28.0, 1e-6, {"P1": .6, "S1": 1.5}, {}),
              "flyback": (24.0, .8e-6, {"P1": 1.2573, "S1": 2.5146}, dict(B_start_mT=0.0)),
              "inductor": (7.0, 1.190476e-6, {"P1": 3.2856}, dict(B_start_mT=8.09973))}

    @staticmethod
    def sized(fig, width, height):
        fig.set_size_inches(width, height)
        fig.canvas.callbacks.process("resize_event", ResizeEvent("resize_event", fig.canvas))
        fig.canvas.draw()

    @staticmethod
    def scale(fig):
        art, size = fig._pm_text[0]
        return art.get_fontsize() / size

    def charts(self):
        """(name, kind, draw) for the charts set out in fractions of their figure."""
        out = []
        for name in ("forward", "flyback", "inductor"):
            design = getattr(self, name)
            plan, stack, gap = design
            colors = pm.winding_colors(plan)
            v, t_on, currents, more = self.POINTS[name]
            res = self.op(design, v, t_on, currents, **more)
            out.append((name, "op", lambda fig, res=res, plan=plan, colors=colors:
                        vis.figure_op(fig, res, plan, colors)))
        plan, stack, gap = self.forward
        colors = pm.winding_colors(plan)
        dcr = pm.render_dcr_fig(Figure(), self.wide, plan, stack, temp_C=25.0)
        _, fields = pm.turn_dcr_fdm(self.wide, stack.cu_weight, 25.0, return_fields=True)
        closed = pm.turn_dcr_analytic(self.wide, stack.cu_weight, 25.0)
        for view in ("current", "potential"):
            out.append(("forward " + view, "dcr", lambda fig, view=view:
                        vis.figure_dcr(fig, fields, dcr, self.wide, plan, colors, stack.cu_weight,
                                       closed, view=view)))
        cap = pm.render_cap_fig(Figure(), self.wide, plan, stack, f_hz=350e3, core=self.core)
        cap["has_barrier"] = True
        out.append(("forward", "cap", lambda fig: vis.figure_cap(fig, cap, plan, stack, colors)))
        report = Figure()
        cpl = pm.render_coupling_fig(report, self.wide, plan, stack, "3F36_simple", self.mat, gap,
                                     core=self.core)
        # the sweeps of the report, as the window hands them over: inductance, then coupling
        curves = [[(ln.get_xdata(), ln.get_ydata()) for ln in ax.lines if len(ln.get_xdata()) > 5]
                  for ax in report.axes]
        curves = [found[0] for found in curves if found]
        self.assertEqual(len(curves), 2)
        out.append(("forward", "coupling", lambda fig: vis.figure_coupling(
            fig, cpl, curves[0], curves[1], gap, colors)))
        return out

    def test_every_line_is_whole_in_the_small_windows(self):
        for name, kind, draw in self.charts():
            fig = Figure(figsize=(10.92, 3.79), dpi=100)
            FigureCanvasAgg(fig)
            draw(fig)
            self.sized(fig, 10.92, 3.79)
            outside, designed = _survey(fig)               # the layout at the size it was set for
            self.assertEqual(outside, [], (name, kind))
            self.assertEqual([pair for pair in designed if not isinstance(pair[1], tuple)], [],
                             (name, kind))                 # no two lines on each other there
            self.assertAlmostEqual(self.scale(fig), 3.79 / 3.8, places=6)
            for size in self.CANVAS[kind]:
                with self.subTest(chart=kind, design=name, inches=size):
                    self.sized(fig, *size)
                    self.assertIsNone(fig._pm_small)       # drawn, not given up
                    outside, pairs = _survey(fig)
                    self.assertEqual(outside, [])
                    self.assertEqual(pairs - designed, set())
                    self.assertLessEqual(self.scale(fig), 0.70 + 1e-9)
                    self.assertGreaterEqual(self.scale(fig), vis.SMALL_TYPE - 1e-9)
            # and back: the chart of v7.10.0 at its own size
            self.sized(fig, 10.92, 3.79)
            self.assertAlmostEqual(self.scale(fig), 3.79 / 3.8, places=6)
            self.assertEqual(_survey(fig), ([], designed))

    def test_type_stays_at_its_old_size_where_that_fits(self):
        name, kind, draw = next(c for c in self.charts() if c[1] == "coupling")
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        draw(fig)
        self.sized(fig, 7.72, 2.63)                                 # 800 x 560: the old size fits
        self.assertAlmostEqual(self.scale(fig), 0.70, places=9)
        # 640 x 480 and 510 x 420: a little under it, so that the label of the right-hand
        # axis stays in the figure (matplotlib 3.11 sets small type wider than 3.10 does),
        # and not under the 0.56 and 0.44 of the figure's own proportion
        for size, least in ((self.CANVAS["coupling"][1], 0.56), (self.CANVAS["coupling"][0], 0.44)):
            self.sized(fig, *size)
            self.assertGreaterEqual(self.scale(fig), least - 1e-9, size)
            self.assertLessEqual(self.scale(fig), 0.70 + 1e-9, size)
        self.sized(fig, 9.0, 3.3)                                   # above 0.70 nothing is measured
        self.assertAlmostEqual(self.scale(fig), 9.0 / 10.9, places=9)

    def test_minor_tick_labels_follow_the_type(self):
        """The log axis of the gap chart: its minor labels kept 10 pt in black
        at every window size (matplotlib 3.11 prints them for this range)."""
        name, kind, draw = next(c for c in self.charts() if c[1] == "coupling")
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        draw(fig)
        seen = 0
        for size in ((10.92, 3.79), (4.82, 2.18), (14.0, 5.0)):
            self.sized(fig, *size)
            scale = self.scale(fig)
            for ax, points in fig._pm_ticks:
                for axis in (ax.xaxis, ax.yaxis):
                    major = {round(t.label1.get_fontsize(), 6) for t in axis.get_major_ticks()}
                    minor = {round(t.label1.get_fontsize(), 6) for t in axis.get_minor_ticks()}
                    self.assertEqual(major, {round(points * scale, 6)})
                    if minor:
                        seen += 1
                        self.assertEqual(minor, major)
                        self.assertEqual({t.label1.get_color() for t in axis.get_minor_ticks()},
                                         {t.label1.get_color() for t in axis.get_major_ticks()})
        self.assertGreater(seen, 0)                     # the chart does have a log axis

    def test_gaps_of_an_axis_follow_the_type_and_come_back(self):
        """Capacitance at 800 x 560: the "pF" under the totals was pushed off
        the lower edge by gaps that are set in points."""
        name, kind, draw = next(c for c in self.charts() if c[1] == "cap")
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        draw(fig)
        totals = fig.axes[-1]
        usual = matplotlib.rcParams["axes.labelpad"]
        self.assertEqual(totals.xaxis.labelpad, usual)
        self.sized(fig, 7.72, 1.99)
        self.assertLess(totals.xaxis.labelpad, usual)
        box = totals.xaxis.label.get_window_extent(fig.canvas.get_renderer())
        self.assertEqual(totals.xaxis.label.get_text(), "pF")
        self.assertGreaterEqual(box.y0, -1.5)
        self.sized(fig, 10.92, 3.79)
        self.assertEqual(totals.xaxis.labelpad, usual)

    def test_the_q3d_comparison_keeps_its_axis_label(self):
        """Its right-hand axis had a tenth of the figure height below it, and
        the "pF" under it left the figure in any window flatter than the one
        it opens in."""
        plan, stack, _gap = self.forward
        with tempfile.TemporaryDirectory() as folder:
            own = str(Path(folder) / "expected_layers.txt")
            pm.write_q3d_expected_layer_matrix(own, self.wide, plan, stack, core=self.core)
            result = pm.reduce_q3d_layer_matrix(own, self.wide, plan, stack, core_dims=self.core)
        fig = Figure(figsize=(10.92, 4.93), dpi=100)
        FigureCanvasAgg(fig)
        vis.figure_q3d_layers(fig, result, pm.winding_colors(plan))
        self.sized(fig, 10.92, 4.93)                       # the canvas of the window as it opens
        outside, designed = _survey(fig)
        self.assertEqual(outside, [])
        # the file is the toolkit's own here, which has the longer note beside the heading
        self.assertEqual([pair for pair in designed if not isinstance(pair[1], tuple)], [])
        label = fig.axes[-1].xaxis.label
        self.assertEqual(label.get_text(), "pF")
        # the same width in a lower window, then 800 x 560, 640 x 480 and 510 x 420
        for size in ((10.92, 3.79), (10.92, 3.30), (7.72, 2.63), (6.12, 2.78), (4.82, 2.18)):
            with self.subTest(inches=size):
                self.sized(fig, *size)
                self.assertIsNone(fig._pm_small)
                self.assertGreaterEqual(label.get_window_extent(fig.canvas.get_renderer()).y0, -1.5)
                outside, pairs = _survey(fig)
                self.assertEqual(outside, [])
                self.assertEqual(pairs - designed, set())

    def test_a_figure_too_small_says_so_and_comes_back_whole(self):
        name, kind, draw = self.charts()[0]
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        draw(fig)
        self.sized(fig, 10.92, 3.79)
        before = sorted(t.get_text() for t in fig.texts if t.get_visible())
        for size in ((2.0, 0.6), (0.3, 0.08), (1.5, 3.0)):
            with self.subTest(inches=size):
                self.sized(fig, *size)
                self.assertIsNotNone(fig._pm_small)
                shown = [t.get_text() for t in fig.texts if t.get_visible()]
                self.assertIn(shown, (["Make the window larger to show the margins and the loss split."], []))
                self.assertEqual([ax for ax in fig.axes if ax.get_visible()], [])
                if shown:                                           # the one line is inside the figure
                    self.assertEqual(_survey(fig)[0], [])
        self.sized(fig, 2.0, 0.6)
        self.assertEqual(len([t for t in fig.texts if t.get_visible()]), 1)
        self.sized(fig, 10.92, 3.79)
        self.assertIsNone(fig._pm_small)
        self.assertEqual(sorted(t.get_text() for t in fig.texts if t.get_visible()), before)
        self.assertTrue(all(ax.get_visible() for ax in fig.axes))
        self.assertAlmostEqual(self.scale(fig), 3.79 / 3.8, places=6)

    def test_other_figures_keep_their_rule(self):
        fig = Figure(figsize=(3.0, 1.0), dpi=100)
        FigureCanvasAgg(fig)
        vis._prep(fig, vis.LIGHT)
        line = vis._txt(fig, 0.5, 0.5, "a line far too long for a figure of this width, " * 3, 10,
                        ha="center")
        vis._responsive(fig, scale=0.6)                 # a figure that sets its own scale
        self.assertAlmostEqual(line.get_fontsize(), 6.0)
        vis._responsive(fig)                            # no chart named: the floor of v7.10.0
        self.assertAlmostEqual(line.get_fontsize(), 7.0)
        self.assertIsNone(fig._pm_small)
        self.assertEqual(fig._pm_gaps, 1.0)
        vis._responsive(fig, what="the line")           # named: it gives way
        self.assertIsNotNone(fig._pm_small)

    def test_tick_marks_follow_the_type_and_come_back(self):
        """They are set in points like the gaps of an axis, and they took the
        room of a flat figure: more of it the higher the display scaling."""
        name, kind, draw = next(c for c in self.charts() if c[1] == "cap")
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        draw(fig)
        self.sized(fig, 10.92, 3.79)

        def lengths():
            return [(axis.majorTicks[0].tick1line.get_markersize(), axis.minorTicks[0].tick1line.get_markersize())
                    for ax, _ in fig._pm_ticks for axis in (ax.xaxis, ax.yaxis)]

        set_out = lengths()
        self.assertEqual({major for major, _ in set_out}, {3.0})   # the length the charts give their marks
        self.sized(fig, 4.82, 2.18)                                # 510 x 420
        self.assertIsNone(fig._pm_small)
        scale = self.scale(fig)
        self.assertLess(scale, 0.70)
        for (major, minor), (was_major, was_minor) in zip(lengths(), set_out):
            self.assertAlmostEqual(major, was_major * scale / 0.70, places=9)
            self.assertAlmostEqual(minor, was_minor * scale / 0.70, places=9)
        self.sized(fig, 10.92, 3.79)
        self.assertEqual(lengths(), set_out)
        # an axis that was given no marks keeps none
        fig = Figure(figsize=(4.82, 2.18), dpi=100)
        FigureCanvasAgg(fig)
        vis._prep(fig, vis.LIGHT)
        ax = fig.add_axes([0.10, 0.30, 0.80, 0.40])
        vis._ticks(ax, 10, vis.LIGHT)
        ax.tick_params(axis="x", length=0)
        vis._txt(fig, 0.03, 0.9, "x" * 125, 10)                    # a line with room under 0.70 only
        vis._responsive(fig, what="the axis")
        fig.canvas.draw()
        scale = self.scale(fig)
        self.assertIsNone(fig._pm_small)
        self.assertLess(scale, 0.70)
        self.assertEqual(ax.xaxis.majorTicks[0].tick1line.get_markersize(), 0.0)
        self.assertAlmostEqual(ax.yaxis.majorTicks[0].tick1line.get_markersize(), 3.0 * scale / 0.70, places=9)

    def test_the_label_of_the_design_gap_follows_the_type(self):
        """Its halo and its distance from the point are set in points. At
        their full size under small type the halo of the second line took
        the lower half of the first (the smallest window on a display scaled
        to 150 %), and the label stood further from its point than its own
        height."""
        name, kind, draw = next(c for c in self.charts() if c[1] == "coupling")
        for dpi, small in ((100, (4.82, 2.18)), (150, (482 / 150, 139 / 150))):
            with self.subTest(dpi=dpi):
                fig = Figure(figsize=(10.92, 3.79), dpi=dpi)
                FigureCanvasAgg(fig)
                draw(fig)
                self.sized(fig, 10.92, 3.79)
                label = next(art for art, _ in fig._pm_text if art.get_text().startswith("design gap"))

                def halo():
                    return label.get_path_effects()[0]._gc["linewidth"]

                set_out = label.xyann
                self.assertEqual((abs(set_out[0]), abs(set_out[1]), halo()), (14, 12, 3.5))
                self.sized(fig, *small)
                k = self.scale(fig) / 0.70
                self.assertLess(k, 1.0)
                self.assertAlmostEqual(label.xyann[0], set_out[0] * k, places=9)
                self.assertAlmostEqual(label.xyann[1], set_out[1] * k, places=9)
                self.assertAlmostEqual(halo(), 3.5 * k, places=9)
                # half the type, as at 0.70, where the two lines read
                self.assertAlmostEqual(halo(), 0.5 * label.get_fontsize(), places=9)
                self.sized(fig, 10.92, 3.79)
                self.assertEqual((label.xyann, halo()), (set_out, 3.5))

    def test_no_line_is_cut_at_any_display_scaling(self):
        """Winding capacitance on a display scaled to 150 %, in a window a
        little over the smallest: the "pF" under the totals was off the lower
        edge of a chart that was drawn all the same."""
        charts = [c for c in self.charts() if (c[0], c[1]) in (("forward", "cap"), ("forward current", "dcr"))]
        self.assertEqual(len(charts), 2)
        drawn = 0
        for name, kind, draw in charts:
            for dpi in (150, 200):
                fig = Figure(figsize=(10.92, 3.79), dpi=dpi)
                FigureCanvasAgg(fig)
                draw(fig)
                self.sized(fig, 10.92, 3.79)
                designed = _survey(fig)[1]
                for height in (132, 144, 156, 168, 180, 192):      # a canvas 482 px wide
                    with self.subTest(chart=kind, dpi=dpi, pixels=(482, height)):
                        self.sized(fig, 482 / dpi, height / dpi)
                        if fig._pm_small is None:
                            drawn += 1
                            outside, pairs = _survey(fig)
                            self.assertEqual(outside, [])
                            self.assertEqual(pairs - designed, set())
        self.assertGreater(drawn, 0)

    def test_a_chart_that_would_be_cut_at_its_edge_gives_way(self):
        """When no type fitted, a figure with room for type above the smallest
        was drawn in its own proportion, a line off its edge included."""
        fig = Figure(figsize=(4.82, 4.0), dpi=100)                 # its own proportion: type 0.44
        FigureCanvasAgg(fig)
        vis._prep(fig, vis.LIGHT)
        vis._txt(fig, 0.03, 0.5, "a line that no type down to the smallest brings inside this figure, " * 6, 10)
        vis._responsive(fig, what="the line")
        fig.canvas.draw()
        self.assertGreater(4.82 / 10.9, vis.SMALL_TYPE)
        self.assertIsNotNone(fig._pm_small)
        self.assertEqual([t.get_text() for t in fig.texts if t.get_visible()],
                         ["Make the window larger to show the line."])
        self.assertEqual(_survey(fig)[0], [])
        self.sized(fig, 10.92, 3.79)                               # at 0.70 and above nothing is measured
        self.assertIsNone(fig._pm_small)

    def test_a_chart_with_only_an_overlap_left_is_still_drawn(self):
        """The other half of that rule. A window in portrait lays a note on a
        map at any type; the chart was drawn there and still is."""
        fig = Figure(figsize=(10.92, 3.79), dpi=100)
        FigureCanvasAgg(fig)
        vis._prep(fig, vis.LIGHT)
        ax = fig.add_axes([0.05, 0.10, 0.50, 0.80])
        ax.fill([0, 1, 1, 0], [0, 0, 1, 1])
        ax.set_aspect("equal")
        ax.set_axis_off()
        vis._txt(fig, 0.47, 0.5, "note", 10, va="center")
        vis._responsive(fig, what="the map")
        self.sized(fig, 10.92, 3.79)
        self.assertEqual(_survey(fig), ([], set()))                # beside the map as it was set out
        self.sized(fig, 4.82, 9.0)                                 # on it in a portrait window
        outside, pairs = _survey(fig)
        self.assertEqual(outside, [])
        self.assertEqual(len(pairs), 1)
        self.assertIsNone(fig._pm_small)
        self.assertAlmostEqual(self.scale(fig), 4.82 / 10.9, places=9)
        self.assertTrue(ax.get_visible())

    def test_the_least_gaps_are_the_same_pixels_at_any_display_scaling(self):
        """The last step of the fit closes the gaps of an axis to a quarter.
        The smallest type is a size in pixels; a quarter of gaps in points was
        half as many pixels again at 150 %."""
        name, kind, draw = next(c for c in self.charts() if c[1] == "cap")

        def only_the_least(fig, slack=1.5):                        # a measure that nothing else passes
            return (0, set()) if fig._pm_gaps * fig.dpi <= 25.0 + 1e-9 else (1, set())

        for dpi in (100, 150, 200):
            with self.subTest(dpi=dpi):
                fig = Figure(figsize=(482 / dpi, 202 / dpi), dpi=dpi)
                FigureCanvasAgg(fig)
                with mock.patch.object(vis, "_collisions", only_the_least):
                    draw(fig)
                self.assertIsNone(fig._pm_small)
                self.assertAlmostEqual(fig._pm_gaps * dpi, 25.0, places=9)
                self.assertAlmostEqual(self.scale(fig) * dpi, 100 * vis.SMALL_TYPE, places=9)


class SmallWindowTests(unittest.TestCase):
    """The windows of the app itself at 510 x 420, on the forward example."""

    @classmethod
    def setUpClass(cls):
        try:
            import tkinter as tk
            import planar_magnetics_studio as studio
        except ImportError as exc:                                 # no tkinter on this machine
            raise unittest.SkipTest(f"Tk unavailable: {exc}") from exc
        cls.studio = studio
        example = Path(studio.__file__).resolve().parent / "examples" / "01_forward_ungapped.json"
        quiet = mock.patch.multiple(studio.messagebox, showinfo=mock.DEFAULT, showwarning=mock.DEFAULT,
                                    showerror=mock.DEFAULT)
        chosen = mock.patch.object(studio.filedialog, "askopenfilename", return_value=str(example))
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.app.destroy)
        with quiet as said, chosen:
            cls.app.load_settings_file()
            cls.app.update()
            for step in (cls.app.on_continue, cls.app.on_continue2, cls.app.on_continue3):
                step()
                cls.app.update()
        problems = [call.args for name in ("showwarning", "showerror") for call in said[name].call_args_list]
        if problems:
            raise AssertionError(f"the example did not load cleanly: {problems}")

    def opened(self, method):
        win = getattr(self.app, method)()
        self.addCleanup(win.destroy)
        self.app.update()                                         # the first solve runs when idle
        self.assertIsNotNone(win.result, win.status.get())
        return win

    def settled(self, win, width, height):
        win.geometry("%dx%d+0+0" % (width, height))
        for _ in range(6):
            self.app.update()
            time.sleep(0.02)
        win.tabs.select(win.plot_page)
        self.app.update()
        win.canvas.draw()
        self.app.update()
        if (win.winfo_width(), win.winfo_height()) != (width, height):
            self.skipTest("this display does not give the window %d x %d" % (width, height))

    def test_charts_are_whole_at_the_smallest_size(self):
        for method in ("show_op", "show_dcr", "show_caps", "show_coupling"):
            with self.subTest(window=method):
                win = self.opened(method)
                self.assertEqual(win.minsize(), (510, 420))
                self.settled(win, 510, 420)
                fig = win.canvas.figure
                self.assertLess(fig.get_size_inches()[0] * fig.dpi, 500)
                if getattr(fig, "_pm_small", None) is not None:
                    # A display scaled above 100 %: the 510 x 420 pixels are a smaller window
                    # there, and the chart gives way to its one line. At 100 % it is drawn.
                    self.assertGreater(win.winfo_fpixels("1i") / 96.0, 1.05)
                    shown = [t.get_text() for t in fig.texts if t.get_visible()]
                    self.assertEqual(len(shown), 1)
                    self.assertTrue(shown[0].startswith("Make the window larger to show "))
                    self.assertEqual([ax for ax in fig.axes if ax.get_visible()], [])
                    self.assertEqual(_survey(fig)[0], [])
                    continue
                outside, pairs = _survey(fig)
                self.assertEqual(outside, [])
                self.settled(win, 1120, 790)
                designed = _survey(fig)[1]
                self.settled(win, 510, 420)
                self.assertEqual(_survey(fig)[1] - designed, set())

    def test_a_long_verdict_takes_its_own_line_under_the_title(self):
        win = self.opened("show_via_check")
        self.assertEqual(win.badge.cget("text"), "SAME-WINDING GAP BELOW SPACING")
        self.settled(win, 1120, 790)
        self.assertFalse(win._badge_below)
        beside = win.badge.winfo_y()
        self.settled(win, 510, 420)
        self.assertTrue(win._badge_below)
        self.assertGreater(win.badge.winfo_y(), beside)
        self.assertGreaterEqual(win.badge.winfo_width(), win.badge.winfo_reqwidth())
        self.settled(win, 1120, 790)
        self.assertFalse(win._badge_below)
        self.assertEqual(win.badge.winfo_y(), beside)

    def test_a_copy_after_a_refused_input_says_whose_result_it_is(self):
        """Audit page 9: after an input was refused the earlier result stayed
        on screen with a red line, and Copy replaced the line by "Results
        copied"."""
        win = self.opened("show_op")
        solved = win.report_text
        win.entries["on"].set("5000")                   # longer than the period at 350 kHz
        win.compute()
        self.app.update()
        refusal = "On time must leave a positive off interval."
        self.assertEqual(win.status.get(), refusal + " Displaying the previous result.")
        self.assertEqual(win.report_text, solved)
        win.copy()
        text = win.clipboard_get()
        self.assertTrue(text.startswith("PREVIOUS RESULT. The inputs now in the window were not accepted "
                                        "(%s)." % refusal), text[:160])
        self.assertTrue(text.endswith(solved))
        self.assertEqual(win.status.get(), refusal + " Displaying the previous result; it was copied "
                                                     "with that note.")
        # an accepted input clears it
        win.entries["on"].set("1.286")
        win.compute()
        self.app.update()
        win.copy()
        self.assertEqual(win.clipboard_get(), win.report_text)
        self.assertEqual(win.status.get(), "Results copied as tab-separated text.")


if __name__ == "__main__":
    unittest.main()
