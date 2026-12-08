"""Portable exporter regressions. Run with python -m unittest discover -s tests.

These tests inspect generated artifacts without requiring a display or native CAD.
They do not execute an AEDT or Allegro solver.
"""
import ast
from pathlib import Path
import re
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

    def test_adaptive_probe_spur_avoids_turn_bypass(self):
        # Distance to the neighboring link used to be 1.40 - 1.10 - 0.425
        # = -0.125 mm: the old 2.20 mm spur shorted two turns of one net.
        m = tk.Margins(via_area_dia=1.2, cu2cu=.2, via_drill_mm=.50, vias_per_site=1,
                       slot_radius_mm=.5)
        d = tk.derive(self.core, m)
        plan, stack = self.transformer(3, 3)
        board = self.base / "probe.kicad_pcb"
        tk.export_kicad_testboard(board, d, plan, stack)
        rendered = board.read_text()
        widths = re.findall(r'\(segment [^\n]*?\(width ([.\d]+)\)', rendered)
        self.assertEqual([float(w) for w in widths], [1.2] * 8)
        self.assertEqual(rendered.count('(footprint "PM_TestPoint"'), 4)
        self.assertEqual(rendered.count('(via (at'), 8)
        self.assertIn('(drill 0.430)', rendered)

    def test_probe_clearance_failure_is_test_board_only(self):
        m = tk.Margins(via_area_dia=.60, cu2cu=.10, via_drill_mm=.20, vias_per_site=1,
                       slot_radius_mm=.5)
        d = tk.derive(self.core, m)
        plan, stack = self.transformer(3, 2)
        board = self.base / "board.kicad_pcb"
        tk.export_kicad(board, d, plan, stack)
        before = board.read_bytes()
        with self.assertRaisesRegex(ValueError, r"KiCad test board: TP\d+ .*clearance.*minimum"):
            tk.export_kicad_testboard(board, d, plan, stack)
        self.assertEqual(before, board.read_bytes())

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
