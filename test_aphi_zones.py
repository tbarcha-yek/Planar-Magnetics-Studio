"""Geometry checks for the PM_FWX_01 A-Phi copper-loss partition."""
from itertools import combinations
import math
import unittest

from maxwell_tests.aphi_2026 import _pads, _zones


def circle(a, b, c):
    """Full circle through a native EDB arc's start, middle and end."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    vx, vy = c[0] - a[0], c[1] - a[1]
    d = 2 * (ux * vy - uy * vx)
    uu, vv = ux**2 + uy**2, vx**2 + vy**2
    x, y = (uu * vy - vv * uy) / d, (vv * ux - uu * vx) / d
    return a[0] + x, a[1] + y, math.hypot(x, y)


class LayoutLossZones(unittest.TestCase):
    def setUp(self):
        self.layout = _pads.layout_spec()
        self.boxes = list(_zones.regions())

    def test_no_overlap_or_gaps(self):
        self.assertEqual(len(self.boxes), 70)
        self.assertEqual(len({name for name, _, _ in self.boxes}), 70)
        volume = 0.
        for name, owner, b in self.boxes:
            self.assertIn(owner, ("P1", "S1"))
            for i, lo, hi in ((0, -14., 14.), (2, -14., 14.), (4, 0., 2.040)):
                self.assertTrue(lo <= b[i] < b[i+1] <= hi, name)
            volume += (b[1]-b[0]) * (b[3]-b[2]) * (b[5]-b[4])
        self.assertAlmostEqual(volume, 28. * 28. * 2.040)
        for (n, _, a), (m, _, b) in combinations(self.boxes, 2):
            self.assertTrue(any(a[i+1] <= b[i] or b[i+1] <= a[i] for i in (0, 2, 4)), (n, m))

    def test_foil_bodies_and_tabs(self):
        layers = {l["name"]: l for l in self.layout["layers"] if l["signal"]}
        self.assertEqual(len(layers), 11)
        self.assertCountEqual([f["layer"] for f in self.layout["foils"]], layers.keys())
        for foil in self.layout["foils"]:
            layer = layers[foil["layer"]]
            z0 = round(layer["z_mm"], 6)
            z1 = round(z0 + layer["thickness_mm"], 6)
            sign = 1 if foil["winding"] == "S1" else -1
            # Each arc fits inside the central disk or the winding's tab
            # half-plane. The straight lines stay in the tab half-plane.
            for kind, *points in foil["contour"]:
                if kind == "arc":
                    x, y, r = circle(*points)
                    self.assertLess(max(abs(x), abs(y)) + r, 14.)
                    self.assertTrue(math.hypot(x, y) + r <= 9.525001 or sign * y > r)
                else:
                    self.assertEqual(kind, "line")
                    for x, y in points:
                        self.assertLess(max(abs(x), abs(y)), 14.)
                        self.assertGreater(sign * y, 0.)
            for name, owner, (x0, x1, y0, y1, a, b) in self.boxes:
                if z0 >= b or z1 <= a:
                    continue
                self.assertTrue(a <= z0 < z1 <= b, name)
                if owner != foil["winding"]:
                    # Other-winding masks must miss both disk and tab half-plane.
                    self.assertLess(max(sign * y0, sign * y1), 0., name)
                    self.assertGreater(math.hypot(max(0., x0, -x1), max(0., y0, -y1)),
                                       9.525001 + .04, name)

    def test_all_barrels_and_pad_contacts_across_adjacent_layers(self):
        spec = self.layout
        r = .5 * spec["land_diameter_mm"]
        self.assertEqual(r, .425)
        self.assertLess(.5 * spec["drill_mm"],
                        spec["contact_offset_mm"] - .5 * spec["contact_diameter_mm"])
        self.assertLess(spec["contact_offset_mm"] + .5 * spec["contact_diameter_mm"], r)
        self.assertEqual(sum(len(s["barrels"]) for s in spec["sites"]), 36)
        for (x, y), (u, v) in combinations([xy for s in spec["sites"] for xy in s["barrels"]], 2):
            self.assertGreater(math.hypot(x-u, y-v), 2*r)
        for site in spec["sites"]:
            for x, y in site["barrels"]:
                # A barrel can straddle two neighbouring boxes with the
                # same owner. It must miss every other-winding box.
                self.assertLess(max(abs(x), abs(y)) + r, 14.)
                for name, owner, (x0, x1, y0, y1, _, _) in self.boxes:
                    if owner != site["winding"]:
                        distance = math.hypot(max(0., x0-x, x-x1), max(0., y0-y, y-y1))
                        self.assertGreater(distance, r + .04, msg=(name, site["winding"], x, y))
