"""Offline ReportSetup contract tests. No AEDT installation required."""
import unittest
from unittest.mock import Mock, call

from maxwell_tests.aphi_2026 import _read_matrix


class MatrixReader(unittest.TestCase):
    def setup_catalog(self, signals):
        self.signals = signals
        self.design = Mock(spec=["GetModule"])
        self.report = self.design.GetModule.return_value
        r = self.report
        r.GetAvailableReportTypes.return_value = ["Fields", "AC Magnetic A-Phi"]
        r.GetAvailableDisplayTypes.return_value = ["Data Table"]
        r.GetAvailableSolutions.return_value = ["Setup1 : LastAdaptive"]
        r.GetAllCategories.return_value = ["Winding Loss", "Resistance", "Inductance"]
        self.labels = ["%s(%s, %s)" % (q, a, b) for q in "RL" for a in signals for b in signals]
        self.groups = {"Resistance": self.labels[3::-1], "Inductance": self.labels[7:3:-1]}
        r.GetAllQuantities.side_effect = lambda *args: self.groups[args[-1]]
        self.row = Mock()
        r.GetSolutionDataPerVariation.return_value = [self.row]
        self.row.GetSweepValues.return_value = [200000, 500000]
        self.row.IsDataComplex.return_value = False
        # Deliberately distinguish 12 and 21 to detect copying or transposition.
        values = [.054, -.011, -.012, .008, 193e-6, -77e-6, -78e-6, 31e-6]
        data = dict(zip(self.labels, values))
        self.row.GetRealDataValues.side_effect = lambda expr, si: [0, data[expr]]

    def setUp(self):
        self.setup_catalog(["pri", "sec"])

    def read(self):
        return _read_matrix.read(self.design, self.signals, lambda message: None)

    def test_b_and_c(self):
        for signals in (["pri", "sec"], ["pri_Pos", "sec_Pos"]):
            self.setup_catalog(signals)
            self.groups["Resistance"].append("R(pri_Neg, sec_Neg)")
            r, l = self.read()
            self.assertEqual(r, [54, -11, -12, 8])
            self.assertEqual(l, [193, -77, -78, 31])
            self.design.GetModule.assert_called_once_with("ReportSetup")
            self.report.GetSolutionDataPerVariation.assert_called_once_with(
                "AC Magnetic A-Phi", "Setup1 : LastAdaptive",
                ["Context:=", "Matrix1", "Domain:=", "Sweep"], ["Freq:=", ["All"]], self.labels)
            self.row.GetSweepValues.assert_called_once_with("Freq", True)
            self.row.GetRealDataValues.assert_has_calls([call(e, True) for e in self.labels])

    def test_missing_off_diagonal(self):
        self.groups["Resistance"].remove("R(pri, sec)")
        self.groups["Resistance"].append("R(pri, sec_Pos)")
        with self.assertRaisesRegex(ValueError, "Solutions > Matrix"):
            self.read()
        self.report.GetSolutionDataPerVariation.assert_not_called()

    def test_ambiguous_quantity(self):
        self.groups["Inductance"].append("L(pri,sec)")
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.read()

    def test_ambiguous_report(self):
        self.report.GetAvailableReportTypes.return_value = ["AC Magnetic", "EddyCurrent"]
        with self.assertRaisesRegex(ValueError, "2 complete"):
            self.read()

    def test_missing_solution(self):
        self.report.GetAvailableSolutions.return_value = ["Setup2 : LastAdaptive"]
        with self.assertRaisesRegex(ValueError, "0 complete"):
            self.read()
        self.report.GetAllCategories.assert_not_called()

    def test_wrong_variations(self):
        for variation in ([], [self.row, self.row]):
            self.report.GetSolutionDataPerVariation.return_value = variation
            with self.assertRaisesRegex(ValueError, "one saved variation"):
                self.read()

    def test_wrong_frequency(self):
        for points in ([5, 500], [500000, 500000]):
            self.row.GetSweepValues.return_value = points
            with self.assertRaisesRegex(ValueError, "500 kHz point"):
                self.read()

    def test_invalid_diagonal(self):
        self.row.GetRealDataValues.side_effect = None
        for values in ([1], [1, 0], [1, -1], [1, float("inf")], [1, float("nan")]):
            self.row.GetRealDataValues.return_value = values
            with self.assertRaisesRegex(ValueError, "Solutions > Matrix"):
                self.read()

    def test_complex(self):
        self.row.IsDataComplex.return_value = True
        self.row.GetImagDataValues.return_value = [0, 1]
        with self.assertRaisesRegex(ValueError, "Unexpected complex"):
            self.read()

    def test_report_api_failure(self):
        self.report.GetAllCategories.side_effect = RuntimeError("Report not available")
        with self.assertRaisesRegex(ValueError, "Report not available.+Solutions > Matrix"):
            self.read()
