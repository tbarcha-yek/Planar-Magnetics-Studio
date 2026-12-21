"""Desktop regression checks with a local synthetic basis and no external process."""
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_winding_field import INDUCTOR, load_design
from benchmark_elmer import FIXTURES
from planar_magnetics_elmer import Cancelled
from planar_magnetics_elmer_ui import ElmerWindow
from test_elmer import synthetic


class ElmerDesktop(unittest.TestCase):
    def open(self, path):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        d = load_design(path)
        data = dict(d=d.geometry, plan=d.plan, stack=d.stack, core=d.core, mat=d.material,
                    gap_mm=d.gap_mm, t_adh_um=d.adhesive_um)
        w = ElmerWindow(root, data, "Test core", 500., 100.)
        root.update()
        return w

    def wait(self, win):
        end = time.monotonic() + 10
        while win.future is not None and time.monotonic() < end:
            win.update()
            time.sleep(.02)
        self.assertIsNone(win.future)

    def test_missing_solver_preview_and_invalid_inputs(self):
        with patch("planar_magnetics_elmer.find_solver", side_effect=FileNotFoundError("missing")):
            w = self.open(INDUCTOR)
            self.assertIn("missing", w.status.cget("text"))
            self.assertEqual(len(w.preview.figure.axes), 2)
            w.drives[0][0].set("3.5")
            w._apply_preset()
            self.assertAlmostEqual(w._drive()[0], 3.5)
            w.run()
            self.assertIsNone(w.future)
            w.entries["far"].set("14")
            with self.assertRaisesRegex(ValueError, "far boundary"):
                w._settings()

    @patch("planar_magnetics_elmer.find_solver", return_value="ElmerSolver")
    def test_outputs_follow_drive_and_cancelled_rerun(self, _):
        w = self.open(FIXTURES / "X02.json")
        np.testing.assert_allclose(w._drive(), [1., -2.], atol=1e-14)
        with patch("planar_magnetics_elmer.solve", return_value=synthetic()) as solve:
            w.run()
            self.wait(w)
            w.update()
            self.assertIsNotNone(w.result)
            w.drives[1][1].set("90")
            self.assertTrue(w.copy.instate(["disabled"]))
            w._draw()
            self.assertFalse(w.copy.instate(["disabled"]))
            np.testing.assert_allclose(w._drive(), [1., 2j], atol=1e-14)
            self.assertIn("500 kHz", w.summary.cget("text"))
            self.assertEqual(solve.call_count, 1)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"study.csv"
                with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)):
                    w._save()
                self.assertIn("L11", path.read_text(encoding="utf-8-sig"))

        def stopped(**kwargs):
            kwargs["cancel"].wait(2)
            raise Cancelled("Stopped")

        with patch("planar_magnetics_elmer.solve", side_effect=stopped):
            w.run()
            self.assertIsNone(w.result)
            w.cancel()
            self.wait(w)
            w.preset.current(0)
            w._apply_preset()
            self.assertIsNone(w.result)
            self.assertTrue(w.copy.instate(["disabled"]))
            self.assertFalse(w.book.winfo_manager())

    @patch("planar_magnetics_elmer.find_solver", return_value="ElmerSolver")
    def test_changed_mesh_clears_results_and_rejects_invalid_base(self, _):
        w = self.open(FIXTURES / "X02.json")
        w.result = synthetic()
        w._draw()
        w.entries["through"].set("0")
        self.assertIsNone(w.result)
        self.assertTrue(w.save.instate(["disabled"]))
        w.run()
        self.assertIsNone(w.future)
        self.assertIn("cells", w.status.cget("text"))


if __name__ == "__main__":
    unittest.main()
