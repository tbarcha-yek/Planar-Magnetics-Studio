"""Exercise the short-circuit window's worker, chart, and copied engineering tables."""
import unittest
from threading import Event
from types import SimpleNamespace

import numpy as np
from matplotlib.figure import Figure

import benchmark_winding_field as bench
import planar_magnetics_dialogs as dialogs
import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm
import planar_magnetics_visuals as visuals


class ShortFixtureViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        design = bench.load_design(bench.TRANSFORMER)
        cls.plan, cls.stack = design.plan, design.stack
        # Exercise the same worker as the Tk window while selecting a drive
        # unrelated to the short, which is always normalized to 1 A RMS.
        app = SimpleNamespace(coil_state=(design.core, None, design.geometry, None),
                              winding_plan=cls.plan, stackup=cls.stack, default_f_khz=500,
                              default_temp_C=100, gap_mm=design.gap_mm, t_adh_um=design.adhesive_um,
                              pcb_c_bot_mm=None, _current_mat=lambda: design.material,
                              _analysis_window=lambda *args, **kwargs: kwargs["background"])
        worker = studio.CoilApp.show_acr(app)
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


if __name__ == "__main__":
    unittest.main()
