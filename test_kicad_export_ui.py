"""Exercise the KiCad mask option through the Design review export controls."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class KiCadExportUITests(unittest.TestCase):
    def test_checkbox_controls_mask_in_the_standard_board_export(self):
        try:
            app = studio.CoilApp()
        except tk.TclError as error:
            if "display" in str(error).lower():
                raise unittest.SkipTest(str(error)) from error
            raise
        self.addCleanup(app.destroy)
        source = Path(studio.__file__).with_name("examples") / "01_forward_ungapped.json"
        with ExitStack() as dialogs:
            dialogs.enter_context(patch.object(studio.messagebox, "showinfo"))
            dialogs.enter_context(patch.object(studio.messagebox, "showerror", side_effect=AssertionError))
            dialogs.enter_context(patch.object(studio.filedialog, "askopenfilename", return_value=str(source)))
            app.load_settings_file()
            app.on_continue()
            app.on_continue2()
            app.on_continue3()
            # Loading an older example must not stamp its version on new output.
            self.assertTrue(app.title().endswith("v" + pm.__version__))
            self.assertEqual(app._settings_to_dict()["app_version"], pm.__version__)
            controls = {w.cget("text"): w for w in descendants(app.page_stack3d)
                        if isinstance(w, (ttk.Button, ttk.Checkbutton))}
            self.assertNotIn("KiCad test board", controls)
            option = controls["Expose winding terminals for soldering"]
            board_button = controls["KiCad board"]
            self.assertFalse(option.instate(["selected"]))
            with tempfile.TemporaryDirectory() as folder:
                board = Path(folder) / "winding.kicad_pcb"
                with patch.object(studio.filedialog, "asksaveasfilename", return_value=str(board)):
                    board_button.invoke()
                    covered = board.read_text()
                    option.invoke()
                    board_button.invoke()
                    exposed = board.read_text()
                for text in (covered, exposed):
                    self.assertIn("planar_magnetics_toolkit v" + pm.__version__, text)
                covered_pads = [line for line in covered.splitlines() if "(pinfunction " in line]
                exposed_pads = [line for line in exposed.splitlines() if "(pinfunction " in line]
                self.assertTrue(covered_pads)
                self.assertTrue(all("Mask" not in line for line in covered_pads))
                self.assertEqual(len(covered_pads), len(exposed_pads))
                self.assertTrue(all("Mask" in line for line in exposed_pads))

            app.page_stack.tkraise()
            app.on_continue3()
            restored = next(w for w in descendants(app.page_stack3d) if isinstance(w, ttk.Checkbutton)
                            and w.cget("text") == "Expose winding terminals for soldering")
            self.assertTrue(restored.instate(["selected"]))


if __name__ == "__main__":
    unittest.main()
