"""Studio comparison and ER23 benchmark checks. No installed Elmer required."""
from dataclasses import replace
import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer_pcb import DRIVES, fixture, verify
from planar_magnetics_elmer import Solution
from planar_magnetics_elmer_pcb import Solid
import planar_magnetics_elmer_pcb_reference as pcb


class PCBReferenceTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Studio plated model requires SciPy")
    def test_released_studio_wall_model(self):
        # Studio 7.30.0 Physics Guide, Standard plated model at the wall.
        # The older campaign preview in catalog.json has different results.
        for case, r, l, opp, foil, quad in (
                ("X01", [[41.32851837, 3.91004957], [3.91004957, 9.79376268]],
                 [[123.47714135, 61.71845109], [61.71845109, 30.87766749]],
                 [30.483035, 1.948650, 32.431685],
                 [2.12683, 2.32563, 2.51318, 2.89749, 11.49458, 5.5074, 1.81058, .64339],
                 [15.766860, 24.484924]),
                ("X02", [[40.84882061, 4.08209638], [4.08209638, 10.35500383]],
                 [[123.48106994, 61.69912257], [61.69912257, 30.87841394]],
                 [31.085855, 1.884370, 32.970225],
                 [2.21922, 2.41714, 2.60060, 2.76952, 11.19694, 5.76101, 1.85707, .76610],
                 [16.576707, 24.557711])):
            with self.subTest(case=case):
                design = fixture(case)
                self.assertEqual(pcb.reference_name(design), "Studio plated")
                ref = pcb.reference(design)
                m = design.model
                np.testing.assert_allclose(1e3*ref.impedance.real, r, rtol=1.e-6)
                np.testing.assert_allclose(1e6*ref.impedance.imag/(2*np.pi*m.frequency_hz),
                                           l, rtol=1.e-6)
                drive = np.array(DRIVES["OPP"])

                def heat(forms):
                    return 500*(drive @ forms @ drive).real

                np.testing.assert_allclose(heat(ref.layer_grams), foil, atol=1.e-5)
                np.testing.assert_allclose([heat(ref.pcb_grams).sum(), heat(ref.lead_grams).sum(),
                                            ref.heat_mw(drive).sum()], opp, atol=1.e-5)
                np.testing.assert_allclose(ref.heat_mw(DRIVES["Q"]), quad, atol=1.e-5)
                # Both secondary leads and barrels carry induced losses with S open.
                self.assertGreater(ref.lead_grams[1, 0, 0].real, 0.)
                self.assertGreater(ref.via_grams[1, 0, 0].real, 0.)
                # Parallel foils of each turn must carry the winding current in sum.
                for p, turn in set(zip(m.ports, m.turns)):
                    mask = (np.array(m.ports) == p) & (np.array(m.turns) == turn)
                    np.testing.assert_allclose(ref.currents[mask].sum(axis=0), np.eye(2)[p],
                                               atol=1.e-10)
                with self.assertRaises(ValueError):
                    ref.heat_mw([1, np.nan])

    def test_jog_and_lower_exit_have_no_straight_pin_comparison(self):
        design = fixture("X01")
        with patch.object(pcb.pm, "ac_resistance_matrix") as solve:
            for side, end in ((-1, 2.), (1, 4.)):
                route = ([("P1", "in", 1., 2., end)], 1., side, 0., 0.)
                with patch.object(pcb, "_lead_routes", return_value=route):
                    with self.assertRaisesRegex(pcb.UnsupportedReference, "straight upper"):
                        pcb.reference(design)
            solve.assert_not_called()

    def test_fixed_lead_extension_and_invalid_report(self):
        design = fixture("X02")
        design = replace(design, d=replace(design.d, via_drill_mm=None))
        self.assertEqual(pcb.reference_name(design), "Studio coupled")
        m = design.model
        zeros = {k: np.zeros((2, 2)) for k in m.names}
        # Synthetic two-port report for a fixed-current series extension.
        turns = tuple((m.names[p], turn) for p, turn in zip(m.ports, m.turns))
        wall = dict(names=m.names, branch={"turns": turns},
                    active_layer_indices=[0, 1, 2, 3, 7, 8, 9, 10],
                    f_hz=m.frequency_hz, temp_C=m.temperature_c, terminal_feed="maxwell_top",
                    sheet_current_real=np.zeros((8, 2)), sheet_current_imag=np.zeros((8, 2)),
                    foil_regions_ohm=np.zeros((8, 2, 2)), foil_regions_imag_ohm=np.zeros((8, 2, 2)),
                    via_regions_ohm=zeros, via_regions_imag_ohm=zeros,
                    fixture_R_ohm={"P1": .002, "S1": .003},
                    regions_ohm={"P1": np.diag([.002, 0]), "S1": np.diag([0, .003])},
                    regions_imag_ohm=zeros, R_ohm=np.diag([.002, .003]), L_field_H=np.eye(2))
        with patch.object(pcb.pm, "ac_resistance_matrix", return_value={}) as solve, \
                patch.object(pcb, "build_terminals", return_value={"boundary": wall}):
            ref = pcb.reference(design)
            self.assertEqual(solve.call_args.kwargs["solver"], "coupled")
            np.testing.assert_allclose(ref.heat_mw([1., 2j]), [1., 6.])
            wall["R_ohm"] *= 2
            with self.assertRaises(ArithmeticError):
                pcb.reference(design)
            wall["active_layer_indices"][4] = 4
            with self.assertRaisesRegex(ValueError, "physical layers"):
                pcb.reference(design)

    def test_benchmark_checks_both_layouts_and_every_drive(self):
        for case in ("X01", "X02"):
            m = fixture(case).model
            regions = [Solid(label, p, "foil", 0., .07, None)
                       for label, p in zip(m.labels, m.ports)]
            for p, count in enumerate((20, 12)):
                for k in range(count):
                    regions.append(Solid(f"V{p}_{k}", p, "via", 0., 1., None))
                for kind in ("lead_in", "lead_out"):
                    regions.append(Solid(f"{p}_{kind}", p, kind, 1., 2., None))
            grams = np.repeat(np.eye(2, dtype=complex)[None], len(regions), axis=0)
            result = Solution(grams.sum(axis=0), np.zeros((8, 2)), grams)
            level = SimpleNamespace(solution=result)
            study = SimpleNamespace(model=m, levels=[level], grid=SimpleNamespace(regions=regions))
            verify(case, study)
            # Disrupt only quadrature heat, keeping all in-phase totals intact.
            grams[0, 0, 1], grams[0, 1, 0] = .5j, -.5j
            with self.assertRaisesRegex(ArithmeticError, "Q"):
                verify(case, study)
            regions[-1] = replace(regions[-1], kind="lead_in")
            with self.assertRaisesRegex(ValueError, "terminal count"):
                verify(case, study)


if __name__ == "__main__":
    unittest.main()
