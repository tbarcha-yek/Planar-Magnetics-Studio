"""Offline contract tests for the PM_FWX_01 A-Phi wall-lead experiment."""
from pathlib import Path
import unittest
from unittest.mock import MagicMock

from maxwell_tests.aphi_2026 import _boundary, _r2_geometry


class R2GeometryTest(unittest.TestCase):
    def test_identical_modeler_calls(self):
        path = (Path(__file__).parent / "maxwell_tests" / "eddy_comparison" /
                "pm_fwx_01_boundary_secondary_finer.py")
        src = path.read_text(encoding="utf-8")
        stop = src.index('oModule = oDesign.GetModule("BoundarySetup")')
        start = src.index("# Custom linear")
        core = (src[start:src.index("# PCB dielectric from")] +
                src[src.index("# Core assembly:"):src.index("# Device terminals extended")] +
                src[src.index("oEditor.CreateRegion"):stop])
        for build, code in ((_r2_geometry.boundary_model, src[start:stop]),
                            (_r2_geometry.core_and_region, core)):
            with self.subTest(builder=build.__name__):
                # Replay the checked-in R2 modeler section offline. The selected
                # code omits the desktop bootstrap, setups, reports and saves.
                r2, actual = MagicMock(), MagicMock()
                exec(code, {"oProject": r2, "oEditor": r2})
                build(actual, actual)
                self.assertEqual(len(r2.mock_calls), len(actual.mock_calls))
                for ref, new in zip(r2.mock_calls, actual.mock_calls):
                    self.assertEqual(ref, new)


def face(params):
    body, x, y, z = params[2::2]
    if z == "11.820000mm":
        return {("P1", "-6.144233mm", "-9.186350mm"): 1,
                ("P1", "6.144233mm", "-9.186350mm"): 2,
                ("S1", "2.581950mm", "10.745890mm"): 3,
                ("S1", "-2.581950mm", "10.745890mm"): 4}[body, x, y]
    return {"1.773000mm": 5, "1.843000mm": 6, "0.197000mm": 7, "0.267000mm": 8}[z]


class BoundaryTest(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.design, self.mesh, self.boundary = MagicMock(), MagicMock(), MagicMock()
        self.design.GetModule.side_effect = {"BoundarySetup": self.boundary,
                                             "MeshSetup": self.mesh}.__getitem__
        self.mesh.GetAssignment.return_value = [5, 6, 7, 8]
        self.editor = self.design.SetActiveEditor.return_value
        self.editor.GetObjectsInGroup.return_value = ["P1", "S1", "PCB", "CORE_BOT", "CORE_TOP", "Region"]
        self.reg = [9, 10, 11, 12, 13, 14]
        self.editor.GetFaceIDs.side_effect = {"P1": [1, 2, 5, 6, 7, 8], "S1": [3, 4],
                                             "Region": self.reg}.__getitem__
        self.assigned = {"pri": ["2"], "pri_ref": ["1"], "sec": ["3"], "sec_ref": ["4"],
                         "PM_OuterFlux": self.reg[:]}
        self.boundary.GetAssignment.side_effect = self.assigned.__getitem__
        self.editor.GetFaceByPosition.side_effect = face
        self.nodes = {}
        names = []
        for name, kind in (("pri", "Current"), ("sec", "Current"),
                           ("pri_ref", "Voltage"), ("sec_ref", "Voltage")):
            names.extend((name, kind))
            node = self.nodes[name] = MagicMock()
            node.GetPropNames.return_value = [kind, "Phase", "Excitation Model"]
            node.GetPropSIValue.side_effect = {kind: int(name == "sec"), "Phase": 0}.__getitem__
            node.GetPropValue.return_value = "Single Potential"
        self.design.GetChildObject.return_value.GetChildObject.side_effect = self.nodes.__getitem__
        self.boundary.GetExcitations.return_value = names

    def build(self):
        return _boundary.build(MagicMock(), self.design, ".", self.log.append)

    def test_source_directions_and_mesh(self):
        self.assertEqual(self.build(), {"ports": {"P1": "pri", "S1": "sec"},
                                       "grounds": {"P1": "pri_ref", "S1": "sec_ref"}})
        self.boundary.AssignFluxTangential.assert_called_once_with(
            ["NAME:PM_OuterFlux", "Faces:=", self.reg])
        self.assertEqual(self.boundary.method_calls[0][0], "AssignFluxTangential")
        self.assertEqual({c.args[0] for c in self.boundary.GetAssignment.call_args_list},
                         set(self.assigned))
        for method, expected in (
                (self.boundary.AssignCurrent, [("pri", 2, "0A"), ("sec", 3, "1A")]),
                (self.boundary.AssignVoltage, [("pri_ref", 1, "0V"), ("sec_ref", 4, "0V")])):
            self.assertEqual(method.call_count, len(expected))
            for call, (name, fid, value) in zip(method.call_args_list, expected):
                args = call.args[0]
                self.assertEqual(args[0], "NAME:" + name)
                props = dict(zip(args[1::2], args[2::2]))
                self.assertEqual(props["Faces:="], [fid])
                self.assertEqual(props["Phase:="], "0deg")
                if name.endswith("_ref"):
                    self.assertEqual(props["Voltage:="], value)
                    self.assertEqual(props["VoltageAphiExcitationModel:="], "Single Potential")
                else:
                    self.assertEqual(props["Current:="], value)
                    self.assertIs(props["Point out of terminal:="], False)
                    self.assertEqual(props["CurrentExcitationModel:="], "Single Potential")
        args = self.mesh.AssignLengthOp.call_args.args[0]
        self.assertEqual(args[0], "NAME:P1_L02_L10_R2")
        op = dict(zip(args[1::2], args[2::2]))
        self.assertEqual(op["Faces:="], [5, 6, 7, 8])
        self.assertEqual(op["MaxLength:="], "0.16mm")
        self.assertTrue(op["ApplyToInitialMesh:="])
        self.assertFalse(any(s.startswith("CHECK") for s in self.log))

    def test_ambiguous_lead(self):
        self.editor.GetFaceByPosition.side_effect = lambda p: 1
        with self.assertRaises(ValueError):
            self.build()
        self.boundary.AssignCurrent.assert_not_called()

    def test_invalid_region_must_not_capture_a_lead(self):
        for faces in ([1, 10, 11, 12, 13, 14], [9, 9, 11, 12, 13, 14],
                      [9, 10, 11, 12, 13], [9, 10, 11, 12, 13, 0], []):
            self.reg[:] = faces
            with self.subTest(faces=faces), self.assertRaisesRegex(ValueError, "Region faces"):
                self.build()
        self.boundary.AssignFluxTangential.assert_not_called()

    def test_boundary_readback_rejects_misassigned_faces(self):
        for name, ids in self.assigned.items():
            ids.append(99)
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, name):
                self.build()
            ids.pop()

    def test_mesh_assignment_mismatch(self):
        self.mesh.GetAssignment.return_value = [5, 6, 7]
        with self.assertRaises(RuntimeError):
            self.build()

    def test_reject_wrong_source(self):
        for name in self.nodes:
            node = self.nodes[name]
            with self.subTest(name=name):
                saved = node.GetPropSIValue.side_effect
                node.GetPropSIValue.side_effect = lambda prop: 2
                with self.assertRaises(ValueError):
                    _boundary.check_ports(self.design, self.log.append)
                node.GetPropSIValue.side_effect = saved
        self.nodes["pri"].GetPropValue.return_value = "Individual Potential"
        with self.assertRaises(ValueError):
            _boundary.check_ports(self.design, self.log.append)

    def test_unavailable_readback_warns_on_export(self):
        self.nodes["sec"].GetPropNames.return_value = []
        ports = _boundary.check_ports(self.design, self.log.append)
        self.assertEqual(ports, {"P1": "pri", "S1": "sec"})
        self.assertTrue(any("CHECK sec Current" in item for item in self.log))
        self.boundary.AssignCurrent.assert_not_called()
        self.boundary.AssignVoltage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
