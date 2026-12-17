"""Independent limits for the transverse copper currents of an isolated foil."""
import importlib.util
import unittest

import numpy as np

from benchmark_transverse import STRIP, double_series_power, separated_power


class StripReferenceTests(unittest.TestCase):
    def test_separated_and_double_series_resolve_both_components(self):
        reference = separated_power(*STRIP)
        # A missing Jz term would change the total by less than half a
        # percent on this wide strip. Check each contribution directly.
        np.testing.assert_allclose(reference, [0.097265692346, 0.000431651412],
                                   atol=0., rtol=1.e-9)
        np.testing.assert_allclose(double_series_power(*STRIP), reference,
                                   atol=0., rtol=1.e-7)

    def test_rotating_cross_section_exchanges_current_components(self):
        _, t, f, h, rho = STRIP
        a = separated_power(3*t, t, f, h, rho)
        b = separated_power(t, 3*t, f, h, rho)
        np.testing.assert_allclose(b, a[::-1], atol=0., rtol=1.e-9)
        # On a square, symmetry requires exactly half the heat in Jz.
        square = separated_power(t, t, f, h, rho)
        self.assertAlmostEqual(square[1]/square.sum(), .5, places=10)

    def test_static_field_and_low_frequency_scaling(self):
        w, t, _, h, rho = STRIP
        np.testing.assert_array_equal(separated_power(w, t, 0., h, rho), [0., 0.])
        low = separated_power(w, t, 100., h, rho)
        np.testing.assert_allclose(separated_power(w, t, 200., h, rho), 4*low,
                                   atol=0., rtol=1.e-8)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class StripResponseTests(unittest.TestCase):
    def test_primitive_vanishes_at_each_face_and_recovers_the_current(self):
        from planar_magnetics_transverse import primitive_matrix

        for order in (2, 3, 4, 6):
            with self.subTest(order=order):
                # Convert normalized coefficients to unscaled Legendre
                # polynomials in x=2u-1, then differentiate with respect to u.
                scale = np.sqrt(2*np.arange(order+1)+1)
                c = primitive_matrix(order) * scale[:, None]
                p = np.polynomial.legendre.legder(c, scl=2.)
                expected = np.diag(scale[:-1])[:, 1:]
                np.testing.assert_allclose(p, expected, rtol=0., atol=5.e-14)
                for face in (-1., 1.):
                    np.testing.assert_allclose(np.polynomial.legendre.legval(face, c),
                                               0., atol=1.e-14)

    def test_audit_strip_resolves_transverse_heat_and_edge_closure(self):
        from planar_magnetics_transverse import strip_response

        exact = separated_power(*STRIP)
        for order in (3, 4, 6):
            with self.subTest(order=order):
                y, z = strip_response(*STRIP, order=order, cells=80)
                self.assertGreater(y, 0.)
                self.assertGreater(z, 0.)
                self.assertAlmostEqual((y+z)/exact.sum(), 1., delta=2.e-4)
                self.assertAlmostEqual(z/exact[1], 1., delta=.005 if order == 3 else .0005)
        # Refine only the lateral approximation at a fixed depth order.
        coarse = np.asarray(strip_response(*STRIP, order=6, cells=40))
        fine = np.asarray(strip_response(*STRIP, order=6, cells=160))
        np.testing.assert_array_less(abs(fine-exact), abs(coarse-exact)/4)
        np.testing.assert_allclose(fine, exact, rtol=5.e-5, atol=0.)

    def test_high_frequency_depth_refinement(self):
        from planar_magnetics_transverse import strip_response

        # The 21st harmonic of 500 kHz has appreciable skin effect even
        # at 70 µm. Hold the edge mesh fixed as the depth order increases.
        w, t, f, h, rho = STRIP
        args = (w, t, 21*f, h, rho)
        exact = separated_power(*args)
        low = np.asarray(strip_response(*args, order=3, cells=80))
        high = np.asarray(strip_response(*args, order=6, cells=80))
        np.testing.assert_array_less(abs(high-exact), abs(low-exact)/10)
        np.testing.assert_allclose(high, exact, atol=0., rtol=2.e-4)

    def test_narrow_strip_and_field_scaling(self):
        from planar_magnetics_transverse import strip_response

        _, t, f, h, rho = STRIP
        # At a width of three thicknesses, Jz contributes about 13% of
        # the total. Increase frequency too so this tests diffusion.
        args = (3*t, t, 4*f, h, rho)
        power = np.asarray(strip_response(*args, order=6, cells=80))
        np.testing.assert_allclose(power, separated_power(*args), atol=0., rtol=3.e-4)
        doubled = strip_response(3*t, t, 4*f, 2*h, rho, order=6, cells=80)
        np.testing.assert_allclose(doubled, 4*power, atol=0., rtol=1.e-10)
        np.testing.assert_array_equal(strip_response(3*t, t, 0., h, rho), [0., 0.])


if __name__ == "__main__":
    unittest.main()
