"""Saved field-only screens. All AEDT responses below are synthetic."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from maxwell_tests.aphi_2026 import _export as out


def source_ports(case):
    return (["MyLayout_PM_W01"] if case == "C0" else []) + ["MyLayout_PM_W02"]


class Reports:
    def __init__(self, case):
        self.requested = []
        self.freq = 500000
        self.data = {"SolidLoss": .004}
        for port in source_ports(case):
            count = 1 if case in ("C1", "C2") else 4
            secondary = port.endswith("W02")
            for n in range(1, count+1):
                current = 1./count if secondary else 0.
                if count == 4:
                    current += (20j if n % 2 else -20j)
                for stem, i in ((f"IN_{n:02d}", current), (f"OUT_{n:02d}_ref", -current)):
                    name = f"{port}_PM_Lands_{port[-6:]}_{stem}"
                    self.data[f"TerminalCurrent({name})"] = i
                    self.data[f"TerminalVoltage({name})"] = .008+45j if stem.startswith("IN") else 0j
        self.data["TerminalCurrent(MyLayout_PM_W02)"] = 1.  # excludes overall proxy totals

    def GetAllCategories(self, *args):
        return ["Loss", "Terminal Current", "Terminal Voltage", "R", "L"]

    def GetAllQuantities(self, kind, table, sol, context, group):
        self.requested.append((context, group))
        return [expr for expr in self.data if group.replace(" ", "") in expr]

    def GetAvailableSolutions(self, kind):
        return ["Setup1 : AdaptivePass", out.SOLUTION]

    def GetSolutionDataPerVariation(self, kind, sol, context, axis, exprs):
        expr, = exprs
        if sol == out.SOLUTION:
            xs, values = [self.freq], [self.data[expr]]
        else:
            xs, values = [5, 6, 7], [.0041, .004, float("nan")]
        return [SimpleNamespace(GetSweepValues=lambda *args: xs,
                                IsDataComplex=lambda *args: True,
                                GetRealDataValues=lambda key, si: [v.real * (1 if si else 1000) for v in values],
                                GetImagDataValues=lambda key, si: [v.imag for v in values])]


class FieldOnlyTests(TestCase):
    def trial(self, case, report, split=True):
        d, ed = MagicMock(), MagicMock()
        d.GetModule.return_value = report
        ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
        powers = [4.] + [1./35 if key == "P1" else 3./35 for _, key, _ in out.REGIONS()]
        with (TemporaryDirectory() as tmp, patch.object(out, "READ") as read,
              patch.object(out, "power", side_effect=powers if split else ValueError("missing fields")),
              patch.object(out, "integral", return_value=0)):
            out.export(d, ed, case, source_ports(case), "Fixture", tmp, lambda msg: None)
            d.ExportConvergence.assert_called_once()
            d.Analyze.assert_not_called()
            read.assert_not_called()
            self.assertTrue(all("Matrix1" not in ctx and group not in ("R","L")
                                for ctx, group in report.requested))
            self.assertEqual(ed.Delete.call_count, 71 if split else 1)
            if split:
                self.assertEqual(len((Path(tmp)/"board_boxes.csv").read_text().splitlines()), 71)
            result = (Path(tmp)/"summary.txt").read_text()
            self.assertNotIn("Matrix", result)
            return result

    def test_no_matrix_native_and_contact_checks(self):
        for case in ("C0", "C4", "C1"):
            with self.subTest(case=case):
                result = self.trial(case, Reports(case))
                self.assertIn("Native Solid Loss   4 mW", result)
                self.assertIn("70 boxes", result)
                self.assertIn("sum +1 +0j A", result)
                self.assertIn("sum -1 +0j A", result)
                self.assertEqual("P1 IN" in result, case == "C0")
                self.assertEqual("max |pin| 1 A" in result, case == "C1")
                self.assertIn("0.5 Re sum(V conj(I))   4 mW", result)
                self.assertIn("5 = 4.1   6 = 4", result)
                self.assertNotIn("7 =", result)
                self.assertNotIn("CHECK", result)

    def test_missing_contact_or_extra_proxy_never_implies_terminal_power(self):
        report = Reports("C4")
        del report.data["TerminalCurrent(MyLayout_PM_W02_PM_Lands_PM_W02_IN_03)"]
        text = self.trial("C4", report)
        self.assertIn("Missing S1 IN contact", text)
        self.assertNotIn("Re sum", text)
        text = self.trial("C1", Reports("C0"))
        self.assertIn("Unexpected contacts", text)
        self.assertNotIn("Re sum", text)

    def test_net_drive_and_power_discrepancy(self):
        report = Reports("C1")
        report.data["TerminalCurrent(MyLayout_PM_W02_PM_Lands_PM_W02_IN_01)"] = 2.
        report.data["SolidLoss"] = .005
        text = self.trial("C1", report)
        self.assertIn("phasor sum differs", text)
        self.assertIn("PCB power differs", text)
        self.assertIn("Terminal power differs", text)

    def test_preserve_partial_results(self):
        report = Reports("C1")
        text = self.trial("C1", report, split=False)
        self.assertIn("Native Solid Loss   4 mW", text)
        self.assertIn("No validated copper split", text)
        report.freq = 600000
        text = self.trial("C1", report)
        self.assertIn("70 boxes", text)
        self.assertIn("Native Solid Loss unavailable", text)
        self.assertNotIn("Re sum", text)
        with self.assertRaisesRegex(RuntimeError, "No PCB or native loss"):
            self.trial("C1", report, split=False)
