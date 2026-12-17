"""Exercise the short-circuit window's worker, chart, and copied engineering tables."""
import importlib.util
import unittest
from dataclasses import replace
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from matplotlib.figure import Figure

import benchmark_winding_field as bench
from planar_magnetics_comparison import compare
import planar_magnetics_dialogs as dialogs
import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as visuals
from planar_magnetics_frequency import FrequencyStudy


class ShortFixtureViewTests(unittest.TestCase):
    @staticmethod
    def app_for(design):
        return SimpleNamespace(
            coil_state=(design.core, None, design.geometry, None),
            winding_plan=design.plan, stackup=design.stack, default_f_khz=500,
            default_temp_C=100, gap_mm=design.gap_mm, t_adh_um=design.adhesive_um,
            pcb_c_bot_mm=None, _current_mat=lambda: design.material,
            _analysis_window=lambda *args, **kwargs: (args[2], kwargs["background"]))

    @classmethod
    def setUpClass(cls):
        design = bench.load_design(bench.TRANSFORMER)
        cls.plan, cls.stack = design.plan, design.stack
        # Exercise the same worker as the Tk window while selecting a drive
        # unrelated to the short, which is always normalized to 1 A RMS.
        cls.app = cls.app_for(design)
        _, worker = studio.CoilApp.show_acr(cls.app)
        cls.result = worker({"solver": "1D foil network + sweep", "ports": "S1 → P1",
                             "f": 500, "t": 100, "I P1": 0, "I S1": 3})(Event())

    def test_report_preserves_reference_planes_normalization_and_region_totals(self):
        r = self.result
        self.assertEqual(r["drive"]["currents"]["S1"], 3)
        fixture = r["fixture_short"]
        self.assertEqual(fixture["short"]["currents"]["S1"], 1)
        metrics, tables = dialogs._report_data("acr", r)
        by_title = {title: (columns, rows) for title, columns, rows in tables}
        self.assertIn("Device L (nH)", by_title["S1 input, P1 shorted, other windings open"][0])
        columns, rows = by_title["Top-fed PCB and closure copper loss at 500 kHz, 1 A RMS on S1 (mW)"]
        self.assertEqual(columns[1:], ("Foils", "Link vias", "Feed vias", "Closure arc", "Upper pins", "Total"))
        for name, *items in rows:
            mw = [float(x) for x in items]
            self.assertAlmostEqual(sum(mw[:-1]), mw[-1], delta=4e-5)
            self.assertAlmostEqual(mw[-1] * .001, fixture["loss"]["windings"][name]["P_total_W"], delta=1e-8)
        self.assertAlmostEqual(sum(float(row[-1]) for row in rows) * .001, fixture["short"]["R_ohm"], delta=2e-8)
        _, foils = by_title["Individual foils with the short applied at the fixture terminals"]
        self.assertEqual(len(foils), sum(item != pm.BLANK_LAYER for item in self.stack.layer_windings))
        for row, simulated in zip(foils, r["fixture_profile"]["foils"]):
            self.assertAlmostEqual(float(row[3]), abs(simulated["I_A"]), places=5)
            self.assertAlmostEqual(float(row[-1]) * .001, simulated["P_W"], places=9)

    def test_chart_compares_both_resistances_and_only_the_device_inductance(self):
        r = self.result
        fig = Figure()
        colors = pm.winding_colors(self.plan)
        visuals.figure_acr(fig, r, None, self.plan, self.stack, colors, view="short")
        resistance, inductance = fig.axes
        self.assertEqual([line.get_label() for line in resistance.lines[:2]], ["Device", "PCB + closure"])
        np.testing.assert_allclose(resistance.lines[1].get_ydata(), np.array(r["fixture_R_sweep"]) * 1e3)
        np.testing.assert_allclose(inductance.lines[0].get_ydata(), [s["L_H"] * 1e9 for _, s in r["short_sweep"]])
        self.assertEqual(len(inductance.lines), 2)   # device curve and design-frequency marker
        single = dict(r, short_sweep=None)
        visuals.figure_acr(fig, single, None, self.plan, self.stack, colors, view="short")
        headings = {art.get_text() for art in fig.axes[0].texts}
        self.assertTrue({"Foils", "Link vias", "Feed vias", "Closure", "Total"}.issubset(headings))

    @patch.object(pm, "ac_resistance_matrix", side_effect=RuntimeError("stop"))
    def test_plated_choice_routes_both_windows_and_requires_drilled_vias(self, matrix):
        design = bench.load_design(bench.TRANSFORMER)
        label = "Coupled foil + plated vias"

        def controls(d):
            fields, worker = studio.CoilApp.show_acr(self.app_for(d))
            study = FrequencyStudy(d.geometry, d.plan, d.stack, d.core, d.material)
            return fields[0], worker, study

        selector, worker, study = controls(design)
        self.assertEqual(selector[2], "Coupled foil")
        self.assertIn(label, selector[3])
        self.assertNotIn(label + " + sweep", selector[3])
        self.assertIn(label, study.models)
        # Inspect the worker requests before the expensive field calculation.
        with self.assertRaisesRegex(RuntimeError, "stop"):
            worker({"solver": label, "f": 500, "t": 100, "I P1": 1, "I S1": 0})(Event())
        self.assertEqual(matrix.call_args.kwargs["solver"], "plated")
        self.assertTrue(matrix.call_args.kwargs["include_top_feed"])
        with self.assertRaisesRegex(RuntimeError, "stop"):
            study.solve(dict(study.defaults(500, 100), model=label, shape="Sine", rlc=False))
        self.assertEqual(matrix.call_count, 2)
        self.assertEqual(matrix.call_args.kwargs["solver"], "plated")
        self.assertFalse(matrix.call_args.kwargs.get("include_top_feed", False))

        solid = replace(design, geometry=replace(design.geometry, via_drill_mm=None))
        selector, _, study = controls(solid)
        self.assertNotIn(label, selector[3])
        self.assertNotIn(label, study.models)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Coupled foil requires SciPy")
    def test_coupled_foil_model_reports_both_port_references_and_draws_all_views(self):
        fields, worker = studio.CoilApp.show_acr(self.app)
        self.assertIn("Coupled foil", fields[0][3])
        self.assertNotIn("Coupled foil + sweep", fields[0][3])
        report = worker({"solver": "Coupled foil", "ports": "P1 → S1", "f": 500, "t": 100,
                         "I P1": 1, "I S1": 0})(Event())
        matrix = report["matrix"]
        self.assertEqual(matrix["solver"], "coupled")
        self.assertEqual(fields[0][2], "Coupled foil")
        self.assertEqual(set(report["terminals"]), {"device", "pcb", "jumper", "boundary"})
        ref = report["maxwell"]["boundary"]
        case = compare(report["terminals"]["boundary"], "boundary", ref["drives"][-1][0], ref)
        # Check the UI against both the 7.27 transverse model and the matrix power.
        self.assertAlmostEqual(case["total"].studio, 22.312695, delta=.0001)
        drive = np.array([1., -2.5])/np.sqrt(2)
        r = np.asarray(report["terminals"]["boundary"]["R_ohm"])
        self.assertAlmostEqual(case["total"].studio, 1e3*drive @ r @ drive, places=10)
        self.assertAlmostEqual(case["total"].maxwell, 23.418779)
        self.assertTrue(all(v.passed for key in ("R", "L") for row in case[key] for v in row))
        self.assertEqual([v.passed for v in case["loss"]], [True, False])
        metrics, tables = dialogs._report_data("acr", report)
        self.assertEqual(dict(metrics)["Winding-loss model"], "Coupled foil")
        rows = {title: data for title, _, data in tables}
        self.assertIn("Axisymmetric", dict(rows["Drive and model"])["Spacer energy"])
        facts = dict(rows["Drive and model"])
        self.assertIn("3D core", facts["Magnetic return"])
        self.assertIn("Mesh sensitive", facts["Foil Jz resolution"])
        self.assertIn("Included", facts["Foil Jz accounting"])
        self.assertIn("Through-thickness foil current", report["report"])
        self.assertGreater(report["drive"]["P_z_W"], 0.)
        self.assertAlmostEqual(float(facts["Foil Jz loss (µW)"])/(report["drive"]["P_z_W"]*1e6),
                               1., delta=5.e-6)
        for name in matrix["names"]:
            expected = report["windings"][name]["P_z_W"]*1e6
            self.assertAlmostEqual(float(facts[f"{name} foil Jz loss (µW)"])/expected,
                                   1., delta=5.e-6)
        self.assertTrue(any(title.startswith("Foil-region loss") for title in rows))
        layers = rows["Foil Jz loss by layer, " + report["drive"]["label"]]
        self.assertEqual(len(layers), len(matrix["active_layer_indices"]))
        self.assertAlmostEqual(sum(float(row[3]) for row in layers),
                               1.e6*report["drive"]["P_z_W"], delta=len(layers)*5.1e-7)
        for row in layers:
            self.assertLessEqual(float(row[3]), float(row[2]))
        pcb = matrix["maxwell_top_board"]
        for title, source, scale, tolerance in (
            ("Copper resistance matrix (mΩ)", matrix["R_ohm"], 1e3, 5.1e-7),
            ("Device inductance matrix (µH)", matrix["L_field_H"], 1e6, 5.1e-10),
            ("Top-fed PCB resistance matrix, excluding fixture (mΩ)", pcb["R_ohm"], 1e3, 5.1e-7),
            ("Top-fed PCB inductance matrix, excluding fixture (µH)", pcb["L_field_H"], 1e6, 5.1e-10),
        ):
            printed = np.asarray([row[1:] for row in rows[title]], float)
            np.testing.assert_allclose(printed, np.asarray(source) * scale, atol=tolerance, rtol=0)

        colors = pm.winding_colors(self.plan)
        summary = visuals.summarize_acr(report, self.plan, colors, self.stack.cu_weight)
        for view in ("losses", "matrix", "stack", "regions", "short"):
            self.assertIn(view, summary["views"])
            visuals.figure_acr(Figure(figsize=(11, 6)), report, None, self.plan, self.stack, colors, view=view)

    def test_coupled_foil_report_distinguishes_air_and_asymmetric_returns(self):
        for mu_r, expected in ((1., "Air core"), (1600., "Axisymmetric fallback")):
            with self.subTest(mu_r=mu_r):
                text = dialogs._coupled_core_description({"mu_r": mu_r, "core_3d": False})
                self.assertIn(expected, text)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Coupled foil requires SciPy")
    def test_coupled_foil_3d_return_report_for_gapped_inductor(self):
        app = self.app_for(bench.load_design(bench.INDUCTOR))
        _, worker = studio.CoilApp.show_acr(app)
        report = worker({"solver": "Coupled foil", "f": 500, "t": 100, "I P1": 1})(Event())
        rows = {title: data for title, _, data in dialogs._report_data("acr", report)[1]}
        model = dict(rows["Drive and model"])
        self.assertIn("3D core", model["Magnetic return"])
        self.assertNotIn(model["Model, gap fringing"], ("ungapped", "omitted", "air core"))
        self.assertEqual(float(model["Post separation (µm)"]), 300.)
        self.assertEqual(float(model["Return leg separation (µm)"]), 0.)
        self.assertIn("Device inductance matrix (µH)", rows)
        # A single port can have a different terminal feed, but no shorted partner.
        self.assertIn("Top-fed PCB inductance matrix, excluding fixture (µH)", rows)
        self.assertNotIn("short", report)
        self.assertEqual(report["maxwell"], {})
        self.assertIs(report["terminals"]["pcb"], report["matrix"]["maxwell_top_board"])


if __name__ == "__main__":
    unittest.main()
