"""Synthetic sensitivity tests for the routed Elmer convergence criteria."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

import numpy as np

from planar_magnetics_elmer import Solution
from planar_magnetics_elmer_pcb import Solid
from planar_magnetics_elmer_pcb_convergence import compare


def grid(*parts):
    return SimpleNamespace(regions=tuple(Solid(*p, 0., 1., None) for p in parts))


def result(grams, x=None):
    g = np.asarray(grams, complex)
    eye = np.eye(g.shape[-1])
    return Solution(g.sum(axis=0).real + 1j*(eye if x is None else np.asarray(x)), eye, g)


def changes(board, old, new, drive=None):
    return {c.metric: c for c in compare(board, old, new, drive)}


class MeshChanges(unittest.TestCase):
    def test_local_loss_and_winding_totals_despite_constant_wall_heat(self):
        board = grid(("L01", 0, "foil"), ("L02", 1, "foil"), ("V001", 0, "via"),
                     ("V002", 1, "via"), ("P1_IN", 0, "lead_in"), ("S1_IN", 1, "lead_in"))
        g = np.repeat(np.eye(2)[None], 6, axis=0)
        h = g.copy()
        h[2, 1, 1] += .15
        h[3, 1, 1] -= .15
        a, b = result(g), result(h)
        np.testing.assert_allclose(a.impedance, b.impedance)
        test = changes(board, a, b, [1, 0])
        self.assertEqual(tuple(test), ("R", "L", "Drive L", "Foil", "Via", "Lead", "PCB",
                                       "Total", "Forms"))
        self.assertEqual(test["Via"].drive, "S")
        self.assertIn(test["Via"].worst, ["V001", "V002"])
        self.assertAlmostEqual(test["Via"].percent, 15.)
        self.assertAlmostEqual(test["PCB"].percent, 7.5)
        self.assertAlmostEqual(test["Total"].percent, 5.)
        self.assertEqual(test["Foil"].percent, 0.)

    def test_quadrature_and_form_change_when_only_phase_coupling_moves(self):
        board = grid(("L01", 0, "foil"), ("L02", 1, "foil"))
        g = np.array([[[1., .4j], [-.4j, 1.]], [[10., -.4j], [.4j, 10.]]])
        h = g.copy()
        h[0, 0, 1], h[0, 1, 0] = .45j, -.45j
        h[1, 0, 1], h[1, 1, 0] = -.45j, .45j
        test = changes(board, result(g), result(h), [1, -2])
        self.assertEqual(test["Foil"].drive, "Q")
        self.assertEqual(test["Foil"].worst, "L01")
        self.assertAlmostEqual(test["Foil"].percent, 100*.2/3.4)
        # The full norm of the changed form is .05. The previous form has
        # eigenvalues .6 and 1.4 with a much stronger second region.
        self.assertAlmostEqual(test["Forms"].percent, 100*.05/1.4)
        self.assertEqual(test["Forms"].worst, "L01")

    def test_opposed_inductance_and_both_matrix_triangles(self):
        board = grid(("L01", 0, "foil"), ("L02", 1, "foil"))
        g = [np.eye(2)]*2
        a = result(g, [[4., 1.99], [1.99, 1.]])
        b = result(g, [[4., 1.99], [1.98, 1.]])
        test = changes(board, a, b)
        self.assertAlmostEqual(test["L"].percent, 1/1.99)
        self.assertEqual(test["L"].worst, "Port 2, Port 1")
        self.assertAlmostEqual(test["Drive L"].percent, 50.)
        self.assertEqual(test["Drive L"].drive, "OPP")

    def test_custom_phasor_cancellation_and_extreme_amplitudes(self):
        board = grid(("L01", 0, "foil"))
        a = result([[[1., .99], [.99, 1.]]])
        b = result([[[1., .98], [.98, 1.]]])
        self.assertLess(changes(board, a, b)["Foil"].percent, 4.)
        for amp in (1., 1j, 1.e-250, -1.e250):
            c = changes(board, a, b, [amp, -amp])["Foil"]
            self.assertEqual(c.drive, "Selected")
            self.assertAlmostEqual(c.percent, 100.)
        self.assertEqual(compare(board, a, b, [0, 0]), compare(board, a, b))

    def test_three_ports_later_pair(self):
        board = grid(("P1_IN", 0, "lead_in"), ("S1_IN", 1, "lead_in"), ("S2_IN", 2, "lead_in"))
        g = np.repeat(np.eye(3, dtype=complex)[None], 3, axis=0)
        h = g.copy()
        h[2, 1, 2], h[2, 2, 1] = .1j, -.1j
        c = changes(board, result(g), result(h))["Lead"]
        self.assertEqual((c.drive, c.worst), ("Q S1/S2", "S2_IN"))
        self.assertAlmostEqual(c.percent, 8.)

    def test_single_port_with_missing_vias_and_zero_signals(self):
        board = grid(("L01", 0, "foil"))
        a = result([[[0.]]], [[0.]])
        self.assertTrue(all(c.percent == 0. for c in compare(board, a, a, [0])))
        c = changes(board, result([[[1.]]]), result([[[1.25]]]))
        self.assertEqual(c["Via"].percent, 0.)
        self.assertEqual(c["Lead"].percent, 0.)
        self.assertEqual(c["Forms"].percent, 25.)
        self.assertEqual(c["Total"].percent, 25.)

    def test_zero_mutual_and_invalid_inputs(self):
        board = grid(("L01", 0, "foil"))
        a = result([np.eye(2)])
        tiny = result([[[1., 1.e-16], [1.e-16, 1.]]])
        self.assertLess(changes(board, a, tiny)["R"].percent, .001)
        for b in (replace(a, impedance=np.eye(3)), replace(a, grams=np.zeros((0, 2, 2))),
                  replace(a, grams=np.full((1, 2, 2), np.nan)),
                  replace(a, impedance=np.full((2, 2), np.inf))):
            with self.assertRaises(ValueError):
                compare(board, a, b)
        for u in ([1.], [1., np.nan], [1., np.inf], [[1., 2.]]):
            with self.assertRaises(ValueError):
                compare(board, a, a, u)
        with self.assertRaises(ValueError):
            compare(grid(("L01", 2, "foil")), a, a)


if __name__ == "__main__":
    unittest.main()
