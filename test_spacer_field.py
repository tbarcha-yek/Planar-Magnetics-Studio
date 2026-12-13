"""Independent checks on the 2D dielectric-window energy integral."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
from planar_magnetics_field import _MU0, _mirror_radial_fractions, _spacer_inductances, solve_foils
from planar_magnetics_field_geometry import build_geometry
import planar_magnetics_toolkit as pm


class SpacerEnergyTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
    def test_mirror_patch_weights_integrate_cartesian_probe(self):
        from scipy.integrate import dblquad
        # dθ dr/r in polar coordinates is dx dy/(x² + y²).
        expected = dblquad(lambda y, x: 1 / (2*np.pi*(x*x+y*y)), 5., 6., 3., 4.)[0]
        for edges in (np.array([1., 4., 9.]), np.linspace(3., 10., 80)):
            w = _mirror_radial_fractions(edges)
            self.assertAlmostEqual(w @ np.diff(np.log(edges)), expected, places=13)

    def test_uniform_flux_integrates_to_field_energy_times_annular_volume(self):
        # With u = r² Bz/2 the axial flux density is uniform. The two complex
        # source fields also produce a Hermitian, phase-sensitive cross term.
        r_edges = np.array([.001, .002, .0027, .004, .005])
        z_edges = np.array([-.003, -.002, -.0015, 0., .0005, .0018, .003])
        r, z = .5 * (r_edges[1:] + r_edges[:-1]), .5 * (z_edges[1:] + z_edges[:-1])
        amplitudes = np.array([.12 + .02j, -.09j])
        field = .5*r[:, None, None]**2 * np.ones((1, len(z), 1)) * amplitudes
        mu = np.full((len(r), len(z)), _MU0)
        spans = [(0., .0018), (-.002, 0.)]
        v = np.array([[2., .5j], [.1, -.8]])
        gram = _spacer_inductances(r_edges, z_edges, mu, spans, field, v)
        currents = np.array([-.3j, .4 + .25j])
        B = amplitudes @ v @ currents
        for (lo, hi), matrix in zip(spans, gram):
            volume = np.pi * (r_edges[-2]**2 - r_edges[1]**2) * (hi - lo)
            np.testing.assert_allclose(.5*np.vdot(currents, matrix @ currents),
                                       abs(B)**2 * volume / (2*_MU0), rtol=1e-12)

    def test_radial_flux_with_graded_material_partitions_faces_correctly(self):
        # u is linear in each material along z, with its slope proportional
        # to mu. Consequently H_r=-du/dz/(mu*r)=-1/r on both sides of each
        # material interface. FV uses midpoint quadrature in r for this flux.
        r_edges = np.array([1., 1.2, 1.45, 1.9, 2.])
        z_edges = np.array([0., .06, .2, .4, .45, .65, .85])
        r, dz = .5*(r_edges[:-1]+r_edges[1:]), np.diff(z_edges)
        permeability = np.array([3., 1., 7., 4., 2., 5.]) * _MU0
        mu = np.broadcast_to(permeability, (len(r), len(dz)))
        u = np.cumsum(dz * permeability) - .5*dz*permeability
        fields = np.broadcast_to(u[None, :, None], mu.shape+(1,))
        spans = [(.06, .2), (.2, .65)]
        gram = _spacer_inductances(r_edges, z_edges, mu, spans, fields, np.eye(1))
        factor = np.pi*np.sum(np.diff(r_edges)[1:-1]/r[1:-1])
        for (lo,hi), matrix in zip(spans, gram):
            select = (z_edges[:-1] >= lo) & (z_edges[1:] <= hi)
            energy = factor*np.sum(dz[select]*permeability[select])
            np.testing.assert_allclose(.5*matrix[0,0], energy, rtol=2e-13)

    def test_blank_layer_is_part_of_one_continuous_spacer(self):
        design = load_design(INDUCTOR)
        s = replace(design.stack, layer_windings=["-", "P1", "-", "P1", "-"])
        g = build_geometry(design.geometry, s, design.core, design.material)
        thick = pm.CU_WEIGHTS_UM[s.cu_weight] * .001
        self.assertEqual(len(g.spacer_z_mm), 1)
        lo, hi = g.spacer_z_mm[0]
        self.assertAlmostEqual(hi-lo, 2*s.dielectric_mm + thick)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "2D field requires SciPy")
    def test_spacer_energies_are_positive_and_bounded_by_terminal_energy(self):
        d = load_design(TRANSFORMER)
        g = build_geometry(d.geometry, d.stack, d.core, d.material)
        field = solve_foils(g, 500e3, pm._rho_cu(100.)*.001)
        mats = field.spacer_inductance_H
        self.assertEqual(mats.shape, (len(g.foil_z_mm)-1,) + field.impedance.shape)
        np.testing.assert_allclose(mats, mats.conj().transpose(0,2,1), atol=1e-19)
        self.assertGreater(np.linalg.eigvalsh(mats).min(), -1e-17)
        self.assertGreater(abs(mats.imag).max(), 1e-12)
        # Magnetic energy stored outside the spacer volumes is nonnegative.
        remainder = field.impedance.imag/(2*np.pi*500e3) - mats.sum(axis=0)
        self.assertGreater(np.linalg.eigvalsh(remainder).min(), -1e-15)
        self.assertFalse(mats.flags.writeable)


if __name__ == "__main__":
    unittest.main()
