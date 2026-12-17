"""Checks for the ideal-ring reference used by the external-circuit fixture."""
from dataclasses import replace
import importlib.util
import math
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_foil_prediction import predict_foils
import planar_magnetics_toolkit as pm


def _predict(design, drive, peak=1., **options):
    return predict_foils(design.geometry, design.plan, design.stack, core=design.core,
                         mat=design.material, gap_mm=design.gap_mm, t_adh_um=design.adhesive_um,
                         frequency_hz=5e5, temp_C=100., drive=drive, peak_A=peak, **options)


def _amps(row):
    return complex(row["real_A_peak"], row["imag_A_peak"])


class FoilPredictionTests(unittest.TestCase):
    def test_invalid_source(self):
        design = load_design(TRANSFORMER)
        for drive, peak in (("unknown", 1.), ("S1", 0.), ("P1", -1.),
                            ("S1", math.inf), ("P1", math.nan)):
            with self.subTest(drive=drive, peak=peak), self.assertRaises(ValueError):
                _predict(design, drive, peak)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Ring fields require SciPy")
    def test_secondary_drive_physical_turns_and_zero_net_primary_heat(self):
        design = load_design(TRANSFORMER)
        rows = _predict(design, "S1")
        self.assertEqual([r["layer"] for r in rows], list(range(1, 12)))
        self.assertEqual([r["turn"] for r in rows], [1, 1, 2, 2, 1, 3, 2, 4, 1, 5, 2])
        for r in rows[1::2]:
            self.assertEqual(r["winding"], "P1")
            self.assertEqual(_amps(r), 0j)
            self.assertGreater(r["loss_mW"], 0.)
        for layers in ((1, 5, 9), (3, 7, 11)):
            group = [rows[i - 1] for i in layers]
            self.assertTrue(all(r["winding"] == "S1" for r in group))
            self.assertAlmostEqual(sum(map(_amps, group)), 1 + 0j)
            self.assertGreater(max(abs(_amps(r).imag) for r in group), 0.01)
        matrix = design.matrix(500, "rings")
        for name in ("P1", "S1"):
            heat = sum(r["loss_mW"] for r in rows if r["winding"] == name)
            self.assertAlmostEqual(heat, 500 * matrix["regions_ohm"][name][1][1])
        doubled = _predict(design, "S1", 2.)
        for r, other in zip(rows, doubled):
            self.assertAlmostEqual(_amps(other), 2 * _amps(r))
            self.assertAlmostEqual(other["loss_mW"], 4 * r["loss_mW"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Ring fields require SciPy")
    def test_gapped_four_windings_with_blank_and_reversed_sheet(self):
        base = load_design(TRANSFORMER)
        # Swap the axes of one primary and one secondary. Two open parallel
        # pairs should now circulate with the opposite signs from their roles.
        plan = pm.WindingPlan("transformer", [
            pm.Winding("input", "primary", 1, 2, axis_deg=115.),
            pm.Winding("bias", "primary", 1, axis_deg=295.),
            pm.Winding("out", "secondary", 1, axis_deg=65.),
            pm.Winding("load", "secondary", 1, 2, axis_deg=245.)])
        stack = replace(base.stack, layer_windings=[
            "input", "bias", "load", "-", "out", "load", "input"], layer_turns=None)
        design = replace(base, plan=plan, stack=stack, gap_mm=.15, adhesive_um=5.)
        rows = _predict(design, "bias", .25, pcb_bottom_clearance_mm=.17)
        self.assertEqual([r["layer"] for r in rows], [1, 2, 3, 5, 6, 7])
        amps = np.array(list(map(_amps, rows)))
        self.assertAlmostEqual(amps[1], .25)
        self.assertAlmostEqual(amps[3], 0.)
        self.assertAlmostEqual(amps[0] + amps[5], 0.)
        self.assertAlmostEqual(amps[2] + amps[4], 0.)
        self.assertGreater(min(abs(amps[0]), abs(amps[2])), 1e-4)

        # Apply the unreduced Z to sheet currents with their physical sense.
        # Parallel terminals must have the same complex drop in each pair.
        branch = design.matrix(500, "rings", pcb_bottom_clearance_mm=.17)["branch"]
        magnetic = amps * [-1, 1, 1, -1, 1, -1]
        volts = branch["Z_ohm"] @ magnetic
        self.assertAlmostEqual(volts[0], volts[5])
        self.assertAlmostEqual(volts[2], volts[4])
        self.assertAlmostEqual(sum(r["loss_mW"] for r in rows), 500 * .25 * volts[1].real)


if __name__ == "__main__":
    unittest.main()
