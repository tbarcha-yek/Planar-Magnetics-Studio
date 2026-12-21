"""Routed PCB connectivity, basis, workflow and measurement tests."""
import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

import planar_magnetics_elmer_pcb as pcb
from benchmark_elmer_pcb import fixture
from planar_magnetics_elmer import Cancelled
from planar_magnetics_elmer_pcb_fields import PCBFields, read_fields
from planar_magnetics_elmer_pcb_io import check_connectivity, write_mesh
from planar_magnetics_elmer_pcb_mesh import make_grid
from planar_magnetics_elmer_pcb_reference import UnsupportedReference
from planar_magnetics_elmer3d import _check_basis

try:
    from shapely import constrained_delaunay_triangles
except ImportError:
    constrained_delaunay_triangles = None


class BasisChecks(unittest.TestCase):
    def test_complete_ports_and_energy(self):
        m = fixture("X01").model
        u = pcb._drives(2)
        # Reactive coupling and opposite imaginary cross terms in the two
        # dissipating regions. The latter cancel only in total port power.
        forms = np.array([[[.04, .002j], [-.002j, .01]], [[.013, -.002j], [.002j, .008]]])
        z = forms.sum(axis=0) + 1j*np.array([[4., 1.], [1., 1.]])
        v = z@u
        heat = 500*np.einsum("is,kij,js->ks", u.conj(), forms, u).real
        energy = (u.conj()*v).sum(axis=0).imag/(4*np.pi*m.frequency_hz)

        def check(v=v, heat=heat, energy=energy):
            return _check_basis(m, u, u, v, heat, energy, z, forms, np.eye(2),
                                np.stack([np.eye(2)]*2), pcb._MAP_HEAT)

        s, errors = check()
        np.testing.assert_allclose(s.grams, forms, atol=1.e-15)
        self.assertLess(max(errors.values()), 1.e-10)
        with self.assertRaisesRegex(ValueError, "Terminal vs volume power"):
            check(heat=1.2*heat)
        with self.assertRaisesRegex(ValueError, "Magnetic energy"):
            check(energy=energy*2)
        with self.assertRaisesRegex(ValueError, "Voltage superposition"):
            check(v=v+1.)

    def test_solve_checks_inputs_before_launch(self):
        d = fixture("X02")
        stop = threading.Event()
        stop.set()
        with self.assertRaises(Cancelled):
            pcb.solve(d, cancel=stop)
        for args in (dict(meshes=[]), dict(meshes=[pcb.PCBMesh()]*2),
                     dict(timeout=np.nan), dict(tolerance_pct=0.)):
            with self.assertRaises(ValueError):
                pcb.solve(d, **args)

    def test_elemental_integration_and_current_direction(self):
        # Two terminal triangles, each of area 0.5 mm². The known uniform
        # J enters IN from above and returns through OUT. Fields are SI.
        d = fixture("X01")
        d = replace(d, model=replace(d.model, names=("P",)))
        regions = tuple(pcb.Solid(label, 0, "lead_"+label, 0., 1., None) for label in ("in", "out"))
        xy = np.array([[0., 0.], [1., 0.], [0., 1.], [1., 1.]])
        tri = np.array([[0, 1, 2], [1, 3, 2]])
        g = pcb.PCBGrid(xy, tri, np.arange(3.), np.array([[3, 3], [1, 2]]), regions)
        coords = np.array([[x, y, k] for a in range(2) for t in tri for k in (a, a+1)
                           for x, y in xy[t]])*.001
        w = np.zeros(24)
        w[12:15], w[15:18], w[18:21] = .5, 1., .5
        j = np.zeros((24, 3), complex)
        j[12:18, 2], j[18:, 2] = -2.e6j, 2.e6j
        raw = (coords, np.arange(24), None, w, j, j*1.e-6)
        with patch("planar_magnetics_elmer_pcb_fields._vtu", return_value=raw):
            f = read_fields(".", d, g)
        np.testing.assert_allclose(f.cuts, 1j)
        np.testing.assert_allclose(f.projected, 1j)
        np.testing.assert_allclose(f.axial[:, 1, 0], [-1j, 1j])
        density, vector, flux = f.average([2j])
        np.testing.assert_allclose(density[1], 500*16.e12*1.e-9/d.model.sigma)
        np.testing.assert_allclose(vector[1, :, 2], [4.e6, -4.e6])
        np.testing.assert_allclose(flux[1, :, 2], [4., -4.])
        np.testing.assert_allclose(density[0], 0.)
        with self.assertRaises(ValueError):
            f.average([np.inf])
        with patch("planar_magnetics_elmer_pcb_fields._vtu",
                   return_value=(coords, np.zeros(24, int), *raw[2:])):
            with self.assertRaisesRegex(ValueError, "independent vertices"):
                read_fields(".", d, g)


@unittest.skipUnless(constrained_delaunay_triangles, "Requires Shapely 2.1+")
class PCBTopology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = fixture("X02")
        cls.g = make_grid(cls.d, pcb.PRESETS["A"])

    def test_opens_shorts_and_missing_returns(self):
        g = self.g
        check_connectivity(g)
        regions = list(g.regions)
        regions[0] = replace(regions[0], port=1)
        with self.assertRaisesRegex(ValueError, "windings touch"):
            check_connectivity(replace(g, regions=tuple(regions)))
        ids = g.ids.copy()
        z = np.searchsorted(g.z_mm, self.d.stack.total_thickness_mm()/2)-1
        ids[z, ids[z] <= len(g.regions)] = len(g.regions)+1
        with self.assertRaisesRegex(ValueError, "Open copper"):
            check_connectivity(replace(g, ids=ids))
        ids = g.ids.copy()
        ids[-1, ids[-1] == len(g.regions)] = len(g.regions)+1
        with self.assertRaisesRegex(ValueError, "excitation wall"):
            check_connectivity(replace(g, ids=ids))

    def test_report_tracks_heating_by_depth_without_double_counting(self):
        g = self.g
        # One mW per region for P-only. Each via has uniform heat per mm
        # of length. This makes a layer slice analytically predictable.
        n = len(g.regions)
        h = np.repeat((np.eye(2)/500)[None], n, axis=0)
        cells = np.flatnonzero(g.ids.ravel() <= n)
        body = g.ids.ravel()[cells]-1
        heights = np.diff(g.z_mm)[cells//len(g.triangles)]
        fraction = heights/np.bincount(body, heights)[body]
        axial = np.zeros((n, len(g.ids), 2), complex)
        axial[8, :, 0] = np.arange(len(g.ids))*1j
        f = PCBFields(h, None, None, axial, None, cells, h[body]*fraction[:, None, None], None, None)
        result = pcb.Solution(h.sum(axis=0), np.eye(2), h)
        lv = pcb.Level(pcb.PRESETS["A"], g.ids.size, result, {}, .1)
        study = pcb.PCBStudy(self.d.model, (lv,), g, f, {}, "", "", 1., self.d)
        drive = [1, 0]
        rows = {name: data for name, header, data in pcb.tables(study, drive)}
        np.testing.assert_allclose([r[1] for r in rows["Losses"][:5]], [44, 40, 8, 32, 4])
        added = .07/self.d.stack.total_thickness_mm()*np.repeat([20, 12], 4)
        np.testing.assert_allclose([r[-1] for r in rows["Layers"]], 1.+added)
        z = np.flatnonzero((g.z_mm[:-1] >= 0) & (g.z_mm[1:] <= 2.04))
        self.assertEqual(rows["Vias"][0][5], z[-1])
        self.assertEqual(rows["Convergence"][0][-1], "Single mesh")
        data = list(csv.reader(StringIO(pcb.export(study, drive, "\t")), delimiter="\t"))
        start = next(i for i, r in enumerate(data) if r and r[0] == "Via current by depth")+2
        self.assertEqual(len(data[start:]), len(z)*32)
        self.assertEqual(data[start][0], "V001")
        np.testing.assert_allclose([float(r[-1]) for r in data[start:start+len(z)]], z)
        self.assertIn(["Copper heat source", "A", "Native body integrals"], data)
        diagnostics = {"VTU heat vs eddy (%)": 2.e-6, "VTU vs loss.dat (%)": 3.e-6}
        measured = replace(lv, checks=diagnostics)
        exported = pcb.export(replace(study, levels=(measured,)), drive)
        self.assertIn("Copper heat source,A,Elemental VTU Joule heating", exported)
        self.assertNotIn("Native copper regions", exported)
        for key in diagnostics:
            self.assertIn(f"A,{key},", exported)

    def test_mesh_gate_detects_local_change_despite_constant_total(self):
        g = self.g
        h = np.repeat((np.eye(2)/500)[None], len(g.regions), axis=0)
        s = pcb.Solution(h.sum(axis=0), np.eye(2), h)
        first = pcb.Level(pcb.PRESETS["A"], g.ids.size, s, {}, 1.)
        second = replace(first, mesh=pcb.PRESETS["B"])
        study = pcb.PCBStudy(self.d.model, (first, second), g, None, {}, "", "", 1., self.d)
        self.assertEqual(pcb.mesh_rows(study, [1, -2])[-1][-1], "Within target")
        moved = h.copy()
        moved[8, 1, 1] *= 1.2
        moved[9, 1, 1] *= .8
        second = replace(second, solution=replace(s, grams=moved))
        revised = replace(study, levels=(first, second))
        # P only is unchanged. S-only is still checked and catches the shift.
        delta = pcb.mesh_rows(revised, [1, 0])[-1]
        self.assertEqual(delta[-1], "Review")
        self.assertAlmostEqual(delta[7], 20.)
        self.assertAlmostEqual(delta[10], 0.)

    def test_mesh_header_boundaries_and_owners(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_mesh(tmp, self.g)
            root = Path(tmp)
            header = (root/"mesh.header").read_text().splitlines()
            data = [(root/("mesh."+k)).read_text().splitlines() for k in ("nodes", "elements", "boundary")]
            self.assertEqual(list(map(int, header[0].split())), list(map(len, data)))
            tags = set()
            for line in data[2]:
                _, tag, parent, _, kind, *nodes = map(int, line.split())
                tags.add(tag)
                self.assertTrue(set(nodes).issubset(set(map(int, data[1][parent-1].split()[3:]))))
                if tag in (1, 2):
                    self.assertEqual(kind, 303)
                    r = self.g.regions[self.g.ids.ravel()[parent-1]-1]
                    self.assertEqual(r.kind, "lead_in" if tag == 1 else "lead_out")
            self.assertEqual(tags, {1, 2, 3})

    @patch("planar_magnetics_elmer_pcb_reference.reference", side_effect=UnsupportedReference("No matching route"))
    @patch.object(pcb, "_reduce", return_value=(None, {}, None))
    @patch.object(pcb, "_run")
    @patch.object(pcb, "find_solver", return_value="ElmerSolver")
    def test_raw_and_temporary_directories(self, find, run, reduce, reference):
        with tempfile.TemporaryDirectory() as tmp:
            s = pcb.solve(self.d, output=tmp)
            self.assertEqual(s.references, {})
            self.assertEqual(s.comparison_note, "No matching route")
            deck = (Path(s.directory)/"grid_01"/"case.sif").read_text()
            self.assertIn("Discontinuous Galerkin = True", deck)
            self.assertIn("Average Within Materials = False", deck)
            self.assertEqual(deck.count("Coil Type = String massive"), 2)
            self.assertTrue(run.call_args.kwargs["three_d"])
            s2 = pcb.solve(self.d, compare=False)
            self.assertFalse(s2.directory)
            self.assertFalse(run.call_args.args[1].exists())
            reference.assert_called_once()
            reference.side_effect = ArithmeticError("inconsistent")
            with self.assertRaises(ArithmeticError):
                pcb.solve(self.d)


if __name__ == "__main__":
    unittest.main()
