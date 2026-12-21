"""Board and terminal geometry checks independent of Elmer and Maxwell."""
from dataclasses import replace
from math import pi
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer import FIXTURES
from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_eddy_boundary import _lead_routes
from planar_magnetics_elmer_pcb import PCBMesh, PRESETS, from_design
from planar_magnetics_elmer_pcb_geometry import layout
from planar_magnetics_toolkit import build_outline

try:
    import shapely as sh
    from shapely import constrained_delaunay_triangles
except ImportError:
    sh = None


def design(case="X01", **options):
    d = load_design(FIXTURES / (case+".json"))
    return from_design(d.geometry, d.plan, d.stack, d.core, d.material, 500000., 100., **options)


@unittest.skipUnless(sh, "PCB analysis needs Shapely 2.1 or newer")
class PCBGeometryTests(unittest.TestCase):
    def test_maxwell_wall_and_board_coordinates(self):
        # Independent six-decimal coordinates from Studio v7.30's Series A export.
        pins = {"P1_IN": (-5.201609, -9.814091), "P1_OUT": (5.201609, -9.814091),
                "S1_IN": (2.679983, 10.779184), "S1_OUT": (-2.679983, 10.779184)}
        for case, top, zmin, zmax in (("X01", 1.449, -10.0755, 11.5245),
                                      ("X02", 2.04, -9.78, 11.82)):
            with self.subTest(case=case):
                board = layout(design(case), PRESETS["A"])
                edge = 41.422037
                np.testing.assert_allclose(board.bounds, (-edge, -edge, zmin, edge, edge, zmax),
                                           atol=5.e-7, rtol=0)
                vias = [s for s in board.solids if s.kind == "via"]
                self.assertEqual(len(vias), 32)
                np.testing.assert_allclose(vias[0].shape.centroid.coords[0], (-5.826386, -9.482951),
                                           atol=5.e-7, rtol=0)
                for via in vias:
                    np.testing.assert_allclose([via.low, via.high], [0., top])
                leads = [s for s in board.solids if s.kind.startswith("lead")]
                self.assertEqual([s.label for s in leads], list(pins))
                for pin, start in zip(leads, (0, 16, 20, 28)):
                    np.testing.assert_allclose(pin.shape.centroid.coords[0], pins[pin.label],
                                               atol=5.e-7, rtol=0)
                    np.testing.assert_allclose([pin.low, pin.high], [top, zmax])
                    self.assertAlmostEqual(pin.shape.area, pi*1.02**2)
                    self.assertEqual(pin.kind, "lead_"+pin.label.split("_")[1].lower())
                    self.assertEqual([i for i, v in enumerate(vias) if pin.shape.intersects(v.shape)],
                                     list(range(start, start+4)))
                foils = [s for s in board.solids if s.kind == "foil"]
                layers = [1, 2, 3, 4]+([5, 6, 7, 8] if case == "X01" else [8, 9, 10, 11])
                self.assertEqual([s.label for s in foils], [f"L{i:02d}" for i in layers])
                for s, i in zip(foils, layers):
                    self.assertAlmostEqual(s.high, top-(i-1)*.197)
                    self.assertAlmostEqual(s.high-s.low, .07)

    def test_drilled_pads_contact_only_their_own_chain(self):
        for case in ("X01", "X02"):
            for level in ("A", "D"):
                with self.subTest(case=case, level=level):
                    solids = layout(design(case), PRESETS[level]).solids
                    foils = [s for s in solids if s.kind == "foil"]
                    vias = [s for s in solids if s.kind == "via"]
                    for v in vias:
                        self.assertEqual(len(v.shape.interiors), 1)
                        self.assertAlmostEqual(sh.Polygon(v.shape.exterior).area, pi*.25**2)
                        self.assertAlmostEqual(v.shape.area, pi*(.25**2-.215**2))
                    for f, start in zip(foils, (0, 4, 8, 12, 20, 24, 20, 24)):
                        self.assertEqual(len(f.shape.interiors), 8)
                        for i, v in enumerate(vias):
                            if start <= i < start+8:
                                self.assertEqual(f.port, v.port)
                                self.assertTrue(f.shape.touches(v.shape))
                                self.assertTrue(f.shape.boundary.covers(v.shape.exterior))
                                self.assertTrue(f.shape.disjoint(v.shape.centroid))
                            else:
                                self.assertTrue(f.shape.disjoint(v.shape))

    def test_routed_area_refines_toward_studio_outline(self):
        d = design()
        nominal = sh.Polygon(build_outline(d.d, max_sagitta_mm=1.e-5)).area-8*pi*.25**2
        last_error = .012
        for angular in (24, 48, 72):
            solids = layout(d, PCBMesh(angular=angular)).solids
            error = max(abs(s.shape.area/nominal-1.) for s in solids if s.kind == "foil")
            self.assertLess(error, last_error)
            last_error = error
        self.assertLess(last_error, .0013)

    def test_split_core_and_board_offset(self):
        d = design(gap_mm=.2, t_adh_um=25., pcb_bottom_clearance_mm=.14)
        cores = [s for s in layout(d, PRESETS["A"]).solids if s.kind == "core"]
        self.assertEqual(len(cores), 8)
        lower, upper = cores[:2]
        self.assertAlmostEqual(lower.high, -.14)
        self.assertAlmostEqual(upper.low, 3.2+.025-.14)
        for bottom, top, gap in zip(cores[2::2], cores[3::2], (.225, .025, .025)):
            self.assertAlmostEqual(bottom.low, lower.high)
            self.assertAlmostEqual(top.high, upper.low)
            self.assertAlmostEqual(top.low-bottom.high, gap)
            self.assertTrue(bottom.shape.equals(top.shape))

    def test_single_barrel_and_reversed_winding(self):
        d = design()
        for drill in (.5, None):
            g = replace(d.d, vias_per_site=1, via_drill_mm=drill)
            model = from_design(g, replace(d.plan, chirality="CCW"), d.stack, d.core, d.mat, 500000., 100.)
            solids = layout(model, PRESETS["A"]).solids
            vias = [s for s in solids if s.kind == "via"]
            self.assertEqual(len(vias), 8)
            self.assertTrue(all(len(v.shape.interiors) == int(drill is not None) for v in vias))
            self.assertAlmostEqual(vias[0].shape.centroid.x, 5.201609, places=6)

    def test_empty_plating_and_wrong_terminal_site_are_rejected(self):
        d = design()
        for plating in (0., 250.):
            with self.assertRaisesRegex(ValueError, "plating"):
                layout(replace(d, d=replace(d.d, via_plating_um=plating)), PRESETS["A"])
        routes, *settings = _lead_routes(d.d, d.plan, d.stack, d.core, {})
        # A P1 input pickup on P1's output barrel would bypass all primary turns.
        routes[0] = (*routes[0][:2], *routes[1][2:])
        with patch("planar_magnetics_elmer_pcb_geometry._lead_routes", return_value=(routes, *settings)):
            with self.assertRaisesRegex(ValueError, "P1_IN"):
                layout(d, PRESETS["A"])

    def test_jogged_leads_above_and_below_board(self):
        d = load_design(TRANSFORMER)
        core = replace(d.core, bd_nom=17.)  # Extend yoke over the primary contacts.
        for clearance in (None, core.window_total_nom-d.stack.total_thickness_mm()):
            model = from_design(d.geometry, d.plan, d.stack, core, d.material, 500000., 100.,
                                pcb_bottom_clearance_mm=clearance)
            board = layout(model, PRESETS["A"])
            by_name = {s.label: s for s in board.solids}
            for name in ("P1_IN", "P1_OUT"):
                pickup, strap, pin = [by_name[name+suffix] for suffix in ("_pickup", "_strap", "")]
                self.assertGreater(pickup.shape.intersection(strap.shape).area, 0.)
                self.assertTrue(strap.shape.touches(pin.shape))
                self.assertGreater(strap.shape.intersection(pin.shape).length, 0.)
                if clearance is None:
                    self.assertAlmostEqual(pickup.high, strap.low)
                    self.assertAlmostEqual(pin.high, board.bounds[5])
                else:
                    self.assertAlmostEqual(pickup.low, strap.high)
                    self.assertAlmostEqual(pin.low, board.bounds[2])
                for lead in (pickup, strap, pin):
                    for s in board.solids:
                        if s is not lead and min(lead.high, s.high)-max(lead.low, s.low) > 1.e-8:
                            self.assertAlmostEqual(s.shape.intersection(lead.shape).area, 0.)


if __name__ == "__main__":
    unittest.main()
