"""Exercise export parameters as real Tk dialogs. Skip on headless machines."""
import tkinter as tk
from tkinter import font, ttk
import unittest
from unittest.mock import patch

import planar_magnetics_dialogs as dialogs
from planar_magnetics_studio import CoilApp, EDDY_TERMINALS, Q3D_NETS


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


def select(combo, index):
    combo.current(index)
    combo.event_generate("<<ComboboxSelected>>")
    combo.update_idletasks()


class ExportFormsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.root.destroy)
        CoilApp._configure_theme(cls.root)
        cls.root.update()

    def exercise(self, title, fields, check, note=None):
        def inspect(win):
            try:
                win.update()
                check(win)
            finally:
                if win.winfo_exists():
                    win.destroy()
        with patch.object(tk.Toplevel, "wait_window", inspect):
            return dialogs.ask_export(self.root, title + " - parameters", fields, note)

    def test_conductivity_only_applies_to_included_core_with_winding_nets(self):
        fields = [("inc", "Include core", "yes", ["yes", "no"]),
                  ("sigma", "Conductivity (S/m)", "0", None),
                  ("nets", "Nets", Q3D_NETS[0], Q3D_NETS)]

        def check(win):
            inc, sigma, nets = [w for w in descendants(win) if isinstance(w, ttk.Entry)]
            self.assertFalse(sigma.instate(["disabled"]))
            sigma.insert("end", "invalid")
            select(inc, 1)
            self.assertTrue(sigma.instate(["disabled"]))
            select(nets, 1)
            select(inc, 0)
            self.assertTrue(sigma.instate(["disabled"]))
            select(nets, 0)
            self.assertFalse(sigma.instate(["disabled"]))
            self.assertEqual(sigma.get(), "0invalid")
            select(inc, 1)
            next(w for w in descendants(win) if isinstance(w, ttk.Button)
                 and w.cget("text") == "Choose file…").invoke()

        answer = self.exercise("Q3D export", fields, check)
        self.assertEqual(answer["sigma"], "0")
        self.assertEqual(answer["inc"], "no")

    def test_compact_pad_options_stay_readable_and_drive_stays_hidden(self):
        fields = [("terminals", "Winding terminals", EDDY_TERMINALS[0], EDDY_TERMINALS),
                  ("drive", "Excitation", "current", ["current", "voltage"]),
                  ("I_short", "Direct-short drive (A peak)", "1", None)]
        notes = {mode: f"{mode}. " + "Check the winding connections. " * 6
                 for mode in EDDY_TERMINALS}

        def check(win):
            terminals, drive, short = [w for w in descendants(win) if isinstance(w, ttk.Entry)]
            self.assertTrue(drive.winfo_ismapped())
            self.assertFalse(short.winfo_ismapped())
            select(terminals, 2)
            for width in (415, 840, 415):
                win.geometry(f"{width}x400")
                win.update()
                self.assertFalse(drive.winfo_ismapped())
                self.assertTrue(short.winfo_ismapped())
                face = font.Font(root=win, font=terminals.cget("font"))
                self.assertGreaterEqual(terminals.winfo_width(), face.measure(terminals.get()) + 22)
                for w in descendants(win):
                    if isinstance(w, (tk.Label, ttk.Button)) and w.winfo_ismapped():
                        self.assertGreaterEqual(w.winfo_width(), w.winfo_reqwidth(), w.cget("text"))
            select(terminals, 0)
            self.assertTrue(drive.winfo_ismapped())
            self.assertFalse(short.winfo_ismapped())

        self.exercise("Maxwell Eddy Current export", fields, check, notes)

    def test_help_and_f1_use_the_export_topic(self):
        def check(win):
            help_button = next(w for w in descendants(win) if hasattr(w, "help_topic"))
            with patch.object(dialogs.guide, "show") as show:
                help_button.invoke()
                self.assertEqual(show.call_args.args[1], "q3d")
                show.reset_mock()
                win.focus_force()
                win.update()
                win.event_generate("<F1>")
                self.assertEqual(show.call_args.args[1], "q3d")

        self.exercise("Read Q3D layer matrix", [], check)


if __name__ == "__main__":
    unittest.main()
