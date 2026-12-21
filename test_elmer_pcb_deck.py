"""Native PCB circuit and measurement tests. No Elmer installation required."""
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

from benchmark_elmer import fixture
from planar_magnetics_elmer3d import _drives
from planar_magnetics_elmer_pcb import Solid
from planar_magnetics_elmer_pcb_deck import read_results, write_deck


class PCBDeckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        model = fixture("X02")
        self.design = SimpleNamespace(model=model)
        # Interleave winding owners in the list of copper volumes.
        regions = [Solid(label, port, "foil", 0., .07, None)
                   for label, port in zip(model.labels, model.ports)]
        for kind in ("via", "lead_in", "lead_out"):
            for j, name in enumerate(model.names):
                regions.append(Solid(name+kind, j, kind, 0., 1., None))
        self.grid = SimpleNamespace(regions=tuple(regions))

    def test_full_winding_components_and_massive_copper(self):
        write_deck(self.folder, self.design, self.grid, _drives(2))
        text = (self.folder/"case.sif").read_text(encoding="ascii")
        self.assertEqual(re.findall(r"Master Bodies\((\d+)\) = Integer (.*)", text), [
            ("7", "1 2 3 4 9 11 13"), ("7", "5 6 7 8 10 12 14")])
        self.assertEqual(text.count("Coil Type = String massive"), 2)
        self.assertEqual(text.count("Circuit Equation Voltage Factor = Real 1.0"), 2)
        self.assertEqual(text.count("Body Force = 1"), 14)
        self.assertEqual(text.count("Material = 1\n"), 14)
        self.assertIn("Body 15\n  Target Bodies(1) = 15\n  Equation = 1\n  Material = 2", text)
        self.assertIn("Body 16\n  Target Bodies(1) = 16\n  Equation = 1\n  Material = 3", text)
        self.assertIn("WPotentialSolver", text)
        self.assertIn("W = Real 1.0", text)
        self.assertIn("W = Real 0.0", text)
        self.assertIn("Steady State Max Iterations = 4", text)
        self.assertIn("amp2 Im = Variable Time\n    Real\n    1 0\n    2 0\n    3 2\n    4 0", text)
        # Only the two complete ports have constraints, so currents may
        # redistribute through parallel foils, independent leads and vias.
        self.assertEqual(re.findall(r"C\.1\.B\((\d+),(\d+)\) = (-?\d+)", text),
                         [("0", "0", "1"), ("1", "1", "1")])
        self.assertEqual(text.count("C.1.source."), 2)
        self.assertNotIn("Number of Turns", text)

    def test_refuse_missing_terminal_invalid_owner_and_nonfinite_sources(self):
        regions = self.grid.regions
        for bad in (regions[:-1], regions+regions[-1:],
                    regions+(Solid("bad", -1, "via", 0., 1., None),)):
            with self.assertRaises(ValueError):
                write_deck(self.folder, self.design, SimpleNamespace(regions=bad), _drives(2))
        for bad in ([[1]], [[1], [np.nan]], [1, -2]):
            with self.assertRaises(ValueError):
                write_deck(self.folder, self.design, self.grid, bad)

    def _outputs(self):
        # One full-board step. Total input is 35 mW and 0.04 var.
        names = ["time", "joule loss", "magnetic field energy"]
        names += [f"{key}_component({j}) {part}"
                  for key in "iv" for j in (1, 2) for part in ("re", "im")]
        data = [1, .035, .04/(2*np.pi*self.design.model.frequency_hz), 1, 0, 0, 2,
                .01, .02, -.03, .03]
        header = "".join(f"{j}: res: {key}\n" for j, key in enumerate(names, 1))
        (self.folder/"scalars.dat.names").write_text(header, encoding="ascii")
        np.savetxt(self.folder/"scalars.dat", np.array([data]))
        log = ["MAIN: Steady state iteration: 1"]
        native = ["!body_id harmonic(1) harmonic(2) joule"]
        for k in range(1, 15):
            power = k/3000.
            log.append(f"MagnetoDynamicsCalcFields: Body {k} : {power:.6E}")
            native.append(f"{k} 0 0 {power:.9E}")
        log.append("ELMER SOLVER FINISHED AT: 00:00:01")
        (self.folder/"loss.dat").write_text("\n".join(native), encoding="ascii")
        (self.folder/"solver.log").write_text("\n".join(log), encoding="ascii")

    def test_native_watts_and_volts_without_sector_multiplication(self):
        self._outputs()
        current, voltage, mw, energy = read_results(self.folder, self.design, self.grid, [[1], [2j]])
        np.testing.assert_allclose(current, [[1], [2j]])
        np.testing.assert_allclose(voltage, [[.01+.02j], [-.03+.03j]])
        np.testing.assert_allclose(mw[:, 0], np.arange(1., 15.)/3)
        va = (current.conj()*voltage).sum(axis=0)
        np.testing.assert_allclose(mw.sum(axis=0), 500*va.real)
        np.testing.assert_allclose(energy, va.imag/(4*np.pi*self.design.model.frequency_hz))

    def test_refuse_wrong_port_drive_inconsistent_total_and_duplicate_region(self):
        self._outputs()
        with self.assertRaisesRegex(ValueError, "terminal currents"):
            read_results(self.folder, self.design, self.grid, [[1], [-2j]])
        values = np.loadtxt(self.folder/"scalars.dat", ndmin=2)
        values[0, 1] += .001
        np.savetxt(self.folder/"scalars.dat", values)
        with self.assertRaisesRegex(ValueError, "body losses"):
            read_results(self.folder, self.design, self.grid, [[1], [2j]])
        self._outputs()
        path = self.folder/"solver.log"
        path.write_text(path.read_text().replace("Body 14", "Body 1"), encoding="ascii")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_results(self.folder, self.design, self.grid, [[1], [2j]])


if __name__ == "__main__":
    unittest.main()
