"""Offline geometry, phasor and cleanup checks for the standalone C2P diagnostic."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import build_kit


class C2PCurrentTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = runpy.run_path(str(build_kit.HERE / "11_build_C2P_pins.py"))["C2_MODEL"]
        with TemporaryDirectory() as folder, ZipFile(build_kit.ARCHIVE) as archive:
            cls.checker = runpy.run_path(archive.extract("13_check_C2P_currents.py", folder))

    def test_midgap_windows_match_c2p(self):
        layers = self.model["layers"][:11]
        for i, (_, z) in enumerate(self.checker["GAPS"]):
            low = layers[i + 1]["z_mm"] + layers[i + 1]["thickness_mm"]
            high = layers[i]["z_mm"]
            self.assertAlmostEqual(z, (high + low) / 2)
            self.assertLess(low, z - .04)
            self.assertLess(z + .04, high)
        for n in (7, 8, 9):
            name = "V%03d" % n
            barrels = self.model["sites"][n - 1]["barrels"]
            self.assertEqual(list(map(tuple, barrels)), list(self.checker["BARRELS"][name]))
            for x, y in barrels:
                self.assertTrue(9.55 + .25 < y < 12.25 - .25)
                for group, left, right in self.checker["GROUPS"]:
                    if group in (name, "ALL"):
                        self.assertTrue(left + .25 < x < right - .25)
                    else:
                        self.assertTrue(x + .25 < left or x - .25 > right)

    def test_foil_sections_exclude_neighbor_layers(self):
        for turn in self.checker["TURNS"]:
            for n in turn:
                for sign in (-1, 1):
                    x0, x1, y0, y1, z0, z1 = self.checker["foil_bounds"](n, sign)
                    self.assertTrue(x0 < sign * 6 < x1 and y0 < 0 < y1)
                    included = [layer["name"] for layer in self.model["layers"][:11]
                                if layer["z_mm"] + layer["thickness_mm"] > z0 + 1.e-9
                                and layer["z_mm"] < z1 - 1.e-9]
                    self.assertEqual(included, ["L%02d" % n])

    def test_signed_cancellation_and_loss_partition(self):
        def read(tag, bounds, unit):
            if unit is None:
                x0, x1, y0, y1, z0, z1 = bounds
                return (x1 - x0) * (y1 - y0) * (z1 - z0)
            if unit[2]:
                self.assertEqual(unit[2], -1.)
                return {"V007": .3 + .5j, "V008": .7 - .5j, "V009": -1., "ALL": 0.,
                        "01": 5 + 7j, "02": -5 - 7j, "03": -.8, "04": -.2}[tag.split("_")[-1]]
            self.assertEqual(unit[1], -1. if tag.startswith("right") else 1.)
            return 1. / 3

        lines, flags = self.checker["evaluate"](read, "synthetic")
        self.assertEqual(flags, [])
        self.assertIn("V009 01..04 sheet", "\n".join(lines))

    def test_unbalanced_return_is_flagged(self):
        _, flags = self.checker["evaluate"](lambda tag, box, unit: 0 if unit else 1, "test")
        self.assertIn("01-02 sheet return", flags)
        self.assertIn("02-03 slab return", flags)
        self.assertIn("right T2", flags)

    def test_slab_units_and_expression_cleanup(self):
        design, editor, fields, report = [MagicMock() for _ in range(4)]
        design.GetModule.side_effect = {"FieldsReporter": fields, "ReportSetup": report}.__getitem__
        editor.GetObjectsInGroup.side_effect = lambda group: [editor.CreateBox.call_args.args[1][2]]
        row = MagicMock()
        report.GetSolutionDataPerVariation.return_value = [row]
        row.GetSweepValues.return_value = [500000.]
        row.GetRealDataValues.side_effect = [[-80.e-6], [8.e-6]]
        row.IsDataComplex.return_value = False
        args = (design, editor, (-3.95, -1.30, 9.55, 12.25, 1.8665, 1.9465), (0., 0., -1.))
        self.assertAlmostEqual(self.checker["measure"](*args), -1 + .1j)
        row.GetSweepValues.return_value = [400000.]
        row.GetRealDataValues.side_effect = [[1.]]
        with self.assertRaisesRegex(ValueError, "500 kHz"):
            self.checker["measure"](*args)
        self.assertEqual(editor.Delete.call_count, 2)
        self.assertEqual(fields.DeleteNamedExpr.call_count, 3)
        self.assertEqual(row.ReleaseData.call_count, 3)
        design.Analyze.assert_not_called()
        design.Save.assert_not_called()
