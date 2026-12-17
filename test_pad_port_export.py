"""Offline reference checks for the device-terminal Maxwell export."""
import ast
import csv
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import numpy as np

from benchmark_winding_field import ROOT, TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


def export_case(path, design, **overrides):
    options = dict(core=design.core, gap_mm=design.gap_mm, mat=design.material,
                   t_adh_um=design.adhesive_um, f_hz=500e3, temp_C=100.,
                   I_primary_A=1., terminal_mode="pad_port", short_pair=("P1", "S1"))
    options.update(overrides)
    pm.export_maxwell_eddy_script(path, design.geometry, design.plan, design.stack, **options)
    return path.read_text(encoding="utf-8")


class PadPortExportTests(unittest.TestCase):
    def test_barrel_comparison_changes_only_lands_and_top_contact_patches(self):
        design = load_design(TRANSFORMER)
        layouts = {}
        with TemporaryDirectory() as folder:
            desktop = Mock()
            desktop.GetProjectDirectory.return_value = folder
            for matched in (False, True):
                code = export_case(Path(folder) / "geometry.py", design, match_jumper_barrels=matched)
                runtime = {"__name__": "pad_export_under_test"}
                exec(compile(code, "<exported script>", "exec"), runtime)
                self.assertIs(runtime["MATCH_JUMPER_BARRELS"], matched)
                solver = Mock()
                runtime["run_padport_aedt"] = solver
                out = runtime["run_padport_comparison"](desktop)
                solver.assert_called_once()
                _, path, layout, names, freq, primary, secondary, current = solver.call_args.args
                self.assertEqual((path, names, freq, primary, secondary, current),
                                 (out, ["P1", "S1"], 500e3, "P1", "S1", 1.))
                inputs = json.loads((Path(out) / "run_inputs.json").read_text(encoding="utf-8"))
                self.assertEqual(inputs["contact_geometry"],
                                 "jumper-model barrels" if matched else "PCB annular lands")
                self.assertEqual(inputs["land_diameter_mm"], layout["land_diameter_mm"])
                self.assertEqual(inputs["top_contact_diameter_mm"], layout["contact_diameter_mm"])
                layouts[matched] = layout

        pad, barrel = layouts[False], layouts[True]
        self.assertEqual(set(pad), set(barrel))
        self.assertEqual({key for key in pad if pad[key] != barrel[key]},
                         {"land_diameter_mm", "contact_diameter_mm", "contact_offset_mm"})
        self.assertAlmostEqual(barrel["land_diameter_mm"], .50)
        self.assertAlmostEqual(barrel["contact_offset_mm"], .2325)
        self.assertAlmostEqual(barrel["contact_diameter_mm"], .028)
        outer = barrel["drill_mm"] / 2.
        inner = outer * (1. - barrel["plating_percent"] / 100.)
        for layout, r_min, r_max in ((pad, outer, pad["land_diameter_mm"] / 2.),
                                     (barrel, inner, outer)):
            center = layout["contact_offset_mm"]
            radius = layout["contact_diameter_mm"] / 2.
            self.assertGreater(center - radius, r_min)
            self.assertLess(center + radius, r_max)

    def test_layout_preserves_foil_heights_and_physical_through_barrel_clusters(self):
        from planar_magnetics_pad_layout import layout_spec

        for path in (TRANSFORMER, ROOT / "examples" / "01_forward_ungapped.json"):
            with self.subTest(path=path.stem):
                design = load_design(path)
                d, plan, stack = design.geometry, design.plan, design.stack
                spec = layout_spec(d, plan, stack, 1.5, 100.)
                foils, vias, _ = pm.assemble_stack3d(d, plan, stack)
                self.assertEqual([w for w, port in spec["windings"]], [w.name for w in plan.windings])
                self.assertEqual(len({port for _, port in spec["windings"]}), len(plan.windings))
                signals = [row for row in spec["layers"] if row["signal"]]
                self.assertEqual(len(signals), len(stack.layer_windings))
                self.assertCountEqual([(f["layer"], f["winding"]) for f in spec["foils"]],
                                      [(signals[p.layer]["name"], p.winding) for p in foils])
                for p in foils:
                    self.assertAlmostEqual(signals[p.layer]["z_mm"], p.z_mm)
                    self.assertAlmostEqual(signals[p.layer]["thickness_mm"],
                                           .001 * pm.CU_WEIGHTS_UM[stack.cu_weight])
                self.assertEqual(len(spec["sites"]), len(vias))
                for site, column in zip(spec["sites"], vias):
                    self.assertEqual((site["winding"], site["kind"]), (column.winding, column.kind))
                    expected_xy = [(x, y) for x, y, _ in pm._site_barrels(d, column.angle_deg)]
                    np.testing.assert_allclose(site["barrels"], expected_xy, atol=1e-8)
                self.assertAlmostEqual(spec["drill_mm"], .50)
                self.assertAlmostEqual(spec["drill_mm"] * spec["plating_percent"] / 200, .035)
                self.assertAlmostEqual(spec["sigma_S_m"], 1000. / pm._rho_cu(100.))
                self.assertEqual(len(spec["cutouts"]), 3)     # center pole and both return legs
                # Entire positive/negative contact face must land on the via's
                # top annulus. A padstack spanning a layer or touching the drill
                # would change the physical terminal used by the comparison.
                offset, radius = spec["contact_offset_mm"], spec["contact_diameter_mm"] / 2
                self.assertGreater(offset - radius, spec["drill_mm"] / 2)
                self.assertLess(offset + radius, spec["land_diameter_mm"] / 2)

    def test_pm_fwx_reference_is_reproducible_and_self_contained(self):
        example = ROOT / "maxwell_tests" / "pm_fwx_01_pad_ports.py"
        with TemporaryDirectory() as directory:
            code = export_case(Path(directory) / example.name, load_design(TRANSFORMER),
                               material_grade="3C95_simple", match_jumper_barrels=True)
        # Keep the shipped fixture frozen. Only the generator version may change.
        archived = example.read_text(encoding="utf-8")
        self.assertIn("# Planar Magnetics Studio 7.25.0", archived)
        self.assertEqual(code, archived.replace("# Planar Magnetics Studio 7.25.0",
                                                "# Planar Magnetics Studio " + pm.__version__, 1))
        self.assertNotIn("/workspace/scratch/", code)
        tree = ast.parse(code)
        # Tools > Run Script on the target workstation uses embedded IronPython.
        # An accidental f-string or annotation prevents the entire file loading.
        self.assertFalse(any(isinstance(node, (ast.JoinedStr, ast.AnnAssign))
                             for node in ast.walk(tree)))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                self.assertFalse((node.module or "").startswith("planar_magnetics"))
            if isinstance(node, ast.Import):
                self.assertFalse(any(a.name.startswith("planar_magnetics") for a in node.names))

    def test_gapped_export_preserves_gap_bondline_and_board_position(self):
        design = load_design(ROOT / "examples" / "02_flyback_gapped.json")
        with TemporaryDirectory() as directory:
            code = export_case(Path(directory) / "placed.py", design, t_adh_um=15.,
                               pcb_bottom_clearance_mm=.30)
        tree = ast.parse(code)
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build_core_and_region"]
        namespace = {}
        exec(compile(tree, "<generated core>", "exec"), namespace)
        project, editor = Mock(), Mock()
        namespace["build_core_and_region"](project, Mock(), editor)
        poles = {}
        for call in editor.CreateCylinder.call_args_list:
            geom, props = call.args
            name = props[props.index("Name:=")+1]
            start = float(geom[geom.index("ZCenter:=")+1][:-2])
            height = float(geom[geom.index("Height:=")+1][:-2])
            poles[name] = start, start + height
        self.assertEqual(set(poles), {"POLE_BOT", "POLE_TOP"})
        self.assertAlmostEqual(poles["POLE_BOT"][0], -.30)
        self.assertAlmostEqual(poles["POLE_TOP"][0] - poles["POLE_BOT"][1], .215)
        editor.CreateRegion.assert_called_once()
        ferrite = project.GetDefinitionManager.return_value.AddMaterial.call_args.args[0]
        self.assertEqual(float(ferrite[ferrite.index("conductivity:=")+1]), 0.)

    def test_older_desktop_stops_before_creating_any_copper_or_project(self):
        from planar_magnetics_pad_aedt import run_padport_aedt

        desktop = Mock()
        desktop.GetVersion.return_value = "2024.2.0"
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, "2025 R2"):
                run_padport_aedt(desktop, folder, {}, ["P1", "S1"], 500e3, "P1", "S1")
            self.assertEqual(list(Path(folder).iterdir()), [])
        desktop.NewProject.assert_not_called()


class PadPortResultsTests(unittest.TestCase):
    def test_single_winding_reports_copper_even_without_optional_terminal_quantities(self):
        from planar_magnetics_pad_results import _pp_collect_results

        def solve(label, drives):
            self.assertEqual(drives, {"L1": ("Current", 1.)})
            return {"ports": {}, "copper_W": .015, "magnetic_J": None}

        with TemporaryDirectory() as folder:
            _pp_collect_results(folder, ["L1"], 500e3, "L1", None, solve)
            with (Path(folder) / "rac_matrix.csv").open(newline="") as f:
                row, = csv.DictReader(f)
            self.assertFalse((Path(folder) / "direct_short.csv").exists())
        self.assertEqual(float(row["Rac_mOhm"]), 30.)
        self.assertEqual((row["L_energy_uH"], row["Rterminal_mOhm"], row["Lterminal_uH"]), ("", "", ""))

    def test_failed_source_readback_does_not_publish_a_result_matrix(self):
        from planar_magnetics_pad_results import _pp_collect_results

        def solve(label, drives):
            return {"ports": {"P1": {"I": -1.}}, "copper_W": .021}

        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "imposed"):
                _pp_collect_results(folder, ["P1"], 500e3, "P1", None, solve)
            self.assertFalse((Path(folder) / "rac_matrix.csv").exists())

    def test_peak_normalized_copper_matrix_and_separately_solved_differential_short(self):
        from planar_magnetics_pad_results import _pp_collect_results

        names = ["P1", "S1", "S2"]
        freq = 500e3
        omega = 2 * math.pi * freq
        # Allow losses outside the winding copper so Re(Z) cannot stand in for
        # its copper-only Rac. A negative mutual term tests the IN/OUT polarity.
        copper = .001 * np.array([[50., -9., 2.], [-9., 8., 1.], [2., 1., 15.]])
        inductance = 1e-6 * np.array([[80., -18., 9.], [-18., 8., -1.], [9., -1., 12.]])
        impedance = copper + np.diag([.008, .002, .003]) + 1j * omega * inductance
        current_short = np.array([.25, -.25*impedance[1, 0]/impedance[1, 1], 0.])
        drives_seen = []

        def solve(_label, drives):
            self.assertEqual(set(names), set(drives))
            modes, values = zip(*(drives[name] for name in names))
            i = np.asarray(values, dtype=complex)
            drives_seen.append((modes, values))
            if "Voltage" in modes:
                self.assertEqual(modes, ("Current", "Voltage", "Current"))
                self.assertEqual(values, (.25, 0., 0.))
                i = current_short
            v = impedance @ i
            return {"ports": {n: {"V": vk, "I": ik} for n, vk, ik in zip(names, v, i)},
                    "copper_W": .5 * np.vdot(i, copper @ i).real,
                    "magnetic_J": .25 * np.vdot(i, inductance @ i).real}

        with TemporaryDirectory() as folder:
            _pp_collect_results(folder, names, freq, "P1", "S1", solve, short_peak_A=.25)
            with (Path(folder) / "rac_matrix.csv").open(newline="") as fh:
                matrix = list(csv.DictReader(fh))
            with (Path(folder) / "direct_short.csv").open(newline="") as fh:
                short = {row["quantity"]: float(row["value"]) for row in csv.DictReader(fh)}
        self.assertEqual(len(matrix), 9)
        self.assertCountEqual((tuple(row[key] for key in ("row_port", "column_port")) for row in matrix),
                              [(a, b) for a in names for b in names])
        for row in matrix:
            i, j = names.index(row["row_port"]), names.index(row["column_port"])
            self.assertAlmostEqual(float(row["frequency_Hz"]), freq)
            self.assertAlmostEqual(float(row["Rac_mOhm"]), 1e3 * copper[i, j])
            self.assertAlmostEqual(float(row["L_energy_uH"]), 1e6 * inductance[i, j])
            self.assertAlmostEqual(float(row["Rterminal_mOhm"]), 1e3 * impedance[i, j].real)
        self.assertEqual(len(drives_seen), 7)
        expected_r = np.vdot(current_short, copper @ current_short).real / .25**2
        self.assertAlmostEqual(short["Rsc_copper_mOhm"], 1e3 * expected_r)
        self.assertAlmostEqual(short["Isec_peak_real_A"], current_short[1].real)
        self.assertAlmostEqual(short["Isec_peak_imag_A"], current_short[1].imag)
        z_sc = np.dot(impedance[0], current_short) / current_short[0]
        self.assertAlmostEqual(short["Lsc_terminal_nH"], 1e9*z_sc.imag/omega)


if __name__ == "__main__":
    unittest.main()
