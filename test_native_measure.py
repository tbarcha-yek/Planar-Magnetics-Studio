"""Saved report and field-calculator checks for the native Maxwell pair."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, call

from maxwell_tests.native_pair import _measure


class NativeMeasureTests(TestCase):
    def setUp(self):
        self.design, self.editor, self.fields, self.report = [MagicMock() for _ in range(4)]
        self.design.GetModule.side_effect = {"ReportSetup": self.report,
                                             "FieldsReporter": self.fields}.__getitem__
        self.editor.GetObjectsInGroup.side_effect = lambda group: [
            self.editor.CreateBox.call_args.args[1][2]]
        self.kind = "AC Magnetic"
        self.hz = 500000.
        self.field_mw = iter([1., 3., .9, 2.7, .1, .3])
        self.losses = [.00394, .004]
        self.report.GetAvailableReportTypes.side_effect = lambda: ["Fields", self.kind]
        self.report.GetAvailableSolutions.return_value = [_measure.SOLUTION, "Setup1 : AdaptivePass"]
        self.report.GetAvailableDisplayTypes.return_value = ["Data Table"]
        self.report.GetAllCategories.return_value = ["Resistance", "Inductance", "Loss"]
        self.labels = [f"{q}({a}, {b})" for q in "RL" for a in ("pri", "sec") for b in ("pri", "sec")]
        self.data = dict(zip(self.labels, [.054, -.011, -.011, .008, 193e-6, -76e-6, -76e-6, 31e-6]))
        self.report.GetAllQuantities.side_effect = lambda *args: {
            "Resistance": self.labels[:4][::-1], "Inductance": self.labels[4:][::-1],
            "Loss": ["PerWindingSolidLoss(sec)", "SolidLoss"]}[args[-1]]
        self.report.GetSolutionDataPerVariation.side_effect = self.query
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.log = []

    def query(self, kind, solution, context, families, expressions):
        row = MagicMock()
        row.IsDataComplex.return_value = False
        row.GetSweepValues.return_value = [self.hz]
        if kind == "Fields":
            self.assertEqual(context, [])
            self.assertEqual(families, ["Freq:=", ["All"], "Phase:=", ["0deg"]])
            value = next(self.field_mw)
            if value is None:
                return []
            row.GetRealDataValues.return_value = [value * _measure.SIGMA / 500.]
        elif expressions == ["SolidLoss"]:
            if self.kind == "EddyCurrent" and "Matrix1" not in context:
                return []
            if solution.endswith("AdaptivePass"):
                row.GetSweepValues.return_value = [4., 5.]
                row.GetRealDataValues.return_value = self.losses
            else:
                row.GetRealDataValues.return_value = [.004]
        else:
            self.assertIn("Matrix1", context)
            row.GetRealDataValues.side_effect = lambda expr, si: [self.data[expr]] if si else []
        return [row]

    def trial(self):
        values, issues = _measure.measure(self.design, self.editor, str(self.folder), self.log.append)
        self.design.Analyze.assert_not_called()
        self.design.Save.assert_not_called()
        self.assertEqual(self.editor.CreateBox.call_count, self.editor.Delete.call_count)
        self.assertEqual(self.fields.AddNamedExpression.call_count, self.fields.DeleteNamedExpr.call_count)
        return values, " ".join(issues)

    def test_complete_pair(self):
        for kind in ("AC Magnetic", "EddyCurrent"):
            with self.subTest(kind=kind):
                self.kind = kind
                self.field_mw = iter([1., 3., .9, 2.7, .1, .3])
                m, flags = self.trial()
                self.assertFalse(flags, flags)
                for name, expected in (("Whole", (1., 3., 4.)), ("PCB", (.9, 2.7, 3.6)),
                                       ("Leads", (.1, .3, .4))):
                    for key, value in zip(("P1", "S1", "total"), expected):
                        self.assertAlmostEqual(m[name+"_"+key+"_mW"], value)
                for prefix, unit, expected in (("R", "mOhm", (54, -11, -11, 8)),
                                               ("L", "uH", (193, -76, -76, 31))):
                    for index, value in zip(("11", "12", "21", "22"), expected):
                        self.assertAlmostEqual(m[prefix+index+"_"+unit], value)
                self.assertEqual(m["SolidLoss_mW"], 4.)
                self.assertAlmostEqual(m["LastPassChange_pct"], 100*(4/3.94-1))
                with (self.folder/"solid_loss_by_pass.csv").open() as f:
                    self.assertEqual(list(csv.reader(f)), [["pass", "SolidLoss_mW"],
                                                          ["4", "3.94"], ["5", "4"]])
        self.assertEqual(self.fields.CalcOp.call_args_list.count(call("Domain")), 8)
        self.assertEqual(self.fields.EnterQty.call_args_list, [call("J")] * 24)
        self.assertEqual(self.fields.CalcOp.call_args_list.count(call("Conj")), 12)

    def test_independent_missing_slab_and_matrix(self):
        self.field_mw = iter([1., 3., None, 2.7, .1, .3])
        self.labels.pop()
        m, flags = self.trial()
        self.assertIn("Matrix1 unavailable", flags)
        self.assertIn("PCB P1 field unavailable", flags)
        self.assertNotIn("R22_mOhm", m)
        self.assertNotIn("PCB_total_mW", m)
        self.assertAlmostEqual(m["PCB_S1_mW"], 2.7)
        self.assertAlmostEqual(m["Whole_total_mW"], 4.)
        self.assertAlmostEqual(m["Leads_total_mW"], .4)

    def test_missing_or_wrong_sample(self):
        self.hz = 400000.
        m, flags = self.trial()
        self.assertEqual(m, {})
        self.assertIn("500 kHz", flags)
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 6)
        self.assertEqual(self.editor.Delete.call_count, 2)

    def test_history_must_correspond_to_last_adaptive(self):
        self.losses = [.004, .006]
        m, flags = self.trial()
        self.assertIn("Last available pass differs from LastAdaptive", flags)
        self.assertNotIn("LastPassChange_pct", m)
        self.assertAlmostEqual(m["SolidLoss_mW"], 4.)

    def test_preserve_nonreciprocity_and_flag_accounting(self):
        self.data["R(sec, pri)"] = -.012
        self.data["R(sec, sec)"] = .009
        self.losses = [.003, .004]
        self.field_mw = iter([1., 4., .9, 2.7, .1, .3])
        m, flags = self.trial()
        self.assertAlmostEqual(m["R21_mOhm"], -12.)
        self.assertAlmostEqual(m["R12_mOhm"], -11.)
        for warning in ("R12 and R21", "Whole vs R22/2", "Whole vs native",
                        "Native Solid Loss vs R22/2", "S1 PCB + leads", "last two"):
            self.assertIn(warning, flags)
