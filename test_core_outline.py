"""Real core outline and board cut-out (v7.6). Run next to the app with
python -m unittest -v test_core_outline.

v7.6.1 adds checks of what the Coil screen actually paints: the artists are
read back from the axes and measured, so a drawing that disagrees with the
fit check fails here.

The ferrite legs and the cut-outs around them are checked against geometry
rebuilt here from the catalog numbers, never against the toolkit's own shapes.
"""
import json
import math
import re
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
from matplotlib.path import Path as PlotPath

import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm


def circle_data(start, mid, end):
    """Recover the unique center and signed sweep through three points."""
    a, m, b = np.asarray([start, mid, end], dtype=float)
    u, v = m - a, b - a
    center = a + np.linalg.solve(2 * np.stack([u, v]), [u @ u, v @ v])
    theta = np.arctan2(*((np.stack([a, m, b]) - center).T[::-1]))
    sweep = (theta[2] - theta[0]) % (2 * np.pi)
    if (theta[1] - theta[0]) % (2 * np.pi) > sweep:
        sweep -= 2 * np.pi
    return center, np.linalg.norm(a - center), theta[0], sweep


def sample_part(part, count=1001):
    if part[0] == "line":
        return np.linspace(part[1], part[2], count)
    center, radius, angle, sweep = circle_data(*part[1:])
    theta = np.linspace(angle, angle + sweep, count)
    return center + radius * np.column_stack([np.cos(theta), np.sin(theta)])


def endpoint_tangents(part):
    """Unit velocity at either end, using the actual direction of travel."""
    if part[0] == "line":
        v = np.subtract(part[-1], part[1])
        return [v / np.linalg.norm(v)] * 2
    center, radius, _, sweep = circle_data(*part[1:])
    radial = (np.array([part[1], part[-1]]) - center) / radius
    return np.sign(sweep) * radial[:, ::-1] * [-1, 1]


def minimum_distance(points, part):
    """Exact point-set distance to a bounded line or circular arc."""
    start, end = np.array(part[1]), np.array(part[-1])
    if part[0] == "line":
        chord = end - start
        fraction = np.clip((points - start) @ chord / (chord @ chord), 0, 1)
        nearest = start + fraction[:, None] * chord
        return np.linalg.norm(points - nearest, axis=1).min()
    center, radius, angle, sweep = circle_data(*part[1:])
    rel = points - center
    polar = np.arctan2(rel[:, 1], rel[:, 0])
    on_arc = ((polar - angle) * np.sign(sweep)) % (2 * np.pi) <= abs(sweep)
    ends = np.minimum(np.linalg.norm(points - start, axis=1),
                      np.linalg.norm(points - end, axis=1))
    return np.where(on_arc, np.abs(np.linalg.norm(rel, axis=1) - radius), ends).min()


def leg_polygon(hx, hy, R, c_half, ro, rt, n=4000):
    """Right-hand ferrite leg, counter-clockwise, written out from the drawing:
    outside face, outside corner, long side, tip corner, tip flat, window arc."""
    def arc(cx, cy, r, a0, a1):
        if r <= 0:
            return [(cx, cy)]
        k = max(2, int(abs(a1 - a0) / (2 * math.pi) * n))
        return [(cx + r * math.cos(a0 + (a1 - a0) * i / k),
                 cy + r * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]
    yc = hy - rt
    pts = [(hx, -(hy - ro)), (hx, hy - ro)] + arc(hx - ro, hy - ro, ro, 0.0, math.pi / 2)
    if c_half is not None and math.sqrt(R * R - c_half * c_half) < yc:
        yj = math.sqrt(R * R - c_half * c_half)
        aj = math.atan2(yj, c_half)
        pts += arc(c_half + rt, yc, rt, math.pi / 2, math.pi) + [(c_half, yj)]
        pts += arc(0, 0, R, aj, -aj) + [(c_half, -yc)]
        pts += arc(c_half + rt, -yc, rt, math.pi, 1.5 * math.pi)
    else:
        xc = math.sqrt((R + rt) ** 2 - yc ** 2)
        a = math.atan2(yc, xc)
        pts += arc(xc, yc, rt, math.pi / 2, math.pi + a) + arc(0, 0, R, a, -a)
        pts += arc(xc, -yc, rt, math.pi - a, 1.5 * math.pi)
    return np.array(pts + arc(hx - ro, -(hy - ro), ro, 1.5 * math.pi, 2 * math.pi))


def polygon_area(points):
    x, y = points[:, 0], points[:, 1]
    return abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) / 2


def dxf_slot_parts(source):
    # R12 slots are closed POLYLINEs on the same layer as the board perimeter.
    tokens = iter(source.splitlines())
    entities = []
    for code, val in zip(tokens, tokens):
        key = int(code)
        if key == 0:
            entities.append({"kind": val})
        elif entities:
            entities[-1][key] = val
    result = []
    vertices = None
    for entity in entities:
        kind = entity["kind"]
        if kind == "POLYLINE" and entity.get(8) == "PCB_OUTLINE":
            assert int(entity[70]) & 1, "open DXF board contour"
            vertices = []
        elif kind == "VERTEX" and vertices is not None:
            vertices.append((np.array([float(entity[10]), float(entity[20])]),
                             float(entity.get(42, 0))))
        elif kind == "SEQEND" and vertices is not None:
            if any(bulge != 0 for _, bulge in vertices):
                for i, (start, bulge) in enumerate(vertices):
                    end = vertices[(i + 1) % len(vertices)][0]
                    if bulge:
                        dx, dy = end - start
                        mid = (start + end + bulge * np.array([dy, -dx])) / 2
                        result.append(("arc", start, mid, end))
                    else:
                        result.append(("line", start, end))
            vertices = None
    return result


def kicad_slot_parts(board):
    # Parse just the native graphics records, permitting line wraps in an object.
    result = []
    for start in re.finditer(r"\(gr_(line|arc)\b", board):
        depth = 1
        end = start.end()
        while depth:
            ch = board[end]
            depth += (ch == "(") - (ch == ")")
            end += 1
        item = board[start.start():end]
        if not re.search(r'\(layer\s+"Edge\.Cuts"\)', item):
            continue
        fields = re.findall(r"\((?:start|mid|end)\s+([^\s)]+)\s+([^\s)]+)\)", item)
        result.append((start[1], *(np.array([float(x), -float(y)]) for x, y in fields)))
    return result


# v7.5.0 limiting via-pad angles on ER23/3.6/13 (sharp slot), slit 0.6 and 0.3 mm
V75_LOW_06, V75_LOW_03 = 41.955391, 43.446381


def legacy(core):
    """The same core as v7.5 modelled it: sharp corners, window arc to the leg edge."""
    return replace(core, c_nom=None, c_mmc=None, r_outer=0.0, r_tip=0.0,
                   cutout_radius_rec=None)


class CoreOutlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = studio.CORE_LIBRARY["ER23/3.6/13"]
        cls.margins = pm.Margins()
        cls.plan = pm.WindingPlan("transformer", [
            pm.Winding("P1", "primary", 5), pm.Winding("S1", "secondary", 2, 2)])
        cls.stack = pm.Stackup(["P1", "S1", "P1", "S1", "P1", "S1", "P1", "S1", "P1"])

    def segments(self, d, side=1):
        return pm._slot_segments(pm.pcb_geometry(d, {"via_ring_r": pm.via_ring_r(d)}), side)

    def assert_same_parts(self, expected, actual, tolerance):
        # Closed contours can legally start anywhere and be traversed in either direction.
        remaining = list(actual)
        for kind, *expected_points in expected:
            for i, (candidate, *points) in enumerate(remaining):
                if kind == candidate and any(np.allclose(expected_points, p, rtol=0, atol=tolerance)
                                             for p in (points, points[::-1])):
                    remaining.pop(i)
                    break
            else:
                self.fail(f"Missing {kind} through {expected_points}")
        self.assertEqual(len(remaining), 0, "unexpected or duplicated contour primitives")

    # ---- catalog -------------------------------------------------------------
    def test_catalog_carries_plan_view_detail_for_every_core(self):
        self.assertEqual(len(studio.CORE_LIBRARY), 21)
        for name, entry in studio.CORE_JSON_LIBRARY.items():
            with self.subTest(core=name):
                footprint, core = entry["footprint"], studio.CORE_LIBRARY[name]
                self.assertIn(entry["manufacturer"], ("Ferroxcube", "TDK"))
                opening, radii = footprint["c"], footprint["corner_radius"]
                self.assertIn(opening["basis"], ("datasheet", "same shape, other maker", "assumed"))
                self.assertIn(radii["basis"], ("datasheet", "same shape, other maker", "assumed"))
                self.assertTrue(opening["source"] and radii["source"])
                self.assertGreater(min(radii["outer"], radii["tip"]), 0)
                if opening["nom"] is None:
                    self.assertIsNone(core.c)
                else:
                    self.assertLessEqual(opening["mmc"], opening["nom"])
                    self.assertLess(footprint["din"]["mmc"], opening["mmc"])
                    self.assertLess(opening["mmc"], footprint["dout"]["mmc"])
                    self.assertEqual(core.c, opening["mmc"])
                self.assertTrue(entry["datasheet"]["dimensions_mm"])
                self.assertTrue(entry["datasheet"]["sources"])
                # every core still produces a board at the default margins
                self.assertTrue(pm.derive(core, pm.Margins()).core_fit_ok)

    def test_datasheet_values_of_the_platform_core(self):
        footprint = studio.CORE_JSON_LIBRARY["ER23/3.6/13"]["footprint"]
        self.assertEqual((footprint["c"]["nom"], footprint["c"]["mmc"]), (17.5, 17.5))
        self.assertEqual(footprint["c"]["basis"], "datasheet")
        self.assertEqual((footprint["corner_radius"]["outer"], footprint["corner_radius"]["tip"]),
                         (0.8, 0.8))
        recommended = footprint["recommended_cutout"]
        self.assertEqual(recommended["corner_radius_max"], 0.6)
        # a 0.20 mm global margin reproduces the maker's recommended cut-out
        d = pm.derive(self.core, pm.Margins(**{k: 0.2 for k in studio.CUTOUT_FIELDS}))
        self.assertAlmostEqual(d.a_pcb, recommended["overall_length_min"])
        self.assertAlmostEqual(d.bd_pcb, recommended["slot_height_min"])
        self.assertAlmostEqual(d.dout_pcb, recommended["window_diameter_max"])
        self.assertAlmostEqual(d.c_pcb, recommended["leg_opening_max"])
        self.assertEqual(d.slot_radius_mm, recommended["corner_radius_max"])

    def test_mating_area_is_the_area_of_the_real_legs(self):
        for name, entry in studio.CORE_JSON_LIBRARY.items():
            with self.subTest(core=name):
                core = studio.CORE_LIBRARY[name]
                frame = pm.core_leg_frame(core, mmc=False)
                if name.startswith("EIQ 20"):       # the EQ half is narrower than its plate
                    frame["slot_x_out"] = 10.0
                drawn = 2 * polygon_area(pm._slot_outline(frame, 1, max_sagitta_mm=1e-5))
                self.assertAlmostEqual(drawn, entry["assembly"]["outer_legs_area_mm2"], delta=0.02)
        # the built-in core (used when the catalog file is missing) carries the same area
        built_in = pm.CoreDims()
        drawn = 2 * polygon_area(pm._slot_outline(pm.core_leg_frame(built_in, mmc=False), 1,
                                                  max_sagitta_mm=1e-5))
        self.assertAlmostEqual(built_in.outer_legs_area_mm2, drawn, delta=0.02)
        # with its listed opening the EQ 20 legs are the minimum cross-section the sheet quotes
        eq20 = next(e for n, e in studio.CORE_JSON_LIBRARY.items() if n.startswith("EEQ 20"))
        self.assertAlmostEqual(eq20["assembly"]["outer_legs_area_mm2"],
                               eq20["effective_parameters"]["A_min_mm2"], delta=0.6)

    # ---- outline and cut-out ---------------------------------------------------
    def test_core_outline_matches_the_drawing(self):
        legs, pole, hy, hx = pm.core_outline_mmc(self.core)
        self.assertEqual((pole, hy, hx), (4.1, 6.375, 11.825))
        expected = leg_polygon(11.825, 6.375, 9.9, 8.75, 0.8, 0.8)
        self.assertAlmostEqual(polygon_area(legs[0]), polygon_area(expected), delta=0.01)
        np.testing.assert_allclose(legs[1] * [-1, 1], legs[0], atol=1e-12)
        self.assertAlmostEqual(legs[0][:, 0].min(), 8.75, places=9)       # tip flat at C/2
        path = PlotPath(np.vstack([expected, expected[0]]))
        inside = path.contains_points(legs[0], radius=1e-6)
        self.assertTrue(inside.all())
        # the nominal part and a sharp override
        nominal = pm.core_outline_mmc(self.core, mmc=False)[0][0]
        self.assertAlmostEqual(nominal[:, 0].max(), 11.6, places=9)
        sharp = pm.core_outline_mmc(self.core, r_corner=0)[0][0]
        self.assertTrue(any(np.allclose(p, (11.825, 6.375)) for p in sharp))

    # ---- what the Coil screen paints (v7.6.1) -------------------------------------
    def painted(self, core, margins=None):
        """Ferrite legs, plate outline and leg cut-outs exactly as render_axes paints them."""
        from matplotlib.figure import Figure
        d = pm.derive(core, margins or pm.Margins())
        ax = Figure().subplots()
        pm.render_axes(ax, d, pm.build_outline(d), core=core, annotate=False, show_pcb=True)
        one_side = lambda xy: xy[:, 0].min() > 0 or xy[:, 0].max() < 0
        legs = [p.get_xy() for p in ax.patches
                if p.get_hatch() == "///" and one_side(p.get_xy())]
        lines = [(line, np.column_stack(line.get_data())) for line in ax.lines]
        cuts = [xy for line, xy in lines if line.get_color() == "#65AA86" and one_side(xy)]
        plate = [xy for line, xy in lines
                 if line.get_linestyle() == ":" and line.get_color() == "0.25"]
        by_side = lambda shapes: sorted(shapes, key=lambda xy: xy[:, 0].mean())
        return d, by_side(legs), by_side(cuts), plate

    @staticmethod
    def painted_gap(leg, cut, step=0.01):
        """Smallest distance from the painted ferrite outline to the painted cut-out."""
        ring = np.vstack([leg, leg[:1]])
        pieces = [np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / step) + 1))
                  for a, b in zip(ring[:-1], ring[1:])]
        points = np.vstack(pieces)
        a, b = cut[:-1], cut[1:]
        keep = np.linalg.norm(b - a, axis=1) > 0
        a, chord = a[keep], (b - a)[keep]
        rel = points[:, None, :] - a[None, :, :]
        fraction = np.clip((rel * chord).sum(-1) / (chord * chord).sum(-1), 0, 1)
        return np.linalg.norm(rel - fraction[..., None] * chord, axis=-1).min()

    def test_coil_drawing_paints_the_real_ferrite_inside_the_cutout(self):
        # v7.6.0 painted sharp leg corners here, which crossed the radiused cut-out.
        for name, core in studio.CORE_LIBRARY.items():
            with self.subTest(core=name):
                d, legs, cuts, plate = self.painted(core)
                self.assertEqual((len(legs), len(cuts), len(plate)), (2, 2, 1))
                hx, hy = core.a / 2, core.bd / 2
                expected = polygon_area(leg_polygon(
                    hx, hy, core.dout / 2, None if core.c is None else core.c / 2,
                    core.r_outer, core.r_tip))
                for leg, cut in zip(legs, cuts):
                    self.assertAlmostEqual(polygon_area(leg), expected, delta=0.01)
                    self.assertTrue(PlotPath(cut).contains_points(leg).all(),
                                    "the painted ferrite crosses the painted cut-out")
                    self.assertAlmostEqual(self.painted_gap(leg, cut),
                                           d.core_fit_clearance_mm, delta=0.004)
                outline = plate[0]
                np.testing.assert_allclose(np.abs(outline).max(axis=0), [hx, hy], atol=1e-9)
                self.assertAlmostEqual(np.linalg.norm(np.abs(outline) - [hx, hy], axis=1).min(),
                                       (math.sqrt(2) - 1) * core.r_outer, delta=0.01)

    def test_coil_drawing_shows_the_same_shortfall_the_fit_reports(self):
        # an oversize cut-out radius brings the corner closer than the faces
        for radius in (0.6, 0.9, 0.95, 1.0):
            with self.subTest(radius=radius):
                d, legs, cuts, _ = self.painted(self.core, replace(self.margins,
                                                                   slot_radius_mm=radius))
                for leg, cut in zip(legs, cuts):
                    self.assertTrue(PlotPath(cut).contains_points(leg).all())
                    self.assertAlmostEqual(self.painted_gap(leg, cut),
                                           d.core_fit_clearance_mm, delta=0.004)
        # a sharp core keeps its sharp picture
        d, legs, cuts, plate = self.painted(legacy(self.core),
                                            replace(self.margins, slot_radius_mm=0.0))
        self.assertTrue(any(np.allclose(p, (11.825, 6.375)) for p in legs[1]))
        self.assertEqual(len(plate[0]), 5)

    def test_cutout_radii_joins_and_symmetry(self):
        d = pm.derive(self.core, self.margins)
        self.assertEqual((d.bd_pcb, d.c_pcb), (12.9, 17.35))
        self.assertEqual((d.slot_radius_mm, d.slot_radius_basis), (0.6, "datasheet cut-out"))
        sides = [self.segments(d, sign) for sign in (1, -1)]
        junction = math.atan2(math.sqrt((d.dout_pcb / 2) ** 2 - (d.c_pcb / 2) ** 2), d.c_pcb / 2)
        for parts in sides:
            radii = sorted(circle_data(*p[1:])[1] for p in parts if p[0] == "arc")
            np.testing.assert_allclose(radii, [0.6] * 4 + [d.dout_pcb / 2], atol=1e-9)
            turns = []
            for first, second in zip(parts, parts[1:] + parts[:1]):
                np.testing.assert_allclose(first[-1], second[1], rtol=0, atol=1e-9)
                a, b = endpoint_tangents(first)[-1], endpoint_tangents(second)[0]
                turns.append(abs(math.atan2(a[0] * b[1] - a[1] * b[0], a @ b)))
            # tangent everywhere except where each tip flat meets the window arc
            kinks = sorted(t for t in turns if t > 1e-7)
            np.testing.assert_allclose(kinks, [junction, junction], atol=1e-9)
            flats = [p for p in parts if p[0] == "line" and abs(abs(p[1][0]) - d.c_pcb / 2) < 1e-9
                     and abs(abs(p[2][0]) - d.c_pcb / 2) < 1e-9]
            self.assertEqual(len(flats), 2)
        reflected = [(kind, *(np.asarray(p) * [-1, 1] for p in pts))
                     for kind, *pts in sides[0]]
        self.assert_same_parts(reflected, sides[1], 1e-9)

    def test_fit_to_real_mmc_core_including_unequal_margins(self):
        unequal = replace(self.margins, pcb2core_a=.40, pcb2core_bd=.22, pcb2core_dout=.10,
                          pcb2core_c=.30)
        for margins in (self.margins, unequal, replace(self.margins, slot_radius_mm=0.0),
                        replace(self.margins, slot_radius_mm=0.85)):
            with self.subTest(margins=margins):
                d = pm.derive(self.core, margins)
                points = np.concatenate([sample_part(p)[:-1] for p in self.segments(d)])
                core = leg_polygon(self.core.a / 2, self.core.bd / 2, self.core.dout / 2,
                                   self.core.c / 2, 0.8, 0.8)
                self.assertTrue(PlotPath(np.vstack([points, points[0]])).contains_points(core).all())
                # independent dense sampling of both boundaries
                distance = min(np.min(np.hypot(*(points - point).T)) for point in core[::5])
                target = min(margins.pcb2core_a, margins.pcb2core_bd, margins.pcb2core_dout,
                             margins.pcb2core_c) / 2
                self.assertAlmostEqual(d.core_fit_target_mm, target, places=9)
                self.assertAlmostEqual(distance, d.core_fit_clearance_mm, delta=3e-4)
                self.assertTrue(d.core_fit_ok)
                # the cut-out is exactly the entered one: no growth for the corner radius
                self.assertAlmostEqual(d.bd_pcb, self.core.bd + margins.pcb2core_bd, places=12)
                self.assertAlmostEqual(d.a_pcb, self.core.a + margins.pcb2core_a, places=12)
                self.assertAlmostEqual(d.dout_pcb, self.core.dout - margins.pcb2core_dout, places=12)
                self.assertAlmostEqual(d.c_pcb, self.core.c - margins.pcb2core_c, places=12)

    def test_corner_gap_follows_the_radius_formula(self):
        t = self.margins.pcb2core_bd / 2
        r_core = 0.8
        # middle of the ferrite's upper outside corner arc, from the drawing
        middle = np.array([[self.core.a / 2 - r_core * (1 - math.sqrt(0.5)),
                            self.core.bd / 2 - r_core * (1 - math.sqrt(0.5))]])
        for radius in (0.0, 0.3, 0.6, 0.8, 0.86, 0.95, 1.0):
            with self.subTest(radius=radius):
                d = pm.derive(self.core, replace(self.margins, slot_radius_mm=radius))
                measured = pm._point_slot_distance(pm._route_frame(d), middle)[0][0]
                # diagonal gap between the two corner arcs; a cut-out corner
                # sharper than this point's reach leaves the faces nearest
                diagonal = math.sqrt(2) * t + (math.sqrt(2) - 1) * (r_core - radius)
                to_faces = t + (1 - math.sqrt(0.5)) * r_core
                self.assertAlmostEqual(measured, min(diagonal, to_faces), places=9)
                if radius < r_core + t:
                    # the corner is more open than the faces, which set the fit
                    self.assertGreater(measured, t)
                    self.assertAlmostEqual(d.core_fit_clearance_mm, t, places=9)
                    self.assertTrue(d.core_fit_ok)
                    self.assertNotIn("corner", d.core_fit_at)
                else:
                    self.assertAlmostEqual(d.core_fit_clearance_mm, diagonal, places=5)
                    self.assertIn("corner", d.core_fit_at)
                    self.assertFalse(d.core_fit_ok)

    def test_oversize_radius_is_reported_as_interference(self):
        with self.assertRaisesRegex(ValueError, r"intersects the MMC ferrite at the .*corner"):
            pm.derive(self.core, replace(self.margins, slot_radius_mm=1.3))
        tiny = next(c for n, c in studio.CORE_LIBRARY.items() if n.startswith("EER 9.5"))
        with self.assertRaisesRegex(ValueError, r"(?i)radius|corner|fillet"):
            pm.derive(tiny, replace(self.margins, slot_radius_mm=2.0))

    def test_automatic_corner_radius(self):
        self.assertIsNone(pm.Margins().slot_radius_mm)
        self.assertFalse(hasattr(pm.Margins(), "slot_height_mode"))
        self.assertEqual(pm.cutout_corner_radius(self.core, self.margins), (0.6, "datasheet cut-out"))
        self.assertEqual(pm.cutout_corner_radius(self.core, replace(self.margins, slot_radius_mm=.5)),
                         (0.5, "entered"))
        er25 = next(c for n, c in studio.CORE_LIBRARY.items() if n.startswith("EER 25"))
        self.assertEqual(pm.cutout_corner_radius(er25, self.margins), (0.8, "core radius - 0.2 mm"))
        # R0.3 assumed leg tips: the 0.2 mm step would ask for R0.10, which
        # no router leaves, so the radius is held at the 0.25 mm minimum.
        eq20 = next(c for n, c in studio.CORE_LIBRARY.items() if n.startswith("EEQ 20"))
        self.assertEqual(pm.cutout_corner_radius(eq20, self.margins),
                         (0.25, "router minimum"))
        self.assertEqual(pm.cutout_corner_radius(replace(eq20, r_tip=0.15), self.margins),
                         (0.15, "core radius"))
        self.assertEqual(pm.cutout_corner_radius(legacy(self.core), self.margins),
                         (0.0, "core radius"))

    def test_automatic_radius_is_routable_and_fits_every_catalog_core(self):
        for name, core in studio.CORE_LIBRARY.items():
            with self.subTest(core=name):
                radius, basis = pm.cutout_corner_radius(core, pm.Margins())
                self.assertGreaterEqual(radius, pm.ROUTED_CORNER_MIN_MM)
                self.assertLessEqual(radius, min(core.r_outer, core.r_tip) + 1e-9)
                d = pm.derive(core, pm.Margins())
                self.assertEqual((d.slot_radius_mm, d.slot_radius_basis), (radius, basis))
                self.assertTrue(d.core_fit_ok)
                self.assertAlmostEqual(d.core_fit_clearance_mm, d.core_fit_target_mm, places=4)
                self.assertNotIn("corner", d.core_fit_at)

    def test_core_without_a_leg_opening(self):
        core = studio.CORE_LIBRARY["ER14.5/3/7"]
        self.assertIsNone(core.c)
        d = pm.derive(core, self.margins)
        self.assertIsNone(d.c_pcb)
        parts = self.segments(d)
        self.assertEqual(sum(p[0] == "arc" for p in parts), 5)
        for first, second in zip(parts, parts[1:] + parts[:1]):       # tangent all the way round
            np.testing.assert_allclose(endpoint_tangents(first)[-1],
                                       endpoint_tangents(second)[0], atol=1e-9)
        self.assertTrue(d.core_fit_ok)
        self.assertAlmostEqual(d.core_fit_target_mm, 0.075)

    # ---- via ring ----------------------------------------------------------------
    def test_board_arc_of_the_via_ring(self):
        d = pm.derive(self.core, self.margins)
        low = pm.slot_margin_deg(d)
        self.assertAlmostEqual(low, 41.3474, places=3)
        self.assertEqual(pm.slot_free_arc(d, "secondary"), (low, 180 - low))
        # a pad at the limit just touches the cut-out; one degree inside it is clear
        self.assertAlmostEqual(pm.pad_slot_margin_mm(d, low), 0.0, places=6)
        self.assertGreater(pm.pad_slot_margin_mm(d, low + 1), 0.0)
        self.assertLess(pm.pad_slot_margin_mm(d, low - 1), 0.0)

    def test_sharp_legacy_core_reproduces_v75(self):
        old = legacy(self.core)
        for spacing, low in ((0.6, V75_LOW_06), (0.3, V75_LOW_03)):
            d = pm.derive(old, pm.Margins(cu2cu=spacing, slot_radius_mm=0.0))
            self.assertAlmostEqual(pm.slot_margin_deg(d), low, places=5)
        # v7.5 pinned these copper-to-slot clearances for the 5T:2T example
        for radius, clearance in ((0.0, .28452), (.05, .29845), (0.0, .28452)):
            d = pm.derive(old, pm.Margins(cu2cu=0.6, slot_radius_mm=radius))
            _, _, solved = pm.assemble_stack3d(d, self.plan, self.stack)
            self.assertAlmostEqual(solved["pcb_edge_clearance_mm"], clearance, delta=.0002)

    def test_five_to_two_winding_and_via_artwork(self):
        d = pm.derive(self.core, self.margins)
        turns, vias, solved = pm.assemble_stack3d(d, self.plan, self.stack)
        self.assertEqual(len(turns), 9)
        self.assertTrue(solved["pcb_edge_ok"])
        self.assertAlmostEqual(solved["pcb_edge_clearance_mm"], .300, delta=.0001)
        copper = np.concatenate([pm._rot2d(pm.build_outline(d), turn.rot_deg) for turn in turns])
        measured = min(minimum_distance(copper, part)
                       for side in (1, -1) for part in self.segments(d, side))
        self.assertAlmostEqual(measured, solved["pcb_edge_clearance_mm"], delta=.0001)
        # the winding artwork itself does not depend on the leg detail
        np.testing.assert_array_equal(
            pm.build_outline(d), pm.build_outline(pm.derive(legacy(self.core),
                                                            replace(self.margins, slot_radius_mm=0.0))))

    def test_two_secondaries_now_keep_the_copper_setback(self):
        # v7.5 warned "1 clearance below target" for 5T + 2T + 2T; the board
        # beside the leg tips restores the full setback.
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 5),
                                              pm.Winding("S1", "secondary", 2),
                                              pm.Winding("S2", "secondary", 2)])
        stack = pm.Stackup(["P1"] * 5 + ["S1"] * 2 + ["S2"] * 2)
        for spacing in (0.3, 0.6):
            d = pm.derive(self.core, replace(self.margins, cu2cu=spacing))
            _, _, solved = pm.assemble_stack3d(d, plan, stack)
            self.assertTrue(solved["pcb_edge_ok"])
            self.assertAlmostEqual(solved["pcb_edge_clearance_mm"], .300, delta=.0005)

    # ---- settings ------------------------------------------------------------------
    def test_settings_from_earlier_versions_upgrade(self):
        raw = {name: val for name, val in asdict(pm.Margins(cu2cu=0.6)).items()
               if name not in ("slot_radius_mm", "pcb_h_tol", "pcb2core_c", "conformal_coated")}
        first = studio._margins_from_fields(dict(raw), settings_version=1)
        self.assertIsNone(first.slot_radius_mm)
        self.assertEqual(first.pcb2core_c, first.pcb2core_dout)
        self.assertFalse(first.conformal_coated)                      # 0.6 mm = uncoated spacing
        second = studio._margins_from_fields(
            dict(raw, cu2cu=0.3, slot_radius_mm=0.5, slot_height_mode="maintain_fit"),
            settings_version=2)
        self.assertEqual(second.slot_radius_mm, 0.5)
        self.assertTrue(second.conformal_coated)
        upgraded = studio._margin_fields_upgraded(
            dict(raw, slot_radius_mm=0.5, slot_height_mode="maintain_fit"), 2)
        self.assertTrue(upgraded["pcb2core_use_global"])
        self.assertEqual(upgraded["pcb2core_global"], 0.15)
        self.assertNotIn("slot_height_mode", upgraded)
        split = studio._margin_fields_upgraded(
            dict(raw, pcb2core_a=0.4, slot_radius_mm=0.5, slot_height_mode="as_entered"), 2)
        self.assertFalse(split["pcb2core_use_global"])
        for version, bad in ((1, dict(raw, slot_radius_mm=0.5)),
                             (2, dict(raw, slot_radius_mm=0.5)),
                             (2, dict(raw, slot_radius_mm=0.5, slot_height_mode="maintain_fit",
                                      conformal_coated=True))):
            with self.subTest(version=version), self.assertRaises(ValueError):
                studio._margins_from_fields(bad, settings_version=version)

    def test_current_settings_round_trip_and_global_margin(self):
        fields = {name: getattr(pm.Margins(), name) for name in
                  [n for n, _, _ in studio.MARGIN_FIELDS] + [n for n, _ in studio.OPTIONAL_FIELDS]}
        fields.update(pcb2core_use_global=True, pcb2core_global=0.15, conformal_coated=True)
        restored = studio._margins_from_fields(json.loads(json.dumps(fields)), settings_version=3)
        self.assertEqual(restored, pm.Margins())
        # Global on: the shared value wins over whatever the five fields hold
        shared = studio._margins_from_fields(dict(fields, pcb2core_global=0.25, pcb2core_c=0.9),
                                             settings_version=3)
        self.assertEqual([getattr(shared, n) for n in studio.CUTOUT_FIELDS], [0.25] * 5)
        local = studio._margins_from_fields(
            dict(fields, pcb2core_use_global=False, pcb2core_c=0.4), settings_version=3)
        self.assertEqual((local.pcb2core_c, local.pcb2core_bd), (0.4, 0.15))
        with self.assertRaises(ValueError):
            studio._margins_from_fields(dict(fields, conformal_coated="yes"), settings_version=3)
        with self.assertRaises(ValueError):
            studio._margins_from_fields(dict(fields, slot_height_mode="maintain_fit"),
                                        settings_version=3)
        self.assertEqual(studio.SETTINGS_VERSION, 3)
        self.assertEqual((pm.Margins().cu2cu, pm.Margins().conformal_coated), (0.3, True))

    def test_manufacturer_list_filters_the_cores(self):
        self.assertEqual(studio._core_makers(), ["Ferroxcube", "TDK"])
        self.assertEqual(studio._cores_of("Ferroxcube"),
                         ["ER23/3.6/13", "ER11/2.5/6", "ER14.5/3/7", "ER18/3.2/10"])
        self.assertEqual(len(studio._cores_of("TDK")), 17)
        note, check = studio._core_outline_note("ER23/3.6/13")
        self.assertIn("17.5 mm (datasheet)", note)
        self.assertFalse(check)
        self.assertTrue(studio._core_outline_note(studio._cores_of("TDK")[-1])[1])   # ER 32: assumed

    # ---- exports -------------------------------------------------------------------
    def test_native_kicad_and_dxf_profiles(self):
        d = pm.derive(self.core, self.margins)
        expected = self.segments(d) + self.segments(d, -1)
        with tempfile.TemporaryDirectory() as folder:
            board, drawing = Path(folder) / "test.kicad_pcb", Path(folder) / "test.dxf"
            pm.export_kicad(board, d, self.plan, self.stack)
            pm.export_dxf(drawing, d, self.plan, self.stack)
            self.assert_same_parts(expected, kicad_slot_parts(board.read_text(encoding="utf-8")), 2e-6)
            self.assert_same_parts(expected, dxf_slot_parts(drawing.read_text(encoding="utf-8")), 3e-6)

    def test_maxwell_core_is_built_from_the_real_outline(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "core.py"
            pm.export_maxwell_script(script, pm.derive(self.core, self.margins), self.plan,
                                     self.stack, core=self.core, gap_mm=0.0)
            source = script.read_text(encoding="utf-8")
        compile(source, "core.py", "exec")
        self.assertNotIn("WINTOOL", source)
        self.assertIn("leg-tip flats 17.500 mm apart; corner radii 0.80 / 0.80 mm", source)
        for name in ("CORE_BOT", "CORE_TOP", "LEG_BOT_R", "LEG_BOT_L", "LEG_TOP_R", "LEG_TOP_L"):
            self.assertRegex(source, r"CreatePolyline\(.*\n.*\"Name:=\", \"%s\"" % name)
        self.assertIn('"CORE_BOT,POLE_BOT,LEG_BOT_R,LEG_BOT_L"', source)


if __name__ == "__main__":
    unittest.main()
