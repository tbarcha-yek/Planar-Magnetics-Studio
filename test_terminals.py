"""Terminal selection and accounting checks, independent of the Studio UI."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, TRANSFORMER, load_design
from planar_magnetics_fixture import _round_skin_factor
from planar_magnetics_terminals import build_terminals
import planar_magnetics_toolkit as pm


def _reports(design, matrix, **options):
    return build_terminals(matrix, design.geometry, design.plan, design.stack, design.core,
                           gap_mm=design.gap_mm, t_adh_um=design.adhesive_um, **options)


class TerminalSelectionTests(unittest.TestCase):
    def test_missing_top_feed_preserves_resistance_only_device(self):
        d = load_design(TRANSFORMER)
        device = d.matrix(500, "1d", R_turn_dc=.002)
        reports = _reports(d, device)
        self.assertIs(reports["device"], device)
        self.assertNotIn("L_field_H", device)
        self.assertGreater(pm.matrix_copper_loss(device, {"P1": 1., "S1": 0.})["P_W"], 0.)
        for mode in ("pcb", "jumper", "boundary"):
            self.assertEqual(set(reports[mode]), {"unavailable"})
            self.assertIn("top-fed", reports[mode]["unavailable"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Boundary wire impedance requires SciPy")
    def test_unsupported_jog_leaves_board_and_jumper_available(self):
        d = load_design(TRANSFORMER)
        d = replace(d, core=replace(d.core, bd_nom=17.))
        device = d.matrix(500, "layers", R_turn_dc=.002, include_top_feed=True)
        reports = _reports(d, device)
        self.assertIn("straight vertical", reports["boundary"]["unavailable"])
        for mode in ("device", "pcb", "jumper"):
            self.assertIn("L_field_H", reports[mode])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Boundary wire impedance requires SciPy")
    def test_single_surface_foil_no_axial_taps_and_direct_top_feed(self):
        d = load_design(INDUCTOR)
        d = replace(d, plan=pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 1)]),
                    stack=replace(d.stack, layer_windings=["P1"], layer_turns=[1]))
        pcb = d.matrix(500, "layers", R_turn_dc=.002, terminal_feed="maxwell_top")
        reports = _reports(d, pcb)
        self.assertIn("unavailable", reports["device"])
        self.assertIs(reports["pcb"], pcb)
        for mode in ("boundary", "jumper"):
            report = reports[mode]
            self.assertEqual(np.shape(report["R_ohm"]), (1, 1))
            self.assertGreater(report["R_ohm"][0][0], pcb["R_ohm"][0][0])
        self.assertGreater(reports["boundary"]["L_field_H"][0][0], pcb["L_field_H"][0][0])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Boundary wire impedance requires SciPy")
    def test_three_ports_blank_layer_reordered_and_mirrored(self):
        d = load_design(INDUCTOR)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                              pm.Winding("S1", "secondary", 1),
                                              pm.Winding("S2", "secondary", 1, 2)])
        stack = replace(d.stack, layer_windings=["P1", "S2", "-", "S1", "S2", "P1"],
                        layer_turns=[1, 1, None, 1, 1, 2])
        d = replace(d, plan=plan, stack=stack)
        reordered = replace(d, plan=replace(plan, windings=[plan.windings[i] for i in (1, 2, 0)],
                                            chirality="CCW"))
        def solve(design):
            return _reports(design, design.matrix(300, "layers", R_turn_dc=.002,
                                                  include_top_feed=True))
        original, mirrored = solve(d), solve(reordered)
        for mode in ("jumper", "boundary"):
            a, b = original[mode], mirrored[mode]
            self.assertEqual(tuple(b["names"]), ("S1", "S2", "P1"))
            for key in ("R_ohm", "L_field_H"):
                expected = np.asarray(a[key])[np.ix_([1, 2, 0], [1, 2, 0])]
                np.testing.assert_allclose(b[key], expected, rtol=1e-8, atol=1e-14)
            drive = {"S1": 2.j, "S2": -.2, "P1": 1.+.3j}
            power = pm.matrix_copper_loss(b, drive)
            self.assertAlmostEqual(power["P_W"], sum(w["P_W"] for w in power["windings"].values()))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Boundary wire impedance requires SciPy")
    def test_actual_temperature_frequency_and_board_position(self):
        d = replace(load_design(TRANSFORMER), adhesive_um=80.)
        f, temp = 237e3, 45.
        height = d.stack.total_thickness_mm()
        cb = .15
        device = pm.ac_resistance_matrix(
            d.geometry, d.plan, d.stack, f, temp, core=d.core, mat=d.material, solver="layers",
            R_turn_dc=.002, t_adh_um=d.adhesive_um, pcb_bottom_clearance_mm=cb,
            include_top_feed=True)
        wall = _reports(d, device, pcb_bottom_clearance_mm=cb)["boundary"]
        # The two outer plate faces bound the ferrite. Extend the box by
        # one full assembly height above its upper plate, as in the export.
        assembly = d.core.window_total_nom + 2*d.core.plate_nom + .08
        length = 2*assembly - cb - d.core.plate_nom - height
        r = .9775
        expected_dc = 2*pm._rho_cu(temp)*length/(np.pi*r*r)
        expected_ac = expected_dc * _round_skin_factor(r/pm.skin_depth_mm(f, temp))
        self.assertAlmostEqual(wall["fixture_R_dc_ohm"]["P1"], expected_dc, places=13)
        self.assertAlmostEqual(wall["fixture_R_ohm"]["S1"], expected_ac, places=13)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Coupled field solve requires SciPy")
class TerminalBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = load_design(TRANSFORMER)
        matrix = d.matrix(500, "coupled", include_top_feed=True)
        cls.reports = _reports(d, matrix)

    def test_standard_mesh_matches_archived_studio_predictions(self):
        # Studio 7.27.0 with transverse foil closure, mΩ and µH.
        # These are numerical regression values. Saved Maxwell data
        # and the pass criteria for those measurements are separate.
        pcb, jumper, wall = (self.reports[m] for m in ("pcb", "jumper", "boundary"))
        for report, diagonals in ((pcb, [50.970590, 7.134217]),
                                  (jumper, [51.928856, 7.541921]),
                                  (wall, [51.682557, 7.846184])):
            r = np.asarray(report["R_ohm"])*1e3
            np.testing.assert_allclose(r, [[diagonals[0], 11.219163], [11.219163, diagonals[1]]],
                                       rtol=0., atol=2e-6)
        np.testing.assert_allclose(np.asarray(wall["L_field_H"])*1e6,
                                   [[192.900053, 77.149686], [77.149686, 30.868878]],
                                   rtol=0., atol=2e-6)
        self.assertEqual(jumper["L_field_H"], pcb["L_field_H"])
        self.assertIn("PCB field only", jumper["fixture_note"])
        short = pm.shorted_winding_impedance(wall, "P1", "S1")
        self.assertAlmostEqual(short["R_ohm"]*1e3, 44.613148, delta=2e-6)
        self.assertAlmostEqual(short["L_H"]*1e9, 82.096936, delta=2e-5)
        # Independently impose zero secondary voltage in the two-port.
        z = np.asarray(wall["R_ohm"]) + (2j*np.pi*500e3)*np.asarray(wall["L_field_H"])
        zin = z[0, 0] - z[0, 1]*z[1, 0]/z[1, 1]
        self.assertAlmostEqual(short["R_ohm"], zin.real, places=11)
        self.assertAlmostEqual(short["L_H"], zin.imag/(2*np.pi*500e3), places=15)
        balanced = {"P1": 1/np.sqrt(2), "S1": -2.5/np.sqrt(2)}
        for report, heat in ((pcb, [9.662492, 10.069325]), (jumper, [10.141625, 11.343398])):
            loss = pm.matrix_copper_loss(report, balanced)
            np.testing.assert_allclose([1e3*loss["windings"][n]["P_W"] for n in ("P1", "S1")],
                                       heat, rtol=0., atol=2e-6)

    def test_transport_loss_is_added_once_to_its_own_winding(self):
        pcb = self.reports["pcb"]
        for currents in ({"P1": 0., "S1": 1.}, {"P1": .6+.3j, "S1": -.8+1.1j}):
            before = pm.matrix_copper_loss(pcb, currents)
            self.assertGreater(before["windings"]["P1"]["P_W"], 0.)
            for mode in ("jumper", "boundary"):
                report = self.reports[mode]
                after = pm.matrix_copper_loss(report, currents)
                self.assertAlmostEqual(after["P_W"], sum(w["P_W"] for w in after["windings"].values()))
                for name, current in currents.items():
                    added = report["fixture_R_ohm"][name] * abs(current)**2
                    self.assertAlmostEqual(after["windings"][name]["P_W"],
                                           before["windings"][name]["P_W"] + added, places=12)
                    self.assertAlmostEqual(report["R_dc_ohm"][name],
                                           pcb["R_dc_ohm"][name] + report["fixture_R_dc_ohm"][name])


if __name__ == "__main__":
    unittest.main()
