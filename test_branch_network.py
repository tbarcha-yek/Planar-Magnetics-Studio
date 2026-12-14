"""Checks on the foil coordinates shared by the winding and RLC solvers."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
from planar_magnetics_field_network import _winding_network
import planar_magnetics_toolkit as pm


def _solve_without_shunts(report, z):
    """Independent nodal solve with one unit terminal drive per column."""
    turns = report["branch"]["turns"]
    nodes = [(name, k) for name in report["names"] for k in range(report["turns"][name])]
    # Each winding's final junction is its own voltage reference.
    incidence = np.zeros((len(nodes), len(turns)))
    for column, (name, turn) in enumerate(turns):
        incidence[nodes.index((name, turn - 1)), column] = 1
        if turn < report["turns"][name]:
            incidence[nodes.index((name, turn)), column] = -1
    inputs = [nodes.index((name, 0)) for name in report["names"]]
    y = np.linalg.solve(z, incidence.T)
    v = np.linalg.solve(incidence @ y, np.eye(len(nodes))[:, inputs])
    return y @ v, v[inputs]


class BranchNetworkTests(unittest.TestCase):
    def check_branch(self, report):
        branch = report["branch"]
        self.assertEqual(branch["layer_indices"], tuple(report["active_layer_indices"]))
        z, dc = branch["Z_ohm"], branch["dc_ohm"]
        self.assertTrue(np.isrealobj(dc))
        np.testing.assert_allclose(z, z.T, atol=1e-11)
        np.testing.assert_allclose(dc, dc.T, atol=1e-11)
        for part in (z.real, z.imag, dc):
            self.assertGreater(np.linalg.eigvalsh(part).min(), 0.)

        # A displacement current can make adjacent turns carry different
        # currents. Check the full power identity on the independent basis.
        regions = branch["regions_ohm"]
        np.testing.assert_allclose(sum(regions.values()), (z + z.conj().T) / 2, atol=1e-10)
        i, port = _solve_without_shunts(report, z)
        expected_i = np.array(report["sheet_current_real"]) + 1j*np.array(report["sheet_current_imag"])
        expected_z = np.array(report["R_ohm"]) + 2j*np.pi*report["f_hz"]*np.array(report["L_field_H"])
        np.testing.assert_allclose(i, expected_i, rtol=1e-8, atol=1e-10)
        np.testing.assert_allclose(port, expected_z, rtol=1e-8, atol=1e-10)
        _, dc_port = _solve_without_shunts(report, dc)
        np.testing.assert_allclose(dc_port, np.diag([report["R_dc_ohm"][n] for n in report["names"]]),
                                   rtol=1e-9, atol=1e-12)
        for name in report["names"]:
            gram = regions[name]
            np.testing.assert_allclose(gram, gram.conj().T, atol=1e-12)
            self.assertGreaterEqual(np.linalg.eigvalsh(gram).min(), -1e-11)
            expected = np.array(report["regions_ohm"][name]) + 1j*np.array(report["regions_imag_ohm"][name])
            np.testing.assert_allclose(i.conj().T @ gram @ i, expected, rtol=1e-8, atol=1e-10)

    def test_series_link_shunt_is_referenced_to_its_upper_tap(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 2)])
        placements = [pm.CoilPlacement(i, "P1", i+1, 0., z) for i, z in enumerate((2., 0.))]
        link = _winding_network(plan, placements, 2.)[3]["P1"]
        # If a shunt diverts all current at the upper tap, the link is idle.
        np.testing.assert_array_equal(link, [[0., 0.], [0., 2.]])

    def test_multilayer_turns_keep_their_physical_order(self):
        design = load_design(TRANSFORMER)
        report = design.matrix(500, "layers", include_top_feed=True, R_turn_dc=.003)
        self.assertEqual(report["branch"]["turns"],
                         tuple(zip(design.stack.layer_windings, design.stack.layer_turns)))
        self.check_branch(report)
        self.check_branch(report["maxwell_top_board"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Field models require SciPy")
    def test_gapped_parallel_secondary_and_blank_layer(self):
        base = load_design(INDUCTOR)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                              pm.Winding("S1", "secondary", 1, 2)])
        stack = replace(base.stack, layer_windings=["P1", "S1", "-", "P1", "S1"],
                        layer_turns=[1, 1, None, 2, 1])
        design = replace(base, plan=plan, stack=stack)
        for solver in ("coupled", "horseshoe", "2d", "rings"):
            with self.subTest(solver=solver):
                report = design.matrix(500, solver, include_top_feed=solver != "rings")
                self.assertEqual(report["branch"]["layer_indices"], (0, 1, 3, 4))
                self.assertEqual(report["branch"]["turns"],
                                 (("P1", 1), ("S1", 1), ("P1", 2), ("S1", 1)))
                self.check_branch(report)
                if solver != "rings":
                    self.check_branch(report["maxwell_top_board"])


if __name__ == "__main__":
    unittest.main()
