"""Tests of the 3D solve and postprocessor that do not need Elmer installed."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

import numpy as np

import planar_magnetics_elmer3d as er
from benchmark_elmer3d import fixture
from planar_magnetics_elmer import Cancelled, Level
from planar_magnetics_elmer3d_fields import Fields3D
from planar_magnetics_elmer3d_mesh import make_grid
from planar_magnetics_elmer_reference import layers


def synthetic_data():
    model, core = fixture("X02")
    solution = layers(model)
    g = make_grid(model, core, er.Mesh3D())
    u = er._drives(len(model.names))
    # Assign each turn an equal part of its winding's terminal voltage.
    i = solution.currents @ u
    v = (solution.impedance @ u)[list(model.ports)] / np.array([4]*4+[2]*4)[:, None]
    e = (i.conj()*v).sum(axis=0).imag/(4*np.pi*model.frequency_hz)
    heat = np.column_stack([solution.heat_mw(x) for x in u.T])
    ids = np.flatnonzero(g.zones == 1)
    grams = np.repeat(solution.grams[:, None], len(ids), axis=1)/len(ids)
    vectors = np.zeros((*grams.shape[:3], 3), complex)
    fields = Fields3D(solution.grams, np.stack([solution.currents]*2), solution.currents,
                      ids, np.ones(grams.shape[:2]), grams, vectors, vectors)
    return core, g, (model, u, i, v, heat, e, fields)


class Ring3DTests(unittest.TestCase):
    def test_native_polarization_one_to_four_ports(self):
        rng = np.random.default_rng(732)
        for n in range(1, 5):
            u = er._drives(n)
            self.assertEqual(u.shape, (n, n*n))
            j = rng.normal(size=(7, 9, n)) + 1j*rng.normal(size=(7, 9, n))
            native = 500*np.sum(abs(j@u)**2, axis=1)
            grams = er._loss_forms(native, n)
            np.testing.assert_allclose(grams, j.conj().transpose(0, 2, 1)@j, atol=1.e-12)
            x = rng.normal(size=n)+1j*rng.normal(size=n)
            direct = 500*np.sum(abs(j@x)**2, axis=1)
            np.testing.assert_allclose(500*(x.conj()@grams@x).real, direct)
        for invalid in ([[1., 1., 0., 0.]], [[1., -1., 2., 4.]], [[np.nan]], [[1.]]):
            with self.assertRaises(ValueError):
                er._loss_forms(invalid, 2)

    def test_physical_checks_and_detection_of_corrupt_steps(self):
        _, _, args = synthetic_data()
        _, errors = er._audit(*args)
        self.assertLess(max(errors.values()), .001)
        for index, error in ((2, "Current"), (3, "Voltage"), (4, "power"), (5, "energy")):
            bad = list(args)
            bad[index] = args[index].copy()
            if index <= 3:
                bad[index][0, -1] += .01
            else:
                bad[index] *= 2
            with self.assertRaisesRegex(ValueError, error):
                er._audit(*bad)

    def test_unreliable_map_flagged_without_changing_native_power(self):
        core, grid, args = synthetic_data()
        fields = replace(args[-1], cuts=args[-1].cuts+.03)
        solution, checks = er._audit(*args[:-1], fields)
        level = Level(er.Mesh3D(), grid.ids.size, solution, checks, .1)
        s = er.Study3D(args[0], (level,), grid, fields, {}, "", "", 1., core)
        for drive in ([0, 0], [1, 2j], [1, -2]):
            for name, header, rows in er.tables(s, drive):
                self.assertTrue(all(len(row) == len(header) for row in rows))
                if name == "Checks":
                    self.assertEqual([r[0] for r in rows if r[-1] == "Review"], ["Current at cuts (A)"])
                elif name == "Yoke exposure":
                    self.assertAlmostEqual(rows[0][3], solution.heat_mw(drive).sum())
                    if not any(drive):
                        self.assertIsNone(rows[0][-1])
        data = er.export(s, [1., -2.])
        for value in ("Elmer 3D", "ER23/3.6/13", "L11", "Yoke exposure", "Single mesh",
                      "Through,Radial,Angular", "Elmer foil loss form",
                      "Copper heat source,A,Native body integrals"):
            self.assertIn(value, data)
        self.assertNotIn("L05", data)
        diagnostics = {"VTU heat vs eddy (%)": 2.e-6, "VTU vs loss.dat (%)": 3.e-6}
        measured = replace(level, mesh=er.PRESETS["B"], checks={**checks, **diagnostics})
        data = er.export(replace(s, levels=(level, measured)), [1., -2.])
        self.assertIn("Copper heat source,A,Native body integrals", data)
        self.assertIn("Copper heat source,B,Elemental VTU Joule heating", data)
        for key in diagnostics:
            self.assertIn(f"{key},B,", data)

    def test_preflight_cancellation_and_repeated_mesh(self):
        m, core = fixture("X01")
        stop = Event()
        stop.set()
        with self.assertRaises(Cancelled):
            er.solve(m, core, cancel=stop)
        for meshes in ((), (er.Mesh3D(),)*2, (er.Mesh3D(), er.Mesh3D(angular=0))):
            with self.assertRaises(ValueError):
                er.solve(m, core, meshes, executable=sys.executable)

    def test_each_study_owns_a_fresh_directory(self):
        core, _, args = synthetic_data()
        sol, checks = er._audit(*args)
        with tempfile.TemporaryDirectory() as tmp, patch.object(er, "_run") as run, \
                patch.object(er, "_reduce", return_value=(sol, checks, args[-1])):
            for keep in (tmp, tmp, None):
                result = er.solve(args[0], core, output=keep, compare=False, executable=sys.executable)
                folder = run.call_args.args[1]
                self.assertEqual(folder.exists(), bool(keep))
                if keep:
                    self.assertEqual(folder.parent, Path(result.directory))
                    self.assertTrue((folder/"mesh"/"mesh.header").exists())
                    deck = (folder/"case.sif").read_text()
                    self.assertIn("Max Iterations = 4", deck)
                    self.assertIn("Discontinuous Galerkin = True", deck)
                    self.assertIn("Average Within Materials = False", deck)
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)
            self.assertEqual(run.call_count, 3)


if __name__ == "__main__":
    unittest.main()
