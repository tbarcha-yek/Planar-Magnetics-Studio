"""Physical clearance checks for the open-primary C2 fixture in global mm."""
import math
import unittest

from maxwell_tests.aphi_2026 import _pads, _r2_geometry
from test_aphi_zones import circle


def edge_distance(point, segment):
    """Distance to a finite line or to the particular arc through its midpoint."""
    kind, a, b = segment[0], segment[1], segment[-1]
    if kind == "line":
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx*dx + dy*dy)
        t = min(1., max(0., t))
        return math.dist(point, (a[0] + t * dx, a[1] + t * dy))
    x, y, r = circle(*segment[1:])
    start, via, end, angle = [math.atan2(q[1] - y, q[0] - x) for q in (a, segment[2], b, point)]
    if (via - start) % math.tau > (end - start) % math.tau:
        start, end = end, start
    if (angle - start) % math.tau <= (end - start) % math.tau:
        return abs(math.dist(point, (x, y)) - r)
    return min(math.dist(point, a), math.dist(point, b))


class CapGeometry(unittest.TestCase):
    def setUp(self):
        self.spec = _pads.layout_spec(case="C2")
        self.centers = self.spec["contact_layer"]["centers_mm"]["S1"]
        self.radius = self.spec["contact_diameter_mm"] / 2

    def test_only_the_two_feed_pads_change_from_c1(self):
        c1 = _pads.layout_spec(case="C1")
        c2 = self.spec.copy()
        layer = c2.pop("contact_layer")
        self.assertEqual(set(layer["centers_mm"]), {"S1"})
        wall = {name[3:].lower(): (float(x[:-2]), float(y[:-2]))
                for name, x, y in _r2_geometry.WALL_PINS if name.startswith("S1_")}
        self.assertEqual(self.centers, wall)
        self.assertEqual((layer["z_mm"], layer["thickness_mm"]), (2.04, .10))
        self.assertEqual((c2.pop("contact_diameter_mm"), c2.pop("contact_offset_mm")), (1.955, 0.))
        del c1["contact_diameter_mm"], c1["contact_offset_mm"]
        self.assertEqual(c2, c1)

    def test_caps_land_on_own_four_barrels_only(self):
        for side, target in (("in", 7), ("out", 9)):
            other = []
            for i, site in enumerate(self.spec["sites"], 1):
                for xy in site["barrels"]:
                    d = math.dist(xy, self.centers[side])
                    if i == target:
                        self.assertGreater(self.radius - d - self.spec["drill_mm"]/2, .020)
                    else:
                        other.append((d - self.radius - self.spec["land_diameter_mm"]/2, i))
            clearance, nearest = min(other)
            self.assertEqual(nearest, 8)
            self.assertAlmostEqual(clearance, .4971242, places=6)

    def test_out_cannot_bypass_turn_one_at_the_v008_tab(self):
        foil, = [f["contour"] for f in self.spec["foils"] if f["layer"] == "L01"]
        for side, expected in (("in", .1724998), ("out", .4005502)):
            xy = self.centers[side]
            # On this clockwise foil, the nearest straight tab edge has
            # copper to its right. IN lies inside, OUT lies outside.
            distance = min(edge_distance(xy, seg) for seg in foil)
            lines = (seg for seg in foil if seg[0] == "line")
            edge = min(lines, key=lambda seg: edge_distance(xy, seg))
            self.assertAlmostEqual(edge_distance(xy, edge), distance)
            _, (x, y), (u, v) = edge
            right = (xy[0] - x) * (v - y) - (xy[1] - y) * (u - x)
            self.assertEqual(right > 0, side == "in")
            self.assertAlmostEqual(distance - self.radius, expected, places=6)
