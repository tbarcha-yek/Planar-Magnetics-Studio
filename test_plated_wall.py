"""Independent field and continuity checks for the plated-cylinder basis."""
import importlib.util
import unittest

import numpy as np


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Wall solves require SciPy")
class PlatedWallTests(unittest.TestCase):
    def test_short_panel_self_field_by_elliptic_integrals(self):
        from scipy.integrate import quad
        from scipy.special import ellipe, ellipkm1
        from planar_magnetics_plating import Panel, _wall_fields

        # Integrate azimuth analytically first, then axial separation.
        # F_j is the angular mean of cos(theta)^j / sqrt(A-B cos(theta)).
        # The last recurrence follows by integrating the derivative of
        # sin(theta)*sqrt(A-B cos(theta)) over one period.
        radius, h = .2325, .0175
        def field(z, j):
            b = 2*radius**2
            a = z*z+b
            d = np.sqrt(a+b)
            f0 = 2*ellipkm1((z/d)**2)/(np.pi*d)
            f1 = (a*f0-2*d*ellipe(2*b/d**2)/np.pi)/b
            f2 = (f0+2*a*f1/b)/3
            return 2*(h-z)*(f0, f1, f2)[j]

        expected = 1.e-10*np.array([quad(field, 0., h, args=(j,), epsabs=1.e-13)[0]
                                    for j in range(3)])
        panel = Panel((0., 0.), ("P", True), 0., h)
        axial, rings = _wall_fields([panel], radius, 8)
        np.testing.assert_allclose(np.diag(axial), expected[[0, 1, 1]], rtol=1.e-6, atol=0.)
        scale = (2*np.pi*radius/h)**2
        np.testing.assert_allclose(np.diag(rings), scale*expected[[1, 2, 2]], rtol=1.e-6, atol=0.)

        # Subdivision preserves a constant axial current and a constant
        # circumferential *density*, hence the different lifting factors.
        n = 20
        split = [Panel(panel.center, panel.owner, j*h/n, (j+1)*h/n) for j in range(n)]
        z, t = _wall_fields(split, radius, 8)
        lift = np.tile(np.eye(3), (n, 1))
        np.testing.assert_allclose(lift.T @ z @ lift, axial, rtol=1.e-10, atol=1.e-24)
        np.testing.assert_allclose(lift.T @ t @ lift/n**2, rings, rtol=1.e-10, atol=1.e-24)

    def test_cylinder_self_symmetry_and_mutual_by_surface_quadrature(self):
        from planar_magnetics_plating import Panel, _wall_fields

        owner = ("P", False)
        panels = (Panel((0., 0.), owner, 0., .35), Panel((1.2, 0.), owner, .1, .6))
        radius = .22
        axial, rings = _wall_fields(panels, radius, 12)
        for gram in (axial, rings):
            np.testing.assert_allclose(gram, gram.T, atol=1.e-23)
            self.assertGreater(np.linalg.eigvalsh(gram)[0], 0.)
            for j in (0, 3):
                block = gram[j:j+3, j:j+3]
                np.testing.assert_allclose(block, np.diag(np.diag(block)), atol=1.e-23)
                self.assertAlmostEqual(block[1, 1]/block[2, 2], 1., places=12)
        # First axial dipole points toward the second barrel, second toward
        # the first barrel's far side. Reflection makes the y coupling zero.
        self.assertGreater(axial[1, 3], 0.)
        self.assertLess(axial[0, 4], 0.)
        self.assertAlmostEqual(axial[0, 5], 0., delta=1.e-23)

        # Direct Neumann integration between distinct walls. Sample height
        # and azimuth independently, without a filament self-distance.
        theta = 2*np.pi*np.arange(40)/40
        normal = np.column_stack((np.cos(theta), np.sin(theta)))
        basis = np.column_stack((np.ones(len(theta)), np.sqrt(2.)*normal))/len(theta)
        nodes, weights = np.polynomial.legendre.leggauss(10)
        a, b = panels
        xy = radius*(normal[:, None, :]-normal[None, :, :]) + np.subtract(a.center, b.center)
        za = a.bottom + a.height*(1+nodes)/2
        zb = b.bottom + b.height*(1+nodes)/2
        r2 = np.sum(xy*xy, axis=-1)
        distance = np.sqrt(r2[:, :, None, None] + (za[:, None]-zb)**2)
        mean = 1.e-10 * (weights @ (1./distance) @ weights)/4
        expected_z = a.height*b.height * (basis.T @ mean @ basis)
        expected_t = (2*np.pi*radius)**2 * (basis.T @ (mean*(normal @ normal.T)) @ basis)
        np.testing.assert_allclose(axial[:3, 3:], expected_z, rtol=1.e-5, atol=1.e-21)
        np.testing.assert_allclose(rings[:3, 3:], expected_t, rtol=1.e-5, atol=1.e-21)

    def test_ring_spectrum_by_direct_tangent_integral(self):
        from planar_magnetics_plating import _ring_spectrum

        centers = np.array([[-.3, .5], [1.2, -.8]])
        k = np.array([0., 0., 4300., 4300., 4300., 16500.])
        angle = np.array([0., np.pi/2, -.7, .33, 1.25, .91])
        counts = np.array([2, 3, 1])
        dk = 800.
        radius = .235
        grid = k, angle, np.array([0, 2, 5]), counts, dk
        radial, transverse = _ring_spectrum(centers, radius, grid)
        # Integrate Cartesian tangent vectors with the plane-wave phase
        # first, then project onto the two spectral directions.
        t = 2*np.pi*np.arange(128)/128
        xy = np.column_stack((np.cos(t), np.sin(t)))
        tangent = np.column_stack((-np.sin(t), np.cos(t)))
        basis = np.column_stack((np.ones(len(t)), np.sqrt(2.)*xy))
        loc = (centers[:, None, :]+radius*xy)*.001
        for j, (wave, a, n) in enumerate(zip(k, angle, np.repeat(counts, counts))):
            unit = np.array([np.cos(a), np.sin(a)])
            phase = np.exp(-1j*wave*(loc @ unit))
            factor = .001*radius*(2*np.pi/len(t))*np.sqrt(1.e-7*dk/n)
            for result, direction in ((radial, unit), (transverse, [-unit[1], unit[0]])):
                direct = factor*((phase*(tangent @ direction)) @ basis)
                np.testing.assert_allclose(result[j], direct.ravel(), rtol=1.e-6, atol=1.e-15)

    def test_sheet_ring_mutual_by_double_height_quadrature(self):
        from planar_magnetics_plating import Panel, _ring_spectrum, magnetic_operators

        owner = ("P", False)
        panels = (Panel((0., 0.), owner, 0., .2), Panel((0., 0.), owner, .2, .4),
                  Panel((1., .2), owner, .8, .95))
        k = np.array([500., 500., 2750., 2750., 2750.])
        grid = k, np.array([.2, .7, -.6, .4, 1.]), np.array([0, 2]), np.array([2, 3]), 500.
        radius = .23
        s = (np.arange(10).reshape(5, 2) - 4) * (1.e-6 + 2.e-6j)
        profile = ("sheet", (s, 1j*s))
        bounds = [(.0005, .00057)]
        _, _, mutual = magnetic_operators(panels, radius, [profile], [slice(0, 6)], grid, bounds, 3)
        x, w = np.polynomial.legendre.leggauss(16)
        w = w/2
        modes = np.array([np.ones_like(x), np.sqrt(3)*x, np.sqrt(5)*(3*x*x-1)/2])
        a, b = bounds[0]
        sheet = (a+b+(b-a)*x)/2
        for index, p in enumerate(panels):
            ring = _ring_spectrum([p.center], radius, grid)
            z = (p.bottom+p.top+p.height*x)*.0005
            decay = np.exp(-k[:, None, None]*abs(z[:, None]-sheet))
            for depth, mode in enumerate(modes):
                weight = w @ decay @ (w*mode)
                expected = sum((r.conj().T @ (weight[:, None]*f)).real
                               for r, f in zip(ring, profile[1]))
                observed = mutual[3*index:3*index+3, 2*depth:2*depth+2]
                np.testing.assert_allclose(observed, expected, rtol=1.e-6, atol=1.e-24)

    def test_uniform_tap_integrates_axial_ramp_and_radial_spreading(self):
        from scipy.sparse import eye
        from planar_magnetics_plating import Panel, _wall_map

        height, radius, wall = .07, .2325, .035
        panel = Panel((0., 0.), ("P", True), 0., height, (0, 0))
        order = 3
        trace = np.array([[[1.], [0.], [0.]]])
        cols, size, q, c, loss, _, _ = _wall_map(
            [panel], eye(order, format="csr"), [trace], [slice(0, order)], order, wall, radius)
        drive = np.eye(size)[0, cols]
        np.testing.assert_allclose(q @ drive, [.5, 0., 0.], atol=1.e-14)
        np.testing.assert_allclose(c @ drive, 0., atol=1.e-14)
        # Unit uniformly distributed tap. Downward axial I rises linearly
        # from zero to one, so its square averages 1/3 across the copper.
        ri, ro = radius-wall/2, radius+wall/2
        area = np.pi*(ro**2-ri**2)
        spread = ((ro**4-ri**4)/4-ri**2*(ro**2-ri**2)+ri**4*np.log(ro/ri))/(ro**2-ri**2)**2
        expected = height/(3*area) + spread/(2*np.pi*height)
        self.assertAlmostEqual(np.sum((loss @ drive)**2), expected, places=12)
        # Odd transfer through depth has no mean injection but flows within
        # the tap. Integral of sqrt(3) (u^2-u) from 0 to 1 is -sqrt(3)/6.
        odd = np.eye(size)[1, cols]
        self.assertAlmostEqual((q @ odd)[0], -np.sqrt(3)/6, places=13)
        expected_odd = height/(10*area) + spread/(2*np.pi*height)
        self.assertAlmostEqual(np.sum((loss @ odd)**2), expected_odd, places=12)

    def test_interturn_shunt_does_not_drive_an_open_stub(self):
        from scipy.sparse import eye
        from planar_magnetics_plating import Panel, _wall_map

        # Feed the lower tap and divert the current into a shunt at the
        # upper tap. No mean current can continue above this junction.
        owner = ("S", False)
        panels = [Panel((0., 0.), owner, a, b, tap) for a, b, tap in
                  [(0., .07, (0, 0)), (.07, .5, ()), (.5, .57, (1, 0)), (.57, .9, ())]]
        trace = np.array([[[1.], [0.], [0.]]])
        cols, size, q, _, _, _, gaps = _wall_map(
            panels, eye(6, format="csr"), [trace, -trace],
            [slice(0, 3), slice(3, 6)], 3, .035, .2325)
        drive = np.eye(size)[0, cols]
        np.testing.assert_allclose((q @ drive)[::3], [.5, 1., 1., 0.], atol=1.e-14)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(np.sum((gaps[0][1] @ drive)**2), .43/(2*np.pi*.035*.2325))

    def test_floating_dipole_closes_through_azimuthal_current(self):
        from scipy.sparse import eye
        from planar_magnetics_plating import Panel, _wall_map

        panel = Panel((0., 0.), ("S", False), 0., .07, (0, 0))
        trace = np.array([[[0.], [.6], [-.8]]])
        cols, size, q, c, _, _, _ = _wall_map(
            [panel], eye(3, format="csr"), [trace], [slice(0, 3)], 3, .035, .2325)
        drive = np.eye(size)[0, cols]
        np.testing.assert_allclose(q @ drive, 0., atol=1.e-14)
        # The divergence around the closed panel must remove exactly the
        # outward sheet current at each azimuth, with both axial ends open.
        t = np.linspace(-np.pi, np.pi, 17)
        normal = np.column_stack((np.cos(t), np.sin(t)))
        derivative = np.column_stack((-np.sin(t), np.cos(t)))
        np.testing.assert_allclose(derivative @ (c @ drive)[1:],
                                   -(normal @ trace[0, 1:, 0])/(2*np.pi), atol=1.e-14)


if __name__ == "__main__":
    unittest.main()
