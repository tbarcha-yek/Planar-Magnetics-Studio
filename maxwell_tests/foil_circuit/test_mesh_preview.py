"""Exercise the 10b preview with the matching Test 10 Maxwell test doubles."""
import importlib.util
from pathlib import Path
import runpy
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("test_refinement", HERE / "test_refinement.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class MeshPreview(unittest.TestCase):
    setUp = fixtures.Refinement.setUp
    tearDown = fixtures.Refinement.tearDown
    restore = fixtures.Refinement.restore
    archive = fixtures.Refinement.archive
    activate = fixtures.Refinement.activate

    def execute(self):
        # A preview only needs the 02 reader in the destination folder.
        (self.root / "09_check_foil_diffusion.py").unlink()
        run = runpy.run_path(str(HERE / "10b_preview_foil_mesh.py"))["run"]
        self.addCleanup(self.copy.d.Analyze.assert_not_called)
        self.addCleanup(self.copy.node.SetPropValue.assert_not_called)
        self.addCleanup(self.copy.setup.EditSetup.assert_not_called)
        return Path(run(self.desktop, str(self.root)))

    def test_preview(self):
        folder = self.execute()
        self.assertTrue(folder.name.startswith("PM10_B050_"))
        self.assertTrue((folder / "initial.ms").exists())
        self.assertTrue((folder / "PM10_XZ.aedtplt").exists())
        self.assertIn("without analysis", (folder / "experiment.txt").read_text())
        self.copy.d.GenerateMesh.assert_called_once_with(["Setup1"])
        self.copy.mesh.AssignSkinDepthOp.assert_called_once()
        args, = self.copy.mesh.AssignSkinDepthOp.call_args.args
        self.assertEqual(args[args.index("SurfTriMaxLength:=") + 1], "0.50mm")
        self.assertEqual(args[args.index("SkinDepth:=") + 1], "0.035mm")
        self.assertEqual(args[args.index("NumLayers:=") + 1], 3)
        self.assertCountEqual(args[args.index("Faces:=") + 1], fixtures.FACES)

    def test_clone_rejected(self):
        self.source.p.GetName.return_value = "PM10_test"
        with self.assertRaisesRegex(ValueError, "original solved"):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_wrong_source(self):
        self.source.row.GetRealDataValues.return_value = [0.003222631996]
        with self.assertRaisesRegex(ValueError, "Expected refined pass"):
            self.execute()
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_hidden_control(self):
        for project in (self.source, self.copy):
            project.node.GetPropNames.side_effect = lambda: ["PercentError"]
        self.assertIn("UNKNOWN", (self.execute() / "experiment.txt").read_text())

    def test_plots_missing(self):
        self.copy.fields.CreateFieldPlot.side_effect = RuntimeError("missing LastAdaptive")
        self.assertIn("clip at y=0", (self.execute() / "experiment.txt").read_text())

    def test_duplicate_face(self):
        self.copy.ed.GetFaceByPosition.side_effect = lambda args: fixtures.FACES[0]
        with self.assertRaisesRegex(ValueError, "uniquely identify"):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()

    def test_generate_failed(self):
        self.copy.d.GenerateMesh.return_value = 1
        with self.assertRaisesRegex(ValueError, "GenerateMesh failed"):
            self.execute()

    def test_wrong_control(self):
        self.copy.node.SetPropValue.side_effect("LossAdaptiveCtrl", 0.5)
        with self.assertRaisesRegex(ValueError, "LossAdaptiveCtrl readback failed"):
            self.execute()
        self.copy.d.GenerateMesh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
