"""Port, numerical audit, lifecycle and export contracts without an Elmer install."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import sys
import unittest
from unittest.mock import patch

import numpy as np

import planar_magnetics_elmer as fem
from benchmark_elmer import fixture
from planar_magnetics_elmer_deck import make_grid
from planar_magnetics_elmer_reference import layers
from planar_magnetics_elmer_report import export, mesh_rows, tables
from planar_magnetics_elmer_ui import _phasors


def synthetic():
    m = fixture("X02")
    mesh = fem.Mesh(2, 32)
    g = make_grid(m, mesh)
    s = layers(m)
    fields = np.zeros((len(m.names), *g.ids.shape), complex)
    f = fem.Fields(fields, fields, fields, s.grams, s.currents,
                   s.impedance.imag.diagonal() / (2*np.pi*m.frequency_hz))
    lvl = fem.Level(mesh, g.ids.size, s, fem._audit(m, s, f), 1.)
    return fem.Study(m, (lvl,), g, f, {"1D layers": s, "Studio 2D": s}, "", "", 1.)


class RingContracts(unittest.TestCase):
    def test_terminal_reduction_preserves_parallel_turn_voltage(self):
        m = fixture("X01")
        i = np.array([[1, 0]]*4 + [[4j, .2], [-1j, .7], [-4j, .8], [1j, .3]])
        v = np.array([[1, 2j]]*4 + [[4j, 2], [4j, 3]]*2)
        np.testing.assert_allclose(fem._terminals(m, i, v), [[4, 8j], [8j, 5]])
        with self.assertRaisesRegex(ValueError, "sum"):
            fem._terminals(m, i*2, v)
        v[-1, 1] += .001
        with self.assertRaisesRegex(ValueError, "Unequal"):
            fem._terminals(m, i, v)

    def test_cross_term_sign_peak_power_and_zero(self):
        gram = np.array([[[1, 1j], [-1j, 1]], [[1, -1j], [1j, 1]]])
        solution = fem.Solution(2*np.eye(2), np.eye(2), gram)
        np.testing.assert_allclose(solution.heat_mw([1, 1j]), [0, 2000])
        np.testing.assert_allclose(solution.heat_mw([1, -1j]), [2000, 0])
        np.testing.assert_allclose(solution.heat_mw([0, 0]), [0, 0])
        for bad in ([np.inf, 0], [0, np.nan], [2]):
            with self.assertRaises(ValueError):
                solution.heat_mw(bad)

    def test_phase_inputs(self):
        np.testing.assert_allclose(_phasors([[1, 0], [2, 180], [3, -90]]), [1, -2, -3j], atol=1e-14)
        for bad in ([[1, ""]], [[-2, 0]], [[1, np.inf]], [[np.nan, 1]]):
            with self.assertRaises(ValueError):
                _phasors(bad)

    def test_mesh_sequence_and_refinement_report(self):
        seq = fem.mesh_sequence(fem.Mesh(2, 80), 3)
        self.assertEqual([(x.through, x.radial) for x in seq], [(2, 80), (3, 112), (4, 160)])
        with self.assertRaises(ValueError):
            fem.mesh_sequence(seq[0], 5)
        st = synthetic()
        drive = [1, -2]
        self.assertEqual(mesh_rows(st, drive)[0][-1], "Single mesh")
        # Transfer heat between parallel foils while keeping total dissipation identical.
        g = st.final.grams.copy()
        g[[4, 6]] = g[[6, 4]]
        changed = replace(st.final, grams=g)
        history = (*st.levels, replace(st.levels[-1], solution=changed))
        np.testing.assert_allclose(changed.heat_mw(drive).sum(), st.final.heat_mw(drive).sum())
        self.assertEqual(mesh_rows(replace(st, levels=history), drive)[-1][-1], "Review")
        self.assertEqual(mesh_rows(replace(st, levels=st.levels*2), drive)[-1][-1], "Within target")

    def test_detect_power_energy_and_charge_errors(self):
        st = synthetic()
        for key, bad in (("power", replace(st.final, grams=st.final.grams*1.1)),
                         ("reciprocity", replace(st.final, impedance=st.final.impedance+
                                                 np.array([[0, .05], [0, 0]])))):
            with self.assertRaisesRegex(ValueError, key):
                fem._audit(st.model, bad, st.fields)
        for key, bad in (("energy", replace(st.fields, energy_h=st.fields.energy_h*1.1)),
                         ("current", replace(st.fields, reconstructed=st.fields.reconstructed+.1))):
            with self.assertRaisesRegex(ValueError, key):
                fem._audit(st.model, st.final, bad)

    def test_export_order_and_zero_drive(self):
        st = synthetic()
        data = export(st, [1., 2j])
        for name in ("S1,0.0,2.0", "L11", "Copper (mW)", "R  P1", "L  S1", "Single mesh",
                     "Elmer foil loss form", "Relative permeability"):
            self.assertIn(name, data)
        self.assertNotIn("L05", data)
        for tab, cols, rows in tables(st, [0, 0]):
            self.assertTrue(all(len(row) == len(cols) for row in rows))
            if tab == "Losses":
                self.assertIsNone(rows[0][-1])

    def test_missing_solver_and_preflight_cancel(self):
        with patch.object(fem.shutil, "which", return_value=None):
            with self.assertRaisesRegex(FileNotFoundError, "ElmerSolver"):
                fem.find_solver("missing_elmer")
        stop = Event()
        stop.set()
        with self.assertRaises(fem.Cancelled):
            fem.solve(fixture("X01"), cancel=stop)
        with patch.object(fem.subprocess, "Popen") as launch:
            with self.assertRaises(ValueError):
                fem.solve(fixture("X01"), fem.Mesh(32, 1024), executable=sys.executable)
            launch.assert_not_called()

    def test_external_solver_timeout_and_incomplete_run(self):
        with TemporaryDirectory(prefix="Studio test ") as tmp:
            d = Path(tmp)
            deck = d / "case.sif"
            deck.write_text("print('incomplete')", encoding="ascii")
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                fem._run(sys.executable, d, None, 30)
            deck.write_text("import time\ntime.sleep(15)", encoding="ascii")
            with self.assertRaises(TimeoutError):
                fem._run(sys.executable, d, None, .1)
            stop = Event()
            with patch.object(fem.time, "sleep", side_effect=lambda _: stop.set()):
                with self.assertRaises(fem.Cancelled):
                    fem._run(sys.executable, d, stop, 30)


if __name__ == "__main__":
    unittest.main()
