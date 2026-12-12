"""Terminal conditions, RMS normalization and stackup accounting in the AC analysis."""
import unittest
from dataclasses import replace

import numpy as np

import planar_magnetics_toolkit as pm
from benchmark_winding_field import TRANSFORMER, load_design


class ShortedPortTests(unittest.TestCase):
    def setUp(self):
        # Latest 500 kHz, 100 °C PM_FWX_01 Maxwell secondary-only run, raw polarity.
        self.matrix = {
            "names": ["pri", "sec"], "f_hz": 500e3,
            "R_ohm": np.array([[53.844392, -11.549736], [-11.549736, 8.196151]]) * 1e-3,
            "L_field_H": np.array([[193.822436, -77.524272], [-77.524272, 31.012525]]) * 1e-6,
        }

    def test_reference_short_and_polarity(self):
        m = self.matrix
        short = pm.shorted_winding_impedance(m, "pri", "sec")
        self.assertAlmostEqual(1e3 * short["R_ohm"], 47.3175967, places=6)
        self.assertAlmostEqual(1e9 * short["L_H"], 29.3559127, places=5)
        currents = np.array(list(short["currents"].values()))
        z = m["R_ohm"] + 2j * np.pi * m["f_hz"] * m["L_field_H"]
        np.testing.assert_allclose(z @ currents, [short["Z_ohm"], 0], atol=1e-12)
        self.assertAlmostEqual(np.vdot(currents, m["R_ohm"] @ currents).real, short["R_ohm"])
        reverse = np.array([[1, -1], [-1, 1]])
        flipped = dict(m, R_ohm=m["R_ohm"] * reverse, L_field_H=m["L_field_H"] * reverse)
        other = pm.shorted_winding_impedance(flipped, "pri", "sec")
        self.assertEqual(short["Z_ohm"], other["Z_ohm"])
        self.assertEqual(short["current_ratio"], -other["current_ratio"])

    def test_third_port_remains_open_even_if_it_has_induced_voltage(self):
        m = {"names": ["P1", "S1", "S2"], "f_hz": 1e5, "R_ohm": np.eye(3) * 1e-2,
             "L_field_H": np.array([[25, 9, 4], [9, 4, 1.8], [4, 1.8, 1]]) * 1e-6}
        z = m["R_ohm"] + 2j * np.pi * m["f_hz"] * m["L_field_H"]
        for driven, shorted in (("P1", "S1"), ("S2", "P1")):
            report = pm.shorted_winding_impedance(m, driven, shorted)
            remaining, = set(m["names"]) - {driven, shorted}
            self.assertEqual(report["currents"][remaining], 0j)
            terminal = dict(zip(m["names"], z @ list(report["currents"].values())))
            self.assertAlmostEqual(abs(terminal[shorted]), 0)
            self.assertAlmostEqual(terminal[driven], report["Z_ohm"])
            self.assertGreater(abs(terminal[remaining]), 0)

    def test_invalid_short_or_incomplete_input(self):
        for driven, shorted in (("pri", "pri"), ("aux", "sec")):
            with self.assertRaises(ValueError):
                pm.shorted_winding_impedance(self.matrix, driven, shorted)
        for key, val in (("R_ohm", [[np.inf]]), ("f_hz", 0.0), ("L_field_H", [[]])):
            with self.assertRaises(ValueError):
                pm.shorted_winding_impedance(dict(self.matrix, **{key: val}), "pri", "sec")


class StackupAccountingTests(unittest.TestCase):
    def test_complex_drive_with_blank_and_series_links(self):
        d = load_design(TRANSFORMER)
        stack = replace(d.stack, layer_windings=d.stack.layer_windings[:1] + [pm.BLANK_LAYER]
                        + d.stack.layer_windings[1:], layer_turns=d.stack.layer_turns[:1]
                        + [None] + d.stack.layer_turns[1:])
        matrix = pm.ac_resistance_matrix(d.geometry, d.plan, stack, 5e5, 100, core=d.core,
                                         mat=d.material, gap_mm=0, solver="layers")
        drive = {"P1": 1j, "S1": -2 + .8j}
        profile = pm.stackup_field_profile(matrix, drive)
        self.assertEqual([(s["top_layer"], s["bottom_layer"]) for s in profile["spacers"]][:2],
                         [(1, 3), (3, 4)])
        self.assertGreater(profile["spacers"][0]["thickness_mm"], stack.dielectric_mm)
        self.assertTrue(all(s["energy_J"] >= 0 for s in profile["spacers"]))
        self.assertGreater(profile["spacer_energy_J"], 0.0)
        for name in matrix["names"]:
            heat = sum(f["P_W"] for f in profile["foils"] if stack.layer_windings[f["layer"]-1] == name)
            self.assertAlmostEqual(heat + profile["link_loss_W"][name],
                                   pm.matrix_copper_loss(matrix, drive)["windings"][name]["P_W"])
        scale = 2j
        doubled = pm.stackup_field_profile(matrix, {n: i * scale for n, i in drive.items()})
        self.assertAlmostEqual(doubled["P_W"], 4 * profile["P_W"])
        np.testing.assert_allclose([s["energy_J"] for s in doubled["spacers"]],
                                   [4 * s["energy_J"] for s in profile["spacers"]], rtol=1e-10, atol=1e-20)
        foil = profile["foils"][0]
        self.assertAlmostEqual(doubled["foils"][0]["I_A"], scale * foil["I_A"])


if __name__ == "__main__":
    unittest.main()
