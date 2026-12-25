"""Drive the comparison callbacks with real Tcl variables, including on headless CI."""
from contextlib import ExitStack, redirect_stderr
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch, MagicMock

import benchmark_elmer_pcb as pcb
import benchmark_v3z as cli
import planar_magnetics_v3z_ui as ui


class HeadlessTests(unittest.TestCase):
    def test_callbacks(self):
        window = object.__new__(ui.V3zWindow)
        window.master = tk.Tcl()
        window.tk = window.master.tk
        window._w = ".stub"
        window._tclCommands = []
        window.children = {}
        with ExitStack() as stack:
            stack.enter_context(patch.object(tk.Toplevel, "__init__", return_value=None))
            for name in ("title", "geometry", "winfo_screenwidth", "winfo_screenheight"):
                stack.enter_context(patch.object(ui.V3zWindow, name, return_value=1000))
            for name in ("Frame", "Label", "Entry", "Combobox", "Button", "Notebook", "Scrollbar", "Treeview"):
                stack.enter_context(patch.object(ui.ttk, name, side_effect=lambda *a, **kw: MagicMock()))
            d = pcb.fixture("X02")
            inputs = dict(d=d.d, stack=d.stack, plan=d.plan, core=d.core, mat=d.mat)
            window.__init__(None, inputs, "ER23", 500., 100.)
            self.assertEqual(window.scenario[0], "OPP")
            self.assertEqual(window.trees["Loss"].insert.call_count, 20)
            window.preset("Q")
            window.mode.set(ui.MODES[1])
            self.assertEqual(window.scenario[::2], ("Q", ui.MODES[1]))
            window.entries[0].set("")
            window.export.configure.assert_called_with(state="disabled")
            window.entries[0].set("0.65")
            window.export.configure.assert_called_with(state="normal")
            self.assertEqual(window.scenario[0], "Custom")
            with TemporaryDirectory() as dest:
                path = Path(dest)/"data.csv"
                with patch.object(ui.filedialog, "asksaveasfilename", return_value=str(path)):
                    window.save()
                self.assertIn("X02,500000,100,Custom,E3 common split,0.65", path.read_text(encoding="utf-8-sig"))
            for var in [*window.entries, window.mode]:
                for kind, name in var.trace_info():
                    var.trace_remove(kind, name)

    def test_command_line_rejects_ambiguous_depth(self):
        for args in (["--depth","2,4","--adaptive"], ["--levels","A","B","--depth","2,4"],
                     ["--layers","L02"], ["--depth","2,4","--layers","L06"], ["--depth","2,8"]):
            with patch.object(sys, "argv", ["benchmark_elmer_pcb.py", *args]), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    pcb.main()
                self.assertEqual(exc.exception.code, 2)

    def test_command_line_does_not_overwrite(self):
        with TemporaryDirectory() as dest:
            p = Path(dest)/"X02_V3z.csv"
            p.write_text("original")
            with patch.object(sys, "argv", ["benchmark_v3z.py", dest]), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    cli.main()
            self.assertEqual(p.read_text(), "original")
            self.assertFalse((Path(dest)/"X01_V3z.csv").exists())
