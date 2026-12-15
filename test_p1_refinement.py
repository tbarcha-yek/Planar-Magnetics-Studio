"""Test the saved-field AEDT exporter against synthetic P1 copper regions."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock

import numpy as np

from maxwell_tests.eddy_comparison import pm_fwx_01_p1_refinement as diagnostic
from test_open_primary_heat import saved_aedt


class FrozenReferenceTests(unittest.TestCase):
    def test_frozen_forecast_partitions_and_whole(self):
        self.assertEqual(diagnostic.STUDIO.keys(), diagnostic.TRIAL.keys())
        self.assertAlmostEqual(diagnostic.TRIAL["whole"], .988663, places=6)
        self.assertAlmostEqual(diagnostic.TRIAL["board"], .917322, places=6)
        for ref in (diagnostic.TRIAL, diagnostic.STUDIO):
            for layer in diagnostic.DETAIL:
                for group in (("inner", "center", "rim"), ("top", "mid", "bot")):
                    self.assertAlmostEqual(sum(ref[layer+"_"+k] for k in group), ref[layer+"_body"], places=10)
            self.assertAlmostEqual(ref["board"]+ref["leads"], ref["whole"], places=10)
        ref = diagnostic.STUDIO
        self.assertAlmostEqual(ref["whole"], .942086, places=6)
        self.assertAlmostEqual(ref["board"], .870914, places=6)


class RefinementFieldTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.case = saved_aedt(temp.name)
        # Put heat in each of the three radial and depth bands. The entire
        # redistribution remains inside the body, on the original y side.
        points = self.case.points
        for point in list(points):
            x, y, z, mw = point
            if np.hypot(x, y) < 9.525:
                points.remove(point)
                for radius, dz in ((4.8, -.026), (7., 0.), (9.3, .026)):
                    points.append((0., np.copysign(radius, y), z+dz, mw/3))

    def tearDown(self):
        case = self.case
        self.assertFalse(case.masks or case.expressions)
        case.project.Save.assert_not_called()
        case.project.SaveAs.assert_not_called()
        case.design.Analyze.assert_not_called()
        case.design.AnalyzeAll.assert_not_called()
        case.design.ChangeProperty.assert_not_called()
        case.desktop.NewProject.assert_not_called()

    def export(self):
        folder = Path(diagnostic.run(self.case.desktop))
        with (folder/"regions.csv").open(encoding="utf8") as src:
            rows = {row["region"]:row for row in csv.DictReader(src)}
        return (folder/"summary.txt").read_text(), rows

    def test_native_and_distinct_refinements(self):
        case = self.case
        for tier in ("", "R1", "R2"):
            if tier:
                case.project.GetName.return_value = "PM_FWX_01_secondary_only_"+tier+"_sample"
                mesh = MagicMock()
                mesh.GetAssignment.return_value = [5,7,8,6]
                case.design.GetModule.side_effect = dict(FieldsReporter=case.fields,
                    ReportSetup=case.report, MeshSetup=mesh).__getitem__
                case.editor.GetFaceByPosition.side_effect = [5,6,7,8]
            log, rows = self.export()
            if tier:
                mesh.GetAssignment.assert_called_with("P1_L02_L10_"+tier)
                self.assertIn("four P1 faces confirmed", log)
            self.assertIn("P1 integration OK", log)
            self.assertIn("Passes 7", log)
            self.assertAlmostEqual(float(rows["board"]["Maxwell_mW"]), .992118)
            self.assertAlmostEqual(float(rows["board"]["Studio_error_pct"]), -12.2167, places=3)
            self.assertTrue(all(None not in row and len(row) == 8 for row in rows.values()))
            for layer in diagnostic.DETAIL:
                for label in ("inner","center","rim","top","mid","bot"):
                    self.assertAlmostEqual(3*float(rows[layer+"_"+label]["Maxwell_mW"]),
                                           float(rows[layer+"_body"]["Maxwell_mW"]))

    def test_readback_unavailable_preserves_raw_data_as_unverified(self):
        case = self.case
        case.design.GetChildObject.side_effect = AttributeError("Unavailable")
        case.points[:] = [(x,y,z,1.10*loss) for x,y,z,loss in case.points]
        case.reports["PerWindingSolidLoss(pri)"] *= 1.10
        log, rows = self.export()
        self.assertIn("unverified", log)
        self.assertIn("REVIEW", log)
        self.assertFalse(rows["body"]["Studio_error_pct"])
        self.assertFalse(rows["body"]["trial_error_pct"])
        self.assertAlmostEqual(float(rows["board"]["Maxwell_mW"]), .992118*1.10)

    def test_wrong_drive_rejected_before_field_sampling(self):
        self.case.currents["pri"] = 1.
        with self.assertRaisesRegex(ValueError, "Wrong drive"):
            self.export()
        self.assertFalse(self.case.traces)

    def test_native_history_uses_last_completed_mesh(self):
        history = ("Completed : 7\r\nTarget : (0.5, 0.5)\r\nCurrent : (0.1,0.2)\r\n"
                   "   6 | 5678 | 0.9 | 1 | 2\r\n"
                   "   7 | 851558 | 1.0 | 0.1 | 0.2\r\n")
        self.case.design.ExportConvergence.side_effect = (
            lambda name, variation, path: Path(path).write_bytes(history.encode("utf-16")))
        msg = diagnostic.convergence(self.case.design, str(self.folder))
        self.assertIn("Passes 7   Tets 851558", msg)

    def test_missing_mesh_assignment_flagged(self):
        self.case.project.GetName.return_value = "PM_FWX_01_secondary_only_R2_sample"
        log, rows = self.export()
        self.assertIn("assignment unverified", log)
        self.assertFalse(rows["board"]["Studio_error_pct"])

    def test_missing_thin_slice_flagged(self):
        self.case.points[:] = [(x,y,z-.026 if z>1.83 and z<1.84 else z,mw)
                               for x,y,z,mw in self.case.points]
        log, rows = self.export()
        self.assertIn("integration CHECK", log)
        self.assertFalse(rows["L02_top"]["Studio_error_pct"])
