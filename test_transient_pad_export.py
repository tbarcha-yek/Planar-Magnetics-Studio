"""The shipped 2024 R2 script must reproduce Studio's benchmark at its normal entry point."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from benchmark_winding_field import ROOT, TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


class TransientExportTests(unittest.TestCase):
    def test_standalone_benchmark_and_native_entry_point(self):
        design = load_design(TRANSFORMER)
        example = ROOT / "maxwell_tests" / "pm_fwx_01_transient_pad_ports.py"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / example.name
            pm.export_maxwell_eddy_script(
                path, design.geometry, design.plan, design.stack, core=design.core, mat=design.material,
                material_grade="3C95_simple", gap_mm=design.gap_mm, t_adh_um=design.adhesive_um,
                f_hz=500e3, temp_C=100., I_primary_A=1., terminal_mode="transient_pad_port",
                short_pair=("P1", "S1"), match_jumper_barrels=True)
            code = path.read_text(encoding="utf-8")
            # Keep the shipped fixture frozen. Only the generator version may change.
            archived = example.read_text(encoding="utf-8")
            self.assertIn("# Planar Magnetics Studio 7.25.0", archived)
            self.assertEqual(code, archived.replace("# Planar Magnetics Studio 7.25.0",
                                                    "# Planar Magnetics Studio " + pm.__version__, 1))
            for node in ast.walk(ast.parse(code)):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse((node.module or "").startswith("planar_magnetics"))
                elif isinstance(node, ast.Import):
                    self.assertFalse(any(alias.name.startswith("planar_magnetics") for alias in node.names))
                self.assertNotIsInstance(node, (ast.JoinedStr, ast.AnnAssign))
                if isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, {"CopyDesign", "Paste", "DuplicateDesign"})
            script = {"__name__": "export_verification"}
            exec(compile(code, str(path), "exec"), script)
            self.assertNotIn("run_padport_aedt", script)  # No frequency-domain version gate in this file.
            self.assertEqual(script["_td_formulation"]("2024.2"), "TransientAPhiFormulation")
            self.assertNotIn("build_core_and_region", script)
            editor = Mock()
            script["build_region"](Mock(), Mock(), editor)
            self.assertEqual([call[0] for call in editor.method_calls], ["CreateRegion"])
            native = Mock()
            script["run_transient_padport_aedt"] = native
            desktop = Mock()
            desktop.GetProjectDirectory.return_value = folder
            output = Path(script["run_padport_comparison"](desktop))
            native.assert_called_once()
            args, kwargs = native.call_args
            self.assertEqual(args[3:], (["P1", "S1"], 500e3, "P1", "S1", 1.))
            self.assertEqual(len(args[2]["foils"]), 11)
            self.assertEqual(sum(len(s["barrels"]) for s in args[2]["sites"]), 36)
            self.assertAlmostEqual(args[2]["drill_mm"], args[2]["land_diameter_mm"])
            inputs = json.loads((output / "run_inputs.json").read_text(encoding="utf-8"))
            self.assertEqual(inputs["temp_C"], 100.)
            self.assertAlmostEqual(inputs["copper_sigma_S_m"], 44130128.0974, places=3)
            self.assertEqual(inputs["formulation"], "Transient A-Phi")
            self.assertEqual(inputs["contact_geometry"], "jumper-model barrels")
            self.assertEqual(inputs["transient_settings"], kwargs["settings"])
            self.assertTrue(kwargs["settings"]["refine"])
            self.assertIs(kwargs["precheck_only"], False)
            self.assertEqual(inputs["mu_r"], args[2]["core_mu_r"])
            self.assertGreater(inputs["mu_r"], 1.)
            self.assertEqual([slab["name"] for slab in args[2]["core_slabs"]],
                             ["BottomYoke", "BottomPosts", "TopPosts", "TopYoke"])

            script["PRECHECK_ONLY"] = True
            checked = Path(script["run_padport_comparison"](desktop))
            self.assertIs(native.call_args.kwargs["precheck_only"], True)
            self.assertEqual(native.call_args.args[2], args[2])
            self.assertTrue(json.loads((checked / "run_inputs.json").read_text())["precheck_only"])
            self.assertIn("mesh precheck complete", desktop.AddMessage.call_args.args[-1])


if __name__ == "__main__":
    unittest.main()
