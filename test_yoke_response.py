"""Small field-operator checks independent of any Maxwell observations."""
import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Yoke response requires SciPy")
class YokeResponseTests(unittest.TestCase):
    @staticmethod
    def _geometry():
        return SimpleNamespace(mu_r=650., plate_z_mm=((-1., -.25), (1.95, 2.7)),
                               plate_polygon_mm=((-12., -1.), (12., -1.), (12., 1.), (-12., 1.)))

    def test_complete_fourier_channels_recover_plane_images(self):
        from planar_magnetics_coupled import _plane_images
        from planar_magnetics_yoke import yoke_response
        # Two independent wave numbers. Each has a real and an imaginary
        # degree of freedom because the projection uses the real inner product.
        k = np.array([230., 1800.])
        grid = k, np.array([.1, -.5]), np.arange(2), np.ones(2, int), 1.
        basis = np.column_stack((np.eye(2), 1j*np.eye(2)))
        order = 4
        a = np.array([[1.+.5j, -.35j], [.7j, 1.5-.1j]])
        b = np.array([[.25-.3j], [-.5+1.1j]])
        profiles = [(0, (np.zeros_like(a), a)), (1, (np.zeros_like(b), b))]
        bounds = [(.0011, .00155), (.00005, .0005)]
        slices = [slice(0, 2*order), slice(2*order, 3*order)]
        g = self._geometry()
        with patch("planar_magnetics_yoke._face_basis", return_value=basis):
            result = yoke_response(profiles, slices, grid, bounds, order, g, "standard")
        # Sum the infinite-plane images for each channel, independently
        # of the face solve. Include both signs of the odd depth moments.
        expected = np.zeros_like(result)
        for i, u in enumerate((a, b)):
            for j, v in enumerate((a, b)):
                kernel = _plane_images(k, bounds[i], bounds[j], order, g)
                for h in range(len(k)):
                    coupling = np.outer(u[h].conj(), v[h]).real
                    expected[slices[i], slices[j]] += np.kron(kernel[h], coupling)
        np.testing.assert_allclose(result, expected, rtol=2.e-6, atol=1.e-12)

    def test_finite_faces_are_reciprocal_positive_and_ignore_longitudinal_fields(self):
        from planar_magnetics_yoke import yoke_response
        g = self._geometry()
        angles = np.linspace(-1.5, 1.5, 24)
        radii = np.linspace(100., 6000., 25)
        k = np.repeat(radii, len(angles))
        count = np.full(len(radii), len(angles))
        grid = k, np.tile(angles, len(radii)), np.arange(len(radii))*len(angles), count, 1.
        rng = np.random.default_rng(403)
        current = rng.normal(size=(len(k), 3)) + 1j*rng.normal(size=(len(k), 3))
        zero = np.zeros_like(current)

        def response(longitudinal, transverse):
            return yoke_response([(0, (longitudinal, transverse))], [slice(0, 6)], grid,
                                 [(.00015, .00055)], 2, g, "standard")

        result = response(zero, current)
        np.testing.assert_allclose(result, result.T, atol=1.e-12)
        self.assertGreater(np.linalg.eigvalsh(result).min(), 0.)
        np.testing.assert_array_equal(response(current, zero), 0.)
        g.mu_r = 1.
        np.testing.assert_array_equal(response(zero, current), 0.)

    def test_uniform_return_flux_starts_at_the_foil_rim(self):
        from planar_magnetics_coupled import _return_primitives
        z = np.array([0., .04, .1, .5])
        r = np.array([1., 1.5, 2.5, 3.5, 5.])
        theta = np.linspace(0., np.pi/2, 9)
        rim, alpha = 3.1, -.24

        def air(points):
            height, y, x = np.broadcast_arrays(*points)
            return alpha*height

        mid, primitive = _return_primitives(air, z, r, theta, rim)
        # Stokes' theorem on a disk gives 2πr A_phi = -alpha π(r²-rim²)
        # beyond the rim. The meridian alone supplies the interior flux.
        radii = np.r_[r, rim]
        expected = -.5*alpha*np.maximum(0., radii**2-rim**2)/radii
        np.testing.assert_allclose(mid((radii, .4)), expected, atol=1.e-14)
        np.testing.assert_allclose(primitive((.5, radii, .3)), 0., atol=1.e-14)
        legacy_mid, _ = _return_primitives(air, z, r, theta)
        np.testing.assert_allclose(legacy_mid((r, .6)), 0., atol=1.e-14)

    def test_constant_vector_potential_closes_at_each_terminal(self):
        from planar_magnetics_plating import Panel, terminal_return
        centers = [(5., 3.), (6., 4.), (-6., 3.), (-5., 2.)]
        panels = [Panel(center, ("P1", True), 0., 1.) for center in centers]
        panels.append(Panel((1., 2.), ("P1", False), 0., 1.))
        ax, ay, radius = .45, -.7, .2

        def polar(x, y):
            return np.hypot(x, y), np.arctan2(y, x)

        def primitive(points):
            # A = (-dF/dy, dF/dx) is a constant and has zero curl.
            _, r, t = points
            return r*(ay*np.cos(t)-ax*np.sin(t))

        for chi in (-1, 1):
            response = terminal_return(panels, 2, radius, .0001, chi, .5,
                                       lambda points: 0., primitive, polar)
            self.assertEqual(set(response), set(centers))
            for pair in np.asarray(centers).reshape(-1, 2, 2):
                for p in pair:
                    offset = (p-pair.mean(axis=0)) @ [ax, ay]
                    expected = [offset, ax*radius/np.sqrt(2.), ay*radius/np.sqrt(2.)]
                    np.testing.assert_allclose(response[tuple(p)]/(-chi*4*np.pi*1.e-10),
                                               expected, atol=1.e-13)

    def test_wall_return_update_matches_a_separate_meridian_solve(self):
        from planar_magnetics_coupled import _meridian
        # A balanced change of the imposed return moves flux between the
        # post and the outer wall. Check linkage and magnetic energy in the
        # spacers by factoring the complete second problem independently.
        g = SimpleNamespace(foil_z_mm=((.6,.8),(.2,.4)), foil_inner_mm=2.,
                            foil_outer_mm=4., spacer_z_mm=((.4,.6),))
        grid = (np.arange(1.,6.)*.001, np.arange(6)*.0002)
        profile = np.array([[.75,.3],[.25,-.3]])
        slices = (slice(0,4),slice(4,8))
        args = (g,"standard",True,grid,[profile,profile],slices,2)
        source = np.zeros(20)
        source[:5] = .2
        shifted = .65*source + .35*source[::-1]
        with patch("planar_magnetics_coupled.return_source",
                   side_effect=[(source,2.e-6),(shifted,2.e-6),(shifted,2.e-6)]):
            open_l, energy, delta = _meridian(*args,box=(10.,10.,2.))
            boxed_l, boxed_energy, _ = _meridian(*args)
        ports = np.array([0,4])
        updated = open_l.copy()
        updated[ports,:] += delta
        updated[:,ports] += delta[:,None]
        np.testing.assert_allclose(updated,boxed_l,atol=1.e-19)
        self.assertGreater(np.linalg.norm(open_l-boxed_l),1.e-12)
        currents = np.arange(16).reshape(8,2)*(.23+.4j)
        np.testing.assert_allclose(energy(currents,True),boxed_energy(currents),atol=1.e-18)
        # Equal and opposite ampere-turns must make this correction vanish.
        currents[4] = -currents[0]
        np.testing.assert_allclose(energy(currents,True),energy(currents),atol=1.e-18)

    def test_inner_rim_overlap_stays_at_the_inner_rim(self):
        from planar_magnetics_coupled import _radial
        # A small bond cell straddling the inner edge should not place
        # part of its azimuthal circulation into an outer edge bin.
        xy = np.array([-.05,.05,1.,1.5,2.,2.5])
        jx = np.zeros((len(xy),len(xy),2))
        jx[2,0,1] = 1.e4
        jx[3,0,1] = -1.5e4
        edges = np.array([1.,1.25,1.75,2.])*1.e-3
        result = _radial(xy,jx,np.zeros_like(jx),edges,1.e-4,1,True)
        np.testing.assert_allclose(result[:,1],np.array([1.,-1.,0.])/(20*np.pi),atol=1.e-15)
        np.testing.assert_allclose(result.sum(axis=0),[1.,0.],atol=1.e-15)

    def test_streams_reproduce_uniform_and_local_flux_around_holes(self):
        from planar_magnetics_sheet_mesh import _field_streams
        d = SimpleNamespace(r_in_win=2., r_out_win=5., r_cap=1., x_tab=2.)
        x, y = np.meshgrid(np.arange(-5., 5.1, .5), np.arange(-5., 7.1, .5))
        r = np.hypot(x, y)
        cells = ((r >= 2.) & (r <= 5.)) | ((abs(x) <= 2.) & (y > 4.))
        cells[(x == 0.) & (y > 0.)] = False
        cells[(abs(x) == 1.) & (y == 6.)] = False
        streams = np.stack(_field_streams(d, x, y, cells), axis=-1)
        np.testing.assert_array_equal(streams[~cells], 0.)
        # Apply the five-point Poisson stencil independently, including
        # the insulating slit and both bores as zero stream boundaries.
        p = np.pad(streams, ((1, 1), (1, 1), (0, 0)))
        flux = (4*streams-p[2:, 1:-1]-p[:-2, 1:-1]-p[1:-1, 2:]-p[1:-1, :-2])[cells]
        np.testing.assert_allclose(flux.T @ flux, np.eye(flux.shape[1]), atol=1.e-12)
        for source in (cells, cells & (x > 0.) & (r > d.r_out_win)):
            target = source[cells].astype(float)
            np.testing.assert_allclose(flux @ (flux.T @ target), target, atol=1.e-12)


if __name__ == "__main__":
    unittest.main()
