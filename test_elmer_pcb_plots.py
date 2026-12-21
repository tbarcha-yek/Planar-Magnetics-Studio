"""Routed mesh cuts, phasor maps and UI checks without a field solver."""
import tkinter as tk
from types import SimpleNamespace
import unittest

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from planar_magnetics_elmer_pcb import PCBGrid, PRESETS, Solid, from_design
from planar_magnetics_elmer_pcb_fields import PCBFields
from planar_magnetics_elmer_pcb_plots import (
    FieldView, _contact, _draw, _group, _section, _values, mesh_preview,
)


def _fixture():
    model = SimpleNamespace(names=("P1",), labels=("L01",))
    xy = np.array([(x, y) for y in (0., 1.) for x in range(-2, 3)])
    triangles = np.array([(i, i+1, i+6) if t == 0 else (i, i+6, i+5)
                          for i in range(4) for t in range(2)])
    ids = np.array([[1, 1, 2, 2, 5, 5, 3, 3]]*2 + [[5, 5, 4, 4, 5, 5, 5, 5]])
    regions = (Solid("L01", 0, "foil", 0., 1., None), Solid("V001", 0, "via", 0., 1., None),
               Solid("V002", 0, "via", 0., 1., None), Solid("P1_IN", 0, "lead_in", 1., 2., None))
    grid = PCBGrid(xy, triangles, np.array([0., .25, 1., 2.]), ids, regions)
    cells = np.flatnonzero(ids.ravel() <= 4)
    slabs = cells // len(triangles)
    volumes = np.diff(grid.z_mm)[:, None]*np.full(ids.shape, .5)
    heat = np.array([1., 5., 6.])[slabs]*volumes.flat[cells]
    vectors = np.array([[3., 4j, 12.], [-1., 4j, 12.], [10., 20., 30.]])[slabs]
    fields = PCBFields(np.zeros((4, 1, 1)), None, None, None, volumes, cells,
                       heat[:, None, None]/500, vectors[:, None]*1.e6, vectors[:, None]*1.e-3)
    return model, grid, fields


class Maps(unittest.TestCase):
    def test_real_cuts_show_hollow_via_and_same_port_terminal(self):
        try:
            from shapely import constrained_delaunay_triangles
        except ImportError:
            self.skipTest("PCB meshes require Shapely >= 2.1")
        from benchmark_elmer import FIXTURES, load_design
        from planar_magnetics_elmer_pcb_mesh import make_grid
        for case in ("X01", "X02"):
            design = load_design(FIXTURES / f"{case}.json")
            board = from_design(design.geometry, design.plan, design.stack, design.core,
                                design.material, 500.e3, 100.)
            grid = make_grid(board, PRESETS["A"])
            for i, label in enumerate(board.model.labels, 1):
                with self.subTest(case=case, layer=label):
                    z = np.flatnonzero((grid.ids == i).any(axis=1))[0]
                    (via, a, _), (pin, b, _) = _contact(grid, i, z)
                    self.assertEqual(grid.regions[pin-1].port, grid.regions[i-1].port)
                    x, ids = _section(grid, a, (b-a)/np.linalg.norm(b-a))
                    self.assertTrue((np.diff(x) > 0).all())
                    self.assertIn(pin, ids)
                    # The line origin is in the bore between two plating walls.
                    k = np.searchsorted(x, 0.) - 1
                    self.assertEqual(ids[z, k], len(grid.regions) + 1)
                    self.assertIn(via, ids[z, :k])
                    self.assertIn(via, ids[z, k+1:])

    def test_section_crosses_real_mesh_contacts(self):
        model, grid, _ = _fixture()
        x, ids = _section(grid, np.array([0., .5]), np.array([1., 0.]))
        np.testing.assert_allclose(x, np.arange(-2., 2.1, .5))
        np.testing.assert_array_equal(ids, grid.ids)
        fig = Figure(figsize=(5.5, 3.1), constrained_layout=True)
        canvas = FigureCanvasAgg(fig)
        mesh_preview(fig, model, grid)
        canvas.draw()
        self.assertEqual(len(fig.axes), 3)
        self.assertIn("V001", fig.axes[1].get_title())
        self.assertIn("P1_IN", fig.axes[1].get_title())

    def test_depth_weighting_vectors_and_units(self):
        _, grid, fields = _fixture()
        data = fields.average([1.])
        for q, expected in enumerate([4., np.sqrt(160), np.sqrt(160), 0., 4., 12., 0., 4., 12.]):
            mask, values, _ = _values(grid, data, 0, None, q, None, False)
            np.testing.assert_array_equal(mask, grid.ids[0] == 1)
            np.testing.assert_allclose(values, expected, atol=1.e-12)
        for q in (4, 7):
            _, values, limit = _values(grid, data, 1, 0, q, 90, True)
            np.testing.assert_allclose(values, -4.)
            self.assertAlmostEqual(limit, 20.)
        np.testing.assert_allclose(_values(grid, data, 1, 0, 1, None, False)[1], 13.)
        self.assertEqual(_group(grid, 1), [1, 2])
        self.assertEqual(_group(grid, 3), [3])

    def test_readout_in_selected_copper_only(self):
        model, grid, fields = _fixture()
        fig = Figure(figsize=(5.5, 2.8), constrained_layout=True)
        canvas = FigureCanvasAgg(fig)
        ax, bars, note = _draw(fig, model, grid, fields.average([1.]), np.array([4., 4., 4., 6.]),
                               1, 1, 3, 0, True, True)
        canvas.draw()
        self.assertIn("V001", note)
        self.assertIn("-1 A/mm²", ax.format_coord(-.4, .3))
        self.assertEqual(ax.format_coord(.4, .3), "")
        self.assertIn("V002   4 mW", bars.format_coord(0., 1.))
        self.assertEqual(ax.collections[-1].get_clim(), (-10., 10.))


class Viewer(unittest.TestCase):
    def test_select_barrel_depth_phase_and_drive(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        root.geometry("700x400")
        viewer = FieldView(root)
        viewer.pack(fill="both", expand=True)
        fixture = _fixture()
        viewer.show(*fixture, [1.])
        root.update()
        self.assertTrue(viewer.phase.instate(["disabled"]))
        self.assertIn("4 mW", viewer.note.cget("text"))
        viewer.foil.current(1)
        viewer.foil.event_generate("<<ComboboxSelected>>")
        root.update()
        viewer._pick(SimpleNamespace(button=1, inaxes=viewer._bars, ydata=.9))
        self.assertEqual(viewer.foil.current(), 2)
        self.assertEqual(len(viewer.depth["values"]), 3)
        viewer.depth.current(2)
        viewer.quantity.current(3)
        viewer.phase.current(1)
        viewer.depth.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertFalse(viewer.phase.instate(["disabled"]))
        self.assertIn("-1 A/mm²", viewer._ax.format_coord(1.5, .1))
        viewer._ax.set_xlim(1., 1.8)
        viewer.show(*fixture, [-2.])
        root.update()
        self.assertEqual(viewer.depth.current(), 2)
        self.assertIn("16 mW", viewer.note.cget("text"))
        self.assertIn("2 A/mm²", viewer._ax.format_coord(1.5, .1))
        np.testing.assert_allclose(viewer._ax.get_xlim(), [1., 1.8])
        viewer.foil.current(3)
        viewer._refresh()
        self.assertEqual(viewer.depth.current(), 0)
        self.assertIn("24 mW", viewer.note.cget("text"))
        viewer.clear()
        root.update()
        self.assertEqual(len(viewer.figure.axes), 0)


if __name__ == "__main__":
    unittest.main()
