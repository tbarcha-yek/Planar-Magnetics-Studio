"""XY symmetry, mesh cuts, power and interaction without an Elmer installation."""
import tkinter as tk
from types import SimpleNamespace
import unittest

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from planar_magnetics_elmer3d_fields import Fields3D
from planar_magnetics_elmer3d_plots import (
    FieldView, _draw, _foil_loss, _section, _values, mesh_preview,
)


def _fixture():
    model = SimpleNamespace(names=("P1", "S1"), labels=("L01", "L05"), ports=(0, 1),
                            foil_z_mm=((.2, .3), (-.3, -.2)), shell_mm=4., extent_mm=(-2., 2.))
    xy = np.array([(x, y) for y in range(3) for x in (0., 1., 1.25, 3., 4.)])
    # Two covered bricks and a pair of exposed triangular prisms per copper slab.
    patches = ((0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8),
               (6, 7, 12), (6, 12, 11))
    ids = np.tile([4, 3, 3, 4, 3, 3], (9, 1))
    ids[[0, -1], :4] = 4
    copper = np.array([1, 2, 4, 5])
    ids[2:4, copper] = 2
    ids[5:7, copper] = 1
    grid = SimpleNamespace(xy_mm=xy, patches=patches, zones=np.array([2, 1, 1, 3, 1, 1]),
                           yoke=np.array([True]*4+[False]*2),
                           z_mm=np.array([-2, -1, -.3, -.25, -.2, .2, .25, .3, 1, 2]), ids=ids)
    vectors = np.zeros((2, 4, 2, 3), complex)
    vectors[:, :, 0, :] = [3., 4., 12.]
    vectors[1] *= 2
    vectors[:, :, 1, :] = 1j*vectors[:, :, 0, :]
    volumes = np.tile([.1, .7, .05, .05], (2, 1))
    power = np.array([[1., 2., .5, .25], [2., 1., 1., 1.]])
    grams = power[:, :, None, None] * np.array([[1., 1j], [-1j, 1.]])/500
    fields = Fields3D(grams.sum(axis=1), None, None, copper, volumes, grams,
                      vectors * 1.e6, vectors * 1.e-3)
    return model, grid, fields


class Maps(unittest.TestCase):
    def test_complex_drive_before_magnitude_and_loss(self):
        _, grid, fields = _fixture()
        for q in range(9):
            np.testing.assert_allclose(_values(fields, [1, 1j], q, None)[0], 0.)
        for q in (1, 2):
            values, limits = _values(fields, [1, -1j], q, None)
            np.testing.assert_allclose(values[0], 26.)
            np.testing.assert_allclose(limits, [26., 52.])
        np.testing.assert_allclose(_foil_loss(grid, fields, [1, -1j]), [[12., 12.], [3., 8.]])
        np.testing.assert_allclose(_values(fields, [1, 0], 0, None)[0][0, 0, 0], 10.)

    def test_signed_mirror_parity_and_phase(self):
        _, _, fields = _fixture()
        # Reflections preserve positive circulation, even for nonzero axial J.
        for q, expected in enumerate(((3, 3, -3, -3), (4, -4, -4, 4), (12, -12, 12, -12),
                                      (3, -3, -3, 3), (4, 4, -4, -4), (12, 12, 12, 12)), 3):
            a, limit = _values(fields, [1, 0], q, 0)
            b, other = _values(fields, [0, 1], q, 90)
            np.testing.assert_allclose(a[0, :, 0], expected)
            np.testing.assert_allclose(b, -a)
            np.testing.assert_allclose(limit, other)

    def test_real_edges_and_readout_after_mirroring(self):
        model, grid, fields = _fixture()
        x, ids = _section(grid)
        np.testing.assert_allclose(x, [0., 1., 1.25, 3., 4.])
        np.testing.assert_array_equal(ids, grid.ids[:, :4])
        fig = Figure(figsize=(5.5, 2.8), constrained_layout=True)
        canvas = FigureCanvasAgg(fig)
        mesh_preview(fig, model, grid)
        canvas.draw()
        self.assertEqual(len(fig.axes), 3)
        ax, bars, note = _draw(fig, model, grid, fields, [1, 0], 0, 3, 0, True, True)
        canvas.draw()
        self.assertIn("20.00% outside yoke", note)
        self.assertIn("3 A/mm²", ax.format_coord(-1.2, .5))
        self.assertIn("-3 A/mm²", ax.format_coord(-1.2, -1.4))
        self.assertEqual(ax.format_coord(.3, .1), "")
        self.assertIn("L05   5 mW", bars.format_coord(0., 1.))
        self.assertEqual(ax.collections[-1].get_clim(), (-6., 6.))
        self.assertEqual(len(fig.axes), 3)
        boxes = [axis.get_tightbbox(canvas.get_renderer()) for axis in fig.axes]
        for i, box in enumerate(boxes):
            self.assertFalse(any(box.overlaps(b) for b in boxes[:i]))
            self.assertGreaterEqual(min(box.x0, box.y0), -1)
            self.assertLessEqual(box.x1, fig.bbox.width+1)
            self.assertLessEqual(box.y1, fig.bbox.height+1)


class Viewer(unittest.TestCase):
    def test_interaction_and_zoom(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        root.geometry("850x430")
        viewer = FieldView(root)
        viewer.pack(fill="both", expand=True)
        data = _fixture()
        viewer.show(*data, [1, 0])
        root.update()
        self.assertTrue(viewer.phase.instate(["disabled"]))
        default = viewer.figure.axes[0].get_xlim()
        viewer.figure.axes[0].set_xlim(1., 1.25)
        viewer._pick(SimpleNamespace(button=1, inaxes=viewer._bars, ydata=.9))
        root.update()
        self.assertEqual(viewer.foil.current(), 1)
        viewer.quantity.current(2)
        viewer.quantity.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertFalse(viewer.phase.instate(["disabled"]))
        self.assertIn("26 mT", viewer.figure.axes[0].format_coord(1.2, .5))
        np.testing.assert_allclose(viewer.figure.axes[0].get_xlim(), [1., 1.25])
        viewer.toolbar.home()
        root.update()
        np.testing.assert_allclose(viewer.figure.axes[0].get_xlim(), default)
        viewer.show(*data, [0., 0.])
        root.update()
        self.assertIn("L05 · S1   0 mT", viewer.figure.axes[0].format_coord(1.2, .5))
        viewer.clear()
        root.update()
        self.assertEqual(len(viewer.figure.axes), 0)


if __name__ == "__main__":
    unittest.main()
