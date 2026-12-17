"""Foil validation entry points and per-foil report formatting."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import planar_magnetics_foil_results as results
import planar_magnetics_foil_ui as ui
import planar_magnetics_toolkit as pm


def measured_case(folder):
    """Synthetic readback with a small open-primary integral and two parallel foils."""
    case = dict(schema=results.SCHEMA, frequency_hz=500000, temp_C=100,
                drive="S1", peak_A=1., foils=[
                    dict(layer=1, turn=1, winding="S1", real_A_peak=.5, imag_A_peak=0., loss_mW=.5),
                    dict(layer=2, turn=1, winding="P1", real_A_peak=0., imag_A_peak=0., loss_mW=.22),
                    dict(layer=3, turn=1, winding="S1", real_A_peak=.5, imag_A_peak=0., loss_mW=.5)])
    identifier = results.case_id(case)
    (folder / "case.json").write_text(json.dumps(dict(case, case_id=identifier)), encoding="utf-8")
    csv = folder / "foil_measurements.csv"
    csv.write_text(",".join(results.COLUMNS) + "\n" +
                   "".join(f"{identifier},500000,{values},1.2\n"
                           for values in ("1,.5,.05,.5", "2,.0002,0,.2", "3,.5,-.05,.5")),
                   encoding="utf-8")
    return csv


class FoilActionsTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(
            winding_plan=pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 5),
                                                        pm.Winding("S1", "secondary", 2, 3)]),
            coil_state=("core", None, "geometry", None), stackup="stack", core_material="3C95",
            _current_mat=lambda: {"mu_i": 3000}, default_f_khz=500, default_temp_C=100,
            gap_mm=.15, t_adh_um=6., pcb_c_bot_mm=.25)
        self.writer = self.install(patch("planar_magnetics_foil_validation.export_foil_kit"))
        self.ask = self.install(patch.object(ui, "ask_export", return_value=dict(
            winding="P1", f="600", temp="84", amplitude="0.3")))
        self.folder = self.install(patch.object(ui.filedialog, "askdirectory", return_value="chosen"))
        self.runner = self.install(patch.object(ui, "_run_export", side_effect=lambda parent, job: job()))

    def install(self, handle):
        self.addCleanup(handle.stop)
        return handle.start()

    def test_defaults_secondary_and_export_snapshot(self):
        export = ui.FoilExport(self.app)
        self.app.winding_plan.windings[1].name = "changed"
        self.app.gap_mm = 1.
        export.choose(self.app, {"f": 450., "t": 90.})
        fields = self.ask.call_args.args[2]
        self.assertEqual(fields[0][2:], ("S1", ["P1", "S1"]))
        self.assertEqual([row[2] for row in fields[1:]], ["1", "450", "90"])
        folder, geometry, plan, stack = self.writer.call_args.args
        self.assertEqual((folder, geometry, stack), ("chosen", "geometry", "stack"))
        self.assertEqual(plan.windings[1].name, "S1")
        self.assertEqual(self.writer.call_args.kwargs, dict(
            core="core", mat={"mu_i": 3000}, material_grade="3C95", gap_mm=.15, t_adh_um=6.,
            pcb_bottom_clearance_mm=.25, drive="P1", peak_A=.3, frequency_hz=600e3, temp_C=84.))

    def test_single_drive_and_cancellation(self):
        self.app.winding_plan = pm.WindingPlan("inductor", [pm.Winding("L1", "primary", 3)])
        self.folder.return_value = ""
        export = ui.FoilExport(self.app)
        export.choose(self.app)
        fields = self.ask.call_args.args[2]
        self.assertEqual([row[2] for row in fields], ["L1", "1", "500", "100"])
        self.ask.return_value = None
        export.choose(self.app)
        self.folder.assert_called_once()
        self.runner.assert_not_called()

    def test_matched_readback_suppresses_open_phase_but_scores_heat(self):
        with TemporaryDirectory() as tmp, patch.object(ui, "FoilResults") as viewer:
            path = measured_case(Path(tmp))
            with patch.object(ui.filedialog, "askopenfilename", return_value=str(path)):
                ui.compare_file(self.app)
            result = viewer.call_args.args[1]
            self.assertTrue(Path(result["report_path"]).is_file())
            rows = result["rows"]
            self.assertEqual(ui._row(rows[1], True)[5:9], ("—", "—", "—", "—"))
            self.assertEqual(ui._row(rows[1], True)[-1], "0.0002")
            self.assertEqual(ui._row(rows[1], False)[-1], "+10")
            self.assertEqual(ui._score(rows, "current_error_pct"), "0/2 within 5%")
            self.assertEqual(ui._score(rows, "loss_error_pct"), "2/3 within 5%")
            self.assertEqual(ui._row(rows[0], True)[8], "-5.711")
            self.assertAlmostEqual(result["max_kcl_A"], .0002)
            self.assertTrue(ui._percent(5.000001).startswith(">"))

    def test_unsuitable_file_reports_error_without_viewer(self):
        with patch.object(ui.filedialog, "askopenfilename", side_effect=["", "missing/file.csv"]), \
                patch.object(ui, "FoilResults") as viewer, patch.object(ui.messagebox, "showerror") as error:
            ui.compare_file(self.app)
            error.assert_not_called()
            ui.compare_file(self.app)
            viewer.assert_not_called()
            self.assertIn("case.json", error.call_args.args[1])


class FoilWindowTests(unittest.TestCase):
    def test_narrow_table_remains_scrollable(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as tmp:
            data = results.compare_measurements(measured_case(Path(tmp)))
            view = ui.FoilResults(root, data)
            view.geometry("510x480")
            root.update()
            self.assertEqual(len(view.currents.get_children()), 3)
            self.assertEqual(len(view.losses.get_children()), 3)
            self.assertLess(view.currents.xview()[1], 1.)
            view.currents.xview_moveto(1.)
            self.assertGreater(view.currents.xview()[0], 0.)
            self.assertIn("outside", view.losses.item(view.losses.get_children()[1], "tags"))


if __name__ == "__main__":
    unittest.main()
