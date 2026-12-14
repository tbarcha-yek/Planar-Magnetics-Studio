"""Exercise the asynchronous field analysis through the actual desktop application."""
import gc
from pathlib import Path
from threading import Event
import time
import unittest
from unittest import mock


class FieldWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import tkinter as tk
            import planar_magnetics_studio as studio
            import planar_magnetics_toolkit as pm
        except ImportError as exc:
            raise unittest.SkipTest(f"The desktop runtime is unavailable: {exc}") from exc
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"The desktop display is unavailable: {exc}") from exc
        cls.pm = pm
        cls.addClassCleanup(cls.app.destroy)
        path = Path(studio.__file__).resolve().parent / "examples" / "03_inductor_gapped.json"
        with mock.patch.object(studio.filedialog, "askopenfilename", return_value=str(path)), \
                mock.patch.multiple(studio.messagebox, showinfo=mock.DEFAULT, showwarning=mock.DEFAULT,
                                    showerror=mock.DEFAULT) as prompts:
            cls.app.load_settings_file()
            cls.app.update()
            for step in (cls.app.on_continue, cls.app.on_continue2, cls.app.on_continue3):
                step()
                cls.app.update()
            for label in ("showerror", "showwarning"):
                if prompts[label].called:
                    raise AssertionError(prompts[label].call_args)

    def setUp(self):
        # Dispose windows closed by earlier tests on the Tk thread before
        # a numerical worker can trigger Python's cyclic garbage collector.
        gc.collect()

    def wait_for(self, condition):
        deadline = time.monotonic() + 90
        while not condition():
            self.app.update()
            if time.monotonic() > deadline:
                self.fail("Timed out waiting for the AC resistance window")
            time.sleep(.01)

    def test_field_view_and_drive_edit_reuse_and_label_the_solved_matrix(self):
        with mock.patch.object(self.pm, "ac_resistance_matrix", wraps=self.pm.ac_resistance_matrix) as matrix:
            win = self.app.show_acr()
            self.addCleanup(win.destroy)
            self.wait_for(lambda: win.result is not None or str(win.status_label.cget("foreground")) == "#C62828")
            self.assertIsNotNone(win.result, win.status.get())
            self.assertEqual(win.result["matrix"]["solver"], "coupled")
            self.assertIn("Foil currents and copper loss", win.report_text)
            self.assertIn("Cycle-average magnetic energy between foils", win.report_text)
            self.assertNotIn("short", win.view_buttons)
            self.assertNotIn("Layer MMF and AC factor", win.report_text)
            self.assertNotIn("Porosity factor", win.report_text)
            first = win.result["drive"]["P_W"]
            win.view_buttons["stack"].invoke()
            self.assertEqual([a.get_title(loc="left") for a in win.canvas.figure.axes],
                             ["Current (A RMS)", "Phase (°)", "Foil loss (mW)", "Spacer energy (nJ)"])
            win.view_buttons["matrix"].invoke()
            self.assertEqual(matrix.call_count, 1)
            win.entries["I P1"].set("2")
            win.compute()
            self.wait_for(lambda: not win._running)
            self.assertAlmostEqual(win.result["drive"]["P_W"], first * 4)
            self.assertEqual(matrix.call_count, 1)
            self.assertEqual(win.view.get(), "matrix")
            self.assertIn("COPPER RESISTANCE MATRIX", [t.get_text() for t in win.canvas.figure.texts])

    def test_horseshoe_foil_regions_track_current_and_solver_selection(self):
        win = self.app.show_acr()
        self.addCleanup(win.destroy)
        win.entries["solver"].set("Horseshoe sheet")
        win.entries["I P1"].set("1")
        win.compute()
        self.wait_for(lambda: not win._running)
        self.assertIsNotNone(win.result, win.status.get())
        self.assertEqual(win.result["matrix"]["solver"], "horseshoe")
        win.view_buttons["regions"].invoke()
        self.assertEqual(win.view.get(), "regions")
        self.assertEqual(win.canvas.figure.axes[0].get_xlabel(), "Average foil loss (mW)")
        self.assertIn("Foil-region loss (mW)", win.report_text)
        first = win.result["stack_profile"]["foils"][0]["zone_loss_W"]
        win.entries["I P1"].set("2")
        win.compute()
        self.wait_for(lambda: not win._running)
        second = win.result["stack_profile"]["foils"][0]["zone_loss_W"]
        self.assertGreater(sum(first.values()), 0)
        for zone in first:
            self.assertAlmostEqual(second[zone], 4 * first[zone])
        win.entries["solver"].set("1D foil network")
        win.compute()
        self.wait_for(lambda: not win._running)
        self.assertTrue(win.view_buttons["regions"].instate(["disabled"]))
        self.assertEqual(win.view.get(), "losses")

    def test_superseded_field_solve_cannot_replace_newer_layer_result(self):
        started, release = Event(), Event()
        original = self.pm.ac_resistance_matrix

        def delayed(*args, **kwargs):
            started.set()
            if not release.wait(timeout=30):
                raise RuntimeError("Timed out waiting for test drive change")
            return original(*args, **kwargs)

        with mock.patch.object(self.pm, "ac_resistance_matrix", side_effect=delayed):
            win = self.app.show_acr()
            self.addCleanup(win.destroy)
            self.addCleanup(release.set)
            self.wait_for(started.is_set)
            win.entries["solver"].set("1D layers")
            win.compute()
            release.set()
            self.wait_for(lambda: not win._running)
            self.assertIsNotNone(win.result, win.status.get())
            self.assertNotEqual(win.result["matrix"].get("solver"), "coupled")
            self.assertIn("Layer MMF and AC factor", win.report_text)
