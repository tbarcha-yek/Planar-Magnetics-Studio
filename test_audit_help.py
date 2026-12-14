"""Context routing, keyboard behavior, stale reports and compact desktop layouts."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import planar_magnetics_help as guide
import planar_magnetics_studio as studio
from planar_magnetics_dialogs import ask_export


def descendants(widget):
    for child in widget.winfo_children():
        if not isinstance(child, tk.Toplevel):
            yield child
            yield from descendants(child)


def press(widget, key):
    widget.focus_force()
    widget.update()
    widget.event_generate(key)
    widget.update()


class TopicTests(unittest.TestCase):
    def test_menu_and_all_related_topics_resolve(self):
        titles = set()
        for key, (title, intro, sections, related) in guide.TOPICS.items():
            with self.subTest(topic=key):
                self.assertNotIn(title, titles)
                titles.add(title)
                self.assertTrue(intro and sections)
                self.assertIn(related, guide.TOPICS)
                self.assertNotEqual(related, key)


class HelpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.app.destroy)
        path = Path(__file__).resolve().parent / "PM_FWX_01_Q3D_layers_sample"
        cls.settings = path / "PM_FWX_01_settings.json"
        cls.matrix = path / "PM_FWX_01_q3d_layers_expected_layer_matrix.txt"
        cls.app.update()

    def test_guide_navigation_and_keyboard_in_modal_export(self):
        def exercise(win):
            try:
                win.update()
                button = next(w for w in descendants(win) if hasattr(w, "help_topic"))
                press(button, "<Return>")
                pop = win._studio_help
                self.assertEqual(pop.topic, "q3d_export")
                self.assertEqual(win.grab_current(), win)
                press(pop.body, "<Return>")
                self.assertEqual(pop.topic, "q3d")
                pop.back.invoke()
                self.assertEqual(pop.topic, "q3d_export")
                for key in guide.TOPICS:
                    pop.menu.current(pop._keys.index(key))
                    pop.menu.event_generate("<<ComboboxSelected>>")
                    self.assertEqual(pop.topic, key)
                    self.assertEqual(pop.body.get("1.0", "1.end"), guide.TOPICS[key][0])
                press(pop.body, "<Escape>")
                self.assertFalse(pop.winfo_exists())
                self.assertEqual(win.focus_get(), button)
                self.assertEqual(win.grab_current(), win)
            finally:
                win.destroy()
        with patch.object(tk.Toplevel, "wait_window", exercise):
            ask_export(self.app, "Q3D export", [])

    def test_stage_tabs_focus_views_and_editing(self):
        app = self.app
        with patch.object(studio.filedialog, "askopenfilename", return_value=str(self.settings)), \
                patch.multiple(studio.messagebox, showinfo=lambda *a, **k: None,
                               showerror=self.fail, showwarning=self.fail):
            app.load_settings_file()
            app.update()
            for stage, advance in enumerate((None, app.on_continue, app.on_continue2, app.on_continue3)):
                if advance:
                    advance()
                    app.update()
                if stage == 1:
                    press(app, "<F1>")
                    self.assertEqual(app._studio_help.topic, "windings")
                    app._studio_help.close()
                    continue
                tabs, topics = app._stage_guides[stage]
                self.assertEqual(len(tabs.tabs()), len(topics))
                for index, topic in enumerate(topics):
                    tabs.select(index)
                    press(tabs, "<F1>")
                    self.assertEqual(app._studio_help.topic, topic)
                    if stage == 0 and index == 0:
                        field = next(w for w in descendants(app) if isinstance(w, ttk.Entry)
                                     and getattr(w, "help_topic", None) == "gap" and w.winfo_ismapped())
                        pop = app._studio_help
                        press(field, "<F1>")
                        self.assertIs(app._studio_help, pop)
                        self.assertEqual(pop.topic, "gap")
                app._studio_help.close()
                tabs.select(0)
                app.update()

        win = app.show_acr()
        self.addCleanup(win.destroy)
        win.entries["solver"].set("1D layers")
        win.geometry("510x420")
        app.update()
        self.assertIsNotNone(win.result, win.status.get())
        self.assertTrue(win.view_picker.winfo_ismapped())
        self.assertNotIn("Foil regions", win.view_picker["values"])
        self.assertIn("R matrix", win.view_picker["values"])
        win.view_picker.set("R matrix")
        win.view_picker.event_generate("<<ComboboxSelected>>")
        press(win.view_picker, "<F1>")
        self.assertEqual(win._studio_help.topic, "matrix")
        win._studio_help.close()
        win.tabs.select(win.input_page)
        app.update()
        field = next(w for w in descendants(win.input_page) if isinstance(w, ttk.Entry)
                     and getattr(w.master, "help_topic", None) == "drive")
        press(field, "<F1>")
        self.assertEqual(win._studio_help.topic, "drive")
        win._studio_help.close()
        win.entries["f"].set("451")
        win.copy()
        self.assertTrue(win.clipboard_get().startswith("PREVIOUS RESULT."))
        win.compute()
        win.copy()
        self.assertFalse(win.clipboard_get().startswith("PREVIOUS RESULT."))
        win.geometry("1450x1050")
        app.update()
        self.assertTrue(win.controls.winfo_ismapped())
        self.assertFalse(win.view_picker.winfo_ismapped())
        self.assertEqual(win.view.get(), "matrix")

        with patch.object(app, "_param_dialog", return_value={
                "unit": "as the file says", "core": "left floating", "reference": "left floating"}), \
                patch.object(studio.filedialog, "askopenfilename", return_value=str(self.matrix)), \
                patch.object(studio.messagebox, "showerror", side_effect=AssertionError):
            q3d = app.show_q3d_layers()
        self.addCleanup(q3d.destroy)
        q3d.geometry("510x420")
        app.update()
        self.assertIsNotNone(q3d.result, q3d.status.get())
        q3d.help_button.invoke()
        self.assertEqual(q3d._studio_help.topic, "q3d")


if __name__ == "__main__":
    unittest.main()
