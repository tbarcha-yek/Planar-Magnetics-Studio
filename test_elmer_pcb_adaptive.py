"""Exercise the adaptive PCB loop on real geometry without launching Elmer."""
import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer_pcb import fixture
from planar_magnetics_elmer import Cancelled, Solution
import planar_magnetics_elmer_pcb as pcb
from planar_magnetics_elmer_pcb_fields import PCBFields

try:
    from shapely import constrained_delaunay_triangles
except ImportError:
    constrained_delaunay_triangles = None


class Limits(unittest.TestCase):
    def test_limit_types_and_ranges(self):
        pcb.Adaptive().validate()
        for key, invalid in (("max_cells", [False, 0, 3.5, 1000001]),
                             ("max_passes", [True, 1, np.nan, 21, 2.1]),
                             ("growth_pct", [False, 0., -4, np.nan, np.inf, 101.])):
            for x in invalid:
                with self.subTest(key=key, x=x), self.assertRaises(ValueError):
                    pcb.Adaptive(**{key: x}).validate()

    def test_invalid_adaptive_studies(self):
        d = fixture("X01")
        for options in (dict(adaptive="yes"), dict(adaptive_drive=[1, -2]),
                        dict(adaptive=pcb.Adaptive(), meshes=tuple(pcb.PRESETS.values())),
                        dict(adaptive=pcb.Adaptive(), adaptive_drive=[1.]),
                        dict(adaptive=pcb.Adaptive(), adaptive_drive=[1., np.inf])):
            with self.assertRaises(ValueError):
                pcb.solve(d, **options)


@unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
class AdaptivePCB(unittest.TestCase):
    def setUp(self):
        self.design = fixture("X02")
        self.grid_sizes = []
        self.factors = [1.]*6
        self.bad_map = False
        self.stop = threading.Event()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def evaluate(self, folder, design, grid, drives):
        # Equal heat per part, distributed over the cells of that part.
        i = len(self.grid_sizes)
        self.grid_sizes.append(grid.ids.size)
        n = len(grid.regions)
        forms = np.repeat(np.eye(2, dtype=complex)[None], n, axis=0)*self.factors[i]/1000
        cells = np.flatnonzero(grid.ids.ravel() <= n)
        body = grid.ids.ravel()[cells]-1
        local = forms[body]/np.bincount(body)[body, None, None]
        f = PCBFields(forms, None, None, np.zeros((n, len(grid.ids), 2), complex),
                      None, cells, local, None, None)
        checks = {key: 0. for key in {**pcb._LIMITS, **pcb._MAP_LIMITS}}
        if self.bad_map:
            checks[pcb._MAP_HEAT] = 5.
        return Solution(forms.sum(axis=0)*(1+1j), np.eye(2), forms), checks, f

    def run_study(self, limits, **options):
        with patch.object(pcb, "find_solver", return_value="ElmerSolver"), \
                patch.object(pcb, "_run") as run, patch.object(pcb, "_reduce", side_effect=self.evaluate):
            s = pcb.solve(self.design, adaptive=limits, adaptive_drive=[1, -2],
                          output=self.tmp.name, cancel=self.stop, compare=False, **options)
            self.assertEqual(run.call_count, len(self.grid_sizes))
            return s

    def test_streak_reset_regrade_and_csv(self):
        self.factors = [1., 1.005, 1.03, 1.034, 1.038, 1.042]
        s = self.run_study(pcb.Adaptive(6, 50000, 3.))
        self.assertEqual(len(s.levels), 5)
        self.assertEqual(pcb.mesh_rows(s, [1, -2])[-1][-1], "Converged")
        self.assertEqual([x[-1] for x in pcb.mesh_rows(s, [1, -2])],
                         ["Baseline", "Confirm", "Review", "Confirm", "Converged"])
        self.assertEqual(len(s.marks), 5)
        self.assertFalse(s.marks[0])
        self.assertTrue(all(s.marks[1:]))
        for a, b in zip(self.grid_sizes, self.grid_sizes[1:]):
            self.assertTrue(a < b <= a*1.03)
        for k in range(1, 6):
            self.assertTrue((Path(s.directory)/f"grid_{k:02d}"/"case.sif").exists())
        revised = replace(s, tolerance_pct=.1)
        self.assertEqual(pcb.mesh_rows(revised, [1, 1j])[-1][-1], "Review")
        self.assertEqual(revised.run_target_pct, 1.)
        self.assertEqual(s.stop_reason, revised.stop_reason)
        data = list(csv.reader(StringIO(pcb.export(revised, [1, 1j]))))
        for key in ("Refinement", "As-run drive", "Original target (%)",
                    "Largest changes by metric", "Refined conductor sides", "Wall impedance by mesh"):
            self.assertTrue(any(row and row[0] == key for row in data), key)
        self.assertTrue(any(row and row[0] == "A.4" and row[-1] == "Review" for row in data))

    def test_budget_preserves_last_valid_solution(self):
        from planar_magnetics_elmer_pcb_mesh import make_grid
        cells = make_grid(self.design, pcb.PRESETS["A"]).ids.size
        s = self.run_study(pcb.Adaptive(6, cells+2, 10.))
        self.assertEqual(self.grid_sizes, [cells])
        self.assertEqual(s.grid.ids.size, s.levels[-1].cells)
        self.assertEqual(pcb.mesh_rows(s, [1, -2])[-1][-1], "Single mesh")
        self.assertIn("limit", s.stop_reason.lower())
        self.assertEqual(len(s.marks), 1)

    def test_seed_too_large_stops_before_launch(self):
        with self.assertRaisesRegex(ValueError, "Starting mesh"):
            self.run_study(pcb.Adaptive(4, 20))
        self.assertFalse(self.grid_sizes)

    def test_single_small_change_does_not_confirm(self):
        s = self.run_study(pcb.Adaptive(2))
        self.assertIn("Pass limit", s.stop_reason)
        self.assertEqual(pcb.mesh_rows(s, [1, -2])[-1][-1], "Confirm")

    def test_unreliable_fields_prevent_remeshing(self):
        self.bad_map = True
        s = self.run_study(pcb.Adaptive())
        self.assertEqual(len(s.levels), 1)
        self.assertIn("Field checks", s.stop_reason)

    def test_cancel_between_meshes(self):
        def progress(message):
            if "Refining" in message:
                self.stop.set()
        with self.assertRaises(Cancelled):
            self.run_study(pcb.Adaptive(), progress=progress)
        self.assertEqual(len(self.grid_sizes), 1)


if __name__ == "__main__":
    unittest.main()
