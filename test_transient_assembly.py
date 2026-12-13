"""Release-specific native Maxwell setup and differential pad excitation wiring."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import planar_magnetics_pad_aedt as harmonic
import planar_magnetics_transient_aedt as transient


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

    def test_project_clones_template_with_independent_schedules_and_trace_reads(self):
        desktop, project, template = Mock(), Mock(), Mock()
        desktop.GetVersion.return_value = "2024.2.0"
        desktop.NewProject.return_value = project
        template.GetSolutionType.return_value = "TransientAPhiFormulation"
        template.SetActiveEditor.return_value.GetFaceIDs.return_value = ["41", "42", "43", "44", "45", "46"]
        project.SetActiveDesign.return_value = template
        project.GetTopDesignList.return_value = ["Maxwell 3D;TransientPadGeometry"]
        names, ports = ["P", "S"], {"P": "Device_P", "S": "Device_S"}
        cases = []
        def clone(proj, geom, label):
            self.assertIs(proj, project)
            self.assertEqual(geom, "TransientPadGeometry")
            case = Mock()
            case.ValidateDesign.return_value = 1
            cases.append(case)
            return case
        def post(folder, windings, frequency, primary, secondary, analyze_case, **settings):
            self.assertEqual((windings, frequency, primary, secondary), (names, 500e3, "P", "S"))
            self.assertEqual(settings, {"short_peak_A": .125, "refine": True})
            for steps, count in ((64, 8), (128, 16)):
                self.assertEqual(analyze_case("Direct_s%d_c%d" % (steps, count),
                                             {"P": ("Current", .125), "S": ("Voltage", 0.)}, steps, count),
                                 {"read": True})
            return "complete"
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                transient, create=True, build_pad_layout=Mock(return_value=("pcb.aedb", [("P","P"), ("S","S")])),
                _pad_insert_component=Mock(), _pad_proxy_names=Mock(return_value=ports), build_core_and_region=Mock(),
                _pad_clone=clone, _td_set_drives=Mock(), transient_read_traces=Mock(return_value={"read": True}),
                td_write_comparison=post):
            result = transient.run_transient_padport_aedt(desktop, folder, {}, names, 500e3, "P", "S",
                                                          short_peak_A=.125, settings={"refine": True})
            self.assertEqual(result, "complete")
            for i, (steps, count) in enumerate(((64, 8), (128, 16))):
                sol = cases[i]
                sol.GetModule.return_value.InsertSetup.assert_called_once_with("TransientAPhiFormulation",
                    transient._td_setup_args(500e3, steps, count))
                sol.Analyze.assert_called_once_with("Setup1")
                notes = Path(folder, "Direct_s%d_c%d_report_notes.txt" % (steps, count))
                self.assertIn("Steps per period: %d" % steps, notes.read_text())
                self.assertEqual(transient.transient_read_traces.call_args_list[i].args[:3],
                                 (sol, "Setup1 : Transient", ports))
            template.GetModule.return_value.InitialMeshSettings.assert_called_once()
            template.GetModule.return_value.AssignFluxTangential.assert_called_once_with(
                ["NAME:PM_OuterFlux", "Faces:=", [41, 42, 43, 44, 45, 46]])
            project.InsertDesign.assert_called_once_with("Maxwell 3D", "TransientPadGeometry",
                                                        "TransientAPhiFormulation", "")


if __name__ == "__main__":
    unittest.main()
