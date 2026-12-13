"""Saved-field copper extraction, calculator operations and analysis geometry."""
import ast
import csv
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from maxwell_tests import pm_fwx_01_short_breakdown as bd


class ShortBreakdownTests(unittest.TestCase):
    def test_slab_bounds_coincide_with_published_builder_without_gaps(self):
        rows = bd.slabs()
        self.assertEqual((-1, 3.34), (rows[0][2], rows[-1][3]))
        self.assertTrue(all(a[3] == b[2] for a, b in zip(rows, rows[1:])))
        layer_bounds = {layer: (a, b) for kind, layer, a, b in rows if kind == "foil_level"}
        self.assertEqual(set(layer_bounds), set(range(1, 12)))
        builder = Path(__file__).with_name("maxwell_tests") / "pm_fwx_01_build_eddy.py"
        centers = set()
        measured_layers = set()
        for cmd in ast.parse(builder.read_text()).body:
            if not isinstance(cmd, ast.Expr) or not isinstance(cmd.value, ast.Call):
                continue
            call = cmd.value
            if not isinstance(call.func, ast.Attribute):
                continue
            if call.func.attr == "CreatePolyline":
                props, attrs = (ast.literal_eval(x) for x in call.args)
                name = attrs[attrs.index("Name:=") + 1]
                if "_t" in name and "_L" in name:
                    port, turn, layer = name.split("_")
                    layer = int(layer[1:])
                    self.assertEqual(port, bd.layer_port(layer))
                    if port == "S1":
                        self.assertEqual(turn, "t1" if layer in (1, 5, 9) else "t2")
                    pt = next(p for p in props if isinstance(p, list) and p[0] == "NAME:PolylinePoints")[1]
                    v = float(pt[pt.index("Z:=") + 1][:-2])
                    self.assertAlmostEqual(v, layer_bounds[layer][0])
                    measured_layers.add(layer)
            elif call.func.attr == "CreateCylinder":
                props, attrs = (ast.literal_eval(x) for x in call.args)
                name = attrs[attrs.index("Name:=")+1]
                if name.startswith(("VIA", "PIN")):
                    y = float(props[props.index("YCenter:=")+1][:-2])
                    radius = float(props[props.index("Radius:=")+1][:-2])
                    centers.add((y, radius))
        self.assertEqual(measured_layers, set(layer_bounds))
        self.assertTrue(centers)
        self.assertTrue(all(abs(y) - r > bd.CUT_LENGTH_MM / 2 for y, r in centers))

    def test_temp_box_global_nonmodel_and_cleanup_after_field_error(self):
        editor = MagicMock()
        editor.GetActiveCoordinateSystem.return_value = "Local"
        with self.assertRaisesRegex(ValueError, "Global"):
            with bd.sample_box(editor, "probe", (0, 0, 0, 4, 5, 6)):
                pass
        editor.CreateBox.assert_not_called()
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetObjectsInGroup.return_value = ["probe"]
        with self.assertRaisesRegex(RuntimeError, "invalid fields"):
            with bd.sample_box(editor, "probe", (0, 0, 0, 4, 5, 6)):
                raise RuntimeError("invalid fields")
        props = editor.CreateBox.call_args.args[1]
        self.assertEqual(props[props.index("Flags:=")+1], "NonModel#")
        self.assertEqual(props[props.index("PartCoordinateSystem:=")+1], "Global")
        editor.Delete.assert_called_once_with(["NAME:Selections", "Selections:=", "probe"])

    def test_watts_and_signed_current_si_values_and_cleanup(self):
        fields, report = MagicMock(), MagicMock()
        with patch.object(bd.sc, "read_si", return_value=complex(-4e-4, 0)):
            self.assertAlmostEqual(bd.measure(fields, report, "TEST", "S1", "cut", "Imag"), -2.)
        self.assertEqual([c.args[0] for c in fields.CalcOp.call_args_list],
                         ["ScalarY", "Imag", "Domain", "Integrate"])
        self.assertEqual([c.args[0] for c in fields.EnterVol.call_args_list], ["S1", "cut"])
        fields.EnterSurf.assert_not_called()
        fields.DeleteNamedExpr.assert_called_once()
        fields.reset_mock()
        with patch.object(bd.sc, "read_si", return_value=complex(0.0101)):
            self.assertEqual(bd.measure(fields, report, "TEST", "P1"), 0.0101)
        self.assertEqual([c.args[0] for c in fields.CalcOp.call_args_list], ["Integrate"])
        with patch.object(bd.sc, "read_si", side_effect=ValueError("no fields")):
            with self.assertRaisesRegex(ValueError, "no fields"):
                bd.measure(fields, report, "TEST", "P1")
        self.assertEqual(fields.DeleteNamedExpr.call_count, 2)

    def test_through_cut_current_sums_for_parallel_foils_complex_and_signed(self):
        current = {2: 1, 4: 1, 6: 1, 8: 1, 10: 1}
        current.update({1: -0.36 + .03j, 5: -1.02 - .05j, 9: -1.12 + .02j,
                        3: -.75 + .12j, 7: -.76 - .02j, 11: -.99 - .10j})
        result = bd.current_summary(current, {"P1": 1, "S1": 2.5})
        self.assertEqual(sum("closure error 0.000%" in s for s in result), 7)
        current[5] = -current[5]
        self.assertTrue(any("CHECK" in s for s in bd.current_summary(current, {"P1": 1, "S1": 2.5})))

    def test_native_regions_not_calibrated_to_reference_data(self):
        design = MagicMock()
        active = {}
        @contextmanager
        def sample(editor, name, bounds):
            active[name] = bounds
            try:
                yield name
            finally:
                del active[name]

        def measure(fields, report, prefix, port, region=None, component=None):
            # A homogeneous synthetic unit loss per mm produces an exact slab sum.
            if component:
                if component == "Imag":
                    return 0.
                return 1. if port == "P1" else -2.5 / 3
            return 4.34 if region is None else active[region][5] - active[region][2]

        with TemporaryDirectory() as directory, patch.object(bd, "validate"), \
                patch.object(bd, "sample_box", sample), patch.object(bd, "measure", measure), \
                patch.object(bd, "read_port_current", side_effect=[1, 2.5]):
            bd.write_copper_breakdown(design, directory)
            summary = (Path(directory) / "breakdown_summary.txt").read_text()
            self.assertEqual(summary.count("vs. whole winding:"), 2)
            self.assertEqual(summary.count("closure error 0.000%"), 7)
            self.assertNotIn("CHECK", summary)
            with (Path(directory) / "copper_slabs.csv").open() as out:
                self.assertEqual(len(list(csv.DictReader(out))), len(bd.slabs()) * 2)
            with (Path(directory) / "foil_currents.csv").open() as out:
                self.assertEqual(len(list(csv.DictReader(out))), 11)
        design.Analyze.assert_not_called()
        self.assertFalse(active)
