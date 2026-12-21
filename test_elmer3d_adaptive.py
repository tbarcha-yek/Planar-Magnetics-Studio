"""Adaptive ring refinement and convergence checks without an Elmer install."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer3d import fixture
from planar_magnetics_elmer import Level, Solution
import planar_magnetics_elmer3d as er
from planar_magnetics_elmer3d_adaptive import grade, refine
from planar_magnetics_elmer3d_fields import Fields3D, read_fields
from planar_magnetics_elmer3d_mesh import copper_radii, make_grid


def _columns(model, grid, profile):
    """Make a positive synthetic heat profile with a prescribed radial pattern."""
    ids = np.flatnonzero(grid.zones == 1)
    weights = np.asarray(profile)[np.asarray(grid.copper_bins) % len(profile)]
    columns = np.broadcast_to(weights[:, None, None]*np.eye(len(model.names)),
                              (len(model.labels), len(ids), len(model.names), len(model.names)))
    return Fields3D(columns.sum(axis=1), None, None, ids, np.ones(columns.shape[:2]),
                    columns, None, None)


def _areas(grid):
    values = []
    for patch in grid.patches:
        x, y = grid.xy_mm[list(patch)].T
        values.append((x @ np.roll(y, -1)-y @ np.roll(x, -1))/2)
    return np.bincount(grid.zones+4*grid.yoke, values)


class AdaptiveRings(unittest.TestCase):
    def setUp(self):
        self.model, self.core = fixture("X01")
        self.u = er._drives(2)
        self.mesh = er.PRESETS["A"]
        self.grid = make_grid(self.model, self.core, self.mesh)
        self.limits = {**er._MAP_LIMITS, **er._LIMITS}
        good = {name: 0. for name in self.limits}
        self.solution = Solution(np.eye(2)*(1+1j), np.eye(2), np.stack([np.eye(2)]*2)/2)
        self.level = Level(self.mesh, self.grid.ids.size, self.solution, good, 0.)

    def test_fields_move_the_band_and_section_remains_conforming(self):
        for mesh in (self.mesh, er.PRESETS["D"]):
            grid = make_grid(self.model, self.core, mesh)
            r = copper_radii(self.model, mesh)
            # Enough room for the most expensive one-band split, but not two.
            budget = grid.ids.size + len(grid.ids)*(mesh.angular+3)
            for index in (0, -1):
                profile = np.zeros(mesh.radial)
                profile[index] = 1.
                fields = _columns(self.model, grid, profile)
                new, refined, stop = refine(self.model, self.core, mesh, grid, fields,
                                            self.u, er.Adaptive(max_cells=budget))
                self.assertEqual(stop, "")
                self.assertEqual(new.radial, mesh.radial+1)
                # The jump spans the two adjacent bands. On D the second band
                # is wider and can have the larger estimated variation.
                extra = np.setdiff1d(new.radii_mm, r)
                self.assertEqual(len(extra), 1)
                mids = (r[1:]+r[:-1])/2
                self.assertIn(extra[0], mids[:2] if index == 0 else mids[-2:])
                np.testing.assert_array_equal(refined.z_mm, grid.z_mm)
                np.testing.assert_allclose(_areas(refined), _areas(grid), rtol=0, atol=1.e-7)
                self.assertEqual(len(refined.copper_bins), np.sum(refined.zones == 1))
                self.assertLessEqual(refined.ids.size, budget)

    def test_limits_and_invalid_fields_never_launch_extra_steps(self):
        args = (self.model, self.core, self.mesh, self.grid)
        fields = _columns(self.model, self.grid, np.ones(self.mesh.radial))
        for controls, cause in ((er.Adaptive(max_cells=self.grid.ids.size), "Cell"),
                                (er.Adaptive(growth_pct=.001), "Growth")):
            new, grid, reason = refine(*args, fields, self.u, controls)
            self.assertIsNone(new)
            self.assertIsNone(grid)
            self.assertIn(cause, reason)
        blank = _columns(self.model, self.grid, np.zeros(self.mesh.radial))
        self.assertIn("No radial band", refine(*args, blank, self.u, er.Adaptive())[-1])
        bad = replace(fields, volumes_mm3=np.zeros_like(fields.volumes_mm3))
        with self.assertRaisesRegex(ValueError, "columns"):
            refine(*args, bad, self.u, er.Adaptive())
        with self.assertRaisesRegex(ValueError, "radii"):
            make_grid(self.model, self.core, replace(self.mesh, radii_mm=(1., 2.)))
        for meshes, config, current in [([self.mesh]*1, er.Adaptive(max_cells=1), None),
                                        ([self.mesh, er.PRESETS["D"]], er.Adaptive(), None),
                                        ([self.mesh], er.Adaptive(), [np.nan, 1]),
                                        ([self.mesh], None, [1, 2])]:
            with self.assertRaises(ValueError):
                er.solve(self.model, self.core, meshes, executable=sys.executable,
                         adaptive=config, adaptive_drive=current)

    def test_two_successive_changes_and_map_residuals(self):
        a = self.level
        diff = np.zeros_like(self.solution.grams, dtype=complex)
        diff[0, 0, 1] = .05j
        diff[0, 1, 0] = -.05j
        diff[1] = -diff[0]
        b = replace(a, solution=replace(self.solution, grams=self.solution.grams+diff))
        levels = [a, a, b, b, b]
        checks = grade(levels, self.u, 1., self.limits)
        self.assertEqual([s for _, s in checks], ["Baseline", "Confirm", "Review", "Confirm", "Converged"])
        # The quadrature drive detects a loss redistribution hidden in every
        # real drive and in the total loss.
        self.assertAlmostEqual(checks[2][0][4], 8.)
        self.assertAlmostEqual(checks[2][0][5], 0.)
        for bad in ({**a.checks, "Map vs foil heat (%)": 1.01}, {}):
            trace = grade([a, replace(a, checks=bad), a, a], self.u, 1., self.limits)
            self.assertEqual([s for _, s in trace], ["Baseline", "Review", "Review", "Confirm"])

    def test_drive_projection_detects_small_differential_inductance(self):
        z = self.solution.impedance.copy()
        z[0, 1] = z[1, 0] = .999j
        w = z.copy()
        w[0, 0] += .0001j
        levels = [replace(self.level, solution=replace(self.solution, impedance=t)) for t in (z, w)]
        self.assertEqual(grade(levels, self.u, 1., self.limits)[-1][-1], "Confirm")
        deltas, status = grade(levels, er._with_drive(self.u, [1, -1]), 1., self.limits)[-1]
        self.assertEqual(status, "Review")
        self.assertAlmostEqual(deltas[2], 5.)

    def test_shared_vtu_vertices_rejected_for_adaptive_maps(self):
        data = (np.zeros((4, 3)), np.arange(8) % 4, None, None, None, None)
        with patch("planar_magnetics_elmer3d_fields._vtu", return_value=data):
            with self.assertRaisesRegex(ValueError, "independent field vertices"):
                read_fields(".", self.model, self.grid, self.u, elemental=True)

    def test_native_decks_controlled_stop_and_export(self):
        def reduce(folder, model, grid, drives, *, elemental):
            self.assertTrue(elemental)
            deck = (folder/"case.sif").read_text()
            self.assertIn("Discontinuous Galerkin = True", deck)
            self.assertIn("Average Within Materials = False", deck)
            radial = (max(grid.copper_bins)+1)//self.mesh.angular
            fields = _columns(model, grid, np.linspace(1., 0., radial))
            fields = replace(fields, grams=np.stack([np.eye(2)]*8)/8,
                             column_grams=fields.column_grams/fields.column_grams[..., 0, 0].sum())
            currents = np.array([[1., 0.]]*4 + [[0., .5]]*4)
            sol = Solution(np.eye(2)*(1+1j), currents, fields.grams)
            return sol, self.level.checks, fields

        with tempfile.TemporaryDirectory() as tmp, patch.object(er, "_run") as run, \
                patch.object(er, "_reduce", side_effect=reduce):
            def study(max_passes=5, max_cells=18000):
                return er.solve(self.model, self.core, output=tmp, compare=False,
                                executable=sys.executable, adaptive_drive=[1, -2],
                                adaptive=er.Adaptive(max_passes, max_cells, 10.))

            s = study()
            self.assertEqual(run.call_count, 3)
            self.assertEqual(s.adaptive_drive, (1, -2))
            self.assertIn("target met", s.stop_reason)
            self.assertEqual(er.mesh_rows(s, [0, 0])[-1][-1], "Converged")
            for prev, cur in zip(s.levels, s.levels[1:]):
                self.assertGreater(cur.cells, prev.cells)
                self.assertLessEqual(cur.cells, prev.cells + prev.cells//10)
            self.assertTrue((Path(s.directory)/"grid_03"/"mesh"/"mesh.nodes").is_file())
            csv = er.export(s, [1, 2j])
            for word in ("Drive L %", "Run drive", "Converged", s.stop_reason, "Growth limit"):
                self.assertIn(word, csv)
            self.assertEqual(csv.count("Copper radii (mm)"), 3)
            self.assertIn("Pass limit", study(2).stop_reason)
            small = study(max_cells=self.grid.ids.size)
            self.assertEqual(er.mesh_rows(small, [1, -2])[-1][-1], "Single mesh")
            self.assertIn("Cell limit", small.stop_reason)


if __name__ == "__main__":
    unittest.main()
