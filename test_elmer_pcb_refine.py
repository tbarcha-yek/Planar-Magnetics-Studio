"""Local conductor-edge refinement on a small, exactly integrable swept grid."""
from collections import Counter
from dataclasses import replace
from itertools import combinations
from types import SimpleNamespace
import unittest

import numpy as np

from planar_magnetics_elmer_adaptive import Adaptive
from planar_magnetics_elmer_pcb import PCBGrid, Solid
from planar_magnetics_elmer_pcb_io import check_connectivity
from planar_magnetics_elmer_pcb_refine import _rank, _split, refine


_MODEL = SimpleNamespace(frequency_hz=500000., sigma=44.e6)
_UNIT = np.ones((1, 1), complex)


def _board():
    """A foil connects two short posts and their upper input and output leads."""
    xy = np.array([(x, y) for y in range(6) for x in range(8)], float)
    tri = []
    for y in range(5):
        for x in range(7):
            a = 8*y+x
            tri.extend(((a, a+1, a+9), (a, a+9, a+8)))
    tri = np.array(tri)
    z = np.array([-.5, -.25, 0., .125, .375])
    regions = tuple(Solid(name, 0, kind, z[k+1], z[k+2], None)
                    for name, kind, k in (("L01", "foil", 1), ("V01", "via", 1),
                                          ("V02", "via", 1), ("P_IN", "lead_in", 2),
                                          ("P_OUT", "lead_out", 2)))
    # 6 = air, 7 = ferrite. Post sides touch foil and post tops touch leads.
    ids = np.full((4, len(tri)), 6)
    x, y = xy[tri].mean(axis=1).T
    ids[1, (x > 1) & (x < 6) & (y > 1) & (y < 4)] = 7
    ids[2, ids[1] == 7] = 1
    for k, left in enumerate((1, 5)):
        post = (x > left) & (x < left+1) & (y > 2) & (y < 3)
        ids[2, post] = 2+k
        ids[3, post] = 4+k
    return PCBGrid(xy, tri, z, ids, regions)


def _areas(grid):
    p = grid.xy_mm[grid.triangles]
    d, e = (p[:, 1:]-p[:, :1]).transpose(1, 0, 2)
    return .5*(d[:, 0]*e[:, 1]-d[:, 1]*e[:, 0])


def _fields(grid, hot=None):
    """Integrate piecewise-constant complex current over each copper wedge."""
    cells = np.flatnonzero(grid.ids.ravel() <= len(grid.regions))
    dz = np.diff(grid.z_mm)
    volume = (dz[:, None]*_areas(grid)).ravel()[cells]*1.e-9
    j = np.zeros((len(cells), 1, 3), complex)
    j[:, 0, 0] = 1.e6
    if hot is not None:
        j[cells == 2*len(grid.triangles)+hot, 0, 1] = 1.e8j
    grams = (j.conj() @ j.transpose(0, 2, 1))*(volume/_MODEL.sigma)[:, None, None]
    return SimpleNamespace(cells=cells, cell_grams=grams)


def _interfaces(grid):
    """Total in-plane contact length for each pair of materials in each slab."""
    edges = {}
    lengths = Counter()
    for k, tri in enumerate(grid.triangles):
        for u, v in combinations(tri, 2):
            pair = tuple(sorted((u, v)))
            if pair in edges:
                previous = edges.pop(pair)
                length = np.linalg.norm(grid.xy_mm[u]-grid.xy_mm[v])
                for iz, (a, b) in enumerate(zip(grid.ids[:, previous], grid.ids[:, k])):
                    if a != b:
                        lengths[iz, min(a, b), max(a, b)] += length
            else:
                edges[pair] = k
    return lengths, set(edges)


class LocalRefinement(unittest.TestCase):
    def setUp(self):
        self.g = _board()
        check_connectivity(self.g)

    def assert_preserved(self, refined):
        g = self.g
        check_connectivity(refined)
        self.assertEqual(g.regions, refined.regions)
        np.testing.assert_array_equal(g.z_mm, refined.z_mm)
        np.testing.assert_array_equal(refined.xy_mm[:len(g.xy_mm)], g.xy_mm)
        self.assertTrue(np.all(_areas(refined) > 0))
        self.assertEqual(len(np.unique(refined.xy_mm, axis=0)), len(refined.xy_mm))
        self.assertEqual(_interfaces(refined), _interfaces(g))
        for old, new in zip(g.ids, refined.ids):
            np.testing.assert_array_equal(np.bincount(old, _areas(g)), np.bincount(new, _areas(refined)))

    def test_every_pattern_of_midpoints_on_a_triangle(self):
        # Adjacent cells share the same midpoint. Test each cyclic orientation,
        # both choices of shorter diagonal, and a three-way split.
        g = self.g
        for k in (16, 17):
            edges = list(combinations(sorted(g.triangles[k]), 2))
            for count in range(1, 4):
                for selected in combinations(edges, count):
                    with self.subTest(triangle=k, edges=selected):
                        new = _split(g, set(selected))
                        self.assertEqual(len(new.xy_mm), len(g.xy_mm)+count)
                        self.assertEqual(len(new.triangles), len(g.triangles)+2*count)
                        self.assert_preserved(new)
        with self.assertRaises(ValueError):
            _split(g, {(0, 1)})  # Exterior edge has only one incident triangle.

    def test_hotspot_moves_the_mark_and_halves_normal_depth(self):
        g = self.g
        cap = Adaptive(max_cells=g.ids.size+4*len(g.ids))
        for x in (2, 4):
            # Single exposed side along y = 1 with an inward altitude of 1 mm.
            f = _fields(g, hot=2*(7+x))
            new, marks, stop = refine(_MODEL, g, f, _UNIT, cap)
            self.assertFalse(stop)
            self.assertEqual(len(marks), 1)
            self.assertEqual((marks[0].body, marks[0].x_mm, marks[0].y_mm), ("L01", x+.5, 1.))
            self.assertEqual(marks[0].depth_um, 1000.)
            self.assertEqual(new.ids.size, cap.max_cells)
            self.assert_preserved(new)
            next_face = [m for m, _, _ in _rank(_MODEL, new, _fields(new), _UNIT)
                         if (m.x_mm, m.y_mm) == (x+.5, 1.)]
            self.assertEqual([m.depth_um for m in next_face], [500.])

    def test_internal_faces_are_excluded_and_skin_depth_changes_priority(self):
        g = self.g
        f = _fields(g, hot=2*(2*7+3))  # All three neighbors are in L01.
        ranked = _rank(_MODEL, g, f, _UNIT)
        self.assertLess(max(m.score for m, _, _ in ranked), .001)
        low = _rank(SimpleNamespace(frequency_hz=500., sigma=_MODEL.sigma), g, f, _UNIT)
        self.assertLess(low[0][0].score, ranked[0][0].score)
        empty = replace(g, ids=np.ones_like(g.ids))
        new, marks, reason = refine(_MODEL, empty, _fields(empty), _UNIT, Adaptive())
        self.assertIsNone(new)
        self.assertFalse(marks)
        self.assertTrue(reason)

    def test_normalization_preserves_weak_drive_and_ignores_phase_rotation(self):
        g = self.g
        a, b = _fields(g, hot=18), _fields(g, hot=22)
        grams = np.zeros((len(a.cells), 2, 2), complex)
        grams[:, 0, 0] = a.cell_grams[:, 0, 0]
        grams[:, 1, 1] = b.cell_grams[:, 0, 0]
        f = SimpleNamespace(cells=a.cells, cell_grams=grams)
        for u in (np.eye(2), np.diag([2.e5j, 1.e-5])):
            ranked = _rank(_MODEL, g, f, u)
            self.assertEqual({m.x_mm for m, _, _ in ranked[:2]}, {2.5, 4.5})
            self.assertAlmostEqual(ranked[0][0].score, ranked[1][0].score)

    def test_budget_reservations_repeatability_and_no_partial_pair(self):
        g = self.g
        f = _fields(g, hot=18)
        # The left post and right lead dominate their respective XY columns.
        f.cell_grams[g.ids.ravel()[f.cells] == 2] *= 4.
        cell_cost = 4*len(g.ids)
        for limits in (Adaptive(max_cells=g.ids.size+cell_cost-1), Adaptive(growth_pct=1.)):
            new, marks, explanation = refine(_MODEL, g, f, _UNIT, limits)
            self.assertIsNone(new)
            self.assertFalse(marks)
            self.assertTrue(explanation)
        limits = Adaptive(growth_pct=30.)
        a, marks, _ = refine(_MODEL, g, f, _UNIT, limits)
        b, repeat, _ = refine(_MODEL, g, f, _UNIT, limits)
        self.assertLessEqual(a.ids.size, int(1.3*g.ids.size))
        self.assertEqual({m.body[0] for m in marks}, {"L", "V", "P"})
        self.assertEqual(marks, repeat)
        np.testing.assert_array_equal(a.xy_mm, b.xy_mm)
        np.testing.assert_array_equal(a.triangles, b.triangles)
        np.testing.assert_array_equal(a.ids, b.ids)
        self.assert_preserved(a)
        c, _, _ = refine(_MODEL, a, _fields(a), _UNIT, limits)
        self.assertGreater(c.ids.size, a.ids.size)
        self.assert_preserved(c)

    def test_mismatched_or_nonfinite_indicators_are_rejected(self):
        for issue in ("reversed", "invalid", "zero"):
            f = _fields(self.g)
            if issue == "reversed":
                f.cells = f.cells[::-1]
            else:
                f.cell_grams.fill(np.nan if issue == "invalid" else 0.)
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                refine(_MODEL, self.g, f, _UNIT, Adaptive())


if __name__ == "__main__":
    unittest.main()
