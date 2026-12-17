"""Execute the standalone AEDT foil reader against simulated SI report objects."""

import ast
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, call

from planar_magnetics_foil_readback import readback_script


CASE = {
    "design": "PM_Foil_123abc", "case_id": "123abc", "frequency_hz": 500000,
    "foils": [{"layer": n, "port": "Source_L%02d" % n} for n in (1, 3, 4)]
}


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "foil_measurements.csv"
        self.script = readback_script(CASE)
        self.ns = {"__name__": "foil_test"}
        exec(compile(self.script, "read_foils.py", "exec"), self.ns)
        self.desktop = MagicMock()
        design = self.desktop.GetActiveProject().GetActiveDesign()
        self.design = design
        design.GetName.return_value = "Maxwell 3D;" + CASE["design"]
        design.GetDesignType.return_value = "Maxwell 3D"
        design.GetSolutionType.return_value = "AC Magnetic"
        self.editor = design.SetActiveEditor.return_value
        self.editor.GetModelUnits.return_value = "mm"
        self.editor.GetActiveCoordinateSystem.return_value = "Global"
        labels = ["L01", "L03", "L04"]
        self.groups = {
            "Solids": ["PCB", "CORE_BOT", "CORE_TOP", "Region"] + ["Foil_" + l for l in labels],
            "Sheets": ["Section_" + l for l in labels]}
        self.editor.GetObjectsInGroup.side_effect = self.groups.__getitem__
        self.boundary, self.fields, self.report = MagicMock(), MagicMock(), MagicMock()
        setup = MagicMock()
        setup.GetSetups.return_value = ["Setup1"]
        design.GetModule.side_effect = {
            "AnalysisSetup": setup, "BoundarySetup": self.boundary,
            "ReportSetup": self.report, "FieldsReporter": self.fields}.__getitem__
        self.boundary.GetExcitations.return_value = [
            item for label in labels for item in ("Source_" + label, "Winding Group", "CT_" + label, "Coil")]
        self.boundary.GetDisplacementCurrent.return_value = False
        self.boundary.GetEddyEffect.side_effect = lambda body: body.startswith("Foil_")
        self.boundary.GetCoreLossEffect.return_value = False
        self.props = {"Type": "Winding Group", "Winding Type": "External", "Is Solid": True}
        node = design.GetChildObject.return_value.GetChildObject.return_value
        node.GetPropNames.return_value = list(self.props)
        node.GetPropValue.side_effect = self.props.__getitem__
        self.report.GetAvailableReportTypes.return_value = ["EddyCurrent", "Fields"]
        self.report.GetAllCategories.return_value = ["Loss"]
        self.report.GetAllQuantities.return_value = ["TotalSolidLoss", "PerWindingSolidLoss(Source_L01)"]
        self.rows = []
        self.measured = iter((-.05, .15, .001, 1.05, -.15, .002, 0., 0., .0004))
        self.freq = 500000.
        self.report.GetSolutionDataPerVariation.side_effect = self.read

    def read(self, kind, solution, ctx, families, exprs):
        self.assertEqual(solution, "Setup1 : LastAdaptive")
        self.assertEqual(families[:2], ["Freq:=", ["All"]])
        if kind == "Fields":
            self.assertEqual(families[2:], ["Phase:=", ["0deg"]])
            value = next(self.measured)
        else:
            self.assertEqual(kind, "EddyCurrent")
            self.assertEqual(exprs, ["TotalSolidLoss"])
            value = .003401  # deliberately differs from sum of volume integrals
        row = MagicMock()
        row.GetSweepValues.return_value = [self.freq]
        row.GetRealDataValues.return_value = [value]
        row.IsDataComplex.return_value = False
        self.rows.append(row)
        return [row]

    def export(self):
        return self.ns["run"](self.desktop, str(self.folder))

    def test_script_reads_signed_phasors_and_independent_loss(self):
        methods = {node.attr for node in ast.walk(ast.parse(self.script)) if isinstance(node, ast.Attribute)}
        self.assertTrue(methods.isdisjoint({"Save", "SaveAs", "Analyze", "AnalyzeAll",
                                            "EditSources", "SetEddyEffect", "SetCoreLoss", "EditSetup",
                                            "EditExternalCircuit"}))
        self.assertEqual(self.export(), str(self.path))
        with self.path.open(encoding="utf-8") as f:
            lines = list(csv.DictReader(f))
        self.assertEqual(list(lines[0]), ["case_id", "frequency_hz", "layer", "real_A_peak",
                                          "imag_A_peak", "loss_mW", "solid_loss_mW"])
        self.assertEqual([int(r["layer"]) for r in lines], [1, 3, 4])
        self.assertEqual([(float(r["real_A_peak"]), float(r["imag_A_peak"])) for r in lines],
                         [(-.05, .15), (1.05, -.15), (0., 0.)])
        self.assertEqual([float(r["loss_mW"]) for r in lines], [1., 2., .4])
        for row in lines:
            self.assertEqual(row["case_id"], CASE["case_id"])
            self.assertEqual(float(row["frequency_hz"]), self.freq)
            self.assertAlmostEqual(float(row["solid_loss_mW"]), 3.401)
        for row in self.rows:
            row.GetSweepValues.assert_called_once_with("Freq", True)
            self.assertTrue(row.GetRealDataValues.call_args.args[1])
            row.ReleaseData.assert_called_once()
        labels = ["L01", "L03", "L04"]
        self.assertEqual(self.fields.EnterSurf.call_args_list, [call("Section_"+l) for l in labels for _ in range(2)])
        self.assertEqual(self.fields.EnterVol.call_args_list, [call("Foil_"+l) for l in labels])
        self.assertEqual(self.fields.EnterQty.call_args_list, [call("J"), call("J"), call("OhmicLoss")] * 3)
        self.assertEqual(self.fields.EnterVector.call_args_list, [call([1., 0., 0.])] * 6)
        self.assertEqual(self.fields.CalcOp.call_args_list, [call("Dot"), call("Real"), call("Integrate"),
                                                            call("Dot"), call("Imag"), call("Integrate"),
                                                            call("Integrate")] * 3)
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 9)
        self.assertEqual(self.desktop.AddMessage.call_args.args[2], 0)
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "previous"):
            self.export()
        self.assertEqual(self.path.read_bytes(), before)

    def test_reject_mismatch_before_touching_fields(self):
        for target, value in [
                (self.design.GetName, "PM_Another"),
                (self.design.GetSolutionType, "AC Magnetic APhi"),
                (self.boundary.GetDisplacementCurrent, True),
                (self.boundary.GetCoreLossEffect, True),
                (self.boundary.GetExcitations, ["Source_L01", "Winding"])]:
            with self.subTest(value=value):
                old = target.return_value
                target.return_value = value
                with self.assertRaises(ValueError):
                    self.export()
                target.return_value = old
        self.boundary.GetEddyEffect.side_effect = None
        for flag in (True, False):
            self.boundary.GetEddyEffect.return_value = flag
            with self.assertRaisesRegex(ValueError, "GetEddyEffect"):
                self.export()
        self.props["Winding Type"] = "Current"
        with self.assertRaisesRegex(ValueError, "External"):
            self.export()
        self.groups["Sheets"].pop()
        with self.assertRaisesRegex(ValueError, "geometry"):
            self.export()
        self.fields.CalcStack.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_cleanup_on_partial_field_failure(self):
        self.measured = iter((.4, .01, .002, .6, float("nan")))
        with self.assertRaisesRegex(ValueError, "non-finite"):
            self.export()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.fields.CalcStack.call_args, call("clear"))
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 5)
        for row in self.rows:
            row.ReleaseData.assert_called_once()
        self.assertEqual(self.desktop.AddMessage.call_args.args[2], 2)
        self.assertIn("L03", (self.folder / "foil_readback.log").read_text())

    def test_missing_solid_loss_or_ambiguous_solve(self):
        self.freq = 500.
        with self.assertRaisesRegex(ValueError, "500000 Hz"):
            self.export()
        self.report.GetSolutionDataPerVariation.side_effect = None
        for rows in ([], [MagicMock(), MagicMock()]):
            self.report.GetSolutionDataPerVariation.return_value = rows
            with self.assertRaisesRegex(ValueError, "SolidLoss"):
                self.export()
        self.fields.CalcStack.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_log_unsupported_property_readback(self):
        self.boundary.GetDisplacementCurrent.side_effect = AttributeError()
        self.export()
        self.assertIn("CHECK Verify GetDisplacementCurrent(Foil_L01)",
                      (self.folder / "foil_readback.log").read_text())
        self.assertEqual(self.desktop.AddMessage.call_args.args[2], 1)

    def legacy(self, loss=0.):
        case = dict(CASE, version="7.28.1", material="3C95_simple")
        exec(readback_script(case), self.ns)
        self.boundary.GetCoreLossEffect.return_value = True
        self.editor.GetObjectsByMaterial.return_value = ["CORE_BOT", "CORE_TOP"]
        self.builder = self.folder / "01_build_foil_circuit.py"
        self.builder.write_text(
            'oProject.InsertDesign("Maxwell 3D", "PM_Foil_123abc", foil_solver, "")\n'
            'oDefinitionManager.AddMaterial(["NAME:FERRITE_3C95_simple", "permeability:=", "3000"])\n'
            'oModule.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)\n')
        self.report.GetAllQuantities.return_value = ["SolidLoss", "CoreLoss"]
        self.report.GetAvailableSolutions.return_value = ["Setup1 : AdaptivePass"]

        def report(kind, solution, ctx, families, exprs):
            if kind == "Fields":
                return self.read(kind, solution, ctx, families, exprs)
            row = MagicMock()
            row.IsDataComplex.return_value = False
            self.rows.append(row)
            if solution == "Setup1 : AdaptivePass":
                self.assertEqual(families, ["Pass:=", ["All"]])
                row.GetSweepValues.return_value = [6, 5]
                row.GetRealDataValues.return_value = [.0034, .0032]
            else:
                row.GetSweepValues.return_value = [self.freq]
                row.GetRealDataValues.return_value = [loss if exprs == ["CoreLoss"] else .0034]
            return [row]
        self.report.GetSolutionDataPerVariation.side_effect = report

    def test_original_linear_kit_readback_and_loss_history(self):
        self.legacy()
        self.export()
        log = (self.folder / "foil_readback.log").read_text()
        self.assertIn("CORE_BOT=True, CORE_TOP=True", log)
        self.assertIn("CoreLoss = 0 W", log)
        self.assertIn("pass 5 to 6 = +6.25%", log)
        self.assertEqual(len(self.path.read_text().splitlines()), 4)
        self.assertEqual(len(self.rows), 12)
        for row in self.rows:
            row.ReleaseData.assert_called_once()
        self.boundary.SetCoreLoss.assert_not_called()
        self.design.Analyze.assert_not_called()
        self.desktop.GetActiveProject().Save.assert_not_called()

    def test_reported_core_loss_fails_closed(self):
        self.legacy(loss=.001)
        with self.assertRaisesRegex(ValueError, "Nonzero CoreLoss"):
            self.export()
        self.assertFalse(self.path.exists())
        self.fields.CalcStack.assert_not_called()

    def test_unavailable_history_and_unlisted_core_loss(self):
        self.legacy()
        self.report.GetAvailableSolutions.side_effect = AttributeError()
        self.report.GetAllQuantities.return_value = ["SolidLoss"]
        self.export()
        log = (self.folder / "foil_readback.log").read_text()
        self.assertIn("No zero result inferred", log)
        self.assertIn("history unavailable", log)
        self.assertTrue(self.path.exists())

    def test_legacy_checks_still_required(self):
        self.legacy()
        self.boundary.GetCoreLossEffect.side_effect = lambda b: b == "CORE_BOT"
        with self.assertRaisesRegex(ValueError, "GetCoreLossEffect"):
            self.export()
        self.boundary.GetCoreLossEffect.side_effect = None
        self.editor.GetObjectsByMaterial.return_value = ["CORE_BOT"]
        self.editor.GetPropertyValue.return_value = '"different_ferrite"'
        with self.assertRaisesRegex(ValueError, "CORE_TOP"):
            self.export()
        self.editor.GetPropertyValue.return_value = '"ferrite_3c95_simple"'
        original = self.builder.read_text()
        for source in (original.replace('["CORE_BOT", "CORE_TOP"]', '[]'),
                       original + '"core_loss_type"', original.replace("123abc", "wrong")):
            self.builder.write_text(source)
            with self.assertRaisesRegex(ValueError, "Unexpected core loss"):
                self.export()
        self.builder.write_text(original)
        self.boundary.GetEddyEffect.side_effect = lambda b: True
        with self.assertRaisesRegex(ValueError, "GetEddyEffect"):
            self.export()
        self.assertFalse(self.path.exists())
        self.fields.CalcStack.assert_not_called()


if __name__ == "__main__":
    unittest.main()
