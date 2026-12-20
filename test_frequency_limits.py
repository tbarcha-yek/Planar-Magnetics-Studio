"""Voltage, flux and reference-plane checks in Harmonics & RLC."""
import math
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import patch

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np

from planar_magnetics_frequency import _drive_screen
from planar_magnetics_frequency_report import report_text, tables_for
from planar_magnetics_frequency_ui import FrequencyWindow, NOTES
from planar_magnetics_spectrum_plots import draw_waveform
from test_frequency_study import FLYBACK, TRANSFORMER, study


class DriveScreenTests(unittest.TestCase):
    def test_single_tone_exact_phase_and_common_mode(self):
        core = SimpleNamespace(A_e_mm2=50., A_min_mm2=40.)
        turns = {"P": 5, "S": 2}
        n = np.array([5, 2])
        l = np.outer(n, n)*2e-6
        r = np.diag([.02, .01])
        row = dict(k=1, f_hz=500e3, R_ohm=r, L_field_H=l, rlc=None,
                   currents=dict(P=1j, S=0.), net_At=5j)
        result = _drive_screen([row], turns, core, 350.)
        flux_peak = math.sqrt(2)*2e-6*5
        self.assertAlmostEqual(result["swing_mT"], 2*flux_peak/50e-6*1e3)
        self.assertAlmostEqual(result["half_min_mT"], flux_peak/40e-6*1e3)
        self.assertTrue(result["exceeds"])
        self.assertAlmostEqual(row["port_voltages"]["S"], -2*math.pi*500e3*l[1, 0])
        row.update(currents=dict(P=1., S=-2.5), net_At=0.)
        balanced = _drive_screen([row], turns, core, None)
        self.assertFalse(balanced["exceeds"])
        self.assertEqual(balanced["swing_mT"], 0.)
        self.assertAlmostEqual(balanced["port_ac_V"]["P"], .02)

    def test_phase_reconstruction_with_missing_tone(self):
        # At t=0 and T/2 both odd harmonics hit their extrema together.
        core = SimpleNamespace(A_e_mm2=10., A_min_mm2=None)
        rows = [dict(k=k, f_hz=k*300e3, R_ohm=[[.01]], L_field_H=[[1e-6]],
                     rlc=None, currents=dict(P=1.), net_At=1.) for k in (1, 2, 3)]
        rows[1]["L_field_H"] = None
        s = _drive_screen(rows, {"P": 1}, core, None)
        self.assertAlmostEqual(s["half_min_mT"], 2*math.sqrt(2)*100)
        self.assertEqual(rows[1]["port_voltages"]["P"], 0.)
        rows[2]["net_At"] = -1.
        other = _drive_screen(rows, {"P": 1}, core, None)
        self.assertLess(other["swing_mT"], s["swing_mT"])

    def test_open_secondary_voltage_and_warning_in_text(self):
        s = study(TRANSFORMER)
        v = dict(s.defaults(500, 100), shape="Sine", model="1D foil network",
                 amp_P1="2", amp_S1="0")
        for rlc in (True, False):
            out = s.solve(dict(v, rlc=rlc))
            row = out["loss"]["rows"][0]
            screen = out["screen"]
            self.assertTrue(screen["exceeds"])
            self.assertIn("Saturation warning", report_text(out, "test"))
            self.assertGreater(screen["port_ac_V"]["S1"], 0.)
            if rlc:
                self.assertEqual(row["port_voltages"], row["rlc"]["voltages"])
            else:
                inductance = row["L_field_H"][0][0]
                self.assertAlmostEqual(row["port_voltages"]["P1"].imag,
                                       2*math.pi*500e3*inductance*2)
            self.assertEqual(tables_for(out)["Phasors"][1][0][-2], screen["port_ac_V"]["P1"])
        cold = s.solve(dict(v, t="-10"))
        self.assertIsNone(cold["screen"]["reference_mT"])
        self.assertIn("No material flux reference", report_text(cold, "test"))

    def test_generated_ramp_is_opt_in_and_preview_stays_fast(self):
        s = study(FLYBACK)
        v = dict(s.defaults(350, 25), h="3", model="1D foil network", fringe=True)
        with patch("planar_magnetics_fringe.low_frequency_inductance",
                   return_value=SimpleNamespace(self_H={"P1": 6.e-6})) as get_l:
            self.assertIn("preview only", s.excitation(v)["note"])
            plain = s.solve(dict(v, fringe=False))
            get_l.assert_not_called()
            out = s.solve(v)
            get_l.assert_called_once()
            self.assertIn("100 Hz 2D", report_text(out, "test"))
            self.assertIn("3.2 A", out["source"]["note"])
            self.assertNotEqual(plain["source"]["segments"], out["source"]["segments"])
            volts = tables_for(out)["Port voltages"][1][0]
            self.assertGreater(volts[2], 0.)
            self.assertAlmostEqual(volts[3], math.hypot(volts[1], volts[2]))

    def test_balanced_sine_preview_has_no_noise_scale(self):
        s = study(TRANSFORMER)
        v = dict(s.defaults(500, 100), shape="Sine", amp_P1="1", amp_S1="2.5",
                 phase_P1="0", phase_S1="180")
        fig = Figure(figsize=(6.6, 3.4), dpi=100)
        FigureCanvasAgg(fig)
        draw_waveform(fig, s.excitation(v)["segments"], 500e3, s.turns, {"P1": "red", "S1": "blue"})
        np.testing.assert_array_equal(fig.axes[1].lines[0].get_ydata(), 0.)


class LimitsPanelTests(unittest.TestCase):
    def test_visible_notes_on_the_actual_stage(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        self.addCleanup(root.destroy)
        root.withdraw()
        s = study(FLYBACK)
        v = dict(s.defaults(350, 25), model="1D foil network", h="3")
        w = FrequencyWindow(root, s, "Flyback", v)
        w.geometry("960x610")
        root.update()
        if w._compact and w._view_inputs:
            w._toggle()
        w.result = s.solve(v)
        w.picker.set(NOTES)
        w._display()
        root.update()
        self.assertIs(w.notes.master, w.notes_box)
        self.assertTrue(w.notes.winfo_ismapped())
        self.assertIn("AC swing", w.notes.get("1.0", "end"))
        x, y = w.notes.winfo_rootx()+20, w.notes.winfo_rooty()+20
        self.assertIs(w.winfo_containing(x, y), w.notes)


if __name__ == "__main__":
    unittest.main()
