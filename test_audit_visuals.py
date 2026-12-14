"""Numerical labels and responsive chart checks without a desktop display."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from matplotlib.backend_bases import ResizeEvent
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np

import benchmark_winding_field as bench
import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as vis
import test_short_fixture_ui as fixture_ui


def canvas(w=1092, h=379):
    fig = Figure(figsize=(w/100, h/100), dpi=100)
    FigureCanvasAgg(fig)
    return fig


def resize(fig, w, h):
    fig.set_size_inches(w/100, h/100)
    fig.canvas.callbacks.process("resize_event", ResizeEvent("resize_event", fig.canvas))
    fig.canvas.draw()


class ChartAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = bench.load_design(bench.TRANSFORMER)
        app = fixture_ui.ShortFixtureViewTests.app_for(cls.design)
        _, worker = studio.CoilApp.show_acr(app)
        cls.ac = worker({"solver": "1D foil network + sweep", "ports": "P1 → S1",
                         "f": 500, "t": 100, "I P1": 1, "I S1": -2.5})(Event())

    def test_sweep_labels_fit_and_switching_views_disposes_old_resize_handler(self):
        d = self.design
        fig = canvas()
        sweep = self.ac["sweep"]
        args = fig, self.ac, (sweep["f_hz"], sweep["Fr_eff"]), d.plan, d.stack, pm.winding_colors(d.plan)
        vis.figure_acr(*args)
        for size in [(482, 206), (772, 156), (1092, 379)]:
            resize(fig, *size)
            label = fig.axes[-1].xaxis.label
            self.assertEqual(label.get_text(), "Frequency (kHz)")
            self.assertGreaterEqual(label.get_window_extent(fig.canvas.get_renderer()).y0, 0.)
        vis.figure_acr(*args, view="stack")
        resize(fig, 780, 300)
        self.assertEqual(fig.axes[-1].get_title(loc="left"), "Spacer energy (nJ)")

    def test_foil_region_legend_clear_of_drive(self):
        d = self.design
        foils = [dict(row, zone_loss_W=dict.fromkeys(vis.SHEET_ZONES, row["P_W"]/3))
                 for row in self.ac["stack_profile"]["foils"]]
        result = dict(self.ac, stack_profile=dict(self.ac["stack_profile"], foils=foils))
        fig = canvas()
        vis.figure_acr(fig, result, None, d.plan, d.stack, pm.winding_colors(d.plan), view="regions")
        for size in [(772, 156), (482, 206), (1092, 379)]:
            resize(fig, *size)
            renderer = fig.canvas.get_renderer()
            labels = {t.get_text(): t.get_window_extent(renderer) for t in fig.texts if t.get_visible()}
            drive = next(v for k, v in labels.items() if k.startswith("Signed RMS"))
            for name in vis.SHEET_ZONES.values():
                self.assertLess(labels[name].y1, drive.y0, (size, name))

    def test_via_land_below_cutout_target_cannot_show_all_clear(self):
        d = self.design
        result = pm.render_layer_check_fig(canvas(), d.geometry, d.plan, d.stack)
        result.update(pcb_edge_ok=True, core_fit_ok=True, via_other_ok=True, via_same_ok=True,
                      via_slot_clearance_mm=result["pcb_edge_target_mm"] - .02)
        summary = vis.summarize_via(result)
        self.assertEqual(summary["badge"], ("1 CLEARANCE BELOW TARGET", "bad"))
        self.assertEqual(summary["tiles"][-1]["badge"], ("BELOW", "bad"))

    def test_design_marker_uses_solved_value_and_names_the_k_pair(self):
        d = self.design
        result = pm.coupling(d.geometry, d.plan, d.stack, A_L_nH=4000., core=d.core)
        gap = .0031
        fig = canvas()
        vis.figure_coupling(fig, result, ([0., .01], [130., 40.]), ([0., .01], [.99, .96]),
                            gap, pm.winding_colors(d.plan))
        design = next(t for t in fig.axes[-2].texts if t.get_text().startswith("design gap"))
        self.assertEqual(design.xy, (gap, result["L_p_H"]*1.e6))
        self.assertIn("P1–S1", fig.axes[-1].get_ylabel())
        np.testing.assert_allclose(fig.axes[-1].lines[0].get_ydata()[1], result["k_matrix"][0][1])

    def test_deep_capacitance_stack_keeps_all_interfaces_and_separates_labels(self):
        d = self.design
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 4, 2),
                                               pm.Winding("S1", "secondary", 2, 4)])
        stack = pm.Stackup(["P1", "S1"]*8, cu_weight="1 oz", dielectric_mm=.07, er=3.4,
                           tan_d=.002, layer_turns=[1, 1, 2, 1, 3, 1, 4, 1, 1, 2, 2, 2, 3, 2, 4, 2])
        cap = pm.winding_capacitances(d.geometry, plan, stack, f_hz=500e3, core=d.core)
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "expected.txt")
            pm.write_q3d_expected_layer_matrix(path, d.geometry, plan, stack)
            q3d = pm.reduce_q3d_layer_matrix(path, d.geometry, plan, stack)
        colors = pm.winding_colors(plan)
        for bars, fig in ((15, vis.figure_cap(canvas(), cap, plan, stack, colors)),
                          (30, vis.figure_q3d_layers(canvas(), q3d, colors))):
            self.assertEqual(len(fig.axes[0].patches), bars)
            for size in [(1092, 379), (482, 206), (1350, 610)]:
                resize(fig, *size)
                renderer = fig.canvas.get_renderer()
                headings = [t.get_window_extent(renderer) for t in fig.axes[1].texts
                            if t.get_position()[1] == 3.5]
                self.assertGreater(len(headings), 1)
                self.assertTrue(all(a.x1 < b.x0 for a, b in zip(headings, headings[1:])), size)
