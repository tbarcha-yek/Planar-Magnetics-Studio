"""Exercise through-thickness closure on a gapped ER23 with one blank layer."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, load_design
import planar_magnetics_toolkit as pm


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Sheet basis requires SciPy")
class EdgeClosureTests(unittest.TestCase):
    def test_conservation_in_every_cut_cell_and_no_power_beyond_copper(self):
        from planar_magnetics_coupled import _depth
        from planar_magnetics_sheet_mesh import (_copper_nodes, _outer_radius, contact_fractions,
                                                  sheet_pitch_mm)
        from planar_magnetics_transverse import edge_patterns, primitive_matrix

        d = replace(load_design(INDUCTOR).geometry, vias_per_site=1)
        angle, chi = 27., -1
        pitch_mm = sheet_pitch_mm(d)
        h = pitch_mm * .001
        extent = int(np.ceil(_outer_radius(d)/pitch_mm)) + 2
        coords = np.arange(-extent, extent + 1)*pitch_mm
        mask, electrode, holes = _copper_nodes(d, coords, pitch_mm, angle, chi)
        self.assertEqual(len(holes), 2)
        active = mask & (electrode < 0)
        fractions = contact_fractions(d, angle, coords, pitch_mm, chi)
        gx, gy, div = edge_patterns(d, angle, coords, h, active, "standard", fractions)

        # No mode may consume power on a bond through the slit or into a
        # barrel. Both bond endpoints and the intervening span must be foil.
        for g, axis, span in ((gx, 1, fractions[0]), (gy, 0, fractions[1])):
            inside = active & np.roll(active, -1, axis=axis) & (span >= 1. - 1.e-12)
            self.assertEqual(np.sum(g[~inside]**2), 0.)
        self.assertEqual(np.sum(div[~active]**2), 0.)
        self.assertGreater(np.sum(div[active]**2), 0.)

        # Integrate in-plane bond flux over a partial depth and add the
        # Jz flux across its two bounding faces. Use non-periodic differences
        # and independent quadrature so a sign or pitch error is observable.
        order = 4
        lo, hi = .14, .72
        nodes, weights = np.polynomial.legendre.leggauss(order)
        u = lo + .5*(hi-lo)*(1.+nodes)
        integrals = .5*(hi-lo)*weights @ _depth(u, order)[:, 1:]
        faces = _depth(np.array([lo, hi]), order+1) @ primitive_matrix(order)
        outward = h*(np.diff(gx, axis=1, prepend=0.) + np.diff(gy, axis=0, prepend=0.))
        for width, jump in zip(integrals, faces[1]-faces[0]):
            vertical = -div*h**2*jump
            np.testing.assert_allclose(outward*width + vertical, 0., atol=1.e-13)
            np.testing.assert_allclose(vertical.sum(axis=(0, 1)), 0., atol=1.e-12)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Coupled field solves require SciPy")
class TransversePortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One turn per port and no external leads. The branch impedance is
        # directly observable, and the total loss must all be in two foils.
        base = load_design(INDUCTOR, gap_mm=.15)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                               pm.Winding("S1", "secondary", 1)],
                              chirality="CCW")
        stack = replace(base.stack, layer_windings=["P1", pm.BLANK_LAYER, "S1"],
                        layer_turns=[1, None, 1])
        d = replace(base, geometry=replace(base.geometry, vias_per_site=1),
                    plan=plan, stack=stack)
        cls.reports = {solver: d.matrix(500, solver) for solver in ("coupled", "plated")}

    def test_passive_reciprocal_impedance_and_regional_heat(self):
        for solver, m in self.reports.items():
            with self.subTest(solver=solver):
                z = m["branch"]["Z_ohm"]
                r = np.asarray(m["R_ohm"])
                l = np.asarray(m["L_field_H"])
                dc = np.diag([m["R_dc_ohm"][n] for n in m["names"]])
                np.testing.assert_allclose(z, z.T, atol=1.e-11, rtol=0.)
                np.testing.assert_allclose(z.real, r, atol=1.e-11, rtol=0.)
                np.testing.assert_allclose(z.imag, 2*np.pi*m["f_hz"]*l, atol=1.e-11, rtol=0.)
                self.assertGreater(np.linalg.eigvalsh(l).min(), 0.)
                self.assertGreater(np.linalg.eigvalsh(r - dc).min(), -1.e-12)
                forms = np.asarray(m["foil_regions_ohm"]) + 1j*np.asarray(m["foil_regions_imag_ohm"])
                for q in forms:
                    np.testing.assert_allclose(q, q.conj().T, atol=1.e-12, rtol=0.)
                    self.assertGreaterEqual(np.linalg.eigvalsh(q).min(), -1.e-12)
                np.testing.assert_allclose(forms.sum(axis=0), z.real, atol=1.e-11, rtol=0.)

    def test_through_thickness_heat_is_a_subset_for_every_drive(self):
        for solver, m in self.reports.items():
            with self.subTest(solver=solver):
                modes = m["model_parts"]["transverse_modes"]
                self.assertEqual(len(modes), 2)
                self.assertGreater(min(modes), 0)
                self.assertEqual(tuple(m["transverse_owners"]), ("P1", "S1"))
                normal = np.asarray(m["transverse_ohm"]) + 1j*np.asarray(m["transverse_imag_ohm"])
                total = np.asarray(m["foil_regions_ohm"]) + 1j*np.asarray(m["foil_regions_imag_ohm"])
                self.assertEqual(normal.shape, (2, 2, 2))
                np.testing.assert_allclose(normal, m["branch"]["transverse_ohm"],
                                           atol=1.e-14, rtol=1.e-10)
                for q in (normal, total - normal):
                    np.testing.assert_allclose(q, q.conj().swapaxes(1, 2), atol=1.e-14, rtol=0.)
                    self.assertGreaterEqual(np.linalg.eigvalsh(q).min(), -1.e-13)

    def test_complex_drive_and_zone_accounting(self):
        # Use both relative phases. Imaginary skew terms can transfer
        # dissipation between layers even though total power is unchanged.
        for solver, m in self.reports.items():
            for amps in ([.75, .3j], [.75, -.3j], [1., -1.], [0., 1.]):
                with self.subTest(solver=solver, amps=amps):
                    drive = dict(zip(m["names"], amps))
                    power = pm.matrix_copper_loss(m, drive)
                    profile = pm.stackup_field_profile(m, drive)
                    voltage = m["branch"]["Z_ohm"] @ amps
                    expected = np.vdot(amps, voltage).real
                    self.assertAlmostEqual(power["P_W"], expected, places=11)
                    self.assertEqual([s["layer"] for s in profile["foils"]], [1, 3])
                    self.assertAlmostEqual(sum(s["P_W"] for s in profile["foils"]),
                                           expected, places=11)
                    through = [np.vdot(amps, q @ amps).real for q in m["branch"]["transverse_ohm"]]
                    self.assertAlmostEqual(power["P_z_W"], sum(through), places=13)
                    self.assertAlmostEqual(profile["P_z_W"], sum(through), places=13)
                    for name, foil, pz in zip(m["names"], profile["foils"], through):
                        self.assertAlmostEqual(foil["I_A"], drive[name], places=11)
                        self.assertAlmostEqual(foil["P_W"], power["windings"][name]["P_W"],
                                               places=11)
                        self.assertAlmostEqual(foil["P_z_W"], pz, places=13)
                        self.assertAlmostEqual(power["windings"][name]["P_z_W"], pz, places=13)
                        zones = foil["zone_loss_W"]
                        parts = [zones[k] for k in ("opposite", "facing", "tips")]
                        self.assertGreaterEqual(min(parts), -1.e-12)
                        self.assertAlmostEqual(sum(parts), foil["P_W"], places=11)

    def test_secondary_only_changes_heat_without_primary_transport(self):
        # Studio 7.26.0 Standard at 100 °C gave the following P1 heat in W
        # at 500 kHz with 1 A RMS on S1, and DC ohms per turn.
        old = {"coupled": (.00350098247747, .00358632951423),
               "plated": (.00365610049770, .00357324614896)}
        for solver, m in self.reports.items():
            with self.subTest(solver=solver):
                p_old, r_dc = old[solver]
                # The added in-plane patterns have zero depth average.
                # They cannot carry transport current or lower the DC loss.
                np.testing.assert_allclose(list(m["R_dc_ohm"].values()), r_dc,
                                           rtol=0., atol=1.e-10)
                p1 = pm.stackup_field_profile(m, {"P1": 0., "S1": 1.})["foils"][0]
                self.assertEqual(p1["I_A"], 0j)
                self.assertGreater(p1["P_z_W"], 0.)
                self.assertLess(p1["P_z_W"], p1["P_W"])
                # Edge closure also redistributes the in-plane current.
                self.assertGreater(abs(p1["P_W"] - p1["P_z_W"] - p_old), 1.e-8)


if __name__ == "__main__":
    unittest.main()
