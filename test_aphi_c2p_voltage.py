"""Synthetic voltage-drive reports for the standalone C2P saved-field checker."""
import csv
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import build_kit
from test_aphi_open_export import Reports


class C2PVoltageTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with ZipFile(build_kit.ARCHIVE) as kit:
            self.script = runpy.run_path(kit.extract("14_check_C2P_voltage.py", tmp.name))
        self.desktop = MagicMock()
        project = self.desktop.GetActiveProject.return_value
        project.GetName.return_value = "Synthetic"
        self.design = project.GetActiveDesign.return_value
        self.design.GetDesignType.return_value = "Maxwell 3D"
        self.design.GetName.return_value = "PM_C2P_Pins_OpenP1"
        self.design.GetSolutionType.return_value = "AC Magnetic A-Phi"
        editor = self.design.SetActiveEditor.return_value
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetModelUnits.return_value = "mm"
        editor.GetObjectsInGroup.return_value = ["CORE_TOP", "CORE_BOT", "Region"]
        setup = MagicMock()
        setup.GetDisplacementCurrent.return_value = False
        setup.GetSetups.return_value = ["Setup1"]
        self.report = Reports("C2")
        self.design.GetModule.side_effect = {
            "AnalysisSetup": setup, "BoundarySetup": setup, "ReportSetup": self.report
        }.__getitem__
        tree = self.design.GetChildObject("Excitations")
        port = "PM_PCB1_PM_W02"
        tree.GetChildNames.return_value = [port]
        self.props = {"Definition Port Name": "PM_W02", "Excitation Type": "Voltage",
                      "Voltage": "1000mV", "Negative Terminal": "Ideal Ground",
                      "Voltage Phase": "0deg", "Direction Swapped": False, "Frequency": "500kHz"}
        self.node = tree.GetChildObject(port)
        self.node.GetPropNames.return_value = list(self.props)
        self.node.GetPropValue.side_effect = self.props.__getitem__
        self.node.GetPropSIValue.return_value = 500000.
        self.current = 1 / (10 + 80j)
        self.pin = f"TerminalCurrent({port}_T1)"
        self.report.data = {"SolidLoss": .5 * self.current.real, self.pin: self.current,
                            f"TerminalCurrent({port}_T1_Ref)": -self.current,
                            f"TerminalCurrent({port})": 6 + 9j,
                            f"TerminalVoltage({port}_T1)": 1.,
                            f"TerminalVoltage({port}_T1_Ref)": 0.}

    def trial(self):
        def measure(design, editor, bounds, unit):
            if unit is None:
                label = dict((box, name) for name, box in self.script["windows"]())[bounds]
                return (4. if label == "strip" else 1.) * abs(self.current)**2
            if unit[2]:
                if bounds[1] - bounds[0] < 1:
                    return -.25 * self.current
                groups = {1.3: .25 + .3j, -1.3: .75 - .3j, -3.95: -1. if bounds[1] < 0 else 0.}
                return groups[bounds[0]] * self.current
            return self.current / 3

        run = self.script["run"]
        with patch.dict(run.__globals__, measure=measure):
            folder = Path(run(self.desktop))
        self.design.Analyze.assert_not_called()
        self.design.Save.assert_not_called()
        self.node.SetPropValue.assert_not_called()
        with (folder / "measurements.csv").open() as f:
            rows = {row["sample"]: row for row in csv.DictReader(f)}
        return (folder / "voltage.txt").read_text(), rows

    def test_complex_current_and_power_scaling(self):
        text, rows = self.trial()
        self.assertNotIn("CHECK", text)
        self.assertIn("Input impedance +10 +80j ohm", text)
        self.assertIn("Solid Loss at 1 A peak 5000.000000 mW", text)
        self.assertIn("Caps and two inner L01 windows 0.080%", text)
        via = rows["01-02_sheet_V007"]
        self.assertAlmostEqual(float(via["raw_real_A"]), ((.25 + .3j) * self.current).real)
        self.assertAlmostEqual(float(via["at_1A_real_A"]), .25)
        self.assertAlmostEqual(float(via["at_1A_imag_A"]), .3)
        self.assertAlmostEqual(float(rows["strip"]["at_1A_mW"]), 4.)

    def test_floating_reference(self):
        self.props["Negative Terminal"] = "Floating"
        self.assertIn("CHECK Floating", self.trial()[0])

    def test_current_source_rejected(self):
        self.props["Excitation Type"] = "Current"
        with self.assertRaisesRegex(ValueError, "Expected voltage excitation"):
            self.trial()

    def test_missing_pin_does_not_use_proxy_total(self):
        del self.report.data[self.pin]
        with self.assertRaisesRegex(ValueError, "No usable T1 current"):
            self.trial()

    def test_zero_input_rejected(self):
        self.report.data[self.pin] = 0.
        with self.assertRaisesRegex(ValueError, "No usable T1 current"):
            self.trial()

    def test_wrong_frequency_rejected(self):
        self.report.freq = 400000.
        with self.assertRaisesRegex(ValueError, "No usable T1 current"):
            self.trial()
