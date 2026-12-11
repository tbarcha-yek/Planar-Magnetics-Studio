import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

import planar_magnetics_toolkit as pm


def arc_geometry(segment):
    """Recover the circle from three DXF/KiCad-style boundary points."""
    _, first, through, last = segment
    a, m, b = map(np.asarray, (first, through, last))
    u, v = m - a, b - a
    center = a + np.linalg.solve(2 * np.array([u, v]), [u @ u, v @ v])
    direction = np.sign(u[0] * v[1] - u[1] * v[0])
    return center, np.linalg.norm(a - center), direction


def unit(vector):
    return vector / np.linalg.norm(vector)


def winding_polylines(text):
    """Read legacy DXF VERTEX records without a CAD package dependency."""
    tokens = text.splitlines()
    records = []
    for code, value in zip(tokens[::2], tokens[1::2]):
        if code == '0':
            records.append({})
        if records:
            records[-1][code] = value
    copper = {}
    current = None
    for record in records:
        kind = record['0']
        layer = record.get('8', '')
        if kind == 'POLYLINE' and layer.startswith('L') and layer[1:3].isdigit():
            if record['70'] != '1':
                raise ValueError('Winding polyline is open')
            current = copper.setdefault(layer, [])
        elif kind == 'VERTEX' and current is not None:
            current.append((float(record['10']), float(record['20']), float(record.get('42', 0))))
        elif kind == 'SEQEND':
            current = None
    return copper


class WindingContourTests(unittest.TestCase):
    def setUp(self):
        self.core = pm.CoreDims()
        self.d = pm.derive(self.core, pm.Margins())

    def test_circular_boundaries_share_tangents_and_rotate_rigidly(self):
        boundary = pm.winding_segments(self.d)
        self.assertEqual([s[0] for s in boundary].count('arc'), 8)
        self.assertEqual(len(boundary), 12)
        radii, incoming, outgoing = [], [], []
        rotated = pm.winding_segments(self.d, 37.4)
        for i, seg in enumerate(boundary):
            self.assertEqual(seg[-1], boundary[(i + 1) % len(boundary)][1])
            expected = pm._rot2d(np.array(seg[1:]), 37.4)
            np.testing.assert_allclose(rotated[i][1:], expected, atol=1e-13)
            a, b = np.array(seg[1]), np.array(seg[-1])
            if seg[0] == 'line':
                incoming.append(unit(b - a))
                outgoing.append(unit(b - a))
            else:
                c, radius, sign = arc_geometry(seg)
                radii.append(radius)
                start = unit(a - c)
                end = unit(b - c)
                incoming.append(sign * np.array([-start[1], start[0]]))
                outgoing.append(sign * np.array([-end[1], end[0]]))
        for i, end in enumerate(outgoing):
            np.testing.assert_allclose(end, incoming[(i + 1) % len(incoming)], atol=1e-12)
        np.testing.assert_allclose(sorted(radii),
                                   sorted([self.d.r_out_win, self.d.r_in_win] +
                                          [self.d.r_cap, self.d.r_fo, self.d.r_ri] * 2))

    def test_polygon_consumers_keep_joins_and_requested_deviation(self):
        for ro, ri, n in [(0, 0, 8), (0, 0.41, 10), (0.72, 0, 10), (0.72, 0.41, 12)]:
            d = pm.derive(self.core, pm.Margins(r_fillet_outer=ro, r_round_inner=ri))
            native = pm.winding_segments(d)
            self.assertEqual(len(native), n)
            self.assertEqual(pm.build_outline(d).shape, (2524, 2))
            tolerance = 0.001
            for xy in [pm.build_outline(d, max_sagitta_mm=tolerance),
                       pm._export_outline(d, 100, max_sagitta_mm=tolerance)]:
                if np.array_equal(xy[0], xy[-1]):
                    xy = xy[:-1]
                starts = [int(np.argmin(np.linalg.norm(xy - s[1], axis=1))) for s in native]
                self.assertEqual(starts, sorted(set(starts)))
                midpoints = (xy + np.roll(xy, -1, axis=0)) / 2
                for i, seg in enumerate(native):
                    np.testing.assert_allclose(xy[starts[i]], seg[1], atol=1e-12)
                    end = starts[i + 1] if i + 1 < n else len(xy)
                    if seg[0] == 'line':
                        self.assertEqual(end, starts[i] + 1)
                        continue
                    center, radius, _ = arc_geometry(seg)
                    radii = np.linalg.norm(midpoints[starts[i]:end] - center, axis=1)
                    self.assertLessEqual(max(abs(radii - radius)), tolerance + 1e-12)
        for invalid in (0, -1, np.nan, np.inf):
            with self.assertRaises(ValueError):
                pm.build_outline(self.d, max_sagitta_mm=invalid)

    def test_kicad_turns_keep_native_arcs_and_separate_filled_polygons(self):
        windings = [pm.Winding('P1', 'primary', 2), pm.Winding('S1', 'secondary', 1)]
        stack = pm.Stackup(['P1', 'S1', 'P1'])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'winding.kicad_pcb'
            for sense in ('CW', 'CCW'):
                plan = pm.WindingPlan('transformer', windings, chirality=sense)
                placements, sites, meta = pm.assemble_stack3d(self.d, plan, stack)
                placements.sort(key=lambda pl: pl.layer)
                for export in (pm.export_kicad, pm.export_kicad_testboard):
                    with self.subTest(sense=sense, export=export.__name__):
                        export(path, self.d, plan, stack)
                        board = path.read_text()
                        zones = re.findall(r'^    \(polygon \(pts (.*)\)\)$', board, re.M)
                        fills = re.findall(r'^    \(filled_polygon .* \(pts (.*)\)\)$', board, re.M)
                        self.assertEqual(len(zones), len(placements))
                        self.assertEqual(len(fills), len(placements))
                        terminals = {}
                        if export == pm.export_kicad_testboard:
                            for pin, x, y in re.findall(r'\(pad "(\d+)" thru_hole circle \(at ([-.\d]+) ([-.\d]+)\)', board):
                                terminals[int(pin)] = np.array([float(x), -float(y)])
                        for pl, zone, fill in zip(placements, zones, fills):
                            triplets = np.array([s[1:] for s in pm.winding_segments(self.d, pl.rot_deg)
                                                 if s[0] == 'arc'])
                            for pin, pad in terminals.items():
                                site = sites[pin - 1]
                                turn = 1 if site.kind == 'in' else plan.turns_of(site.winding)
                                if (pl.winding, pl.turn) != (site.winding, turn):
                                    continue
                                # The cap is a semicircle. Elongation translates its
                                # three points along the original outward normal.
                                angle = np.radians(site.angle_deg)
                                start = meta['via_ring_r'] * np.array([np.cos(angle), np.sin(angle)])
                                centers = (triplets[:, 0] + triplets[:, 2]) / 2
                                cap = np.argmin(np.linalg.norm(centers - start, axis=1))
                                np.testing.assert_allclose(centers[cap], start, atol=1e-9)
                                direction = unit(triplets[cap, 1] - centers[cap])
                                length = (pad - start) @ direction
                                self.assertGreater(length, 0)
                                np.testing.assert_allclose(start + length*direction, pad, atol=2e-8, rtol=0)
                                triplets[cap] += length*direction
                            points = re.findall(r'\((?:start|mid|end) ([-\d.]+) ([-\d.]+)\)', zone)
                            points = np.asarray(points, dtype=float).reshape(-1, 3, 2)
                            points[:, :, 1] *= -1  # KiCad Y points down
                            np.testing.assert_allclose(points, triplets, atol=5.1e-7, rtol=0)
                            # With rounded corners every straight edge goes
                            # directly from one arc endpoint to the next.
                            self.assertNotIn('(xy ', zone)
                            self.assertIn('(xy ', fill)
                            self.assertNotIn('(arc ', fill)

    def test_r12_copper_bulges_encode_each_rotated_arc_in_both_senses(self):
        stack = pm.Stackup(['P1', 'S1', 'P1'])
        with tempfile.TemporaryDirectory() as root:
            filename = Path(root) / 'coils.dxf'
            for sense in ('CW', 'CCW'):
                windings = [pm.Winding('P1', 'primary', 2, 1), pm.Winding('S1', 'secondary', 1, 1)]
                plan = pm.WindingPlan('transformer', windings, chirality=sense)
                placements = pm.assemble_stack3d(self.d, plan, stack)[0]
                pm.export_dxf(str(filename), self.d, plan, stack, decimate=8)
                copper = winding_polylines(filename.read_text())
                self.assertEqual(len(copper), len(placements))
                for pl in placements:
                    ring = copper['L%02d_%s' % (pl.layer + 1, pl.winding)]
                    native = pm.winding_segments(self.d, pl.rot_deg)
                    self.assertEqual(len(ring), len(native))
                    bulges = [row[2] for row in ring]
                    self.assertTrue(min(bulges) < -1 and max(bulges) > 1)
                    for i, row in enumerate(ring):
                        a, b = np.array(row[:2]), np.array(ring[(i + 1) % len(ring)][:2])
                        np.testing.assert_allclose(a, native[i][1], rtol=0, atol=6e-10)
                        if native[i][0] == 'arc':
                            dx, dy = b - a
                            through = (a + b) / 2 - row[2] * np.array([-dy, dx]) / 2
                            np.testing.assert_allclose(through, native[i][2], rtol=0, atol=3e-8)
                        else:
                            self.assertEqual(row[2], 0)
            with self.assertRaises(ValueError):
                pm.export_dxf(str(filename), self.d, plan, stack, decimate=0)


if __name__ == '__main__':
    unittest.main()
