"""Run from the application directory with python -m unittest -v test_regressions."""
import copy
import unittest
import tempfile
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

import numpy as np

import planar_magnetics_toolkit as pm
import planar_magnetics_studio as studio


class EngineeringRegressionTests(unittest.TestCase):
    def setUp(self):
        self.core = studio.CORE_LIBRARY["ER23/3.6/13"]
        self.d = pm.derive(self.core, pm.Margins())
        self.plan = pm.WindingPlan("transformer", [
            pm.Winding("P1", "primary", 2), pm.Winding("S1", "secondary", 1)])
        self.stack = pm.Stackup(["P1", "S1", "P1"])

    def test_fdm_temperature_thickness_scaling_and_returned_arrays(self):
        r20, f20 = pm.turn_dcr_fdm(self.d, "2 oz", 20, .1, True)
        r100, f100 = pm.turn_dcr_fdm(self.d, "1 oz", 100, .1, True)
        ratio = 2 * (1 + pm.ALPHA_CU * 80)
        self.assertAlmostEqual(r100 / r20, ratio, places=11)
        self.assertAlmostEqual(f100["V_total_current"] * r100, 1, places=12)
        np.testing.assert_allclose(f20["K"] / ratio, f100["K"], equal_nan=True)
        f20["phi"].fill(7)
        _, repeat = pm.turn_dcr_fdm(self.d, "2 oz", 20, .1, True)
        self.assertLessEqual(np.nanmax(repeat["phi"]), 1.000000001)

    def test_fdm_independent_uniform_strip(self):
        # The raster nodes form a rectangular grid of series segments.
        # Equal rows conduct in parallel. Contact columns are equipotential.
        polygon = np.array([[-.01, -.01], [4.01, -.01], [4.01, 1.01],
                            [-.01, 1.01], [-.01, -.01]])
        r, fields = pm._solve_sheet_laplace(
            polygon, lambda x, y: x < .14, lambda x, y: x > 3.94,
            sigma_s=2., grid_mm=.1)
        width = fields["mask"].any(axis=1).sum()
        length = fields["mask"].any(axis=0).sum() - 1
        self.assertGreater(width, 1)
        self.assertAlmostEqual(r, length / (2 * width), places=11)

    def test_blank_has_separation_and_zero_copper_loss(self):
        no_blank = pm.Stackup(["P1", "P1", "S1"])
        with_blank = pm.Stackup(["P1", "-", "P1", "S1"])
        def matrix(stack):
            # counted from the top face: with the core return of v7.10.0 a blank
            # also moves the layers below it within the window
            return pm.ac_open_r_matrix(self.d, self.plan, stack, 1e6, core=self.core,
                                       R_turn_dc=.001, mmf_return="face")["R_ohm"]
        # Separating two series turns adds link-via DCR, but a blank cannot
        # generate another layer of eddy-current loss.
        a = np.asarray(matrix(no_blank))
        b = np.asarray(matrix(with_blank))
        def link(stack):
            return pm.winding_dcr(self.d, self.plan, stack, R_turn=.001)["windings"]["P1"]["R_link_vias"]
        b[0, 0] -= link(with_blank) - link(no_blank)
        np.testing.assert_allclose(a, b, rtol=1e-11, atol=1e-15)
        intact = pm.interface_capacitances(self.d, self.plan, no_blank, grid_mm=.2)
        widened = pm.interface_capacitances(self.d, self.plan, with_blank, grid_mm=.2)
        self.assertAlmostEqual(widened[0]["s_mm"], 2 * .127 + .070)
        self.assertLess(widened[0]["C_pF"], intact[0]["C_pF"])

    def test_parallel_palindrome_has_nonzero_link_loss(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 2, 2)])
        stack = pm.Stackup(["P1"] * 4, layer_turns=[1, 2, 2, 1])
        result = pm.winding_dcr(self.d, plan, stack, R_turn=.001)["windings"]["P1"]
        self.assertAlmostEqual(result["R_turns"], .001)
        self.assertGreater(result["R_link_vias"], 0)

    def test_mirror_geometry_and_capacitance(self):
        ccw = replace(self.plan, chirality="CCW")
        pa, va, _ = pm.assemble_stack3d(self.d, self.plan, self.stack)
        pb, vb, _ = pm.assemble_stack3d(self.d, ccw, self.stack)
        self.assertEqual([p.z_mm for p in pa], [p.z_mm for p in pb])
        for x, y in zip(va, vb):
            self.assertAlmostEqual((x.angle_deg + y.angle_deg - 180 + 180) % 360 - 180, 0.)
        c1 = pm.winding_capacitances(self.d, self.plan, self.stack, grid_mm=.2)
        c2 = pm.winding_capacitances(self.d, ccw, self.stack, grid_mm=.2)
        self.assertAlmostEqual(c1["C_iso_pF"], c2["C_iso_pF"], places=10)

    def test_open_matrix_balanced_energy(self):
        stack = pm.Stackup(["P1", "-", "S1", "P1"])
        calc = pm.ac_resistance(self.d, self.plan, stack, 350e3, 25,
                                core=self.core, R_turn_dc=.001)
        open_r = pm.ac_open_r_matrix(self.d, self.plan, stack, 350e3, 25,
                                     core=self.core, R_turn_dc=.001, solver="1d")
        r = np.asarray(open_r["R_ohm"])
        c = pm.balance_vector(self.plan)
        loss = sum(current**2 * calc["windings"][name]["R_ac"]
                   for current, name in zip(c, open_r["names"]))
        np.testing.assert_allclose(r, r.T)
        self.assertGreater(min(np.linalg.eigvalsh(r)), 0)
        self.assertAlmostEqual(c @ r @ c, loss, places=12)

    def test_floating_windings_satisfy_charge_neutrality(self):
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 3),
            pm.Winding("S1", "secondary", 2), pm.Winding("S2", "secondary", 1)])
        stack = pm.Stackup(["P1", "S1", "S2", "-", "P1", "S1", "P1"])
        cap = pm.winding_capacitances(self.d, plan, stack, grid_mm=.15)
        for drive in plan.windings:
            floating = cap["self"][drive.name]["floating_potentials"]
            q = {k: 0. for k in floating}
            volts = []
            for w, t in zip(stack.layer_windings, stack.turns_map(plan)):
                volts.append((t - .5) / drive.turns if w == drive.name else floating.get(w))
            for interface in cap["interfaces"]:
                a, b = (v - 1 for v in interface["layers"])
                charge = interface["C_pF"] * (volts[a] - volts[b])
                if stack.layer_windings[a] in q:
                    q[stack.layer_windings[a]] += charge
                if stack.layer_windings[b] in q:
                    q[stack.layer_windings[b]] -= charge
            for value in q.values():
                self.assertAlmostEqual(value, 0., places=10)

    def test_strongly_coupled_floating_pair(self):
        # Two floating windings coupled mainly to each other. The end
        # electrodes on P1 sit at 0.25 V and 0.75 V with a 1 V drive.
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
            pm.Winding("S1", "secondary", 1), pm.Winding("S2", "secondary", 1)])
        names = ["P1", "S1", "S2", "P1"]
        c_mutual = 10000.
        interfaces = [{"pair": tuple(names[i:i+2]), "kind": "inter",
                       "layers": (i+1, i+2), "C_pF": c}
                      for i, c in enumerate([1., c_mutual, 1.])]
        with patch.object(pm, "interface_capacitances", return_value=interfaces):
            result = pm.winding_capacitances(self.d, plan, pm.Stackup(names))
        u = result["self"]["P1"]["floating_potentials"]
        self.assertAlmostEqual(u["S1"] + u["S2"], 1., places=10)
        self.assertAlmostEqual(u["S2"] - u["S1"], .5 / (1 + 2*c_mutual), places=10)

    def test_gap_and_turn_scaling(self):
        def al(gap):
            return pm.assembly_A_L_nH(2000., self.core, gap_mm=gap)
        delta_inv = 1 / (al(.2) * 1e-9) - 1 / (al(0.) * 1e-9)
        expected = .0002 / (pm.MU0 * self.core.center_post_area_mm2 * 1e-6)
        self.assertAlmostEqual(delta_inv / expected, 1., places=12)
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 3)])
        result = pm.coupling(self.d, plan, pm.Stackup(["P1"] * 3), A_L_nH=al(.2))
        self.assertAlmostEqual(result["L_H"][0, 0], 9 * al(.2) * 1e-9, places=15)

    def test_inductor_swing_has_no_absolute_flux_verdict(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 2)])
        entry = studio.CORE_JSON_LIBRARY[self.core.name]
        mat = pm.mat_adapter(entry, studio.MATERIAL_LIBRARY_JSON["3C95_simple"])
        result = pm.operating_point(self.d, plan, pm.Stackup(["P1", "P1"]), self.core,
                                    mat, 28., 1e-6, 350e3, {"P1": 1.0}, temp_C=25.)
        self.assertAlmostEqual(result["dB_mT"], 28e-6 / (2 * self.core.A_e_mm2 * 1e-6) * 1e3)
        self.assertIsNone(result["B_ok"])

    def test_n97_fit_at_published_reference_points(self):
        entry = next(v for n, v in studio.CORE_JSON_LIBRARY.items() if n.startswith("EIR 23"))
        mat = pm.mat_adapter(entry, studio.MATERIAL_LIBRARY_JSON["N97_simple"])
        for point in mat["loss_reference_points"]:
            result = pm.core_loss_W(mat, pm.core_from_json(entry), point["f_kHz"] * 1000,
                                    point["B_mT"], T_C=100.)
            self.assertLess(abs(result["Pv_kW_m3"] / point["Pv_kW_m3"] - 1), .05)
        outside = pm.core_loss_W(mat, pm.core_from_json(entry), 500e3, 50., T_C=25.)
        self.assertTrue(outside["T_out_of_range"])

    def test_cad_drill_matches_plated_bore(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transformer.kicad_pcb"
            pm.export_kicad(path, self.d, self.plan, self.stack)
            board = path.read_text(encoding="utf-8")
            self.assertEqual(board.count("(drill 0.430)"), (2 + 1 + 1 + 1) * 4)

    def test_rotated_copper_cannot_cross_routed_slot(self):
        # v7.6: the board beside each leg tip (inside the leg opening) is
        # real, so six turns about a centred axis now land on board. Eight
        # do not, and neither does a five-turn chain turned towards a leg.
        def assemble(turns, axis):
            plan = pm.WindingPlan("transformer", [
                pm.Winding("P1", "primary", turns, axis_deg=axis),
                pm.Winding("S1", "secondary", 1)])
            return pm.assemble_stack3d(self.d, plan, pm.Stackup(["P1"] * turns + ["S1"]))
        _, _, meta = assemble(6, 270)
        self.assertTrue(meta["pcb_edge_ok"])
        self.assertGreater(meta["via_slot_clearance_mm"], 0)
        for turns, axis in ((8, 270), (5, 300)):
            with self.subTest(turns=turns, axis=axis), self.assertRaises(ValueError):
                assemble(turns, axis)

    def test_malformed_settings_are_diagnostics(self):
        minimal = {"app": "planar_magnetics_studio", "settings_version": 1,
                   "coil": {}, "winding": {}, "stack": {}}
        for name, val in [("settings_version", "future"), ("winding", None),
                          ("coil", 4), ("stack", []), ("winding", {"windings": [1]})]:
            bad = copy.deepcopy(minimal)
            bad[name] = val
            with self.subTest(section=name, value=val):
                self.assertTrue(studio.validate_settings(bad))


if __name__ == "__main__":
    unittest.main()
