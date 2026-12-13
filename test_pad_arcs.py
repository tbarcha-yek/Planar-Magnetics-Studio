"""Geometry-preservation checks for shared transient winding arc partitions."""
import math
import unittest

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_pad_arcs import align_winding_arcs
from planar_magnetics_pad_layout import layout_spec


def sweep(arc):
    a, m, b = (math.atan2(*reversed(xy)) for xy in arc[1:])
    ccw = (b - a) % math.tau
    return ccw if (m - a) % math.tau < ccw else ccw - math.tau


def on_wall(seg, radius):
    return seg[0] == "arc" and all(abs(math.hypot(*p) - radius) < 2.e-9 for p in seg[1:])


class WindingArcPartitionTests(unittest.TestCase):
    def setUp(self):
        design = load_design(TRANSFORMER)
        self.layout = layout_spec(design.geometry, design.plan, design.stack, 1.5, 100.)
        self.radii = (design.geometry.r_in_win, design.geometry.r_out_win)

    def test_matching_inner_boundary_in_common_winding_sector(self):
        radius = self.radii[0]
        angle = math.radians(117.)
        def enclosing(foils):
            boundaries = []
            for foil in foils:
                cells = [s for s in foil["contour"] if on_wall(s, radius)
                         and (angle - math.atan2(*reversed(s[1]))) % math.tau < sweep(s)]
                self.assertEqual(len(cells), 1)
                boundaries.append(cells[0])
            return set(boundaries)
        before = enclosing(self.layout["foils"])
        after = enclosing(align_winding_arcs(self.layout, self.radii))
        self.assertEqual((len(before), len(after)), (7, 1))

    def test_both_walls_preserve_span_orientation_endpoints_and_minimum_length(self):
        aligned = align_winding_arcs(self.layout, self.radii)
        minimum = max(v["thickness_mm"] for v in self.layout["layers"] if v["signal"])
        for foil, new in zip(self.layout["foils"], aligned):
            original, split = foil["contour"], new["contour"]
            self.assertEqual(new["winding"], foil["winding"])
            self.assertEqual(new["layer"], foil["layer"])
            for i, seg in enumerate(split):
                self.assertEqual(seg[-1], split[(i + 1) % len(split)][1])
            others = lambda contour: [s for s in contour if not any(on_wall(s, r) for r in self.radii)]
            self.assertEqual(others(original), others(split))
            for radius in self.radii:
                original_arc, = [s for s in original if on_wall(s, radius)]
                arcs = [s for s in split if on_wall(s, radius)]
                self.assertEqual(arcs[0][1], original_arc[1])
                self.assertEqual(arcs[-1][-1], original_arc[-1])
                self.assertAlmostEqual(sum(sweep(s) for s in arcs), sweep(original_arc), places=12)
                for s in arcs:
                    self.assertGreaterEqual(abs(sweep(s)) * radius, minimum)
                    self.assertGreater(sweep(s) * sweep(original_arc), 0.)

    def test_single_orientation_keeps_native_major_arcs(self):
        self.layout["foils"] = self.layout["foils"][:1]
        self.assertEqual(align_winding_arcs(self.layout, self.radii), self.layout["foils"])


if __name__ == "__main__":
    unittest.main()
