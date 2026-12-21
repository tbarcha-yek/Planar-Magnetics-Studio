"""Desktop PCB workflow checks without launching an external solver."""
from dataclasses import replace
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
from planar_magnetics_elmer_adaptive import Adaptive
from planar_magnetics_dialogs import TONES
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


def _adaptive_study(**kwargs):
    """Create two 0.75% changes so editing only the target changes the grade."""
    study = _synthetic(**kwargs)
    seed = study.levels[0]
    levels = []
    for k in range(3):
        factor = 1.0075**k
        solution = replace(seed.solution, grams=seed.solution.grams*factor,
                           impedance=seed.solution.impedance*factor)
        levels.append(replace(seed, solution=solution, cells=seed.cells+100*k,
                              checks={name: 0. for name in seed.checks}))
    return replace(study, levels=tuple(levels), adaptive=kwargs["adaptive"],
                   adaptive_drive=tuple(kwargs["adaptive_drive"]),
                   run_target_pct=study.tolerance_pct, stop_reason="Two changes passed.")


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
    def test_adaptive_controls_seed_and_limits(self, _):
        w = self.open("X01")
        self.assertIsNone(w._settings()["adaptive"])
        self.assertIsNone(w._settings()["adaptive_drive"])
        w.mesh_plan.set("A → B")
        w.adaptive_choice.invoke()
        self.wait(w)
        self.assertEqual(w._settings()["meshes"], (pcb.PRESETS["B"],))
        self.assertEqual(w._settings()["adaptive"], Adaptive())
        self.assertEqual({w.plans[name] for name in w.mesh_choice["values"]}, set("ABCD*"))
        self.assertIn("seed", w.caption["text"].lower())
        self.assertNotIn("final mesh", w.caption["text"])
        w.mesh_plan.set("Custom")
        w.entries["radial"].set("5")
        self.assertEqual(w._settings()["meshes"][0].radial, 5)
        for key, invalid in (("max_passes", "1"), ("max_cells", "10.5"),
                             ("growth_pct", "nan"), ("growth_pct", "101")):
            with self.subTest(key=key, invalid=invalid):
                before = w.entries[key].get()
                w.entries[key].set(invalid)
                with self.assertRaises(ValueError):
                    w._settings()
                w.entries[key].set(before)
        w.entries["max_cells"].set("10")
        with patch.object(pcb, "solve") as solve:
            w.run()
            self.assertIn("cell limit", w.status["text"].lower())
            solve.assert_not_called()
        w.adaptive.set(False)
        self.wait(w)
        self.assertIsNone(w._settings()["adaptive"])
        self.assertIn("C → D", w.mesh_choice["values"])

    @unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_adaptive_stop_and_regrading_keep_the_original_solves(self, _):
        w = self.open("X02")
        w.adaptive.set(True)
        w.entries["growth_pct"].set("8.5")
        w.entries["max_passes"].set("5")
        w.entries["max_cells"].set("65000")
        w.drives[1][1].set("73")
        with patch.object(pcb, "solve", side_effect=_adaptive_study) as solve:
            w.run()
            self.assertTrue(w.adaptive_choice.instate(["disabled"]))
            self.wait(w)
            self.assertIsNotNone(w.result, w.status["text"])
            self.assertEqual(solve.call_args.kwargs["adaptive"], Adaptive(5, 65000, 8.5))
            np.testing.assert_allclose(solve.call_args.kwargs["adaptive_drive"], w._drive())
            self.assertIn("converged", w.banner["text"].lower())
            self.assertIn(w.result.stop_reason, w.status["text"])
            w.book.select(w.pages["Refinement"])
            w.update()
            self.assertTrue(w.pages["Refinement"].winfo_children())
            self.assertIn("Streak", w.caption["text"])
            w.entries["target"].set("0.2")
            self.wait(w)
            self.assertIn("Review", w.banner["text"])
            self.assertEqual(w.result.run_target_pct, 1.)
            self.assertIn("0.2%", w.status["text"])
            self.assertIn(w.result.stop_reason, w.status["text"])
            w.entries["target"].set("1")
            w.drives[1][1].set("180")
            self.wait(w)
            self.assertFalse(np.allclose(w.result.adaptive_drive, w._drive()))
            self.assertIn("Regraded", w.status["text"])
            with patch.object(w, "clipboard_clear"), patch.object(w, "clipboard_append") as copy:
                w._copy()
            for word in ("As-run drive", "Original target", w.result.stop_reason,
                         "Refinement", "Refined conductor sides", "Wall impedance by mesh"):
                self.assertIn(word, copy.call_args.args[0])
            self.assertEqual(solve.call_count, 1)
            w.entries["max_passes"].set("6")
            self.assertIsNone(w.result)
            self.assertTrue(w.save.instate(["disabled"]))

    @unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_adaptive_single_mesh_and_unconfirmed_grade(self, _):
        w = self.open("X01")
        w.adaptive.set(True)
        self.wait(w)
        study = _adaptive_study(**w._settings())
        for count, label in ((1, "untested"), (2, "Confirm")):
            w.result = replace(study, levels=study.levels[:count], stop_reason="Cell limit reached.")
            w._draw()
            self.assertIn(label, w.banner["text"])
            self.assertEqual(w.banner["fg"], TONES["warn"])
            self.assertIn("Cell limit", w.status["text"])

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
