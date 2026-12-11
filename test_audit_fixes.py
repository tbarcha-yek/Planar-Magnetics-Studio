"""Checks for the v7.9.1 corrections. Run with python -m unittest discover.

Each group holds one item of the independent engineering audit of v7.8.0
against arithmetic that is done here, not taken from the function under
test: closed forms for the window field and the plate energies, the vendor
band coefficients evaluated directly, Fourier series written out by hand,
and the figures the audit and the Q3D layer solves reported.
"""
import copy
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import numpy as np
from matplotlib.figure import Figure

import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as vis

MU0 = 4e-7 * math.pi
EPS0_PF_MM = 8.8541878128e-3          # the toolkit carries four digits of it


class _Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Path(pm.__file__).resolve().parent
        cls.cores = pm.load_core_library(app / "planar_magnetics_cores.json")
        cls.models = pm.load_material_library(app / "planar_magnetics_materials.json")
        cls.entry = cls.cores["ER23/3.6/13"]
        cls.core = pm.core_from_json(cls.entry)
        cls.mat = pm.mat_adapter(cls.entry, cls.models["3F36_simple"])
        cls.d = pm.derive(cls.core, pm.Margins())
        # the three run-guide examples (examples/*.json), built here by hand
        cls.wide = pm.derive(cls.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5))
        film = dict(cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        W = pm.Winding
        cls.film = film
        cls.forward = (pm.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2, 2)]),
                       pm.Stackup(["P1", "S1"] * 4 + ["P1", "-"],
                                  layer_turns=[1, 1, 2, 1, 3, 2, 4, 2, 5, None], **film))
        cls.flyback = (pm.WindingPlan("transformer", [W("P1", "primary", 4), W("S1", "secondary", 2)]),
                       pm.Stackup(["P1", "P1", "S1", "S1", "P1", "P1"],
                                  layer_turns=[1, 2, 1, 2, 3, 4], **film))
        cls.inductor = (pm.WindingPlan("inductor", [W("P1", "primary", 3, 2)]),
                        pm.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3], **film))
        # the platform forward transformer: 5 T against 2 T x 3 sheets on eleven layers
        cls.platform = (pm.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2, 3)]),
                        pm.Stackup(["S1", "P1"] * 5 + ["S1"],
                                   layer_turns=[1, 1, 2, 2, 1, 3, 2, 4, 1, 5, 2], **film))

    def op(self, design, **inputs):
        plan, stack = design
        return pm.operating_point(self.wide, plan, stack, self.core, self.mat, **inputs)

    def flyback_op(self, **changes):
        inputs = dict(V_on=24., t_on_s=.8e-6, f_sw_hz=350e3, I_rms={"P1": 1.2573, "S1": 2.5146},
                      temp_C=25., gap_mm=.2, B_start_mT=0.)
        inputs.update(changes)
        return self.op(self.flyback, **inputs)

    def inductor_op(self, **changes):
        inputs = dict(V_on=7., t_on_s=1.190476e-6, f_sw_hz=350e3, I_rms={"P1": 3.2856},
                      temp_C=25., gap_mm=.3, B_start_mT=8.09973)
        inputs.update(changes)
        return self.op(self.inductor, **inputs)

    def forward_op(self, **changes):
        inputs = dict(V_on=28., t_on_s=1e-6, f_sw_hz=350e3, I_rms={"P1": .6, "S1": 1.5},
                      temp_C=25., gap_mm=0.)
        inputs.update(changes)
        return self.op(self.forward, **inputs)


# ------------------------------------------------------------------------------
# 1. the inductance matrix of four windings
# ------------------------------------------------------------------------------
class InductanceMatrixTests(_Bench):
    W1 = [("P1", "primary", 1), ("P2", "primary", 1), ("S1", "secondary", 1), ("S2", "secondary", 1)]
    W2 = [("P1", "primary", 1), ("P2", "primary", 1), ("S1", "secondary", 2), ("S2", "secondary", 2)]
    W4 = [("P1", "primary", 2), ("P2", "primary", 2), ("S1", "secondary", 2), ("S2", "secondary", 2)]

    def solve(self, windings, layers, gap=0.0):
        plan = pm.WindingPlan("transformer", [pm.Winding(*w) for w in windings])
        stack = pm.Stackup(layers, **self.film)
        a_l = pm.resolve_A_L_nH(self.mat, self.core, gap)
        return plan, stack, a_l, pm.coupling(self.d, plan, stack, A_L_nH=a_l, core=self.core)

    def test_four_single_turn_sheets_give_the_textbook_pair_leakages(self):
        """One turn on each of four sheets. With one ampere down in sheet i
        and up in sheet j the window MMF rises through i, stays at one to j
        and falls through j: integral F^2 dz = t/3 + what lies between + t/3."""
        plan, stack, a_l, cp = self.solve(self.W1, ["P1", "P2", "S1", "S2"])
        self.assertEqual(cp["leakage_form"], "matrix")
        t, s = pm.CU_WEIGHTS_UM["2 oz"] / 1000.0, stack.dielectric_mm
        scale = MU0 * math.pi * (self.d.r_in_win + self.d.r_out_win) / (self.d.r_out_win - self.d.r_in_win)
        L, names = np.array(cp["L_H"]), cp["names"]
        for i in range(4):
            for j in range(i + 1, 4):
                want = scale * (2 * t / 3 + (j - i) * s + (j - i - 1) * t) * 1e-3
                x = np.zeros(4)
                x[i], x[j] = 1.0, -1.0
                self.assertAlmostEqual(x @ L @ x / want, 1.0, places=12, msg="%s-%s" % (names[i], names[j]))
                self.assertAlmostEqual(cp["leakage_pairs_H"][names[i], names[j]] / want, 1.0, places=12)
        # the common mode is the core's: one ampere in every winding links turns^2 * A_L each way
        ones = np.ones(4)
        self.assertAlmostEqual(ones @ L @ ones / (16 * a_l * 1e-9), 1.0, delta=2e-3)
        self.assertGreater(ones @ L @ ones, 16 * a_l * 1e-9)

    def test_any_balanced_currents_hold_the_window_field_energy(self):
        """Not only the six pairs: every set of currents whose ampere-turns
        sum to zero, against the direct field integral for those currents."""
        rng = np.random.default_rng(1)
        blank = pm.BLANK_LAYER
        for label, windings, layers, gap in (
                ("in order", self.W1, ["P1", "P2", "S1", "S2"], 0.0),
                ("wide barrier", self.W1, ["P1", "P2"] + [blank] * 6 + ["S1", "S2"], 0.0),
                ("nested", self.W2, ["P2", "S2", "S1", "S1", "S2", "P1"], 0.0),
                ("nested, 2 mm gap", self.W2, ["P2", "S2", "S1", "S1", "S2", "P1"], 2.0),
                ("interleaved", self.W4, ["P1", "S1", "P2", "S2", "S2", "P2", "S1", "P1"], 0.1)):
            with self.subTest(design=label):
                plan, stack, a_l, cp = self.solve(windings, layers, gap)
                L, names = np.array(cp["L_H"]), cp["names"]
                turns = np.array([w.turns for w in plan.windings], dtype=float)
                self.assertEqual(cp["leakage_form"], "matrix")
                np.testing.assert_allclose(L, L.T, rtol=0, atol=1e-18)
                self.assertGreater(np.linalg.eigvalsh(L)[0], 0.0)
                for _ in range(4):
                    current = rng.normal(size=4)
                    current -= turns * (turns @ current) / (turns @ turns)     # ampere-turns to zero
                    field = pm.leakage_inductance(self.d, plan, stack, dict(zip(names, current)),
                                                  reference_winding=names[0])
                    self.assertTrue(field["mmf_balanced"])
                    self.assertAlmostEqual(current @ L @ current / (field["L_lk_H"] * current[0] ** 2),
                                           1.0, places=10)
                # what is left after the leakage is the core term alone
                rest = L - np.array(cp["leakage_H"])
                np.testing.assert_allclose(rest, a_l * 1e-9 * np.outer(turns, turns), rtol=1e-12)

    def test_stack_the_star_could_not_hold_is_solved_and_exported(self):
        """P2 / S2 / S1 / S1 / S2 / P1: v7.9.0 refused this inductance matrix."""
        plan, stack, a_l, cp = self.solve(self.W2, ["P2", "S2", "S1", "S1", "S2", "P1"])
        self.assertEqual(cp["star"]["l_H"], {})
        k = np.array(cp["k_matrix"])
        self.assertTrue(((k > 0.9) & (k <= 1.0)).all())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "part.py"
            pm.export_q3d_script(str(path), self.d, plan, stack, core=self.core, mat=self.mat,
                                 material_grade="3F36_simple")
            reference = (Path(tmp) / "part_expected_matrices.txt").read_text(encoding="utf-8")
            self.assertNotIn("could not be calculated", reference)
            self.assertIn("P2", reference)
            model = pm.ltspice_model(self.d, plan, stack, core=self.core, mat=self.mat, gap_mm=0.0)
            self.assertEqual((model["form"], model["leakage_form"]), ("coupling", "matrix"))
            np.testing.assert_allclose(np.array(model["L_H"]), np.array(cp["L_H"]), rtol=1e-12)

    def test_two_and_three_windings_keep_the_star(self):
        W = pm.Winding
        three = (pm.WindingPlan("transformer", [W("P1", "primary", 4), W("S1", "secondary", 2),
                                                W("S2", "secondary", 2, 2)]),
                 pm.Stackup(["S2", "P1", "P1", "P1", "S1", "S1", "P1", "S2", "S2", "S2"],
                            layer_turns=[1, 2, 3, 4, 1, 2, 1, 1, 2, 2], **self.film))
        for plan, stack in (self.platform, three):
            a_l = pm.resolve_A_L_nH(self.mat, self.core, 0.2)
            cp = pm.coupling(self.d, plan, stack, A_L_nH=a_l, core=self.core)
            self.assertEqual(cp["leakage_form"], "star")
            turns = np.array([w.turns for w in plan.windings], dtype=float)
            legs = np.array([cp["star"]["l_H"][w.name] for w in plan.windings])
            np.testing.assert_allclose(np.array(cp["L_H"]),
                                       a_l * 1e-9 * np.outer(turns, turns) + np.diag(legs), rtol=1e-13)

    def test_model_script_is_kept_when_the_reference_cannot_be_calculated(self):
        plan, stack = self.platform
        for layers_as_nets, writer, sidecar in (
                (False, "write_q3d_expected_matrices", "part_expected_matrices.txt"),
                (True, "write_q3d_expected_layer_matrix", "part_expected_layer_matrix.txt")):
            with self.subTest(layers_as_nets=layers_as_nets), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "part.py"
                with mock.patch.object(pm, writer, side_effect=ValueError("no reference here")):
                    pm.export_q3d_script(str(path), self.d, plan, stack, core=self.core, mat=self.mat,
                                         material_grade="3F36_simple", layers_as_nets=layers_as_nets)
                self.assertGreater(path.stat().st_size, 5000)
                note = (Path(tmp) / sidecar).read_text(encoding="utf-8")
                self.assertIn("could not be calculated", note)
                self.assertIn("no reference here", note)
                self.assertIn("does not\ndepend on it", note)
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["part.py", sidecar])


# ------------------------------------------------------------------------------
# 2. where a net MMF returns, and copper loss by waveform
# ------------------------------------------------------------------------------
class MmfReturnTests(_Bench):
    def test_shares_follow_the_reluctance_chain(self):
        _, stack = self.inductor
        ferrite = self.core.l_e_mm * 1e-3 / (MU0 * self.mat["mu_i"] * self.core.A_e_mm2 * 1e-6)
        for gap in (0.0, 0.05, 0.3, 1.0):
            back = pm.mmf_return_above(stack, self.core, gap, 0.0, self.mat)
            total = 1e9 / pm.resolve_A_L_nH(self.mat, self.core, gap)
            self.assertAlmostEqual(back["core_share"], ferrite / total, places=12)
            self.assertAlmostEqual(back["core_share"] + back["joint_share"], 1.0, places=12)
            self.assertEqual(back["basis"], "reluctance chain")
        self.assertGreater(pm.mmf_return_above(stack, self.core, 0.3, 0.0, self.mat)["joint_share"], 0.9)
        # with no material the joint takes everything once a gap is entered
        self.assertEqual(pm.mmf_return_above(stack, self.core, 0.3)["joint_share"], 1.0)
        self.assertEqual(pm.mmf_return_above(stack, self.core, 0.0)["joint_share"], 0.0)
        with self.assertRaises(ValueError):
            pm.mmf_return_above(stack, self.core, 0.3, float("nan"), self.mat)

    def test_twin_halves_take_it_at_mid_window_and_a_plate_core_on_top(self):
        _, stack = self.inductor
        twin = pm.mmf_return_above(stack, self.core, 0.3, 0.0, self.mat)
        self.assertEqual(twin["joint_depth_mm"], self.core.window_h_nom)
        # a centred stack in twin halves: what lies above a layer lies below its mirror image
        for upper, lower in zip(twin["above"], twin["above"][::-1]):
            self.assertAlmostEqual(upper + lower, 1.0, places=12)
        self.assertLess(twin["above"][2], 0.5)
        self.assertGreater(twin["above"][3], 0.5)
        plate = pm.core_from_json(next(e for n, e in self.cores.items() if n.startswith("EIR 23 ")))
        self.assertEqual(plate.wound_halves, 1)
        top = pm.mmf_return_above(stack, plate, 0.2, 0.0, self.mat)
        self.assertEqual(top["joint_depth_mm"], 0.0)
        for share in top["above"]:                       # every layer sits below the joint
            self.assertGreaterEqual(share, top["joint_share"])
        # moving the board to the floor of the window puts the mating plane above it
        low = pm.mmf_return_above(stack, self.core, 0.3, 0.0, self.mat, pcb_bottom_clearance_mm=0.05)
        self.assertGreater(min(low["above"]), twin["joint_share"])

    def test_profile_moves_by_the_share_above_each_layer(self):
        plan, stack = self.inductor
        plain = pm.layer_mmf_profile(plan, stack, {"P1": 2.0})
        self.assertEqual((plain[0]["F0"], plain[-1]["Fh"]), (0.0, 6.0))    # 3 turns, 2 A, counted from the top
        shares = [0.1, 0.1, 0.4, 0.6, 0.9, 0.9]
        moved = pm.layer_mmf_profile(plan, stack, {"P1": 2.0}, above=shares)
        for before, after, share in zip(plain, moved, shares):
            self.assertAlmostEqual(after["F0"], before["F0"] - 6.0 * share, places=12)
            self.assertAlmostEqual(after["Fh"], before["Fh"] - 6.0 * share, places=12)
            self.assertAlmostEqual(after["Fh"] - after["F0"], before["I"], places=12)
        with self.assertRaises(ValueError):
            pm.layer_mmf_profile(plan, stack, {"P1": 2.0}, above=[0.5] * 5)
        # balanced currents: nothing to return, the staircase is untouched
        plan, stack = self.flyback
        self.assertEqual(pm.layer_mmf_profile(plan, stack, {"P1": 1.0, "S1": -2.0}, above=[0.3] * 6),
                         pm.layer_mmf_profile(plan, stack, {"P1": 1.0, "S1": -2.0}))

    def test_mirrored_stack_dissipates_the_same(self):
        """The audit's mirror test: one winding driven, the other open, and
        the same board turned over. v7.9.0 gave two answers."""
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                              pm.Winding("S1", "secondary", 1)])
        drive = {"P1": 1.0, "S1": 0.0}
        for f in (1e6, 10e6):
            loss = {}
            for order in (("P1", "S1"), ("S1", "P1")):
                stack = pm.Stackup(list(order), **self.film)
                for mode in ("core", "face"):
                    res = pm.ac_resistance(self.d, plan, stack, f, 25.0, core=self.core, mat=self.mat,
                                           winding_currents=drive, mmf_return=mode)
                    loss[order, mode] = sum(w["P_cu_W"] for w in res["windings"].values())
            self.assertAlmostEqual(loss[("P1", "S1"), "core"] / loss[("S1", "P1"), "core"], 1.0, places=12)
            self.assertGreater(abs(loss[("P1", "S1"), "face"] / loss[("S1", "P1"), "face"] - 1.0), 0.1)

    def test_balanced_currents_do_not_depend_on_the_return(self):
        for design, gap in ((self.forward, 0.0), (self.flyback, 0.2), (self.platform, 0.0)):
            plan, stack = design
            seen = [pm.ac_resistance(self.wide, plan, stack, 350e3, 25.0, core=self.core, gap_mm=gap,
                                     mat=self.mat, mmf_return=mode) for mode in ("core", "face")]
            for w in plan.windings:
                self.assertEqual(seen[0]["windings"][w.name]["R_ac"], seen[1]["windings"][w.name]["R_ac"])
        with self.assertRaises(ValueError):
            pm.ac_resistance(self.wide, *self.forward, 350e3, mmf_return="sideways")

    def test_gapped_inductor_loses_less_in_one_dimension_with_the_gap_in_the_middle(self):
        plan, stack = self.inductor
        factor = {mode: pm.ac_resistance(self.wide, plan, stack, 350e3, 25.0, core=self.core, gap_mm=0.3,
                                         mat=self.mat, mmf_return=mode)["windings"]["P1"]["Fr_eff"]
                  for mode in ("core", "face")}
        self.assertLess(factor["core"], factor["face"])
        self.assertGreater(factor["core"], 1.0)
        # by hand: one ampere in the winding is half an ampere in each of two sheets, three
        # ampere-turns in all, and every sheet's MMF is moved by its share of those three
        back = pm.mmf_return_above(stack, self.core, 0.3, 0.0, self.mat)
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        res = pm.ac_resistance(self.wide, plan, stack, 350e3, 25.0, core=self.core, gap_mm=0.3,
                               mat=self.mat, R_turn_dc=r_turn)
        t = pm.CU_WEIGHTS_UM["2 oz"] / 1000.0
        eta = (self.wide.r_out_win - self.wide.r_in_win) / ((self.core.dout_nom - self.core.din_nom) / 2)
        skin, proximity = pm._dowell_coefficients(t / pm.skin_depth_mm(350e3, 25.0) * math.sqrt(eta))
        loss, flow = 0.0, 0.0
        for share in back["above"]:
            low, flow = flow, flow + 0.5
            loss += r_turn * (skin * 0.25 + proximity * (low + flow - 2 * 3.0 * share) ** 2)
        links = pm.winding_dcr(self.wide, plan, stack, 25.0, R_turn=r_turn)["windings"]["P1"]["R_link_vias"]
        self.assertAlmostEqual(res["windings"]["P1"]["R_ac"] / (loss + links), 1.0, places=12)
        self.assertEqual(res["mmf_return"]["joint_share"], back["joint_share"])


class WaveformTests(_Bench):
    @staticmethod
    def rms(segments):
        return math.sqrt(sum((b - a) * (y0 * y0 + y0 * y1 + y1 * y1) / 3 for a, b, y0, y1 in segments))

    @staticmethod
    def mean(segments):
        return sum((b - a) * (y0 + y1) / 2 for a, b, y0, y1 in segments)

    def test_spectrum_of_line_segments_is_the_fourier_series(self):
        k = np.arange(1, 41)
        duty = 0.3
        pulse = pm.waveform_spectrum([(0.0, duty, 2.0, 2.0)], 40)
        np.testing.assert_allclose(pulse["c"], 2.0 * (1 - np.exp(-2j * np.pi * k * duty)) / (2j * np.pi * k),
                                   rtol=0, atol=1e-13)
        self.assertAlmostEqual(pulse["mean"], 2.0 * duty)
        self.assertAlmostEqual(pulse["rms"], 2.0 * math.sqrt(duty))
        saw = pm.waveform_spectrum([(0.0, 1.0, 0.0, 1.0)], 40)             # y = t: c_k = j / (2 pi k)
        np.testing.assert_allclose(saw["c"], 1j / (2 * np.pi * k), rtol=0, atol=1e-13)
        # a symmetric triangle of 1 A peak to peak: odd harmonics only, 2 / (pi k)^2 each side
        tri = pm.waveform_spectrum([(0.0, 0.5, -0.5, 0.5), (0.5, 1.0, 0.5, -0.5)], 40)
        np.testing.assert_allclose(np.abs(tri["c"]), np.where(k % 2, 2.0 / (np.pi * k) ** 2, 0.0),
                                   rtol=0, atol=1e-13)
        self.assertAlmostEqual(tri["rms"], 1.0 / math.sqrt(12.0))
        # a ramp over half the period, then nothing: integral of t exp(-jwt) dt by parts
        w = 2 * np.pi * k
        half = pm.waveform_spectrum([(0.0, 0.5, 0.0, 0.5)], 40)
        np.testing.assert_allclose(half["c"], (np.exp(-0.5j * w) * (0.5j * w + 1) - 1) / w ** 2,
                                   rtol=0, atol=1e-13)
        # Parseval: the harmonics add up to the AC part
        many = pm.waveform_spectrum([(0.0, duty, 2.0, 2.0)], 20000)
        self.assertAlmostEqual(2 * np.sum(np.abs(many["c"]) ** 2) / (many["rms"] ** 2 - many["mean"] ** 2),
                               1.0, delta=1e-4)
        for bad in ([(0.5, 0.2, 1.0, 1.0)], [(0.0, 1.5, 1.0, 1.0)], [(0.0, 0.5, float("nan"), 1.0)]):
            with self.assertRaises(ValueError):
                pm.waveform_spectrum(bad, 5)

    def test_every_textbook_waveform_has_the_rms_entered(self):
        plan, _ = self.flyback
        rms = {"P1": 1.2573, "S1": 2.5146}
        for shape, ripple in (("pulse", 0.0), ("flyback", 4.1155), ("flyback", 1.0), ("flyback", 0.0),
                              ("ripple", 0.5), ("ripple", 4.0), ("ripple", 0.0)):
            with self.subTest(shape=shape, ripple=ripple):
                made = pm.ideal_winding_waveforms(plan, shape, 0.28, rms, ripple)
                for name, value in rms.items():
                    self.assertAlmostEqual(self.rms(made["segments"][name]), value, places=12)
        duty = 0.28
        pulse = pm.ideal_winding_waveforms(plan, "pulse", duty, rms)["segments"]
        self.assertEqual([seg[0][:2] for seg in pulse.values()], [(0.0, duty)] * 2)
        self.assertGreater(pulse["P1"][0][2], 0)
        self.assertLess(pulse["S1"][0][2], 0)                  # a forward secondary opposes the primary
        # discontinuous flyback: the secondary starts where the primary stops, with the same
        # ampere-turns in the same sense, and is back at zero before the period ends
        fly = pm.ideal_winding_waveforms(plan, "flyback", duty, rms, 4.1155)
        (p0, p1, start, peak), = fly["segments"]["P1"]
        (s0, s1, top, end), = fly["segments"]["S1"]
        self.assertEqual((fly["mode"], p0, start, p1, s0, end), ("discontinuous", 0.0, 0.0, duty, duty, 0.0))
        self.assertAlmostEqual(4 * peak, 2 * top, places=9)
        self.assertLess(s1, 1.0)
        # continuous: valley to peak on the primary, peak to valley on the secondary
        cont = pm.ideal_winding_waveforms(plan, "flyback", duty, rms, 1.0)
        (_, _, valley, peak), = cont["segments"]["P1"]
        (s0, s1, top, low), = cont["segments"]["S1"]
        self.assertEqual((cont["mode"], s0, s1), ("continuous", duty, 1.0))
        self.assertAlmostEqual(peak - valley, 1.0, places=12)
        self.assertAlmostEqual(top / low, peak / valley, places=9)
        # an inductor: the mean carries the DC, the ripple is the one entered
        plan, _ = self.inductor
        ripple = pm.ideal_winding_waveforms(plan, "ripple", 5 / 12, {"P1": 3.2856}, 4.6412)
        self.assertEqual(ripple["mode"], "continuous")
        (_, _, low, high), _ = ripple["segments"]["P1"]
        self.assertAlmostEqual(high - low, 4.6412, places=12)
        self.assertAlmostEqual(self.mean(ripple["segments"]["P1"]), math.sqrt(3.2856 ** 2 - 4.6412 ** 2 / 12),
                               places=12)
        for bad in (dict(shape="square"), dict(duty=1.0), dict(ripple_A=-1.0)):
            inputs = dict(shape="ripple", duty=0.4, I_rms={"P1": 1.0}, ripple_A=0.5)
            inputs.update(bad)
            with self.assertRaises(ValueError):
                pm.ideal_winding_waveforms(plan, **inputs)

    def test_dc_meets_the_dc_resistance_and_each_harmonic_its_own_frequency(self):
        """A single winding has no phase to get wrong: the loss must be the
        DC term plus the single-frequency result at every harmonic."""
        plan, stack = self.inductor
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        r_dc = pm.winding_dcr(self.wide, plan, stack, 25.0, R_turn=r_turn)["windings"]["P1"]["R_total"]
        flat = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, {"P1": [(0.0, 1.0, 3.0, 3.0)]}, 25.0,
                                        core=self.core, R_turn_dc=r_turn, gap_mm=0.3, mat=self.mat)
        self.assertAlmostEqual(flat["windings"]["P1"]["P_W"], 9.0 * r_dc, places=12)
        self.assertLess(flat["windings"]["P1"]["P_ac_W"], 1e-20)
        segments = pm.ideal_winding_waveforms(plan, "ripple", 5 / 12, {"P1": 3.2856}, 4.6412)["segments"]
        for mode in ("core", "face"):
            got = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, 25.0, core=self.core,
                                           harmonics=12, R_turn_dc=r_turn, gap_mm=0.3, mat=self.mat,
                                           mmf_return=mode)
            spectrum = pm.waveform_spectrum(segments["P1"], 12)
            want = spectrum["mean"] ** 2 * r_dc
            for k, c in enumerate(spectrum["c"], start=1):
                single = pm.ac_resistance(self.wide, plan, stack, k * 350e3, 25.0, core=self.core,
                                          R_turn_dc=r_turn, gap_mm=0.3, mat=self.mat, mmf_return=mode)
                want += 2 * abs(c) ** 2 * single["windings"]["P1"]["R_ac"]
            row = got["windings"]["P1"]
            # v7.10.1: the AC current above the twelfth harmonic is billed too, at the
            # resistance of the top harmonics; the twelve themselves are as before
            self.assertAlmostEqual((row["P_W"] - row["P_ac_rest_W"]) / want, 1.0, places=11, msg=mode)
            above = row["I_ac_rms"] ** 2 - 2 * float(np.sum(np.abs(spectrum["c"]) ** 2))
            self.assertAlmostEqual(row["P_ac_rest_W"] / (above * row["R_top_ohm"]), 1.0, places=9, msg=mode)
            tenth = pm.ac_resistance(self.wide, plan, stack, 10 * 350e3, 25.0, core=self.core,
                                     R_turn_dc=r_turn, gap_mm=0.3, mat=self.mat, mmf_return=mode)
            self.assertGreater(row["R_top_ohm"], tenth["windings"]["P1"]["R_ac"], msg=mode)
            self.assertLess(row["R_top_ohm"], single["windings"]["P1"]["R_ac"], msg=mode)
            self.assertAlmostEqual(got["net_dc_At"], 3 * spectrum["mean"], places=12)
        self.assertEqual((got["harmonics"], got["f_top_hz"]), (12, 12 * 350e3))
        with self.assertRaises(ValueError):
            pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, {"S9": []})
        with self.assertRaises(ValueError):
            pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, harmonics=0)

    def test_two_windings_keep_their_phase_at_every_harmonic(self):
        """Flyback currents never cancel: the primary stops where the
        secondary starts. Counted from the top face, the loss at each
        harmonic is I^H R I with the open-circuit resistance matrix."""
        plan, stack = self.flyback
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        segments = pm.ideal_winding_waveforms(plan, "flyback", 0.28, {"P1": 1.2573, "S1": 2.5146},
                                              4.1155)["segments"]
        got = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, 25.0, core=self.core,
                                       harmonics=10, R_turn_dc=r_turn, gap_mm=0.2, mat=self.mat,
                                       mmf_return="face")
        spectra = {n: pm.waveform_spectrum(segments[n], 10) for n in ("P1", "S1")}
        dc = pm.winding_dcr(self.wide, plan, stack, 25.0, R_turn=r_turn)["windings"]
        want = sum(spectra[n]["mean"] ** 2 * dc[n]["R_total"] for n in ("P1", "S1"))
        for k in range(1, 11):
            matrix = np.array(pm.ac_open_r_matrix(self.wide, plan, stack, k * 350e3, 25.0, core=self.core,
                                                  R_turn_dc=r_turn, mmf_return="face")["R_ohm"])
            phasor = math.sqrt(2.0) * np.array([spectra[n]["c"][k - 1] for n in ("P1", "S1")])
            want += (phasor.conj() @ matrix @ phasor).real
        # v7.10.1: ten harmonics hold nine tenths of these edges; the rest is billed on top
        total = sum(w["P_W"] - w["P_ac_rest_W"] for w in got["windings"].values())
        self.assertAlmostEqual(total / want, 1.0, places=11)
        # the figure of the independent audit for this example: DC plus ten harmonics, 58.68 mW
        self.assertAlmostEqual(total * 1e3, 58.68, delta=0.01)
        self.assertAlmostEqual(got["P_ac_rest_W"], sum(w["P_ac_rest_W"] for w in got["windings"].values()),
                               places=15)
        self.assertGreater(got["P_ac_rest_W"], 0.05 * total)
        self.assertLess(got["ac_resolved"], 0.95)
        # treating the whole RMS as one balanced sine, as v7.9.0 did, misses it
        sine = pm.ac_resistance(self.wide, plan, stack, 350e3, 25.0, core=self.core, R_turn_dc=r_turn)
        as_sine = sum(sine["windings"][n]["R_ac"] * i * i for n, i in (("P1", 1.2573), ("S1", 2.5146)))
        self.assertLess(as_sine, 0.85 * total)

    def test_inductor_figure_of_the_independent_audit(self):
        """3 A DC with 4.64 A of ripple, counted from the top face: 45.32 mW
        by the audit's hand calculation. v7.9.0 treated all 3.29 A as AC."""
        plan, stack = self.inductor
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        ripple = 7.0 * 1.190476e-6 / (9 * pm.resolve_A_L_nH(self.mat, self.core, 0.3) * 1e-9)
        segments = pm.ideal_winding_waveforms(plan, "ripple", 1.190476e-6 * 350e3, {"P1": 3.2856},
                                              ripple)["segments"]
        face = pm.copper_loss_waveforms(self.wide, plan, stack, 350e3, segments, 25.0, core=self.core,
                                        R_turn_dc=r_turn, gap_mm=0.3, mat=self.mat, mmf_return="face")
        self.assertAlmostEqual(face["windings"]["P1"]["P_W"] * 1e3, 45.32, delta=0.02)
        self.assertAlmostEqual(face["windings"]["P1"]["I_dc"], 3.0, delta=2e-4)
        self.assertEqual(face["harmonics"], 57)                  # up to 20 MHz
        self.assertGreater(face["windings"]["P1"]["ac_resolved"], 0.9999)


# ------------------------------------------------------------------------------
# 3 and 4. the operating point: what is checked, and where
# ------------------------------------------------------------------------------
class OperatingPointTests(_Bench):
    def test_design_type_picks_the_waveform(self):
        for run, shape, mode in ((self.forward_op, "pulse", "pulse"),
                                 (self.flyback_op, "flyback", "discontinuous"),
                                 (self.inductor_op, "ripple", "continuous")):
            res = run()
            self.assertEqual((res["waveform"]["requested"], res["waveform"]["shape"],
                              res["waveform"]["mode"]), ("auto", shape, mode))
            self.assertEqual(res["driven"], "P1")
            self.assertAlmostEqual(res["P_cu_W"], res["P_cu_dc_W"] + res["P_cu_ac_W"], places=15)
            for w in res["windings"].values():
                self.assertAlmostEqual(w["P_cu_W"], w["P_dc_W"] + w["P_ac_W"], places=15)
                self.assertAlmostEqual(w["I_rms"] ** 2, w["I_dc"] ** 2 + w["I_ac_rms"] ** 2, places=10)
        with self.assertRaises(ValueError):
            self.forward_op(waveform="sawtooth")
        # "sine" is the earlier treatment: the whole RMS at the switching frequency
        sine = self.forward_op(waveform="sine")
        plan, stack = self.forward
        r_turn = pm.turn_dcr_fdm(self.wide, "2 oz", 25.0)
        one = pm.ac_resistance(self.wide, plan, stack, 350e3, 25.0, core=self.core, R_turn_dc=r_turn)
        self.assertAlmostEqual(sine["P_cu_W"], sum(one["windings"][n]["R_ac"] * i * i
                                                   for n, i in (("P1", .6), ("S1", 1.5))), places=12)
        self.assertEqual(sine["P_cu_dc_W"], 0.0)

    def test_three_dimensional_factor_scales_the_ac_part_only(self):
        plain, raised = self.inductor_op(), self.inductor_op(acr_3d_factor=2.5)
        self.assertEqual(plain["P_cu_dc_W"], raised["P_cu_dc_W"])
        self.assertAlmostEqual(raised["P_cu_ac_W"], 2.5 * plain["P_cu_ac_W"], places=15)
        self.assertAlmostEqual(raised["P_cu_W"] - plain["P_cu_W"], 1.5 * plain["P_cu_ac_W"], places=15)
        # most of this inductor's loss is DC: the factor must not touch it
        self.assertGreater(plain["P_cu_dc_W"], 4 * plain["P_cu_ac_W"])

    def test_gapped_part_says_the_fringe_field_is_left_out(self):
        for res, excluded, in_factor in ((self.forward_op(), False, False),
                                         (self.flyback_op(), True, False),
                                         (self.inductor_op(), True, False),
                                         (self.inductor_op(acr_3d_factor=7.4), False, True),
                                         (self.flyback_op(waveform="pulse"), False, False)):
            self.assertEqual((res["gap_fringe_excluded"], res["gap_fringe_in_factor"]),
                             (excluded, in_factor))
        plan = self.inductor[0]
        colors = pm.winding_colors(plan)
        tile = vis.summarize_op(self.inductor_op(), plan, colors)["tiles"][3]
        self.assertEqual((tile["label"], tile["badge"], tile["tone"]),
                         ("Copper loss", ("LOWER BOUND", "warn"), "warn"))
        tile = vis.summarize_op(self.inductor_op(acr_3d_factor=7.4), plan, colors)["tiles"][3]
        self.assertEqual((tile["badge"], tile["tone"]), (None, "ink"))
        # balanced pulses on the gapped transformer leave nothing for the gap to throw out
        self.assertLess(self.flyback_op(waveform="pulse")["net_ac_rms_At"], 1e-9)

    def test_flux_is_checked_at_the_smallest_section(self):
        necked = replace(self.core, A_min_mm2=40.0)
        plan, stack = self.forward
        inputs = dict(V_on=28., t_on_s=1e-6, f_sw_hz=350e3, I_rms={"P1": .6, "S1": 1.5}, temp_C=25.)
        whole = pm.operating_point(self.wide, plan, stack, self.core, self.mat, **inputs)
        neck = pm.operating_point(self.wide, plan, stack, necked, self.mat, **inputs)
        self.assertEqual((neck["dB_mT"], neck["B_peak_mT"]), (whole["dB_mT"], whole["B_peak_mT"]))
        self.assertEqual((neck["A_min_mm2"], neck["A_e_mm2"]), (40.0, self.core.A_e_mm2))
        self.assertAlmostEqual(neck["B_peak_min_mT"], neck["B_peak_mT"] * self.core.A_e_mm2 / 40.0, places=12)
        self.assertAlmostEqual(neck["B_utilization"], neck["B_peak_min_mT"] / neck["B_limit_mT"], places=12)
        # a pulse that passes on A_e and not on A_min: 90 % of the reference on A_e
        long = dict(inputs, f_sw_hz=100e3, t_on_s=0.9 * 520e-3 * 5 * self.core.A_e_mm2 * 1e-6 / 28.)
        self.assertTrue(pm.operating_point(self.wide, plan, stack, self.core, self.mat, **long)["B_ok"])
        tight = pm.operating_point(self.wide, plan, stack, necked, self.mat, **long)
        self.assertFalse(tight["B_ok"])
        self.assertIn(("Flux at the smallest core section", False), tight["checks"])
        # the catalog carries A_min, and a section larger than A_e is never used
        for name, entry in self.cores.items():
            core = pm.core_from_json(entry)
            listed = entry["effective_parameters"].get("A_min_mm2")
            self.assertEqual(core.A_min_mm2, listed, name)
        self.assertEqual(pm.operating_point(self.wide, plan, stack, replace(self.core, A_min_mm2=80.0),
                                            self.mat, **inputs)["A_min_mm2"], self.core.A_e_mm2)
        smaller = [n for n, e in self.cores.items()
                   if e["effective_parameters"].get("A_min_mm2", 1e9) < 0.9 * e["effective_parameters"]["A_e_mm2"]]
        self.assertTrue(smaller, "the catalog was expected to hold cores whose A_min is well below A_e")

    def test_badge_names_the_checks_that_were_made(self):
        plan = self.forward[0]
        colors = pm.winding_colors(plan)
        res = self.forward_op()
        self.assertEqual([name for name, _ in res["checks"]],
                         ["Flux at the smallest core section", "P1 foil current density",
                          "S1 foil current density", "P1 via barrels", "S1 via barrels"])
        self.assertTrue(all(passed is True for _, passed in res["checks"]))
        self.assertEqual(vis.summarize_op(res, plan, colors)["badge"],
                         ("FLUX, FOIL AND VIA CHECKS PASS", "ok"))
        # the audit's variation: one 0.20 mm drill with 20 um of plating at each site, 1 A and
        # 2 A. Foil density 11.27 A/mm2 in both windings; 2.00 A in a barrel good for 1.054 A.
        # v7.9.0 showed ALL CHECKS PASS here.
        thin = pm.derive(self.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5, via_drill_mm=.2,
                                               via_plating_um=20., vias_per_site=1))
        stack = self.forward[1]
        hot = pm.operating_point(thin, plan, stack, self.core, self.mat, V_on=28., t_on_s=1e-6,
                                 f_sw_hz=350e3, I_rms={"P1": 1., "S1": 2.}, temp_C=25.)
        for name in ("P1", "S1"):
            self.assertAlmostEqual(hot["windings"][name]["J_pk_A_mm2"], 11.27, delta=0.005)
            self.assertTrue(hot["windings"][name]["J_ok"])
        self.assertAlmostEqual(hot["via"]["I_chart_A"], 1.054, delta=0.0005)
        self.assertAlmostEqual(hot["windings"]["S1"]["via_A_per_barrel"], 2.0, places=12)
        self.assertAlmostEqual(hot["windings"]["S1"]["via_margin"], 0.527, delta=0.0005)
        self.assertEqual((hot["windings"]["P1"]["via_ok"], hot["windings"]["S1"]["via_ok"]), (True, False))
        self.assertEqual([name for name, passed in hot["checks"] if passed is False], ["S1 via barrels"])
        summary = vis.summarize_op(hot, plan, colors)
        self.assertEqual((summary["badge"], summary["over"]), (("1 CHECK OVER LIMIT", "bad"), ["S1 via barrels"]))
        # the same figures as the via screen of the app
        against = pm.via_current_check(thin, plan, stack, {"P1": 1., "S1": 2.})
        self.assertEqual(against["windings"]["S1"]["I_per_barrel_A"], hot["windings"]["S1"]["via_A_per_barrel"])
        self.assertEqual(against["I_chart_A"], hot["via"]["I_chart_A"])


class ClearanceTests(_Bench):
    def check(self, design):
        """The result the Layer-by-layer via check window shows."""
        plan, stack = design
        return pm.render_layer_check_fig(Figure(), self.wide, plan, stack)

    def test_via_lands_are_judged_by_what_they_separate(self):
        res = self.check(self.forward)
        spacing = res["copper_spacing_mm"]
        self.assertAlmostEqual(spacing, 0.6, places=12)                 # the copper spacing on Margins
        self.assertAlmostEqual(spacing, 2 * self.wide.half_slit, places=12)
        for kind in ("other", "same"):
            gap = res["via_%s_clear_mm" % kind]
            self.assertEqual(res["via_%s_ok" % kind], gap >= spacing - 1e-9)
            via_winding, _, _, copper_winding, _ = res["via_%s_at" % kind]
            self.assertEqual(via_winding == copper_winding, kind == "same")
        # on this example a land sits nearer its own winding's next turn than the spacing
        self.assertTrue(res["via_other_ok"])
        self.assertFalse(res["via_same_ok"])
        self.assertEqual(vis.summarize_via(res)["badge"], ("SAME-WINDING GAP BELOW SPACING", "warn"))
        tiles = {t["label"]: t for t in vis.summarize_via(res)["tiles"]}
        self.assertEqual(tiles["Via isolation gap"]["badge"], ("MEETS", "ok"))
        self.assertEqual(tiles["Via to own winding"]["badge"], ("BELOW", "warn"))
        self.assertEqual(tiles["Via isolation gap"]["value"], "%.3f mm" % res["via_other_clear_mm"])
        # an isolation gap below the spacing is a failed clearance, not a caution
        low = copy.deepcopy(res)
        low["via_other_clear_mm"], low["via_other_ok"] = spacing - 0.05, False
        summary = vis.summarize_via(low)
        self.assertEqual(summary["badge"], ("1 CLEARANCE BELOW TARGET", "bad"))
        self.assertEqual(summary["tiles"][0]["badge"], ("BELOW", "bad"))
        clean = copy.deepcopy(res)
        clean["via_same_clear_mm"], clean["via_same_ok"] = spacing + 0.05, True
        self.assertEqual(vis.summarize_via(clean)["badge"], ("CLEARANCES MEET TARGET", "ok"))

    def test_one_winding_has_no_isolation_gap_to_report(self):
        res = self.check(self.inductor)
        self.assertIsNone(res["via_other_clear_mm"])
        self.assertTrue(res["via_other_ok"])
        self.assertEqual(vis.summarize_via(res)["tiles"][0]["value"], "none")


# ------------------------------------------------------------------------------
# 5. core-loss bands
# ------------------------------------------------------------------------------
class BandRuleTests(_Bench):
    @staticmethod
    def law(band, f_hz, b_mT, t_C):
        """The workbook formula, typed in here: W/m3 over 1000."""
        return (band["Cm"] * f_hz ** band["x"] * (b_mT / 1000.0) ** band["y"]
                * (band["Ct2"] * t_C ** 2 - band["Ct1"] * t_C + band["Ct"]) / 1000.0)

    def test_a_band_owns_its_lower_edge(self):
        cl = self.models["3C95_simple"]["core_loss"]
        low, mid, high = cl["bands"]
        self.assertEqual((low["f_max_Hz"], mid["f_min_Hz"], mid["f_max_Hz"], high["f_min_Hz"]),
                         (150e3, 150e3, 300e3, 300e3))
        for f, band in ((20e3, low), (149999.9, low), (150e3, mid), (299999.9, mid), (300e3, high),
                        (350e3, high), (high["f_max_Hz"], high)):
            got = pm.ferroxcube_Pv_kW_m3(cl, f, 50.0, 100.0)
            self.assertIs(got["band"], band, f)
            self.assertFalse(got["out_of_range"] or got["between_bands"], f)
            self.assertAlmostEqual(got["Pv_kW_m3"] / self.law(band, f, 50.0, 100.0), 1.0, places=12)
        # the two laws do not meet: 150 kHz and 300 kHz each have one answer, the upper band's
        self.assertAlmostEqual(pm.ferroxcube_Pv_kW_m3(cl, 150e3, 50.0, 100.0)["Pv_kW_m3"],
                               self.law(mid, 150e3, 50.0, 100.0), places=12)
        self.assertGreater(abs(self.law(low, 150e3, 50.0, 100.0) / self.law(mid, 150e3, 50.0, 100.0) - 1), 0.3)
        for f in (19e3, high["f_max_Hz"] + 1.0):
            self.assertTrue(pm.ferroxcube_Pv_kW_m3(cl, f, 50.0, 100.0)["out_of_range"])

    def test_one_hertz_between_two_bands_is_inside_the_table(self):
        cl = self.models["3F36_simple"]["core_loss"]
        low, mid, _ = cl["bands"]
        self.assertEqual((low["f_max_Hz"], mid["f_min_Hz"]), (499999.0, 500000.0))
        for f, band in ((499999.2, low), (499999.8, mid)):
            got = pm.ferroxcube_Pv_kW_m3(cl, f, 50.0, 100.0)
            self.assertIs(got["band"], band)
            self.assertEqual((got["between_bands"], got["out_of_range"]), (True, False))

    def test_near_a_join_the_other_law_is_reported(self):
        cl = self.models["3C95_simple"]["core_loss"]
        low, mid, high = cl["bands"]
        for f, mine, other, side, join in ((140e3, low, mid, "below", 150e3), (160e3, mid, low, "above", 150e3),
                                           (280e3, mid, high, "below", 300e3), (320e3, high, mid, "above", 300e3)):
            near = pm.ferroxcube_Pv_kW_m3(cl, f, 50.0, 100.0)["near_join"]
            self.assertEqual((near["f_join_Hz"], near["side"]), (join, side))
            self.assertAlmostEqual(near["Pv_other_kW_m3"], self.law(other, f, 50.0, 100.0), places=12)
            self.assertAlmostEqual(near["ratio"], self.law(other, f, 50.0, 100.0) / self.law(mine, f, 50.0, 100.0),
                                   places=12)
        for f in (100e3, 134e3, 166e3, 200e3, 269e3, 331e3):           # more than 10 % from either join
            self.assertIsNone(pm.ferroxcube_Pv_kW_m3(cl, f, 50.0, 100.0)["near_join"], f)
        # through to the loss result and the operating-point tile
        mat = pm.mat_adapter(self.entry, self.models["3C95_simple"])
        loss = pm.core_loss_W(mat, self.core, 310e3, 50.0, 100.0)
        self.assertEqual(loss["near_join"]["f_join_Hz"], 300e3)
        self.assertIsNone(pm.core_loss_W(mat, self.core, 350e3, 50.0, 100.0)["near_join"])
        plan, stack = self.forward
        res = pm.operating_point(self.wide, plan, stack, self.core, mat, V_on=28., t_on_s=1e-6,
                                 f_sw_hz=310e3, I_rms={"P1": .6, "S1": 1.5}, temp_C=100.)
        tile = vis.summarize_op(res, plan, pm.winding_colors(plan))["tiles"][2]
        self.assertEqual((tile["label"], tile["badge"]), ("Core loss", ("BAND JOIN", "warn")))


# ------------------------------------------------------------------------------
# the smaller items
# ------------------------------------------------------------------------------
class CatalogInductanceTests(_Bench):
    def test_ungapped_set_uses_the_catalog_value(self):
        listed = pm.catalog_A_L_nH(self.mat)
        self.assertEqual(listed, self.entry["materials"]["3F36"]["A_L_nH"])
        chain = pm.assembly_A_L_nH(self.mat["mu_i"], self.core, 0.0, 0.0)
        self.assertGreater(chain, 1.3 * listed)                 # halves with no joint at all
        self.assertEqual(pm.resolve_A_L_nH(self.mat, self.core), listed)
        self.assertEqual(pm.resolve_A_L_nH(self.mat, self.core, mating="ideal"), chain)
        # a gap or bondline that outweighs the lapped joint takes over, and nothing else changes
        for gap, glue in ((0.05, 0), (0.3, 0), (0.0, 25)):
            self.assertEqual(pm.resolve_A_L_nH(self.mat, self.core, gap, glue),
                             pm.assembly_A_L_nH(self.mat["mu_i"], self.core, gap, glue))
            self.assertLess(pm.resolve_A_L_nH(self.mat, self.core, gap, glue), listed)
        # no catalog value, or only an estimate: the chain stands
        for change in (dict(A_L0_nH=None), dict(A_L0_source="estimated")):
            self.assertEqual(pm.resolve_A_L_nH(dict(self.mat, **change), self.core), chain)
            self.assertIsNone(pm.catalog_A_L_nH(dict(self.mat, **change)))
        with self.assertRaises(ValueError):
            pm.resolve_A_L_nH(self.mat, self.core, mating="glued")

    def test_solver_reference_keeps_the_touching_faces_the_model_has(self):
        plan, stack = self.forward
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reference.txt"
            pm.write_q3d_expected_matrices(str(path), self.wide, plan, stack, self.mat, core=self.core)
            text = path.read_text(encoding="utf-8")
        chain = pm.assembly_A_L_nH(self.mat["mu_i"], self.core, 0.0, 0.0)
        self.assertIn("A_L(g,t)=%.0f nH [mu_i chain]" % chain, text)
        self.assertIn("catalog A_L, %g nH" % pm.catalog_A_L_nH(self.mat), text)
        # the inductances listed are the model's: built on the chain value, not the catalog's
        ideal = pm.coupling(self.wide, plan, stack, A_L_nH=chain, core=self.core)["L_H"]
        self.assertIn("%.4f" % (ideal[0][0] * 1e6), text)
        self.assertGreater(ideal[0][0], 25 * chain * 1e-9)


# ------------------------------------------------------------------------------
# capacitance beside the adjacent plates
# ------------------------------------------------------------------------------
class StrayCapacitanceTests(_Bench):
    def test_terms_against_the_q3d_layer_solve_of_the_platform_transformer(self):
        """Q3D Extractor, one net per copper layer and the core as a
        conductor, on this stack (9 Dec 2026): 3.23 pF from each outer layer
        to the core and 0.33 to 0.53 pF from each inner one, 9.99 pF in all;
        1.0 to 1.2 pF between sheets with one sheet between; 543.18 pF
        across the barrier, 45.67 and 46.96 pF seen at the windings."""
        plan, stack = self.platform
        beside = pm.stray_capacitances(self.d, plan, stack, self.core)
        self.assertEqual(sorted(beside["face_pF"]), [1, 11])
        for layer in (1, 11):
            self.assertAlmostEqual(beside["core_pF"][layer] / 3.23, 1.0, delta=0.05)
        for layer in range(2, 11):
            self.assertTrue(0.33 <= beside["core_pF"][layer] <= 0.53, layer)
            self.assertAlmostEqual(beside["core_pF"][layer], beside["edge_pF"], places=12)
        self.assertAlmostEqual(beside["core_total_pF"] / 9.99, 1.0, delta=0.05)
        self.assertEqual([x["layers"] for x in beside["skip"]], [(k, k + 2) for k in range(1, 10)])
        for pair in beside["skip"]:
            self.assertTrue(1.0 <= pair["C_pF"] <= 1.2, pair["layers"])
        seen = pm.winding_capacitances(self.d, plan, stack, core=self.core)
        self.assertAlmostEqual(seen["C_iso_pF"] / 543.18, 1.0, delta=0.01)
        self.assertAlmostEqual(seen["self"]["P1"]["C_self_pF"] / 45.67, 1.0, delta=0.01)
        self.assertAlmostEqual(seen["self"]["S1"]["C_self_pF"] / 46.96, 1.0, delta=0.02)
        # the adjacent plates alone are kept beside it, and are the v7.9.0 result
        plain = pm.winding_capacitances(self.d, plan, stack)
        self.assertIsNone(plain["strays"])
        self.assertEqual(seen["plates_only"]["C_iso_pF"], plain["C_iso_pF"])
        self.assertEqual(seen["plates_only"]["self"]["S1"], plain["self"]["S1"]["C_self_pF"])
        self.assertLess(plain["self"]["S1"]["C_self_pF"], 0.97 * 46.96)   # what the plates alone miss

    def test_face_and_edge_terms_are_the_stated_formulas(self):
        plan, stack = self.platform
        beside = pm.stray_capacitances(self.d, plan, stack, self.core)
        height = pm.stack_height_mm(11, "2 oz", 0.127)
        gap = (self.core.window_total_nom - height) / 2
        self.assertAlmostEqual(beside["gap_top_mm"], gap, places=12)
        self.assertAlmostEqual(beside["gap_bottom_mm"], gap, places=12)
        wall = (2 * math.pi * self.d.r_in_win
                + 4 * math.asin(self.core.bd_nom / self.core.dout_nom) * self.d.r_out_win)
        self.assertAlmostEqual(beside["edge_pF"] / (pm.CORE_EDGE_FACTOR * EPS0_PF_MM * wall), 1.0,
                               delta=5e-5)
        # a face is a plate across the gap with Palmer's fringe: its area is below the ring's
        width = self.d.r_out_win - self.d.r_in_win
        fringe = 1 + gap / (math.pi * width) * (1 + math.log(2 * math.pi * width / gap))
        ring = math.pi * (self.d.r_out_win ** 2 - self.d.r_in_win ** 2)
        area = beside["face_pF"][1] * gap / (EPS0_PF_MM * fringe)
        self.assertTrue(0.5 * ring < area < ring, (area, ring))
        # lowering the board by 0.1 mm: each face follows 1 / gap times its own fringe factor
        low = pm.stray_capacitances(self.d, plan, stack, self.core, pcb_bottom_clearance_mm=gap - 0.1)
        self.assertAlmostEqual(low["gap_top_mm"], gap + 0.1, places=12)
        self.assertAlmostEqual(low["gap_bottom_mm"], gap - 0.1, places=12)
        for layer, moved in ((1, gap + 0.1), (11, gap - 0.1)):
            scale = ((1 + moved / (math.pi * width) * (1 + math.log(2 * math.pi * width / moved))) / moved
                     / (fringe / gap))
            self.assertAlmostEqual(low["face_pF"][layer] / beside["face_pF"][layer], scale, places=9)
        self.assertEqual(low["skip"], beside["skip"])
        # a filled gap raises the faces by its permittivity and nothing else
        filled = pm.stray_capacitances(self.d, plan, stack, self.core, fill_er=3.0)
        self.assertAlmostEqual(filled["face_pF"][1], 3.0 * beside["face_pF"][1], places=12)
        self.assertEqual((filled["edge_pF"], filled["skip"]), (beside["edge_pF"], beside["skip"]))
        for bad in (dict(fill_er=0.5), dict(pcb_bottom_clearance_mm=float("nan")),
                    dict(pcb_bottom_clearance_mm=self.core.window_total_nom)):
            with self.assertRaises(ValueError):
                pm.stray_capacitances(self.d, plan, stack, self.core, **bad)

    def test_sheets_one_apart_couple_through_the_slit_of_the_sheet_between(self):
        plan, stack = self.platform
        beside = pm.stray_capacitances(self.d, plan, stack, self.core)
        t = pm.CU_WEIGHTS_UM["2 oz"] / 1000.0
        rim = 2 * math.pi * (self.d.r_in_win + self.d.r_out_win)
        for pair in beside["skip"]:
            self.assertAlmostEqual(pair["s_mm"], 2 * 0.127 + t, places=12)
            want = (EPS0_PF_MM * 3.4 * pair["area_mm2"] / pair["s_mm"]
                    + pm.SKIP_EDGE_FACTOR * EPS0_PF_MM * 3.4 * rim)
            self.assertAlmostEqual(pair["C_pF"] / want, 1.0, delta=5e-5)
            self.assertLess(pair["area_mm2"], 0.05 * math.pi * (self.d.r_out_win ** 2 - self.d.r_in_win ** 2))

    def test_layer_matrix_with_and_without_the_core(self):
        plan, stack = self.platform
        plates = pm.layer_capacitance_matrix(self.d, plan, stack)
        whole = pm.layer_capacitance_matrix(self.d, plan, stack, core=self.core)
        bare = pm.layer_capacitance_matrix(self.d, plan, stack, core=self.core, core_net=False)
        self.assertEqual((len(plates["names"]), len(whole["names"]), len(bare["names"])), (11, 12, 11))
        self.assertEqual((whole["names"][-1], whole["core_net"], bare["core_net"], plates["core_net"]),
                         ("CORE", True, False, False))
        for made in (plates, whole, bare):
            self.assertLess(abs(made["C_pF"].sum(axis=1)).max(), 1e-10)       # nothing reaches a ground
        beside = whole["strays"]
        for pair in beside["skip"]:
            a, b = pair["layers"]
            self.assertAlmostEqual(-whole["C_pF"][a - 1, b - 1], pair["C_pF"], places=12)
            self.assertAlmostEqual(-bare["C_pF"][a - 1, b - 1], pair["C_pF"], places=12)
            self.assertEqual(plates["C_pF"][a - 1, b - 1], 0.0)
        for layer, value in beside["core_pF"].items():
            self.assertAlmostEqual(-whole["C_pF"][layer - 1, -1], value, places=12)
        np.testing.assert_allclose(np.diag(whole["C_pF"], 1)[:10], np.diag(plates["C_pF"], 1), rtol=1e-12)
        # the terminal network built from it is the one the windows and the LTspice export use
        net = pm.winding_capacitance_network(self.d, plan, stack, core=self.core)
        held = pm.reduce_layer_capacitance(whole["names"], whole["C_pF"], self.d, plan, stack)
        np.testing.assert_allclose(net["C_pF"], held["C_pF"], rtol=0, atol=1e-10)
        self.assertLess(abs(net["C_pF"].sum(axis=1)).max(), 1e-9)

    def test_q3d_comparison_carries_the_same_terms_on_the_toolkit_side(self):
        plan, stack = self.platform
        with tempfile.TemporaryDirectory() as tmp:
            for core_net in (True, False):
                path = str(Path(tmp) / ("layers_%s.txt" % core_net))
                pm.write_q3d_expected_layer_matrix(path, self.d, plan, stack, core=self.core,
                                                   core_net=core_net)
                read = pm.read_capacitance_matrix(path)
                self.assertEqual("CORE" in read["names"], core_net)
                result = pm.reduce_q3d_layer_matrix(path, self.d, plan, stack, core_dims=self.core)
                self.assertEqual(bool(result["fea"]["core"]), core_net)
                self.assertEqual(bool(result["app"]["core"]), core_net)
                np.testing.assert_allclose(result["fea"]["C_pF"], result["app"]["C_pF"], atol=2e-5)
                self.assertAlmostEqual(result["fea"]["nonadjacent"]["total_pF"],
                                       result["app_strays"]["skip_total_pF"], places=5)
                self.assertIn("Beside the adjacent plates, pF", result["report"])
                self.assertNotRegex(result["report"], r"[-+]\d+\.\d %")       # the two sides are equal
                self.assertEqual("layers to the core, total" in result["report"], core_net)
            # without the core's dimensions the toolkit side is the adjacent plates, as in v7.9.0
            plain = pm.reduce_q3d_layer_matrix(path, self.d, plan, stack)
            self.assertIsNone(plain["app_strays"])
            # v7.10.1: the file read here is the toolkit's own, and the report says so
            self.assertEqual(plain["source"]["origin"], "expected")
            self.assertIn("In the expected matrix and not in the toolkit's estimate", plain["report"])


if __name__ == "__main__":
    unittest.main()
