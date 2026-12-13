"""Electrical and spatial checks for the finite horseshoe winding-loss model."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


def _zones(report):
    return {
        key: np.asarray(matrix) + 1j * np.asarray(report["sheet_zones_imag_ohm"][key])
        for key, matrix in report["sheet_zones_ohm"].items()
    }


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class HorseshoeFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = load_design(TRANSFORMER)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                               pm.Winding("S1", "secondary", 1, 2)])
        stack = replace(base.stack, layer_windings=["P1", "S1", "-", "P1", "S1"],
                        layer_turns=[1, 1, None, 2, 1])
        cls.design = replace(base, plan=plan, stack=stack, gap_mm=0., adhesive_um=0.)
        cls.ac = cls.design.matrix(500, solver="horseshoe", include_top_feed=True)

    def test_sheet_modes_conserve_current_at_individual_barrels(self):
        from planar_magnetics_sheet_mesh import sheet_basis, sheet_pitch_mm

        geom = self.design.geometry
        placements, _, _ = pm.assemble_stack3d(geom, self.design.plan, self.design.stack)
        foil = placements[0]
        pitch = sheet_pitch_mm(geom, "standard")
        grid, jx, jy = sheet_basis(geom, foil, pitch)
        # Divergence times grid spacing is current out of each grid node.
        out = (jx - np.roll(jx, 1, axis=1) + jy - np.roll(jy, 1, axis=0)) * (pitch / 1000)
        x, y = np.meshgrid(grid, grid)
        sites = []
        contact_nodes = np.zeros(x.shape, dtype=bool)
        for side in (-1, 1):
            net = np.zeros(jx.shape[-1])
            angle = foil.rot_deg + 90. + side * pm.via_pitch_deg(geom)
            for cx, cy, r in pm._site_barrels(geom, angle):
                nodes = (x - cx)**2 + (y - cy)**2 <= r*r
                contact_nodes |= nodes
                net += out[nodes].sum(axis=0)
            sites.append(net)
        np.testing.assert_allclose(out[~contact_nodes], 0., atol=3e-6)
        np.testing.assert_allclose([v[0] for v in sites], [1., -1.], atol=3e-6)
        np.testing.assert_allclose(np.asarray(sites)[:, 1:], 0., atol=3e-6)

    def test_reciprocal_passive_matrix_and_closed_spatial_power(self):
        # The mirror windows sample copper already contained in a main zone.
        # Check the matrices themselves so complex drives with different port
        # phases have to conserve the physical power too.
        for report in (self.ac, self.ac["maxwell_top_board"]):
            with self.subTest(feed=report["terminal_feed"]):
                total = np.asarray(report["R_ohm"])
                np.testing.assert_allclose(total, total.T, rtol=0., atol=1e-10)
                self.assertGreater(np.linalg.eigvalsh(total).min(), 0.)
                zones = _zones(report)
                foil = (np.asarray(report["foil_regions_ohm"])
                        + 1j * np.asarray(report["foil_regions_imag_ohm"]))
                np.testing.assert_allclose(zones["opposite"] + zones["facing"] + zones["tips"],
                                           foil, rtol=1e-7, atol=1e-10)
                for name, gram in zones.items():
                    self.assertEqual(gram.shape, (4, 2, 2), name)
                    np.testing.assert_allclose(gram, gram.conj().swapaxes(1, 2), atol=1e-10)
                    self.assertGreaterEqual(np.linalg.eigvalsh(gram).min(), -1e-10, name)
                for patch, surrounding in (("mirror_minus", "opposite"), ("mirror_plus", "facing")):
                    self.assertGreater(np.trace(zones[patch].sum(axis=0)).real, 0., patch)
                    self.assertGreaterEqual(np.linalg.eigvalsh(zones[surrounding] - zones[patch]).min(),
                                            -1e-10, patch)
                barrels = sum(np.asarray(report["via_regions_ohm"][name])
                              + 1j * np.asarray(report["via_regions_imag_ohm"][name])
                              for name in report["names"])
                np.testing.assert_allclose(foil.sum(axis=0) + barrels, total, atol=1e-9)

    def test_series_parallel_network_preserves_turn_current(self):
        for report in (self.ac, self.ac["maxwell_top_board"]):
            self.assertEqual(report["active_layer_indices"], [0, 1, 3, 4])
            currents = np.asarray(report["sheet_current_real"]) + 1j*np.asarray(report["sheet_current_imag"])
            np.testing.assert_allclose(currents[[0, 2]], [[1., 0.], [1., 0.]], atol=1e-10)
            np.testing.assert_allclose(currents[[1, 3]].sum(axis=0), [0., 1.], atol=1e-10)
            # Each open secondary foil can carry current although their sum is zero.
            self.assertGreater(abs(currents[1, 0]), 1e-6)

    def test_dc_limit_and_frequency_dependent_sharing(self):
        low = self.design.matrix(1e-4, solver="horseshoe")  # 0.1 Hz
        dc = np.diag([self.ac["R_dc_ohm"][name] for name in self.ac["names"]])
        np.testing.assert_allclose(low["R_ohm"], dc, rtol=2e-5, atol=1e-9)
        self.assertTrue(np.all(np.diag(self.ac["R_ohm"]) > np.diag(dc)))
        self.assertGreater(np.max(abs(np.asarray(low["sheet_current_real"])
                                      - self.ac["sheet_current_real"])), .001)

    def test_mirrored_stack_and_finer_spatial_mesh(self):
        mirrored = replace(self.design, plan=replace(self.design.plan, chirality="CCW"))
        reversed_sense = mirrored.matrix(500, solver="horseshoe")
        np.testing.assert_allclose(reversed_sense["R_ohm"], self.ac["R_ohm"], rtol=3e-4)
        for key in ("opposite", "facing", "tips"):
            np.testing.assert_allclose(_zones(reversed_sense)[key], _zones(self.ac)[key],
                                       rtol=1e-3, atol=6e-8)
        fine = self.design.matrix(500, solver="horseshoe", mesh="fine")
        self.assertGreater(fine["mesh_shape"][0], self.ac["mesh_shape"][0])
        np.testing.assert_allclose(fine["R_ohm"], self.ac["R_ohm"], rtol=.04, atol=1e-8)
        # The end regions are smaller than the annular body. Their sensitivity
        # to rasterized contact boundaries is greater than that of a port total.
        np.testing.assert_allclose(np.diag(_zones(fine)["tips"].sum(axis=0)),
                                   np.diag(_zones(self.ac)["tips"].sum(axis=0)), rtol=.12)

    def test_gap_and_terminal_contact_geometry_change_solution(self):
        gapped = replace(self.design, gap_mm=.25).matrix(500, solver="horseshoe")
        self.assertGreater(gapped["R_ohm"][0][0], self.ac["R_ohm"][0][0])
        self.assertLess(gapped["L_field_H"][0][0], self.ac["L_field_H"][0][0])
        # With one barrel per pad the entry pattern changes. Compare the
        # actual foil loss for a series sheet to exclude any change due solely
        # to the axial resistance of the vertical link.
        single = replace(self.design, geometry=replace(self.design.geometry, vias_per_site=1))
        adjusted = single.matrix(500, solver="horseshoe")
        old_tip = _zones(self.ac)["tips"][0, 0, 0].real
        new_tip = _zones(adjusted)["tips"][0, 0, 0].real
        self.assertGreater(abs(new_tip - old_tip), .001 * old_tip)


if __name__ == "__main__":
    unittest.main()
