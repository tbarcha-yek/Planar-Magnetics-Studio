"""Offline ReportSetup contract tests. No AEDT installation required."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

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
        count = len(signals)**2
        self.groups = {"Resistance": self.labels[:count][::-1], "Inductance": self.labels[count:][::-1]}
        r.GetAllQuantities.side_effect = lambda *args: self.groups[args[-1]]
        self.row = Mock()
        r.GetSolutionDataPerVariation.return_value = [self.row]
        self.row.GetSweepValues.return_value = [200000, 500000]
        self.row.IsDataComplex.return_value = False
        # Deliberately distinguish 12 and 21 to detect copying or transposition.
        values = [.054, -.011, -.012, .008, 193e-6, -77e-6, -78e-6, 31e-6]
        if count == 64:
            values = [(k + .1234567890123456) / 1.e3 for k in range(count)]
            values += [(k + 100.) * (-1 if k % 9 else 1) / 1.e6 for k in range(count)]
        self.data = dict(zip(self.labels, values))
        self.row.GetRealDataValues.side_effect = lambda expr, si: [0, self.data[expr]]

    def setup_pins(self):
        self.setup_catalog(["PM_PCB1_PM_W%02d_PM_Lands_PM_W%02d_IN_%02d" % (w, w, k)
                            for w in (1, 2) for k in range(1, 5)])

    def setUp(self):
        self.setup_catalog(["pri", "sec"])

    def read(self):
        return _read_matrix.read(self.design, self.signals, lambda message: None)

    def test_two_signals(self):
        for signals in (["pri", "sec"], ["InputA", "InputB"]):
            self.setup_catalog(signals)
            self.groups["Resistance"].append("R(pri_ref, sec_ref)")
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
        self.groups["Resistance"].append("R(pri, sec_ref)")
        with self.assertRaisesRegex(ValueError, "Solutions > Matrix"):
            self.read()
        self.report.GetSolutionDataPerVariation.assert_not_called()

    def test_case_c_from_port_names_through_reduction(self):
        from maxwell_tests.aphi_2026 import _case, _export
        self.setup_pins()
        names, _ = _case.terminals("C", {"P1": "PM_PCB1_PM_W01", "S1": "PM_PCB1_PM_W02"})
        self.assertEqual(names, self.signals)
        # Four equal leads per winding add one quarter of each lead impedance.
        for n, expr in enumerate(self.labels):
            i, j = divmod(n % 64, 8)
            common = [0.050, -0.011, -0.011, 0.008] if n < 64 else [193e-6, -77e-6, -77e-6, 31e-6]
            lead = .004 if n < 64 else .004e-6
            self.data[expr] = common[(i // 4)*2 + j // 4] + (lead if i == j else 0.)
        with TemporaryDirectory() as tmp:
            r, l = _export.READ(self.design, names, lambda s: None, tmp)
            self.assertTrue((Path(tmp) / "matrix_contacts.csv").exists())
            for x, y in zip(r + l, [51., -11., -11., 9., 193.001, -77., -77., 31.001]):
                self.assertAlmostEqual(x, y, places=7)

    def test_pin_matrices_order_units_and_file(self):
        self.setup_pins()
        log = []
        reduced = ([54., -11., -11., 8.], [193., -77., -77., 31.])
        reducer = Mock(return_value=reduced)
        with TemporaryDirectory() as tmp, patch.object(
                _read_matrix.runpy, "run_path", return_value={"reduce_contacts": reducer}) as load:
            self.assertEqual(_read_matrix.read(self.design, self.signals, log.append, tmp), reduced)
            load.assert_called_once_with(str(Path(_read_matrix.HERE) / "_parallel.py"))
            self.assertEqual(self.report.GetSolutionDataPerVariation.call_args.args[-1], self.labels)
            self.assertEqual(self.row.GetRealDataValues.call_args_list, [call(e, True) for e in self.labels])
            r, l = reducer.call_args.args
            self.assertEqual(r, [self.data[k] * 1.e3 for k in self.labels[:64]])
            self.assertEqual(l, [self.data[k] * 1.e6 for k in self.labels[64:]])
            with (Path(tmp) / "matrix_contacts.csv").open(encoding="utf-8") as f:
                raw = list(csv.DictReader(f))
            self.assertEqual(len(raw), 64)
            for k, row in enumerate(raw):
                self.assertEqual(row["row_signal"], self.signals[k // 8])
                self.assertEqual(row["col_signal"], self.signals[k % 8])
                self.assertEqual((float(row["R_mOhm"]), float(row["L_uH"])), (r[k], l[k]))
        self.assertTrue(any("Reduced 8x8" in line for line in log))

    def test_pin_missing_coefficient_is_never_mirrored(self):
        self.setup_pins()
        self.groups["Inductance"].remove(self.labels[-2])
        with patch.object(_read_matrix.runpy, "run_path") as load:
            with self.assertRaisesRegex(ValueError, "Solutions > Matrix.*complete 8x8"):
                self.read()
            load.assert_not_called()
        self.report.GetSolutionDataPerVariation.assert_not_called()

    def test_pin_duplicate_or_invalid_shape(self):
        self.setup_pins()
        for bad in (self.signals[:-1], self.signals[:7] + [self.signals[0].upper()]):
            with self.assertRaisesRegex(ValueError, "distinct"):
                _read_matrix.read(self.design, bad, Mock())
        self.report.GetAvailableReportTypes.assert_not_called()

    def test_last_pin_diagonals(self):
        self.setup_pins()
        for k in (63, 127):
            with patch.dict(self.data, {self.labels[k]: 0.}):
                with self.assertRaisesRegex(ValueError, "Invalid value"):
                    self.read()

    def test_pin_csv_survives_reduction_failure(self):
        self.setup_pins()
        reducer = Mock(side_effect=ValueError("singular"))
        with TemporaryDirectory() as tmp, patch.object(
                _read_matrix.runpy, "run_path", return_value={"reduce_contacts": reducer}):
            with self.assertRaisesRegex(ValueError, "singular"):
                _read_matrix.read(self.design, self.signals, Mock(), tmp)
            self.assertTrue((Path(tmp) / "matrix_contacts.csv").is_file())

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
