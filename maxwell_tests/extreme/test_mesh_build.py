"""Offline checks of the six annular Maxwell builds in the assembled launcher."""
import cmath
import math
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, call

KIT = Path(__file__).resolve().parent
CAMPAIGN = runpy.run_path(str(KIT / "campaign.py"))
STUDY = runpy.run_path(str(KIT / "06_run_mesh_study.py"))
CASES = ("X01", "X02")


def attr(array, key):
    return array[array.index(key + ":=") + 1]


def vmm(array, key):
    value = attr(array, key)
    if not value.endswith("mm"):
        raise ValueError(value)
    return float(value[:-2])


def project_stub():
    p = Mock(spec=["InsertDesign", "SetActiveDesign", "GetDefinitionManager"])
    d = p.SetActiveDesign.return_value
    d.GetGeometryMode.return_value = "about Z"
    ed = d.SetActiveEditor.return_value
    ed.GetEdgeByPosition.side_effect = [["23"], 17, "33"]
    raw = {"Solids": set(), "Sheets": set()}
    ed.GetObjectsInGroup.side_effect = raw.__getitem__
    object_ids = {}
    ed.GetObjectIDByName.side_effect = object_ids.__getitem__

    def reg(kind):
        def add(_, row):
            name = attr(row, "Name")
            if name in raw[kind]:
                raise ValueError("Duplicate body " + name)
            raw[kind].add(name)
            if name.startswith("Foil_") and not name.endswith("_Hole"):
                object_ids[name] = len(object_ids) + 1
            return name
        return add

    ed.CreatePolyline.side_effect = ed.CreateRectangle.side_effect = reg("Sheets")
    ed.CreateRegion.side_effect = ed.CreateCylinder.side_effect = reg("Solids")

    def sub(s, o):
        if attr(s, "Blank Parts") not in raw["Solids"] or attr(o, "KeepOriginals"):
            raise ValueError("Unexpected subtraction")
        raw["Solids"].remove(attr(s, "Tool Parts"))

    def unite(s, o):
        first, *rest = attr(s, "Selections").split(",")
        if first not in raw["Solids"] or attr(o, "KeepOriginals"):
            raise ValueError("Unexpected union")
        for body in rest:
            raw["Solids"].remove(body)

    ed.Subtract.side_effect = sub
    ed.Unite.side_effect = unite
    mods = {name: Mock() for name in ("BoundarySetup", "MeshSetup", "AnalysisSetup")}
    d.GetModule.side_effect = mods.__getitem__
    b = mods["BoundarySetup"]
    b.GetExcitations.side_effect = lambda: [
        x for (a,), _ in b.AssignWindingGroup.call_args_list for x in (a[0][5:], "Winding")]
    mods["AnalysisSetup"].GetSetups.return_value = ["Setup1"]
    mods["MeshSetup"].GetAssignment.return_value = list(range(1, 9))
    return p, d, ed, b, mods["MeshSetup"], mods["AnalysisSetup"]


class AnnularControl(unittest.TestCase):
    def test_frozen_currents_and_layer_mapping_match_the_kit(self):
        for code in CASES:
            specs = [STUDY["job_spec"](CAMPAIGN, n, code) for n in (6, 7, 8)]
            folder = Path(CAMPAIGN["check_inputs"](specs[0]))
            stack = CAMPAIGN["load"](folder / "studio.json")["stack"]
            populated = [k + 1 for k, w in enumerate(stack["layers"]) if w != "-"]
            target = specs[0]["currents"]
            for s in specs:
                self.assertNotIn("studio", s)
                self.assertEqual(s["layers"], populated)
                self.assertEqual(s["currents"], target)
                self.assertEqual(len(s["foil_mW"]), 8)
                self.assertTrue(all(v > 0 for v in s["foil_mW"]))
                self.assertAlmostEqual(sum(s["foil_mW"]), s["total_mW"], places=10)
                for layer, z in zip(populated, s["centers_mm"]):
                    self.assertAlmostEqual(z, ((len(stack["layers"]) + 1) / 2 - layer) * .197)
            # Sum by the kit's actual turn assignments, including X02's empty slots.
            groups = {}
            for n, pair in zip(populated, target):
                key = stack["layers"][n-1], stack["layer_turns"][n-1]
                groups[key] = groups.get(key, 0j) + complex(*pair)
            self.assertEqual(len(groups), 6)
            for (name, _), value in groups.items():
                self.assertAlmostEqual(value, 1 if name == "P1" else -2, places=11)

    def test_all_control_payloads(self):
        for code in CASES:
            for n, limit in ((6, .0115), (7, .00575), (8, .50)):
                with self.subTest(case=code, experiment=n):
                    self.audit_build(STUDY["job_spec"](CAMPAIGN, n, code), limit)

    def test_closed_ferrite_cross_section_matches_in_rz_and_3d(self):
        # Compare axial and radial bounds in mm, including the annular wall bore.
        rz_parts = set()
        solids = {}
        for n in (7, 8):
            p, _, ed, *_ = project_stub()
            STUDY["build_control"](p, STUDY["job_spec"](CAMPAIGN, n, "X02"), lambda _: None)
            for (payload, info), _ in ed.CreatePolyline.call_args_list:
                if attr(info, "MaterialValue") == '"PM_FERRITE"':
                    pts = payload[5][1:]
                    r, z = ([vmm(t, key) for t in pts] for key in ("X", "Z"))
                    rz_parts.add((min(r), max(r), min(z), max(z)))
            for (payload, info), _ in ed.CreateCylinder.call_args_list:
                solids[attr(info, "Name")] = tuple(vmm(payload, key)
                                                   for key in ("Radius", "ZCenter", "Height"))
        self.assertEqual(rz_parts, {(0., 4., -1.6, 1.6), (10.1, 11.6, -1.6, 1.6),
                                    (0., 11.6, -3.6, -1.6), (0., 11.6, 1.6, 3.6)})
        for half, yoke, wall in (("BOT", -3.6, -1.6), ("TOP", 1.6, 0.)):
            self.assertEqual(solids["CORE_" + half], (11.6, yoke, 2.))
            self.assertEqual(solids["Post_" + half], (4., wall, 1.6))
            self.assertEqual(solids["Wall_" + half], (11.6, wall, 1.6))
            self.assertEqual(solids["Wall_" + half + "_Hole"], (10.1, wall, 1.6))

    def audit_build(self, spec, limit):
        p, d, ed, b, mesh, setup = project_stub()
        self.assertIs(d, STUDY["build_control"](p, spec, lambda _: None))
        rz = spec["experiment"] != 8
        p.InsertDesign.assert_called_once_with("Maxwell 2D" if rz else "Maxwell 3D",
                                                spec["design"], "AC Magnetic", "")
        materials = {a[0][5:]: (float(attr(a, "conductivity")), float(attr(a, "permeability")))
                     for (a,), _ in p.GetDefinitionManager().AddMaterial.call_args_list}
        self.assertEqual(materials, {"PM_COPPER": (44130128.1, 1), "PM_FERRITE": (0, 3000)})
        if rz:
            d.SetSolutionType.assert_called_once_with("AC Magnetic", "about Z")
            bc = b.AssignVectorPotential.call_args.args[0]
            self.assertEqual(attr(bc, "Edges"), [23, 17, 33])
            self.assertEqual(attr(bc, "Value"), "0")
            self.assertEqual(ed.CreatePolyline.call_count, 12)
            self.assertEqual(b.AssignCoil.call_count, 8)
            self.assertEqual(b.AddWindingCoils.call_count, 8)
        else:
            self.assertEqual(ed.CreateRectangle.call_count, 8)
            self.assertEqual(b.AssignCoilTerminal.call_count, 8)
            self.assertEqual(b.AddWindingTerminals.call_count, 8)
            self.assertEqual(ed.CreateCylinder.call_count, 24)
            self.assertEqual(ed.Unite.call_count, 2)
            self.assertEqual(ed.Subtract.call_count, 10)
        self.assertEqual(b.AssignWindingGroup.call_count, 8)
        limits = ed.CreateRegion.call_args.args[0]
        self.assertEqual(vmm(limits, "-XPadding"), 0 if rz else -120)
        for k in ("+X", "+Z", "-Z", "+Y", "-Y"):
            extent = 0 if rz and k.endswith("Y") else 120
            self.assertEqual(vmm(limits, k+"Padding"), extent if k[0] == "+" else -extent)
        seeds = mesh.AssignLengthOp.call_args.args[0]
        self.assertEqual(vmm(seeds, "MaxLength"), limit)
        self.assertTrue(attr(seeds, "RefineInside") and attr(seeds, "RestrictLength"))
        self.assertTrue(attr(seeds, "ApplyToInitialMesh"))
        self.assertFalse(attr(seeds, "RestrictElem"))
        foils = ["Foil_L%02d" % i for i in spec["layers"]]
        self.assertEqual(attr(seeds, "Objects"), foils)
        solver, params = setup.InsertSetup.call_args.args
        self.assertEqual(solver, "AC Magnetic")
        self.assertEqual(attr(params, "Frequency"), "500000Hz")
        for key in ("MaximumPasses", "MinimumPasses"):
            self.assertEqual(attr(params, key), 8 if rz else 12)
        self.assertEqual(attr(params, "PercentRefinement"), 15)
        self.assertEqual(attr(params, "PercentError"), .1 if rz else .2)
        if not rz:
            self.assertEqual(float(attr(params, "LossAdaptiveCtrl")), 0)
        effects = b.SetEddyEffect.call_args.args[0][1][1:]
        self.assertEqual({attr(r, "Object Name") for r in effects if attr(r, "Eddy Effect")}, set(foils))
        for row in effects:
            if not rz:
                self.assertFalse(attr(row, "Displacement Current"))
        for i, n in enumerate(spec["layers"]):
            label = "L%02d" % n
            winding = b.AssignWindingGroup.call_args_list[i].args[0]
            self.assertEqual(winding[0], "NAME:Source_" + label)
            self.assertEqual(attr(winding, "Type"), "Current")
            self.assertTrue(attr(winding, "IsSolid"))
            self.assertEqual(attr(winding, "ParallelBranchesNum"), "1")
            phase = float(attr(winding, "Phase")[:-3])
            self.assertTrue(0 <= phase < 360)
            phasor = cmath.rect(float(attr(winding, "Current")[:-1]), math.radians(phase))
            self.assertAlmostEqual(phasor, complex(*spec["currents"][i]), places=10)
            z = round(spec["centers_mm"][i] - .035, 8)
            if rz:
                obj, info = ed.CreatePolyline.call_args_list[i].args
                pts = obj[5][1:]
                self.assertEqual({vmm(t, "Z") for t in pts}, {z, round(z + .07, 8)})
                self.assertEqual({vmm(t, "X") for t in pts}, {4.475, 9.525})
                self.assertEqual({vmm(t, "Y") for t in pts}, {0.})
                self.assertEqual(attr(info, "Name"), "Foil_" + label)
                coil = b.AssignCoil.call_args_list[i].args[0]
                self.assertEqual(attr(coil, "Objects"), ["Foil_" + label])
                self.assertEqual(attr(coil, "PolarityType"), "positive")
                self.assertEqual(b.AddWindingCoils.call_args_list[i],
                                 call("Source_" + label, ["Coil_" + label]))
            else:
                for j, radius in enumerate((9.525, 4.475)):
                    cylinder = ed.CreateCylinder.call_args_list[2*i+j].args[0]
                    self.assertEqual(vmm(cylinder, "ZCenter"), z)
                    self.assertEqual(vmm(cylinder, "Height"), .07)
                    self.assertEqual(vmm(cylinder, "Radius"), radius)
                rect = ed.CreateRectangle.call_args_list[i].args[0]
                self.assertEqual(attr(rect, "WhichAxis"), "X")
                self.assertEqual([vmm(rect, k) for k in ("XStart", "YStart", "ZStart", "Width", "Height")],
                                 [0, 4.475, z, 5.05, .07])
                terminal = b.AssignCoilTerminal.call_args_list[i].args[0]
                self.assertEqual(attr(terminal, "Objects"), ["Section_" + label])
                self.assertFalse(attr(terminal, "Point out of terminal"))
                self.assertEqual(b.AddWindingTerminals.call_args_list[i],
                                 call("Source_" + label, ["CT_" + label]))

    def test_reject_bad_stack_or_current_before_creating_a_design(self):
        spec = STUDY["job_spec"](CAMPAIGN, 7, "X02")
        for mistake in (dict(centers_mm=spec["centers_mm"][::-1]), dict(currents=[[1, 0]] * 8),
                        dict(layers=list(range(1, 9))), dict(length_mm=0),
                        dict(currents=spec["currents"][:-1] + [[float("nan"), 0]])):
            with self.subTest(mistake=mistake):
                p, *_ = project_stub()
                with self.assertRaises(ValueError):
                    STUDY["build_control"](p, dict(spec, **mistake), lambda _: None)
                p.InsertDesign.assert_not_called()

    def test_reject_incomplete_or_wrong_native_build(self):
        for name in ("xy", "duplicate_edge", "no_winding", "rejected_mesh", "partial_mesh",
                     "wrong_object", "no_setup"):
            with self.subTest(failure=name):
                p, d, ed, b, mesh, setup = project_stub()
                if name == "xy":
                    d.GetGeometryMode.return_value = "XY"
                if name == "duplicate_edge":
                    ed.GetEdgeByPosition.side_effect = [11, 11, 12]
                if name == "no_winding":
                    b.GetExcitations.side_effect = lambda: []
                if name == "rejected_mesh":
                    mesh.AssignLengthOp.return_value = False
                if name == "partial_mesh":
                    mesh.GetAssignment.return_value = list(range(1, 8))
                if name == "wrong_object":
                    mesh.GetAssignment.return_value = list(range(2, 10))
                if name == "no_setup":
                    setup.GetSetups.return_value = []
                spec = STUDY["job_spec"](CAMPAIGN, 6, "X01")
                with self.assertRaises(RuntimeError):
                    STUDY["build_control"](p, spec, lambda _: None)


if __name__ == "__main__":
    unittest.main()
