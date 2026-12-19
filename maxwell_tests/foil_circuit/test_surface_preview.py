"""Offline checks for 10d, using the original experiment 10 Maxwell doubles."""
import importlib.util
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("test_refinement", HERE / "test_refinement.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class SurfacePreview(unittest.TestCase):
    tearDown = fixtures.Refinement.tearDown
    restore = fixtures.Refinement.restore
    archive = fixtures.Refinement.archive
    activate = fixtures.Refinement.activate

    def setUp(self):
        fixtures.Refinement.setUp(self)
        (self.root / "09_check_foil_diffusion.py").unlink()
        self.preview = runpy.run_path(str(HERE / "10d_preview_foil_surface.py"))
        for method in (self.source.d.AnalyzeAll, self.copy.d.Analyze, self.copy.d.AnalyzeAll,
                       self.copy.node.SetPropValue, self.copy.setup.InsertSetup):
            self.addCleanup(method.assert_not_called)

    def execute(self):
        return Path(self.preview["run"](self.desktop, str(self.root)))

    def test_only_surface_limit_changes(self):
        folder = self.execute()
        self.assertTrue(folder.name.startswith("PM10_D025_"))
        self.assertEqual(self.copy.p.GetName(), folder.name)
        self.assertTrue((folder / "initial.ms").is_file())
        self.assertFalse((folder / "foil_measurements.csv").exists())
        self.assertFalse((folder / "final.ms").exists())
        report = (folder / "experiment.txt").read_text(encoding="utf-8")
        for term in ("10d", "10c", "0.030mm", "0.25mm"):
            self.assertIn(term, report)
        self.copy.d.GenerateMesh.assert_called_once_with(["Setup1"])
        self.copy.mesh.AssignSkinDepthOp.assert_called_once()
        args, = self.copy.mesh.AssignSkinDepthOp.call_args.args
        baseline = runpy.run_path(str(HERE / "10c_preview_foil_depth.py"))
        other = fixtures.Project()
        baseline["seed"](other.mesh, other.ed, lambda message: None)
        old, = other.mesh.AssignSkinDepthOp.call_args.args
        expected = list(old)
        index = expected.index("SurfTriMaxLength:=") + 1
        self.assertEqual(expected[index], "0.50mm")
        expected[index] = "0.25mm"
        self.assertEqual(args, expected)
        self.assertCountEqual(args[args.index("Faces:=") + 1], fixtures.FACES)
        self.assertEqual(args[args.index("SkinDepth:=") + 1], "0.030mm")
        self.assertEqual(args[args.index("NumLayers:=") + 1], 3)

    def test_preview_as_source(self):
        self.source.p.GetName.return_value = "PM10_C030_previous"
        with self.assertRaises(ValueError):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_wrong_loss(self):
        self.source.row.GetRealDataValues.return_value = [0.003222631996]
        with self.assertRaises(ValueError):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_hidden_control_remains_unverified(self):
        for project in (self.source, self.copy):
            project.node.GetPropNames.side_effect = lambda: ["PercentError"]
        self.assertIn("UNKNOWN", (self.execute() / "experiment.txt").read_text(encoding="utf-8"))

    def test_changed_loss_control(self):
        self.copy.node.SetPropValue.side_effect("LossAdaptiveCtrl", 0.5)
        with self.assertRaises(ValueError):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_visible_setup_labels(self):
        # These exact display names appeared in the original Maxwell 2026 R1.4 log.
        for key, original, altered in (
                ("Frequency Setup", "500 kHz", "250 kHz"),
                ("Max. Number of Passes", 20, 30),
                ("Min. Number of Passes", 16, 5),
                ("Min. Converged Passes", 1, 3),
                ("Percent Refine", 30, 40),
                ("Use higher order shape functions", False, True)):
            with self.subTest(key=key):
                self.source.node.GetPropNames.side_effect = lambda: [key, "PercentError"]
                set_value = self.source.node.SetPropValue.side_effect
                inspect = self.preview["inspect_setup"]
                set_value(key, original)
                before = inspect(self.source.d, "Source", lambda msg: None)
                set_value(key, altered)
                after = inspect(self.source.d, "Restored", lambda msg: None)
                with self.assertRaises(ValueError):
                    self.preview["compare_setup"](before, after, before[2])

    def mock_mesh_properties(self):
        child = Mock()
        props = {"Surface Triangle Length": "250 µm", "Skin Depth": "3e-5m",
                 "Number of Layers of Elements": 3}
        child.GetPropNames.return_value = list(props)
        child.GetPropValue.side_effect = props.__getitem__
        mesh = Mock()
        mesh.GetChildObject.return_value = child
        original = self.copy.d.GetChildObject.side_effect
        self.copy.d.GetChildObject.side_effect = lambda name: mesh if name == "Mesh" else original(name)
        return props

    def test_readback_unit_equivalence(self):
        self.mock_mesh_properties()
        report = (self.execute() / "experiment.txt").read_text(encoding="utf-8")
        self.assertIn("Surface Triangle Length = 250 µm", report)
        self.assertNotIn("unverified", report)

    def test_incorrect_surface_limit(self):
        self.mock_mesh_properties()["Surface Triangle Length"] = "0.50mm"
        with self.assertRaisesRegex(ValueError, "Surface Triangle Length"):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_wrong_seed_layers_or_depth(self):
        props = self.mock_mesh_properties()
        for label, bad in (("Number of Layers of Elements", 1), ("Skin Depth", "0.035mm")):
            saved = props[label]
            props[label] = bad
            with self.assertRaisesRegex(ValueError, label):
                self.preview["check_seed_settings"](self.copy.d, lambda line: None)
            props[label] = saved

    def test_unavailable_properties_are_flagged(self):
        report = (self.execute() / "experiment.txt").read_text(encoding="utf-8")
        self.assertIn("CHECK manually in PM10_EndFoils", report)

    def test_missing_operation_list(self):
        def names(kind):
            if "Skin" in kind:
                raise RuntimeError("enumeration unavailable")
            return []
        self.copy.mesh.GetOperationNames.side_effect = names
        with self.assertRaises((ValueError, RuntimeError)):
            self.execute()
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_existing_seed_overlaps(self):
        self.copy.mesh.GetOperationNames.side_effect = lambda kind: ["Old"] if "Skin" in kind else []
        self.copy.mesh.GetAssignment.side_effect = lambda name: fixtures.FACES[:1]
        with self.assertRaises(ValueError):
            self.execute()
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_plots_unavailable(self):
        self.copy.fields.CreateFieldPlot.side_effect = RuntimeError("missing LastAdaptive")
        self.assertTrue((self.execute() / "initial.ms").is_file())

    def test_failed_mesh(self):
        self.copy.d.GenerateMesh.return_value = 1
        with self.assertRaises(ValueError):
            self.execute()
        self.copy.fields.CreateFieldPlot.assert_not_called()


if __name__ == "__main__":
    unittest.main()
