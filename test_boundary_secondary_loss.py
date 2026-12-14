"""Saved-field secondary heat at the PM_FWX_01 boundary terminals."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from maxwell_tests.eddy_comparison import pm_fwx_01_boundary_secondary_loss as split


class BoundarySecondaryLossTests(unittest.TestCase):
    def test_reads_only_the_500_khz_si_value(self):
        report, data = MagicMock(), MagicMock()
        report.GetSolutionDataPerVariation.return_value = [data]
        data.GetSweepValues.return_value = [400000., 500000., 600000.]
        data.GetRealDataValues.return_value = [.007, .012, .059]
        data.IsDataComplex.return_value = False
        self.assertAlmostEqual(split.read_watts(report, "Fields", [], "integral"), .012)
        data.GetRealDataValues.assert_called_once_with("integral", True)
        data.GetSweepValues.assert_called_once_with("Freq", True)
        category, solution, ctx, families, expr = report.GetSolutionDataPerVariation.call_args.args
        self.assertEqual((category, solution, expr), ("Fields", "Setup1 : LastAdaptive", ["integral"]))
        self.assertEqual(families[families.index("Phase:=") + 1], ["0deg"])
        data.GetSweepValues.return_value = [400000.]
        with self.assertRaises(ValueError):
            split.read_watts(report, "Fields", [], "integral")

    def test_jumper_geometry_is_rejected(self):
        design = MagicMock()
        design.GetDesignType.return_value = "Maxwell 3D"
        design.GetSolutionType.return_value = "EddyCurrent"
        editor = design.SetActiveEditor.return_value
        editor.GetModelUnits.return_value = "mm"
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetObjectsInGroup.return_value = ["P1", "S1", "PCB"]
        editor.GetObjectBoundingBox.side_effect = {
            "PCB": (-13.7, -13.7, 0., 13.7, 13.7, 2.04),
            "S1": (-10., -10., -1., 10., 12., 3.34)}.__getitem__
        with self.assertRaisesRegex(ValueError, "boundary"):
            split.boundary_editor(design)
        editor.CreateBox.assert_not_called()

    def test_regional_integrals_and_cleanup(self):
        # The calculator double returns distinct powers for the two domains.
        # A whole-body integral or subtraction cannot pass as two measurements.
        desktop, fields, editor = MagicMock(), MagicMock(), MagicMock()
        project = desktop.GetActiveProject.return_value
        design = project.GetActiveDesign.return_value
        design.GetModule.side_effect = {"FieldsReporter": fields, "ReportSetup": MagicMock()}.__getitem__
        active, traces = {}, []
        stack = []
        fields.CalcStack.side_effect = lambda cmd: stack.clear()
        fields.EnterQty.side_effect = fields.EnterVol.side_effect = fields.CalcOp.side_effect = stack.append

        def create(props, attrs):
            self.assertEqual(attrs[attrs.index("Flags:=") + 1], "NonModel#")
            self.assertEqual(attrs[attrs.index("PartCoordinateSystem:=") + 1], "Global")
            z = float(props[props.index("ZPosition:=") + 1][:-2])
            height = float(props[props.index("ZSize:=") + 1][:-2])
            active[attrs[attrs.index("Name:=") + 1]] = (z, round(z + height, 6))

        editor.CreateBox.side_effect = create
        editor.GetObjectsInGroup.side_effect = lambda group: list(active) if group == "Non Model" else []
        editor.Delete.side_effect = lambda args: active.pop(args[args.index("Selections:=") + 1])

        def watts(report, category, context, expr):
            if category == "EddyCurrent":
                if expr == "PerWindingSolidLoss(pri)" and mode == "both":
                    return .003
                self.assertEqual(expr, "PerWindingSolidLoss(sec)")
                return .0125
            body = stack[1]
            self.assertIn(body, ("P1", "S1") if mode == "both" else ("S1",))
            if len(stack) == 3:
                self.assertEqual(stack, ["OhmicLoss", body, "Integrate"])
                return .003 if body == "P1" else .0125
            self.assertEqual(stack[:3], ["OhmicLoss", body, "Domain"])
            self.assertEqual(stack[4:], ["Integrate"])
            region = active[stack[3]]
            traces.append((region, body))
            if region == (0., 2.04):
                return .0028 if body == "P1" else .0100
            self.assertEqual(region, (2.04, 11.82))
            if mode == "missing fields":
                raise RuntimeError("No saved field for region")
            return .0002 if body == "P1" or mode == "bad split" else .0025

        for mode in ("ok", "missing fields", "bad split", "both"):
            with self.subTest(mode=mode), TemporaryDirectory() as folder, \
                    patch.object(split, "boundary_editor", return_value=editor), \
                    patch.object(split, "read_watts", side_effect=watts):
                traces.clear()
                project.GetPath.return_value = folder
                if mode == "ok":
                    summary = Path(split.run(desktop)).read_text()
                    self.assertIn("10.000000 mW", summary)
                    self.assertIn("2.500000 mW", summary)
                elif mode == "both":
                    summary = Path(split.run(desktop, both_windings=True)).read_text()
                    self.assertIn("2.800000    10.000000    12.800000", summary)
                    self.assertIn("0.200000     2.500000     2.700000", summary)
                    self.assertIn("Whole P1 vs winding report: +0.0000%", summary)
                    self.assertIn("Whole S1 vs winding report: +0.0000%", summary)
                else:
                    with self.assertRaisesRegex((RuntimeError, ValueError), "No saved field|more than 2%"):
                        split.run(desktop)
                    path, = Path(folder).glob("*/secondary_loss.txt")
                    self.assertIn("INCOMPLETE", path.read_text())
                bodies = ("P1", "S1") if mode == "both" else ("S1",)
                self.assertEqual(traces, [(region, b) for region in ((0., 2.04), (2.04, 11.82)) for b in bodies])
                self.assertFalse(active)
                added = [args.args[0] for args in fields.AddNamedExpression.call_args_list]
                deleted = [args.args[0] for args in fields.DeleteNamedExpr.call_args_list]
                self.assertEqual(added, deleted)
                design.Analyze.assert_not_called()
                project.Save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
