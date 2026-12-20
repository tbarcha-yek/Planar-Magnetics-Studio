"""Fast regressions for the mesh screen and saved boundary comparison guard."""
from contextlib import redirect_stdout
from dataclasses import replace
import importlib.util
from io import StringIO
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_boundary_2026 import Row
import benchmark_mesh_sensitivity as bench


def fixture(mesh="standard"):
    r = np.array([[.05, .01], [.01, .009]])
    return dict(_winding_design="sample", names=("P1", "S1"), turns={"P1": 5, "S1": 2},
                temp_C=100., f_hz=350e3, terminal_feed="ideal", solver="coupled", mesh=mesh,
                R_ohm=r, R_dc_ohm={"P1": .01, "S1": .001},
                L_field_H=np.array([[100., 40.], [40., 16.1]])*1e-6,
                regions_ohm={"P1": .25*r, "S1": .75*r})


class Controls(unittest.TestCase):
    def test_real_joints_and_temperatures(self):
        self.assertEqual([(d.gap_mm, d.adhesive_um, t) for d, t in bench.cases("sweep")],
                         [(.05, 10., 25.)] +
                         [(g, a, 100.) for g in (0., .05, .30) for a in (0., 1., 10., 25.)] +
                         [(.20, 25., 100.)])
        for name, bond in (("dry", 0.), ("bonded", 10.), ("bonded25", 25.)):
            case, = bench.cases(name)
            self.assertEqual((case[0].gap_mm, case[0].adhesive_um, case[1]), (0., bond, 100.))

    def test_board_preserves_named_passes_even_when_aggregate_improves(self):
        metrics = ["Rac11 (mΩ)", "Rac12 (mΩ)", "Rac22 (mΩ)"]
        metrics += [f"{case} {name} (mW)" for case in ("P1 only", "S1 only", "Balanced")
                    for name in ("P1", "S1", "total")]
        rows = [Row(scope, label, 1., 0.) for scope in ("Boundary", "PCB") for label in metrics]
        rows += [Row("Boundary", f"L{ij} (µH)", 1., 0.) for ij in ("11", "12", "22")]
        for solver, count in (("plated", 23), ("coupled", 15)):
            self.assertEqual(len(bench.board_regressions(rows, solver)), count)
            # Simulate 26 good results and just one newly lost diagonal.
            new = [rows[0]] + [Row(r.scope, r.metric, 1., 1.05) for r in rows[1:]]
            self.assertEqual(bench.board_regressions(new, solver), [("Boundary", "Rac11 (mΩ)")])
        with self.assertRaisesRegex(ValueError, "27 distinct"):
            bench.board_regressions(rows[:-1], "plated")

    def test_strict_exit_and_full_sweep_even_on_review(self):
        with patch.object(bench, "run_case", return_value=False) as run, redirect_stdout(StringIO()):
            self.assertEqual(bench.main(["--case", "sweep", "--strict"]), 1)
            self.assertEqual(run.call_count, 14)
            self.assertEqual(bench.main([]), 0)
        with patch.object(bench, "check_board", return_value=False):
            self.assertEqual(bench.main(["--case", "board", "--strict"]), 1)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class Sensitivity(unittest.TestCase):
    def test_balanced_heat_can_hide_a_large_imbalance(self):
        s = fixture()
        f = fixture("fine")
        n = np.array([5., 2.])
        delta = .005*np.outer(n, n)
        f["R_ohm"] += delta
        f["regions_ohm"]["P1"] += delta
        np.testing.assert_allclose(bench.heat_mw(s, (1, -2.5)), bench.heat_mw(f, (1, -2.5)))
        drift, v = bench.worst_change(s["R_ohm"], f["R_ohm"])
        self.assertAlmostEqual(drift, .005*n @ np.linalg.solve(s["R_ohm"], n))
        self.assertAlmostEqual(drift, (v @ delta @ v) / (v @ s["R_ohm"] @ v))
        with redirect_stdout(StringIO()):
            self.assertFalse(bench.compare(s, f))

    def test_signed_complex_extremum_and_bad_inputs(self):
        a = np.array([[1., .1j], [-.1j, 1.]])
        b = np.eye(2)*.9
        drift, v = bench.worst_change(a, b)
        self.assertAlmostEqual(drift, .9/1.1 - 1)
        self.assertAlmostEqual(np.vdot(v, b@v)/np.vdot(v, a@v)-1, drift)
        for bad in (np.eye(1), np.ones((2, 2)), [[1, 1], [0, 1]], [[1, 0], [0, np.nan]]):
            for pair in ((a, bad), (bad, b)):
                with self.assertRaises(ValueError):
                    bench.worst_change(*pair)

    def test_skew_heat_change_does_not_cancel_in_winding_check(self):
        s, f = fixture(), fixture("fine")
        skew = np.array([[0., .001], [-.001, 0.]])
        f["regions_imag_ohm"] = {"P1": skew, "S1": -skew}
        with redirect_stdout(StringIO()):
            self.assertTrue(bench.compare(s, fixture("fine")))
            self.assertFalse(bench.compare(s, f))
        f["regions_imag_ohm"]["S1"] = skew
        with self.assertRaisesRegex(ValueError, "winding heat"):
            bench.heat_mw(f, (1, 2.5j))
        with self.assertRaisesRegex(ValueError, "terminal_feed"):
            bench.compare(s, dict(f, terminal_feed="maxwell_top"))

    def test_bonded_2d_control(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(bench.main(["--solver", "2d", "--case", "bonded", "--strict"]), 0)

    def test_real_bonds_warn_without_assuming_a_target_resistance(self):
        # Keep the actual ER return and exposed tabs. Two foils make this
        # practical in the normal suite. The CLI exercises the full stack.
        d, _ = next(bench.cases("dry"))
        windings = [replace(w, turns=1, parallel=1) for w in d.plan.windings]
        d = replace(d, geometry=replace(d.geometry, vias_per_site=1),
                    plan=replace(d.plan, windings=windings),
                    stack=replace(d.stack, layer_windings=["P1", "S1"], layer_turns=[1, 1]))
        for bond in (10., 25.):
            with self.subTest(adhesive_um=bond):
                m = replace(d, adhesive_um=bond).matrix(350, "coupled")
                self.assertTrue(m["model_parts"]["core_3d"])
                self.assertIn("bond", m["model_warning"].lower())
                for drive in ((1, 0), (0, 1), (1, -1), (1, 1j)):
                    total, p, s = bench.heat_mw(m, drive)
                    self.assertGreater(min(p, s), 0.)
                    self.assertAlmostEqual(total, p+s)


if __name__ == "__main__":
    unittest.main()
