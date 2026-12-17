"""Synthetic mask checks for the open-primary diagnostic."""
import unittest

import numpy as np
import benchmark_open_primary as bench


class TabPowerTests(unittest.TestCase):
    def test_planar_bond_cut_is_fractional_and_mirrors(self):
        coord = np.arange(-2., 3.)
        x, y = np.zeros((2, 5, 5, 2))
        # A bond from y=1 to 2 on the axis lies half inside r=1.5.
        y[3, 2] = [1., -2.]
        for axis in (90., 270.):
            tab = bench._tab_form(coord, x, y, .001, axis, 1.5)
            np.testing.assert_allclose(tab, .5e-6*np.array([[1., -2.], [-2., 4.]]))
            y[3, 2], y[0, 2] = y[0, 2].copy(), y[3, 2].copy()

    def test_vertical_term_is_included_once(self):
        coord = np.arange(-2., 3.)
        divergence = np.zeros((5, 5, 1))
        divergence[0:2, 2, 0] = [3., -3.]
        z = bench._tab_form(coord, divergence, None, .001, 270., 1.5, nodal=True)
        # Only the first sample is outside the disk. The integrated squared
        # primitive of normalized p1 is 3*integral(u^2 (u-1)^2) = 1/10.
        np.testing.assert_allclose(z, [[9.e-6]])
        j = np.array([[0., 0.], [2., 1.+2.j]])
        ref = {"P_W": .008, "zone_loss_W": {"opposite": .001}}
        terms = (np.diag([.1, 0.]), z)
        row = bench._foil(terms, j, 2., ref, thickness=.5)
        self.assertAlmostEqual(row["tab"], 2*(.4 + .25*5.*9.e-6/10), places=12)
        self.assertAlmostEqual(row["back"]+row["front"]+row["tab"], 8.)
        self.assertAlmostEqual(row["body"]+row["tab"], row["sheet"])

    def test_inconsistent_subtotal_is_rejected(self):
        ref = {"P_W": .002, "zone_loss_W": {"opposite": .001}}
        with self.assertRaises(ArithmeticError):
            bench._foil((np.eye(2), np.eye(1)), np.ones((2, 2)), 1., ref)


if __name__ == "__main__":
    unittest.main()
