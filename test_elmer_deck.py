"""Mesh and native circuit checks, independent of an Elmer installation."""
from dataclasses import replace
from pathlib import Path
import re
import tempfile
import unittest

import numpy as np

from planar_magnetics_elmer import Mesh, Model
from planar_magnetics_elmer_deck import make_grid, sif, solution, write_mesh


def sample():
    # Three ports, including three parallel foils interleaved with other turns.
    return Model(
        names=("P1", "S1", "S2"), labels=("L01", "L02", "L04", "L05", "L07", "L08"),
        ports=(0, 1, 0, 2, 1, 0), turns=(1, 1, 1, 1, 2, 1),
        frequency_hz=400e3, temperature_c=55., sigma=5.12e7, mu_r=2100.,
        inner_mm=4.45, outer_mm=9.5, pole_mm=4., return_mm=10.1, shell_mm=11.6,
        foil_z_mm=((.5, .57), (.32, .39), (.1, .17), (-.08, -.01), (-.32, -.25),
                   (-.5, -.43)), window_mm=(-1.6, 1.6), extent_mm=(-3.6, 3.6),
        pole_gap_mm=(0., 0.), leg_gap_mm=(0., 0.))


class TestAnnularDeck(unittest.TestCase):
    def test_closed_joint_at_cell_center(self):
        m = replace(sample(), names=('P1',), labels=('L01',), turns=(1,), ports=(0,),
                    foil_z_mm=((-.035, .035),))
        grid = make_grid(m, Mesh(1, 12))
        row, = np.flatnonzero(grid.z[1::2] == 0.)
        self.assertEqual(grid.ids[row, 0], 3)
        r = grid.r[1::2] * 1e3
        self.assertTrue(np.all(grid.ids[row, (r > m.return_mm) & (r < m.shell_mm)] == 3))

    def test_offset_gaps_and_volumes(self):
        m = replace(sample(), pole_gap_mm=(-.05, .12), leg_gap_mm=(.01, .06))
        grid = make_grid(m, Mesh(3, 24))
        r, z = grid.r[::2] * 1e3, grid.z[::2] * 1e3
        # Integrate full-turn volumes over mesh bodies in mm^3.
        volume = np.pi * np.diff(z)[:, None] * np.diff(r*r)
        for i, (bot, top) in enumerate(m.foil_z_mm, 1):
            self.assertAlmostEqual(volume[grid.ids == i].sum(),
                                   np.pi*(top-bot)*(m.outer_mm**2 - m.inner_mm**2))
        core = (4*m.shell_mm**2 + (3.2-.17)*m.pole_mm**2
                + (3.2-.05)*(m.shell_mm**2 - m.return_mm**2))
        self.assertAlmostEqual(volume[grid.ids == 8].sum(), np.pi*core)
        self.assertEqual(grid.r[0], 0.)
        self.assertTrue(np.all(np.diff(z) > 0))
        self.assertTrue(np.all(np.diff(r) > 0))

    def test_grading_refines_rims_without_changing_thickness_count(self):
        m = sample()
        widths = []
        for g in (0., .7, .95):
            grid = make_grid(m, Mesh(4, 44, g))
            rows, columns = np.nonzero(grid.ids == 1)
            self.assertEqual(len(np.unique(rows)), 4)
            self.assertEqual(len(np.unique(columns)), 44)
            dr = np.diff(grid.r[::2])[np.unique(columns)]
            np.testing.assert_allclose(dr, dr[::-1])
            widths.append(dr[0])
        self.assertTrue(widths[0] > widths[1] > widths[2])
        large = replace(m, pole_mm=10., inner_mm=11., outer_mm=14.,
                        return_mm=15., shell_mm=16.)
        self.assertEqual(make_grid(large, Mesh(5, 32)).r[0], 0.)

    def test_native_quadratic_connectivity(self):
        grid = make_grid(sample(), Mesh(1, 8))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"mesh"
            write_mesh(folder, grid)
            points = np.loadtxt(folder/"mesh.nodes")
            elems = np.loadtxt(folder/"mesh.elements", dtype=int)
            edges = np.loadtxt(folder/"mesh.boundary", dtype=int)
            header = (folder/"mesh.header").read_text().splitlines()[0]
        self.assertEqual(header, f'{len(points)} {len(elems)} {len(edges)}')
        np.testing.assert_array_equal(elems[:, 1], grid.ids.ravel())
        self.assertTrue(np.all(elems[:, 2] == 409) and np.all(edges[:, 4] == 203))
        np.testing.assert_array_equal(np.unique(elems[:, 3:]), np.arange(1, len(points)+1))
        # Positive cell orientation and midpoint order in each Elmer 409.
        corners = points[elems[:, 3:7]-1, 2:4]
        self.assertTrue(np.all(corners[:, 1, 0] > corners[:, 0, 0]))
        self.assertTrue(np.all(corners[:, 3, 1] > corners[:, 0, 1]))
        np.testing.assert_allclose(points[elems[:, 7:11]-1, 2:4],
                                   (corners + np.roll(corners, -1, axis=1)) / 2, atol=1e-16)
        for edge in edges:
            self.assertTrue(set(edge[5:]).issubset(elems[edge[2]-1, 3:]))

    def test_complex_sources_and_parallel_turn_constraints(self):
        m = sample()
        deck = sif(m, [2+4j, 0., -3j])
        self.assertIn("Electric Conductivity = 51200000.0", deck)
        self.assertIn("Relative Permeability = 2100.0", deck)
        self.assertIn(f"Angular Frequency = {2*np.pi*400e3}", deck)
        self.assertIn("amp1 Im = Real 4.0", deck)
        self.assertIn("amp4 Im = Real -3.0", deck)
        self.assertNotIn("amp2", deck)
        self.assertEqual(deck.count("Coil Type = String Massive"), 6)
        b = np.zeros((6, 12))
        for row, col, value in re.findall(r'C\.1\.B\((\d+),(\d+)\) = (-?\d+)', deck):
            b[int(row), int(col)] = int(value)
        currents = [1+1j, 0, 3j, -3j, 0, 1]
        voltages = [5, 7, 5, 8, 9, 5]
        np.testing.assert_allclose(b @ (currents + voltages), [2+4j, 0, 0, -3j, 0, 0])
        self.assertEqual(np.linalg.matrix_rank(b), 6)

    def test_invalid_inputs(self):
        m = sample()
        for mesh in (Mesh(0), Mesh(33), Mesh(1, 1), Mesh(3, 8, .99),
                     Mesh(2, 8, .5, 10.), Mesh(32, 1024)):
            with self.subTest(mesh=mesh), self.assertRaises(ValueError):
                make_grid(m, mesh)
        for model in (replace(m, ports=(0,)*6), replace(m, sigma=np.nan),
                      replace(m, foil_z_mm=m.foil_z_mm[::-1]), replace(m, inner_mm=3.)):
            with self.subTest(model=model), self.assertRaises(ValueError):
                make_grid(model, Mesh())
        for drive in ([0.], [1, 0, np.inf]):
            with self.assertRaises(ValueError):
                sif(m, drive)

    def test_scalar_indices_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            names, values = Path(tmp)/"scalars.dat.names", Path(tmp)/"scalars.dat"
            meta = ("2: res: v_component(1) im\n1: res: time\n3: res: i_component(1) re\n"
                    "4: res: i_component(1) im\n5: res: v_component(1) re\n")
            names.write_text(meta)
            values.write_text("1 3 7 2 4\n")
            currents, volts = solution(tmp, 1)
            self.assertEqual(currents[0], 7+2j)
            self.assertEqual(volts[0], 4+3j)
            with self.assertRaises(ValueError):
                solution(tmp, 2)
            for wrong in ("1 3 7 2", "1 nan 7 2 4", "1 3 7 2 4\n1 3 7 2 4"):
                values.write_text(wrong)
                with self.assertRaises(ValueError):
                    solution(tmp, 1)
            values.write_text("1 3 7 2 4")
            names.write_text(meta.replace("5:", "4:"))
            with self.assertRaises(ValueError):
                solution(tmp, 1)


if __name__ == "__main__":
    unittest.main()
