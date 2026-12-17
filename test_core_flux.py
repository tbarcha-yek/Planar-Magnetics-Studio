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

    def test_joint_permeance_has_the_correct_limits(self):
        d = self.design
        def solve(cut=0., bond=0.):
            g = build_geometry(d.geometry, d.stack, d.core, d.material, cut, bond)
            self.assertTrue(supports_core_flux(g))
            return core_flux(g)

        contact = solve()
        gap = solve(.30)
        bonded = solve(0., 300.)
        both = solve(.30, 30.)
        self.assertEqual(contact.post_drop, 0.)
        self.assertTrue(0 < gap.post_drop < .5)
        self.assertTrue(0 < bonded.permeance_H < both.permeance_H
                        < gap.permeance_H < contact.permeance_H)
        # The post alone bounds permeance if yoke and leg reluctance
        # vanish. Integrating face flux also checks mm to SI conversion.
        area = np.pi*(self.geometry.pole_radius_mm*.001)**2
        mu0 = 4e-7*np.pi
        self.assertLess(gap.permeance_H, mu0*area/.0003)
        self.assertAlmostEqual(2*gap.post_drop*mu0*area/(gap.permeance_H*.0003),
                               1., delta=.002)
        self.assertFalse(gap.post_z_mm.flags.writeable)
        self.assertTrue(np.all(gap.post_z_mm > gap.z_mm[:gap.first_plate]))

    def test_extremely_short_post_is_well_conditioned(self):
        d = self.design
        cut = d.core.window_total_nom - .001
        g = build_geometry(d.geometry, d.stack, d.core, d.material, cut)
        result = core_flux(g)
        # A limiting geometry for the numerical method, outside the
        # intended design range of the high-permeability approximation.
        self.assertTrue(0. < result.post_drop < .5)
        self.assertTrue(np.isfinite(result.permeance_H))

    def test_joint_symmetry_closure_and_thin_ramp(self):
        from planar_magnetics_return import return_source, window_edges
        from planar_magnetics_core_flux import joint_midplane_mm
        d = self.design
        g = build_geometry(d.geometry, d.stack, d.core, d.material, .004, 6.)
        mid = joint_midplane_mm(g)
        self.assertAlmostEqual(mid, self.geometry.leg_z_mm[1][0]+.003)
        gap = .005  # half of (0.004 + 0.006) mm
        r = g.pole_radius_mm
        offsets = gap*np.array([0., .5, 1., 1.5])
        phi = window_potential(g, "standard", r, mid+offsets)
        np.testing.assert_allclose(phi, -window_potential(g, "standard", r, mid-offsets), atol=1e-13)
        # The exact ramp is narrower than the first air mesh interval.
        # The two equal-width pieces remove the smooth linear background.
        self.assertAlmostEqual(phi[0], 0.)
        self.assertAlmostEqual(2*phi[1], phi[2], places=10)
        self.assertAlmostEqual(2*(phi[1]-2*phi[2]+phi[3]), core_flux(g).post_drop, places=10)
        re, ze = window_edges(g, np.linspace(.002,.012,24), np.linspace(-.001,.004,51))
        b, p = return_source(g, "standard", re, ze)
        self.assertAlmostEqual(b.sum(), 1., places=12)
        self.assertEqual(p, core_permeance_H(g))

    def test_asymmetric_plate_and_air_keep_the_full_domain(self):
        from planar_magnetics_studio import CORE_LIBRARY
        import planar_magnetics_toolkit as pm
        d = self.design
        e = next(v for k, v in CORE_LIBRARY.items() if k.startswith("EIR 23"))
        g = build_geometry(pm.derive(e, pm.Margins()), d.stack, e, d.material, .25, 35.)
        for case in (g, replace(self.geometry, mu_r=1.)):
            self.assertFalse(supports_core_flux(case))
            with self.assertRaises(ValueError):
                core_flux(case)

    def test_eq_pair_separate_cut_and_bond_fine_mesh(self):
        from planar_magnetics_studio import CORE_LIBRARY
        import planar_magnetics_toolkit as pm
        d = self.design
        eq = next(v for k, v in CORE_LIBRARY.items() if k.startswith("EEQ 25"))
        geom = pm.derive(eq, pm.Margins())
        g = build_geometry(geom, d.stack, eq, d.material, .18, 40.)
        self.assertTrue(supports_core_flux(g))
        self.assertAlmostEqual(g.pole_z_mm[1][0]-g.pole_z_mm[0][1], .22)
        self.assertAlmostEqual(g.leg_z_mm[1][0]-g.leg_z_mm[0][1], .04)
        self.assertAlmostEqual(core_permeance_H(g)/core_permeance_H(g, "fine"), 1., delta=.01)
