"""Open-secondary benchmark accounting without a field solve."""
import unittest

import numpy as np

import benchmark_wall_heat as wall


class WallHeatTests(unittest.TestCase):
    def test_maxwell_rounding(self):
        for primary, back, front, ends, secondary, board in wall.MAXWELL_MW:
            self.assertAlmostEqual(back + front + ends, secondary, delta=1.6e-5)
            self.assertAlmostEqual(primary + secondary, board, delta=1.6e-6)

    def test_open_secondary_heat_includes_barrels_once(self):
        # Put S1 first. Each form acts on both foil currents, even at open S1.
        unit = np.eye(2) * .002
        report = {
            "names": ("P1", "S1"), "f_hz": 500000.,
            "branch": {
                "turns": (("S1", 1), ("P1", 1)),
                "Z_ohm": (10 + 100j)*unit,
                "regions_ohm": {"P1": 3*unit, "S1": 7*unit},
                "sheet_zones_ohm": {k: np.stack([n*unit, unit]) for n, k in
                                    enumerate(("opposite", "facing", "tips"), start=1)},
            },
        }
        # At 1 A peak, each unit contributes 1 mW. S1 tips have 3 plus 1 for vias.
        np.testing.assert_allclose(wall.heat_mw(report, None), [3., 1., 2., 4., 7., 10.])
        cap = {"C_F": 1e-9*np.array([[1., -1.], [-1., 1.]]), "turn_offsets": (.25, 0.)}
        on = wall.heat_mw(report, cap)
        np.testing.assert_allclose(on / on[1], [3., 1., 2., 4., 7., 10.])
        self.assertGreater(on[-1], 10.)
        report["branch"]["between_levels_ohm"] = {"S1": .7*unit}
        split = wall.heat_mw(report, cap, split=True)
        np.testing.assert_allclose(split[:6], on)
        self.assertAlmostEqual(split[3], split[6] + split[7])
        self.assertAlmostEqual(split[7], .7 * split[1])


if __name__ == "__main__":
    unittest.main()
