"""Reference integrals for vertical-current magnetic energy and cylinder linkage."""
import importlib.util
import unittest
from types import SimpleNamespace

import numpy as np


def _primitive(u):
    """Bottom-referenced integrals of the first three nonconstant depth modes."""
    return (u*(u-1))[:, None]*np.stack([np.sqrt(3)*np.ones_like(u),
                                         np.sqrt(5)*(2*u-1),
                                         np.sqrt(7)*(5*u*u-5*u+1)], axis=1)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class VerticalFieldTests(unittest.TestCase):
    def test_vertical_spectrum_cell_location_and_area(self):
        from planar_magnetics_sheet_field import _polar_grid
        from planar_magnetics_transverse_field import vertical_spectrum

        pitch = .16e-3
        coords = np.arange(-15, 16)*.16 + .13
        grid = _polar_grid(coords, pitch)
        k, theta, starts, counts, dk = grid
        density = np.zeros((31, 31, 1))
        density[15, 15, 0] = 1/pitch**2
        kx, ky = k*np.cos(theta), k*np.sin(theta)
        exact = (np.exp(-1j*(kx + ky)*.13e-3)*np.sqrt(1.e-7*dk/np.repeat(counts, counts))
                 * np.sinc(kx*pitch/(2*np.pi))*np.sinc(ky*pitch/(2*np.pi)))
        actual = vertical_spectrum(coords, density, pitch, grid)
        np.testing.assert_allclose(actual[:, 0], exact, rtol=5e-7, atol=0.)

    def test_depth_coupling_and_signed_cylinder_harmonics(self):
        from planar_magnetics_plating import Panel
        from planar_magnetics_transverse_field import vertical_operators

        # A single shell isolates the depth and angular integrations.
        rate, dk = 4200., 200.
        theta = np.pi*((np.arange(16)+.5)/16-.5)
        k = np.full_like(theta, rate)
        grid = k, theta, np.array([0]), np.array([len(k)]), dk
        u, v = np.cos(theta), np.sin(theta)
        scale = np.sqrt(1.e-7*dk/len(k))
        a = scale*(1-np.exp(-1j*rate*.3e-3*u))[:, None]
        b = scale*(1-np.exp(-1j*rate*.2e-3*v))[:, None]
        layers = [("upper", a), ("lower", b)]
        bounds = [(.32e-3, .39e-3), (.13e-3, .22e-3)]
        radius = .17
        wall = Panel((.3, -.1), ("P1", True), .5, .75)
        pieces = [Panel(wall.center, wall.owner, .5, .6),
                  Panel(wall.center, wall.owner, .6, .75)]
        lead = SimpleNamespace(panels=pieces, radius=radius)
        L, cols, cross, pins = vertical_operators(
            layers, [slice(0, 8), slice(8, 20)], grid, bounds, 4, (wall,), radius, lead)
        np.testing.assert_array_equal(cols, [3, 5, 7, 13, 16, 19])
        np.testing.assert_array_equal(L, L.T)
        self.assertGreater(np.linalg.eigvalsh(L)[0], 0.)
        np.testing.assert_allclose(cross, pins[:3]+pins[3:], rtol=1.e-9, atol=1.e-28)

        # Integrate both height variables directly for disjoint foils.
        t, w = np.polynomial.legendre.leggauss(24)
        x, w = (1+t)/2, w/2
        depth = w[:, None]*_primitive(x)
        z_a, z_b = .32e-3+70e-6*x, .13e-3+90e-6*x
        kernel = np.exp(-rate*(z_a[:, None]-z_b))
        direct = (depth.T @ kernel @ depth)*70e-6*90e-6*np.vdot(a, b).real
        np.testing.assert_allclose(L[:3, 3:], direct, rtol=1.e-8, atol=1.e-29)

        # Split the self integral across its cusp. At fixed upper coordinate
        # x, the lower coordinate ranges from 0 to x.
        lower = x[:, None]*x
        factors = np.exp(-rate*70e-6*(x[:, None]-lower))*x[:, None]*w
        below = np.sum(factors[:, :, None]*_primitive(lower.ravel()).reshape(len(x), len(x), -1), axis=1)
        triangle = depth.T @ below
        direct_self = (triangle+triangle.T)*(70e-6)**2*np.vdot(a, a).real
        np.testing.assert_allclose(L[:3, :3], direct_self, rtol=1.e-8, atol=1.e-29)

        # Integrate the cylinder directly over angle, without Bessel functions.
        phi = 2*np.pi*np.arange(64)/64
        xx, yy = (wall.center[0] + radius*np.cos(phi), wall.center[1] + radius*np.sin(phi))
        phase = np.exp(-1j*rate*.001*(u[:, None]*xx + v[:, None]*yy))
        harmonic = np.stack([np.ones_like(phi), np.sqrt(2)*np.cos(phi),
                             np.sqrt(2)*np.sin(phi)], axis=1)
        ring = scale*(phase @ harmonic)/len(phi)
        # Downward q and upward Jz = -div(G) F have the same minus sign.
        z_c = .5e-3+.25e-3*x
        k_ac = np.exp(-rate*(z_c[:, None]-z_a))
        expected = (ring.conj().T @ a).real * (w @ k_ac @ depth)*.25e-3*70e-6
        np.testing.assert_allclose(cross[:, :3], expected, rtol=2e-6, atol=1.e-29)

    def test_segment_through_the_foil_center(self):
        from planar_magnetics_transverse import primitive_matrix
        from planar_magnetics_transverse_field import _panel_kernel

        # The simplified axial interconnect can terminate inside a foil.
        # A full-height segment is the sum of the two segments at its middle.
        bound = (.32e-3, .39e-3)
        intervals = np.array([[.1, .7], [.1, .355], [.355, .7]])*.001
        values = _panel_kernel(np.array([.2, 1200., 40000.]), bound, intervals,
                               primitive_matrix(4))
        np.testing.assert_allclose(values[1]+values[2], values[0], rtol=1.e-10, atol=1.e-22)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class ClosedSpectrumTests(unittest.TestCase):
    def test_xy_z_sum_is_local_for_longitudinal_currents(self):
        """For a pure gradient the two nonlocal Neumann terms cancel exactly."""
        from planar_magnetics_coupled import _angular_inductance
        from planar_magnetics_transverse import primitive_matrix
        from planar_magnetics_transverse_field import vertical_operators

        order = 4
        k = np.array([120., 3300., 25000.])
        grid = k, np.zeros(3), np.arange(3), np.ones(3, int), 1.
        bounds = [(.4e-3, .47e-3), (.13e-3, .20e-3)]
        slices = [slice(0, order), slice(order, 2*order)]
        a = np.array([[.2], [1.-.5j], [1.j]])
        b = np.array([[.1j], [.1+.2j], [-.4j]])
        xy = [(i, (g, np.zeros_like(g))) for i, g in enumerate((a,b))]
        div = [(i, 1j*k[:, None]*g) for i, g in enumerate((a,b))]
        plane = _angular_inductance(xy, slices, grid, bounds, order, None, None)
        vertical, take, _, _ = vertical_operators(div, slices, grid, bounds, order)
        total = plane[np.ix_(take, take)] + vertical
        # Integrate by parts twice. The Green function of d²/dz²−k²
        # leaves only the contact term, 2 k delta(z−z').
        c = primitive_matrix(order)
        expected = np.zeros_like(total)
        for i, g in enumerate((a, b)):
            start = i*(order-1)
            sl = slice(start, start+order-1)
            expected[sl, sl] = 2*70.e-6*(k @ abs(g[:,0])**2)*(c.T @ c)
        np.testing.assert_allclose(total, expected, rtol=1.e-10, atol=3.e-14)

    def test_bond_and_vertical_spectra_obey_continuity(self):
        from planar_magnetics_sheet_field import _polar_grid, _spectrum
        from planar_magnetics_transverse_field import vertical_spectrum
        from planar_magnetics_transverse import divergence

        h = .1e-3
        coords = np.arange(-14, 15)*h*1000.
        grid = _polar_grid(coords, h)
        k = grid[0]
        gx = np.zeros((29, 29, 4))
        gy = np.zeros_like(gx)
        gx[14,14,:] = 1./h
        gy[15,14,3] = .4/h
        g = divergence(gx[:, :, 2:], gy[:, :, 2:], h)
        d = vertical_spectrum(coords, g, h, grid)
        original = _spectrum(coords, gx, gy, h, grid)
        x, y = _spectrum(coords, gx, gy, h, grid, divergence_spectrum=d)
        np.testing.assert_array_equal(x[:, :2], original[0][:, :2])
        np.testing.assert_array_equal(y[:, :2], original[1][:, :2])
        np.testing.assert_allclose(1j*k[:, None]*x[:, 2:], d, rtol=2.e-7, atol=1.e-14)


if __name__ == "__main__":
    unittest.main()
