"""Peak units, phasor mixing, nonuniform cell picking and interactive plot refresh."""
from types import SimpleNamespace
import tkinter as tk
import unittest

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from planar_magnetics_elmer_plots import FieldView, _draw, _values


def _fixture():
    model = SimpleNamespace(names=("P1", "S1"), labels=("L01", "L04"), ports=(0, 1),
                            foil_z_mm=((.2, .3), (-.3, -.2)), inner_mm=2., outer_mm=5.,
                            shell_mm=7., extent_mm=(-2., 2.))
    # Nonuniform edges alternate with the quadratic midpoints expected by Elmer.
    grid = SimpleNamespace(r=np.array([0, 1, 2, 2.1, 2.2, 3.6, 5, 6, 7]) * .001,
                           z=np.array([-2, -1.15, -.3, -.25, -.2, 0, .2, .25, .3, 1.15, 2]) * .001,
                           ids=np.array([[4, 4, 4, 4], [4, 2, 2, 4], [4, 3, 3, 4],
                                         [4, 1, 1, 4], [4, 4, 4, 4]]))
    j = (grid.ids <= 2) * 1.e6
    j[3, 2] *= 2
    b = np.ones_like(j) * 1.e-3
    fields = SimpleNamespace(j=np.stack([j, 1j*j]), br=np.stack([3*b, 0*b]), bz=np.stack([4j*b, 0*b]))
    return model, grid, fields


class Maps(unittest.TestCase):
    def test_phasors_cancel_before_magnitude_and_use_peak_units(self):
        _, _, fields = _fixture()
        np.testing.assert_allclose(_values(fields, [1, 1j], 0, None)[0], 0.)
        self.assertEqual(_values(fields, [1, -1j], 0, None)[0][3, 2], 4.)
        j, envelope = _values(fields, [0, 1], 0, 90)
        self.assertAlmostEqual(j[3, 2], -2.)
        self.assertEqual(envelope[3, 2], 2.)

    def test_elliptical_vector_norm_and_instantaneous_components(self):
        _, _, fields = _fixture()
        for k, angle, expected in ((1, None, 5.), (1, 0, 3.), (1, 90, 4.),
                                   (2, 180, -3.), (3, 90, -4.)):
            np.testing.assert_allclose(_values(fields, [1, 0], k, angle)[0], expected)

    def test_mask_coordinates_and_resizing(self):
        fig = Figure(figsize=(7.8, 2.8), dpi=100, constrained_layout=True)
        canvas = FigureCanvasAgg(fig)
        args = _fixture()
        ax = _draw(fig, *args, [1, 0], 0, None, 0, False)
        self.assertIn("L01 · P1   1 A/mm²", ax.format_coord(2.1, .25))
        self.assertIn("L01 · P1   2 A/mm²", ax.format_coord(2.3, .25))
        self.assertIn("L04 · S1", ax.format_coord(2.3, -.25))
        self.assertIn("Air", ax.format_coord(2.3, 0.))
        self.assertNotIn("A/mm²", ax.format_coord(2.3, 0.))
        self.assertEqual(ax.format_coord(-2., 0.), "")
        self.assertTrue(np.ma.is_masked(ax.collections[0].get_array()))
        for region in range(5):
            fig.set_size_inches(5.1 if region % 2 else 8.4, 2.5)
            ax = _draw(fig, *args, [0, 0], region % 4, 90, region, True)
            canvas.draw()
            self.assertEqual(len(fig.axes), 2)
            self.assertIn("Zero field", ax.get_title(loc="left"))
            boxes = [axis.get_tightbbox(canvas.get_renderer()) for axis in fig.axes]
            self.assertFalse(boxes[0].overlaps(boxes[1]))
            for box in boxes:
                self.assertGreaterEqual(min(box.x0, box.y0), -1)
                self.assertLessEqual(box.x1, fig.bbox.width + 1)
                self.assertLessEqual(box.y1, fig.bbox.height + 1)


class Viewer(unittest.TestCase):
    def test_field_switch_after_zoom_and_reset(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        root.geometry("850x390")
        viewer = FieldView(root)
        viewer.pack(fill="both", expand=True)
        args = _fixture()
        viewer.show(*args, [1, 0])
        root.update()
        xlim = viewer.figure.axes[0].get_xlim()
        viewer.figure.axes[0].set_xlim(2.1, 2.3)
        viewer.quantity.current(1)
        viewer.quantity.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertEqual(len(viewer.figure.axes), 2)
        self.assertIn("5 mT", viewer.figure.axes[0].format_coord(2.1, .25))
        np.testing.assert_allclose(viewer.figure.axes[0].get_xlim(), [2.1, 2.3])
        viewer.toolbar.home()
        root.update()
        np.testing.assert_allclose(viewer.figure.axes[0].get_xlim(), xlim)
        viewer.region.current(4)
        viewer.region.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertLess(viewer.figure.axes[0].get_ylim()[1], 0.)
        viewer.show(*args, [0, 0])
        root.update()
        self.assertIn("0 mT", viewer.figure.axes[0].format_coord(2.1, -.25))
        viewer.clear()
        root.update()
        self.assertEqual(len(viewer.figure.axes), 0)


if __name__ == "__main__":
    unittest.main()
