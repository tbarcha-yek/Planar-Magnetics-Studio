"""Manual Maxwell references preserve polarity, drive and missing cells."""
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import planar_magnetics_reference_entry as entry
from planar_magnetics_studio import CoilApp


def children(widget):
    for child in widget.winfo_children():
        yield child
        yield from children(child)


class ReferenceEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.root.destroy)
        CoilApp._configure_theme(cls.root)
        cls.root.update()

    def open_form(self, check, names=("P1", "S1"), currents=(1., -2.5), initial=None):
        def inspect(win):
            try:
                win.update()
                self.assertEqual(win.grab_current(), win)
                fields = [w for w in children(win) if isinstance(w, ttk.Entry)]
                apply_button = next(w for w in children(win)
                                    if isinstance(w, ttk.Button) and w.cget("text") == "Apply reference")
                check(win, fields, apply_button)
            finally:
                if win.winfo_exists():
                    win.destroy()
        with patch.object(tk.Toplevel, "wait_window", inspect):
            return entry.ask_reference(self.root, names, "Top-fed PCB · 500 kHz · 100 °C",
                                       currents, initial)

    def test_partial_symmetric_matrices_preserve_zero_and_signed_values(self):
        def check(win, fields, apply):
            self.assertEqual(len(fields), 8)
            fields[0].insert(0, "0")
            fields[2].insert(0, "−1.25")
            fields[3].insert(0, "-6.4e-2")
            fields[-1].insert(0, "0")
            apply.invoke()

        ref = self.open_form(check)
        self.assertEqual(ref["R_mohm"], [[0., -1.25], [-1.25, None]])
        self.assertEqual(ref["L_uH"], [[None, -.064], [-.064, None]])
        self.assertEqual(ref["drives"], [((1., -2.5), (None, 0.))])

    def test_bad_matrix_stays_editable_and_cancel_discards_it(self):
        def check(win, fields, apply):
            for n, text in ((1, "194.5"), (3, "77.8"), (5, "31.1")):
                fields[n].insert(0, text)
            apply.invoke()
            self.assertTrue(win.winfo_exists())
            self.assertTrue(any("negative eigenvalue" in w.cget("text")
                                for w in children(win) if isinstance(w, (tk.Label, ttk.Label))))
            win.destroy()

        self.assertIsNone(self.open_form(check))

    def test_invalid_inputs_can_be_corrected_in_place(self):
        def check(win, fields, apply):
            apply.invoke()
            self.assertTrue(win.winfo_exists())
            for i, value in [(0, "-0.1"), (1, "nan"), (1, "-2"), (2, "1e999"), (2, "-3")]:
                fields[i].insert(0, value)
                apply.invoke()
                win.update()
                self.assertTrue(win.winfo_exists())
                fields[i].delete(0, "end")
            fields[1].insert(0, "1.25e3")
            fields[1].focus_force()
            win.update()
            fields[1].event_generate("<Return>")

        ref = self.open_form(check, names=("P1",), currents=(.35,))
        self.assertEqual(ref, {"R_mohm": None, "L_uH": [[1250.]], "drives": []})

    def test_preload_only_matching_drive_and_cancel_without_mutating(self):
        saved = {"R_mohm": [[10., 1.], [1., 4.]], "L_uH": None,
                 "drives": [((1., 0.), (2., 3.)), ((.70710678, -1.76776695), (4., 5.))]}

        def check(win, fields, apply):
            self.assertEqual([field.get() for field in fields[-2:]], ["4.0", "5.0"])
            fields[0].delete(0, "end")
            fields[0].focus_force()
            win.update()
            with patch.object(entry.guide, "show") as show:
                fields[0].event_generate("<F1>")
                self.assertEqual(show.call_args.args[1], "maxwell")
            fields[0].event_generate("<Escape>")

        self.assertIsNone(self.open_form(check, currents=(.707107, -1.767767), initial=saved))
        self.assertEqual(saved["R_mohm"][0][0], 10.)

        def other_drive(win, fields, apply):
            self.assertEqual([field.get() for field in fields[-2:]], ["", ""])
            apply.invoke()

        ref = self.open_form(other_drive, currents=(.707107, +1.767767), initial=saved)
        self.assertEqual(ref["drives"], [])
        self.assertEqual(ref["R_mohm"], saved["R_mohm"])

    def test_many_windings_and_focus_scroll(self):
        def check(win, fields, apply):
            win.geometry("410x310")
            win.update()
            self.assertEqual(len(fields), 24)
            for w in children(win):
                if isinstance(w, (ttk.Button, tk.Label)) and w.winfo_ismapped():
                    self.assertGreaterEqual(w.winfo_width(), w.winfo_reqwidth(), w.cget("text"))
            field = fields[-1]
            field.focus_force()
            win.update()
            viewport = field.master.master
            self.assertGreater(viewport.yview()[0], 0.)
            self.assertLessEqual(field.winfo_rooty() + field.winfo_height(),
                                 viewport.winfo_rooty() + viewport.winfo_height())
            field.insert(0, "0.25")
            apply.invoke()

        currents = (2., -1., -1., 0.)
        ref = self.open_form(check, names=("P1", "S1", "S2", "S3"), currents=currents)
        self.assertEqual(ref["drives"], [(currents, (None, None, None, .25))])


if __name__ == "__main__":
    unittest.main()
