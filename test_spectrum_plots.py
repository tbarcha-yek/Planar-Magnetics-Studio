"""Numerical trace checks and desktop-size layouts on a headless canvas."""
import unittest
import warnings

import numpy as np
from matplotlib.backend_bases import ResizeEvent
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from planar_magnetics_spectrum_plots import draw_harmonics, draw_sweep, draw_waveform


COLORS = {"P1": "#B6503B", "S1": "#287C9C"}
TURNS = {"P1": 5, "S1": 2}


def _spectrum(n):
    return {"rows": [{"k": k, "net_At": (3+4j)/k, "windings": {"P1": .003/k, "S1": .007/k},
                      "P_dielectric_W": .1} for k in range(1, n+1)],
            "net_dc_At": 5, "f0_hz": 500e3}


def _sweep():
    return {"f_hz": np.logspace(4, 8, 5), "Z_ohm": np.array([1j, 10j, 107j, -80j, -8j]),
            "peaks_hz": [2.6e6], "peak_Z_ohm": [9e4 + 1j], "fixed": True}


class SpectrumPlots(unittest.TestCase):
    def setUp(self):
        self.fig = Figure(figsize=(6.6, 3.4), dpi=100)
        self.canvas = FigureCanvasAgg(self.fig)

    def test_mmf_at_both_sides_of_ccm_handoff(self):
        segments = {"P1": [(0, .5, .8, 1.2)], "S1": [(.5, 1, 3, 2)]}
        draw_waveform(self.fig, segments, 500e3, TURNS, COLORS)
        current, mmf = self.fig.axes
        np.testing.assert_allclose(current.lines[0].get_xdata(), [0, 1, 1, 2])
        np.testing.assert_allclose(current.lines[0].get_ydata(), [.8, 1.2, 0, 0])
        np.testing.assert_allclose(current.lines[1].get_ydata(), [0, 0, 3, 2])
        np.testing.assert_allclose(mmf.lines[0].get_ydata(), [4, 6, 6, 4])

    def test_different_breakpoints_gaps_and_opposite_polarity(self):
        segments = {"P1": [(0, 1, 0, 2)], "S1": [(.25, .5, -1.25, -2.5)]}
        draw_waveform(self.fig, segments, 500e3, TURNS, COLORS)
        current, mmf = self.fig.axes
        np.testing.assert_allclose(current.lines[0].get_ydata(), [0, .5, .5, 1, 1, 2])
        np.testing.assert_allclose(mmf.lines[0].get_ydata(), [0, 2.5, 0, 0, 5, 10])

    def test_copper_only_and_complex_mmf(self):
        draw_harmonics(self.fig, _spectrum(3), COLORS)
        watts, mmf = self.fig.axes
        np.testing.assert_allclose([p.get_height() + p.get_y() for p in watts.containers[1]],
                                   [10, 5, 10/3])
        np.testing.assert_allclose(mmf.lines[0].get_ydata(), [5, 2.5, 5/3])
        np.testing.assert_array_equal(mmf.get_xticks(), [1, 2, 3])

    def test_refined_frequency_is_plotted_and_sampled_legend_is_distinct(self):
        sweep = _sweep()
        draw_sweep(self.fig, sweep, "P1")
        magnitude, phase = self.fig.axes
        self.assertEqual(magnitude.get_xscale(), "log")
        self.assertEqual(phase.get_xscale(), "log")
        self.assertIn("fixed", magnitude.get_title(loc="right"))
        self.assertEqual(magnitude.lines[0].get_xdata()[3], 2.6e6)
        self.assertAlmostEqual(magnitude.lines[0].get_ydata()[3], abs(9e4 + 1j))
        self.assertAlmostEqual(phase.lines[0].get_ydata()[3], np.angle(9e4+1j, deg=True))
        sweep.update(fixed=False, peaks_hz=[1e6], peak_Z_ohm=[107j])
        draw_sweep(self.fig, sweep, "P1")
        self.assertIn("sampled", self.fig.axes[1].get_title(loc="right"))
        self.assertEqual(len(self.fig.axes[0].lines[0].get_xdata()), 5)

    def test_narrow_sweep_keeps_distinct_frequency_labels(self):
        draw_sweep(self.fig, {"f_hz": np.linspace(500000, 500010, 5),
                              "Z_ohm": np.ones(5), "peaks_hz": []}, "P1")
        axis = self.fig.axes[1]
        ticks = [text.get_text() for text in axis.get_xticklabels()]
        self.assertEqual(len(set(ticks)), len(ticks))
        self.assertIn("offset from 500000 Hz", axis.get_xlabel())

    def test_single_zero_and_resize_across_views(self):
        def check_bounds():
            self.canvas.draw()
            renderer = self.canvas.get_renderer()
            boxes = [ax.get_tightbbox(renderer) for ax in self.fig.axes]
            self.assertEqual(len(boxes), 2)
            self.assertFalse(boxes[0].overlaps(boxes[1]))
            for box in boxes:
                self.assertGreaterEqual(min(box.x0, box.y0), -1)
                self.assertLessEqual(box.x1, self.fig.bbox.width + 1)
                self.assertLessEqual(box.y1, self.fig.bbox.height + 1)
        with warnings.catch_warnings():
            warnings.filterwarnings("error", ".*non-positive xlim.*")
            draw_sweep(self.fig, _sweep(), "P1")
            check_bounds()
            zero = _spectrum(1)
            zero["rows"][0].update(net_At=0j, windings={"P1": 0, "S1": 0})
            draw_harmonics(self.fig, zero, COLORS)
            check_bounds()
            draw_harmonics(self.fig, _spectrum(200), COLORS)
            for width, height in ((660, 340), (1100, 570), (480, 250)):
                self.fig.set_size_inches(width / 100, height / 100)
                self.canvas.callbacks.process("resize_event", ResizeEvent("resize_event", self.canvas))
                check_bounds()
                self.assertLess(len(self.fig.axes[1].get_xticks()), 32)
                self.assertEqual(len(self.fig.axes[0].containers[0]), 200)


if __name__ == "__main__":
    unittest.main()
