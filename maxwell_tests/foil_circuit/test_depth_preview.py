"""Check the 10c depth trial against 10b using Test 10's Maxwell doubles."""
import importlib.util
from pathlib import Path
import runpy
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("test_refinement", HERE / "test_refinement.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class DepthPreview(unittest.TestCase):
    setUp = fixtures.Refinement.setUp
    tearDown = fixtures.Refinement.tearDown
    restore = fixtures.Refinement.restore
    archive = fixtures.Refinement.archive
    activate = fixtures.Refinement.activate

    def execute(self):
        (self.root / "09_check_foil_diffusion.py").unlink()
        run = runpy.run_path(str(HERE / "10c_preview_foil_depth.py"))["run"]
        self.addCleanup(self.copy.d.Analyze.assert_not_called)
        self.addCleanup(self.copy.d.AnalyzeAll.assert_not_called)
        self.addCleanup(self.copy.node.SetPropValue.assert_not_called)
        self.addCleanup(self.copy.setup.EditSetup.assert_not_called)
        return Path(run(self.desktop, str(self.root)))

    def test_single_input(self):
        folder = self.execute()
        self.assertTrue(folder.name.startswith("PM10_C030_"))
        self.assertTrue((folder / "initial.ms").exists())
        self.assertTrue((folder / "PM10_XZ.aedtplt").exists())
        self.assertFalse((folder / "foil_measurements.csv").exists())
        report = (folder / "experiment.txt").read_text()
        for text in ("without analysis", "0.030mm", "0.50mm", "62%, 41%, 12%"):
            self.assertIn(text, report)
        self.copy.d.GenerateMesh.assert_called_once_with(["Setup1"])
        self.copy.mesh.AssignSkinDepthOp.assert_called_once()
        args, = self.copy.mesh.AssignSkinDepthOp.call_args.args
        baseline = runpy.run_path(str(HERE / "10b_preview_foil_mesh.py"))
        other = fixtures.Project()
        baseline["seed"](other.mesh, other.ed, lambda message: None)
        old, = other.mesh.AssignSkinDepthOp.call_args.args
        self.assertEqual(old[old.index("SkinDepth:=") + 1], "0.035mm")
        expected = list(old)
        expected[expected.index("SkinDepth:=") + 1] = "0.030mm"
        self.assertEqual(args, expected)
        self.assertCountEqual(args[args.index("Faces:=") + 1], fixtures.FACES)

    def test_preview_as_source(self):
        self.source.p.GetName.return_value = "PM10_B050_existing"
        with self.assertRaisesRegex(ValueError, "original solved"):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_wrong_loss(self):
        self.source.row.GetRealDataValues.return_value = [0.003222631996]
        with self.assertRaisesRegex(ValueError, "Expected refined pass"):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_hidden_control(self):
        for project in (self.source, self.copy):
            project.node.GetPropNames.side_effect = lambda: ["PercentError"]
        self.assertIn("UNKNOWN", (self.execute() / "experiment.txt").read_text())

    def test_plots_unavailable(self):
        self.copy.fields.CreateFieldPlot.side_effect = RuntimeError("missing LastAdaptive")
        self.assertIn("clip at y=0", (self.execute() / "experiment.txt").read_text())

    def test_duplicate_face(self):
        self.copy.ed.GetFaceByPosition.side_effect = lambda args: fixtures.FACES[0]
        with self.assertRaisesRegex(ValueError, "uniquely identify"):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_failed_mesh(self):
        self.copy.d.GenerateMesh.return_value = 1
        with self.assertRaisesRegex(ValueError, "GenerateMesh failed"):
            self.execute()

    def test_changed_control(self):
        self.copy.node.SetPropValue.side_effect("LossAdaptiveCtrl", 0.5)
        with self.assertRaisesRegex(ValueError, "LossAdaptiveCtrl readback failed"):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
