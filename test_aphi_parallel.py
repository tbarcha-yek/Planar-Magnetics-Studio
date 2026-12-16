"""Offline checks against the independent admittance form of parallel reduction."""
import unittest

import numpy as np

from maxwell_tests.aphi_2026 import _parallel


class ContactReduction(unittest.TestCase):
    def compare(self, r, l, hz=500000.):
        # Independent reference in ohms. Voltages are shared by each group,
        # so its admittance matrix is obtained by summing contact currents.
        a = np.repeat(np.eye(2), 4, axis=0)
        omega = 2. * np.pi * hz
        z = r * 1.e-3 + 1j * omega * l * 1.e-6
        expected = np.linalg.inv(a.T @ np.linalg.solve(z, a))
        rr, ll = _parallel.reduce_contacts(r.ravel().tolist(), l.ravel().tolist(), hz)
        # The admittance reference loses digits for tight coupling. The
        # strong-coupling test also checks the analytic solution directly.
        np.testing.assert_allclose(rr, expected.real.ravel() * 1.e3, rtol=1.e-7, atol=1.e-8)
        np.testing.assert_allclose(ll, expected.imag.ravel() * 1.e6 / omega, rtol=1.e-9, atol=1.e-10)
        i, v = _parallel._contact_solution(z.ravel().tolist())
        np.testing.assert_allclose(a.T @ i, np.eye(2), atol=1.e-10)
        np.testing.assert_allclose(z @ i, a @ np.reshape(v, (2, 2)), atol=1.e-10)
        return np.array(i), rr, ll

    def test_identical_parallel_contacts(self):
        r, l = _parallel.reduce_contacts((8*np.eye(8)).ravel(), (4*np.eye(8)).ravel())
        np.testing.assert_allclose(r, [2., 0., 0., 2.])
        np.testing.assert_allclose(l, [1., 0., 0., 1.])

    def test_unequal_branches_redistribute_complex_current(self):
        r = np.diag([2., 4., 8., 16., 5., 6., 8., 9.])
        l = np.diag([.01, .008, .02, .01, .04, .02, .04, .01])
        i, _, _ = self.compare(r, l, hz=125000.)
        self.assertGreater(np.max(abs(i.imag)), .01)
        self.assertGreater(abs(i[0, 0] - i[3, 0]), .1)

    def test_strong_coupling_and_negative_mutual(self):
        turns = np.repeat([5., -2.], 4)
        r = np.diag(np.arange(1., 9.)) + np.outer(turns, turns)
        l = np.diag(np.arange(1., 9.) * .001) + 7.75 * np.outer(turns, turns)
        _, rr, ll = self.compare(r, l)
        parallel = [1./sum(1./np.arange(k, k + 4.)) for k in (1., 5.)]
        base = np.outer([5., -2.], [5., -2.])
        np.testing.assert_allclose(rr, (base + np.diag(parallel)).ravel(), rtol=1.e-11)
        np.testing.assert_allclose(ll, (7.75*base + .001*np.diag(parallel)).ravel(), rtol=1.e-11)

    def test_does_not_hide_asymmetry_or_transpose(self):
        r, l = np.eye(8) * 8., np.eye(8) * .02
        r[1, 6], r[6, 1] = -.8, -.6
        l[3, 5], l[5, 3] = -.002, -.003
        _, rr, ll = self.compare(r, l)
        self.assertNotAlmostEqual(rr[1], rr[2])
        self.assertNotAlmostEqual(ll[1], ll[2])

    def test_singular_and_unresolved_contact_modes(self):
        for delta in (0., 1.e-15):
            x = (np.ones((8, 8)) + delta * np.eye(8)).ravel()
            with self.assertRaisesRegex(ValueError, "Singular"):
                _parallel.reduce_contacts(x, x)

    def test_invalid_input(self):
        valid = np.eye(8).ravel().tolist()
        for bad in (valid[:-1], valid + [0.], [0.] * 64, [float("nan")] * 64,
                    [1., float("inf")] + valid[2:]):
            for args in ((bad, valid), (valid, bad)):
                with self.assertRaises(ValueError):
                    _parallel.reduce_contacts(*args)
        for hz in (0., -1., float("inf"), None):
            with self.assertRaises(ValueError):
                _parallel.reduce_contacts(valid, valid, hz)
