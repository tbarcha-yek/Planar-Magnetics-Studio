"""Geometry and accounting for the saved-field S1 in-plane measurements."""
import ast
import csv
import math
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import numpy as np
from matplotlib.path import Path as Polygon

from maxwell_tests import pm_fwx_01_secondary_regions as region


def outline_from_builder(props):
    groups = {p[0]: p[1:] for p in props if isinstance(p, list)}
    xy = np.array([[float(p[p.index(key) + 1][:-2]) for key in ("X:=", "Y:=")]
                   for p in groups["NAME:PolylinePoints"]])
    trace = []
    for s in groups["NAME:PolylineSegments"]:
        index = s[s.index("StartIndex:=") + 1]
        if s[s.index("SegmentType:=") + 1] == "Line":
            trace.append(xy[index])
            continue
        # The native three-point arc's middle point picks minor versus major arc.
        p, q, r = xy[index:index + 3]
        edges = np.array([q - p, r - p])
        center = p + np.linalg.solve(2 * edges, (edges * edges).sum(axis=1))
        a, b, c = np.arctan2(*(xy[index:index + 3] - center).T[::-1])
        sweep = (c - a) % (2 * math.pi)
        if (b - a) % (2 * math.pi) > sweep:
            sweep -= 2 * math.pi
        angles = np.linspace(a, a + sweep, 257, endpoint=False)
        trace.extend(center + np.linalg.norm(p - center) * np.stack(
            [np.cos(angles), np.sin(angles)], axis=1))
    return np.asarray(trace)


class SecondaryRegionTests(unittest.TestCase):
    def test_control_windows_are_mirrors_inside_every_secondary_foil_and_clear_of_all_vias(self):
        regs = dict(region.boxes(.1, .17))
        minus, plus = regs["mirror_minus"], regs["mirror_plus"]
        self.assertEqual(plus[:2], (minus[0], -minus[4]))
        self.assertEqual((plus[3], plus[4]), (minus[3], -minus[1]))
        self.assertEqual((plus[3] - plus[0]) * (plus[4] - plus[1]), 1.0)
        calls = ast.parse((Path(region.__file__).parent / "pm_fwx_01_build_eddy.py").read_text()).body
        levels, barrels = [], 0
        for stmt in calls:
            fn = getattr(stmt, "value", None)
            if not isinstance(fn, ast.Call) or getattr(fn.func, "attr", "") not in ("CreatePolyline", "CreateCylinder"):
                continue
            props, attrs = [ast.literal_eval(a) for a in fn.args]
            name = attrs[attrs.index("Name:=") + 1]
            if name.startswith("S1_t"):
                xy = outline_from_builder(props)
                levels.append(int(name.split("_L")[1]))
                self.assertAlmostEqual(xy.min(axis=0)[1], -region.OUTER_RADIUS_MM, delta=.005)
                self.assertGreater(xy.max(axis=0)[1], region.OUTER_RADIUS_MM + 1.)
                for box in (minus, plus):
                    # All four corners are inside, and no perimeter segment even
                    # approaches this box: test the padded rectangle (0.25 mm).
                    lo, hi = np.array(box[:2]), np.array(box[3:5])
                    poly = Polygon(xy)
                    self.assertTrue(all(poly.contains_point((x, y)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])))
                    tool = Polygon(np.vstack([lo - .25, [lo[0] - .25, hi[1] + .25],
                                                 hi + .25, [hi[0] + .25, lo[1] - .25], lo - .25]))
                    self.assertFalse(tool.intersects_path(poly, filled=False))
            elif fn.func.attr == "CreateCylinder" and name.startswith(("VIA", "PIN")):
                xy = np.array([float(props[props.index(k) + 1][:-2]) for k in ("XCenter:=", "YCenter:=")])
                rad = float(props[props.index("Radius:=") + 1][:-2])
                for box in (minus, plus):
                    closest = np.clip(xy, box[:2], box[3:5])
                    self.assertGreater(np.linalg.norm(xy - closest), rad + .25)
                barrels += 1
        self.assertEqual(sorted(levels), [1, 3, 5, 7, 9, 11])
        self.assertGreater(barrels, 0)

    def test_disjoint_slices_tile_and_control_overcount_is_reported(self):
        regs = dict(region.boxes(0, .07))
        v = {}
        for key, (x, y, z, xx, yy, zz) in regs.items():
            v[key] = (xx - x) * (yy - y) * (zz - z)
        delta, status = region.assess(v)
        self.assertAlmostEqual(delta, 0)
        self.assertEqual(status, "ok")
        self.assertEqual(region.assess(dict(v, tab_tips=0))[1], "check_closure")
        self.assertEqual(region.assess(dict(v, mirror_plus=2 * v["facing"]))[1], "check_controls")
        del v["opposite"]
        self.assertEqual(region.assess(v), (None, "incomplete_partition"))

    def test_partial_and_complete_reports(self):
        design, boxes = MagicMock(), {}
        @contextmanager
        def box(editor, name, bounds):
            boxes[name] = bounds
            try:
                yield name
            finally:
                del boxes[name]

        for fail in (False, True):
            def measure(fields, reports, prefix, port, volume=None):
                self.assertEqual(port, "S1")
                if volume is None:
                    return 0.1
                if fail and volume.endswith("_01_facing"):
                    raise ValueError("unavailable field")
                x, y, z, xx, yy, zz = boxes[volume]
                return (xx - x) * (yy - y) * (zz - z) * 1e-7
            with TemporaryDirectory() as d, patch.object(region.bd, "validate"), \
                    patch.object(region.bd, "bbox", return_value=(-10, -9.525, -1, 10, 12, 3.34)), \
                    patch.object(region.bd, "sample_box", box), patch.object(region.bd, "measure", measure):
                if fail:
                    with self.assertRaisesRegex(ValueError, "rows are flagged"):
                        region.write_secondary_regions(design, d)
                else:
                    region.write_secondary_regions(design, d)
                with (Path(d) / "secondary_regions.csv").open() as f:
                    rows = list(csv.DictReader(f))
                self.assertEqual([int(r["layer"]) for r in rows], [1, 3, 5, 7, 9, 11])
                self.assertEqual([int(r["turn"]) for r in rows], [1, 2, 1, 2, 1, 2])
                self.assertEqual(rows[0]["status"], "incomplete_partition" if fail else "ok")
                self.assertTrue(all(r["status"] == "ok" for r in rows[1:]))
                notes = (Path(d) / "secondary_regions.txt").read_text()
                self.assertIn("unavailable field" if fail else "six partitions closed", notes)
                self.assertEqual(boxes, {})
                design.Analyze.assert_not_called()


if __name__ == "__main__":
    unittest.main()
