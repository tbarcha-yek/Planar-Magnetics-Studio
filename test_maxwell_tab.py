"""Check the AC resistance comparison tab against the saved transformer."""
from pathlib import Path
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import planar_magnetics_studio as studio
from planar_magnetics_maxwell import INPUT_DRIVE, PRESETS, TERMINALS


class MaxwellTabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.app.destroy)
        path = Path(__file__).resolve().parent / "PM_FWX_01_Q3D_layers_sample" / "PM_FWX_01_settings.json"
        cls.app.update()
        with patch.object(studio.filedialog, "askopenfilename", return_value=str(path)), \
                patch.object(studio.messagebox, "showinfo"):
            for step in (cls.app.load_settings_file, cls.app.on_continue,
                         cls.app.on_continue2, cls.app.on_continue3):
                step()
                cls.app.update()

    def solve(self):
        self.app.update()
        deadline = time.monotonic() + 30
        while self.win._running and time.monotonic() < deadline:
            time.sleep(.01)
            self.app.update()
        self.assertFalse(self.win._running or self.win._unsolved, self.win.status.get())
        self.assertIsNotNone(self.win.result, self.win.status.get())

    def setUp(self):
        win = self.win = self.app.show_acr()
        self.addCleanup(win.destroy)
        self.assertEqual(win.entries["solver"].get(), "Coupled foil")
        self.assertEqual(win.entries["mesh"].get(), "Standard")
        # The slower default solver is exercised in test_short_fixture_ui.
        win.entries["solver"].set("1D foil network")
        self.page = win.maxwell_page
        win.tabs.select(self.page)
        self.solve()

    def choose(self, combo, index):
        combo.current(index)
        combo.event_generate("<<ComboboxSelected>>")
        self.app.update()

    def test_preset_switching_copy_and_compact_help(self):
        win, page = self.win, self.page
        self.assertFalse(win.result["maxwell"])
        self.assertTrue(page.preset.winfo_ismapped())
        self.assertEqual(page.drive.get(), INPUT_DRIVE)
        self.assertIsNone(page.data["total"].error)
        page.preset.invoke()
        self.solve()
        self.assertEqual(page.key, ("boundary", 500., 100.))
        self.assertEqual(page.drive.get(), PRESETS[-1])
        self.assertAlmostEqual(page.data["total"].maxwell, 23.418779)
        self.assertFalse(win.metric_bar.winfo_ismapped())
        self.assertIn("Signed error", win.status.get())
        original = win.result
        for i, mode in enumerate(TERMINALS):
            self.choose(page.terminal, i)
            self.assertEqual(page.mode, mode)
            self.assertIs(win.result, original)
            self.assertEqual(page.data["R"][0][0].error is None, mode == "device")
            self.assertEqual(page.data["L"][0][0].error is None, mode != "boundary")
            self.assertEqual(page.data["L"][0][0].maxwell is None, mode in ("pcb", "device"))
            win.copy_button.invoke()
            self.assertEqual(win.clipboard_get(), page.report_text)
            self.assertIn(TERMINALS[mode], page.report_text)
            self.assertIn("Copper loss (mW)", page.report_text)
        for i, amps in enumerate(((1., 0.), (0., 1.), (1., -2.5)), 1):
            self.choose(page.drive, i)
            for actual, peak in zip(page.amps, amps):
                self.assertAlmostEqual(actual, peak / 2**.5)
            self.assertTrue(all(v.maxwell is not None for v in page.data["loss"]))
        self.choose(page.terminal, 2)
        self.choose(page.drive, 1)
        self.assertTrue(all(v.maxwell is None for v in page.data["loss"]))
        self.assertEqual(page.data["total_source"], "From Maxwell R")
        win.geometry("510x420")
        self.app.update()
        self.assertTrue(win._compact)
        self.assertTrue(page.drive.winfo_ismapped())
        self.assertEqual(win._active_topic(), "maxwell")
        win.help_button.invoke()
        self.assertEqual(win._studio_help.topic, "maxwell")
        win._studio_help.close()
        win.tabs.select(win.plot_page)
        self.app.update()
        self.assertEqual(str(win.copy_button.cget("text")), "Copy results")
        win.copy()
        self.assertEqual(win.clipboard_get(), win.report_text)

    def test_reference_scope_and_stale_inputs(self):
        win, page = self.win, self.page
        page.preset.invoke()
        self.solve()
        entered = {"R_mohm": [[10., None], [None, 0.]], "L_uH": None,
                   "drives": [(page.amps, (10., 12.))]}
        with patch("planar_magnetics_maxwell.ask_reference", return_value=entered):
            page.edit.invoke()
        self.assertEqual(page.data["total"].maxwell, 22.)
        self.assertIsNone(page.data["R"][1][1].error)
        self.choose(page.drive, 1)
        self.assertIsNone(page.data["total"].maxwell)
        self.assertEqual(page.data["R"][0][0].maxwell, 10.)
        self.choose(page.terminal, 1)
        self.assertAlmostEqual(page.data["loss"][0].maxwell, 12.456986)
        self.choose(page.terminal, 3)
        self.choose(page.drive, 3)
        self.assertEqual(page.data["total"].maxwell, 22.)
        win.entries["f"].set("400")
        with patch("planar_magnetics_maxwell.ask_reference") as edit:
            page.edit.invoke()
            edit.assert_not_called()
        win.copy()
        self.assertTrue(win.clipboard_get().startswith("PREVIOUS RESULT."))
        self.assertIn("500 kHz", win.clipboard_get())
        win.compute()
        self.solve()
        self.assertIsNone(page.data["total"].maxwell)
        page.preset.invoke()
        self.solve()
        self.assertEqual(page.data["total"].maxwell, 22.)
        page.reset.invoke()
        self.assertAlmostEqual(page.data["total"].maxwell, 23.418779)
        win.entries["I P1"].set("1")
        win.entries["I S1"].set("-2.5")
        win.compute()
        self.solve()
        self.assertEqual(page.drive.get(), INPUT_DRIVE)
        self.assertIsNone(page.data["loss"][0].maxwell)
        self.assertEqual(page.data["total_source"], "From Maxwell R")

    def test_plated_boundary_data_switch_and_pcb_partition(self):
        win, page = self.win, self.page
        page.preset.invoke()
        self.solve()
        # Exercise only postprocessing. Reuse the fast field reports to stand
        # in for the plated solver's nested PCB partition, which has no L.
        original = win.result
        board = dict(original["terminals"]["pcb"])
        board.pop("L_field_H", None)
        wall = dict(original["terminals"]["boundary"], board=board)
        sample = dict(original, matrix=dict(original["matrix"], solver="plated"),
                      terminals=dict(original["terminals"], boundary=wall))
        settings = page.settings
        page.install(sample, dict(settings, solver="Coupled foil + plated vias"))
        self.app.update()
        self.assertTrue(page.sources.winfo_ismapped())
        self.assertIn("2026 R1.4", page.report_text)
        self.assertAlmostEqual(page.data["total"].maxwell, 23.60771721)
        self.assertAlmostEqual(page.data["L"][0][1].maxwell, 77.79070886)
        self.choose(page.terminal, 1)
        self.choose(page.drive, 2)
        self.assertAlmostEqual(page.data["loss"][0].maxwell, .992118)
        self.assertIsNone(page.data["L"][0][0].studio)
        self.assertIsNone(page.data["L"][0][0].passed)
        page.sources.winfo_children()[-1].invoke()
        self.assertAlmostEqual(page.data["loss"][0].maxwell, .978015)
        self.assertIn("Original", page.report_text)
        self.choose(page.terminal, 2)
        self.assertFalse(page.sources.winfo_ismapped())
        page.install(original, settings)
        self.choose(page.terminal, 3)
        self.assertFalse(page.sources.winfo_ismapped())
        self.assertAlmostEqual(page.data["loss"][0].maxwell, 1.029164)


if __name__ == "__main__":
    unittest.main()
