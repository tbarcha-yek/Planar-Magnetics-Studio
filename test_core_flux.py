"""Physics checks for the 3D, high-permeability magnetic return."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_air_return import window_potential
from planar_magnetics_core_flux import core_flux, core_permeance_H, supports_core_flux
from planar_magnetics_field_geometry import build_geometry


@unittest.skipUnless(importlib.util.find_spec("scipy"), "3D return requires SciPy")
class CoreFluxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = load_design(TRANSFORMER)
        cls.design = d
        cls.geometry = build_geometry(d.geometry, d.stack, d.core, d.material)

    def test_closed_core_permeance_and_refinement(self):
        g = self.geometry
        result = core_flux(g)
        fine = core_flux(g, "fine")
        self.assertFalse(result.potential.flags.writeable)
        self.assertGreater(np.nanmin(result.potential), 0.)
        self.assertLess(np.nanmax(result.potential), .5)
        self.assertTrue(np.isnan(result.potential[0]).any())
        self.assertTrue(np.all(np.diff(result.z_mm) > 0))
        # Finite yoke reluctance must make P lower than that of the
        # straight post alone. A zero-reluctance yoke is an upper bound.
        post_length = g.pole_z_mm[1][1] - g.pole_z_mm[0][0]
        upper = 4e-7*np.pi*g.mu_r*np.pi*g.pole_radius_mm**2/post_length*1e-3
        self.assertTrue(0 < result.permeance_H < upper)
        self.assertLess(abs(result.permeance_H/fine.permeance_H-1), .005)
        self.assertAlmostEqual(core_permeance_H(replace(g, mu_r=2*g.mu_r)) /
                               result.permeance_H, 2.)

    def test_scale_invariance(self):
        # Homothetic scaling by two doubles area/length everywhere.
        g = self.geometry
        def doubled(points):
            return tuple((x*2, y*2) for x, y in points)
        large = replace(g, pole_radius_mm=g.pole_radius_mm*2,
                        plate_polygon_mm=doubled(g.plate_polygon_mm),
                        one_leg_polygon_mm=doubled(g.one_leg_polygon_mm),
                        leg_z_mm=doubled(g.leg_z_mm), pole_z_mm=doubled(g.pole_z_mm),
                        plate_z_mm=doubled(g.plate_z_mm))
        self.assertAlmostEqual(core_permeance_H(large) / core_permeance_H(g), 2.)

    def test_window_field_symmetry(self):
        g = self.geometry
        joint, ceiling = g.pole_z_mm[1]
        radii = np.linspace(g.pole_radius_mm, g.foil_outer_mm, 15)
        offsets = np.linspace(0., ceiling-joint, 9)[:, None]
        top = window_potential(g, "standard", radii, joint + offsets)
        bottom = window_potential(g, "standard", radii, joint - offsets)
        np.testing.assert_allclose(top, -bottom, atol=1e-12)
        np.testing.assert_allclose(top[0], 0., atol=1e-12)
        self.assertTrue(np.all(np.diff(top, axis=0) > 0))
        self.assertTrue(np.all(np.diff(top[-1]) < 0))
        self.assertLess(top.max(), .5)

    def test_unavailable_for_split_faces(self):
        d = self.design
        for case in ({"gap_mm": .1}, {"t_adh_um": 10}):
            g = build_geometry(d.geometry, d.stack, d.core, d.material, **case)
            self.assertFalse(supports_core_flux(g))
            with self.assertRaises(ValueError):
                core_permeance_H(g)
