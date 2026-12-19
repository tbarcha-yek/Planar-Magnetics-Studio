"""Independent energy, loss and floating-reference checks for distributed C."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
from planar_magnetics_rlc_caps import distributed_capacitance, layer_network
import planar_magnetics_toolkit as pm


def _network(design, **kw):
    return layer_network(design.geometry, design.plan, design.stack, design.core, **kw)


def _terminal_map(design, sections):
    """Same turn-wise voltage profile as Studio's static C model."""
    foils = pm.assemble_stack3d(design.geometry, design.plan, design.stack)[0]
    names = [w.name for w in design.plan.windings]
    t = np.zeros((len(foils)*(sections+1), len(names)*2))
    for i, foil in enumerate(sorted(foils, key=lambda x: x.layer)):
        col = 2*names.index(foil.winding)
        for j in range(sections+1):
            x = (foil.turn - 1 + j/sections) / design.plan.turns_of(foil.winding)
            t[i*(sections+1)+j, col:col+2] = [1.-x, x]
    return t


class LayerCapacitanceTests(unittest.TestCase):
    def test_preserves_terminal_energy_for_linear_profiles(self):
        for path in (INDUCTOR, TRANSFORMER):
            d = load_design(path)
            net = _network(d)
            static = pm.winding_capacitance_network(d.geometry, d.plan, d.stack, core=d.core)
            for sections in (1, 2, 5):
                with self.subTest(path=path, sections=sections):
                    dist = distributed_capacitance(net, sections)
                    for m in (net["C_F"], dist["C_F"], dist["D_F"]):
                        self.assertGreater(np.max(m), 0.)
                        np.testing.assert_array_equal(m, m.T)
                        np.testing.assert_allclose(m.sum(axis=1), 0., atol=2e-25)
                        self.assertGreaterEqual(np.linalg.eigvalsh(m)[0], -2e-25)
                    t = _terminal_map(d, sections)
                    np.testing.assert_allclose(1e12*t.T @ dist["C_F"] @ t, static["C_pF"],
                                               atol=1e-10, rtol=1e-12)

    def test_floating_core_remains_equipotential_across_one_turn(self):
        d = load_design(INDUCTOR)
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 1)])
        stack = replace(d.stack, layer_windings=["P1"], layer_turns=[1])
        d = replace(d, plan=plan, stack=stack)
        net = _network(d)
        # One equipotential copper layer isolated from the core has zero
        # aggregate C. With a linear voltage rise, variance around its
        # mean gives C_eff = C_to_core / 12. All the clearance is air.
        self.assertEqual(net["C_F"][0, 0], 0.)
        dist = distributed_capacitance(net, 5)
        x = np.linspace(0., 1., 6)
        c = net["raw_C_F"][0, 0]
        self.assertGreater(c, 0.)
        self.assertAlmostEqual((x @ dist["C_F"] @ x)/c, 1/12, places=13)
        np.testing.assert_allclose(dist["D_F"], 0., atol=1e-27)
        # An additional top cover layer puts part of this path in board.
        buried = replace(stack, layer_windings=["-", "P1"], layer_turns=[None, 1])
        dist = distributed_capacitance(_network(replace(d, stack=buried)), 5)
        eff = (x @ dist["D_F"] @ x) / (x @ dist["C_F"] @ x)
        self.assertGreater(eff, 0.)
        self.assertLess(eff, stack.tan_d)

    def test_intra_winding_across_blank_mirror_placement_and_bondline(self):
        d = load_design(INDUCTOR)
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 2)])
        stack = replace(d.stack, layer_windings=["P1", "-", "P1"], layer_turns=[1, None, 2])
        d = replace(d, plan=plan, stack=stack)
        net = _network(d)
        self.assertEqual(net["layer_indices"], (0, 2))
        expected = pm.interface_capacitances(d.geometry, plan, stack)[0]["C_pF"]
        self.assertGreater(expected, 0.)
        self.assertAlmostEqual(-net["raw_C_F"][0, 1]*1e12, expected)
        mirror = _network(replace(d, plan=replace(plan, chirality="CCW")))
        np.testing.assert_allclose(distributed_capacitance(net, 5)["C_F"],
                                   distributed_capacitance(mirror, 5)["C_F"], atol=1e-25)
        high = _network(d, t_adh_um=200.)
        self.assertLess(-high["raw_C_F"][0, 2], -net["raw_C_F"][0, 2])
        self.assertEqual(high["raw_C_F"][1, 2], net["raw_C_F"][1, 2])
        shifted = _network(d, pcb_bottom_clearance_mm=.1)
        self.assertGreater(-shifted["raw_C_F"][1, 2], -net["raw_C_F"][1, 2])

    def test_upper_plate_bondline_agrees_across_outputs(self):
        d = load_design(TRANSFORMER)
        geo = (d.geometry, d.plan, d.stack)
        room = d.core.window_total_nom - d.stack.total_thickness_mm()
        for bottom in (None, .1):
            with self.subTest(bottom=bottom), tempfile.TemporaryDirectory() as tmp:
                kw = dict(t_adh_um=100., pcb_bottom_clearance_mm=bottom)
                lt = pm.ltspice_model(*geo, d.core, d.material, **kw)
                lower = room/2 if bottom is None else bottom
                self.assertAlmostEqual(lt["strays"]["gap_bottom_mm"], lower)
                self.assertAlmostEqual(lt["strays"]["gap_top_mm"], room - lower + .1)
                net = _network(d, **kw)
                self.assertAlmostEqual(lt["strays"]["core_pF"][1],
                                       -net["raw_C_F"][0, -1]*1e12)
                t = _terminal_map(d, 3)
                c = t.T @ distributed_capacitance(net, 3)["C_F"] @ t
                np.testing.assert_allclose(lt["C_matrix_F"], c, atol=1e-22, rtol=1e-12)
                path = Path(tmp) / "bond.py"
                pm.export_q3d_script(str(path), *geo, core=d.core, mat=d.material,
                                     layers_as_nets=True, **kw)
                txt = path.with_name("bond_expected_layer_matrix.txt")
                result = pm.reduce_q3d_layer_matrix(txt, *geo, core_dims=d.core, **kw)
                for key in ("app", "fea"):
                    np.testing.assert_allclose(result[key]["C_pF"], c*1e12, atol=1e-6)
        for bad in (-1., np.nan, np.inf):
            with self.assertRaisesRegex(ValueError, "Adhesive"):
                pm.stray_capacitances(*geo, d.core, t_adh_um=bad)

    def test_replay_of_studio_expected_file(self):
        d = load_design(TRANSFORMER)
        path = TRANSFORMER.parent / "PM_FWX_01_q3d_layers_expected_layer_matrix.txt"
        net = _network(d, path=path)
        self.assertIn("expectation", net["source"])
        self.assertEqual(net["layer_indices"], tuple(range(11)))
        reduced = pm.reduce_q3d_layer_matrix(path, d.geometry, d.plan, d.stack)["fea"]
        t = _terminal_map(d, 3)
        dist = distributed_capacitance(net, 3)
        np.testing.assert_allclose(1e12*t.T @ dist["C_F"] @ t, reduced["C_pF"], atol=1e-6)
        np.testing.assert_allclose(dist["D_F"], dist["C_F"]*net["tan_delta"], atol=1e-24)

    def test_import_shuffled_nets_and_charge_neutrality(self):
        d = load_design(TRANSFORMER)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                               pm.Winding("S1", "secondary", 1)])
        stack = replace(d.stack, layer_windings=["S1", "-", "P1"],
                        layer_turns=[1, None, 1])
        d = replace(d, plan=plan, stack=stack)
        # Direct coupling of 10 pF, independent series paths through
        # CORE (3 and 6 pF) and common GND/infinity (4 and 12 pF).
        text = """Capacitance Matrix
P1_t1_L03 CORE S1_t1_L01 GND
GND -4000 0 -10000 14000
S1_t1_L01 -10000 -6000 28000 -10000
CORE -3000 9000 -6000 0
P1_t1_L03 17000 -3000 -10000 -4000
"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "layer.txt"
            path.write_text(text)
            with self.assertRaisesRegex(ValueError, "unit"):
                _network(d, path=path)
            net = _network(d, path=path, unit="fF")
            self.assertIn("Q3D", net["source"])
            self.assertEqual(net["layer_indices"], (0, 2))
            self.assertAlmostEqual(net["raw_C_F"][0, 0]*1e12, 28.)
            np.testing.assert_allclose(net["C_F"]*1e12, [[15., -15.], [-15., 15.]])
            path.write_text("C Units:fF\n" + text.replace("P1_t1", "P1_t2"))
            with self.assertRaisesRegex(ValueError, "does not belong"):
                _network(d, path=path)

    def test_distributed_slit_offset_and_zero_capacitance(self):
        net = {"C_F": [[1., -1.], [-1., 1.]], "turn_offsets": (0., .25)}
        # Identical linear ramps offset by g have mean-square difference
        # g*(1-g), with exactly one wrap in either direction.
        for sections in (1, 3, 6):
            dist = distributed_capacitance(net, sections)
            v = np.tile(np.linspace(0., 1., sections+1), 2)
            self.assertAlmostEqual(v @ dist["C_F"] @ v, .25*.75)
        off = distributed_capacitance({"C_F": [[0.]]}, 2)
        np.testing.assert_array_equal(off["C_F"], np.zeros((3, 3)))

    def test_invalid_physical_inputs(self):
        d = load_design(TRANSFORMER)
        for kw in ({"gap_mm": -1}, {"t_adh_um": -5}, {"pcb_bottom_clearance_mm": 100}):
            with self.assertRaises(ValueError):
                _network(d, **kw)
        for m in ([[1., -2.], [-2., 1.]], [[1., 0.], [-1., 1.]], [[float("nan")]],
                  [[1., .2], [.2, 1.]], [], [[1., 1.]]):
            with self.assertRaises(ValueError):
                distributed_capacitance({"C_F": m}, 2)
        for count in (0, -1, 1.2, True):
            with self.assertRaises(ValueError):
                distributed_capacitance({"C_F": [[0.]]}, count)


if __name__ == "__main__":
    unittest.main()
