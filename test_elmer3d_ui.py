"""Desktop checks for 3D controls with local data and no Elmer installation."""
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer import FIXTURES
from benchmark_winding_field import load_design
import planar_magnetics_elmer as fem
import planar_magnetics_elmer3d as fem3d
from planar_magnetics_elmer_reference import layers
from planar_magnetics_elmer_adaptive import Adaptive
from planar_magnetics_elmer3d_fields import Fields3D
from planar_magnetics_elmer3d_mesh import make_grid
from planar_magnetics_elmer3d_ui import Elmer3DWindow


def _synthetic(model, core, meshes, **kwargs):
    """Distribute synthetic heat evenly across copper patches for the viewer."""
    grid = make_grid(model, core, meshes[-1])
    result = layers(model)
    patches = np.flatnonzero(grid.zones == 1)
    size = len(model.labels), len(patches)
    vector = np.zeros((*size, len(model.names), 3), complex)
    columns = np.repeat(result.grams[:, None], len(patches), axis=1) / len(patches)
    fields = Fields3D(result.grams, np.stack([result.currents]*2), result.currents, patches,
                      np.ones(size), columns, vector, vector)
    adaptive = kwargs.get("adaptive")
    checks = {"Map vs foil heat (%)": 10. if adaptive is None else 0.}
    history = tuple(fem.Level(mesh, grid.ids.size, result, checks, 1.) for mesh in meshes)
    return fem3d.Study3D(model, history, grid, fields, {"Studio angular Fine": result},
                         kwargs["executable"], "", kwargs["tolerance_pct"], core,
                         adaptive=adaptive, stop_reason="Cell limit" if adaptive else "",
                         run_target_pct=kwargs["tolerance_pct"],
                         adaptive_drive=kwargs.get("adaptive_drive") or ())


class Elmer3DDesktop(unittest.TestCase):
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
        win = Elmer3DWindow(root, inputs, d.core.name, 500., 100.)
        root.update()
        return win

    def wait(self, win):
        deadline = time.monotonic() + 10
        while (win.future is not None or win._update_id is not None) and time.monotonic() < deadline:
            win.update()
            time.sleep(.02)
        self.assertIsNone(win.future)
        self.assertIsNone(win._update_id)
        win.update()

    @patch.object(fem, "find_solver", side_effect=FileNotFoundError("missing solver"))
    def test_preview_without_solver_and_custom_controls(self, _):
        w = self.open("X01")
        self.assertIn("missing solver", w.status.cget("text"))
        self.assertEqual(len(w.preview.figure.axes), 3)
        self.assertEqual(w._settings()["meshes"], (fem3d.PRESETS["A"],))
        w.mesh_plan.set("C → D")
        self.assertEqual(w._settings()["meshes"], tuple(fem3d.PRESETS[k] for k in "CD"))
        w.mesh_plan.set("C → Custom")
        w.entries["angular"].set("12")
        with self.assertRaisesRegex(ValueError, "mesh C"):
            w._settings()
        w.entries["through"].set("6")
        self.assertEqual(w._settings()["meshes"][-1], fem3d.Mesh3D(6, 20, 12, 2))
        w.entries["air"].set("1.5")
        with self.assertRaisesRegex(ValueError, "whole numbers"):
            w._settings()
        w.mesh_plan.set("A → B")
        w.run()
        self.assertIsNone(w.future)
        self.assertIn("missing solver", w.status.cget("text"))

    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_custom_validation_and_cancel(self, _):
        w = self.open("X01")
        w.mesh_plan.set("Custom")
        w.entries["angular"].set("0")
        with patch.object(fem3d, "solve") as launch:
            w.run()
            launch.assert_not_called()
        self.assertIn("angular", w.status.cget("text"))

        def cancelled(**kwargs):
            kwargs["cancel"].wait(2.)
            raise fem.Cancelled("Stopped.")

        w.mesh_plan.set("C → D")
        with patch.object(fem3d, "solve", side_effect=cancelled):
            w.run()
            self.assertTrue(w.mesh_choice.instate(["disabled"]))
            w.cancel()
            self.wait(w)
        self.assertIsNone(w.result)
        self.assertTrue(w.mesh_choice.instate(["readonly", "!disabled"]))
        self.assertTrue(w.save.instate(["disabled"]))

    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_adaptive_seed_and_limits(self, _):
        w = self.open("X01")
        self.assertFalse(w.adaptive.get())
        w.mesh_plan.set("A → B")
        w.adaptive_choice.invoke()
        self.assertTrue(w.adaptive_form.winfo_manager())
        self.assertFalse(any("→" in text for text in w.mesh_choice["values"]))
        self.assertEqual(w._settings()["meshes"], (fem3d.PRESETS["B"],))
        self.assertEqual(w._settings()["adaptive"], Adaptive())
        self.wait(w)
        self.assertIn("Seed", w.caption.cget("text"))
        self.assertIn("radial", w.banner.cget("text"))
        w.entries["max_passes"].set("2")
        self.wait(w)
        self.assertIn("three passes", w.plan_note.cget("text"))
        w.entries["max_passes"].set("1.5")
        with self.assertRaisesRegex(ValueError, "whole numbers"):
            w._settings()
        w.entries["max_passes"].set("3")
        w.entries["growth_pct"].set("nan")
        with self.assertRaisesRegex(ValueError, "growth"):
            w._settings()
        w.entries["growth_pct"].set("7.5")
        w.entries["max_cells"].set("10")
        with patch.object(fem3d, "solve") as launch:
            w.run()
            launch.assert_not_called()
        self.assertIn("cell limit", w.status.cget("text"))
        w.adaptive_choice.invoke()
        self.assertFalse(w.adaptive_form.winfo_manager())
        self.assertIn("C → Custom", w.mesh_choice["values"])
        self.assertIsNone(w._settings()["adaptive"])
        w.mesh_plan.set("C → Custom")
        w.adaptive_choice.invoke()
        self.assertEqual(w.mesh_plan.get(), "Custom")
        self.assertTrue(w.custom.winfo_manager())

    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_adaptive_launch_and_post_run_grading(self, _):
        w = self.open("X02")
        w.adaptive.set(True)
        w.entries["max_passes"].set("5")
        w.entries["growth_pct"].set("12")
        w.entries["max_cells"].set("20000")
        w.drives[1][1].set("120")
        with patch.object(fem3d, "solve", side_effect=_synthetic) as solve:
            w.run()
            self.assertTrue(w.adaptive_choice.instate(["disabled"]))
            self.wait(w)
            self.assertTrue(w.adaptive_choice.instate(["!disabled"]))
            self.assertEqual(solve.call_args.kwargs["adaptive"], Adaptive(5, 20000, 12.))
            self.assertEqual(solve.call_args.kwargs["adaptive_drive"], tuple(w._drive()))
            self.assertIn("Cell limit", w.status.cget("text"))
            self.assertNotIn("Regraded", w.status.cget("text"))
            w.book.select(w.pages["Convergence"])
            w.update()
            self.assertIn("Radial", w.caption.cget("text"))
            w.drives[1][1].set("90")
            w._draw()
            self.assertIn("Regraded", w.status.cget("text"))
            w.entries["target"].set("0.75")
            w._draw()
            self.assertIn("0.75%", w.status.cget("text"))
            self.assertEqual(w.result.run_target_pct, 1.)
            self.assertEqual(w.result.tolerance_pct, .75)
            self.assertEqual(solve.call_count, 1)
            w.entries["max_cells"].set("30000")
            self.assertIsNone(w.result)
            self.assertTrue(w.save.instate(["disabled"]))

    @patch.object(fem, "find_solver", return_value="ElmerSolver")
    def test_reuse_fields_export_and_invalidate_on_mesh_edit(self, _):
        w = self.open("X02")
        np.testing.assert_allclose(w._drive(), [1, -2], atol=1e-14)
        w.keep.set(True)
        with tempfile.TemporaryDirectory() as folder, \
                patch("tkinter.filedialog.askdirectory", return_value=folder), \
                patch.object(fem3d, "solve", side_effect=_synthetic) as solve:
            w.run()
            self.wait(w)
            self.assertEqual(solve.call_args.kwargs["output"], folder)
            self.assertIsNotNone(w.result, w.status.cget("text"))
            self.assertIn("Review maps", w.banner.cget("text"))
            fields = w.result.fields
            w.mesh_plan.set(w.mesh_plan.get())
            self.assertIs(w.result.fields, fields)
            w.entries["target"].set("")
            w._draw()
            self.assertIn("target", w.status.cget("text"))
            self.assertTrue(w.save.instate(["disabled"]))
            w.entries["target"].set("0.5")
            w._draw()
            self.assertIs(w.result.fields, fields)
            self.assertEqual(w.result.tolerance_pct, 0.5)
            w.drives[1][1].set("90")
            self.assertTrue(w.save.instate(["disabled"]))
            w._draw()
            np.testing.assert_allclose(w._drive(), [1, 2j], atol=1e-14)
            self.assertEqual(solve.call_count, 1)
            for name, page in w.pages.items():
                w.book.select(page)
                w.update()
                self.assertTrue(w.caption.cget("text"), name)
                self.assertTrue(page.winfo_children(), name)
            path = Path(folder) / "study.csv"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)):
                w._save()
            csv = path.read_text(encoding="utf-8-sig")
            for word in ("Elmer 3D", "L11", "Yoke exposure"):
                self.assertIn(word, csv)
            w.mesh_plan.set("A → B")
            self.assertIsNone(w.result)
            self.assertTrue(w.copy.instate(["disabled"]))


if __name__ == "__main__":
    unittest.main()
