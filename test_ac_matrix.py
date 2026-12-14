"""Checks for the v7.10.0 copper resistance matrix. Run with python -m unittest discover.

The figures come from the AC resistance reporting audit of v7.8.0 (its two
matrices, its balanced totals and its open-winding case, all on the top-face
rule it was written against), from a layer sum written out by hand, and from
ac_resistance(), which walks the layers for one drive at a time and shares no
code with the quadratic form. Those fixtures explicitly select the 1D comparator.
The Q3D reference checks exercise the field solver used by the present export.
"""
import math
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as vis

F0, TEMP = 350e3, 25.0


class _Bench(unittest.TestCase):
    reports = {}

    @classmethod
    def setUpClass(cls):
        cls.app = Path(pm.__file__).resolve().parent
        cores = pm.load_core_library(cls.app / "planar_magnetics_cores.json")
        models = pm.load_material_library(cls.app / "planar_magnetics_materials.json")
        entry = cores["ER23/3.6/13"]
        cls.core = pm.core_from_json(entry)
        cls.mat36 = pm.mat_adapter(entry, models["3F36_simple"])
        cls.mat95 = pm.mat_adapter(entry, models["3C95_simple"])
        cls.plate_entry = next(e for name, e in cores.items() if name.startswith("EIR 23"))
        film = dict(cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        cls.film = film
        W = pm.Winding
        wide = pm.derive(cls.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5))
        tight = pm.derive(cls.core, pm.Margins())
        # name: geometry, plan, stack, gap in mm, material
        cls.cases = {
            # examples/01_forward_ungapped.json
            "forward": (wide, pm.WindingPlan("transformer", [W("P1", "primary", 5),
                                                             W("S1", "secondary", 2, 2)]),
                        pm.Stackup(["P1", "S1"] * 4 + ["P1", "-"],
                                   layer_turns=[1, 1, 2, 1, 3, 2, 4, 2, 5, None], **film),
                        0.0, cls.mat36),
            # the reporting audit's 4:2:2 fixture
            "three": (tight, pm.WindingPlan("transformer", [W("P1", "primary", 4),
                                                            W("S1", "secondary", 2),
                                                            W("S2", "secondary", 2, 2)]),
                      pm.Stackup(["S2", "P1", "P1", "P1", "S1", "S1", "P1", "S2", "S2", "S2"],
                                 layer_turns=[1, 2, 3, 4, 1, 2, 1, 1, 2, 2], **film),
                      0.2, cls.mat95),
            # examples/03_inductor_gapped.json
            "inductor": (wide, pm.WindingPlan("inductor", [W("P1", "primary", 3, 2)]),
                         pm.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3], **film),
                         0.3, cls.mat36),
            # primary and secondary apart, not interleaved: a stack with an up side
            "apart": (wide, pm.WindingPlan("transformer", [W("P1", "primary", 4), W("S1", "secondary", 2)]),
                      pm.Stackup(["P1"] * 4 + ["S1"] * 2, layer_turns=[1, 2, 3, 4, 1, 2], **film),
                      0.0, cls.mat36),
            "four": (tight, pm.WindingPlan("transformer", [W("P1", "primary", 2), W("P2", "primary", 2),
                                                           W("S1", "secondary", 2),
                                                           W("S2", "secondary", 2)]),
                     pm.Stackup(["P1", "S1", "P2", "S2", "S2", "P2", "S1", "P1"],
                                layer_turns=[1, 1, 1, 1, 2, 2, 2, 2], **film),
                     0.1, cls.mat36),
        }
        cls.r_turn = {name: pm.turn_dcr_fdm(case[0], "2 oz", TEMP) for name, case in cls.cases.items()}
        cls.reports = _Bench.reports

    def matrix(self, name, **options):
        d, plan, stack, gap, mat = self.cases[name]
        options.setdefault("gap_mm", gap)
        options.setdefault("mat", mat)
        options.setdefault("solver", "1d")
        return pm.ac_resistance_matrix(d, plan, stack, options.pop("f_hz", F0), TEMP, core=self.core,
                                       R_turn_dc=self.r_turn[name], **options)

    def layers(self, name, currents, **options):
        """The layer walk of ac_resistance() for one drive."""
        d, plan, stack, gap, mat = self.cases[name]
        options.setdefault("gap_mm", gap)
        options.setdefault("mat", mat)
        return pm.ac_resistance(d, plan, stack, options.pop("f_hz", F0), TEMP, core=self.core,
                                R_turn_dc=self.r_turn[name], winding_currents=currents, **options)

    def report(self, name, currents=None):
        """render_acr_fig() for a case and a drive; solved once, read by several checks."""
        key = (name, None if currents is None else tuple(sorted(currents.items())))
        if key not in self.reports:
            d, plan, stack, gap, mat = self.cases[name]
            self.reports[key] = pm.render_acr_fig(Figure(), d, plan, stack, F0, TEMP, core=self.core,
                                                  gap_mm=gap, mat=mat, winding_currents=currents, solver="1d")
        return self.reports[key]

    @staticmethod
    def milliohm(matrix):
        return np.array(matrix["R_ohm"]) * 1e3


class AuditFigureTests(_Bench):
    """The reporting audit's numbers, on the rule it measured and on the present one."""

    def test_forward_example_at_one_and_minus_two_and_a_half_amperes(self):
        # acceptance check 01: 29.4288 mW, the quadratic form and the regional sum agreeing
        drive = {"P1": 1.0, "S1": -2.5}
        for rule in ("core", "face"):
            with self.subTest(rule=rule):
                matrix = self.matrix("forward", mmf_return=rule)
                loss = pm.matrix_copper_loss(matrix, drive)
                self.assertAlmostEqual(loss["P_W"] * 1e3, 29.4288, places=4)
                regions = sum(w["P_W"] for w in loss["windings"].values())
                self.assertAlmostEqual(loss["P_W"], regions, delta=1e-15)
                walked = self.layers("forward", drive, mmf_return=rule)["windings"]
                for name, watts in (("P1", 12.9721), ("S1", 16.4566)):
                    self.assertAlmostEqual(loss["windings"][name]["P_W"] * 1e3, watts, places=4)
                    self.assertAlmostEqual(loss["windings"][name]["P_W"], walked[name]["P_cu_W"],
                                           delta=1e-15)
                    self.assertAlmostEqual(loss["windings"][name]["R_eff_ohm"], walked[name]["R_ac"],
                                           delta=1e-15)
        self.assertEqual(loss["net_At"], 0.0)
        self.assertEqual(loss["windings"]["S1"]["I_A"], -2.5)
        # the audit's reconciliation on the rule it used: 19.0049 + 23.2368 - 12.8129 = 29.4288 mW
        self.assertEqual([who for who, _ in loss["terms"]], [("P1",), ("S1",), ("P1", "S1")])
        for (_who, watts), printed in zip(loss["terms"], (19.0049, 23.2368, -12.8129)):
            self.assertAlmostEqual(watts * 1e3, printed, places=4)
        self.assertAlmostEqual(sum(watts for _, watts in loss["terms"]), loss["P_W"], delta=1e-15)

    def test_top_face_rule_returns_the_matrices_the_audit_printed(self):
        printed = {"forward": [[19.004871, 2.562575], [2.562575, 3.717886]],
                   "three": [[17.346447, 3.081439, 1.832207], [3.081439, 6.510740, 0.791180],
                             [1.832207, 0.791180, 3.127594]]}
        for name, expected in printed.items():
            with self.subTest(design=name):
                # the audit's fixtures carry no material: the top-face rule does not use one
                np.testing.assert_allclose(self.milliohm(self.matrix(name, mmf_return="face")),
                                           expected, atol=5.1e-7)
                d, plan, stack, *_ = self.cases[name]
                same = pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, core=self.core,
                                           R_turn_dc=self.r_turn[name], mmf_return="face")
                self.assertEqual(same["R_ohm"], self.matrix(name, mmf_return="face")["R_ohm"])

    def test_matrix_on_the_core_return(self):
        # v7.10.0 figures; the balanced totals below are the audit's, unchanged
        np.testing.assert_allclose(self.milliohm(self.matrix("forward")),
                                   [[13.210536, 0.159485], [0.159485, 2.722508]], atol=5.1e-7)
        np.testing.assert_allclose(self.milliohm(self.matrix("three")),
                                   [[11.566021, 0.131572, 0.421719], [0.131572, 5.005979, 0.056109],
                                    [0.421719, 0.056109, 3.162213]], atol=5.1e-7)
        np.testing.assert_allclose(self.milliohm(self.matrix("inductor")), [[4.212819]], atol=5.1e-7)
        np.testing.assert_allclose(self.milliohm(self.matrix("inductor", mmf_return="face")),
                                   [[5.421798]], atol=5.1e-7)
        for drive, total in (((1, -1, -1), 18.7398), ((1, -1.5, -.5), 22.8878)):
            for rule in ("core", "face"):
                loss = pm.matrix_copper_loss(self.matrix("three", mmf_return=rule),
                                             dict(zip(("P1", "S1", "S2"), map(float, drive))))
                self.assertAlmostEqual(loss["P_W"] * 1e3, total, places=4)
                self.assertEqual(loss["net_At"], 0.0)

    def test_open_winding_heats_without_an_effective_resistance(self):
        # acceptance check 03: 4:2:2 at [+1, 0, -2] A leaves 0.6663 mW in open S1
        drive = {"P1": 1.0, "S1": 0.0, "S2": -2.0}
        for rule in ("core", "face"):
            loss = pm.matrix_copper_loss(self.matrix("three", mmf_return=rule), drive)
            s1 = loss["windings"]["S1"]
            self.assertAlmostEqual(s1["P_W"] * 1e3, 0.6663, places=4)
            self.assertIsNone(s1["R_eff_ohm"])
            self.assertIsNone(s1["Fr_eff"])
            walked = self.layers("three", drive, mmf_return=rule)["windings"]["S1"]
            self.assertAlmostEqual(s1["P_W"], walked["P_cu_W"], delta=1e-15)
            self.assertIsNone(walked["R_ac"])
        # the audit's primary driven alone on the top-face rule: 17.3464 mW,
        # 1.4991 mW of it in S1 and 3.9975 mW in S2
        alone = pm.matrix_copper_loss(self.matrix("three", mmf_return="face"),
                                      {"P1": 1.0, "S1": 0.0, "S2": 0.0})
        self.assertAlmostEqual(alone["P_W"] * 1e3, 17.3464, places=4)
        self.assertAlmostEqual(alone["windings"]["S1"]["P_W"] * 1e3, 1.4991, places=4)
        self.assertAlmostEqual(alone["windings"]["S2"]["P_W"] * 1e3, 3.9975, places=4)
        self.assertEqual(alone["net_At"], 4.0)

    def test_matrix_does_not_depend_on_the_drive(self):
        base = self.report("three")
        for drive in ({"P1": 1.0, "S1": 0.0, "S2": -2.0}, {"P1": 0.0, "S1": 3.0, "S2": 0.0},
                      {"P1": 2.0, "S1": -1.0, "S2": 7.5}):
            other = self.report("three", drive)
            self.assertEqual(other["matrix"]["R_ohm"], base["matrix"]["R_ohm"])
            self.assertEqual(other["matrix"]["regions_ohm"], base["matrix"]["regions_ohm"])
            self.assertNotEqual(other["drive"]["P_W"], base["drive"]["P_W"])


class MatrixPropertyTests(_Bench):
    def test_symmetric_and_positive_semidefinite_at_every_size(self):
        # acceptance check 02: 1 x 1, 2 x 2, 3 x 3 and 4 x 4
        sizes = set()
        for name in self.cases:
            for rule in ("core", "face"):
                for f_hz in (20e3, F0, 5e6):
                    with self.subTest(design=name, rule=rule, f=f_hz):
                        matrix = self.matrix(name, mmf_return=rule, f_hz=f_hz)
                        R = np.array(matrix["R_ohm"])
                        sizes.add(R.shape)
                        self.assertEqual(R.shape, (len(matrix["names"]),) * 2)
                        self.assertTrue(np.array_equal(R, R.T))
                        self.assertGreater(np.linalg.eigvalsh(R).min(), 0.0)
                        total = np.zeros_like(R)
                        for region in matrix["regions_ohm"].values():
                            region = np.array(region)
                            self.assertTrue(np.array_equal(region, region.T))
                            self.assertGreater(np.linalg.eigvalsh(region).min(), -1e-12 * R.max())
                            total += region
                        np.testing.assert_allclose(total, R, rtol=0, atol=1e-18)
        self.assertEqual(sizes, {(1, 1), (2, 2), (3, 3), (4, 4)})

    def test_quadratic_form_is_the_layer_walk_for_any_drive(self):
        rng = np.random.default_rng(7100)
        for name, (_d, plan, *_rest) in self.cases.items():
            names = [w.name for w in plan.windings]
            for rule in ("core", "face"):
                matrix = self.matrix(name, mmf_return=rule)
                for _ in range(6):
                    drive = dict(zip(names, rng.uniform(-3, 3, len(names)).round(3).tolist()))
                    if len(names) > 1 and rng.random() < .5:
                        drive[names[rng.integers(len(names))]] = 0.0      # one winding open
                    if not any(drive.values()):
                        continue
                    with self.subTest(design=name, rule=rule, drive=drive):
                        loss = pm.matrix_copper_loss(matrix, drive)
                        walked = self.layers(name, drive, mmf_return=rule)["windings"]
                        for winding in names:
                            self.assertAlmostEqual(loss["windings"][winding]["P_W"],
                                                   walked[winding]["P_cu_W"], delta=1e-14)
                        self.assertAlmostEqual(loss["P_W"], sum(w["P_cu_W"] for w in walked.values()),
                                               delta=1e-14)

    def test_port_flip(self):
        # reversing every current changes nothing; reversing one port changes
        # the sign of its mutual terms and nothing else
        for name, (_d, plan, *_rest) in self.cases.items():
            names = [w.name for w in plan.windings]
            matrix = self.matrix(name)
            R = np.array(matrix["R_ohm"])
            drive = dict(zip(names, (1.0, -0.7, 0.4, -1.3)))
            walked = sum(w["P_cu_W"] for w in self.layers(name, drive)["windings"].values())
            reversed_ = {k: -v for k, v in drive.items()}
            self.assertAlmostEqual(
                sum(w["P_cu_W"] for w in self.layers(name, reversed_)["windings"].values()),
                walked, delta=1e-16)
            for flipped in names[1:]:
                with self.subTest(design=name, port=flipped):
                    D = np.diag([-1.0 if n == flipped else 1.0 for n in names])
                    I = np.array([drive[n] for n in names])
                    one = dict(drive, **{flipped: -drive[flipped]})
                    direct = sum(w["P_cu_W"] for w in self.layers(name, one)["windings"].values())
                    self.assertAlmostEqual(direct, I @ (D @ R @ D) @ I, delta=1e-14)
                    self.assertNotAlmostEqual(direct, walked, delta=1e-9)

    def test_balanced_drives_do_not_depend_on_the_return_rule(self):
        for name, drives in (("forward", [(1, -2.5), (-3, 7.5)]),
                             ("three", [(1, -1, -1), (1, -1.5, -.5), (1, 0, -2), (0, 1, -1)]),
                             ("four", [(1, 1, -1, -1), (1, 0, -1, 0), (.5, 1.5, -2, 0)])):
            core, face = self.matrix(name), self.matrix(name, mmf_return="face")
            self.assertFalse(np.allclose(core["R_ohm"], face["R_ohm"], rtol=1e-3))
            names = core["names"]
            for drive in drives:
                with self.subTest(design=name, drive=drive):
                    currents = dict(zip(names, map(float, drive)))
                    a, b = pm.matrix_copper_loss(core, currents), pm.matrix_copper_loss(face, currents)
                    self.assertEqual(a["net_At"], 0.0)
                    self.assertAlmostEqual(a["P_W"], b["P_W"], delta=1e-15)
                    for winding in names:
                        self.assertAlmostEqual(a["windings"][winding]["P_W"],
                                               b["windings"][winding]["P_W"], delta=1e-15)
            lone = dict.fromkeys(names, 0.0)
            lone[names[0]] = 1.0                     # a net MMF: the rule decides
            self.assertNotAlmostEqual(pm.matrix_copper_loss(core, lone)["P_W"],
                                      pm.matrix_copper_loss(face, lone)["P_W"], delta=1e-6)

    def test_turning_the_board_over_keeps_the_matrix(self):
        # twin core halves and a centered board: the same part upside down.
        # Counting from the top face told the two apart (the audit's mirror test).
        for name in ("three", "apart"):
            d, plan, stack, gap, mat = self.cases[name]
            over = pm.Stackup(stack.layer_windings[::-1], layer_turns=stack.layer_turns[::-1], **self.film)
            kw = dict(core=self.core, R_turn_dc=self.r_turn[name], gap_mm=gap, mat=mat, solver="1d")
            with self.subTest(design=name):
                up = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, **kw)
                down = pm.ac_resistance_matrix(d, plan, over, F0, TEMP, **kw)
                np.testing.assert_allclose(down["R_ohm"], up["R_ohm"], rtol=1e-12, atol=1e-18)
                for winding in up["names"]:
                    np.testing.assert_allclose(down["regions_ohm"][winding], up["regions_ohm"][winding],
                                               rtol=1e-12, atol=1e-18)
                up = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, mmf_return="face", **kw)
                down = pm.ac_resistance_matrix(d, plan, over, F0, TEMP, mmf_return="face", **kw)
                self.assertFalse(np.allclose(down["R_ohm"], up["R_ohm"], rtol=1e-3))

    def test_layer_sum_written_out_by_hand(self):
        # 1 T over 1 T on two paralleled sheets, shares given: three layers by hand
        W = pm.Winding
        d = self.cases["three"][0]
        plan = pm.WindingPlan("transformer", [W("P1", "primary", 1), W("S1", "secondary", 1, 2)])
        stack = pm.Stackup(["P1", "S1", "S1"], layer_turns=[1, 1, 1], **self.film)
        r_turn, shares = 1.25e-3, [0.2, 0.55, 0.9]
        matrix = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, core=self.core, R_turn_dc=r_turn,
                                         mmf_return=shares)
        self.assertEqual(matrix["rule"], "shares")
        self.assertIsNone(matrix["mmf_return"])
        self.assertEqual(matrix["model"],
                         "1-D estimate  ·  net MMF returned by the shares given  ·  gap fringing excluded")
        self.assertEqual(matrix["model_parts"]["net_mmf"], "returned by the shares given")
        eta = (d.r_out_win - d.r_in_win) / ((self.core.dout_nom - self.core.din_nom) / 2)
        phi = pm.CU_WEIGHTS_UM["2 oz"] / 1000 / pm.skin_depth_mm(F0, TEMP) * math.sqrt(eta)
        skin = phi / 2 * (math.sinh(phi) + math.sin(phi)) / (math.cosh(phi) - math.cos(phi))
        prox = phi / 2 * (math.sinh(phi) - math.sin(phi)) / (math.cosh(phi) + math.cos(phi))
        self.assertAlmostEqual(matrix["phi"], phi, places=14)
        N = np.array([1.0, 1.0])                         # turns: both sheets of S1 make one
        # (current step, MMF above, MMF below) of each layer in the winding currents
        layers = [((1, 0), (0, 0), (1, 0)), ((0, .5), (1, 0), (1, .5)), ((0, .5), (1, .5), (1, 1))]
        regions = {"P1": np.zeros((2, 2)), "S1": np.zeros((2, 2))}
        for (a, above, below), share, owner in zip(layers, shares, ("P1", "S1", "S1")):
            a = np.array(a, float)
            b = np.array(above, float) + np.array(below, float) - 2 * share * N
            regions[owner] += r_turn * (skin * np.outer(a, a) + prox * np.outer(b, b))
        dc = pm.winding_dcr(d, plan, stack, TEMP, R_turn=r_turn)["windings"]
        regions["P1"][0, 0] += dc["P1"]["R_link_vias"]
        regions["S1"][1, 1] += dc["S1"]["R_link_vias"]
        for winding, expected in regions.items():
            np.testing.assert_allclose(matrix["regions_ohm"][winding], expected, rtol=1e-13, atol=1e-20)
        np.testing.assert_allclose(matrix["R_ohm"], regions["P1"] + regions["S1"], rtol=1e-13)
        self.assertEqual(matrix["R_dc_ohm"], {n: dc[n]["R_total"] for n in ("P1", "S1")})
        for i, winding in enumerate(("P1", "S1")):
            self.assertAlmostEqual(matrix["Fr_alone"][winding],
                                   matrix["R_ohm"][i][i] / dc[winding]["R_total"], places=14)
        # low frequency: no eddy loss, the matrix is the DC resistances on its diagonal
        low = pm.ac_resistance_matrix(d, plan, stack, 1.0, TEMP, core=self.core, R_turn_dc=r_turn,
                                      mmf_return=shares)
        np.testing.assert_allclose(low["R_ohm"], np.diag([dc["P1"]["R_total"], dc["S1"]["R_total"]]),
                                   rtol=1e-9, atol=1e-15)

    def test_phasors_out_of_phase(self):
        # currents in quadrature lose the mutual term; in between it follows the cosine
        matrix = self.matrix("forward")
        R = np.array(matrix["R_ohm"])
        for angle in (0.0, 30.0, 90.0, 180.0):
            second = 2.5 * complex(math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            loss = pm.matrix_copper_loss(matrix, {"P1": 1.0, "S1": second})
            expected = R[0, 0] + R[1, 1] * 2.5 ** 2 + 2 * R[0, 1] * 2.5 * math.cos(math.radians(angle))
            self.assertAlmostEqual(loss["P_W"], expected, delta=1e-15)
            self.assertAlmostEqual(sum(watts for _, watts in loss["terms"]), expected, delta=1e-15)
        self.assertIsInstance(loss["net_At"], float)
        # the layer model of the harmonic sum, which takes phasors, gives the same watts
        d, plan, stack, gap, mat = self.cases["forward"]
        drive = {"P1": 1.0 + 0.5j, "S1": -0.25 + 2.0j}
        shares = matrix["mmf_return"]["above"]
        skin, prox = pm._dowell_coefficients(matrix["phi"])
        sheets = pm._harmonic_layer_loss(plan, stack, drive, shares, self.r_turn["forward"], skin, prox)
        dc = pm.winding_dcr(d, plan, stack, TEMP, R_turn=self.r_turn["forward"])["windings"]
        loss = pm.matrix_copper_loss(matrix, drive)
        # two phasors off the real axis: the pair term is 2 R12 Re(I1* I2)
        pair = 2 * R[0, 1] * (drive["P1"].conjugate() * drive["S1"]).real
        self.assertAlmostEqual(loss["terms"][2][1], pair, delta=1e-18)
        self.assertNotAlmostEqual(pair, 2 * R[0, 1] * (drive["P1"] * drive["S1"]).real, delta=1e-6)
        self.assertAlmostEqual(sum(watts for _, watts in loss["terms"]), loss["P_W"], delta=1e-15)
        self.assertAlmostEqual(loss["net_At"], abs(5 * drive["P1"] + 2 * drive["S1"]), places=12)
        for winding in ("P1", "S1"):
            expected = sheets[winding] + dc[winding]["R_link_vias"] * abs(drive[winding]) ** 2
            self.assertAlmostEqual(loss["windings"][winding]["P_W"], expected, delta=1e-15)
            self.assertIsInstance(loss["windings"][winding]["I_A"], complex)

    def test_one_winding_returns_one_cell(self):
        d, plan, stack, gap, mat = self.cases["inductor"]
        kw = dict(core=self.core, R_turn_dc=self.r_turn["inductor"], gap_mm=gap, mat=mat)
        matrix = pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, solver="1d", **kw)
        self.assertEqual(matrix["names"], ("P1",))
        for current in (1.0, 3.2856):
            walked = pm.ac_resistance(d, plan, stack, F0, TEMP, winding_currents={"P1": current}, **kw)
            self.assertAlmostEqual(matrix["R_ohm"][0][0], walked["windings"]["P1"]["R_ac"], delta=1e-16)
            loss = pm.matrix_copper_loss(matrix, {"P1": current})
            self.assertAlmostEqual(loss["P_W"], walked["windings"]["P1"]["P_cu_W"], delta=1e-15)
            self.assertEqual(loss["net_At"], 3 * current)

    def test_joint_of_the_catalog_and_of_touching_faces(self):
        d, plan, stack, _gap, mat = self.cases["forward"]
        kw = dict(core=self.core, R_turn_dc=self.r_turn["forward"], mat=mat, solver="1d")
        catalog = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, **kw)
        ideal = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, mating="ideal", **kw)
        self.assertGreater(catalog["mmf_return"]["joint_share"], .2)       # the vendor's A_L implies a joint
        self.assertEqual(ideal["mmf_return"]["joint_share"], 0.0)          # faces that touch have none
        self.assertFalse(np.allclose(catalog["R_ohm"], ideal["R_ohm"], rtol=1e-3))
        drive = {"P1": 1.0, "S1": -2.5}
        self.assertAlmostEqual(pm.matrix_copper_loss(catalog, drive)["P_W"],
                               pm.matrix_copper_loss(ideal, drive)["P_W"], delta=1e-15)
        # with a gap ground into the post the chain is the design value either way
        gapped = [pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, gap_mm=.2, mating=m, **kw)["R_ohm"]
                  for m in ("catalog", "ideal")]
        self.assertEqual(gapped[0], gapped[1])
        with self.assertRaises(ValueError):
            pm.mmf_return_above(stack, self.core, 0.0, 0.0, mat, mating="lapped")
        # a plate over an E half: the joint is at the top of the window, so the part has an up side
        plate = pm.core_from_json(self.plate_entry)
        dp = pm.derive(plate, pm.Margins(cu2cu=.6, slot_radius_mm=.5))
        _d, plan, stack, *_ = self.cases["apart"]
        over = pm.Stackup(stack.layer_windings[::-1], layer_turns=stack.layer_turns[::-1], **self.film)
        rt = pm.turn_dcr_fdm(dp, "2 oz", TEMP)
        up, down = (pm.ac_resistance_matrix(dp, plan, s, F0, TEMP, core=plate, R_turn_dc=rt, gap_mm=.2, solver="1d")
                    for s in (stack, over))
        self.assertEqual(up["mmf_return"]["joint_depth_mm"], 0.0)
        self.assertFalse(np.allclose(up["R_ohm"], down["R_ohm"], rtol=1e-3))

    def test_arguments_that_are_refused(self):
        d, plan, stack, *_ = self.cases["forward"]
        kw = dict(core=self.core, R_turn_dc=self.r_turn["forward"])
        for bad in ("top", "CORE", ""):
            with self.assertRaises(ValueError):
                pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, mmf_return=bad, **kw)
        with self.assertRaises(ValueError):
            pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, mmf_return=[.5] * 3, **kw)
        with self.assertRaises(ValueError):
            pm.ac_resistance_matrix(d, plan, stack, 0.0, TEMP, solver="1d", **kw)
        matrix = pm.ac_resistance_matrix(d, plan, stack, F0, TEMP, **kw)
        for bad in ({"P1": 1.0}, {"P1": 1.0, "S1": 1.0, "S2": 1.0}, {"P1": 1.0, "S1": float("nan")},
                    {"P1": float("inf"), "S1": 0.0}):
            with self.assertRaises(ValueError):
                pm.matrix_copper_loss(matrix, bad)
        zero = pm.matrix_copper_loss(matrix, {"P1": 0.0, "S1": 0.0})
        self.assertEqual(zero["P_W"], 0.0)
        self.assertTrue(all(w["R_eff_ohm"] is None for w in zero["windings"].values()))


class DriveTests(_Bench):
    def test_drive_that_a_result_is_for(self):
        plan = self.cases["three"][1]
        base = pm.acr_drive(plan)
        self.assertEqual((base["kind"], base["label"]), ("balanced", "Normalized balanced drive"))
        self.assertEqual(base["currents"], {"P1": 1.0, "S1": -1.0, "S2": -1.0})
        self.assertEqual((base["net_At"], base["open"]), (0.0, []))
        single = pm.acr_drive(self.cases["inductor"][1])
        self.assertEqual((single["kind"], single["label"]), ("reference", "1 A reference excitation"))
        self.assertEqual((single["currents"], single["net_At"]), ({"P1": 1.0}, 3.0))
        entered = pm.acr_drive(plan, {"P1": 1, "S1": 0, "S2": -2})
        self.assertEqual((entered["kind"], entered["label"]), ("entered", "Entered drive"))
        self.assertEqual((entered["net_At"], entered["open"]), (0.0, ["S1"]))
        self.assertEqual(pm.acr_drive(plan, {"P1": 1, "S1": 0, "S2": 0})["net_At"], 4.0)
        for bad in ({"P1": 1.0, "S1": 0.0}, {"P1": 0.0, "S1": 0.0, "S2": 0.0},
                    {"P1": 1.0, "S1": float("nan"), "S2": 0.0}, {"P1": 1j, "S1": 0.0, "S2": 0.0},
                    {"P1": 1.0, "S1": 0.0, "S3": 0.0}):
            with self.assertRaises(ValueError):
                pm.acr_drive(plan, bad)
        # 7 T against 3 T typed to six figures is a balanced drive
        W = pm.Winding
        odd = pm.WindingPlan("transformer", [W("P1", "primary", 7), W("S1", "secondary", 3)])
        self.assertEqual(pm.acr_drive(odd, {"P1": 1.0, "S1": -2.33333})["net_At"], 0.0)
        self.assertAlmostEqual(pm.acr_drive(odd, {"P1": 1.0, "S1": -2.33})["net_At"], 0.01, places=12)

    def test_report_result_for_the_default_and_an_entered_drive(self):
        res = self.report("forward")
        self.assertEqual(res["drive"]["kind"], "balanced")
        self.assertAlmostEqual(res["drive"]["P_W"] * 1e3, 29.4288, places=4)
        self.assertAlmostEqual(res["drive"]["P_W"], res["drive"]["P_matrix_W"], delta=1e-15)
        self.assertEqual(res["net_MMF"], 0.0)
        self.assertEqual(res["matrix"]["rule"], "core")
        self.assertEqual(res["temp_C"], TEMP)
        self.assertEqual(sorted(res["sweep"]["Fr_eff"]), ["P1", "S1"])
        self.assertEqual(len(res["sweep"]["f_hz"]), len(res["sweep"]["Fr_eff"]["P1"]))
        # the default drive is the result of v7.9.1 for the same inputs
        d, plan, stack, gap, mat = self.cases["forward"]
        before = pm.ac_resistance(d, plan, stack, F0, TEMP, core=self.core,
                                  R_turn_dc=self.r_turn["forward"], gap_mm=gap, mat=mat)
        for name in ("P1", "S1"):
            self.assertEqual(res["windings"][name]["R_ac"], before["windings"][name]["R_ac"])
        # a secondary left open: watts, no effective resistance, no curve
        fig = Figure()
        lone = pm.render_acr_fig(fig, d, plan, stack, F0, TEMP, core=self.core, gap_mm=gap, mat=mat,
                                 winding_currents={"P1": 1.0, "S1": 0.0}, solver="1d")
        FigureCanvasAgg(fig).draw()
        self.assertEqual((lone["drive"]["kind"], lone["drive"]["open"]), ("entered", ["S1"]))
        self.assertEqual(lone["net_MMF"], 5.0)
        self.assertIsNone(lone["windings"]["S1"]["R_ac"])
        self.assertGreater(lone["windings"]["S1"]["P_cu_W"], 0.0)
        self.assertIsNone(lone["sweep"]["Fr_eff"]["S1"])
        self.assertAlmostEqual(lone["drive"]["P_W"], lone["matrix"]["R_ohm"][0][0], delta=1e-15)
        self.assertEqual(len(fig.axes[1].lines), 2)            # one curve and the frequency marker
        with self.assertRaises(ValueError):
            pm.render_acr_fig(Figure(), d, plan, stack, F0, TEMP, core=self.core,
                              winding_currents={"P1": 0.0, "S1": 0.0})

    def test_text_report_round_trip(self):
        # acceptance check 04 on the text: the case and its watts come back from what is written
        for name, drive in (("forward", None), ("three", {"P1": 1.0, "S1": 0.0, "S2": -2.0}),
                            ("inductor", None), ("four", {"P1": 1.25, "P2": 0.0, "S1": -.5, "S2": -1.0})):
            with self.subTest(design=name):
                res = self.report(name, drive)
                text = res["report"]
                lines = text.split("\n")
                names = list(res["matrix"]["names"])
                self.assertIn("one sine at 350 kHz, copper at 25 °C", lines[0])
                self.assertIn("Signed RMS current enters IN", lines[0])
                self.assertIn(pm.AC_MATRIX_CONVENTION, lines)
                self.assertIn(pm.AC_MATRIX_DIAGONAL, lines)
                self.assertIn("1-D estimate · net MMF returned through the core · gap fringing excluded.",
                              lines)
                currents, watts = {}, {}
                for line in lines[2:2 + len(names)]:
                    cells = line.split()
                    currents[cells[0]] = float(cells[1])
                    watts[cells[0]] = float(cells[3])
                    self.assertEqual(cells[4] == "—", res["windings"][cells[0]]["R_ac"] is None)
                self.assertEqual(currents, res["drive"]["currents"])
                total = float(lines[2 + len(names)].split()[1])
                start = lines.index(pm.AC_MATRIX_CONVENTION) + 1
                self.assertEqual(lines[start].split(), names)
                R = np.array([[float(x) for x in lines[start + 1 + i].split()[1:]]
                              for i in range(len(names))])
                self.assertEqual(lines[start - 2], "Copper resistance matrix, mΩ, at 350 kHz and 25 °C.")
                I = np.array([currents[n] for n in names])
                self.assertAlmostEqual(I @ R @ I, total, delta=1e-4)          # A and mΩ give mW
                self.assertAlmostEqual(sum(watts.values()), total, delta=2e-4)
                self.assertAlmostEqual(total, res["drive"]["P_W"] * 1e3, delta=5.1e-5)


class ReferenceFileTests(_Bench):
    def export(self, name, base):
        d, plan, stack, gap, mat = self.cases[name]
        path = Path(base) / (name + "_q3d.py")
        pm.export_q3d_script(str(path), d, plan, stack, core=self.core, mat=mat, gap_mm=gap,
                             material_grade="grade", temp_C=TEMP, adaptive_freq_hz=F0)
        return (Path(base) / (name + "_q3d_expected_matrices.txt")).read_text(encoding="utf-8")

    @staticmethod
    def block(text, title, size):
        lines = text.split("\n")
        start = next(i for i, line in enumerate(lines) if line.startswith(title))
        return np.array([[float(x) for x in lines[start + 2 + i].split()[1:]] for i in range(size)])

    def test_q3d_reference_file_uses_the_exported_core_and_2d_copper_matrix(self):
        with tempfile.TemporaryDirectory() as base:
            for name in ("forward", "three"):
                with self.subTest(design=name):
                    d, plan, stack, gap, mat = self.cases[name]
                    text = self.export(name, base)
                    n = len(plan.windings)
                    written = self.block(text, "AC R Matrix @ 350 kHz", n)
                    kw = dict(core=self.core, R_turn_dc=self.r_turn[name], gap_mm=gap, mat=mat)
                    drawn = pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, mating="ideal", **kw)
                    np.testing.assert_allclose(written, np.array(drawn["R_ohm"]) * 1e3, atol=5.1e-5)
                    old = pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, mmf_return="face", **kw)
                    self.assertFalse(np.allclose(written, np.array(old["R_ohm"]) * 1e3, atol=1e-2))
                    self.assertIn("2D", text.upper().replace("2-D", "2D"))
                    c = pm.balance_vector(plan)
                    balanced = float(c @ np.array(drawn["R_ohm"]) @ c) * 1e3
                    self.assertIn("c'Rc = %.4f mohm. Sum of regional copper losses at "
                                  "1 A RMS reference = %.4f mW." % (balanced, balanced), text)
                    # Decompose the actual printed matrix; allow its 4-decimal rounding.
                    dec = pm.decompose_q3d_acr(written, d, plan, stack, F0, TEMP, core=self.core,
                                               mat=mat, gap_mm=gap, solver="2d")
                    self.assertLess(np.abs(dec["residual_mohm"]).max(), 1e-4)
                    np.testing.assert_allclose(dec["copper_model_mohm"], written, atol=5.1e-5)
                    # Per-winding heating apportions the same balanced total.
                    currents = dict(zip(drawn["names"], c))
                    applied = pm.matrix_copper_loss(drawn, currents)
                    self.assertAlmostEqual(1e3 * sum(w["P_W"] for w in applied["windings"].values()),
                                           balanced, places=8)
            # Omitting the ferrite also removes it from the field reference.
            d, plan, stack, gap, mat = self.cases["three"]
            path = Path(base) / "bare_q3d.py"
            pm.export_q3d_script(str(path), d, plan, stack, core=self.core, mat=mat, gap_mm=gap,
                                 material_grade="grade", temp_C=TEMP, adaptive_freq_hz=F0,
                                 include_core=False)
            bare = (Path(base) / "bare_q3d_expected_matrices.txt").read_text(encoding="utf-8")
            self.assertIn("air core", bare)
            air = pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, core=self.core, gap_mm=gap,
                                      mat=dict(mu_i=1, A_L_model="mu_i_chain"), solver="2d")
            np.testing.assert_allclose(self.block(bare, "AC R Matrix @ 350 kHz", 3),
                                       np.asarray(air["R_ohm"]) * 1e3, atol=5.1e-5)
            with_core = self.export("three", base)
            self.assertFalse(np.allclose(self.block(bare, "AC R Matrix @ 350 kHz", 3),
                                         self.block(with_core, "AC R Matrix @ 350 kHz", 3),
                                         rtol=1e-3))

    def test_decomposition_preserves_the_legacy_1d_reference(self):
        # the ungapped forward example, where the drawn model and the catalog joint differ,
        # and the gapped three-winding one
        for name in ("forward", "three"):
            with self.subTest(design=name):
                d, plan, stack, gap, mat = self.cases[name]
                where = dict(gap_mm=gap, mat=mat)
                kw = dict(core=self.core, R_turn_dc=self.r_turn[name], **where)
                copper = np.array(pm.ac_open_r_matrix(d, plan, stack, F0, TEMP, mating="ideal", solver="1d",
                                                      **kw)["R_ohm"]) * 1e3
                N = np.array([float(w.turns) for w in plan.windings])
                measured = copper + 0.75 * np.outer(N, N)
                out = pm.decompose_q3d_acr(measured.tolist(), d, plan, stack, F0, TEMP, core=self.core,
                                           **where)
                self.assertAlmostEqual(out["alpha_mohm_per_turn2"], 0.75, places=9)
                self.assertLess(np.abs(out["residual_mohm"]).max(), 1e-9)
                np.testing.assert_allclose(out["copper_1d_mohm"], copper, rtol=1e-12)
                face = pm.decompose_q3d_acr(measured.tolist(), d, plan, stack, F0, TEMP, core=self.core,
                                            mmf_return="face", **where)
                self.assertGreater(np.abs(face["residual_mohm"]).max(), 1e-2)
                # what a balanced drive loses is the same on either rule, measured and modelled
                self.assertAlmostEqual(face["balanced_1d_mohm"], out["balanced_1d_mohm"], places=10)
                self.assertAlmostEqual(out["balanced_measured_mohm"], out["balanced_1d_mohm"], places=10)


class ChartTests(_Bench):
    def test_both_views_draw_and_quote_the_result(self):
        for name, drive in (("forward", None), ("forward", {"P1": 1.0, "S1": 0.0}),
                            ("three", {"P1": 1.0, "S1": 0.0, "S2": -2.0}), ("inductor", None),
                            ("four", None), ("four", {"P1": 1.25, "P2": 0.0, "S1": -.5, "S2": -1.0})):
            d, plan, stack, *_ = self.cases[name]
            res = self.report(name, drive)
            colors = pm.winding_colors(plan)
            sweep = (res["sweep"]["f_hz"], res["sweep"]["Fr_eff"])
            names = [w.name for w in plan.windings]
            with self.subTest(design=name, drive=drive):
                shown = {}
                for view in ("losses", "matrix"):
                    fig = Figure(figsize=(10.9, 3.9))
                    vis.figure_acr(fig, res, sweep, plan, stack, colors, view=view)
                    FigureCanvasAgg(fig).draw()
                    shown[view] = [t.get_text() for t in fig.texts] + [t.get_text() for ax in fig.axes
                                                                      for t in ax.texts]
                losses, grid = shown["losses"], shown["matrix"]
                self.assertIn(res["drive"]["label"].upper(), losses)
                self.assertIn("Total copper loss  %.4f mW" % (res["drive"]["P_W"] * 1e3), losses)
                for winding in names:
                    w = res["windings"][winding]
                    self.assertIn("%.4f" % (w["P_cu_W"] * 1e3), losses)
                    self.assertIn("—" if w["R_ac"] is None else "%.4f" % (w["R_ac"] * 1e3), losses)
                # the layer strip of the familiar chart is still there
                headings = [t for t in losses if t.startswith("L") and t[1:].isdigit()]
                self.assertEqual(len(headings), len(stack.layer_windings))
                self.assertIn("COPPER RESISTANCE MATRIX", grid)
                self.assertIn(pm.AC_MATRIX_CONVENTION, grid)
                self.assertIn(res["matrix"]["model"], grid)
                self.assertIn("mΩ  ·  350 kHz  ·  25 °C", grid)
                for row in res["matrix"]["R_ohm"]:
                    for value in row:
                        self.assertIn(("%.4f" % (round(value * 1e3, 4) + 0.0)).replace("-", "−"), grid)
                self.assertIn("%.4f" % (res["drive"]["P_matrix_W"] * 1e3), grid)
                self.assertEqual(len([t for t in grid if t.endswith(" pair")]),
                                 len(names) * (len(names) - 1) // 2)
                self.assertNotIn("−0.0000", grid)
                for who, watts in res["drive"]["terms"]:
                    self.assertIn(("%.4f" % (round(watts * 1e3, 4) + 0.0)).replace("-", "−"), grid)

    def test_type_follows_a_redraw_inside_a_resize_event(self):
        # At 150 % display scaling Tk sizes the canvas twice: first in pixels at 100 dpi,
        # then again once the figure has its 150 dpi. Both views redraw themselves for the
        # new size inside the resize event, and the type must end at the scale of the last one.
        from matplotlib.backend_bases import ResizeEvent
        d, plan, stack, *_ = self.cases["forward"]
        res = self.report("forward")
        sweep = (res["sweep"]["f_hz"], res["sweep"]["Fr_eff"])
        for view, heading, points in (("losses", "Total copper loss", 11.5),
                                      ("matrix", "COPPER RESISTANCE MATRIX", 9.5)):
            with self.subTest(view=view):
                fig = Figure(figsize=(10.9, 4.0), dpi=100)
                canvas = FigureCanvasAgg(fig)
                vis.figure_acr(fig, res, sweep, plan, stack, pm.winding_colors(plan), view=view)
                for width, height in ((16.4, 5.9), (10.93, 3.93), (16.4, 5.9), (10.9, 4.0), (11.0, 4.0)):
                    fig.set_size_inches(width, height, forward=False)
                    canvas.callbacks.process("resize_event", ResizeEvent("resize_event", canvas))
                    canvas.draw()
                    scale = min(max(min(width / 10.9, height / 3.8), .70), 1.55)
                    shown = [t.get_fontsize() for t in fig.texts if t.get_text().startswith(heading)]
                    self.assertEqual(len(shown), 1)
                    self.assertAlmostEqual(shown[0], points * scale, delta=points * .06)
                    # rows keep the height of their type: the table text fits its row
                    table = next(ax for ax in fig.axes if not ax.axison and ax.texts
                                 and ax.texts[0].get_text() == "Winding")
                    row_px = table.get_window_extent().height / (table.get_ylim()[0])
                    cell_px = max(t.get_fontsize() for t in table.texts) * fig.dpi / 72
                    self.assertGreater(row_px, 1.15 * cell_px)

    @staticmethod
    def _marks(fig):
        """Every text a reader sees: figure and axes text, the tick labels in view, the axis names."""
        out = list(fig.texts)
        for ax in fig.axes:
            out += list(ax.texts)
            if ax.axison:
                for axis, limits in ((ax.xaxis, ax.get_xlim()), (ax.yaxis, ax.get_ylim())):
                    low, high = min(limits), max(limits)
                    slack = 1e-9 * max(abs(low), abs(high), 1.0)
                    out += [tick.label1 for tick in axis.get_major_ticks()
                            if low - slack <= tick.get_loc() <= high + slack]
                out += [ax.xaxis.label, ax.yaxis.label]
        return [t for t in out if t.get_visible() and t.get_text().strip()]

    def _misplaced(self, fig):
        """Text outside the figure or on other text, and axes outside the figure."""
        renderer = fig.canvas.get_renderer()
        width, height = fig.bbox.width, fig.bbox.height
        boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in self._marks(fig)]
        found = []
        for i, (text, box) in enumerate(boxes):
            if box.x0 < -1 or box.y0 < -1 or box.x1 > width + 1 or box.y1 > height + 1:
                found.append(("outside", text))
            for other, there in boxes[i + 1:]:
                if (min(box.x1, there.x1) - max(box.x0, there.x0) > 1
                        and min(box.y1, there.y1) - max(box.y0, there.y0) > 1):
                    found.append(("on each other", text, other))
        for ax in fig.axes:
            box = ax.get_window_extent(renderer)
            if box.x0 < -1 or box.y0 < -1 or box.x1 > width + 1 or box.y1 > height + 1:
                found.append(("axes outside",))
        return found

    def _drawn(self, name, drive, view, width, height, dpi=100):
        d, plan, stack, *_ = self.cases[name]
        res = self.report(name, drive)
        fig = Figure(figsize=(width, height), dpi=dpi)
        canvas = FigureCanvasAgg(fig)
        vis.figure_acr(fig, res, (res["sweep"]["f_hz"], res["sweep"]["Fr_eff"]), plan, stack,
                       pm.winding_colors(plan), view=view)
        canvas.draw()
        shown = [t.get_text() for t in fig.texts] + [t.get_text() for ax in fig.axes for t in ax.texts]
        return fig, res, shown

    def test_no_text_leaves_the_figure_or_meets_other_text(self):
        # the window as it opens, on a laptop, squeezed, at its smallest at 100 % and at 150 %,
        # and maximised on a large display
        sizes = ((10.92, 3.91, 100), (10.92, 2.84, 100), (7.32, 2.35, 100), (7.32, 0.96, 100),
                 (4.82, 2.9, 100), (4.82, 1.3, 100), (3.2, 1.9, 150), (4.88, 1.23, 150),
                 (18.7, 6.4, 100))
        for name, drive in (("forward", {"P1": 1.0, "S1": 0.0}), ("inductor", None),
                            ("four", {"P1": 1.25, "P2": 0.0, "S1": -.5, "S2": -1.0})):
            for view in ("losses", "matrix"):
                for width, height, dpi in sizes:
                    with self.subTest(design=name, view=view, size=(width, height, dpi)):
                        fig, _res, shown = self._drawn(name, drive, view, width, height, dpi)
                        self.assertEqual(self._misplaced(fig), [])
                        self.assertFalse([t for t in shown if t.startswith("Make the window larger")])
                        for ax in fig.axes:                     # rows keep the height of their type
                            if not ax.axison and ax.texts and ax.texts[0].get_text() in ("Winding", "Term"):
                                row = ax.get_window_extent().height / ax.get_ylim()[0]
                                self.assertGreater(row, 1.15 * max(t.get_fontsize() for t in ax.texts)
                                                   * dpi / 72)

    def test_less_room_keeps_the_table_and_the_limits(self):
        odd = {"P1": 1.25, "P2": 0.0, "S1": -.5, "S2": -1.0}
        # R matrix, four windings in a 760 x 560 window at 100 %: 96 pixels of figure
        fig, res, shown = self._drawn("four", odd, "matrix", 7.32, 0.96)
        self.assertIn(res["matrix"]["model"], shown)
        self.assertIn("mΩ  ·  350 kHz  ·  25 °C", shown)
        for row in res["matrix"]["R_ohm"]:
            for value in row:
                self.assertIn(("%.4f" % (round(value * 1e3, 4) + 0.0)).replace("-", "−"), shown)
        self.assertIn("Total", shown)
        self.assertIn("%.4f" % (res["drive"]["P_matrix_W"] * 1e3), shown)
        self.assertNotIn("P1 diagonal", shown)                 # the terms go, the total stays
        self.assertNotIn(pm.AC_MATRIX_CONVENTION, shown)
        self.assertEqual(self._misplaced(fig), [])
        # with a little more height the convention is back, then the terms
        fig, res, shown = self._drawn("four", odd, "matrix", 7.32, 1.23)
        self.assertIn(pm.AC_MATRIX_CONVENTION, shown)
        self.assertNotIn("P1 diagonal", shown)
        self.assertIn("Term by term in the Results tab.", shown)
        fig, res, shown = self._drawn("four", odd, "matrix", 7.32, 2.35)
        self.assertEqual(len([t for t in shown if t.endswith(" pair")]), 6)
        self.assertIn(pm.AC_MATRIX_DIAGONAL, shown)
        # the formula waits until the rows of the terms are at ease
        self.assertFalse([t for t in shown if t.startswith("Copper loss of any drive")])
        # the drive stands over its terms, on two lines where one has no room
        drive = "P1 +1.25 A  ·  P2 0 A  ·  S1 −0.5 A  ·  S2 −1 A"
        shown = self._drawn("four", odd, "matrix", 10.92, 3.91)[2]
        self.assertIn(drive, shown)
        self.assertTrue([t for t in shown if t.startswith("Copper loss of any drive")])
        fig, res, shown = self._drawn("four", odd, "matrix", 4.82, 2.9)
        lines = [t for t in shown if t.startswith(("P1 +1.25 A", "S1 −0.5 A"))]
        self.assertEqual((len(lines), "  ·  ".join(lines)), (2, drive))
        self.assertEqual(self._misplaced(fig), [])

        # Winding losses: the layer strip goes first, then the charts, never a row of the table
        open_ = {"P1": 1.0, "S1": 0.0}
        fig, res, shown = self._drawn("forward", open_, "losses", 7.28, 1.61)
        self.assertIn("layer", shown)
        fig, res, shown = self._drawn("forward", open_, "losses", 7.28, 1.40)
        self.assertNotIn("layer", shown)
        charts = [ax for ax in fig.axes if ax.axison]
        self.assertEqual(len(charts), 2)
        self.assertEqual([t.get_text() for t in charts[0].get_xticklabels()],
                         ["L%d" % (i + 1) for i in range(10)])       # the layers, named on the axis
        fig, res, shown = self._drawn("forward", open_, "losses", 7.28, 1.23)
        self.assertEqual([ax for ax in fig.axes if ax.axison], [])
        self.assertIn("Make the window taller for the MMF and frequency charts.", shown)
        for name in ("P1", "S1"):
            self.assertIn("%.4f" % (res["windings"][name]["P_cu_W"] * 1e3), shown)
        self.assertIn("Total copper loss  %.4f mW" % (res["drive"]["P_W"] * 1e3), shown)

    def test_a_figure_with_no_room_says_so(self):
        # 560 x 460 at 150 % leaves the figure 40 pixels: no part of a table is drawn
        for view, what in (("losses", "the winding losses"), ("matrix", "the R matrix")):
            with self.subTest(view=view):
                fig, _res, shown = self._drawn("four", None, view, 3.55, 0.27, 150)
                self.assertEqual(shown, ["Make the window larger to show %s." % what])
                self.assertEqual(fig.axes, [])
                self.assertEqual(self._misplaced(fig), [])
                # a canvas of a few pixels, as a window gives while it opens: nothing, and no error
                fig, _res, shown = self._drawn("four", None, view, 0.03, 0.02)
                self.assertEqual((shown, fig.axes), ([], []))

    def test_smallest_window_draws_the_same_at_any_display_scaling(self):
        # 480 x 300 pixels of figure, at 100 % and at 150 %
        for view in ("losses", "matrix"):
            with self.subTest(view=view):
                seen = []
                for dpi in (100, 150):
                    fig, _res, shown = self._drawn("forward", None, view, 480 / dpi, 300 / dpi, dpi)
                    pixels = {t.get_text(): t.get_fontsize() * dpi / 72 for t in fig.texts}
                    seen.append((sorted(shown), pixels))
                    self.assertEqual(self._misplaced(fig), [])
                self.assertEqual(seen[0][0], seen[1][0])
                for text, size in seen[0][1].items():
                    self.assertAlmostEqual(seen[1][1][text], size, delta=.02 * size)
                    self.assertGreater(size, 6.0)                      # type one can read

    def test_table_asks_for_the_width_its_cells_take(self):
        columns = ("Winding", "I (A)", "R dc (mΩ)", "Cu loss (mW)", "R eff (mΩ)", "R eff / R dc")
        rows = [("P1", "+1.000", "12345.9116", "12345.9721", "12345.9721", "1.0047")]
        need = vis._table_wide_in(columns, rows, 0.93)
        for part, clean in ((1.0, True), (0.7, False)):
            fig = Figure(figsize=(need * part, 1.0), dpi=100)
            canvas = FigureCanvasAgg(fig)
            vis._prep(fig, vis.LIGHT)
            vis._table(fig, [0.035, 0.1, 0.93, 0.8], columns, rows, vis.LIGHT)
            vis._responsive(fig, scale=1.0)
            canvas.draw()
            self.assertEqual(self._misplaced(fig) == [], clean, part)

    def test_type_is_walked_down_until_the_lines_fit(self):
        # Text set on whole pixels does not narrow in step with its scale: over a range of
        # scales a line keeps its width in pixels. Here it is 500.5 pixels wide until the
        # type is below 0.55, in a figure of 500.
        fig = Figure(figsize=(5.0, 3.0), dpi=100)

        def need(scale):
            return 5.005 / scale if scale > 0.55 else 8.0

        scale = vis._fit_scale(fig, 1.0, need)
        self.assertLessEqual(need(scale) * scale, 5.0)
        self.assertGreater(scale, 0.5)
        self.assertEqual(vis._fit_scale(fig, 1.0, lambda scale: 20.0), 0.5)      # the floor, at 100 dpi
        self.assertEqual(vis._fit_scale(fig, 1.0, lambda scale: 3.0), 0.7)       # nothing to take down
        # no width a window can have leaves the message alone (about 480 pixels is the least)
        for name, drive in (("forward", {"P1": 1.0, "S1": 0.0}), ("inductor", None)):
            d, plan, stack, *_ = self.cases[name]
            res = self.report(name, drive)
            sweep, colors = (res["sweep"]["f_hz"], res["sweep"]["Fr_eff"]), pm.winding_colors(plan)
            for view in ("losses", "matrix"):
                for dpi in (100, 150):
                    for pixels in range(480, 660, 20):
                        fig = Figure(figsize=(pixels / dpi, 300 / dpi), dpi=dpi)
                        FigureCanvasAgg(fig)
                        vis.figure_acr(fig, res, sweep, plan, stack, colors, view=view)
                        self.assertFalse([t for t in fig.texts
                                          if t.get_text().startswith("Make the window larger")],
                                         (name, view, dpi, pixels))

    def test_text_is_measured_as_it_is_drawn(self):
        # At the size in use: glyphs sit on whole pixels, so small type is not a reduced copy
        # of large type (matplotlib 3.11 draws 5 pt text up to a fifth wider than its outlines).
        lines = ((pm.AC_MATRIX_CONVENTION, 10, "normal"), ("MMF THROUGH THE STACK", 9.5, "bold"),
                 ("1-D estimate  ·  net MMF returned through the core", 10, "bold"),
                 ("Cu loss (mW)", 9.5, "bold"), ("−0.7974", 10.5, "normal"),
                 ("P = Σ R(i,j) · I(i) · I(j)", 10, "normal"))
        for dpi in (100, 150):
            fig = Figure(figsize=(12, 2), dpi=dpi)
            renderer = FigureCanvasAgg(fig).get_renderer()
            for scale in (1.0, 0.62, 0.5, 0.36):
                for text, size, weight in lines:
                    drawn = fig.text(0.01, 0.5, text, fontsize=size * scale, fontweight=weight
                                     ).get_window_extent(renderer).width / dpi
                    self.assertAlmostEqual(vis._text_in(text, size, weight, scale, dpi) * scale, drawn,
                                           delta=.004 * drawn, msg=(text, scale, dpi))

    def test_result_without_a_drive_draws_the_charts_alone(self):
        # ac_resistance() as it is: the figure of v7.9.1, on the axes it has always had
        d, plan, stack, gap, mat = self.cases["forward"]
        res = pm.ac_resistance(d, plan, stack, F0, TEMP, core=self.core, gap_mm=gap, mat=mat)
        curves = {w.name: [1.0, 1.1, 1.5] for w in plan.windings}
        fig = Figure(figsize=(10.9, 3.9))
        vis.figure_acr(fig, res, ([1e4, 1e5, 1e6], curves), plan, stack, pm.winding_colors(plan))
        FigureCanvasAgg(fig).draw()
        self.assertEqual([[round(v, 3) for v in ax.get_position().bounds] for ax in fig.axes],
                         [[.085, .43, .50, .41], [.085, .05, .50, .33], [.70, .17, .25, .64]])
        shown = [t.get_text() for t in fig.texts]
        self.assertIn("peak 1.00 A·turn per ampere of primary current", shown)
        self.assertEqual(fig.axes[0].get_ylabel(), "MMF  (× primary current)")
        self.assertFalse([t for t in shown if t.startswith("Total copper loss")])
        self.assertEqual(self._misplaced(fig), [])

    def test_negative_cell_keeps_its_sign(self):
        # the four-winding stack without its gap: some fields subtract, and R(i,j) < 0
        d, plan, stack, _gap, mat = self.cases["four"]
        res = pm.render_acr_fig(Figure(), d, plan, stack, F0, TEMP, core=self.core, gap_mm=0.0, mat=mat,
                                solver="1d")
        R = np.array(res["matrix"]["R_ohm"]) * 1e3
        self.assertLess(R.min(), -0.01)
        self.assertGreater(np.linalg.eigvalsh(R).min(), 0.0)
        fig = Figure(figsize=(10.9, 3.9))
        vis.figure_acr(fig, res, (res["sweep"]["f_hz"], res["sweep"]["Fr_eff"]), plan, stack,
                       pm.winding_colors(plan), view="matrix")
        FigureCanvasAgg(fig).draw()
        cells = [t.get_text() for ax in fig.axes for t in ax.texts]
        self.assertIn(("%.4f" % R.min()).replace("-", "−"), cells)
        self.assertNotIn("%.4f" % -R.min(), cells)
        negative = [watts for _who, watts in res["drive"]["terms"] if watts < 0]
        self.assertTrue(negative)
        self.assertIn(("%.4f" % (min(negative) * 1e3)).replace("-", "−"), cells)
        self.assertIn("%.6f" % R.min(), res["report"])
        try:
            import planar_magnetics_dialogs as dialogs
        except ImportError:                                  # no tkinter on this machine
            return
        tables = {title: rows for title, _columns, rows in dialogs._report_data("acr", res)[1]}
        shown = np.array([[float(x) for x in row[1:]] for row in tables["Copper resistance matrix (mΩ)"]])
        np.testing.assert_allclose(shown, R, atol=5.1e-7)
        terms = dict(tables["This drive from the matrix"])
        self.assertAlmostEqual(sum(float(v) for k, v in terms.items() if k != "Total"),
                               float(terms["Total"]), delta=6e-4)

    def test_tiles_follow_the_view(self):
        d, plan, stack, *_ = self.cases["three"]
        colors = pm.winding_colors(plan)
        res = self.report("three", {"P1": 1.0, "S1": 0.0, "S2": -2.0})
        summary = vis.summarize_acr(res, plan, colors, stack.cu_weight)
        self.assertIs(summary["tiles"], summary["views"]["losses"])
        losses = {t["label"]: t for t in summary["views"]["losses"]}
        grid = {t["label"]: t for t in summary["views"]["matrix"]}
        self.assertEqual(losses["Copper loss, this drive"]["value"], vis.eng(res["drive"]["P_W"], "W", 4))
        self.assertIn("net 0 A·turn", losses["Copper loss, this drive"]["sub"])
        # the signed current and the watts stand beside the effective resistance
        self.assertEqual(losses["P1  R_eff / R_dc"]["value"], "%.3f×" % res["windings"]["P1"]["Fr_eff"])
        for part in ("+1 A", vis.eng(res["windings"]["P1"]["P_cu_W"], "W", 4)):
            self.assertIn(part, losses["P1  R_eff / R_dc"]["sub"])
        self.assertIn("−2 A", losses["S2  R_eff / R_dc"]["sub"])
        # a row of four has room for the resistance in milliohms as well
        two = self.report("forward")
        plan2, stack2 = self.cases["forward"][1:3]
        tiles2 = {t["label"]: t for t in vis.summarize_acr(two, plan2, pm.winding_colors(plan2),
                                                           stack2.cu_weight)["views"]["losses"]}
        self.assertEqual(len(tiles2), 4)
        for name, current in (("P1", "+1 A"), ("S1", "−2.5 A")):
            for part in (current, vis.eng(two["windings"][name]["R_ac"], "Ω", 4),
                         vis.eng(two["windings"][name]["P_cu_W"], "W", 4)):
                self.assertIn(part, tiles2["%s  R_eff / R_dc" % name]["sub"])
        self.assertIn("balanced drive", tiles2["Copper loss, this drive"]["sub"])
        self.assertEqual(losses["S1  open"]["value"], vis.eng(res["windings"]["S1"]["P_cu_W"], "W"))
        self.assertNotIn("S1  R_eff / R_dc", losses)
        self.assertNotIn("Net MMF returns", losses)               # this drive balances
        # nothing of one drive beside the matrix
        self.assertEqual(list(grid), ["Skin depth", "P1 driven alone", "S1 driven alone",
                                      "S2 driven alone", "Net MMF returns"])
        for i, winding in enumerate(("P1", "S1", "S2")):
            self.assertEqual(grid[winding + " driven alone"]["value"],
                             vis.eng(res["matrix"]["R_ohm"][i][i], "Ω", 4))
        self.assertEqual(grid["Net MMF returns"]["tone"], "warn")      # a gap, and every entry has a net MMF
        same = vis.summarize_acr(self.report("three"), plan, colors, stack.cu_weight)
        self.assertEqual(same["views"]["matrix"], summary["views"]["matrix"])
        # a full row drops the skin depth from the drive's tiles, never a winding
        d, plan, stack, *_ = self.cases["four"]
        res = self.report("four", {"P1": 1.25, "P2": 0.0, "S1": -.5, "S2": -1.0})
        tiles = vis.summarize_acr(res, plan, pm.winding_colors(plan), stack.cu_weight)["views"]["losses"]
        self.assertEqual([t["label"] for t in tiles],
                         ["Copper loss, this drive", "P1  R_eff / R_dc", "P2  open", "S1  R_eff / R_dc",
                          "S2  R_eff / R_dc", "Net MMF returns"])
        single = self.cases["inductor"]
        tiles = vis.summarize_acr(self.report("inductor"), single[1], pm.winding_colors(single[1]),
                                  "2 oz")["views"]["losses"]
        self.assertIn("1 A reference", tiles[0]["sub"])
        self.assertIn("net +3 A·turn", tiles[0]["sub"])


class WindowTests(unittest.TestCase):
    """The AC resistance window of the app itself, on the forward example."""

    @classmethod
    def setUpClass(cls):
        try:
            import tkinter as tk
            import planar_magnetics_studio as studio
        except ImportError as exc:                                 # no tkinter on this machine
            raise unittest.SkipTest(f"Tk unavailable: {exc}") from exc
        cls.tk, cls.studio = tk, studio
        example = Path(studio.__file__).resolve().parent / "examples" / "01_forward_ungapped.json"
        quiet = mock.patch.multiple(studio.messagebox, showinfo=mock.DEFAULT, showwarning=mock.DEFAULT,
                                    showerror=mock.DEFAULT)
        chosen = mock.patch.object(studio.filedialog, "askopenfilename", return_value=str(example))
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.app.destroy)
        with quiet as cls.said, chosen:
            cls.app.load_settings_file()
            cls.app.update()
            for step in (cls.app.on_continue, cls.app.on_continue2, cls.app.on_continue3):
                step()
                cls.app.update()
        problems = [call.args for name in ("showwarning", "showerror") for call in cls.said[name].call_args_list]
        if problems:
            raise AssertionError(f"the example did not load cleanly: {problems}")

    def setUp(self):
        self.win = self.app.show_acr()
        self.addCleanup(self.win.destroy)
        self.assertEqual(self.win.entries["solver"].get(), "Coupled foil")
        self.win.entries["solver"].set("1D layers")
        self.app.update()                                         # the first solve runs when idle
        self.assertIsNotNone(self.win._shown, self.win.status.get())

    def solve(self, **entries):
        for key, value in entries.items():
            self.win.entries[key].set("" if value is None else str(value))
        self.win.compute()
        self.app.update()
        return self.win._shown[0]

    def tiles(self):
        return [tile.spec["label"] for tile in self.win.metric_bar.winfo_children()]

    def tables(self):
        """The tab-separated blocks of the copied report, by title."""
        blocks, lines = {}, self.win.report_text.split("\n")
        for i, line in enumerate(lines):
            if i and not lines[i - 1] and "\t" not in line and i + 1 < len(lines) and "\t" in lines[i + 1]:
                rows = []
                for row in lines[i + 1:]:
                    if "\t" not in row:
                        break
                    rows.append(row.split("\t"))
                blocks[line] = rows
        return blocks

    def test_fields_views_and_tiles(self):
        win = self.win
        self.assertEqual([(key, caption, default) for key, caption, default, _ in win.fields if key not in ("solver", "ports", "mesh")],
                         [("f", "Frequency (kHz)", "350"), ("t", "Copper temp (°C)", "25"),
                          ("I P1", "P1 current (A)", None), ("I S1", "S1 current (A)", None)])
        self.assertEqual(win.views, (("losses", "Winding losses"), ("matrix", "R matrix"),
                                     ("stack", "Stackup"), ("regions", "Foil regions"),
                                     ("short", "Short circuit")))
        self.assertIn("disabled", win.view_buttons["regions"].state())
        self.assertIn("disabled", win.view_buttons["stack"].state())  # legacy equal-share model
        self.assertIn("disabled", win.view_buttons["short"].state())
        self.assertEqual(win.view.get(), "losses")
        result = win._shown[0]
        self.assertEqual(result["drive"]["kind"], "balanced")
        self.assertIn("Blank current fields: the balanced set.", win.status.get())
        self.assertEqual(self.tiles(), ["Copper loss, this drive", "P1  R_eff / R_dc", "S1  R_eff / R_dc",
                                        "Skin depth"])
        win.view_buttons["matrix"].invoke()                        # what Space on the focused button does
        self.app.update()
        self.assertEqual(win.view.get(), "matrix")
        self.assertEqual(self.tiles(), ["Skin depth", "P1 driven alone", "S1 driven alone", "Net MMF returns"])
        self.assertIs(win._shown[0], result)                       # a view change redraws, it does not solve
        shown = [t.get_text() for t in win.canvas.figure.texts]
        self.assertIn("COPPER RESISTANCE MATRIX", shown)
        win.view_buttons["losses"].invoke()
        self.app.update()
        self.assertEqual(self.tiles()[0], "Copper loss, this drive")
        self.assertIn("NORMALIZED BALANCED DRIVE", [t.get_text() for t in win.canvas.figure.texts])
        for button in win.view_buttons.values():
            self.assertTrue(str(button.cget("takefocus")) not in ("0", "False"))   # reachable by Tab

    def test_coupled_foil_short_sweep_reuses_port_matrix_and_normalizes_drive(self):
        win = self.win
        self.assertEqual(win.entries["ports"].get(), "P1 → S1")
        win.entries["solver"].set("1D foil network + sweep")
        win.entries["ports"].set("S1 → P1")
        win.entries["I P1"].set("0")
        win.entries["I S1"].set("2")
        win.compute()
        deadline = time.monotonic() + 30
        while win._running:
            self.app.update()
            self.assertLess(time.monotonic(), deadline, win.status.get())
            time.sleep(.01)
        self.assertEqual(win.result["matrix"]["solver"], "layers", win.status.get())
        self.assertEqual(win.result["short_ports"], ("S1", "P1"))
        self.assertEqual(win.result["short"]["currents"]["S1"], 1)
        self.assertEqual(win.result["drive"]["currents"]["S1"], 2)
        self.assertIn("S1 input, P1 shorted, other windings open", win.report_text)
        self.assertIn("Copper loss reconciliation", win.report_text)
        self.assertIn("first winding self-resonance", win.report_text)
        win.view_buttons["short"].invoke()
        axes = win.canvas.figure.axes
        self.assertEqual([a.get_title(loc="left") for a in axes], ["Input resistance (mΩ)", "Input inductance (nH)"])
        freqs, points = zip(*win.result["short_sweep"])
        np.testing.assert_allclose(axes[0].lines[0].get_xdata(), np.array(freqs) / 1e3)
        np.testing.assert_allclose(axes[1].lines[0].get_ydata(), [p["L_H"] * 1e9 for p in points])
        self.assertIn(win.result["f_hz"], freqs)
        self.assertGreater(len(freqs), 20)
        self.solve(solver="1D layers")
        self.assertEqual(win.view.get(), "losses")
        self.assertIn("disabled", win.view_buttons["short"].state())

    def test_copied_report_gives_back_the_case_and_its_watts(self):
        # acceptance check 04
        for entries, label in ((dict(), "Normalized balanced drive"),
                               ({"I P1": 1, "I S1": 0}, "Entered drive"),
                               ({"I P1": 2, "I S1": -5, "f": 500, "t": 60}, "Entered drive")):
            with self.subTest(entries=entries):
                result = self.solve(**entries)
                self.win.copy()
                text = self.win.clipboard_get()
                self.assertEqual(text, self.win.report_text)
                blocks = self.tables()
                losses = next(rows for title, rows in blocks.items() if title.startswith("Winding losses"))
                facts = dict(row for row in blocks["Drive and model"][1:])
                grid = blocks["Copper resistance matrix (mΩ)"]                    # units in the title
                self.assertEqual(facts["Sign of a current"], "signed RMS, positive entering at IN")
                self.assertEqual(losses[0], ["Winding", "I (A)", "R dc (mΩ)", "Cu loss (mW)", "R eff (mΩ)",
                                             "R eff / R dc"])
                self.assertEqual(grid[0], ["Winding", "P1", "S1"])                 # the ordered names
                self.assertEqual(facts["Drive"], label + ", one sine")
                self.assertIn("Winding losses: " + label[0].lower() + label[1:], blocks)
                self.assertEqual(float(facts["Net MMF returned at the joint (%)"]),
                                 round(100 * result["mmf_return"]["joint_share"]))
                self.assertEqual(float(facts["Frequency (kHz)"]), result["f_hz"] / 1e3)
                self.assertEqual(float(facts["Copper temperature (°C)"]), result["temp_C"])
                self.assertEqual((facts["Model"], facts["Model, net MMF"], facts["Model, gap fringing"]),
                                 ("1-D estimate", "returned through the core", "excluded"))
                names = [row[0] for row in grid[1:]]
                R = np.array([[float(x) for x in row[1:]] for row in grid[1:]])
                rows = {row[0]: row for row in losses[1:]}
                I = np.array([float(rows[n][1]) for n in names])
                total = float(rows["Total"][3])
                self.assertAlmostEqual(I @ R @ I, total, delta=1e-4)             # A and mΩ give mW
                self.assertAlmostEqual(total, result["drive"]["P_W"] * 1e3, delta=5.1e-5)
                self.assertEqual(facts["Total copper loss (mW)"], rows["Total"][3])
                self.assertEqual(facts["The same from the matrix, I′RI (mW)"], rows["Total"][3])
                self.assertAlmostEqual(float(facts["Net ampere-turns (A·turn)"]), result["drive"]["net_At"])
                np.testing.assert_allclose(R, np.array(result["matrix"]["R_ohm"]) * 1e3, atol=5.1e-7)
                terms = blocks["This drive from the matrix"]
                self.assertEqual([row[0] for row in terms], ["Term", "P1 diagonal", "S1 diagonal",
                                                             "P1 × S1 pair", "Total"])
                self.assertAlmostEqual(sum(float(row[1]) for row in terms[1:-1]), float(terms[-1][1]),
                                       delta=2e-4)
                self.assertEqual(terms[-1][1], rows["Total"][3])
                for n in names:                                                   # more digits than the chart
                    self.assertRegex(rows[n][3], r"^\d+\.\d{4}$")
                    self.assertEqual(rows[n][4] == "—", result["windings"][n]["R_ac"] is None)
                self.assertIn(result["report"], text)                             # the prose block as well
        self.assertEqual(rows["S1"][1], "-5.000000")

    def test_entered_drive_open_winding_and_inputs_that_are_refused(self):
        result = self.solve(**{"I P1": 1, "I S1": 0})
        self.assertEqual((result["drive"]["kind"], result["drive"]["open"]), ("entered", ["S1"]))
        self.assertIn("S1 open", self.win.status.get())
        self.assertEqual(self.tiles(), ["Copper loss, this drive", "P1  R_eff / R_dc", "S1  open",
                                        "Skin depth", "Net MMF returns"])
        kept = self.win._shown[0]
        for entries, said in (({"I P1": 1, "I S1": None}, "Enter a signed RMS current for every winding"),
                              ({"I P1": 0, "I S1": 0}, "At least one winding needs a current"),
                              ({"I P1": "two", "I S1": 1}, "Enter a finite number for P1 current (A)"),
                              ({"I P1": 1, "I S1": 0, "f": 0}, "Frequency must be positive")):
            with self.subTest(entries=entries):
                self.solve(**entries)
                self.assertIn(said, self.win.status.get())
                self.assertIs(self.win._shown[0], kept)             # the last good result stays up
        back = self.solve(**{"I P1": None, "I S1": None, "f": 350})
        self.assertEqual(back["drive"]["kind"], "balanced")
        self.assertAlmostEqual(back["drive"]["P_W"] * 1e3, 29.4288, places=4)
        self.assertEqual(back["matrix"]["R_ohm"], kept["matrix"]["R_ohm"])
        self.assertIn("P1 current (A)\tblank\n", self.win.report_text)


if __name__ == "__main__":
    unittest.main()
