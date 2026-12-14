"""Analytical, power balance and foil current checks for the distributed circuit."""
from threading import Event
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_rlc import solve_rlc, sweep_rlc
from planar_magnetics_rlc_caps import layer_network
from planar_magnetics_toolkit import matrix_copper_loss


def _branches(turns, r, inductance, frequency=1e6):
    names = tuple(dict.fromkeys(n for n, _ in turns))
    z = np.diag(r) + 2j*np.pi*frequency*np.array(inductance)
    regions = {name: np.diag([v if n == name else 0. for v, (n, _) in zip(r, turns)])
               for name in names}
    return {"names": names, "f_hz": frequency,
            "branch": {"turns": turns, "layer_indices": tuple(range(len(turns))),
                       "Z_ohm": z, "regions_ohm": regions}}


class AnalyticalCircuitTests(unittest.TestCase):
    def setUp(self):
        self.r, self.l = .5, 15e-6
        self.single = _branches([("P", 1)], [self.r], [[self.l]])

    def test_series_rl_with_parallel_diode_capacitance_and_load(self):
        f, c, resistance, current = 1.2e6, 500e-12, 72., 3-2j
        w = 2*np.pi*f
        z = self.r + 1j*w*self.l
        expected = current / (1/z + 1j*w*c + 1/resistance)
        for m in (1, 2, 7):
            data = solve_rlc(self.single, {"P": current}, None, sections=m, f_hz=f,
                             shunt_F={"P": c}, loads_ohm={"P": resistance})
            self.assertAlmostEqual(data["voltages"]["P"], expected)
            self.assertAlmostEqual(data["coil_currents"]["P"], expected/z)
            np.testing.assert_allclose(data["segments_A"], np.full((1, m), expected/z))
            winding = data["windings"]["P"]
            self.assertAlmostEqual(winding["I_load_A"], expected/resistance)
            self.assertAlmostEqual(winding["I_shunt_A"], 1j*w*c*expected)
            self.assertAlmostEqual(winding["I_cap_A"], winding["I_shunt_A"])
            self.assertAlmostEqual(data["P_W"], self.r * abs(expected/z)**2)
            self.assertAlmostEqual(data["P_load_W"], abs(expected)**2/resistance)
            self.assertEqual(data["P_dielectric_W"], 0.)
            self.assertAlmostEqual(data["P_residual_W"], 0., places=11)

    def test_interwinding_capacitance_with_no_magnetic_coupling(self):
        # With two linear potential ramps and floating port pairs, only
        # their variance and covariance enter the differential admittance.
        # Two slit positions separated by g turns give covariance
        # int_0^1 (x - 1/2) ((x + g) mod 1 - 1/2) dx.
        m = _branches([("P", 1), ("S", 1)], [1., .35], np.diag([8e-6, 11e-6]))
        c, tangent = 400e-12, .03
        w = 2*np.pi*m["f_hz"]
        y_coil = np.linalg.inv(m["branch"]["Z_ohm"])
        for g in (0., .25, .5):
            net = {"C_F": c*np.array([[1, -1], [-1, 1]]), "turn_offsets": [0., g],
                   "tan_delta": tangent}
            cov = 1/12 - g*(1-g)/2
            y = w*c*(tangent+1j)*np.array([[1/12, -cov], [-cov, 1/12]])
            ports = np.linalg.solve(y + y_coil, [1., 0.])
            res = solve_rlc(m, {"P": 1., "S": 0.}, net, sections=1)
            np.testing.assert_allclose(list(res["voltages"].values()), ports, atol=1e-13)
            np.testing.assert_allclose(res["segments_A"][:, 0], y_coil @ ports, atol=1e-13)
            self.assertAlmostEqual(res["P_dielectric_W"], np.vdot(ports, y.real @ ports).real)
            self.assertGreater(res["windings"]["S"]["P_W"], 0.)
            self.assertAlmostEqual(res["P_residual_W"], 0., places=12)

    def test_intrawinding_redistribution_between_series_turns(self):
        m = _branches([("P", 1), ("P", 2)], [.03, .08], [[20e-6, 5e-6], [5e-6, 12e-6]])
        c = 300e-12
        net = {"C_F": c*np.array([[1., -1.], [-1., 1.]])}
        # For aligned turns the interlayer voltage interpolates linearly
        # between the two drops d1, d2. Integral of its square gives the
        # analytic capacitance in turn-drop coordinates.
        y = 2j*np.pi*m["f_hz"]*c*np.array([[2., 1.], [1., 2.]])/6
        z = m["branch"]["Z_ohm"]
        i = np.linalg.solve(np.eye(2)+y@z, np.ones(2))
        data = solve_rlc(m, {"P": 1.}, net, sections=1)
        self.assertGreater(abs(i[0]-i[1]), 1.e-3)
        np.testing.assert_allclose(data["segments_A"][:, 0], i, atol=1e-13)
        self.assertAlmostEqual(data["voltages"]["P"], (z @ i).sum())
        self.assertAlmostEqual(data["P_W"], np.vdot(i, z.real @ i).real)
        self.assertAlmostEqual(data["P_residual_W"], 0., places=12)

    def test_parallel_resonance_peak_is_refined_and_cancellable(self):
        c = 100e-12
        f = np.geomspace(2e5, 4e7, 28)
        sweep = sweep_rlc(self.single, "P", None, f, shunt_F={"P": c})
        z = self.r + 2j*np.pi*f*self.l
        np.testing.assert_allclose(sweep["Z_ohm"], 1/(1/z + 2j*np.pi*f*c), rtol=1e-10)
        # Differentiate |Z|^2 for a lossy series RL shunted by ideal C.
        a = self.r**2*c/self.l
        peak = np.sqrt((np.sqrt(1+2*a)-a)/(self.l*c))/(2*np.pi)
        self.assertEqual(len(sweep["peaks_hz"]), 1)
        self.assertAlmostEqual(sweep["peaks_hz"][0]/peak, 1., places=7)
        self.assertGreater(abs(sweep["peak_Z_ohm"][0]), np.max(abs(sweep["Z_ohm"])))
        self.assertEqual(sweep_rlc(self.single, "P", None, f)["peaks_hz"], [])
        stopped = Event()
        stopped.set()
        self.assertIsNone(sweep_rlc(self.single, "P", None, f, stopped=stopped))

    def test_bad_inputs_and_nonpassive_networks(self):
        for kwargs in ({"sections": 0}, {"f_hz": -1}, {"shunt_F": {"X": 1e-12}},
                       {"shunt_F": {"P": -1e-12}}, {"loads_ohm": {"P": 0.}}):
            with self.assertRaises(ValueError):
                solve_rlc(self.single, {"P": 1.}, None, **kwargs)
        for c in ({"C_F": [[-1.]]}, {"C_F": [[0.]], "layer_indices": (3,)}):
            with self.assertRaises(ValueError):
                solve_rlc(self.single, {"P": 1.}, c)
        for drive in ({}, {"P": complex(1., np.nan)}):
            with self.assertRaises(ValueError):
                solve_rlc(self.single, drive, None)
        with self.assertRaises(ValueError):
            solve_rlc(dict(self.single, fixture_R_ohm={}), {"P": 1.}, None)
        self.single["branch"]["Z_ohm"][0, 0] = -1j
        with self.assertRaises(ValueError):
            solve_rlc(self.single, {"P": 1.}, None)


class DistributedWindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = load_design(TRANSFORMER)
        cls.report = d.matrix(500, "layers", R_turn_dc=.003, include_top_feed=True)
        cls.net = layer_network(d.geometry, d.plan, d.stack, d.core)

    def test_capacitance_off_recovers_exact_parallel_heat_and_complex_currents(self):
        zeros = {"C_F": np.zeros_like(self.net["C_F"]),
                 "turn_offsets": self.net["turn_offsets"]}
        drive = {"P1": .4+.3j, "S1": -1.2+.5j}
        for report in (self.report, self.report["maxwell_top_board"]):
            phasor = np.array(list(drive.values()))
            original = matrix_copper_loss(report, drive)
            z = np.array(report["R_ohm"]) + 2j*np.pi*report["f_hz"]*np.array(report["L_field_H"])
            current = (np.array(report["sheet_current_real"]) +
                       1j*np.array(report["sheet_current_imag"])) @ phasor
            for sections in (1, 3, 8):
                data = solve_rlc(report, drive, zeros, sections=sections)
                np.testing.assert_allclose(list(data["voltages"].values()), z@phasor, atol=1e-9)
                np.testing.assert_allclose(data["segments_A"],
                                           np.tile(current[:, None], (1, sections)), atol=1e-9)
                self.assertAlmostEqual(data["P_W"], original["P_W"], places=10)
                for name, winding in data["windings"].items():
                    self.assertAlmostEqual(winding["P_W"], original["windings"][name]["P_W"], places=10)
                    self.assertAlmostEqual(winding["I_cap_A"], 0., places=9)

    def test_open_winding_can_carry_displacement_current_and_dissipate_heat(self):
        drive = {"P1": 1., "S1": 0.}
        results = [solve_rlc(self.report, drive, self.net, sections=n) for n in (2, 4, 8)]
        r = results[-1]
        self.assertEqual(r["windings"]["S1"]["I_A"], 0.)
        self.assertGreater(abs(r["coil_currents"]["S1"]), 1.e-4)
        self.assertGreater(np.max(abs(np.diff(r["segments_A"], axis=1))), 1.e-5)
        self.assertGreater(r["P_dielectric_W"], 0.)
        self.assertGreater(r["windings"]["S1"]["P_W"], 0.)
        self.assertAlmostEqual(r["P_residual_W"], 0., places=9)
        self.assertAlmostEqual(r["P_input_W"], r["P_W"]+r["P_dielectric_W"], places=9)
        a, b, c = [t["P_W"] for t in results]
        self.assertLess(abs(c-b), abs(b-a))
        self.assertLess(abs(c-b)/c, .005)

    def test_discretization_preserves_the_floating_common_offset(self):
        # The exactly singular common offset remains arbitrary as the
        # winding is subdivided. Its numerical residual must not drive
        # an extra path to the reference at finer section counts.
        drive = {"P1": 1., "S1": 0.}
        results = [solve_rlc(self.report, drive, self.net, sections=n) for n in (4, 6, 12, 16)]
        for result in results[1:]:
            self.assertAlmostEqual(result["P_dielectric_W"]/results[0]["P_dielectric_W"],
                                   1., delta=2e-5)


if __name__ == "__main__":
    unittest.main()
