"""AEDT command shape and SI/peak normalization; Maxwell runs separately."""
import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from maxwell_tests import pm_fwx_01_direct_short as sc


class DirectShortTest(unittest.TestCase):
    def test_solid_primary_current_secondary_voltage_at_physical_ports(self):
        project, design = MagicMock(), MagicMock()
        boundary, setup = MagicMock(), MagicMock()
        design.GetModule.side_effect = {"BoundarySetup": boundary, "AnalysisSetup": setup}.get
        sc.configure_short(project, design)
        calls = boundary.EditWindingGroup.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["pri", "sec"])
        for i, call in enumerate(calls):
            params = call.args[1]
            props = dict(zip(params[1::2], params[2::2]))
            self.assertEqual(props["Type:="], ["Current", "Voltage"][i])
            self.assertEqual(props["Current:="], ["1A", "0A"][i])
            self.assertEqual(props["Voltage:="], "0V")
            self.assertEqual(props["Resistance:="], "0ohm")
            self.assertEqual(props["Inductance:="], "0nH")
            self.assertEqual(props["ParallelBranchesNum:="], "1")
            self.assertTrue(props["IsSolid:="])
        p = setup.InsertSetup.call_args.args[1]
        self.assertEqual(p[p.index("Frequency:=") + 1], "500kHz")
        self.assertGreater(sc.SIGMA_CU, 44e6)
        self.assertLess(sc.SIGMA_CU, 45e6)

    def test_solver_modifies_only_fresh_project_and_solves_only_direct_setup(self):
        desktop, source_project, copy_project = MagicMock(), MagicMock(), MagicMock()
        desktop.GetActiveProject.return_value = source_project
        desktop.NewProject.return_value = copy_project
        source = source_project.GetActiveDesign.return_value
        design = copy_project.GetActiveDesign.return_value
        source.GetName.return_value = "planar_xfmr_eddy"
        source_project.GetName.return_value = "Project134"
        with TemporaryDirectory() as tmp, patch.object(sc, "validate_source") as validate, \
                patch.object(sc, "configure_short") as configure, \
                patch.object(sc, "record_results") as record:
            source_project.GetPath.return_value = tmp
            sc.run(desktop)
            source_project.CopyDesign.assert_called_once_with("planar_xfmr_eddy")
            copy_project.Paste.assert_called_once_with()
            self.assertEqual([x.args[0] for x in validate.call_args_list], [source, design])
            configure.assert_called_once_with(copy_project, design)
            design.Analyze.assert_called_once_with(sc.SETUP)
            source.Analyze.assert_not_called()
            source_project.Save.assert_not_called()
            outputdir = Path(record.call_args.args[1])
            self.assertEqual(outputdir.parent, Path(tmp))
            self.assertEqual(record.call_args.args[2], "Project134/planar_xfmr_eddy")

    def test_source_guard_is_read_only_and_rejects_wrong_geometry(self):
        design = MagicMock()
        design.GetDesignType.return_value = "Maxwell 3D"
        design.GetSolutionType.return_value = "EddyCurrent"
        design.GetVariableValue.side_effect = {"N_sec": "2", "N_pri": "5"}.get
        design.SetActiveEditor.return_value.GetObjectsInGroup.return_value = [
            "P1", "S1", "CORE_BOT", "CORE_TOP"]
        design.GetModule.return_value.GetExcitations.return_value = [
            "pri", "Winding Group", "priT", "CoilTerminal", "sec", "Winding Group"]
        sc.validate_source(design)
        design.GetVariableValue.side_effect = {"N_sec": "3", "N_pri": "5"}.get
        with self.assertRaisesRegex(ValueError, "5:2"):
            sc.validate_source(design)

    def test_direct_field_and_terminal_values_at_selected_frequency(self):
        design, fields, report = MagicMock(), MagicMock(), MagicMock()
        design.GetModule.side_effect = {"ReportSetup": report, "FieldsReporter": fields}.get
        freq = 500e3
        values = {"PMsc_P1": 0.011, "PMsc_S1": 0.013, "PMsc_Wmag": 7.5e-9,
                  "InputVoltage(pri)": complex(.048, 2 * math.pi * freq * 30e-9),
                  "Current(sec)": 2.50 - .001j}

        def solution(_cat, context, _ctxt, _families, exprs):
            self.assertEqual(context, sc.SOLUTION)
            key = exprs[0]
            response = MagicMock()
            response.GetSweepValues.return_value = [400000., freq, 600000.]
            response.GetRealDataValues.return_value = [float("nan"), values[key].real, float("nan")]
            response.GetImagDataValues.return_value = [float("nan"), values[key].imag, float("nan")]
            response.IsDataComplex.return_value = bool(values[key].imag)
            return [response]

        report.GetSolutionDataPerVariation.side_effect = solution
        report.GetAllQuantities.side_effect = lambda *args: (
            ["InputVoltage(pri)", "Current(sec)"] if args[-1] == "Winding" else [])
        with TemporaryDirectory() as tmp:
            sc.record_results(design, tmp, "PM_FWX_01")
            with (Path(tmp) / "short_circuit.csv").open() as stream:
                result = {r["quantity"]: float(r["value"]) for r in csv.DictReader(stream)}
            self.assertAlmostEqual(result["Rsc_copper_mOhm"], 48.)
            self.assertAlmostEqual(result["Lsc_energy_nH"], 30.)
            self.assertAlmostEqual(result["Rsc_terminal_mOhm"], 48.)
            self.assertAlmostEqual(result["Lsc_terminal_nH"], 30.)
            self.assertAlmostEqual(result["Isec_peak_imag_A"], -.001)
            design.ExportConvergence.assert_called_once_with(sc.SETUP, "", str(Path(tmp) / "adaptive.conv"))
            fields.EnterVol.assert_any_call("AllObjects")
            fields.CalcOp.assert_any_call("Conj")
            fields.EnterScalar.assert_called_once_with(.25)

    def test_missing_winding_voltage_cannot_silently_become_zero_inductance(self):
        design = MagicMock()
        report = MagicMock()
        design.GetModule.return_value = report
        report.GetSolutionDataPerVariation.side_effect = ValueError("expression unavailable")
        report.GetAllQuantities.return_value = ["InducedVoltage(pri)"]
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                sc.record_results(design, tmp, "PM_FWX_01")
            csv_text = (Path(tmp) / "short_circuit.csv").read_text()
            self.assertNotIn("Lsc_terminal", csv_text)
            self.assertNotIn("Lsc_energy", csv_text)
            self.assertIn("expression unavailable", (Path(tmp) / "run_notes.txt").read_text())


if __name__ == "__main__":
    unittest.main()
