"""Desktop PCB workflow checks without launching an external solver."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer import FIXTURES
from benchmark_winding_field import load_design
import planar_magnetics_elmer as fem
import planar_magnetics_elmer_pcb as pcb
from planar_magnetics_elmer_pcb_fields import PCBFields
from planar_magnetics_elmer_pcb_mesh import make_grid
from planar_magnetics_elmer_pcb_ui import ElmerPCBWindow

try:
    from shapely import constrained_delaunay_triangles
except ImportError:
    constrained_delaunay_triangles = None


def _synthetic(design, meshes, **kwargs):
    """Use the real routed mesh and synthetic unit fields in place of Elmer."""
    model = design.model
    grid = make_grid(design, meshes[-1])
    ports, parts = len(model.names), len(grid.regions)
    cells = np.flatnonzero(grid.ids.ravel() <= parts)
    bodies = grid.ids.ravel()[cells] - 1
    unit = np.eye(ports, dtype=complex)
    grams = np.repeat(unit[None, :, :], parts, axis=0) / parts
    cell_grams = grams[bodies] / np.bincount(bodies)[bodies, None, None]
    axial = np.zeros((parts, len(grid.ids), ports), complex)
    vectors = np.ones((len(cells), ports, 3), complex)
    fields = PCBFields(grams, unit, np.stack([unit, unit]), axial,
                       np.ones(grid.ids.shape), cells, cell_grams, vectors, vectors)
    result = fem.Solution(unit * (1+1j), unit, grams)
    checks = {name: limit+1 for name, limit in pcb._MAP_LIMITS.items()}
    history = tuple(fem.Level(mesh, grid.ids.size, result, checks, 1.) for mesh in meshes)
    return pcb.PCBStudy(model, history, grid, fields, {}, kwargs["executable"],
                        "", kwargs["tolerance_pct"], design, "No Studio reference for this test.")


class PCBDesktop(unittest.TestCase):
    def open(self, case):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        root.withdraw()
        d = load_design(FIXTURES / f"{case}.json")
        inputs = dict(d=d.geometry, plan=d.plan, stack=d.stack, core=d.core,
                      mat=d.material, gap_mm=d.gap_mm, t_adh_um=d.adhesive_um)
        win = ElmerPCBWindow(root, inputs, d.core.name, 500., 100.)
        root.update()
        return win

    def wait(self, win):
        deadline = time.monotonic() + 15
        while (win.future or win._update_id) and time.monotonic() < deadline:
            win.update()
            time.sleep(.02)
        self.assertIsNone(win.future)
        self.assertIsNone(win._update_id)
        win.update()

    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_optional_mesher_guidance(self, _):
        with patch.dict(sys.modules, {"shapely": None}):
            w = self.open("X01")
            self.assertIn("Shapely", w.status.cget("text"))
            self.assertIn("pip", w.status.cget("text"))
            w.run()
            self.assertIsNone(w.future)
            self.assertTrue(w.save.instate(["disabled"]))

    @unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
    @patch.object(fem, "find_solver", side_effect=FileNotFoundError("missing solver"))
    def test_preflight_without_solver_uses_actual_layers(self, _):
        w = self.open("X02")
        self.assertIn("missing solver", w.status.cget("text"))
        self.assertEqual(w._settings()["meshes"], (pcb.PRESETS["A"],))
        self.assertIn("32 plated barrels", w.caption.cget("text"))
        self.assertIn("RAM", w.plan_note.cget("text"))
        labels = w.preview_foil["values"]
        self.assertEqual(len(labels), 8)
        self.assertTrue(labels[4].startswith("L08"))
        w.preview_foil.current(7)
        w._view_layer()
        self.assertTrue(w.preview.figure.axes)
        w.mesh_plan.set("A → B")
        self.wait(w)
        self.assertEqual(w.preview_foil.current(), 7)
        self.assertEqual(w._settings()["meshes"], (pcb.PRESETS["A"], pcb.PRESETS["B"]))
        w.run()
        self.assertIsNone(w.future)

    @unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_custom_controls_invalid_settings_and_cancel(self, _):
        w = self.open("X01")
        w.mesh_plan.set("A → B → C")
        self.assertEqual(w._settings()["meshes"], tuple(pcb.PRESETS[k] for k in "ABC"))
        w.mesh_plan.set("C → Custom")
        self.assertEqual(w._settings()["meshes"][0], pcb.PRESETS["C"])
        w.mesh_plan.set("A → Custom")
        for key, _label in w.mesh_fields:
            w.entries[key].set(str(getattr(pcb.PRESETS["A"], key)))
        with self.assertRaisesRegex(ValueError, "mesh A"):
            w._settings()
        w.entries["via_sides"].set("1.5")
        with self.assertRaisesRegex(ValueError, "whole numbers"):
            w._settings()
        w.entries["via_sides"].set("0")
        w.run()
        self.assertIsNone(w.future)
        self.assertIn("via", w.status.cget("text").lower())

        def cancelled(**kwargs):
            kwargs["cancel"].wait(2.)
            raise fem.Cancelled("Stopped.")

        w.entries["via_sides"].set("8")
        with patch.object(pcb, "solve", side_effect=cancelled):
            w.run()
            self.assertTrue(w.mesh_choice.instate(["disabled"]))
            w.cancel()
            self.wait(w)
        self.assertIsNone(w.result)
        self.assertTrue(w.mesh_choice.instate(["readonly", "!disabled"]))
        self.assertTrue(w.save.instate(["disabled"]))
        self.assertFalse(w.preview_bar.winfo_manager())

    @unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_routed_results_regrade_drive_change_export_and_invalidate(self, _):
        w = self.open("X02")
        w.keep.set(True)
        self.assertTrue(w.compare.get())
        w.compare.set(False)
        np.testing.assert_allclose(w._drive(), [1, -2], atol=1e-14)
        with tempfile.TemporaryDirectory() as folder, \
                patch("tkinter.filedialog.askdirectory", return_value=folder), \
                patch.object(pcb, "solve", side_effect=_synthetic) as solve:
            w.run()
            self.wait(w)
            self.assertEqual(solve.call_args.kwargs["output"], folder)
            self.assertFalse(solve.call_args.kwargs["compare"])
            self.assertIsNotNone(w.result, w.status.cget("text"))
            self.assertFalse(w.preview_bar.winfo_manager())
            self.assertIn("incl. leads", w.banner.cget("text"))
            self.assertIn("Review maps", w.banner.cget("text"))
            fields = w.result.fields
            w.compare.set(True)
            w.entries["target"].set("0.5")
            self.wait(w)
            self.assertEqual(w.result.tolerance_pct, .5)
            w.drives[1][1].set("90")
            self.assertTrue(w.save.instate(["disabled"]))
            self.wait(w)
            np.testing.assert_allclose(w._drive(), [1, 2j], atol=1e-14)
            self.assertIs(w.result.fields, fields)
            self.assertEqual(solve.call_count, 1)
            for name, page in w.pages.items():
                w.book.select(page)
                w.update()
                self.assertTrue(page.winfo_children(), name)
                self.assertTrue(w.caption.cget("text"), name)
                if name in ("Losses", "RAC & L"):
                    self.assertIn(w.result.comparison_note, w.caption.cget("text"))
            path = Path(folder) / "pcb.csv"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)):
                w._save()
            csv = path.read_text(encoding="utf-8-sig")
            for word in ("L11", "V001", "Vias", "Layers"):
                self.assertIn(word, csv)
            w.mesh_plan.set("A → B")
            self.assertIsNone(w.result)
            self.assertTrue(w.copy.instate(["disabled"]))


if __name__ == "__main__":
    unittest.main()
