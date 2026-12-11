"""Portable exporter regressions. Run with python -m unittest discover -s tests.

These tests inspect generated artifacts without requiring a display or native CAD.
Optional native connectivity checks run when the KiCad CLI is installed.
"""
import ast
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import numpy as np
from matplotlib.path import Path as PolygonPath

import planar_magnetics_toolkit as tk


class ExportAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        app = Path(tk.__file__).resolve().parent
        library = tk.load_core_library(app / "planar_magnetics_cores.json")
        models = tk.load_material_library(app / "planar_magnetics_materials.json")
        entry = library["ER23/3.6/13"]
        self.core = tk.core_from_json(entry)
        self.grade = "3F36_simple"
        self.mat = tk.mat_adapter(entry, models[self.grade])
        self.d = tk.derive(self.core, tk.Margins(cu2cu=0.6, slot_radius_mm=0.5))

    @staticmethod
    def transformer(primary, secondary):
        windings = [tk.Winding("P1", "primary", primary), tk.Winding("S1", "secondary", secondary)]
        return tk.WindingPlan("transformer", windings), tk.Stackup(["P1"] * primary + ["S1"] * secondary)

    def test_standard_kicad_board_has_terminal_pins_and_turn_link_vias(self):
        plan, stack = self.transformer(2, 1)
        path = self.base / "standard.kicad_pcb"
        tk.export_kicad(path, self.d, plan, stack)
        board = path.read_text(encoding="utf-8")
        self.assertEqual(board.count('(footprint "PM_WindingTerminals"'), 1)
        _, sites, _ = tk.assemble_stack3d(self.d, plan, stack)
        expected_vias = []
        expected_pads = []
        for pin, site in enumerate(sites, 1):
            for x, y, _ in tk._site_barrels(self.d, site.angle_deg):
                if site.kind == "link":
                    expected_vias.append(f"{x:.6f} {-y:.6f}")
                else:
                    expected_pads.append((str(pin), f"{x:.6f} {-y:.6f}", site.winding,
                                          f"{site.winding}_{site.kind.upper()}"))
        self.assertCountEqual(expected_vias, re.findall(r'\(via \(at ([^()]*)\)', board))
        pads = re.findall(r'\(pad "(\d+)" thru_hole circle \(at ([^()]*)\) '
                          r'\(size 0\.850 0\.850\) \(drill 0\.430\) \(layers "\*\.Cu"\) '
                          r'\(net \d+ "([^"]+)"\) \(pinfunction "([^"]+)"\)', board)
        self.assertCountEqual(expected_pads, pads)

    def kicad_drc(self, board):
        report = self.base / "drc.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json",
                        "-o", str(report), str(board)], check=True, capture_output=True)
        return json.loads(report.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("kicad-cli"), "requires the KiCad command line")
    def test_kicad_reports_real_opens_on_standard_board(self):
        plan, stack = self.transformer(2, 1)
        board = self.base / "winding.kicad_pcb"
        tk.export_kicad(board, self.d, plan, stack)
        connected = self.kicad_drc(board)
        self.assertFalse(connected["unconnected_items"])
        self.assertFalse({"isolated_copper", "via_dangling"} &
                         {v["type"] for v in connected["violations"]})
        # P1 has one intermediate turn connection. Removing its barrels must
        # break that path while leaving the pin at either end in place.
        board.write_text(re.sub(r'(?m)^  \(via .*\n', '', board.read_text(encoding="utf-8")),
                         encoding="utf-8")
        self.assertTrue(self.kicad_drc(board)["unconnected_items"])

    @unittest.skipUnless(shutil.which("kicad-cli"), "requires the KiCad command line")
    def test_kicad_single_layer_probe_has_connected_terminal_pads(self):
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1)])
        board = self.base / "probe.kicad_pcb"
        tk.export_kicad_testboard(board, self.d, plan, tk.Stackup(["P1"]))
        result = self.kicad_drc(board)
        self.assertFalse(result["unconnected_items"])
        self.assertFalse({"isolated_copper", "via_dangling"} &
                         {v["type"] for v in result["violations"]})

    @staticmethod
    def read_fixture_copper(board):
        """Read generated pad centers and cached winding copper, in board coordinates."""
        pads = {}
        for x, y, function in re.findall(
                r'\(pad "\d+" thru_hole circle \(at ([-.\d]+) ([-.\d]+)\) '
                r'\(size 2\.3 2\.3\) \(drill 1\.5\) \(layers "\*\.Cu" "\*\.Mask"\).*?'
                r'\(pinfunction "([^"]+)"\)', board):
            pads[function] = np.array([float(x), float(y)])
        sheets = {}
        for layer, points in re.findall(r'^    \(filled_polygon \(layer "([^"]+)"\) \(pts (.*)\)\)$', board, re.M):
            sheets[layer] = np.asarray(re.findall(r'\(xy ([-.\d]+) ([-.\d]+)\)', points), dtype=float)
        return pads, sheets

    def test_fixture_keeps_arm_width_for_smaller_and_larger_winding_terminals(self):
        plan, stack = self.transformer(3, 3)
        for diameter in (1.2, 2.9):
            with self.subTest(winding_terminal_diameter=diameter):
                m = tk.Margins(via_area_dia=diameter, cu2cu=.2, via_drill_mm=.5,
                               vias_per_site=1, slot_radius_mm=.5)
                d = tk.derive(self.core, m)
                board = self.base / "probe.kicad_pcb"
                tk.export_kicad_testboard(board, d, plan, stack)
                rendered = board.read_text()
                pads, sheets = self.read_fixture_copper(rendered)
                self.assertEqual(set(pads), {"P1_IN", "P1_OUT", "S1_IN", "S1_OUT"})
                self.assertEqual(rendered.count(" thru_hole "), 4)
                self.assertEqual(rendered.count('(via (at'), 4)
                self.assertNotIn("TP", rendered)
                self.assertNotIn("(segment ", rendered)
                placements, sites, meta = tk.assemble_stack3d(d, plan, stack)
                layers = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
                for site in sites:
                    if site.kind == 'link':
                        continue
                    name = f"{site.winding}_{site.kind.upper()}"
                    turn = 1 if site.kind == 'in' else plan.turns_of(site.winding)
                    pl = next(p for p in placements if (p.winding, p.turn) == (site.winding, turn))
                    angle = math.radians(site.angle_deg)
                    start = meta["via_ring_r"] * np.array([math.cos(angle), -math.sin(angle)])
                    # Project the plotted zone onto the horseshoe's native axes.
                    # Both sidewalls must remain parallel to the slit and keep
                    # exactly the original width, even for a larger external pad.
                    axis_angle = math.radians(pl.rot_deg + 90)
                    axis = np.array([math.cos(axis_angle), -math.sin(axis_angle)])
                    across = np.array([-axis[1], axis[0]])
                    distance = pads[name] - start
                    self.assertGreater(distance @ axis, 0)
                    self.assertAlmostEqual(distance @ across, 0, places=7)
                    xy = sheets[layers[pl.layer]] - start
                    along, transverse = xy @ axis, xy @ across
                    ends, sides = np.roll(along, -1), np.roll(transverse, -1)
                    for fraction in (.15, .5, .85):
                        cut = fraction*(distance @ axis)
                        edges = (along < cut) != (ends < cut)
                        t = (cut - along[edges]) / (ends[edges] - along[edges])
                        hits = transverse[edges] + t*(sides[edges] - transverse[edges])
                        self.assertAlmostEqual(max(hits[hits < 0]), -diameter/2, places=5)
                        self.assertAlmostEqual(min(hits[hits > 0]), diameter/2, places=5)

    def test_fixture_extends_only_the_buried_and_parallel_terminal_sheets(self):
        plan = tk.WindingPlan("transformer", [tk.Winding("P1", "primary", 2),
                                              tk.Winding("S1", "secondary", 1, 2)])
        stack = tk.Stackup(["-", "S1", "P1", "P1", "S1", "-", "-"],
                           layer_turns=[None, 1, 1, 2, 1, None, None])
        board = self.base / "buried.kicad_pcb"
        tk.export_kicad_testboard(board, self.d, plan, stack)
        rendered = board.read_text()
        pads, sheets = self.read_fixture_copper(rendered)
        self.assertEqual(set(pads), {"P1_IN", "P1_OUT", "S1_IN", "S1_OUT"})
        actual = []
        for layer, xy in sheets.items():
            copper = PolygonPath(np.vstack((xy, xy[0])), closed=True)
            for name, center in pads.items():
                if copper.contains_point(center):
                    actual.append((name, layer))
        self.assertCountEqual(actual, [("P1_IN", "In2.Cu"), ("P1_OUT", "In3.Cu"),
                                       ("S1_IN", "In1.Cu"), ("S1_IN", "In4.Cu"),
                                       ("S1_OUT", "In1.Cu"), ("S1_OUT", "In4.Cu")])
        self.assertEqual(rendered.count(" thru_hole "), 4)
        self.assertEqual(rendered.count('(via (at'), 4)

    def test_probe_clearance_failure_is_test_board_only(self):
        m = tk.Margins(via_area_dia=1.2, cu2cu=.2, via_drill_mm=.5, vias_per_site=1,
                       slot_radius_mm=.5)
        d = tk.derive(self.core, m)
        # At 1.4 mm center spacing, even staggering two 2.3 mm lands
        # leaves at least 0.35 mm of overlap with the opposite 1.2 mm arm.
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1, axis_deg=75)])
        stack = tk.Stackup(["P1"])
        board = self.base / "board.kicad_pcb"
        tk.export_kicad(board, d, plan, stack)
        before = board.read_bytes()
        project = board.with_suffix(".kicad_pro")
        prior_rules = project.read_bytes()
        with self.assertRaisesRegex(ValueError, r"pins 1 and 2 on P1 .*?-0\.350 mm pad-to-arm clearance .*minimum 0\.200 mm"):
            tk.export_kicad_testboard(board, d, plan, stack)
        self.assertEqual(before, board.read_bytes())
        self.assertEqual(prior_rules, project.read_bytes())

    def test_two_windings_with_close_external_pads_preserve_prior_board(self):
        d = tk.derive(self.core, tk.Margins(via_area_dia=1.2, cu2cu=.2, vias_per_site=1))
        plan = tk.WindingPlan("transformer", [tk.Winding("P1", "primary", 2, axis_deg=75),
                                              tk.Winding("S1", "secondary", 2, axis_deg=98.5)])
        stack = tk.Stackup(["P1", "P1", "S1", "S1"])
        path = self.base / "multi.kicad_pcb"
        tk.export_kicad(path, d, plan, stack)
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, r"pin 4 clearance to pin 3 pad .*minimum 0\.200 mm"):
            tk.export_kicad_testboard(path, d, plan, stack)
        self.assertEqual(before, path.read_bytes())

    def test_q3d_reference_matches_selected_topology(self):
        plan, stack = self.transformer(1, 1)
        target = self.base / "q3d.py"
        args = dict(core=self.core, mat=self.mat, material_grade=self.grade,
                    temp_C=50, adaptive_freq_hz=350e3)
        tk.export_q3d_script(target, self.d, plan, stack, **args)
        script = target.read_text(encoding="utf-8")
        ast.parse(script)
        sidecar = self.base / "q3d_expected_matrices.txt"
        self.assertTrue(sidecar.is_file())
        self.assertIn("# Analytic reference for this export: " + sidecar.name, script)
        self.assertEqual(script.count("oModule.AssignSource("), 2)
        self.assertEqual(script.count("oModule.AssignSink("), 2)
        self.assertNotIn('JMP_P1', script)
        self.assertIn('PM_COPPER', script)
        # Reusing a path for a one-winding export must not identify the older
        # sidecar as its reference or silently delete it.
        old_reference = sidecar.read_bytes()
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 2)])
        tk.export_q3d_script(target, self.d, plan, tk.Stackup(["P1", "P1"]), include_core=False, **args)
        script = target.read_text(encoding="utf-8")
        ast.parse(script)
        self.assertIn("# This export has no matrix reference file.", script)
        self.assertEqual(script.count("oModule.AssignSource("), 1)
        self.assertEqual(script.count("oModule.AssignSink("), 1)
        self.assertIn('"Selections:=", "CORE_TOP,CORE_BOT"', script)
        self.assertEqual(sidecar.read_bytes(), old_reference)

    def test_inductor_eddy_drive_has_a_single_group(self):
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 3, 2)])
        stack = tk.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3])
        dest = self.base / "eddy.py"
        for drive in ["current", "voltage"]:
            with self.subTest(drive=drive):
                tk.export_maxwell_eddy_script(dest, self.d, plan, stack, core=self.core,
                                              gap_mm=.3, mat=self.mat, material_grade=self.grade,
                                              drive=drive, I_primary_A=2.5)
                source = dest.read_text(encoding="utf-8")
                ast.parse(source)
                self.assertEqual(source.count("oModule.AssignWindingGroup("), 1)
                self.assertEqual(source.count("oModule.AssignCoilTerminal("), 1)
                self.assertEqual(source.count("oModule.AddWindingTerminals("), 1)
                self.assertEqual(source.count("oModule.EditWindingGroup("), int(drive == "voltage"))
                self.assertIn('"Current:=", "2.5A"', source)
                self.assertNotIn("R_load", source)
                self.assertIn('oModule.SetCoreLoss(["CORE_BOT", "CORE_TOP"], True)', source)


if __name__ == "__main__":
    unittest.main()
