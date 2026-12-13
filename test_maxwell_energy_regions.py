"""Saved-solution energy accounting and native AEDT calls on synthetic fields."""
import csv
import sys
from contextlib import contextmanager
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from maxwell_tests import pm_fwx_01_short_energy as energy


class SavedEnergyTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)
        self.design = MagicMock()
        self.report, self.fields, self.analysis = MagicMock(), MagicMock(), MagicMock()
        self.design.GetModule.side_effect = {"AnalysisSetup": self.analysis,
                                             "ReportSetup": self.report,
                                             "FieldsReporter": self.fields}.get
        self.analysis.GetSetups.return_value = [energy.direct.SETUP]
        self.editor = self.design.SetActiveEditor.return_value
        self.editor.GetObjectsInGroup.return_value = list(energy.BODIES)
        self.values = dict(AllObjects=10e-9, P1=1e-9, S1=2e-9, PCB=3e-9,
                           CORE_TOP=.5e-9, CORE_BOT=.25e-9)
        self.primary = -2j
        self.report.GetSolutionDataPerVariation.side_effect = self._sample
        self.addCleanup(patch.stopall)
        patch.object(energy.direct, "validate_source").start()

    def _sample(self, category, solution, ctx, families, expressions):
        self.assertEqual(solution, energy.direct.SOLUTION)
        if category == "Fields":
            volume = self.fields.EnterVol.call_args.args[0]
            self.assertEqual(self.fields.AddNamedExpression.call_args.args, (expressions[0], "Fields"))
            data = self.values[volume]
        else:
            self.assertIn(expressions[0], ("InputCurrent(pri)", "Current(pri)"))
            data = self.primary
        sample = MagicMock()
        sample.GetSweepValues.return_value = [500000]
        sample.IsDataComplex.return_value = bool(data.imag)
        sample.GetRealDataValues.return_value = [data.real]
        sample.GetImagDataValues.return_value = [data.imag]
        return [sample]

    def rows(self):
        with (self.path / "short_energy.csv").open() as f:
            return {r["region"]: r for r in csv.DictReader(f)}

    def test_partition_of_whole_domain_with_peak_current_scaling(self):
        energy.write_energy_breakdown(self.design, str(self.path))
        rows = self.rows()
        self.assertEqual(float(rows["AllObjects"]["L_primary_nH"]), 10.)
        self.assertEqual(float(rows["remaining_domain"]["Wmag_avg_nJ"]), 3.25)
        self.assertEqual(float(rows["remaining_domain"]["percent_of_all"]), 32.5)
        self.assertEqual(rows["remaining_domain"]["status"], "by_difference")
        self.assertAlmostEqual(sum(float(r["percent_of_all"]) for r in rows.values()
                                   if r["group"] == "material"), 100)
        self.assertEqual([c.args[0] for c in self.fields.EnterVol.call_args_list],
                         ["AllObjects"] + list(energy.BODIES))
        self.assertEqual([c.args[0] for c in self.fields.DeleteNamedExpr.call_args_list],
                         [c.args[0] for c in self.fields.AddNamedExpression.call_args_list])
        self.assertEqual(self.fields.EnterScalar.call_count, 6)
        self.fields.EnterScalar.assert_called_with(.25)
        self.fields.CalcOp.assert_any_call("Conj")

    def test_unavailable_body_preserves_other_measurements(self):
        del self.values["S1"]
        with self.assertRaisesRegex(RuntimeError, "Incomplete"):
            energy.write_energy_breakdown(self.design, str(self.path))
        rows = self.rows()
        for key in ("S1", "remaining_domain"):
            self.assertEqual((rows[key]["Wmag_avg_nJ"], rows[key]["status"]), ("", "unavailable"))
        self.assertEqual(float(rows["PCB"]["Wmag_avg_nJ"]), 3.)
        self.assertEqual(self.fields.DeleteNamedExpr.call_count, 6)

    def test_negative_remainder_flagged_without_clipping(self):
        self.values["AllObjects"] = 4e-9
        with self.assertRaisesRegex(RuntimeError, "Incomplete"):
            energy.write_energy_breakdown(self.design, str(self.path))
        row = self.rows()["remaining_domain"]
        self.assertEqual(row["status"], "negative_residual")
        self.assertLess(float(row["Wmag_avg_nJ"]), 0)

    def test_no_current_measurement_keeps_only_energies(self):
        self.primary = 0j
        energy.write_energy_breakdown(self.design, str(self.path))
        row = self.rows()["PCB"]
        self.assertEqual(row["L_primary_nH"], "")
        self.assertEqual(float(row["Wmag_avg_nJ"]), 3.)

    def test_wrong_setup_rejected_before_postprocessing(self):
        self.analysis.GetSetups.return_value = ["Setup1"]
        with self.assertRaisesRegex(ValueError, "saved short-circuit project"):
            energy.write_energy_breakdown(self.design, str(self.path))
        self.fields.EnterQty.assert_not_called()
        self.assertFalse((self.path / "short_energy.csv").exists())

    def test_full_height_partition_is_independent_and_labels_nonclosure(self):
        self.editor.GetModelUnits.return_value = "mm"
        self.editor.GetObjectBoundingBox.side_effect = {
            "PCB": (-8, -7, 0, 8, 7, 2), "Region": (-20, -18, -5, 20, 18, 12)
        }.__getitem__
        extents = []
        @contextmanager
        def box(editor, name, bounds):
            key = name.split("box_")[1]
            extents.append((key, bounds))
            yield key
        self.values.update(below_PCB=1e-9, PCB_elevations=2e-9, above_PCB=7e-9)
        with patch.dict(sys.modules, pm_fwx_01_short_breakdown=SimpleNamespace(sample_box=box)):
            energy.write_energy_breakdown(self.design, str(self.path))
            rows = self.rows()
            self.assertEqual(rows["above_PCB"]["status"], "measured")
            self.assertAlmostEqual(float(rows["above_PCB"]["percent_of_all"]), 70)
            self.assertEqual(extents, [("below_PCB", (-20, -18, -5, 20, 18, 0)),
                                       ("PCB_elevations", (-20, -18, 0, 20, 18, 2)),
                                       ("above_PCB", (-20, -18, 2, 20, 18, 12))])
            self.values["above_PCB"] = 6e-9
            energy.write_energy_breakdown(self.design, str(self.path))
            rows = self.rows()
            self.assertEqual(rows["above_PCB"]["status"], "closure_warning")
            self.assertEqual(rows["P1"]["status"], "measured")
            notes = (self.path / "short_energy_notes.txt").read_text()
            self.assertIn("L equiv (nH)", notes)
            self.assertIn("1% diagnostic threshold", notes)

    def test_standalone_run_leaves_existing_solution_untouched(self):
        desktop = MagicMock()
        project = desktop.GetActiveProject.return_value
        project.GetPath.return_value = str(self.path)
        project.GetActiveDesign.return_value = self.design
        output = Path(energy.run(desktop))
        self.assertEqual(output.parent, self.path)
        self.assertTrue((output / "short_energy.csv").is_file())
        self.assertTrue((output / "short_energy_notes.txt").is_file())
        self.design.Analyze.assert_not_called()
        project.Save.assert_not_called()
        self.editor.ChangeProperty.assert_not_called()
        self.editor.CreateBox.assert_not_called()
        self.editor.Delete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
