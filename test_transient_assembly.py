"""Release-specific native Maxwell setup and differential pad excitation wiring."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import planar_magnetics_pad_aedt as harmonic
import planar_magnetics_transient_aedt as transient
from planar_magnetics_transient_results import td_write_comparison


class Proxy:
    def __init__(self, reference):
        self.reference = reference
        self.values = {"Excitation Type": "Voltage", reference: "Floating",
                       "Voltage": "17V", "Current": "11A"}

    def GetPropNames(self):
        return ["Excitation Type", self.reference, self.values["Excitation Type"]]

    def SetPropValue(self, name, value):
        assert name in self.GetPropNames(), (name, self.GetPropNames())
        self.values[name] = value

    def GetPropValue(self, name):
        return self.values[name]


class TransientAssemblyTests(unittest.TestCase):
    def test_release_identifier_and_lower_bound(self):
        self.assertEqual(transient._td_formulation("2024.2.2"), "TransientAPhiFormulation")
        self.assertEqual(transient._td_formulation("2025.1"), "TransientAPhiFormulation")
        self.assertEqual(transient._td_formulation("2025.2"), "Transient APhi")
        for version in ("2024.1.1", "unrecognized"):
            with self.assertRaises(RuntimeError):
                transient._td_formulation(version)

    def test_saved_volume_fields_cover_final_three_periods_inclusive(self):
        setup = transient._td_setup_args(500e3, 64, 8)
        arg = lambda key: setup[setup.index(key + ":=") + 1]
        self.assertEqual(arg("SaveFieldsType"), "Every N Steps")
        self.assertEqual(arg("N Steps"), "1")
        self.assertAlmostEqual(float(arg("TimeStep")[:-1]), 2e-6 / 64, places=18)
        self.assertAlmostEqual(float(arg("Steps From")[:-1]), 10e-6 - 2e-6 / 64, places=18)
        self.assertAlmostEqual(float(arg("Steps To")[:-1]), 16e-6)
        self.assertEqual(arg("Steps To"), arg("StopTime"))
        self.assertTrue(arg("OutputPerObjectSolidLoss"))
        self.assertFalse(arg("IsHalfPeriodicTransient"))

    def test_all_pad_drive_types_and_readback(self):
        drives = {"P1": ("Current", .125), "S1": ("Voltage", 0.), "Aux": ("Current", 0.)}
        for prop in ("Ground Terminal", "Negative Terminal"):
            names = {w: "PCB1_" + w for w in drives}
            nodes = {p: Proxy(prop) for p in names.values()}
            case = Mock()
            case.GetChildObject.return_value.GetChildObject.side_effect = nodes.__getitem__
            with patch.multiple(transient, create=True, _pad_set_choice=harmonic._pad_set_choice,
                                _pad_read_si=harmonic._pad_read_si):
                transient._td_set_drives(case, names, drives, 500000)
                self.assertEqual(nodes[names["P1"]].values["Current"], "0.125*sin(2*pi*500000*Time)")
                self.assertEqual(nodes[names["P1"]].values[prop], "Ideal Ground")
                self.assertEqual(nodes[names["S1"]].values["Voltage"], "0V")
                self.assertEqual(nodes[names["S1"]].values[prop], "Floating")
                self.assertEqual(nodes[names["Aux"]].values["Current"], "0A")
                node = nodes[names["P1"]]
                old = node.GetPropValue
                node.GetPropValue = lambda k: "2.5*sin(2*pi*500000*Time)" if k == "Current" else old(k)
                with self.assertRaisesRegex(RuntimeError, "Expected"):
                    transient._td_set_drives(case, names, drives, 500000)

    def test_cases_build_independent_projects_without_clipboard(self):
        names, ports = ["P", "S"], {"P": "Device_P", "S": "Device_S"}
        cases = [
            ("Open01_s64_c8", {"P": ("Current", 1.), "S": ("Current", 0.)}, 64, 8),
            ("DirectShort_s128_c16", {"P": ("Current", .125), "S": ("Voltage", 0.)}, 128, 16),
        ]
        desktop = Mock()
        desktop.GetMessages.return_value = []
        desktop.GetVersion.return_value = "2024.2.0"
        desktop.GetProjectList.return_value = []
        projects = []
        for label, drives, steps, count in cases:
            project = Mock()
            project.GetTopDesignList.return_value = []
            clipboard_error = RuntimeError("Paste() - call failed")
            project.Paste.side_effect = clipboard_error
            project.CopyDesign.side_effect = AssertionError("A direct build should not copy a design")
            project.DuplicateDesign.side_effect = AssertionError("A direct build should not duplicate a design")
            case = project.SetActiveDesign.return_value
            case.GetSolutionType.return_value = "TransientAPhiFormulation"
            case.ValidateDesign.return_value = 1
            case.GenerateMesh.return_value = 0
            case.Analyze.return_value = None
            case.SetActiveEditor.return_value.GetFaceIDs.return_value = list(range(41,47))
            project.GetName.return_value = label
            projects.append(project)
        desktop.NewProject.side_effect = projects

        def post(folder, windings, frequency, primary, secondary, analyze_case, **settings):
            self.assertEqual((windings, frequency, primary, secondary), (names, 500e3, "P", "S"))
            self.assertEqual(settings, {"short_peak_A": .125, "refine": True, "precheck_only": False})
            for label, drives, steps, count in cases:
                self.assertEqual(analyze_case(label, drives, steps, count), {"read": True})
            return "complete"

        with tempfile.TemporaryDirectory() as folder:
            board = str(Path(folder, "PM_Windings.aedb"))
            bindings = [("P","PM_W01"), ("S","PM_W02")]
            with patch.multiple(transient, create=True,
                    build_pad_layout=Mock(return_value=(board, bindings)),
                    _pad_clone=harmonic._pad_clone, _pad_insert_component=Mock(),
                    _pad_proxy_names=Mock(return_value=ports),
                    build_region=Mock(), _td_set_drives=Mock(),
                    transient_read_traces=Mock(return_value={"read": True}), td_write_comparison=post):
                result = transient.run_transient_padport_aedt(desktop, folder, {}, names, 500e3, "P", "S",
                                                               short_peak_A=.125, settings={"refine": True})
                self.assertEqual(result, "complete")
                transient.build_pad_layout.assert_called_once_with(desktop, folder, {})
                self.assertEqual(desktop.NewProject.call_count, 2)
                self.assertEqual(transient.build_region.call_count, 2)
                for i, (project, (label, drives, steps, count)) in enumerate(zip(projects, cases)):
                    case = project.SetActiveDesign.return_value
                    editor = case.SetActiveEditor.return_value
                    project.InsertDesign.assert_called_once_with("Maxwell 3D", label, "TransientAPhiFormulation", "")
                    project.SaveAs.assert_called_once()
                    target = Path(project.SaveAs.call_args.args[0])
                    self.assertEqual(target, Path(folder, "cases", label, label + ".aedt"))
                    self.assertTrue(target.parent.is_dir())
                    self.assertEqual(transient._pad_insert_component.call_args_list[i].args, (project, editor, board))
                    self.assertEqual(transient.build_region.call_args_list[i].args, (project, case, editor))
                    self.assertEqual(transient._td_set_drives.call_args_list[i].args, (case, ports, drives, 500e3))
                    module = case.GetModule.return_value
                    module.InsertSetup.assert_called_once_with("TransientAPhiFormulation",
                                                               transient._td_setup_args(500e3, steps, count))
                    module.InitialMeshSettings.assert_called_once()
                    module.AssignFluxTangential.assert_called_once_with(
                        ["NAME:PM_OuterFlux", "Faces:=", [41, 42, 43, 44, 45, 46]])
                    case.GenerateMesh.assert_called_once_with(["Setup1"])
                    case.Analyze.assert_called_once_with("Setup1")
                    self.assertEqual(transient.transient_read_traces.call_args_list[i].args[:3],
                                     (case, "Setup1 : Transient", ports))
                    notes = Path(folder, label + "_report_notes.txt").read_text()
                    self.assertIn("Steps per period: %d" % steps, notes)
                    self.assertIn(str(target), notes)
                self.assertEqual([c.args[0] for c in desktop.CloseProject.call_args_list],
                                 [label for label, drives, steps, count in cases])

    def test_open_name_collision_and_failed_case_preserve_projects(self):
        desktop, project = Mock(), Mock()
        desktop.GetMessages.return_value = []
        desktop.GetVersion.return_value = "2024.2"
        desktop.GetProjectList.return_value = ["OPEN01_S64_C8"]
        desktop.NewProject.return_value = project
        case = project.SetActiveDesign.return_value
        case.GetSolutionType.return_value = "TransientAPhiFormulation"

        def post(folder, names, freq, primary, secondary, analyze_case, **settings):
            analyze_case("Open01_s64_c8", {"P": ("Current", 1.)}, 64, 8)

        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                transient, create=True, build_pad_layout=Mock(return_value=("w.aedb", [("P", "PM_W01")])),
                _pad_insert_component=Mock(side_effect=RuntimeError("layout import failed")),
                td_write_comparison=post):
            with self.assertRaisesRegex(RuntimeError, "layout import failed"):
                transient.run_transient_padport_aedt(desktop, folder, {}, ["P"], 500e3, "P", None)
            project.SaveAs.assert_called_once_with(
                str(Path(folder, "cases", "Open01_s64_c8", "Open01_s64_c8_2.aedt")), False)
            project.InsertDesign.assert_called_once_with("Maxwell 3D", "Open01_s64_c8", "TransientAPhiFormulation", "")
            desktop.CloseProject.assert_not_called()
            case.Analyze.assert_not_called()
            notes = Path(folder, "Open01_s64_c8_report_notes.txt").read_text()
            self.assertIn("layout import failed", notes)

    def test_message_baseline_uses_saved_project_and_precedes_layout_import(self):
        case_name = "Open01_s64_c8"
        warning = "[warning] ExampleVia has an ambiguous net assignment."
        for existing, suffix, warn_on_import in (([], "", False), ([case_name], "_2", False),
                                                  ([case_name, case_name + "_2"], "_3", True)):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as folder:
                desktop = Mock()
                desktop.GetProjectList.return_value = existing
                desktop.GetVersion.return_value = "2024.2"
                project = desktop.NewProject.return_value
                case = project.SetActiveDesign.return_value
                case.GetSolutionType.return_value = "TransientAPhiFormulation"
                case.ValidateDesign.return_value = 1
                case.GenerateMesh.return_value = 0
                saved = {}
                messages = []
                expected_name = case_name + suffix

                def save_as(path, overwrite):
                    self.assertEqual(Path(path).stem, expected_name)
                    saved["name"] = Path(path).stem
                    project.GetName.return_value = saved["name"]

                def get_messages(name, design, severity):
                    self.assertIn("name", saved, "queried a future project")
                    self.assertEqual((name, design), (saved["name"], ""))
                    return list(messages) if severity == 1 else []

                def import_geometry(*args):
                    self.assertEqual(desktop.GetMessages.call_count, 2)
                    if warn_on_import:
                        messages.append(warning)
                    return {"P": "PCB_P"}

                project.SaveAs.side_effect = save_as
                desktop.GetMessages.side_effect = get_messages
                with patch.multiple(transient, create=True, td_write_comparison=td_write_comparison,
                                    build_pad_layout=Mock(return_value=("w.aedb", [("P", "PCB_P")])),
                                    _td_build_geometry=import_geometry, _td_set_drives=Mock()):
                    if warn_on_import:
                        with self.assertRaisesRegex(RuntimeError, "ambiguous net assignment"):
                            transient.run_transient_padport_aedt(desktop, folder, {}, ["P"], 500e3,
                                                                 "P", None, precheck_only=True)
                        case.GenerateMesh.assert_not_called()
                    else:
                        result = transient.run_transient_padport_aedt(desktop, folder, {}, ["P"], 500e3,
                                                                     "P", None, precheck_only=True)
                        self.assertEqual(Path(result), Path(folder, "cases", case_name, expected_name + ".aedt"))
                        case.GenerateMesh.assert_called_once_with(["Setup1"])
                project.SetActiveDesign.assert_called_once_with(case_name)
                desktop.CloseProject.assert_not_called()

    def test_precheck_validates_first_configured_case_and_leaves_it_for_inspection(self):
        desktop = Mock()
        desktop.GetMessages.return_value = []
        desktop.GetVersion.return_value = "2024.2"
        desktop.GetProjectList.return_value = []
        project = desktop.NewProject.return_value
        case = project.SetActiveDesign.return_value
        case.GetSolutionType.return_value = "TransientAPhiFormulation"
        case.ValidateDesign.return_value = 1
        case.GenerateMesh.return_value = 0
        ports = {"S": "PCB_S", "P": "PCB_P"}
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                transient, create=True, build_pad_layout=Mock(return_value=("w.aedb", list(ports.items()))),
                _td_build_geometry=Mock(return_value=ports), _td_set_drives=Mock(),
                transient_read_traces=Mock(), td_write_comparison=td_write_comparison):
            path = transient.run_transient_padport_aedt(
                desktop, folder, {}, ["S", "P"], 500e3, "P", "S", precheck_only=True,
                settings={"steps_per_cycle": 32, "cycles": 5})
            label = "Open01_s32_c5"
            self.assertEqual(path, str(Path(folder, "cases", label, label + ".aedt")))
            desktop.NewProject.assert_called_once()
            transient._td_set_drives.assert_called_once_with(
                case, ports, {"S": ("Current", 1.), "P": ("Current", 0.)}, 500e3)
            case.GetModule.return_value.InsertSetup.assert_called_once_with(
                "TransientAPhiFormulation", transient._td_setup_args(500e3, 32, 5))
            case.ValidateDesign.assert_called_once()
            case.GenerateMesh.assert_called_once_with(["Setup1"])
            project.Save.assert_called()
            case.Analyze.assert_not_called()
            transient.transient_read_traces.assert_not_called()
            desktop.CloseProject.assert_not_called()
            self.assertFalse(list(Path(folder).glob("*.csv")))
            self.assertIn("Mesh precheck complete", Path(folder, label + "_report_notes.txt").read_text())

    def test_precheck_and_solves_reject_ambiguous_vias_before_using_results(self):
        warning = "[warning] ExampleVia on ExampleLayer has an ambiguous net assignment."
        location = "[error] Unacceptable mesh element at X=0.001, Y=0.002, Z=0.003 m."
        for precheck, mesh_status, solve_status, blocking in (
                (True, 0, None, "mesh warning"), (False, 0, None, "mesh warning"),
                (True, 5, None, "mesh error"), (True, None, None, "missing status"),
                (True, 0.25, None, "missing status"), (True, False, None, "missing status"),
                (False, 0, None, "solve error"), (False, 0, None, "solve warning"),
                (False, 0, 3, "solve status"), (False, 0, None, "solve exception")):
            with self.subTest(precheck=precheck, status=mesh_status, blocking=blocking):
                desktop = Mock()
                label = "Open01_s64_c8"
                desktop.GetVersion.return_value = "2024.2"
                desktop.GetProjectList.return_value = []
                project = desktop.NewProject.return_value
                case = project.SetActiveDesign.return_value
                case.GetSolutionType.return_value = "TransientAPhiFormulation"
                project.GetName.return_value = label
                case.ValidateDesign.return_value = 1
                # Retained messages from an earlier, now-closed project named
                # Open01 must not fail a new run. Repeated warnings must still count.
                warnings, errors = [warning], []
                def get_messages(project_name, design, severity):
                    self.assertEqual((project_name, design), (label, ""))
                    return list(errors if severity == 2 else warnings + errors)
                def mesh(setups):
                    if blocking == "mesh warning":
                        warnings.append(warning)
                    elif blocking == "mesh error":
                        errors.append(location)
                    return mesh_status
                def solve(setup):
                    if blocking == "solve warning":
                        warnings.append(warning)
                    elif blocking in ("solve error", "solve exception"):
                        errors.append(location)
                    if blocking == "solve exception":
                        raise RuntimeError("Analysis terminated")
                    return solve_status
                desktop.GetMessages.side_effect = get_messages
                case.GenerateMesh.side_effect = mesh
                case.Analyze.side_effect = solve
                with tempfile.TemporaryDirectory() as folder, patch.multiple(
                        transient, create=True, build_pad_layout=Mock(return_value=("w.aedb", [("P", "PCB_P")])),
                        _td_build_geometry=Mock(return_value={"P": "PCB_P"}), _td_set_drives=Mock(),
                        transient_read_traces=Mock(), td_write_comparison=td_write_comparison):
                    with self.assertRaises(RuntimeError) as caught:
                        transient.run_transient_padport_aedt(desktop, folder, {}, ["P"], 500e3, "P", None,
                                                            precheck_only=precheck)
                    case.GenerateMesh.assert_called_once_with(["Setup1"])
                    if blocking.startswith("solve"):
                        case.Analyze.assert_called_once_with("Setup1")
                    else:
                        case.Analyze.assert_not_called()
                    expected = (warning if "warning" in blocking else
                                location if blocking.endswith(("error", "exception")) else
                                "Analyze returned 3" if blocking == "solve status" else "GenerateMesh returned")
                    self.assertIn(expected, str(caught.exception))
                    self.assertIn(expected, Path(folder, label + "_report_notes.txt").read_text())
                    self.assertFalse(list(Path(folder).glob("*.csv")))
                    desktop.CloseProject.assert_not_called()
                    transient.transient_read_traces.assert_not_called()

    def test_failed_validation_copies_scoped_message_into_case_report_and_exception(self):
        desktop = Mock()
        desktop.GetMessages.return_value = []
        desktop.GetVersion.return_value = "2024.2"
        desktop.GetProjectList.return_value = []
        project = desktop.NewProject.return_value
        case = project.SetActiveDesign.return_value
        case.GetSolutionType.return_value = "TransientAPhiFormulation"
        label = "Open01_s64_c8"
        project.GetName.return_value = label
        case.ValidateDesign.return_value = 0
        diagnostic = "Intersection between object 'CORE_BOT' and layout component 'PM_PCB1' is not allowed."
        desktop.GetMessages.side_effect = [[], [], [diagnostic], [diagnostic]]
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                transient, create=True, build_pad_layout=Mock(return_value=("w.aedb", [("P", "PCB_P")])),
                _td_build_geometry=Mock(return_value={"P": "PCB_P"}), _td_set_drives=Mock(),
                td_write_comparison=td_write_comparison):
            with self.assertRaises(RuntimeError) as caught:
                transient.run_transient_padport_aedt(desktop, folder, {}, ["P"], 500e3, "P", None)
            self.assertIn(diagnostic, str(caught.exception))
            self.assertIn(diagnostic, Path(folder, label + "_report_notes.txt").read_text())
            self.assertEqual([call.args for call in desktop.GetMessages.call_args_list],
                             [(label, "", 1), (label, "", 2)] * 2)
            case.Analyze.assert_not_called()
            desktop.CloseProject.assert_not_called()


if __name__ == "__main__":
    unittest.main()
