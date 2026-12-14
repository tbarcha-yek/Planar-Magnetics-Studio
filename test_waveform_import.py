"""Input polarity and physical time checks for sampled winding waveforms."""
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from planar_magnetics_toolkit import waveform_spectrum
from planar_magnetics_waveforms import read_waveforms


class WaveformImportTests(unittest.TestCase):
    def read(self, data, names=("P1", "S1"), f_hz=None, encoding="utf-8"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.csv"
            path.write_text(data, encoding=encoding)
            return read_waveforms(path, names, f_hz)

    def test_gapped_flyback_example_matches_run_guide(self):
        path = Path(__file__).resolve().parent / "examples" / "05_flyback_currents.csv"
        report = read_waveforms(path, ("P1", "S1"))
        self.assertAlmostEqual(report["f_hz"], 350e3)
        self.assertEqual(report["source"], path.name)
        p, s = report["segments"].values()
        self.assertEqual(len(p), 3)
        self.assertAlmostEqual(p[0][1], .28)
        self.assertEqual(p[1][2], 0.)
        self.assertEqual(s[0][3], 0.)
        self.assertAlmostEqual(s[1][2], 2*p[0][3])
        primary = waveform_spectrum(p, 15)
        secondary = waveform_spectrum(s, 15)
        self.assertAlmostEqual(primary["rms"], 1.2573)
        self.assertAlmostEqual(secondary["rms"], 2.5146)
        self.assertAlmostEqual(secondary["mean"], 2*primary["mean"])
        # The secondary triangle is twice the primary, reflected about the
        # commutation time. Check each harmonic's phase as well as amplitude.
        phase = np.exp(-2j*np.pi*.56*np.arange(1, 16))
        np.testing.assert_allclose(secondary["c"], 2*primary["c"].conj()*phase, atol=2e-14)

    def test_headers_reordered_units_bom_and_extra_trace(self):
        result = self.read('\ufeff"I(S1) [mA]"\t"Time (µs)"\tVout\t"p1 (A)"\n'
                           '-2500\t804\t28\t1\n0\t804.5\t30\t0\n0\t806\t31\t0\n')
        self.assertEqual(result["f_hz"], 500000.)
        self.assertIn("Ignored 1", result["note"])
        p, s = result["segments"].values()
        self.assertEqual(p[0], (0., .25, 1., 0.))
        self.assertEqual(s[0], (0., .25, -2.5, 0.))
        self.assertEqual(s[-1][1], 1.)

    def test_nonuniform_grids_preserve_sign_and_phase(self):
        result = self.read("t,P1,S1\n-1e-6,-2,1\n-6e-7,-1.2,.6\n1e-6,2,-1\n", f_hz=500e3)
        self.assertIn("period boundary", result["note"])
        a, b = [waveform_spectrum(parts, 8) for parts in result["segments"].values()]
        self.assertAlmostEqual(a["mean"], 0.)
        self.assertAlmostEqual(a["rms"], 2 / math.sqrt(3))
        np.testing.assert_allclose(a["c"], 2j / (np.pi * np.arange(1, 9)), atol=2e-15)
        np.testing.assert_allclose(b["c"], -.5*a["c"], atol=2e-15)

    def test_one_port_rounded_period_and_edge_jump(self):
        record = self.read("Time_ns;I(P1)/μA\n0;0\n0;1000000\n2857;1000000\n2857;0\n",
                           "P1", f_hz=350000., encoding="utf-16")
        self.assertEqual(record["f_hz"], 350000.)
        self.assertEqual(record["segments"], {"P1": [(0., 1., 1., 1.)]})
        self.assertNotIn("period boundary", record["note"])

    def test_missing_duplicated_and_wrong_channels_are_not_inferred(self):
        for header in ("time,P10,S1", "time,P1,I(P1),S1", "Time,t,P1,S1", "time,P1 [V],S1",
                       "freq,P1,S1", "time [ms],P1 [MA],S1", "Time,P1 RMS,S1"):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.read(header + "\n0,1,2\n1,2,3\n")
        with self.assertRaises(ValueError):
            self.read("time,P1,p1\n0,1,2\n1,2,3", ("P1", "p1"))

    def test_reject_bad_duration_and_unusable_data(self):
        for data in ("", "0,1,2", "0,1,2\n0,2,3", "1,1,2\n0,1,2", "0,1,2\n1,1,",
                     "0,1,2\n1,1", "0,1,2\n1,1,NaN", "0,1,2\ninf,1,1", "0,1,2\n1,-inf,3"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.read("time,P1,S1\n" + data)
        for f in (-10., 0., math.inf, math.nan, 500000., 150000.):
            with self.subTest(f=f), self.assertRaises(ValueError):
                self.read("time [us],P1,S1\n0,1,2\n4,1,2", f_hz=f)


if __name__ == "__main__":
    unittest.main()
