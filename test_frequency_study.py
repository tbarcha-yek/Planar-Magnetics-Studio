"""Tests of the Studio integration, using a real gapped flyback design."""
from pathlib import Path
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import numpy as np

from benchmark_winding_field import load_design, TRANSFORMER
from planar_magnetics_frequency import FrequencyStudy, REBUILD, SWEEP
from planar_magnetics_frequency_report import report_text, tables_for
from planar_magnetics_frequency_ui import FrequencyWindow
import planar_magnetics_studio as studio

EXAMPLES = Path(__file__).resolve().parent / "examples"
FLYBACK = EXAMPLES / "02_flyback_gapped.json"
FILE = EXAMPLES / "05_flyback_currents.csv"


def study(path):
    des = load_design(path)
    return FrequencyStudy(des.geometry, des.plan, des.stack, des.core, des.material,
                          gap_mm=des.gap_mm, t_adh_um=des.adhesive_um)


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = study(FLYBACK)

    def setUp(self):
        self.v = self.study.defaults(350, 25)
        self.v.update(model="1D foil network", h="5")

    def test_scoped_cache_and_per_tone_conservation(self):
        v = self.v
        self.study.matrix.cache_clear()
        self.assertEqual(v["shape"], "Flyback")
        self.assertFalse(self.study.excitation(v)["warnings"])
        points = []
        result = self.study.solve(v, progress=lambda *row: points.append(row))
        self.assertEqual([p[2] for p in points], list(350000*np.arange(1, 6)))
        self.assertEqual(self.study.matrix.cache_info().misses, 5)
        loss = result["loss"]
        for row in loss["rows"]:
            self.assertAlmostEqual(row["P_W"]+row["P_dielectric_W"], row["rlc"]["P_input_W"], 10)
        no_c = self.study.solve(dict(v, rlc=False))["loss"]
        self.assertAlmostEqual(no_c["P_ac_W"], sum(r["P_field_W"] for r in loss["rows"]))
        self.assertEqual(no_c["P_dc_W"], loss["P_dc_W"])
        self.assertEqual(self.study.matrix.cache_info().hits, 5)
        self.study.solve(dict(v, t="100"))
        self.assertEqual(self.study.matrix.cache_info().misses, 10)
        self.assertIn("Foil sections", report_text(result, "Flyback"))
        self.assertEqual(len(tables_for(result)["Foil sections"][1]), 6*4*5)

    def test_import_and_shunt_on_an_open_winding(self):
        v = dict(self.v, shape="Current file", file=FILE)
        result = self.study.solve(v)
        self.assertAlmostEqual(result["loss"]["windings"]["P1"]["I_rms_A"], 1.2573)
        self.assertGreater(result["loss"]["windings"]["S1"]["I_tail_rms"], 0)
        self.assertIn(FILE.name, report_text(result, "Test"))
        v.update(shape="Sine", amp_S1="0", shunt_S1="100", phase_P1="90")
        row = self.study.solve(v)["loss"]["rows"][0]
        self.assertAlmostEqual(row["currents"]["P1"].real, 0.)
        self.assertEqual(row["currents"]["S1"], 0.)
        self.assertGreater(abs(row["coil_currents"]["S1"]), 0.)
        self.assertGreater(row["windings"]["S1"], 0.)

    def test_frozen_and_recomputed_sweeps_load_and_q3d(self):
        s = study(TRANSFORMER)
        fn = TRANSFORMER.parent / "PM_FWX_01_q3d_layers_expected_layer_matrix.txt"
        v = s.defaults(500, 100)
        v.update(mode=SWEEP, model="1D foil network", low="125", high="2000", count="5",
                 shunt_S1="22", load_S1="12", capfile=fn)
        quick = s.solve(v)
        full = s.solve(dict(v, sweep=REBUILD))
        self.assertEqual(len(tables_for(full)["Impedance"][1]), 5)
        self.assertIn("expectation", quick["caps"]["source"])
        self.assertAlmostEqual(quick["sweep"]["Z_ohm"][2], full["sweep"]["Z_ohm"][2])
        self.assertNotAlmostEqual(quick["sweep"]["Z_ohm"][0], full["sweep"]["Z_ohm"][0])
        self.assertIn("load 12", report_text(full, "Sweep"))

    def test_cancel_and_bad_entries(self):
        event = threading.Event()
        result = self.study.solve(self.v, stopped=event, progress=lambda *args: event.set())
        self.assertIsNone(result)
        for changes in [dict(f="nan"), dict(h="1.4"), dict(h="0"), dict(shunt_S1="-1"),
                        dict(mode=SWEEP, low="33", high="33"), dict(mode=SWEEP, load_S1="0"),
                        dict(shape="Current file", file=FILE, f="340")]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.study.solve(dict(self.v, **changes))


class FrequencyWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.app = studio.CoilApp()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Desktop display unavailable: {exc}") from exc
        cls.addClassCleanup(cls.app.destroy)
        with patch.object(studio.filedialog, "askopenfilename", return_value=str(FLYBACK)), \
                patch.object(studio.messagebox, "showinfo"):
            for step in (cls.app.load_settings_file, cls.app.on_continue,
                         cls.app.on_continue2, cls.app.on_continue3):
                step()
                cls.app.update()

    def wait(self, win):
        deadline = time.monotonic()+40
        while win.future and time.monotonic() < deadline:
            self.app.update()
            time.sleep(.015)
        self.assertIsNone(win.future)
        self.app.update()

    def test_file_sweep_compact_and_stale(self):
        w = self.app.show_frequency()
        self.addCleanup(w.destroy)
        self.app.update()
        self.assertEqual(w.entries["model"].get(), "Coupled foil")
        self.assertTrue(w.left.winfo_ismapped())
        if w._compact:
            w.toggle.invoke()
            self.app.update()
        self.assertTrue(w.chart.winfo_ismapped())
        if w._compact:
            w.toggle.invoke()
            self.app.update()
            self.assertTrue(w.left.winfo_ismapped())
        w.entries["model"].set("1D foil network")
        w.entries["shape"].set("Current file")
        with patch("tkinter.filedialog.askopenfilename", return_value=str(FILE)):
            w.browse("file")
        w.compute()
        self.wait(w)
        self.assertIsNotNone(w.result, w.banner.cget("text"))
        for view in w.picker["values"]:
            w.picker.set(view)
            w.picker.event_generate("<<ComboboxSelected>>")
            self.app.update()
        w.copy_button.invoke()
        self.assertEqual(w.clipboard_get(), w.report_text)
        self.assertIn("Power balance", w.report_text)
        w.geometry("520x440")
        self.app.update()
        self.assertTrue(w._compact)
        w.entries["mode"].set(SWEEP)
        w._form()
        self.assertIsNone(w.result)
        self.assertIn("disabled", w.copy_button.state())
        w.compute()
        self.wait(w)
        self.assertTrue(w.chart.winfo_ismapped())
        self.assertIn("Impedance peaks", w.report_text)
        w.toggle.invoke()
        self.app.update()
        self.assertTrue(w.left.winfo_ismapped())
        w.entries["low"].set("-5")
        w.compute()
        self.wait(w)
        self.assertIsNone(w.result)
        self.assertIn("positive", w.banner.cget("text"))

    def test_operating_inputs_and_stop(self):
        op = self.app.show_op()
        self.addCleanup(op.destroy)
        self.app.update()
        for k, value in {"v": "24", "on": "0.8", "P1": "1.2573", "S1": "2.5146",
                         "shape": "flyback", "factor": "1.6"}.items():
            op.entries[k].set(value)
        op.harmonics_button.invoke()
        self.app.update()
        w = next(child for child in op.winfo_children() if isinstance(child, FrequencyWindow))
        inputs = w.values()
        self.assertEqual(inputs["shape"], "Flyback")
        self.assertEqual(inputs["amp_S1"], "2.5146")
        self.assertNotIn("factor", inputs)
        self.assertEqual(inputs["on"], "0.8")
        with patch.object(w.study, "solve", side_effect=lambda v, stopped, **kw: stopped.wait(2)):
            w.compute()
            w.stop.invoke()
            self.wait(w)
        self.assertIsNone(w.result)
        self.assertIn("Stopped", w.status.cget("text"))


if __name__ == "__main__":
    unittest.main()
