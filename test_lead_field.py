"""Checks on the solid pin diffusion law, continuity and coupled heat."""
from types import SimpleNamespace
import importlib.util
import unittest

import numpy as np

import planar_magnetics_toolkit as pm


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Lead solve requires SciPy")
class LeadFieldTests(unittest.TestCase):
    def test_solid_wire_transport_and_dc(self):
        from planar_magnetics_fixture import _round_skin_factor
        from planar_magnetics_lead_field import _surface_z
        radius = .95
        rho = pm._rho_cu(100.)*.001
        for hz in (0., 1.e-6, 10.e3, 500.e3, 5.e6):
            z = _surface_z(radius, rho, hz)
            factor = z[0].real * radius*.001/(2*rho)
            expected = _round_skin_factor(radius/pm.skin_depth_mm(hz, 100.)) if hz else 1.
            self.assertAlmostEqual(factor, expected, places=10)
            self.assertTrue(np.all(z.real > 0))
            self.assertTrue(np.all(z.imag >= 0))
        np.testing.assert_allclose(_surface_z(radius, rho, 0.)*radius*.001/rho, [2., 4., 6.])

    def test_round_pins_have_reciprocal_impedance_and_open_winding_loss(self):
        from scipy import sparse
        from planar_magnetics_lead_field import LeadFixture, couple_pins
        from planar_magnetics_plating import Panel, _wall_fields
        from planar_magnetics_sheet_field import _condense
        contacts = (("P", "in", -4., 0., 0.), ("P", "out", 4., 0., 0.),
                    ("S", "in", -2., 3., 3.), ("S", "out", 2., 3., 3.))
        pins = tuple(Panel((x, y), (w, True), lo, hi)
                     for w, _, x, y, _ in contacts for lo, hi in ((1., 2.), (2., 6.)))
        fixture = LeadFixture(pins, .7, contacts, -5., 6., 12)
        vias = tuple(Panel((x, y), (w, True), 0., 1.) for w, _, x, y, _ in contacts)
        fields = (*_wall_fields(pins, .7, 12), np.zeros((3*len(pins), 2)))
        foils = [SimpleNamespace(winding=w, turn=1) for w in ("P", "S")]
        axial = np.zeros((12, 2))
        axial[::3] = [[1, 0], [-1, 0], [0, 1], [0, -1]]
        faces = {v.center: sparse.csr_matrix(m) for v, m in zip(vias, axial.reshape(-1, 3, 2))}
        via_l, _ = _wall_fields(vias, .2, 12)
        def assemble(coupling):
            return couple_pins(fixture, coupling, foils, vias, .2, np.arange(2),
                               sparse.csr_matrix(axial), sparse.csr_matrix(axial.shape),
                               sparse.eye(2), np.eye(2)*.001, axial.T @ via_l @ axial,
                               pm._rho_cu(100.)*.001, 500.e3, top_faces=faces)
        transform, r, l, heat, dc = assemble(fields)
        # A constant horizontal vector potential over a pin must drop
        # out when both faces are closed. No bottom dipole in this fixture.
        end = 1.e-9*np.tile([0., 2., -3.], (len(contacts), 1))
        uniform = np.repeat(end, 2, axis=0).reshape(-1, 1)*np.ones((1, 2))
        corrected = assemble((*fields[:2], uniform, end))
        np.testing.assert_allclose(corrected[2], l, rtol=0., atol=1.e-23)
        np.testing.assert_allclose(r, r.T, atol=1.e-15)
        np.testing.assert_allclose(l, l.T, atol=1.e-15)
        z = r + 2j*np.pi*500.e3*l
        response = _condense(z, np.arange(2), np.arange(2, len(z)))
        port = z[:2] @ response
        np.testing.assert_allclose(port, port.T, atol=1.e-14)
        np.testing.assert_allclose(transform @ response, np.eye(2))
        self.assertTrue(np.all(np.linalg.eigvalsh(l) > 0.))
        grams = heat(response)
        self.assertGreater(grams["P"][1, 1].real, 0.)
        self.assertGreater(grams["S"][0, 0].real, 0.)
        np.testing.assert_allclose(sum(grams.values()) + np.eye(2)*.001, port.real, atol=1.e-14)
        wire_dc = pm._rho_cu(100.) * 5/(np.pi*.7**2)
        dc_map = _condense(dc, np.arange(2), np.arange(2, len(dc)))
        np.testing.assert_allclose(dc[:2] @ dc_map, np.eye(2)*(.001+2*wire_dc))
        np.testing.assert_allclose(sum(heat(dc_map, dc=True).values()), np.eye(2)*2*wire_dc)

    def test_coupled_fixture_partition_with_complex_drive(self):
        from planar_magnetics_comparison import compare
        from planar_magnetics_field_network import _split_fixture
        names = ("P", "S")
        probe = np.array([[.00025, .00002j], [-.00002j, .00005]])
        full = np.eye(2)*.001
        wall = dict(names=names, turns=dict(P=1, S=1), temp_C=80., f_hz=500.e3, solver="plated",
                    mesh="standard", sheet_current_real=np.eye(2), sheet_current_imag=np.zeros((2, 2)),
                    R_dc_ohm=dict.fromkeys(names, .001), R_ohm=2*full,
                    fixture_R_dc_ohm=dict.fromkeys(names, .0001),
                    regions_ohm=dict.fromkeys(names, full),
                    regions_imag_ohm=dict.fromkeys(names, np.zeros((2, 2))),
                    fixture_regions_ohm=dict.fromkeys(names, probe.real),
                    fixture_regions_imag_ohm=dict.fromkeys(names, probe.imag))
        _split_fixture(wall)
        self.assertNotIn("L_field_H", wall["board"])
        amps = {"P": 1., "S": 1j}
        heat = pm.matrix_copper_loss(wall["board"], amps)
        expected = (full-probe)
        self.assertAlmostEqual(heat["P_W"], 2.*np.vdot([1., 1j], expected @ [1., 1j]).real)
        self.assertAlmostEqual(sum(t[1] for t in heat["terms"]), heat["P_W"])
        self.assertAlmostEqual(sum(t["P_W"] for t in heat["windings"].values()), heat["P_W"])
        measured = compare(wall, "boundary", (0., 1.))
        np.testing.assert_allclose(measured["fixture_mw"], [.05, .05])


if __name__ == "__main__":
    unittest.main()
