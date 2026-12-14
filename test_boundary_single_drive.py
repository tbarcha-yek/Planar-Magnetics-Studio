"""Run both IronPython entrypoints against the bundled exporter with AEDT stand-ins."""
from itertools import count
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile


SCRIPTS = Path(__file__).parent / "maxwell_tests" / "eddy_comparison"


class BoundarySingleDriveTest(unittest.TestCase):
    def test_download_includes_matching_export_and_helpers(self):
        files = {"pm_fwx_01_eddy_boundary.py"} | {f"pm_fwx_01_boundary_{suffix}.py" for suffix in
                 ("primary_only", "secondary_only", "single_drive", "winding_loss", "secondary_loss")}
        with ZipFile(SCRIPTS / "PM_FWX_01_boundary_loss_tests.zip") as archive:
            self.assertEqual(set(archive.namelist()), files | {"RUN_ME.txt"})
            for name in files:
                self.assertEqual(archive.read(name), (SCRIPTS / name).read_bytes())

    def test_creates_independent_projects_with_physical_zero_current_on_idle_port(self):
        desktop = MagicMock()
        filenames = set()
        with TemporaryDirectory() as folder, patch.dict(sys.modules, {"ScriptEnv": MagicMock()}):
            for label, expected in (("primary", ["1A", "0A"]), ("secondary", ["0A", "1A"]),
                                    ("secondary", ["0A", "1A"])):
                project = MagicMock()
                desktop.NewProject.return_value = project
                project.GetPath.return_value = folder
                design = project.SetActiveDesign.return_value
                editor = design.SetActiveEditor.return_value
                editor.GetFaceByPosition.side_effect = count(100)
                boundary, reports = MagicMock(), MagicMock()
                modules = {"BoundarySetup": boundary, "ReportSetup": reports}
                design.GetModule.side_effect = lambda name: modules.setdefault(name, MagicMock())

                script = SCRIPTS / ("pm_fwx_01_boundary_%s_only.py" % label)
                runpy.run_path(str(script), init_globals={"oDesktop": desktop}, run_name="__main__")

                project.InsertDesign.assert_called_once_with("Maxwell 3D", "pm_fwx_01_eddy_boundary",
                                                            "EddyCurrent", "")
                edits = [c.args for c in boundary.EditWindingGroup.call_args_list]
                self.assertEqual([name for name, data in edits], ["pri", "sec"])
                for (_, data), amps in zip(edits, expected):
                    self.assertEqual(data[data.index("Current:=") + 1], amps)
                    self.assertTrue(data[data.index("IsSolid:=") + 1])
                    self.assertEqual(data[data.index("Type:=") + 1], "Current")
                titles = [c.args[0] for c in reports.CreateReport.call_args_list]
                self.assertIn("Loss Table 1", titles)
                self.assertNotIn("Balanced copper loss", titles)
                filename, save_flag = project.SaveAs.call_args.args
                self.assertTrue(save_flag)
                self.assertEqual(Path(filename).parent.parent, Path(folder))
                self.assertNotIn(Path(filename).name, filenames)
                filenames.add(Path(filename).name)
                project.Save.assert_not_called()
                editor.Export.assert_not_called()
                design.Analyze.assert_not_called()
        self.assertEqual(desktop.NewProject.call_count, 3)
        desktop.GetActiveProject.assert_not_called()
