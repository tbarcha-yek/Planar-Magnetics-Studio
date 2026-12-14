"""AEDT RLC setup regression tests with no native Ansys installation."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import zipfile

KIT = Path(__file__).resolve().parent / "maxwell_tests" / "rlc_validation"
M = runpy.run_path(str(KIT / "_maxwell.py"))
AP = "EddyCurrentAPhiFormulation"


def blank(name, solver=AP):
    d = MagicMock()
    d.GetName.return_value = name
    d.GetDesignType.return_value = "Maxwell 3D"
    d.GetSolutionType.return_value = solver
    d.SetActiveEditor.return_value.GetObjectsInGroup.return_value = []
    d.GetModule.return_value.GetExcitations.return_value = []
    d.GetModule.return_value.GetSetups.return_value = []
    d.ValidateDesign.return_value = 1
    d.SetSolutionType.side_effect = RuntimeError("NOT a valid solution type in a 3D design.")
    return d


class OpenSecondarySetupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.desktop = MagicMock()
        self.desktop.GetVersion.return_value = "2024.2.1"
        self.src = self.desktop.GetActiveProject.return_value
        self.template = self.src.GetActiveDesign.return_value = blank("PM_AP_OFF")
        self.dst = self.desktop.NewProject.return_value
        self.designs = {"Default": blank("Default", "Magnetostatic")}
        self.dst.GetTopDesignList.side_effect = lambda: ["Maxwell 3D;" + k for k in self.designs]
        self.dst.SetActiveDesign.side_effect = self.designs.__getitem__
        self.dst.Paste.side_effect = self.paste
        self.pasted = []
        self.log = []

    def paste(self):
        name = "PM_AP_OFF" if not self.pasted else "PM_AP_OFF1"
        d = self.designs[name] = blank(name, self.template.GetSolutionType())
        self.pasted.append(d)

        def rename(old, new):
            self.designs[new] = self.designs.pop(old)
            d.GetName.return_value = new

        d.RenameDesignInstance.side_effect = rename

    def test_blank_pair_skips_rejected_solver_api(self):
        # Keep the geometry and excitation methods live, mock only AEDT post-build checks.
        with patch.dict(M["build"].__globals__, check_design=MagicMock(), _status=MagicMock()):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        self.assertEqual(list(self.designs), ["Default", "PM_AP_OFF", "PM_AP_ON"])
        self.src.CopyDesign.assert_called_once_with("PM_AP_OFF")
        self.dst.CopyDesign.assert_called_once_with("PM_AP_OFF")
        self.dst.InsertDesign.assert_not_called()
        self.src.Save.assert_not_called()
        self.template.SetSolutionType.assert_not_called()
        self.template.SetActiveEditor.return_value.CreatePolyline.assert_not_called()
        for d, on in zip(self.pasted, [False, True]):
            d.SetSolutionType.assert_not_called()
            module = d.GetModule.return_value
            self.assertEqual(module.SetEddyEffect.call_args.args[0][1][-1], on)
            self.assertEqual(module.InsertSetup.call_args.args[0], AP)
            self.assertEqual(module.AssignCurrent.call_count, 1)
            args = module.AssignCurrent.call_args.args[0]
            self.assertEqual(args[:3], ["NAME:pri", "Objects:=", ["ISECT_P1"]])
            self.assertEqual(args[args.index("Current:=")+1], "1A")
            self.assertEqual(args[args.index("CurrentExcitationModel:=")+1], 1 if on else 2)
            module.AssignVoltage.assert_not_called()
            module.AssignVoltageAPhi.assert_not_called()
            module.AssignWindingGroup.assert_not_called()
            d.Analyze.assert_not_called()
        self.assertTrue(any(s.startswith("READY.") for s in self.log))

    def test_aphi_models_on_face_assignment_and_later_releases(self):
        for label in M["NAMES"]["fine"] + M["NAMES"]["sweep"]:
            for strings in (False, True):
                d = blank(label)
                b = d.GetModule.return_value
                b.AssignCurrent.side_effect = [ValueError("Use face ID"), None]
                d.SetActiveEditor.return_value.GetFaceIDs.return_value = ["61"]
                M["_excite"](d, label, strings, self.log.append)
                is_off = label.endswith("OFF")
                expected = ("Double Potentials with Ground" if is_off else "Double Potentials")
                args = b.AssignCurrent.call_args.args[0]
                self.assertEqual(args[:3], ["NAME:pri", "Faces:=", [61]])
                self.assertEqual(args[args.index("CurrentExcitationModel:=")+1],
                                 expected if strings else (2 if is_off else 1))
                self.assertEqual(b.SetEddyEffect.call_args.args[0][1][-1], not is_off)

    def test_bad_off_path_does_not_block_on_or_advertise_a_complete_pair(self):
        def paste_with_path_error():
            self.paste()
            if len(self.pasted) == 1:
                self.pasted[0].ValidateDesign.return_value = 0

        self.dst.Paste.side_effect = paste_with_path_error
        self.desktop.GetMessages.return_value = ["Verify conduction path 'Path2'"]
        with patch.dict(M["build"].__globals__, check_design=MagicMock(), _status=MagicMock()):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        for design in self.pasted:
            design.ValidateDesign.assert_called_once()
            design.GetModule.return_value.InsertSetup.assert_called_once()
            design.Analyze.assert_not_called()
        self.assertEqual(self.dst.SetActiveDesign.call_args.args, ("PM_AP_ON",))
        self.assertTrue(any("Path2" in msg for msg in self.log))
        self.assertTrue(any("Only PM_AP_ON passed" in msg for msg in self.log))
        self.assertFalse(any("Analyze All" in msg or msg.startswith("READY.") for msg in self.log))

    def test_exception_in_on_still_validates_off_and_rejects_two_failures(self):
        labels = M["NAMES"]["fine"][::-1]
        on, off = (blank(label) for label in labels)
        self.designs.update(zip(labels, (on, off)))
        on.ValidateDesign.side_effect = RuntimeError("Invalid path")
        with patch.dict(M["_validate_setups"].__globals__, check_design=MagicMock(), _status=MagicMock()):
            M["_validate_setups"](self.desktop, self.dst, labels, self.log.append)
            self.assertTrue(any("Only PM_FINE_OFF passed" in msg for msg in self.log))
            off.ValidateDesign.return_value = 0
            with self.assertRaisesRegex(RuntimeError, "No setup passed"):
                M["_validate_setups"](self.desktop, self.dst, labels, self.log.append)
        self.assertEqual(off.ValidateDesign.call_count, 2)
        self.assertFalse(any(msg.startswith("READY.") for msg in self.log))

    def test_partial_export_omits_pair_difference(self):
        labels = M["NAMES"]["pair"]
        self.designs.update({label: blank(label) for label in labels})
        self.src.SetActiveDesign.side_effect = self.designs.__getitem__
        self.src.GetActiveDesign.return_value = self.designs["PM_AP_ON"]
        self.designs["PM_AP_OFF"].ValidateDesign.return_value = 0
        reader = MagicMock(return_value={"Cu_board_mW": 31.0})
        with patch.dict(M["export"].__globals__, _extract=reader):
            M["export"](self.desktop, self.folder, self.log.append)
        reader.assert_called_once_with(self.designs["PM_AP_ON"], "PM_AP_ON", self.folder, self.log.append)
        data = (Path(self.folder) / "comparison.csv").read_text()
        self.assertIn("PM_AP_ON,Top_ON,Cu_board_mW", data)
        self.assertNotIn("ON_minus_OFF", data)
        self.assertTrue(any(msg.startswith("INCOMPLETE PM_AP_OFF") for msg in self.log))

    def test_preflight_without_geometry_or_project_creation(self):
        driver = runpy.run_path(str(KIT / "_run.py"))["run"]
        with patch.dict(driver.__globals__, HERE=self.folder):
            # The driver loads the adjacent module afresh.
            for name in ("_maxwell.py", "_geometry.py", "_cuts.py"):
                (Path(self.folder) / name).write_bytes((KIT / name).read_bytes())
            path = driver(self.desktop, "preflight")
        self.assertIn("READY", (Path(path) / "run_log.txt").read_text())
        self.desktop.NewProject.assert_not_called()
        self.src.CopyDesign.assert_not_called()

    def test_no_nonblank_or_transient_copy(self):
        for solver in ("EddyCurrent", "TransientAPhiFormulation", "AC Magnetic"):
            self.template.GetSolutionType.return_value = solver
            self.assertIsNone(M["template"](self.desktop, self.log.append))
        self.template.GetSolutionType.return_value = AP
        self.template.SetActiveEditor.return_value.GetObjectsInGroup.return_value = ["coil"]
        self.assertIsNone(M["template"](self.desktop, self.log.append))
        self.src.CopyDesign.assert_not_called()

    def test_formulation_lost_after_paste(self):
        def lose():
            self.paste()
            self.pasted[-1].GetSolutionType.return_value = "EddyCurrent"
        self.dst.Paste.side_effect = lose
        with self.assertRaisesRegex(ValueError, "preserve"):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        self.dst.SaveAs.assert_not_called()

    def test_legacy_rejection_precedes_geometry(self):
        self.template.GetSolutionType.return_value = "EddyCurrent"
        self.dst.InsertDesign.side_effect = lambda *a: self.designs.update({a[1]: blank(a[1], "EddyCurrent")})
        with self.assertRaisesRegex(ValueError, "00_check_Maxwell"):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        self.dst.SaveAs.assert_not_called()
        self.assertTrue(any("NOT a valid solution type" in x for x in self.log))

    def test_version_and_solver_formats(self):
        for v in ("2024.2.1", "2024 R2", "24.2"):
            self.assertEqual(M["_release"](v), (2024, 2))
        for s in ("EddyCurrentAPhiFormulation", "AC Magnetic APhi", "Eddy Current A-Φ"):
            self.assertTrue(M["_is_aphi"](blank("Test", s)))
        self.desktop.GetVersion.return_value = "2024.1"
        with self.assertRaisesRegex(ValueError, "2024 R2"):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        self.desktop.NewProject.assert_not_called()

    def test_package_matches_drivers(self):
        expected = [*KIT.glob("*.py"), *KIT.glob("*.md"), *(KIT / "reference").glob("*.csv")]
        with zipfile.ZipFile(KIT / "PM_FWX_01_AEDT_RLC_Validation.zip") as z:
            self.assertEqual(len(z.namelist()), len(expected))
            for path in expected:
                item = "PM_FWX_01_RLC/" + path.relative_to(KIT).as_posix()
                self.assertEqual(z.read(item).replace(b"\r\n", b"\n"),
                                 path.read_bytes().replace(b"\r\n", b"\n"))
