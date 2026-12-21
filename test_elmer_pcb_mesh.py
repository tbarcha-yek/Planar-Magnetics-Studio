"""Mesh-level contact and volume checks. These use no external field solver."""
from dataclasses import replace
import sys
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer import FIXTURES, load_design
from planar_magnetics_elmer_pcb import PCBMesh, PRESETS, from_design
from planar_magnetics_elmer_pcb_geometry import layout
from planar_magnetics_elmer_pcb_mesh import make_grid

try:
    import shapely
    from shapely import constrained_delaunay_triangles
except ImportError:
    shapely = None


def _board(case):
    d = load_design(FIXTURES / (case+".json"))
    return from_design(d.geometry, d.plan, d.stack, d.core, d.material, 500.e3, 100.)


def _area(grid):
    xy = grid.xy_mm[grid.triangles]
    return np.linalg.det(xy[:, 1:]-xy[:, :1])/2.


def _neighbors(grid):
    """Find actual copper-to-copper side faces, independent of circuit labels."""
    edges, contacts = {}, set()
    for k, (a, b, c) in enumerate(grid.triangles):
        for u, v in ((a, b), (b, c), (c, a)):
            other = edges.pop((v, u), None)
            if other is None:
                edges[u, v] = k
            else:
                a_ids, b_ids = grid.ids[:, other], grid.ids[:, k]
                n = len(grid.regions)
                adjacent = (a_ids != b_ids) & (a_ids <= n) & (b_ids <= n)
                contacts.update(tuple(sorted(pair)) for pair in zip(a_ids[adjacent], b_ids[adjacent]))
    return contacts


class InputChecks(unittest.TestCase):
    def test_invalid_counts_and_optional_dependency(self):
        for params in (dict(through=0), dict(through=True), dict(angular=4),
                       dict(via_sides=1), dict(radial=2.5), dict(air=0)):
            with self.subTest(**params), self.assertRaises(ValueError):
                make_grid(None, PCBMesh(**params))
        with patch.dict(sys.modules, {"shapely": None}), self.assertRaisesRegex(ValueError, "Shapely"):
            make_grid(None, PCBMesh())


@unittest.skipUnless(shapely, "PCB meshes require Shapely >= 2.1")
class PCBMeshTests(unittest.TestCase):
    def test_overlapping_copper_is_rejected_even_on_same_winding(self):
        d = _board("X01")
        board = layout(d, PCBMesh())
        duplicate = replace(board.solids[8], label="V999")
        bad = replace(board, solids=board.solids+(duplicate,))
        with patch("planar_magnetics_elmer_pcb_geometry.layout", return_value=bad):
            with self.assertRaisesRegex(ValueError, "Overlapping solids at V999"):
                make_grid(d, PCBMesh())

    def test_terminal_refinement_follows_skin_depth(self):
        d = _board("X01")
        skin = 1.e3*np.sqrt(2/(2*np.pi*500.e3 * 4.e-7*np.pi * d.model.sigma))
        for sides, air, count in ((6, 1, 0), (8, 1, 1), (8, 2, 2)):
            with self.subTest(sides=sides, air=air):
                g = make_grid(d, PCBMesh(via_sides=sides, air=air))
                for pin in g.regions[40:]:
                    wall = pin.shape.exterior
                    xy = np.array(wall.coords[:-1])
                    center = pin.shape.centroid
                    r = wall.distance(center)
                    for k in (1, 2):
                        # Test vertices half a skin depth and a full skin depth in.
                        corners = xy + (np.array(center.coords[0])-xy)*(k*.5*skin/r)
                        distances = np.linalg.norm(g.xy_mm[:, None]-corners, axis=-1).min(axis=0)
                        present = count == 2 or (count == 1 and k == 2)
                        self.assertEqual(bool((distances < 1.e-6).all()), present)

    def test_drill_walls_contact_exactly_the_intended_layers(self):
        # Five primary sites, then three secondary sites, four drills each.
        # The secondary shares turn 1 between occupied positions 5 and 7.
        for case in ("X01", "X02"):
            with self.subTest(case=case):
                g = make_grid(_board(case), PRESETS["A"])
                labels = [s.label for s in g.regions]
                self.assertEqual(labels[:4], ["L01", "L02", "L03", "L04"])
                start = 5 if case == "X01" else 8
                self.assertEqual(labels[4:8], [f"L{i:02d}" for i in range(start, start+4)])
                self.assertEqual(labels[8:40], [f"V{k:03d}" for k in range(1, 33)])
                expected = {(i+1, j+9) for i, site in enumerate((0, 1, 2, 3, 5, 6, 5, 6))
                            for j in range(4*site, 4*site+8)}
                self.assertEqual(_neighbors(g), expected)

    def test_all_prisms_tile_the_box_with_hollow_plated_barrels(self):
        d = _board("X02")
        for key in "AC":
            with self.subTest(level=key):
                g = make_grid(d, PRESETS[key])
                area = _area(g)
                self.assertTrue((area > 0).all())
                self.assertAlmostEqual(area.sum(), np.ptp(g.xy_mm, axis=0).prod(), places=8)
                dz = np.diff(g.z_mm)
                volumes = np.bincount(g.ids.ravel(), weights=(dz[:, None]*area).ravel())
                xyz = [s.shape.area*(s.high-s.low) for s in g.regions]
                np.testing.assert_allclose(volumes[1:len(xyz)+1], xyz, rtol=1.e-5)
                board = d.stack.total_thickness_mm()
                expected = np.pi * (.25**2 - .215**2) * board
                np.testing.assert_allclose(volumes[9:41], expected, rtol=1.e-5)
                centers = g.xy_mm[g.triangles].mean(axis=1)
                slabs = (g.z_mm[:-1] >= 0) & (g.z_mm[1:] <= board+1.e-9)
                for region in g.regions[8:40]:
                    bore = shapely.Polygon(region.shape.interiors[0])
                    empty = shapely.contains_xy(bore, *centers.T)
                    self.assertTrue(empty.any())
                    self.assertTrue((g.ids[slabs][:, empty] == len(xyz)+1).all())

    def test_thickness_refinement_and_blank_layers(self):
        d = _board("X02")
        a = make_grid(d, PCBMesh())
        b = make_grid(d, replace(PCBMesh(), through=2))
        np.testing.assert_array_equal(a.xy_mm, b.xy_mm)
        np.testing.assert_array_equal(a.triangles, b.triangles)
        for k in range(1, 9):
            ix = np.flatnonzero((b.ids == k).any(axis=1))
            self.assertEqual(len(ix), 2)
            np.testing.assert_allclose(np.diff(b.z_mm)[ix], [.035, .035], atol=1.e-10)
        middle = (b.z_mm[1:]+b.z_mm[:-1])/2
        spacer = (middle > .661) & (middle < 1.379)
        self.assertAlmostEqual(np.diff(b.z_mm)[spacer].sum(), .718)
        self.assertTrue(np.all(b.ids[spacer] > 8))
        self.assertTrue(np.any((b.ids[spacer] >= 9) & (b.ids[spacer] <= 40)))


if __name__ == "__main__":
    unittest.main()
