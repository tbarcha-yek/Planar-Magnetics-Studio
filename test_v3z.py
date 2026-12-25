"""Physics, model selection, non-regression and UI checks for the ER23 comparison."""
import csv
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer_pcb import fixture
import planar_magnetics_v3z as model
import planar_magnetics_v3z_ui as gui


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boards = {k: fixture(k) for k in model.CASES}
        cls.data = {k: model.Comparison.load(v) for k, v in cls.boards.items()}

    def test_selection_checks_more_than_layer_names(self):
        d = self.boards["X02"]
        changes = [replace(d, gap_mm=.02), replace(d, pcb_bottom_clearance_mm=.01),
                   replace(d, mat=dict(d.mat, model_name="3C97_simple")),
                   replace(d, stack=replace(d.stack, dielectric_mm=.15)),
                   replace(d, plan=replace(d.plan, chirality="CCW")),
                   replace(d, d=replace(d.d, via_plating_um=40.)),
                   replace(d, model=replace(d.model, frequency_hz=501000.)),
                   replace(d, model=replace(d.model, temperature_c=99.))]
        for changed in changes:
            with self.assertRaises(model.UnsupportedDesign):
                model.Comparison.load(changed)

    def test_missing_and_modified_files_stop_the_comparison(self):
        with TemporaryDirectory() as root, patch.object(model, "MODELS", Path(root)):
            with self.assertRaises(FileNotFoundError):
                model.Comparison.load(self.boards["X01"])
            (Path(root)/"X01_S0.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "has changed"):
                model.Comparison.load(self.boards["X01"])

    def test_reference_resistances_and_labels(self):
        for case, exp in (("X01", 5.13729359), ("X02", 4.94137325)):
            m = self.data[case]
            self.assertEqual(m.labels[-1], "L08" if case == "X01" else "L11")
            self.assertAlmostEqual(1000*m.trial.terminal[0, 1].real, exp, places=7)

    def test_both_circuits_satisfy_the_six_constraints_and_power(self):
        eye = np.eye(8)
        kcl = np.vstack((eye[:4], eye[4]+eye[6], eye[5]+eye[7]))
        loops = np.vstack((eye[4]-eye[6], eye[5]-eye[7]))
        targets = np.eye(2)[[0, 0, 0, 0, 1, 1]]
        for m in self.data.values():
            np.testing.assert_allclose(kcl @ m.prescribed, targets, atol=1.e-12)
            for net in (m.standard, m.trial):
                c = np.linalg.solve(np.vstack((kcl, loops @ net.branch)), np.vstack((targets, np.zeros((2, 2)))))
                np.testing.assert_allclose(c, net.natural, atol=3.e-11)
                self.assertGreater(np.linalg.eigvalsh(net.terminal.real).min(), 0.)
                for imposed in (None, m.prescribed):
                    for drive in (*model.DRIVES.values(), (1.7-.3j, -.2+2.1j), (0., 0.)):
                        u = np.array(drive)
                        i, p, cross, error = net.at(u, imposed)
                        self.assertLess(error, 5.e-8)
                        self.assertGreaterEqual(min(p), -1.e-12)
                        np.testing.assert_allclose(p, [500*np.vdot(i, g @ i).real for g in net.heat], atol=1.e-10)
                        if imposed is None:
                            self.assertAlmostEqual(p.sum(), 500*np.vdot(u, net.terminal @ u).real, places=8)
                            self.assertAlmostEqual(cross.sum(), 1.e3*net.terminal[0, 1].real, places=8)

    def test_fixed_and_natural_are_distinct_and_ports_are_invariant(self):
        for m in self.data.values():
            free, held = [m.compare((1, -2), mode) for mode in model.MODES]
            self.assertEqual(free[:9], held[:9])
            self.assertTrue(any(a != b for s, k, _, a, b, *_ in free if s == "Branches"))
            self.assertTrue(all(a == b for s, k, _, a, b, *_ in held if s == "Branches"))
            self.assertNotEqual(free[9:], held[9:])

    def test_held_opposing_heat_and_split(self):
        rows = self.data["X01"].compare((1, -2), model.HELD)
        d = {key: (a, b) for s, key, _, a, b, *_ in rows if s == "Loss"}
        np.testing.assert_allclose(d["Wall"], [32.04007902, 31.17633951], atol=1.e-6)
        np.testing.assert_allclose(d["PCB"], np.add(d["P PCB"], d["S PCB"]))
        np.testing.assert_allclose(d["Wall"], np.add(d["PCB"], d["leads"]))

    def test_phase_rotation_power_scaling_zero_and_quadrature(self):
        for m in self.data.values():
            for mode in model.MODES:
                u = np.array([1., 2j])
                def rows(peak, group):
                    return np.array([(x[3], x[4]) for x in m.compare(peak, mode) if x[0] == group])
                q = rows(u, "Loss")
                np.testing.assert_allclose(rows(-2j*u, "Loss"), 4*q, atol=1.e-10)
                np.testing.assert_allclose(rows((1., -2j), "Loss")-q, 4*rows(u, "Im G12"), atol=1.e-10)
                for section, _, _, a, b, _, pct in m.compare((0, 0), mode):
                    if section in {"Loss", "Branches"}:
                        self.assertEqual((a, b, pct), (0., 0., None))

    def test_invalid_input_and_nonpassive_model(self):
        m = self.data["X01"]
        for drive in ([2], [float("nan"), 1], [2j, np.inf]):
            with self.assertRaises(ValueError):
                m.compare(drive)
        with self.assertRaises(ValueError):
            m.compare([1, 2], "interpolate")
        z, g, t, n = model._operators(model._read("X01.json"))
        g[0, 0, 0] = -1.
        with self.assertRaisesRegex(ValueError, "spectrum"):
            model.Network.reduce("broken", z, g, t, n)

    def test_presets_and_input(self):
        for name in model.DRIVES:
            self.assertEqual(gui.drive_name(gui.drive(*gui.example(name))), name)
        for v in (("1", "", "0"), ("-1", "2", "180"), ("1", "2", "inf")):
            with self.assertRaises(ValueError):
                gui.drive(*v)
        self.assertEqual(gui.drive_name(gui.drive(1, 3, -90)), "Custom")

    def test_csv_contains_splits_units_and_peak_phasors(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"rows.csv"
            model.export_csv(path, self.data["X02"], [("Q", (1, 2j), mode) for mode in model.MODES])
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual({r["heating_split"] for r in rows}, set(model.MODES))
            self.assertEqual({float(r["S_im_peak_A"]) for r in rows}, {2.})
            self.assertEqual(len([r for r in rows if r["quantity"] == "L11" and r["unit"] == "mW"]), 2)
            self.assertEqual(len([r for r in rows if r["quantity"] == "L11" and r["unit"] == "µH"]), 2)

    def test_desktop(self):
        try:
            parent = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(parent.destroy)
        d = self.boards["X02"]
        win = gui.V3zWindow(parent, dict(d=d.d, stack=d.stack, plan=d.plan, core=d.core, mat=d.mat),
                            "ER23", 500., 100.)
        parent.update_idletasks()
        self.assertEqual(len(win.trees["Loss"].get_children()), 20)
        win.mode.set(model.HELD)
        win.preset("Q")
        self.assertEqual(win.scenario[0], "Q")
        win.entries[1].set("")
        self.assertTrue(win.export.instate(["disabled"]))
        self.assertFalse(win.trees["Loss"].get_children())


if __name__ == "__main__":
    unittest.main()
