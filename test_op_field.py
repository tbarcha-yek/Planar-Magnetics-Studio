"""Operating point and Harmonics must agree for identical terminal waveforms."""
from pathlib import Path
from threading import Event
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from benchmark_winding_field import load_design
from planar_magnetics_frequency import FrequencyStudy
from planar_magnetics_op_field import PREVIEW, RAMP_FIELD, solve_operating_point
from planar_magnetics_dialogs import _report_data
import planar_magnetics_studio as studio


FLYBACK = Path(__file__).resolve().parent / "examples" / "02_flyback_gapped.json"


class FieldOperatingPoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        des = load_design(FLYBACK)
        cls.study = FrequencyStudy(des.geometry, des.plan, des.stack, des.core, des.material,
                                   gap_mm=des.gap_mm, t_adh_um=des.adhesive_um)

    def solve(self, **options):
        inputs = dict(I_rms={"P1": 1.2573, "S1": 2.5146}, temp_C=25., harmonics=2)
        return solve_operating_point(self.study, 24., .8e-6, 350e3, **dict(inputs, **options))

    def test_same_pulse_phasors_heat_and_cache(self):
        op = self.solve()
        settings = dict(self.study.defaults(350, 25), h="2", amp_P1="1.2573", amp_S1="2.5146",
                        model="2D field", rlc=False)
        before = self.study.matrix.cache_info()
        reference = self.study.solve(settings)["loss"]
        self.assertEqual(self.study.matrix.cache_info().hits - before.hits, 2)
        self.assertAlmostEqual(op["P_cu_W"], reference["P_W"])
        self.assertAlmostEqual(op["P_total_W"], op["P_cu_W"] + op["core_loss"]["P_W"])
        self.assertAlmostEqual(op["P_cu_ac_W"], sum(reference["P_ac_by_harmonic_W"]))
        self.assertTrue(op["copper_lower_estimate"])
        self.assertIsNone(op["waveform"]["P_rest_W"])
        self.assertFalse(op["gap_fringe_excluded"])
        for name, winding in op["windings"].items():
            self.assertAlmostEqual(winding["P_cu_W"], reference["windings"][name]["P_W"])
            self.assertGreater(winding["I_tail_rms"], 0.)
            self.assertAlmostEqual(winding["I_tail_rms"]**2 + winding["I_ac_solved_rms"]**2,
                                   winding["I_ac_rms"]**2)
            self.assertAlmostEqual(winding["P_ac_W"], winding["R_ac_ohm"]*winding["I_ac_solved_rms"]**2)
        results = str(_report_data("op", op))
        self.assertIn("Omitted RMS", results)
        self.assertIn("Core loss, sine reference", results)
        self.assertNotIn("billed for the rest", results)
        self.assertNotIn("1-D layer", results)

    def test_open_winding_can_heat_and_sine_uses_one_order(self):
        op = self.solve(waveform="sine", I_rms={"S1": 1.})
        self.assertEqual(op["waveform"]["harmonics"], 1)
        self.assertFalse(op["copper_lower_estimate"])
        self.assertGreater(op["windings"]["P1"]["P_cu_W"], 0.)
        self.assertIsNone(op["windings"]["P1"]["R_ac_ohm"])
        self.assertEqual(op["P_cu_dc_W"], 0.)
        self.assertEqual(op["field_copper"]["loss"]["rows"][0]["currents"]["S1"], -1.)

    def test_matrix_warning_reaches_results_and_report(self):
        matrix = self.study.matrix(350e3, 25., "2d", "standard")
        with patch.object(self.study, "matrix", return_value=dict(matrix, model_warning="Review this case.")):
            op = self.solve(waveform="sine")
        self.assertEqual(op["field_copper"]["warnings"], ["Review this case."])
        self.assertIn("Review this case.", op["operating_notes"])

    def test_cancellation_bad_cutoff_and_factor(self):
        stop = Event()
        self.assertIsNone(self.solve(stopped=stop, progress=lambda *args: stop.set()))
        for bad in ({"harmonics": 0}, {"harmonics": 2.5}, {"harmonics": 501},
                    {"acr_3d_factor": 1.25}, {"model": "unknown"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.solve(**bad)

    def test_open_self_ramp_leaves_static_magnetizing_inductance_unchanged(self):
        preview = self.solve(model=PREVIEW)
        op = self.solve(model=PREVIEW, field_ramp=True)
        self.assertEqual(preview["L_m_H"], op["L_m_H"])
        self.assertAlmostEqual(op["ramp_inductance_H"]*1e6, 5.43, delta=.05)
        self.assertAlmostEqual(op["dI_mag_A"], 24 * .8e-6/op["ramp_inductance_H"])
        self.assertIn("open-circuit", op["operating_notes"])
        self.assertTrue(op["gap_fringe_excluded"])


class FieldOperatingWindow(unittest.TestCase):
    def test_preview_and_background_field_reports(self):
        try:
            app = studio.CoilApp()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(app.destroy)
        with patch.object(studio.filedialog, "askopenfilename", return_value=str(FLYBACK)), \
                patch.object(studio.messagebox, "showinfo"):
            for step in (app.load_settings_file, app.on_continue, app.on_continue2, app.on_continue3):
                step()
                app.update()
        op = app.show_op()
        app.update()
        self.assertTrue(op.result["currents_ok"])
        self.assertEqual(op.entries["solver"].get(), PREVIEW)
        self.assertIn("iGSE", op.report_text)
        op.geometry("560x480")
        op.entries["solver"].set("2D field")
        op.entries["factor"].set("2.5")
        op.entries["h"].set("1")
        op.entries["ramp"].set(RAMP_FIELD)
        op.compute()
        deadline = time.monotonic() + 60
        while op._running and time.monotonic() < deadline:
            app.update()
            time.sleep(.025)
        self.assertFalse(op._running)
        self.assertTrue(op._compact)
        self.assertIsNone(op._rejected)
        self.assertIn("2D field", op.report_text)
        self.assertIn("Omitted RMS", op.report_text)
        self.assertIn("Heat above cutoff", op.report_text)
        self.assertNotIn("1D AC factor", op.report_text)
        self.assertEqual(op.result["acr_3d_factor"], 1.)
        self.assertTrue(op.result["ramp_inductance_H"])
        op.copy_button.invoke()
        self.assertEqual(op.clipboard_get(), op.report_text)
        op.entries["h"].set("1.25")
        op.compute()
        while op._running and time.monotonic() < deadline:
            app.update()
            time.sleep(.025)
        self.assertIn("whole number", op._rejected)
        op.copy_button.invoke()
        self.assertTrue(op.clipboard_get().startswith("PREVIOUS RESULT"))
        op.destroy()


if __name__ == "__main__":
    unittest.main()
