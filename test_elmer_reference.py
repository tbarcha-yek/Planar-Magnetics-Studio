"""Analytical ring checks independent of the optional Elmer installation."""
from dataclasses import replace
from pathlib import Path
import unittest

import numpy as np

from planar_magnetics_elmer import Model
from planar_magnetics_elmer_reference import _return_path, layers


def pair():
    return Model(
        names=("P1", "S1"), labels=("L01", "L02"), ports=(0, 1), turns=(1, 1),
        frequency_hz=500e3, temperature_c=100., sigma=44.13e6, mu_r=3000.,
        inner_mm=4.475, outer_mm=9.525, foil_z_mm=((.1, .17), (-.17, -.1)),
        pole_mm=4., return_mm=10.1, shell_mm=11.6, window_mm=(-1.6, 1.6),
        extent_mm=(-3.6, 3.6), pole_gap_mm=(0., 0.), leg_gap_mm=(0., 0.))


class AnalyticalRingTests(unittest.TestCase):
    def test_balanced_pair_agrees_with_foil_diffusion_formula(self):
        m = pair()
        t = .07e-3
        x = t * np.sqrt(np.pi*m.frequency_hz*4e-7*np.pi*m.sigma)
        dc = 2*np.pi / (m.sigma*t*np.log(m.outer_mm/m.inner_mm))
        factor = x*(np.sinh(2*x) + np.sin(2*x))/(np.cosh(2*x) - np.cos(2*x))
        drive = np.array([1., -1.])
        for model in (m, replace(m, pole_gap_mm=(-.2, .2))):
            solution = layers(model)
            heat = (drive @ solution.grams @ drive).real / 2
            np.testing.assert_allclose(heat, dc*factor/2, rtol=1e-10)
        # No gap fringing in this reference. Opening a gap lowers
        # common-mode inductance without changing the balanced loss.
        self.assertLess(solution.impedance[0, 0].imag, layers(m).impedance[0, 0].imag)

    def test_closed_return_matches_numerical_flux_energy(self):
        # Directly integrate the two components of B squared in each
        # yoke for unit flux. The reluctance equals twice that energy.
        nodes, weights = np.polynomial.legendre.leggauss(24)

        def integral(f, lo, hi):
            return (hi-lo)/2 * sum(w*f(lo+(x+1)*(hi-lo)/2) for x, w in zip(nodes, weights))

        m = pair()
        a, b, c = np.array([m.pole_mm, m.return_mm, m.shell_mm]) * 1e-3
        h = (m.window_mm[1] - m.window_mm[0])*1e-3
        t = (m.extent_mm[1] - m.window_mm[1])*1e-3
        post = np.pi*a**2
        wall = np.pi*(c**2-b**2)

        def radial(r):
            flux = min(1., (r/a)**2, (c**2 - r**2)/(c**2 - b**2))
            br = flux / (2*np.pi*r*t)
            return 2*np.pi*r*t*br**2

        yoke = integral(radial, 0., a) + integral(radial, a, b) + integral(radial, b, c)
        yoke += integral(lambda z: (1-z/t)**2*(1/post + 1/wall), 0., t)
        reluctance = (2*yoke+h*(1/post+1/wall))/(4e-7*np.pi*m.mu_r)
        permeance, _ = _return_path(m, 0.)
        np.testing.assert_allclose(permeance, 1./reluctance, rtol=1e-12)

    def test_permeance_and_physical_gap_in_si(self):
        m = pair()
        heights = np.array([.4, 0., -.4])
        al, fractions = _return_path(m, heights)
        np.testing.assert_allclose(fractions + fractions[::-1], 1.)
        self.assertTrue(np.all(np.diff(fractions) > 0))
        gapped = replace(m, pole_gap_mm=(-.15, .15), leg_gap_mm=(-.02, .02))
        gap_al, _ = _return_path(gapped, heights)
        post = np.pi*(m.pole_mm*1e-3)**2
        shell = np.pi*(m.shell_mm**2 - m.return_mm**2)*1e-6
        change = (1.-1./m.mu_r)*(.3e-3/post + .04e-3/shell)/(4e-7*np.pi)
        np.testing.assert_allclose(1/gap_al - 1/al, change, rtol=1e-12)

    def test_complex_sharing_includes_open_winding_heat(self):
        m = replace(pair(), labels=("L01", "L02", "L04"), ports=(0, 1, 1),
                    turns=(1, 1, 1), foil_z_mm=((.1, .17), (-.17, -.1), (-.67, -.6)))
        result = layers(m)
        np.testing.assert_allclose(result.impedance, result.impedance.T, atol=1e-12)
        np.testing.assert_allclose(result.currents[1:].sum(axis=0), [0., 1.], atol=1e-10)
        self.assertGreater(np.abs(result.currents[1, 0]), 1e-6)
        self.assertGreater(result.grams[1:, 0, 0].real.sum(), 0.)
        drive = np.array([.3+.4j, -.9j])
        heat = drive.conj() @ result.grams @ drive
        self.assertTrue(np.all(heat.real >= 0.))
        np.testing.assert_allclose(heat.sum(), (drive.conj() @ result.impedance @ drive).real,
                                   rtol=1e-10, atol=1e-12)

    def test_x01_x02_balanced_blank_layer_invariant(self):
        # In 1D the three blank pitches in X02 add spacer energy at
        # 4 A-turns. The field inside each foil stays the same.
        from benchmark_winding_field import load_design
        from planar_magnetics_elmer_design import from_design

        folder = Path(__file__).resolve().parent / "examples" / "elmer"
        drive = np.array([1., -2.])
        heat, leakage = [], []
        for name in ("X01", "X02"):
            d = load_design(folder / (name + ".json"))
            m = from_design(d.geometry, d.plan, d.stack, d.core, d.material,
                            500e3, 100., d.gap_mm, d.adhesive_um)
            result = layers(m)
            heat.append(result.heat_mw(drive))
            leakage.append(drive @ result.impedance.imag @ drive / (2*np.pi*m.frequency_hz))
        np.testing.assert_allclose(heat[0], heat[1], rtol=1e-9)
        shape = 2*np.pi / np.log(m.outer_mm/m.inner_mm)
        extra = 4e-7*np.pi * shape * 4**2 * (3*197e-6)
        np.testing.assert_allclose(leakage[1]-leakage[0], extra, rtol=1e-9)

    def test_reject_variable_thickness(self):
        with self.assertRaisesRegex(ValueError, "common copper thickness"):
            layers(replace(pair(), foil_z_mm=((.1, .135), (-.17, -.1))))


if __name__ == "__main__":
    unittest.main()
