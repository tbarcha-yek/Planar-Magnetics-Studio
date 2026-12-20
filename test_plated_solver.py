"""Integration checks for finite wall contacts and the shared foil/RLC network."""
from dataclasses import replace
import importlib.util
import unittest
from unittest.mock import patch

import numpy as np

from benchmark_winding_field import load_design, TRANSFORMER
import planar_magnetics_toolkit as pm


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class PlatedIntegrationTests(unittest.TestCase):
    def test_geometry_guard(self):
        base = load_design(TRANSFORMER)
        solid = replace(base, geometry=replace(base.geometry, via_drill_mm=None))
        with self.assertRaisesRegex(ValueError, "drilled vias"):
            solid.matrix(500, "plated")

    def test_ccw_floating_link_blank_layer_and_unequal_currents(self):
        from planar_magnetics_rlc import solve_rlc
        from planar_magnetics_rlc_caps import layer_network

        base = load_design(TRANSFORMER)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                               pm.Winding("S1", "secondary", 1, 2)],
                              chirality="CCW")
        stack = replace(base.stack, layer_windings=["P1", "S1", "-", "S1", "P1"],
                        layer_turns=[1, 1, None, 1, 2])
        design = replace(base, geometry=replace(base.geometry, vias_per_site=2),
                         plan=plan, stack=stack, gap_mm=.15)
        with patch.object(pm, "VIA_ENTRY_FACTOR", np.nan):
            device = design.matrix(500, "plated", include_top_feed=True)
            low = design.matrix(1.e-6, "plated", terminal_feed="maxwell_top")
        pcb = device["maxwell_top_board"]
        self.assertEqual(device["solver"], "plated")
        self.assertIn("device terminals", device["model_warning"])
        for plane in (pcb, pcb["maxwell_boundary"], low):
            self.assertEqual(plane["model_warning"], "")
        self.assertTrue(pcb["terminal_via_regions_ohm"])
        self.assertLess(device["R_dc_ohm"]["S1"], pcb["R_dc_ohm"]["S1"])
        np.testing.assert_allclose(low["R_ohm"], np.diag(list(pcb["R_dc_ohm"].values())),
                                   atol=1.e-12)
        # A coupled wall solve includes the terminal barrels only once.
        # The internal PCB heat is a subset of this solve, while the
        # standalone top-fed report remains a separate reference plane.
        wall = pcb["maxwell_boundary"]
        dc_wall = low["maxwell_boundary"]
        for reduced in (dc_wall, dc_wall["board"]):
            np.testing.assert_allclose(reduced["R_ohm"],
                                       np.diag(list(reduced["R_dc_ohm"].values())), atol=1.e-12)
        self.assertNotIn("fixture_R_ohm", pcb)
        self.assertNotIn("L_field_H", wall["board"])
        self.assertFalse(np.allclose(wall["board"]["R_ohm"], pcb["R_ohm"]))
        branch = wall["branch"]
        np.testing.assert_allclose(sum(branch["regions_ohm"].values()), branch["Z_ohm"].real,
                                   atol=1.e-11)
        for amps in ([1., 0.], [0., 1.], [1.+.2j, -.8j]):
            drive = dict(zip(wall["names"], amps))
            whole = pm.matrix_copper_loss(wall, drive)
            board_only = pm.matrix_copper_loss(wall["board"], drive)
            for name in drive:
                gram = (np.asarray(wall["fixture_regions_ohm"][name]) +
                        1j*np.asarray(wall["fixture_regions_imag_ohm"][name]))
                leads = np.vdot(amps, gram @ amps).real
                self.assertGreater(leads, 0.)
                self.assertAlmostEqual(whole["windings"][name]["P_W"],
                                       board_only["windings"][name]["P_W"]+leads, places=12)
            self.assertAlmostEqual(board_only["P_W"],
                                   sum(w["P_W"] for w in board_only["windings"].values()), places=12)
        caps = layer_network(design.geometry, plan, stack, design.core,
                             gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)
        for report in (device, pcb):
            branch = report["branch"]
            z = branch["Z_ohm"]
            np.testing.assert_allclose(z, z.T, atol=1.e-11)
            for a in (z.real, z.imag, branch["dc_ohm"]):
                self.assertGreater(np.linalg.eigvalsh(a).min(), 0.)
            np.testing.assert_allclose(sum(branch["regions_ohm"].values()), z.real, atol=1.e-11)
            for gram in branch["regions_ohm"].values():
                self.assertGreaterEqual(np.linalg.eigvalsh(gram).min(), -1.e-12)
            for name, gaps in branch["between_levels_ohm"].items():
                self.assertGreaterEqual(np.linalg.eigvalsh(gaps).min(), -1.e-12)
                mask = np.array([w == name for w, _ in branch["turns"]])
                sheets = sum(branch["sheet_zones_ohm"][k][mask].sum(axis=0)
                             for k in ("tips", "opposite", "facing"))
                other = branch["regions_ohm"][name] - sheets - gaps
                self.assertGreaterEqual(np.linalg.eigvalsh(other).min(), -1.e-12)
            drive = {"P1": .75+.1j, "S1": -.8j}
            power = pm.matrix_copper_loss(report, drive)
            full = solve_rlc(report, drive, caps)
            self.assertLess(abs(full["P_residual_W"]), 1.e-10)
            bare = solve_rlc(report, drive, None)
            self.assertAlmostEqual(bare["P_W"], power["P_W"], places=10)
            for name in drive:
                self.assertAlmostEqual(bare["windings"][name]["P_W"],
                                       power["windings"][name]["P_W"], places=10)


if __name__ == "__main__":
    unittest.main()
