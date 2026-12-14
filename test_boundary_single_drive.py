"""Exercise the standalone Maxwell scripts and compare them to their canonical export."""
import builtins
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

from maxwell_tests.eddy_comparison import pm_fwx_01_boundary_single_drive as cases


SCRIPTS = Path(__file__).parent / "maxwell_tests" / "eddy_comparison"


class BoundarySingleDriveTest(unittest.TestCase):
    def test_standalone_cases_match_canonical_boundary_export(self):
        source = (SCRIPTS / "pm_fwx_01_eddy_boundary.py").read_text(encoding="utf-8")
        for filename, drive in (("primary", "pri"), ("secondary", "sec")):
            script = SCRIPTS / ("pm_fwx_01_boundary_%s_only.py" % filename)
            self.assertEqual(script.read_text(encoding="utf-8"), cases.standalone_source(source, drive))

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
        # AEDT executes the selected source directly. Refuse binary/dynamic
        # source loaders, even if CPython here would accept their inputs.
        def direct_import(name, *args, **kwargs):
            if name == "ScriptEnv":
                return MagicMock()
            if name in {"runpy", "imp", "importlib"} or name.startswith("pm_fwx_"):
                self.fail("Standalone launcher loaded a script through " + name)
            return builtins.__import__(name, *args, **kwargs)

        runtime = dict(vars(builtins), __import__=direct_import)
        for command in ("open", "compile", "eval", "exec", "execfile"):
            runtime[command] = MagicMock(side_effect=AssertionError("Unexpected launcher call: " + command))
        with TemporaryDirectory() as folder:
            for label, expected in (("primary", ["1A", "0A"]), ("secondary", ["0A", "1A"]),
                                    ("secondary", ["0A", "1A"])):
                project = MagicMock()
                desktop.NewProject.return_value = project
                project.GetPath.return_value = folder
                design = project.SetActiveDesign.return_value
                editor = design.SetActiveEditor.return_value
                editor.GetFaceByPosition.side_effect = count(100)
                boundary, reports, analysis = MagicMock(), MagicMock(), MagicMock()
                modules = {"BoundarySetup": boundary, "ReportSetup": reports, "AnalysisSetup": analysis}
                design.GetModule.side_effect = lambda name: modules.setdefault(name, MagicMock())

                with TemporaryDirectory() as isolated:
                    name = "pm_fwx_01_boundary_%s_only.py" % label
                    script = Path(isolated) / name
                    script.write_bytes((SCRIPTS / name).read_bytes())
                    scope = {"oDesktop": desktop, "__file__": str(script), "__name__": "__main__",
                             "__builtins__": runtime}
                    exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), scope)

                design_type, design_name, solution, _ = project.InsertDesign.call_args.args
                self.assertEqual((design_type, solution), ("Maxwell 3D", "EddyCurrent"))
                project.SetActiveDesign.assert_called_with(design_name)
                groups = [c.args[0] for c in boundary.AssignWindingGroup.call_args_list]
                self.assertEqual([data[0] for data in groups], ["NAME:pri", "NAME:sec"])
                for data, amps in zip(groups, expected):
                    self.assertEqual(data[data.index("Current:=") + 1], amps)
                    self.assertTrue(data[data.index("IsSolid:=") + 1])
                    self.assertEqual(data[data.index("Type:=") + 1], "Current")
                boundary.EditWindingGroup.assert_not_called()
                setup_name, setup = analysis.EditSetup.call_args.args
                self.assertEqual(setup_name, "Setup1")
                self.assertEqual(setup[setup.index("Frequency:=") + 1], "500000Hz")
                self.assertTrue(setup[setup.index("SaveAllFields:=") + 1])
                titles = [c.args[0] for c in reports.CreateReport.call_args_list]
                self.assertTrue({"Loss Table 1", "Winding R", "Winding L"}.issubset(titles))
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
