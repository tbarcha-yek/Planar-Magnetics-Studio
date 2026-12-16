"""Saved C1 contact checks from the portable ZIP, with synthetic fields."""
from itertools import combinations
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import build_kit
from test_aphi_open_export import Reports
from test_aphi_pads import Port


def volume(box):
    x0, x1, y0, y1, z0, z1 = box
    return (x1 - x0) * (y1 - y0) * (z1 - z0)


class ContactTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        with ZipFile(build_kit.ARCHIVE) as archive:
            archive.extractall(folder)
        self.check = runpy.run_path(str(folder / "08_check_C1_contacts.py"))
        load = runpy.run_path(str(folder / "_case.py"))["load"]
        self.spec = load("_pads")["layout_spec"](case="C1")
        self.zones = {key: box for key, owner, box in load("_zones")["regions"]() if owner == "S1"}

    def test_centers_and_partition(self):
        centers = {"IN": (3.606988882, 10.580693146), "OUT": (-1.556910881, 10.911087591)}
        for side, _, strip, center, _ in self.check["locations"](self.spec, self.zones):
            x, y = centers.pop(side)
            self.assertAlmostEqual(center[0], x)
            self.assertAlmostEqual(center[1], y)
            for width in self.check["SIZES"]:
                window = self.check["square"](x, y, width)
                self.assertEqual(window[4:], (1.970, 2.040))
                parts = self.check["remainder"](strip, window) + [window]
                self.assertAlmostEqual(sum(map(volume, parts)), volume(strip))
                for a, b in combinations(parts, 2):
                    self.assertTrue(any(a[i+1] <= b[i] or b[i+1] <= a[i] for i in (0, 2, 4)))
        self.assertFalse(centers)

    def test_partition_error_is_flagged(self):
        def biased_sample(name, bounds):
            return volume(bounds) + (.02 if name == "OUT_outside_0" else 0.)

        rows = self.check["measure"](self.spec, self.zones, biased_sample)
        _, warnings = self.check["summarize"](rows, 100.)
        self.assertEqual(len(warnings), 1)
        self.assertIn("OUT partition mismatch", warnings[0])

    def test_reject_other_case_before_sampling(self):
        desktop = MagicMock()
        design = desktop.GetActiveProject.return_value.GetActiveDesign.return_value
        design.GetDesignType.return_value = "Maxwell 3D"
        design.GetSolutionType.return_value = "AC Magnetic APhi"
        design.GetName.return_value = "PM_C4_OpenP1"
        with self.assertRaisesRegex(ValueError, "PM_C1_OpenP1"):
            self.check["run"](desktop)
        design.SetActiveEditor.assert_not_called()

    def test_saved_fields_and_cleanup(self):
        desktop = MagicMock()
        project = desktop.GetActiveProject.return_value
        design = project.GetActiveDesign.return_value
        design.GetDesignType.return_value = "Maxwell 3D"
        design.GetSolutionType.return_value = "AC Magnetic APhi"
        design.GetName.return_value = "PM_C1_OpenP1"
        editor = design.SetActiveEditor.return_value
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetModelUnits.return_value = "mm"
        editor.GetObjectsInGroup.side_effect = lambda key: (
            ["CORE_TOP", "CORE_BOT", "Region"] if key == "Solids" else [editor.CreateBox.call_args.args[1][2]])
        tree = design.GetChildObject.return_value
        tree.GetChildNames.return_value = ["MyLayout_PM_W02"]
        tree.GetChildObject.return_value = Port({"Definition Port Name": "PM_W02", "Current": "1A",
            "Excitation Type": "Current", "Phase": "0deg", "Negative Terminal": "Ideal Ground"})

        class UniformFields(Reports):
            def GetSolutionDataPerVariation(self, kind, *args):
                if kind != "Fields":
                    return super().GetSolutionDataPerVariation(kind, *args)
                args_box = editor.CreateBox.call_args.args[0]
                params = dict(zip(args_box[1::2], args_box[2::2]))
                dx, dy, dz = (float(params[axis + "Size:="][:-2]) for axis in "XYZ")
                # 0.1 mW/mm^3 gives 0.00126 mW in both 0.30 mm windows combined.
                integral = dx * dy * dz * .1 * 44130128.1 / 500.
                return [SimpleNamespace(GetSweepValues=lambda *_: [500000.],
                                        IsDataComplex=lambda *_: False,
                                        GetRealDataValues=lambda *_: [integral])]

        fields = MagicMock()
        design.GetModule.side_effect = {
            "AnalysisSetup": SimpleNamespace(GetSetups=lambda: ["Setup1"]),
            "BoundarySetup": SimpleNamespace(GetDisplacementCurrent=lambda _: False),
            "ReportSetup": UniformFields("C1"), "FieldsReporter": fields}.__getitem__
        path = Path(self.check["run"](desktop))
        summary = path.read_text(encoding="utf-8")
        self.assertIn("Both 0.30 mm windows 0.001260 mW", summary)
        self.assertNotIn("CHECK", summary)
        self.assertEqual(len(path.with_name("windows.csv").read_text().splitlines()), 21)
        self.assertEqual(editor.Delete.call_count, 20)
        self.assertEqual(fields.DeleteNamedExpr.call_count, 20)
        project.Save.assert_not_called()
        design.Analyze.assert_not_called()
        design.AnalyzeAll.assert_not_called()
