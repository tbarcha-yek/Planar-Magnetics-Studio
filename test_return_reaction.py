"""Independent checks on the reduced scalar air problem and its window trace."""
import importlib.util
import unittest
import numpy as np

from benchmark_winding_field import load_design, TRANSFORMER
from planar_magnetics_field_geometry import build_geometry


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class ScalarReturnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from planar_magnetics_return import window_edges
        d = load_design(TRANSFORMER)
        cls.g = build_geometry(d.geometry, d.stack, d.core, d.material)
        cls.r, cls.z = window_edges(cls.g, np.linspace(0.,.02,157), np.linspace(-.01,.01,143))

    def test_air_energy_basis_and_zero_turn_trace(self):
        from planar_magnetics_reaction import responses, _air_operator
        for box in (None, (27.,26.,15.)):
            with self.subTest(box=box):
                d, ref, modes = responses(self.g, 'standard', self.r, self.z, box=box)
                grid, number, a = _air_operator(self.g, 'standard', 0., box)
                self.assertGreater(len(modes), 1)
                v = np.column_stack([m.values[number >= 0] for m in modes])
                np.testing.assert_allclose(v.T @ (a @ v), np.eye(len(modes)), atol=2.e-12)
                np.testing.assert_allclose(d.sum(axis=0), 0., atol=1.e-10)
                self.assertGreater(np.linalg.norm(d), 1.)
                self.assertAlmostEqual(ref.sum(), 1.)
                self.assertTrue(np.all(ref >= 0.))
                for m in modes:
                    self.assertFalse(m.values.flags.writeable)
                    np.testing.assert_array_equal(m.values[number < 0], 0.)

    def test_mean_boundary_by_finite_difference(self):
        from unittest.mock import patch
        from planar_magnetics_reaction import responses
        from planar_magnetics_air_return import window_potential, _angular_mean
        from planar_magnetics_core_flux import joint_midplane_mm
        from planar_magnetics_return import return_source
        g, r, z = self.g, self.r, self.z
        d, ref, modes = responses(g, "standard", r, z)
        joint = joint_midplane_mm(g)
        v = np.linspace(-.00001,.000013,len(modes))
        def perturbed(geometry, mesh, x, y, **kwargs):
            base = window_potential(geometry, mesh, x, y, **kwargs)
            delta = sum(q*_angular_mean(m, mesh, x, abs(y-joint)) for m,q in zip(modes,v))
            return base + np.sign(y-joint)*delta
        base = return_source(g, "standard", r, z)[0]
        with patch('planar_magnetics_air_return.window_potential', perturbed):
            moved = return_source(g, "standard", r, z)[0]
        np.testing.assert_allclose(moved-base, d @ v, rtol=1.e-10, atol=2.e-14)

    def test_box_substitution_against_independent_fixed_boundary_solve(self):
        from unittest.mock import patch
        from planar_magnetics_coupled import _meridian, _grid, _relax
        from planar_magnetics_reaction import responses
        from planar_magnetics_return import return_source
        g = self.g
        r,z = _grid(g,"standard",3,"standard")
        re = r[(r*1000>=g.foil_inner_mm-1.e-9) & (r*1000<=g.foil_outer_mm+1.e-9)]
        profile = np.diff(np.log(re))/np.log(re[-1]/re[0])
        n = len(g.foil_z_mm)
        slices = [slice(3*k,3*k+3) for k in range(n)]
        args = g, "standard", "standard", (r,z), [profile[:,None]]*n, slices, 3
        box = (27.,26.,15.)
        shared, direct = {}, {}
        matrix,spacers,change = _meridian(*args, box=box, reactions=shared)
        with patch("planar_magnetics_coupled.return_source",
                   return_value=return_source(g,"standard",r,z,box=box)), \
                patch("planar_magnetics_reaction.responses",
                      return_value=responses(g,"standard",r,z,box=box)):
            other,energy,_ = _meridian(*args, reactions=direct)
        _relax(matrix, shared[False][1], sign=1.)
        _relax(matrix, shared[True][1])
        matrix[::3] += change
        matrix[:,::3] += change[:,None]
        self.assertGreater(np.linalg.norm(shared[True][1]),1.e-9)
        np.testing.assert_allclose(matrix,other,rtol=1.e-10,atol=1.e-18)
        drive = np.exp(1j*np.arange(n*3)[:,None] * [.3,.7])
        np.testing.assert_allclose(spacers(drive, True),energy(drive),atol=1.e-17)

    def test_elimination_matches_explicit_air_energy_and_replacing_box(self):
        from planar_magnetics_coupled import _relax
        rng = np.random.default_rng(729)
        w, v = rng.normal(size=(8,293)), rng.normal(size=(6,293))
        base = np.eye(w.shape[1])*500
        updated = base.copy()
        _relax(updated, w)
        np.testing.assert_allclose(updated, updated.T, atol=1.e-13)
        i = rng.normal(size=len(base)) + 1j*rng.normal(size=len(base))
        q = w @ i
        joint = np.block([[base, -w.T],[-w, np.eye(len(w))]])
        drive = np.r_[i,q]
        np.testing.assert_allclose((joint@drive)[len(i):], 0., atol=1.e-12)
        np.testing.assert_allclose(i.conj()@updated@i, drive.conj()@joint@drive)
        _relax(updated, w, sign=1.)
        _relax(updated, v)
        np.testing.assert_allclose(updated, base-v.T@v, atol=1.e-13)


if __name__ == "__main__":
    unittest.main()
