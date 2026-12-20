# -*- coding: utf-8 -*-
"""Synthetic tests for sharing.py. Run outside the solver with Python."""
from __future__ import division
import json
import math
import unittest
import sharing


def diagonal(values):
    return [[x if i == j else 0. for j in range(8)] for i, x in enumerate(values)]


def coupled(m, a, weight):
    return [[m[i][j]+weight*a[i]*a[j] for j in range(8)] for i in range(8)]


def samples(x):
    return [complex(*pair) for pair in x]


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.r = diagonal([1., 1., 1., 1., 1., 2., 3., 6.])
        self.l = diagonal([.01]*4 + [.01, .02, .03, .06])

    def test_exact_series_parallel(self):
        t = sharing.reduce_ports(self.r, self.l)
        # Z = constant * R everywhere. Current division is purely real.
        self.assertEqual(samples(t["P"]), [1.]*4+[0.]*4)
        for got, want in zip(samples(t["OPP"]), [1.]*4+[-1.5, -1.5, -.5, -.5]):
            self.assertAlmostEqual(abs(got-want), 0.)
        self.assertAlmostEqual(t["R_mohm"][0][0], 4.)
        self.assertAlmostEqual(t["R_mohm"][1][1], 2.25)
        self.assertAlmostEqual(t["R_mohm"][0][1], 0.)
        self.assertAlmostEqual(t["L_uH"][1][1], .0225)
        self.assertAlmostEqual(t["Lopp_nH"], 130.)
        self.assertAlmostEqual(sharing.power_mW(self.r, self.l, t["OPP"]), 6.5)
        self.assertAlmostEqual(sharing.power_mW(self.r, self.l, t["S"]), 1.125)

    def test_complex_division_and_units(self):
        # Eight self terms and a common flux term. The magnetizing term is
        # identical on both paths and cancels out of each voltage difference.
        self.l[6][6] = .002
        ll = coupled(self.l, [1.]*8, 8.)
        t = sharing.reduce_ports(self.r, ll)
        i = samples(t["OPP"])
        z4 = complex(1., .010*math.pi*1000.)
        z6 = complex(3., .002*math.pi*1000.)
        self.assertAlmostEqual(abs(i[4]+2.*z6/(z4+z6)), 0., 10)
        self.assertAlmostEqual(abs(i[6]+2.*z4/(z4+z6)), 0., 10)
        self.assertAlmostEqual(t["L_uH"][0][1], 64., 10)
        self.assertAlmostEqual(t["L_uH"][1][0], 64., 10)
        self.assertAlmostEqual(t["L_uH"][0][0], 128.04, 10)
        self.assertAlmostEqual(t["Lopp_nH"],
                               1000.*(.04+4.*(.015+(z4*z6/(z4+z6)).imag/(math.pi*1000.))), 8)
        self.assertAlmostEqual(sharing.power_mW(self.r, ll, t["OPP"]),
                               sum(self.r[k][k]*abs(v)**2 for k, v in enumerate(i))*.5, 10)

    def test_coupled_two_loops(self):
        r = coupled(self.r, [1., .1, .4, .8, .9, -.2, .1, .5], .32)
        l = coupled(self.l, [.2, .7, .1, .2, .1, .8, .4, -.3], .015)
        l = coupled(l, [1.]*8, 7.)
        t = sharing.reduce_ports(r, l)
        self.assertGreater(abs(samples(t["P"])[4]), .01)
        for key, ip, isec in (("P",1.,0.), ("S",0.,1.), ("OPP",1.,-2.)):
            i = samples(t[key])
            v = [sum(complex(r[a][b]*.001, math.pi*l[a][b])*i[b]
                     for b in range(8)) for a in range(8)]
            self.assertEqual(i[:4], [ip]*4)
            for a, b in ((4, 6), (5, 7)):
                self.assertAlmostEqual(abs(i[a]+i[b]-isec), 0., 10)
                self.assertAlmostEqual(abs(v[a]-v[b]), 0., 10)
            for k, u in enumerate([sum(v[:4]), v[4]+v[5]]):
                up = sum(q*complex(.001*t["R_mohm"][k][j], math.pi*t["L_uH"][k][j])
                         for j, q in enumerate([ip,isec]))
                self.assertAlmostEqual(abs(u-up), 0., 10)
            pw = .5*sum((a.conjugate()*b).real for a,b in zip(i,v))*1000.
            self.assertAlmostEqual(pw, sharing.power_mW(r, l, t[key]), 8)
        row = sharing.check_drive(r, l, t["OPP"])
        self.assertAlmostEqual(row["max_delta_A"], 0.)
        self.assertAlmostEqual(row["max_kcl_error_A"], 0.)
        self.assertAlmostEqual(row["max_voltage_mismatch_V"], 0.)
        self.assertAlmostEqual(row["reduced_OPP_mW"], row["expected_mW"])
        json.dumps([row,t], allow_nan=False)

    def test_replay_uses_its_own_matrix(self):
        first = sharing.reduce_ports(self.r, self.l)["OPP"]
        self.r[6][6] *= 5.
        t = sharing.check_drive(self.r, self.l, first)
        self.assertAlmostEqual(t["max_kcl_error_A"], 0.)
        self.assertGreater(t["max_delta_A"], .01)
        self.assertAlmostEqual(t["pair_voltage_mismatch_V"][0], .006)
        self.assertAlmostEqual(t["pair_voltage_mismatch_V"][1], 0.)
        self.assertAlmostEqual(t["max_voltage_mismatch_V"], .006)
        self.assertAlmostEqual(t["expected_mW"], 8.)
        self.assertNotAlmostEqual(t["reduced_OPP_mW"], 8.)
        first[4][0] += .2
        self.assertAlmostEqual(sharing.check_drive(self.r,self.l,first)["max_kcl_error_A"],.2)

    def test_invalid_inputs(self):
        self.assertRaises(ValueError, sharing.reduce_ports, self.r[:-1], self.l)
        self.assertRaises(ValueError, sharing.power_mW, self.r, self.l, [[0., 0.]]*7)
        self.assertRaises(ValueError, sharing.check_drive, self.r, self.l, [[0.,float("nan")]]*8)
        for invalid in (float("nan"), float("inf"), -1., 0., True):
            self.r[1][1] = invalid
            self.assertRaises(ValueError, sharing.reduce_ports, self.r, self.l)
        self.r[1][1] = 1.
        self.r[0][1] = .5
        self.assertRaises(ValueError, sharing.reduce_ports, self.r, self.l)
        self.r[0][1] = self.r[1][0] = 2.
        self.assertRaises(ValueError, sharing.reduce_ports, self.r, self.l)
        rankone = [[1.]*8 for _ in range(8)]
        self.assertRaises(ValueError, sharing.reduce_ports, rankone, rankone)


if __name__ == "__main__":
    unittest.main()
