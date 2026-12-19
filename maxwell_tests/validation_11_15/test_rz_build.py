"""Check AEDT command payloads without an AEDT installation."""
import cmath
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent)] + sys.path):
    import rz_build
    from rings_lib import circuit


def prop(array, key):
    return array[array.index(key + ":=") + 1]


def project():
    p = Mock(spec=["InsertDesign", "SetActiveDesign", "GetDefinitionManager"])
    d = Mock(spec=["SetSolutionType", "GetGeometryMode", "SetActiveEditor", "GetModule"])
    p.SetActiveDesign.return_value = d
    d.GetGeometryMode.return_value = "about Z"
    ed = Mock(spec=["SetModelUnits", "CreatePolyline", "CreateRegion", "GetEdgeByPosition", "FitAll"])
    d.SetActiveEditor.return_value = ed
    ed.CreatePolyline.side_effect = lambda _, attrs: prop(attrs, "Name")
    ed.GetEdgeByPosition.side_effect = [["5"], "6", 7]
    b = Mock(spec=["AssignVectorPotential", "AssignCoil", "AssignWindingGroup",
                   "AddWindingCoils", "SetEddyEffect", "GetExcitations"])
    b.GetExcitations.side_effect = lambda: [
        k for (w,), _ in b.AssignWindingGroup.call_args_list for k in (w[0][5:], "Winding")
    ]
    m = Mock(spec=["AssignLengthOp", "GetAssignment"])
    m.GetAssignment.return_value = list(range(1, 12))
    a = Mock(spec=["InsertSetup", "GetSetups"])
    a.GetSetups.return_value = ["Setup1"]
    d.GetModule.side_effect = {"MeshSetup": m, "BoundarySetup": b, "AnalysisSetup": a}.__getitem__
    return p, d, ed, b, m, a


def spec(case=11, drive="S", mesh="standard", fixed=True):
    inputs = dict(experiment=case, mesh=mesh, fixed=fixed, drive=drive)
    if fixed:
        ref = json.loads(Path(__file__).with_name("reference.json").read_text())
        inputs["currents"] = ref["air" if case == 11 else "closed"]["cases"][drive]["currents"]
    return inputs


def boxes(ed):
    result = {}
    for (payload, attrs), _ in ed.CreatePolyline.call_args_list:
        assert prop(payload, "IsPolylineCovered") and prop(payload, "IsPolylineClosed")
        points, segments = payload[5:7]
        assert len(segments) == 5 and points[1] == points[-1]
        assert all(prop(pt, "Y") == "0mm" for pt in points[1:])
        limits = []
        for axis in ["X", "Z"]:
            limits.extend(sorted(set(float(prop(pt, axis)[:-2]) for pt in points[1:])))
        result[prop(attrs, "Name")] = tuple(limits)
    return result


class BuildRZ(unittest.TestCase):
    def test_constant_outer_potential_has_no_position_frame(self):
        # AEDT 2026 R1.4 rejects a named coordinate system for a constant.
        _, _, ed, b, _, _ = project()
        rz_build._outer_boundary(ed, b)
        b.AssignVectorPotential.assert_called_once()
        bc = b.AssignVectorPotential.call_args.args[0]
        self.assertEqual(bc[0], "NAME:Outer_A0")
        self.assertEqual(prop(bc, "Edges"), [5, 6, 7])
        self.assertEqual(prop(bc, "Phase"), "0deg")
        self.assertEqual(prop(bc, "Value"), "0")
        self.assertEqual(prop(bc, "CoordinateSystem"), "")

    def test_geometry_box_eddy_and_setup(self):
        for case, mesh, limit in [(11, "standard", "0.023mm"), (12, "fine", "0.0115mm")]:
            p, d, ed, b, m, a = project()
            got = rz_build.build(None, p, "test", spec(case, mesh=mesh), ".", Mock())
            self.assertIs(got, d)
            p.InsertDesign.assert_called_once_with("Maxwell 2D", "test", "AC Magnetic", "")
            d.SetSolutionType.assert_called_once_with("AC Magnetic", "about Z")
            rects = boxes(ed)
            self.assertEqual(len(rects), 11 if case == 11 else 15)
            for n in range(1, 12):
                z = 197 * (6 - n)
                self.assertEqual(rects["Foil_L%02d" % n], (4.475, 9.525, (z-35)/1000, (z+35)/1000))
            mats = [args[0] for args, _ in p.GetDefinitionManager().AddMaterial.call_args_list]
            self.assertEqual(prop(mats[0], "conductivity"), "44130128.1")
            self.assertEqual(len(mats), 1 if case == 11 else 2)
            if case == 12:
                self.assertEqual(prop(mats[1], "permeability"), "3000")
                self.assertEqual(prop(mats[1], "conductivity"), "0")
                self.assertEqual(rects["Core_Post"], (0, 4, -1.6, 1.6))
                self.assertEqual(rects["Core_Return"], (10.1, 11.6, -1.6, 1.6))
                self.assertEqual(rects["Core_Upper"], (0, 11.6, 1.6, 3.6))
                self.assertEqual(rects["Core_Lower"], (0, 11.6, -3.6, -1.6))
            region = ed.CreateRegion.call_args.args[0]
            for axis, value in [("+X", 120), ("+Z", 120), ("-Z", -120)]:
                self.assertEqual(prop(region, axis+"PaddingType"), "Absolute Position")
                self.assertEqual(float(prop(region, axis+"Padding")[:-2]), value)
            bc = b.AssignVectorPotential.call_args.args[0]
            self.assertEqual(prop(bc, "Edges"), [5, 6, 7])
            self.assertEqual(prop(bc, "Value"), "0")
            eddies = b.SetEddyEffect.call_args.args[0][1][1:]
            self.assertEqual([prop(row, "Object Name") for row in eddies], rz_build.FOILS)
            self.assertTrue(all(prop(row, "Eddy Effect") for row in eddies))
            op = m.AssignLengthOp.call_args.args[0]
            self.assertTrue(prop(op, "RefineInside"))
            self.assertFalse(prop(op, "RestrictElem"))
            self.assertEqual(prop(op, "MaxLength"), limit)
            self.assertEqual(prop(op, "Objects"), rz_build.FOILS)
            mode, setup = a.InsertSetup.call_args.args
            self.assertEqual((mode, setup[0]), ("AC Magnetic", "NAME:Setup1"))
            self.assertEqual(prop(setup, "Frequency"), "500000Hz")
            self.assertEqual(prop(setup, "MaximumPasses"), 8)

    def test_fixed_phasors_and_polarity(self):
        for case in (11, 12):
            for drive in ("S", "P", "Q", "OPP"):
                inputs = spec(case, drive)
                p, d, ed, b, m, a = project()
                rz_build.build(None, p, "test", inputs, ".", Mock())
                self.assertEqual(b.AssignWindingGroup.call_count, 11)
                for i, (x, y) in enumerate(inputs["currents"]):
                    w = b.AssignWindingGroup.call_args_list[i].args[0]
                    self.assertEqual(w[0], "NAME:Source_L%02d" % (i+1))
                    self.assertEqual(prop(w, "Type"), "Current")
                    self.assertTrue(prop(w, "IsSolid"))
                    self.assertEqual(prop(w, "ParallelBranchesNum"), "1")
                    amp = float(prop(w, "Current")[:-1])
                    phase = float(prop(w, "Phase")[:-3])
                    self.assertLess(abs(cmath.rect(amp, math.radians(phase))-complex(x, y)), 1.e-8)
                    if drive == "S" and i % 2:
                        self.assertEqual((amp, phase), (0, 0))
                    coil = b.AssignCoil.call_args_list[i].args[0]
                    self.assertEqual(prop(coil, "Objects"), [rz_build.FOILS[i]])
                    self.assertEqual(prop(coil, "PolarityType"), "positive")
                    self.assertEqual(b.AddWindingCoils.call_args_list[i].args, (w[0][5:], [coil[0][5:]]))

    @patch.object(circuit, "connect")
    def test_external_split(self, connect):
        p, d, ed, b, m, a = project()
        log = Mock()
        rz_build.build(None, p, "fz", spec(12, "Q", fixed=False), ".", log)
        connect.assert_called_once_with(p, d, "fz", "Q", ".", log)
        self.assertEqual(b.AssignWindingGroup.call_count, 11)
        for (w,), _ in b.AssignWindingGroup.call_args_list:
            self.assertEqual(prop(w, "Type"), "External")
            self.assertEqual(prop(w, "ParallelBranchesNum"), "1")
            self.assertTrue(prop(w, "IsSolid"))

    def test_fail_closed(self):
        for idx, value in [(0, [0., 0.]), (1, [1., 0.]), (2, [float("nan"), 0.])]:
            p, d, ed, b, m, a = project()
            inputs = spec()
            inputs["currents"][idx] = value
            with self.assertRaises(ValueError):
                rz_build.build(None, p, "test", inputs, ".", Mock())
            p.InsertDesign.assert_not_called()
        d.GetGeometryMode.return_value = "XY"
        with self.assertRaises(RuntimeError):
            rz_build.build(None, p, "test", spec(), ".", Mock())
        ed.CreatePolyline.assert_not_called()

    def test_refuse_silent_assignment_failures(self):
        for message in ("winding", "foil IDs", "setup"):
            p, d, ed, b, m, a = project()
            if message == "winding":
                b.GetExcitations.side_effect = lambda: ["Source_L01", "Winding"]
            elif message == "foil IDs":
                m.GetAssignment.return_value = [1, 2, 3]
            else:
                a.GetSetups.return_value = []
            with self.assertRaisesRegex(RuntimeError, message):
                rz_build.build(None, p, "test", spec(), ".", Mock())


if __name__ == "__main__":
    unittest.main()
