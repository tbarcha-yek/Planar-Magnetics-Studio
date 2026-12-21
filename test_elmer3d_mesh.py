"""3D quarter-core geometry and native Elmer topology without a solver install."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, load_design
from planar_magnetics_elmer_design import from_design
from planar_magnetics_elmer3d import Mesh3D, PRESETS
from planar_magnetics_elmer3d_mesh import make_grid, write_mesh
from planar_magnetics_studio import CORE_LIBRARY
from planar_magnetics_toolkit import Margins, core_outline_mmc, core_plate_outline_mmc, derive


EXAMPLES = Path(__file__).resolve().parent / "examples" / "elmer"


def _example(code):
    d = load_design(EXAMPLES / (code + ".json"))
    return (from_design(d.geometry, d.plan, d.stack, d.core, d.material, 500000., 100.), d.core)


def _area(xy):
    x, y = xy.T
    return abs(x @ np.roll(y, -1) - y @ np.roll(x, -1))/2.


class QuarterMeshTests(unittest.TestCase):
    def test_phase2b_geometry(self):
        # Archived Phase 2B node and volume counts. The secondary in X02
        # has a wider dielectric separation from the primary.
        for name, counts in [
            ("X01", [(11484, 11008), (23088, 22338), (36427, 35352), (44384, 43416)]),
            ("X02", [(12006, 11520), (23976, 23214), (37425, 36334), (45600, 44622)]),
        ]:
            model, core = _example(name)
            for key, expected in zip("ABCD", counts):
                with self.subTest(case=name, level=key):
                    mesh = PRESETS[key]
                    g = make_grid(model, core, mesh)
                    self.assertEqual((len(g.xy_mm)*len(g.z_mm), g.ids.size), expected)
                    self.assertEqual(set(g.ids.ravel()), set(range(1, 11)))
                    for body, (lo, hi) in enumerate(model.foil_z_mm, 1):
                        slabs = np.flatnonzero(np.any(g.ids == body, axis=1))
                        self.assertEqual(len(slabs), mesh.through)
                        np.testing.assert_allclose(g.z_mm[slabs[0]:slabs[-1]+2],
                                                   np.linspace(lo, hi, mesh.through+1), atol=1.e-9)
                        self.assertTrue((g.ids[slabs][:, g.zones == 1] == body).all())
                    if key == "D":
                        area = 4*np.array([_area(g.xy_mm[list(v)]) for v in g.patches])
                        values = [area[g.yoke].sum(), area[g.zones == 2].sum(), area[g.zones == 3].sum(),
                                  area[g.zones == 1].sum(), area[(g.zones == 1) & ~g.yoke].sum()]
                        np.testing.assert_allclose(values, [289.36, 50.16924562, 51.74653370,
                                                            221.68535407, 64.97429924], atol=1.e-7)
                        r = np.linalg.norm(g.xy_mm[g.xy_mm[:, 1] == 0], axis=1)
                        copper = r[(r >= model.inner_mm) & (r <= model.outer_mm)]
                        self.assertEqual(len(copper), mesh.radial+1)
                        np.testing.assert_allclose(np.diff(np.sort(copper))[[0, -1]]*1000,
                                                   [28.20630933]*2, atol=1.e-6)

    def test_native_catalog_and_joint_planes(self):
        d = load_design(INDUCTOR)
        for name, core in CORE_LIBRARY.items():
            with self.subTest(core=name):
                model = from_design(derive(core, Margins()), d.plan, d.stack, core, d.material,
                                    500000., 100., d.gap_mm, 20., .1)
                g = make_grid(model, core, PRESETS["D"])
                z = (g.z_mm[1:]+g.z_mm[:-1])/2
                for zone, (lo, hi) in ((2, model.pole_gap_mm), (3, model.leg_gap_mm)):
                    self.assertGreater(hi, lo)
                    for face in (lo, hi):
                        self.assertLess(np.min(abs(g.z_mm-face)), 1.e-9)
                    core_rows = ((z > model.extent_mm[0]) & (z < model.extent_mm[1])
                                 & ((z < lo) | (z > hi)))
                    self.assertTrue(np.all((g.ids[:, g.zones == zone] == len(model.labels)+2)
                                           == core_rows[:, None]))
                # Independent mechanical profile integration. D has a
                # finite chord error in the return arc and fillets.
                area = 4*np.array([_area(g.xy_mm[list(v)]) for v in g.patches])
                legs, *_ = core_outline_mmc(core, mmc=False, max_sagitta_mm=.0001)
                yoke = core_plate_outline_mmc(core, mmc=False, max_sagitta_mm=.0001)
                np.testing.assert_allclose(area[g.zones == 3].sum(), sum(map(_area, legs)), rtol=.01)
                np.testing.assert_allclose(area[g.yoke].sum(), _area(yoke), rtol=.001)

    def test_exported_cuts_and_parents(self):
        model, core = _example("X02")
        g = make_grid(model, core, Mesh3D(2, 8, 9, 1, 85.))
        with TemporaryDirectory() as path:
            write_mesh(path, g)
            root = Path(path)
            nodes = np.loadtxt(root/"mesh.nodes")[:, 2:]
            cells = [list(map(int, line.split())) for line in (root/"mesh.elements").read_text().splitlines()]
            faces = [list(map(int, line.split())) for line in (root/"mesh.boundary").read_text().splitlines()]
            header = (root/"mesh.header").read_text().splitlines()
        self.assertEqual(list(map(int, header[0].split())), [len(nodes), len(cells), len(faces)])
        self.assertEqual(len(header), int(header[1])+2)
        self.assertEqual(set(f[1] for f in faces), {1, 2, 3})
        self.assertEqual(set(c[2] for c in cells), {706, 808})
        np.testing.assert_allclose(nodes[:, 2].min(), -.085)
        np.testing.assert_allclose(nodes[:, 2].max(), .085)
        areas = np.zeros((2, len(model.labels)))
        for _, tag, parent, neighbor, typ, *indices in faces:
            cell, body, _, *corners = cells[parent-1]
            self.assertEqual(cell, parent)
            self.assertEqual(neighbor, 0)
            self.assertEqual(len(indices), typ % 100)
            self.assertTrue(set(indices).issubset(corners))
            if tag in (1, 2):
                xyz = nodes[np.array(indices)-1]
                self.assertTrue((xyz[:, 2-tag] == 0).all())
                if body <= len(model.labels):
                    areas[tag-1, body-1] += _area(xyz[:, [tag-1, 2]])
        np.testing.assert_allclose(areas, 5.05*.070*1.e-6)

    def test_reject_bad_geometry_or_controls(self):
        model, core = _example("X01")
        for kw in (dict(through=0), dict(radial=100), dict(angular=5), dict(air=1.5),
                   dict(far_mm=12), dict(far_mm=np.nan)):
            with self.subTest(**kw), self.assertRaises(ValueError):
                make_grid(model, core, Mesh3D(**kw))
        for bad in (replace(model, inner_mm=model.pole_mm), replace(model, pole_mm=3.5),
                    replace(model, leg_gap_mm=(-.1, -.2))):
            with self.assertRaises(ValueError):
                make_grid(bad, core, Mesh3D())
        with self.assertRaisesRegex(ValueError, '250,000'):
            make_grid(model, core, Mesh3D(12, 64, 48, 5))


if __name__ == "__main__":
    unittest.main()
