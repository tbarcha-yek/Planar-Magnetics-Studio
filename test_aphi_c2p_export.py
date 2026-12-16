"""Replay saved C2P reports and copper integrals from the portable kit."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import _export, build_kit
from test_aphi_open_export import Reports


class DirectPinExportTests(TestCase):
    def setUp(self):
        self.port = "PM_PCB1_PM_W02"
        self.report = Reports("C2")
        self.report.data = {"SolidLoss": .004}
        # A deliberately different proxy total must never enter terminal power.
        for suffix, current, voltage in (("_T1", 1., .008+19j), ("_T1_Ref", -1., 0.), ("", 5., 30.)):
            name = self.port + suffix
            self.report.data[f"TerminalCurrent({name})"] = current
            self.report.data[f"TerminalVoltage({name})"] = voltage

    def trial(self, caps=(.25, .75, 1.)):
        d, ed = MagicMock(), MagicMock()
        d.GetModule.return_value = self.report
        ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
        pcb = [3.] + [1./35 if key == "P1" else 2./35 for _, key, _ in _export.REGIONS()]
        with TemporaryDirectory() as folder, ZipFile(build_kit.ARCHIVE) as archive:
            script = runpy.run_path(archive.extract("12_export_C2P.py", folder))
            self.assertEqual(list(script["regions"]()), list(_export.REGIONS()))
            export = script["export"]
            with patch.dict(export.__globals__, power=Mock(side_effect=pcb+list(caps)),
                            integral=Mock(return_value=0.)):
                export(d, ed, self.port, "C2P", folder, Mock(), [])
            d.Analyze.assert_not_called()
            self.assertEqual(ed.CreateBox.call_count, ed.Delete.call_count)
            rows = (Path(folder)/"board_boxes.csv").read_text().splitlines()[1:]
            self.assertEqual(len(rows), 70)
            self.assertAlmostEqual(sum(float(row.split(",")[-1]) for row in rows), 3.)
            return " ".join((Path(folder)/"summary.txt").read_text().split())

    def test_direct_terminal_power_and_cap_accounting(self):
        text = self.trial()
        self.assertIn("Terminal power 4 mW", text)
        self.assertIn("70 boxes 1.000000 2.000000 3.000000", text)
        self.assertIn("Two caps 0.250000 0.750000 1.000000", text)
        self.assertIn("PCB + caps 4 mW Caps 25.000%", text)
        self.assertIn("Change from pass 5 to 6", text)
        self.assertNotIn("CHECK", text)

    def test_missing_reference_never_uses_proxy_total(self):
        del self.report.data[f"TerminalCurrent({self.port}_T1_Ref)"]
        text = self.trial()
        self.assertIn("CHECK Incomplete T1 and T1_Ref", text)
        self.assertNotIn("Terminal vs", text)
        self.assertIn("PCB + caps vs native Solid Loss", text)

    def test_missing_cap_keeps_board_separate(self):
        text = self.trial((.25, ValueError("missing cap")))
        self.assertIn("CHECK Cap loss unavailable", text)
        self.assertIn("Terminal vs native Solid Loss", text)
        self.assertNotIn("PCB + caps", text)
