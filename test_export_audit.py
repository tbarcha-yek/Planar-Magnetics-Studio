"""Portable exporter regressions. Run with python -m unittest discover.

These tests inspect generated artifacts without requiring a display or native CAD.
Optional native connectivity checks run when the KiCad CLI is installed.
"""
import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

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

    def test_stack_thickness_matches_half_ounce_copper_and_fractional_dielectric(self):
        plan, _ = self.transformer(4, 2)
        stack = tk.Stackup(["P1"] * 4 + ["S1"] * 2, "0.5 oz", 0.1275)
        path = self.base / "half_ounce.kicad_pcb"
        tk.export_kicad(path, self.d, plan, stack)
        board = path.read_text(encoding="utf-8")
        layers = re.findall(r'\(type "(?:core|copper)"\) \(thickness ([0-9.]+)\)', board)
        thickness = float(re.search(r'\(general \(thickness ([0-9.]+)\)', board)[1])
        self.assertEqual(len(layers), 11)
        self.assertAlmostEqual(sum(map(float, layers)), thickness)
        self.assertAlmostEqual(thickness, stack.total_thickness_mm())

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

    def test_only_existing_terminal_pad_mask_layers_change(self):
        plan = tk.WindingPlan("transformer", [tk.Winding("P1", "primary", 2),
                                              tk.Winding("S1", "secondary", 1, 2)])
        stack = tk.Stackup(["-", "S1", "P1", "P1", "S1", "-", "-"],
                           layer_turns=[None, 1, 1, 2, 1, None, None])
        board = self.base / "winding.kicad_pcb"
        masked = '(layers "*.Cu")'
        exposed = '(layers "*.Cu" "*.Mask")'
        for count in (1, 2, 3, 4):
            with self.subTest(vias_per_site=count):
                diameter = 2.9 if count == 3 else 2.3
                d = tk.derive(self.core, tk.Margins(vias_per_site=count, via_area_dia=diameter,
                                                    via_drill_mm=.50, cu2cu=.6, slot_radius_mm=.5))
                tk.export_kicad(board, d, plan, stack)
                covered = board.read_text()
                self.assertNotIn(exposed, covered)
                # Includes a buried winding, two parallel secondary sheets,
                # blank outer layers and an intermediate primary turn link.
                self.assertEqual(covered.count('(via (at'), count)
                self.assertEqual(covered.count(' thru_hole circle '), 4*count)
                for name in ("P1_IN", "P1_OUT", "S1_IN", "S1_OUT"):
                    self.assertEqual(covered.count(f'(pinfunction "{name}")'), count)

                tk.export_kicad(board, d, plan, stack, expose_winding_terminals=True)
                solderable = board.read_text()
                terminal_lines = [line for line in solderable.splitlines() if '(pinfunction ' in line]
                self.assertEqual(len(terminal_lines), 4*count)
                self.assertTrue(all(exposed in line for line in terminal_lines))
                self.assertEqual(solderable.count(exposed), 4*count)
                self.assertEqual(solderable.replace(exposed, masked), covered)

                tk.export_kicad(board, d, plan, stack, expose_winding_terminals=False)
                self.assertEqual(board.read_text(), covered)

    def test_retired_test_board_flag_preserves_files_and_standard_positional_options(self):
        plan, stack = self.transformer(2, 1)
        path = self.base / "winding.kicad_pcb"
        project = path.with_suffix(".kicad_pro")
        # Existing positional arguments for an ordinary board still write
        # the standard artwork and honor project_rules=False.
        tk.export_kicad(path, self.d, plan, stack, 1.5, 2, False, False)
        self.assertFalse(project.exists())
        before = path.read_bytes()
        project.write_text('{"mine": true}\n')
        with self.assertRaisesRegex(ValueError, "test.board.*removed"):
            tk.export_kicad(path, self.d, plan, stack, test_points=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(project.read_text(), '{"mine": true}\n')

    @unittest.skipUnless(shutil.which("kicad-cli"), "requires the KiCad command line")
    def test_mask_plots_contain_only_terminal_apertures_on_both_faces(self):
        # Gerber coordinates are in model XY (the board writer negates Y).
        plan, stack = self.transformer(2, 1)
        board = self.base / "part.kicad_pcb"
        _, sites, _ = tk.assemble_stack3d(self.d, plan, stack)
        centers = [(round(x*1e6), round(y*1e6)) for site in sites if site.kind != "link"
                   for x, y, _ in tk._site_barrels(self.d, site.angle_deg)]
        self.assertEqual(len(centers), 16)
        for exposed in (False, True):
            with self.subTest(exposed=exposed):
                tk.export_kicad(board, self.d, plan, stack, expose_winding_terminals=exposed)
                out_dir = self.base / str(exposed)
                subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--layers", "F.Mask,B.Mask",
                                "--no-protel-ext", "--precision", "6", "-o", str(out_dir), str(board)],
                               check=True, capture_output=True)
                for face in ("F", "B"):
                    gerber = (out_dir / f"part-{face}_Mask.gbr").read_text()
                    flashes = [(int(x), int(y)) for x, y in re.findall(r'X(-?\d+)Y(-?\d+)D03\*', gerber)]
                    self.assertCountEqual(flashes, centers if exposed else [])
                    self.assertNotIn("G36*", gerber)  # no extra drawn windows over the winding
                    if exposed:
                        diameters = re.findall(r'%ADD\d+C,([.\d]+)\*%', gerber)
                        self.assertEqual([float(size) for size in diameters], [.85])

    @unittest.skipUnless(shutil.which("kicad-cli"), "requires the KiCad command line")
    def test_single_turn_inductor_terminals_remain_connected_with_either_mask(self):
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1)])
        stack = tk.Stackup(["P1"])
        board = self.base / "one-turn.kicad_pcb"
        for exposed in (False, True):
            with self.subTest(exposed=exposed):
                tk.export_kicad(board, self.d, plan, stack, expose_winding_terminals=exposed)
                drc = self.kicad_drc(board)
                self.assertFalse(drc["unconnected_items"])
                self.assertFalse(drc["violations"])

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

    def test_eddy_without_loss_model_selects_no_core_bodies(self):
        plan, stack = self.transformer(2, 1)
        files = tk.export_maxwell_eddy_comparison(self.base, self.d, plan, stack, core=self.core)
        for mode, path in files.items():
            with self.subTest(mode=mode):
                source = Path(path).read_text(encoding="utf-8")
                calls = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)
                         and isinstance(n.func, ast.Attribute) and n.func.attr == "SetCoreLoss"]
                self.assertEqual([[ast.literal_eval(arg) for arg in n.args] for n in calls],
                                 [[[], False]])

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
