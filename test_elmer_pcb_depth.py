"""Numerical and topology checks for fixed-planar copper depth studies."""
import csv
from dataclasses import replace
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_elmer_pcb import fixture
import planar_magnetics_elmer_pcb as pcb
from planar_magnetics_elmer_pcb_convergence import depth_values
from planar_magnetics_elmer_pcb_fields import PCBFields, _magnetic
from planar_magnetics_elmer_pcb_mesh import depth_grids
from planar_magnetics_elmer_pcb_io import check_connectivity

try:
    from shapely import constrained_delaunay_triangles
except ImportError:
    constrained_delaunay_triangles = None


class DepthChecks(unittest.TestCase):
    def test_work_bound_rotation_and_singular_reference(self):
        model = SimpleNamespace(frequency_hz=500000.)
        z = (1.+2j)*np.diag([1., 4.])
        g = z.real + np.array([[0., .02j], [-.02j, 0.]])
        x = np.diag([1.8, 8.8])/(2*np.pi*model.frequency_hz)
        solution = pcb.Solution(z, np.eye(2), g[None])
        fields = SimpleNamespace(grams=g[None], magnetic=x)
        np.testing.assert_allclose(pcb._work_bounds(model, solution, fields), ((-1., 1.), (-10., 10.)))
        singular = replace(solution, impedance=z.real)
        self.assertEqual(pcb._work_bounds(model, singular, fields)[1], (None, None))

    def test_desktop_settings_without_display(self):
        from planar_magnetics_elmer_pcb_ui import ElmerPCBWindow

        def control(value):
            return SimpleNamespace(get=lambda: value)

        d = fixture("X02")
        w = object.__new__(ElmerPCBWindow)
        w.design = dict(d=d.d, plan=d.plan, stack=d.stack, core=d.core, mat=d.mat,
                        gap_mm=d.gap_mm, t_adh_um=d.t_adh_um)
        w.entries = {k: control(getattr(pcb.PRESETS["B"], k)) for k, label in w.mesh_fields}
        w.entries.update(khz=control(500), temp=control(100), target=control(1), depth_labels=control("All"))
        w.adaptive, w.compare, w.path = control(False), control(False), control("")
        for name, counts in (("2 → 4", (2, 4)), ("4 → 8", (4, 8)), ("2 → 4 → 8", (2, 4, 8))):
            w.mesh_plan = control("Depth  ·  "+name)
            self.assertEqual(w._settings()["meshes"], pcb.depth_series(pcb.PRESETS["B"], d.model.labels, counts))
        w.entries["depth_labels"] = control("L02, L11")
        self.assertEqual(w._settings()["meshes"], pcb.depth_series(pcb.PRESETS["B"], "L02,L11"))
        w.mesh_plan = control("B  ·  Thickness")
        self.assertEqual(w._settings()["meshes"], (pcb.PRESETS["B"],))

    def test_invalid_and_mixed_plans(self):
        seed = pcb.PRESETS["B"]
        for labels, counts in (("", (2, 4)), ("L01,L01", (2, 4)), ("L02", (2,)),
                               ("L01", (1, 2)), ("L01", (2, 8)), ("L01", (4, 2)),
                               ("L01", (2., 4)), ("L01", (4, 8, 16))):
            with self.subTest(labels=labels, counts=counts), self.assertRaises(ValueError):
                pcb.depth_series(seed, labels, counts)
        a, b = pcb.depth_series(seed, "l02, L03", (4, 8))
        self.assertEqual(a.depth_labels, ("L02", "L03"))
        self.assertNotEqual(a, replace(a, depth_labels=("L02",)))
        for other in (seed, replace(b, angular=90), replace(b, depth_labels=("L03",))):
            with self.assertRaisesRegex(ValueError, "same layers"):
                pcb.solve(None, (a, other))
        with self.assertRaisesRegex(ValueError, "separately"):
            pcb.solve(None, (a,), adaptive=pcb.Adaptive())

    def test_magnetic_work_core_air_and_complex_cross_terms(self):
        grid = pcb.PCBGrid(None, None, None, np.array([[1, 2, 3]]), (None,))
        vertices = np.arange(18).reshape(3, 6)
        volume = np.array([[1., 2., 6.]])
        flux = np.zeros((18, 2, 3), complex)
        # Constant first mode and i*x*z second mode on a unit reference prism.
        # Mean(x*z)=1/6, mean(x²*z²)=1/18.
        flux[:, 0, 0] = 1.
        flux[vertices[:, 4], 1, 0] = 1j
        form = _magnetic(grid, volume, vertices, flux, 3.)
        expected = (5.e-9/(4.e-7*np.pi))*np.array([[1., 1j/6], [-1j/6, 1./18]])
        np.testing.assert_allclose(form, expected, rtol=1.e-13)
        with self.assertRaisesRegex(ValueError, "permeability"):
            _magnetic(grid, volume, vertices, flux, 0.)

    def test_work_screen_and_cross_term_that_diagonal_checks_miss(self):
        design = fixture("X01")
        omega = 2*np.pi*design.model.frequency_hz
        u = pcb._drives(2)
        g = np.array([[[.04, .002j], [-.002j, .01]], [[.013, -.002j], [.002j, .008]]])
        x = np.array([[4., 1.], [1., 1.]])
        z = g.sum(axis=0)+1j*x
        v = z@u
        heat = 500*np.einsum("is,kij,js->ks", u.conj(), g, u).real
        energy = (u.conj()*v).sum(axis=0).imag/(2*omega)
        fields = PCBFields(g, np.eye(2), np.stack([np.eye(2)]*2), None, None, None,
                           None, None, None, x/omega)
        with patch("planar_magnetics_elmer_pcb_deck.read_results", return_value=(u, v, heat, energy)), \
                patch("planar_magnetics_elmer_pcb_fields.read_fields", return_value=fields) as read:
            s, checks, _ = pcb._reduce(".", design, None, u)
            self.assertLess(checks[pcb._WORK], 1.e-8)
            level = pcb.Level(pcb.PRESETS["A"], 100, s, checks, .1)
            self.assertTrue(pcb._fields_ok(level))
            read.return_value = replace(fields, magnetic=(x+np.array([[0., 60.e-6], [60.e-6, 0.]]))/omega)
            _, bad, _ = pcb._reduce(".", design, None, u)
            self.assertAlmostEqual(bad[pcb._WORK], 60.)
            self.assertFalse(pcb._fields_ok(replace(level, checks=bad)))
            bad[pcb._WORK] = 50.
            self.assertFalse(pcb._fields_ok(replace(level, checks=bad)))


@unittest.skipUnless(constrained_delaunay_triangles, "Needs Shapely 2.1")
class RoutedDepth(unittest.TestCase):
    def test_nested_planes_preserve_connectivity_and_unselected_layers(self):
        for case in ("X01", "X02"):
            d = fixture(case)
            meshes = pcb.depth_series(pcb.PRESETS["B"], ("L03", d.model.labels[-1]))
            grids = depth_grids(d, meshes)
            for grid, mesh in zip(grids, meshes):
                check_connectivity(grid)
                self.assertIs(grid.triangles, grids[0].triangles)
                self.assertIs(grid.xy_mm, grids[0].xy_mm)
                for i, region in enumerate(grid.regions, 1):
                    if region.kind == "foil":
                        count = mesh.depth_count if region.label in mesh.depth_labels else 2
                        rows = (grid.ids == i).any(axis=1)
                        self.assertEqual(rows.sum(), count)
                        np.testing.assert_allclose(np.diff(grid.z_mm)[rows], .07/count)
            for old, new in zip(grids, grids[1:]):
                np.testing.assert_array_equal(new.z_mm[np.searchsorted(new.z_mm, old.z_mm)], old.z_mm)
                parents = np.searchsorted(old.z_mm, new.z_mm[:-1], side="right")-1
                np.testing.assert_array_equal(new.ids, old.ids[parents])
        with self.assertRaisesRegex(ValueError, "L05"):
            depth_grids(d, pcb.depth_series(pcb.PRESETS["B"], "L05"))

    def test_closed_loop_five_drives_grade_and_csv(self):
        d = fixture("X02")
        meshes = pcb.depth_series(pcb.PRESETS["B"], "L04,L11")

        def reduce(folder, design, grid, drives):
            n = len(grid.regions)
            g = np.repeat(np.eye(2)[None], n, axis=0)/1000
            # The CM drive changes by >3%, even while P/S/Q are unchanged
            # and OPP changes by <0.5%. R12 changes little in aggregate.
            g[0, 0, 1] = g[0, 1, 0] = (-.99 if folder.name == "grid_01" else -.98)/1000
            g[1:8, 0, 1] = g[1:8, 1, 0] = -.5/1000
            cells = np.flatnonzero(grid.ids.ravel() <= n)
            body = grid.ids.ravel()[cells]-1
            axial = np.zeros((n, len(grid.ids), 2), complex)
            fields = PCBFields(g, None, None, axial, None, cells,
                               g[body]/np.bincount(body)[body, None, None], None, None)
            result = pcb.Solution(g.sum(axis=0)+1j*np.eye(2), np.eye(2), g)
            checks = {key: 0. for key in (*pcb._LIMITS, *pcb._MAP_LIMITS, pcb._WORK)}
            return result, checks, fields

        with patch.object(pcb, "_run") as run, patch.object(pcb, "find_solver", return_value="dummy"), \
                patch.object(pcb, "_reduce", side_effect=reduce):
            study = pcb.solve(d, meshes, compare=False)
        self.assertEqual(run.call_count, 3)
        self.assertEqual([r[-1] for r in pcb.mesh_rows(study, [1, 0])],
                         ["Baseline", "Review", "Within target"])
        values = depth_values(study.grid, study.final)
        self.assertEqual(len(values), 41)
        self.assertAlmostEqual(values["R12", "Matrix", "mΩ"], -4.48)
        for label, drive in zip(("P", "S", "Q", "OPP", "CM"), ((1, 0), (0, 1), (1, 2j), (1, -2), (2, 1))):
            self.assertAlmostEqual(values["L01", label, "mW"], study.final.heat_mw(drive)[0])

        def rows(s):
            return next(data for name, header, data in pcb.tables(s, [1, 0]) if name == "Depth")

        first = [r for r in rows(study) if r[0] == "T4" and r[-1] == "Review"]
        self.assertEqual([r[1:3] for r in first], [("L01", "CM")])
        self.assertAlmostEqual(first[0][-2], 100*(1.08/1.04-1))
        self.assertFalse(any(r[-1] == "Review" for r in rows(replace(study, tolerance_pct=4.))))
        export = list(csv.reader(StringIO(pcb.export(study, [1, 0]))))
        self.assertIn(["Depth checks passed", "T4", "40", "of", "41"], export)
        self.assertIn(["Depth checks passed", "T8", "41", "of", "41"], export)
        self.assertIn(["T8", "2", "24", "6", "2", "1", "L04 L11", "8"], export)
        self.assertIn(["Wall impedance by mesh"], export)
        extra = replace(study, work_bounds=(((None, None), (-1., 1.)),)*3)
        self.assertIn("T4,Reactive,-1.0,1.0,Available", pcb.export(extra, [1, 0]))
        self.assertIn("T8,Real,,,Unavailable", pcb.export(extra, [1, 0]))
        bad = replace(study.levels[-1], checks={**study.levels[-1].checks, pcb._WORK: 50.})
        untrusted = replace(study, levels=(*study.levels[:-1], bad))
        self.assertEqual(pcb.mesh_rows(untrusted, [1, 0])[-1][-1], "Review")
        self.assertEqual(rows(untrusted)[-1][-3:], ("Review", 0., "OK"))

    def test_desktop_depth_plan_and_invalidation(self):
        import planar_magnetics_elmer as fem
        from test_elmer_pcb_ui import PCBDesktop, _synthetic

        with patch.object(fem, "find_solver", return_value="ElmerSolver"), \
                patch.object(pcb, "solve", side_effect=_synthetic) as solve:
            w = PCBDesktop.open(self, "X02")
            w.mesh_plan.set("Depth  ·  4 → 8")
            self.assertEqual(w._settings()["meshes"][0].depth_labels, fixture("X02").model.labels)
            w.entries["depth_labels"].set("L04,L11")
            PCBDesktop.wait(self, w)
            self.assertIn("Fixed XY", w.plan_note.cget("text"))
            w.run()
            PCBDesktop.wait(self, w)
            self.assertEqual(solve.call_count, 1)
            self.assertEqual(w.result.levels[-1].mesh.depth_count, 8)
            self.assertTrue(w.pages["Depth"].winfo_children())
            w.entries["depth_labels"].set("L03")
            self.assertIsNone(w.result)
            w.adaptive_choice.invoke()
            PCBDesktop.wait(self, w)
            self.assertFalse(w.depth_form.winfo_manager())


if __name__ == "__main__":
    unittest.main()
