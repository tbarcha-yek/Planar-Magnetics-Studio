"""End-to-end offline checks. Simulated AEDT observations never go into a release kit."""
import csv
import importlib.util
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from benchmark_winding_field import TRANSFORMER, load_design
import planar_magnetics_foil_validation as fv
from planar_magnetics_foil_results import COLUMNS
from test_q3d_layers import keyed
from test_foil_schematic import instrument


def export(folder, **kw):
    d = load_design(TRANSFORMER)
    options = dict(core=d.core, mat=d.material, material_grade="3C95_simple",
                   frequency_hz=500000., temp_C=100., drive="S1")
    options.update(kw)
    return fv.export_foil_kit(folder, d.geometry, d.plan, d.stack, **options)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Ring fields require SciPy")
class FoilKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.case = export(tmp.name)
        cls.folder = Path(cls.case["output_dir"])

    def replay(self, version):
        path = self.folder / "01_build_foil_circuit.py"
        desktop = MagicMock()
        desktop.GetVersion.return_value = version
        instrument(desktop, self.case["design"])
        with patch.dict(sys.modules, ScriptEnv=MagicMock()):
            exec(compile(path.read_text(encoding="utf8"), str(path), "exec"),
                 dict(__name__="__main__", __file__=str(path), oDesktop=desktop))
        return desktop

    def test_correct_solution_and_no_matrix_or_resolve(self):
        for version, solver in (("2026.1.4", "AC Magnetic"), ("2024.2", "EddyCurrent")):
            desktop = self.replay(version)
            project = desktop.NewProject.return_value
            self.assertEqual([call.args for call in project.InsertDesign.call_args_list],
                             [("Maxwell 3D", self.case["design"], solver, ""),
                              ("Maxwell Circuit", "Foil_Circuit", "", "")])
            self.assertEqual(project.SetActiveDesign.call_args.args, ("Foil_Circuit",))
            self.assertEqual(desktop.schematic.pages, ["Page1","Page2"])
            self.assertEqual(len(desktop.schematic.parts), 13)
            self.assertEqual(len(desktop.schematic.grounds), 2)
            design = desktop.field_design
            boundary = design.GetModule.return_value
            self.assertEqual(boundary.AssignWindingGroup.call_count, 11)
            self.assertEqual(boundary.AddWindingTerminals.call_count, 11)
            for f, assignment in zip(self.case["foils"], boundary.AssignWindingGroup.call_args_list):
                group = assignment.args[0]
                self.assertEqual(group[0], "NAME:"+f["port"])
                self.assertEqual(keyed(group)["Type"], "External")
                self.assertEqual(keyed(group)["ParallelBranchesNum"], "1")
                self.assertTrue(keyed(group)["IsSolid"])
            effects = boundary.SetEddyEffect.call_args.args[0][1][1:]
            self.assertEqual(len(effects), 15)
            for entry in effects:
                body = keyed(entry)
                self.assertFalse(body["Displacement Current"])
                self.assertEqual(body["Eddy Effect"], body["Object Name"].startswith("Foil_L"))
            boundary.SetCoreLoss.assert_called_once_with(["CORE_BOT", "CORE_TOP"], False)
            boundary.AssignMatrix.assert_not_called()
            design.Analyze.assert_not_called()
            design.AnalyzeAll.assert_not_called()
            args = boundary.InsertSetup.call_args.args
            self.assertEqual(args[0], solver)
            self.assertEqual(keyed(args[1])["Frequency"], "500000Hz")
            self.assertTrue(keyed(args[1])["SaveAllFields"])
            self.assertFalse(keyed(args[1])["HasSweepSetup"])
            sph = self.folder / "Foil_Circuit_from_AEDT.sph"
            boundary.EditExternalCircuit.assert_called_once_with(str(sph), ["I642","I641"], [1,1], [], [])
            self.assertTrue(sph.is_file())
            sph.unlink()
            project.Save.assert_called_once_with()
            project.SaveAs.assert_called_once_with(str(self.folder / (self.case["design"]+".aedt")), False)
            source = (self.folder/"01_build_foil_circuit.py").read_text()
            self.assertIn("44130128.1", source)
            self.assertIn('"permeability:=", "3000"', source)
            self.assertNotIn("JMP_", source)
            self.assertNotIn("VIA_", source)
            self.assertNotIn("core_loss", source)
            self.assertNotIn(str(self.case["foils"][0]["real_A_peak"]), source)

    def test_unpublished_failures_and_existing_results_preserved(self):
        with TemporaryDirectory() as temp:
            with patch.object(fv, "readback_script", side_effect=RuntimeError("failed generation")):
                with self.assertRaises(RuntimeError):
                    export(temp)
            self.assertEqual(list(Path(temp).iterdir()), [])
            with self.assertRaises(ValueError):
                export(temp, drive="missing")
            with self.assertRaises(ValueError):
                export(temp, peak_A=-1.)
            with self.assertRaises(ValueError):
                export(temp, frequency_hz=math.nan)
        existing = self.folder / (self.case["design"]+".aedt")
        existing.write_text("original")
        try:
            with self.assertRaises(IOError):
                self.replay("2026.1")
            second = export(self.folder.parent)
            self.assertNotEqual(second["output_dir"], self.case["output_dir"])
            self.assertEqual(existing.read_text(), "original")
        finally:
            existing.unlink()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"foil_measurements.csv"
        self.manifest = self.path.with_name("case.json")
        self.manifest.write_bytes((self.folder/"case.json").read_bytes())
        foils = self.case["foils"]
        total = sum(f["loss_mW"] for f in foils)
        self.data = [[self.case["case_id"], 500000, f["layer"], f["real_A_peak"],
                      f["imag_A_peak"], f["loss_mW"], total] for f in foils]

    def compare(self):
        with self.path.open("w", newline="", encoding="utf-8-sig") as fh:
            csv.writer(fh).writerows([COLUMNS, *reversed(self.data)])
        return fv.compare_measurements(self.path)

    def test_exact_reordered_matched_case_and_open_foil(self):
        result = self.compare()
        self.assertLess(result["max_kcl_A"], 1.e-8)
        self.assertAlmostEqual(result["total_error_pct"], 0)
        self.assertEqual([(w["winding"], w["count"]) for w in result["windings"]],
                         [("P1", 5), ("S1", 6)])
        self.assertAlmostEqual(sum(w["measured_mW"] for w in result["windings"]),
                               result["measured_total_mW"])
        rows = result["rows"]
        self.assertEqual([r["layer"] for r in rows], list(range(1,12)))
        for r in rows:
            self.assertEqual(r["loss_error_pct"], 0.)
            if r["winding"] == "P1":
                self.assertIsNone(r["current_error_pct"])
                self.assertIsNone(r["phase_error_deg"])
                self.assertGreater(r["predicted_mW"], 0)
            else:
                self.assertEqual(r["current_error_pct"], 0.)
                self.assertEqual(r["phase_error_deg"], 0.)
        self.assertEqual(self.compare()["report_path"], result["report_path"])
        with Path(result["report_path"]).open(encoding="utf-8-sig") as report:
            self.assertEqual(len(list(csv.DictReader(report))), 11)
        self.data[0][4] += .01
        self.data[4][4] -= .01
        for row in self.data:
            row[5] *= 1.25
            row[6] *= 1.25
        changed = self.compare()
        self.assertNotEqual(changed["report_path"], result["report_path"])
        self.assertAlmostEqual(changed["rows"][0]["current_error_A"], .01)
        self.assertLess(changed["rows"][0]["phase_error_deg"], 0.)
        self.assertAlmostEqual(changed["rows"][0]["loss_error_pct"], -20.)
        self.assertAlmostEqual(changed["total_error_pct"], -20.)
        self.assertAlmostEqual(changed["windings"][0]["loss_error_pct"], -20.)

    def test_reject_corruption_wrong_phasor_sign_wrong_case_and_imbalance(self):
        for col, value in ((0,"other"), (1,400000.), (2,2), (2,42),
                           (3,"nan"), (4,"inf"), (5,-1.), (5,0.), (6,1.)):
            with self.subTest(column=col, bad=value):
                saved = self.data[0][col]
                self.data[0][col] = value
                with self.assertRaises(ValueError):
                    self.compare()
                self.data[0][col] = saved
        # A unit change or a polarity flip can leave correct relative sharing.
        for scale in (1./math.sqrt(2), -1.):
            with self.subTest(scale=scale):
                for row in self.data:
                    row[3] *= scale
                    row[4] *= scale
                with self.assertRaisesRegex(ValueError, "current balance"):
                    self.compare()
                for row in self.data:
                    row[3] /= scale
                    row[4] /= scale
        last = self.data.pop()
        with self.assertRaises(ValueError):
            self.compare()
        self.data.append(last)
        manifest = json.loads(self.manifest.read_text())
        manifest["drive"] = "P1"
        self.manifest.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "case.json"):
            self.compare()
        self.assertFalse(self.path.with_name("foil_comparison.csv").exists())
