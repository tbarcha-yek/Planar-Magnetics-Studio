"""Presentation-layer checks. Run beside the application with python -m unittest -v test_visuals.

The figures and KPI tiles must quote the engine's own result dictionaries, draw
on the installed matplotlib, and keep the canvas image the size of its widget.
"""
import tkinter as tk
import unittest
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as vis


def drawn(fig):
    FigureCanvasAgg(fig).draw()
    return fig


class VisualsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(pm.__file__).resolve().parent
        entry = pm.load_core_library(folder / "planar_magnetics_cores.json")["ER23/3.6/13"]
        models = pm.load_material_library(folder / "planar_magnetics_materials.json")
        cls.core = pm.core_from_json(entry)
        cls.mat = pm.mat_adapter(entry, models["3F36_simple"])
        cls.d = pm.derive(cls.core, pm.Margins(cu2cu=.6, slot_radius_mm=.5))
        film = dict(cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002, diel_name="Polyimide")
        # the three run-guide examples: (plan, stack, gap, V_on, t_on, RMS currents, start flux)
        cls.cases = {
            "forward": (pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 5),
                                                       pm.Winding("S1", "secondary", 2, 2)]),
                        pm.Stackup(["P1", "S1"] * 4 + ["P1", "-"],
                                   layer_turns=[1, 1, 2, 1, 3, 2, 4, 2, 5, None], **film),
                        0., 28., 1e-6, {"P1": .6, "S1": 1.5}, None),
            "flyback": (pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 4),
                                                       pm.Winding("S1", "secondary", 2)]),
                        pm.Stackup(["P1", "P1", "S1", "S1", "P1", "P1"],
                                   layer_turns=[1, 2, 1, 2, 3, 4], **film),
                        .2, 24., .8e-6, {"P1": 1.2573, "S1": 2.5146}, 0.),
            "inductor": (pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 3, 2)]),
                         pm.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3], **film),
                         .3, 7., 1.190476e-6, {"P1": 3.2856}, 8.09973)}

    def op(self, name, **changes):
        plan, stack, gap, v_on, t_on, currents, start = self.cases[name]
        inputs = dict(V_on=v_on, t_on_s=t_on, f_sw_hz=350e3, I_rms=currents, temp_C=25.,
                      gap_mm=gap, B_start_mT=start)
        inputs.update(changes)
        return pm.operating_point(self.d, plan, stack, self.core, self.mat, **inputs)

    def test_engineering_notation(self):
        for value, unit, digits, text in ((81.5e-3, "W", 3, "81.5 mW"), (94.862e-6, "H", 4, "94.86 µH"),
                                          (12.9116e-3, "Ω", 4, "12.91 mΩ"), (257.4e-6, "Ω", 3, "257 µΩ"),
                                          (.9996, "W", 3, "1.00 W"), (0., "W", 3, "0 W"),
                                          (None, "W", 3, "—"), (float("nan"), "H", 3, "—")):
            with self.subTest(value=value):
                self.assertEqual(vis.eng(value, unit, digits), text)

    def test_tiles_and_badge_quote_the_engine_result(self):
        plan = self.cases["forward"][0]
        colors = pm.winding_colors(plan)
        res = self.op("forward")
        summary = vis.summarize_op(res, plan, colors)
        values = [tile["value"] for tile in summary["tiles"]]
        self.assertEqual(values, ["%.1f mT" % res["dB_mT"], vis.eng(res["L_m_H"], "H", 4),
                                  vis.eng(res["core_loss"]["P_W"], "W"),
                                  vis.eng(res["P_cu_W"], "W"),
                                  vis.eng(res["P_total_W"], "W")])
        self.assertEqual(summary["tiles"][3]["sub"], "DC %s  +  AC %s" % (
            vis.eng(res["P_cu_dc_W"], "W"), vis.eng(res["P_cu_ac_W"], "W")))
        self.assertEqual(summary["tiles"][0]["badge"], ("PASS", "ok"))
        # v7.9.1: the badge names the checks that were made
        self.assertEqual(summary["badge"], ("FLUX, FOIL AND VIA CHECKS PASS", "ok"))
        # every winding over a 5 A/mm2 limit: the badge counts the engine's own J_ok flags
        tight = self.op("forward", J_limit_A_mm2=5.)
        self.assertFalse(any(w["J_ok"] for w in tight["windings"].values()))
        self.assertEqual(vis.summarize_op(tight, plan, colors)["badge"], ("2 CHECKS OVER LIMIT", "bad"))
        # a gapped part without a starting flux has a swing but no peak verdict
        plan = self.cases["flyback"][0]
        open_start = self.op("flyback", B_start_mT=None)
        self.assertIsNone(open_start["B_ok"])
        summary = vis.summarize_op(open_start, plan, pm.winding_colors(plan))
        self.assertIsNone(summary["tiles"][0]["badge"])
        self.assertEqual(summary["badge"], ("FLUX PEAK NOT CHECKED", "warn"))

    def test_every_chart_draws_for_the_run_guide_examples(self):
        for name, (plan, stack, gap, *_rest) in self.cases.items():
            with self.subTest(design=name):
                colors = pm.winding_colors(plan)
                drawn(vis.figure_op(Figure(figsize=(10.9, 4)), self.op(name), plan, colors))
                r_turn, fields = pm.turn_dcr_fdm(self.d, stack.cu_weight, 25., return_fields=True)
                dcr = pm.winding_dcr(self.d, plan, stack, 25., R_turn=r_turn)
                analytic = pm.turn_dcr_analytic(self.d, stack.cu_weight, 25.)
                drawn(vis.figure_dcr(Figure(figsize=(10.9, 4)), fields, dcr, self.d, plan, colors,
                                     stack.cu_weight, analytic))
                self.assertEqual(vis.summarize_dcr(dcr, plan, colors, analytic)["tiles"][0]["value"],
                                 vis.eng(r_turn, "Ω", 4))
                acr = pm.ac_resistance(self.d, plan, stack, 350e3, 25., core=self.core, R_turn_dc=r_turn)
                freqs = np.logspace(4, 7, 7)
                sweep = {w.name: [pm.ac_resistance(self.d, plan, stack, f, 25., core=self.core,
                                                   R_turn_dc=r_turn)["windings"][w.name]["Fr_eff"]
                                  for f in freqs] for w in plan.windings}
                fig = drawn(vis.figure_acr(Figure(figsize=(10.9, 4)), acr, (freqs, sweep), plan,
                                           stack, colors))
                # one "L<n>" heading per utilized layer in the aligned strip, blanks included
                headings = [t.get_text() for ax in fig.axes for t in ax.texts
                            if t.get_text().startswith("L") and t.get_text()[1:].isdigit()]
                self.assertEqual(len(headings), len(stack.layer_windings))
                for around in (self.core, None):      # with the far layers and the core, and without
                    cap = pm.winding_capacitances(self.d, plan, stack, f_hz=350e3, core=around)
                    cap["has_barrier"] = bool(plan.of_role("secondary"))
                    drawn(vis.figure_cap(Figure(figsize=(10.9, 4)), cap, plan, stack, colors))
                    tiles = vis.summarize_cap(cap, plan, colors)["tiles"]
                    self.assertEqual("Layers to the core" in [t["label"] for t in tiles],
                                     around is not None)
                gaps = np.linspace(0, .5, 6)
                solved = [pm.coupling(self.d, plan, stack, core=self.core, gap_mm=0.,
                                      A_L_nH=pm.resolve_A_L_nH(self.mat, self.core, g)) for g in gaps]
                drawn(vis.figure_coupling(Figure(figsize=(10.9, 4)), solved[0],
                                          (gaps, [c["L_p_H"] * 1e6 for c in solved]), None, gap, colors))

    def test_exploded_assembly_on_both_stages_and_after_rotation(self):
        for name, (plan, stack, *_rest) in self.cases.items():
            for palette in (vis.LIGHT, vis.DARK):
                with self.subTest(design=name, stage=palette["name"]):
                    fig = vis.figure_assembly(Figure(figsize=(9, 6.4)), self.d, plan, stack,
                                              self.core, pm.winding_colors(plan), palette)
                    ax = fig._pm_assembly["axes"]
                    limits = np.array([ax.get_xlim(), ax.get_ylim(), ax.get_zlim()])
                    self.assertTrue(np.isfinite(limits).all())
                    labels = [t.get_text() for t in fig.texts]
                    for layer in range(1, len(stack.layer_windings) + 1):
                        self.assertIn("L%d" % layer, labels)
                    self.assertEqual(labels.count("blank"), stack.layer_windings.count(pm.BLANK_LAYER))
                    drawn(fig)
                    ax.view_init(elev=40, azim=200)       # a mouse drag: leaders re-project
                    fig.canvas.draw()

    def test_potential_view_of_the_dc_resistance_chart(self):
        plan, stack, *_rest = self.cases["forward"]
        colors = pm.winding_colors(plan)
        r_turn, fields = pm.turn_dcr_fdm(self.d, stack.cu_weight, 25., return_fields=True)
        dcr = pm.winding_dcr(self.d, plan, stack, 25., R_turn=r_turn)
        shown = {}
        for view in ("current", "potential"):
            fig = drawn(vis.figure_dcr(Figure(figsize=(10.9, 4)), fields, dcr, self.d, plan,
                                       colors, stack.cu_weight, view=view))
            image = fig.axes[0].images[0]
            shown[view] = (image.get_cmap().name, image.get_clim(), image.get_array())
            # the per-winding resistance split is the same panel in both views
            self.assertEqual(len(fig.axes[2].patches), 2 * len(plan.windings))
        self.assertEqual([shown[v][0] for v in ("current", "potential")], ["pm_flow", "pm_potential"])
        # the potential map is the solved potential at 1 A: 0 at OUT, R_turn at IN
        low, high = shown["potential"][1]
        self.assertEqual(low, 0)
        self.assertAlmostEqual(high, r_turn * 1e6, places=9)
        expected = np.where(fields["mask"], fields["phi"], np.nan) * r_turn * 1e6
        np.testing.assert_allclose(np.ma.filled(shown["potential"][2], np.nan), expected,
                                   equal_nan=True)
        texts = [t.get_text() for t in fig.texts] + [t.get_text() for t in fig.axes[0].texts]
        self.assertIn("One turn drops %.0f µV at 1 A; each white line is 5 %% of it" % (r_turn * 1e6),
                      texts)
        self.assertEqual([t for t in texts if t.endswith(" %")], ["25 %", "50 %", "75 %"])
        self.assertNotEqual(vis.POTENTIAL_CMAP(0.5), vis.FLOW_CMAP(0.5))
        with self.assertRaises(ValueError):
            vis.figure_dcr(Figure(), fields, dcr, self.d, plan, colors, stack.cu_weight, view="x")

    def test_exploded_view_shows_the_primary_side_in_front(self):
        plan, stack, *_rest = self.cases["forward"]
        fig = vis.figure_assembly(Figure(figsize=(9, 6.4)), self.d, plan, stack, self.core,
                                  pm.winding_colors(plan))
        ax = fig._pm_assembly["axes"]
        self.assertEqual((ax.azim, ax.elev), vis.ASSEMBLY_VIEW)
        self.assertEqual(vis.ASSEMBLY_VIEW, (-58.0, 25.0))
        # the camera sits on the primary (270 deg) half of the via ring
        camera = np.array([np.cos(np.radians(ax.azim)), np.sin(np.radians(ax.azim))])
        _, vias, _ = pm.assemble_stack3d(self.d, plan, stack)
        side = {v.winding: camera @ [np.cos(np.radians(v.angle_deg)), np.sin(np.radians(v.angle_deg))]
                for v in vias}
        self.assertGreater(side["P1"], 0)
        self.assertLess(side["S1"], 0)
        # the core halves are the real outline: each leg tip stops at half the leg opening
        self.assertAlmostEqual(fig._pm_assembly["leg_tip_x"], self.core.c_nom / 2, places=9)
        drawn(fig)

    def test_toolkit_3d_view_draws_on_the_installed_matplotlib(self):
        # matplotlib 3.11 raised "Axis limits cannot be NaN or Inf" here before v7.5.0
        plan, stack, *_rest = self.cases["forward"]
        fig = Figure()
        ax = fig.add_subplot(projection="3d")
        pm.render_stack3d_axes(ax, self.d, plan, stack)
        drawn(fig)
        self.assertTrue(np.isfinite([*ax.get_xlim(), *ax.get_ylim(), *ax.get_zlim()]).all())


class CanvasTests(unittest.TestCase):
    def test_rendered_image_always_covers_the_widget(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}") from exc
        self.addCleanup(root.destroy)
        from planar_magnetics_dialogs import StudioFigureCanvas
        figure = Figure(figsize=(10, 5), dpi=100)
        figure.add_subplot().plot([0, 1], [0, 1])
        canvas = StudioFigureCanvas(figure, master=root)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        # 431, 464 and 829 px are sizes where pixels / dpi * dpi falls just below the integer
        for width, height in ((1092, 431), (1092, 464), (829, 688), (640, 480)):
            with self.subTest(size=(width, height)):
                root.geometry(f"{width}x{height}")
                root.update()
                canvas.draw()
                root.update()
                widget, renderer = canvas.get_tk_widget(), canvas.get_renderer()
                self.assertEqual((int(renderer.width), int(renderer.height)),
                                 (widget.winfo_width(), widget.winfo_height()))


if __name__ == "__main__":
    unittest.main()
