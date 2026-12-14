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
    d.SetActiveEditor.return_value.GetFaceByPosition.side_effect = lambda args: (
        31 if args[args.index("XPosition:=")+1].startswith("-") else 47)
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
        self.template = self.src.GetActiveDesign.return_value = blank("PM_WALL_OFF")
        self.dst = self.desktop.NewProject.return_value
        self.designs = {"Default": blank("Default", "Magnetostatic")}
        self.dst.GetTopDesignList.side_effect = lambda: ["Maxwell 3D;" + k for k in self.designs]
        self.dst.SetActiveDesign.side_effect = self.designs.__getitem__
        self.dst.Paste.side_effect = self.paste
        self.pasted = []
        self.log = []

    def paste(self):
        name = "PM_WALL_OFF" if not self.pasted else "PM_WALL_OFF1"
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
        self.assertEqual(list(self.designs), ["Default", "PM_WALL_OFF", "PM_WALL_ON"])
        self.src.CopyDesign.assert_called_once_with("PM_WALL_OFF")
        self.dst.CopyDesign.assert_called_once_with("PM_WALL_OFF")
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
            self.assertEqual(args, ["NAME:pri", "Faces:=", [31], "Current:=", "1A",
                                    "Phase:=", "0deg", "Point out of terminal:=", False])
            module.AssignVoltage.assert_called_once_with(
                ["NAME:pri_ref", "Faces:=", [47], "Voltage:=", "0V", "Phase:=", "0deg"])
            module.AssignVoltageAPhi.assert_not_called()
            module.AssignWindingGroup.assert_not_called()
            ed = d.SetActiveEditor.return_value
            region = ed.CreateRegion.call_args.args[0]
            self.assertEqual(region[region.index("+ZPadding:=")+1], "11.820000mm")
            self.assertEqual(region[region.index("-ZPadding:=")+1], "-78.980000mm")
            pins = {c.args[1][2]: c.args[0] for c in ed.CreateCylinder.call_args_list
                    if c.args[1][2].startswith("WALL_")}
            self.assertEqual(set(pins), {"WALL_P1_IN", "WALL_P1_OUT"})
            for pin in pins.values():
                self.assertEqual(pin[pin.index("Height:=")+1], "9.780000mm")
                self.assertEqual(pin[pin.index("ZCenter:=")+1], "2.040000mm")
            self.assertFalse(any(c.args[1][2].startswith("JMP_") for c in ed.CreatePolyline.call_args_list))
            self.assertFalse(any(c.args[1][2].startswith("ISECT_") for c in ed.CreateRectangle.call_args_list))
            d.Analyze.assert_not_called()
        self.assertTrue(any(s.startswith("READY.") for s in self.log))

    def test_wall_fixture_on_fine_pair_and_sweep(self):
        for label in M["NAMES"]["fine"] + M["NAMES"]["sweep"]:
            for newer in (False, True):
                d = blank(label)
                b = d.GetModule.return_value
                M["_excite"](d, label, newer, self.log.append)
                for command, face in ((b.AssignCurrent, 31), (b.AssignVoltage, 47)):
                    args = command.call_args.args[0]
                    self.assertEqual(args[1:3], ["Faces:=", [face]])
                    self.assertEqual("Single Potential" in args, newer)
                    self.assertNotIn("Double Potentials", str(args))
                self.assertEqual(b.SetEddyEffect.call_args.args[0][1][-1], not label.endswith("OFF"))

    def test_distinct_terminal_faces_required_before_assignments(self):
        for faces in ([12, 12], [0, 12], [12, -1]):
            d = blank("PM_WALL_OFF")
            d.SetActiveEditor.return_value.GetFaceByPosition.side_effect = faces
            with self.assertRaisesRegex(RuntimeError, "unique P1"):
                M["_excite"](d, "PM_WALL_OFF", False, self.log.append)
            d.GetModule.return_value.AssignCurrent.assert_not_called()
            d.GetModule.return_value.AssignVoltage.assert_not_called()

    def test_rejected_voltage_keeps_setups_but_blocks_validation(self):
        def reject():
            self.paste()
            d = self.pasted[-1]
            b = d.GetModule.return_value
            b.AssignVoltage.side_effect = RuntimeError("Rejected voltage")
            b.AssignCurrent.side_effect = lambda args: setattr(b.GetExcitations, "return_value", ["pri", "Current"])
            ed = d.SetActiveEditor.return_value
            ed.GetModelUnits.return_value = "mm"
            ed.GetActiveCoordinateSystem.return_value = "Global"
            ed.GetObjectsInGroup.side_effect = lambda g: M["WANTED"] if g == "Solids" and b.AssignCurrent.called else []
        self.dst.Paste.side_effect = reject
        with self.assertRaisesRegex(RuntimeError, "No setup passed"):
            M["build"](self.desktop, self.folder, "pair", self.log.append)
        self.assertEqual(len(self.pasted), 2)
        for d in self.pasted:
            d.GetModule.return_value.InsertSetup.assert_called_once()
            d.ValidateDesign.assert_not_called()
        self.assertTrue(any("pri_ref on P1 OUT" in line for line in self.log))
        self.assertTrue(any("Expected only pri" in line for line in self.log))

    def test_validate_assignment_guards(self):
        d = blank("PM_WALL_ON")
        ed = d.SetActiveEditor.return_value
        ed.GetModelUnits.return_value = "mm"
        ed.GetActiveCoordinateSystem.return_value = "Global"
        ed.GetObjectsInGroup.side_effect = lambda g: M["WANTED"] if g == "Solids" else []
        b = d.GetModule.return_value
        good = ["pri_ref", "Voltage", "pri", "Current"]
        b.GetExcitations.return_value = good
        b.GetBoundaryAssignment.side_effect = lambda name: [31 if name == "pri" else 47]
        ed.GetObjectNameByFaceID.return_value = "P1"
        self.assertIs(M["check_design"](d, d.GetName()), ed)
        for bad in (good[2:], good+["sec", "Current"], ["pri", "Voltage", "pri_ref", "Current"]):
            b.GetExcitations.return_value = bad
            with self.assertRaisesRegex(ValueError, "Expected only pri"):
                M["check_design"](d, d.GetName())
        b.GetExcitations.return_value = good
        ed.GetObjectNameByFaceID.return_value = "S1"
        with self.assertRaisesRegex(ValueError, "assignment"):
            M["check_design"](d, d.GetName())
        ed.GetObjectNameByFaceID.return_value = "P1"
        b.GetBoundaryAssignment.side_effect = lambda name: [31]
        with self.assertRaisesRegex(ValueError, "assignment"):
            M["check_design"](d, d.GetName())

    def test_existing_design_path_report_is_read_only(self):
        d = blank("PM_AP_ON")
        b = d.GetModule.return_value
        b.GetConductionPaths.return_value = ["Path1", "Path2"]
        b.GetConductionPathObjects.side_effect = {"Path1": ["S1"], "Path2": ["P1"]}.__getitem__
        b.GetExcitations.return_value = ["pri", "Current"]
        b.GetBoundaryAssignment.return_value = ["901"]
        paths = M["PATHS"]["report"](d, self.log.append)
        self.assertEqual(paths, {"Path1": ["S1"], "Path2": ["P1"]})
        self.assertIn("PATH PM_AP_ON Path2 = P1", self.log)
        self.assertTrue(any(msg.startswith("SOURCE PM_AP_ON pri (Current) 901") for msg in self.log))
        b.GetConductionPaths.side_effect = ValueError("Unsupported")
        self.assertEqual(M["PATHS"]["report"](d, self.log.append), {})
        d.ValidateDesign.assert_not_called()
        d.SetActiveEditor.assert_not_called()
        b.AssignCurrent.assert_not_called()
        b.AssignVoltage.assert_not_called()
        d.Analyze.assert_not_called()

    def test_partition_spans_entire_fixture(self):
        for label, expected in (("PM_WALL_ON", "9.780000mm"), ("PM_TW_OFF", "1.410000mm")):
            d = blank(label)
            ed = d.SetActiveEditor.return_value
            ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
            with patch.dict(M["_read_fields"].__globals__, integral=lambda *args: {500000.: .1}):
                fields = M["_read_fields"](d, label, self.log.append)
            self.assertEqual(fields["fixture"], {500000.: .1})
            self.assertEqual(ed.CreateBox.call_count, 2)
            args = ed.CreateBox.call_args.args[0]
            self.assertEqual(args[args.index("ZPosition:=")+1], "2.040000mm")
            self.assertEqual(args[args.index("ZSize:=")+1], expected)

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
        self.assertEqual(self.dst.SetActiveDesign.call_args.args, ("PM_WALL_ON",))
        self.assertTrue(any("Path2" in msg for msg in self.log))
        self.assertTrue(any("Only PM_WALL_ON passed" in msg for msg in self.log))
        self.assertFalse(any("Analyze All" in msg or msg.startswith("READY.") for msg in self.log))

    def test_exception_in_on_still_validates_off_and_rejects_two_failures(self):
        labels = M["NAMES"]["fine"][::-1]
        on, off = (blank(label) for label in labels)
        self.designs.update(zip(labels, (on, off)))
        on.ValidateDesign.side_effect = RuntimeError("Invalid path")
        with patch.dict(M["_validate_setups"].__globals__, check_design=MagicMock(), _status=MagicMock()):
            M["_validate_setups"](self.desktop, self.dst, labels, self.log.append)
            self.assertTrue(any("Only PM_WALL_FINE_OFF passed" in msg for msg in self.log))
            off.ValidateDesign.return_value = 0
            with self.assertRaisesRegex(RuntimeError, "No setup passed"):
                M["_validate_setups"](self.desktop, self.dst, labels, self.log.append)
        self.assertEqual(off.ValidateDesign.call_count, 2)
        self.assertFalse(any(msg.startswith("READY.") for msg in self.log))

    def test_partial_export_omits_pair_difference(self):
        labels = M["NAMES"]["pair"]
        self.designs.update({label: blank(label) for label in labels})
        self.src.SetActiveDesign.side_effect = self.designs.__getitem__
        self.src.GetActiveDesign.return_value = self.designs["PM_WALL_ON"]
        self.designs["PM_WALL_OFF"].ValidateDesign.return_value = 0
        reader = MagicMock(return_value={"Cu_board_mW": 31.0})
        with patch.dict(M["export"].__globals__, _extract=reader):
            M["export"](self.desktop, self.folder, self.log.append)
        reader.assert_called_once_with(self.designs["PM_WALL_ON"], "PM_WALL_ON", self.folder, self.log.append)
        data = (Path(self.folder) / "comparison.csv").read_text()
        self.assertIn("PM_WALL_ON,Top_ON,Cu_board_mW", data)
        self.assertNotIn("ON_minus_OFF", data)
        self.assertTrue(any(msg.startswith("INCOMPLETE PM_WALL_OFF") for msg in self.log))

    def test_preflight_without_geometry_or_project_creation(self):
        driver = runpy.run_path(str(KIT / "_run.py"))["run"]
        with patch.dict(driver.__globals__, HERE=self.folder):
            # The driver loads the adjacent module afresh.
            for name in ("_maxwell.py", "_geometry.py", "_cuts.py", "00_show_Maxwell_paths.py"):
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
