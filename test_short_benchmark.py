"""Regression cases for importing a locally generated direct-short CSV."""
import contextlib
import io
import math
import tempfile
import unittest
from pathlib import Path

import benchmark_winding_field as bench


class DirectShortBenchmarkTests(unittest.TestCase):
    # Synthetic example with 2 A peak. Changing this to 2 A RMS would double the loss.
    BASE = ("quantity,value\nfrequency_Hz,500000\nprimary_peak_A,2\n"
            "P1_W,0.010\nS1_W,0.013\nWmag_avg_J,5e-7\n")

    def write_input(self, content):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "short_circuit.csv"
        path.write_text(content, encoding="utf-8-sig")
        return path

    def test_peak_energy_and_loss_conversion(self):
        data = bench.read_direct_short_csv(self.write_input(self.BASE))
        self.assertAlmostEqual(data["Rsc_copper_mOhm"], 11.5)
        self.assertAlmostEqual(data["Lsc_energy_nH"], 500.0)
        self.assertIsNone(bench.direct_drive_currents(data))

    def test_converts_current_polarity_phase_and_peak_to_rms(self):
        extra = ("Ipri_peak_real_A,0\nIpri_peak_imag_A,2\n"
                 "Isec_peak_real_A,3\nIsec_peak_imag_A,4\n")
        data = bench.read_direct_short_csv(self.write_input(self.BASE + extra))
        currents = bench.direct_drive_currents(data)
        self.assertAlmostEqual(currents["P1"], 2j / math.sqrt(2))
        self.assertAlmostEqual(currents["S1"], -(3 + 4j) / math.sqrt(2))

    def test_rejects_inconsistent_inputs(self):
        for extra in ("Rsc_copper_mOhm,23\n", "primary_peak_A,2\n",
                      "Isec_peak_real_A,1\n", "Lsc_energy_nH,nan\n",
                      "copper_sigma_S_per_m,58000000\n"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                bench.read_direct_short_csv(self.write_input(self.BASE + extra))

    def test_reports_both_reference_planes_with_or_without_observed_secondary(self):
        for extra, label in (("", "omits the secondary phasor"),
                             ("Isec_peak_real_A,5\nIsec_peak_imag_A,0\n", "measured complex currents")):
            with self.subTest(extra=extra):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    bench.direct_short_comparison(self.write_input(self.BASE + extra), "standard", "layers")
                report = output.getvalue()
                for expected in (label, "Intrinsic winding short R", "Top-fed PCB with fixture series R",
                                 "complete fixture field energy L", "Top terminal feeds", "| Total |"):
                    self.assertIn(expected, report)


if __name__ == "__main__":
    unittest.main()
