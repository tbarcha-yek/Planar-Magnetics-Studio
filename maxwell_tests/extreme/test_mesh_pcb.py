"""Offline checks for the PCB arms of 06_run_mesh_study.py (CPython 3)."""
from contextlib import contextmanager
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import runpy
import unittest
from unittest.mock import Mock

KIT = Path(__file__).resolve().parent
C = runpy.run_path(str(KIT / "campaign.py"))
NATIVE = runpy.run_path(str(KIT / "native.py"))
M = runpy.run_path(str(KIT / "06_run_mesh_study.py"))


def attr(payload, name):
    return payload[payload.index(name + ":=") + 1]


def pcb_fixture(case):
    # Exercise the real r4 material, drive and naming checks without creating CAD.
    spec = M["job_spec"](C, 9, case)
    geom = C["geometry"](spec)
    wall_ids = {"P1_IN": 71, "P1_OUT": 72, "S1_IN": 73, "S1_OUT": 74}
    geom.update(boundary_model=Mock(), walls=Mock(return_value=wall_ids))
    project = Mock(spec=["InsertDesign", "SetActiveDesign"])
    d = project.SetActiveDesign.return_value
    ed = d.SetActiveEditor.return_value
    mods = {module: Mock() for module in ("MeshSetup", "BoundarySetup", "AnalysisSetup",
                                           "MaxwellParameterSetup")}
    d.GetModule.side_effect = mods.__getitem__
    return project, d, ed, mods, geom


class InterfaceSeed(unittest.TestCase):
    def fixture(self, case="X01"):
        _, self.d, self.ed, modules, self.geom = pcb_fixture(case)
        self.mesh = modules["MeshSetup"]
        self.spec = M["job_spec"](C, 9, case)
        self.ed.GetFaceIDs.side_effect = {"P1": ["11","12","13"], "S1": [21,22,23]}.__getitem__
        self.ed.GetFaceByPosition.side_effect = ["11",11,12,"12","21",21,22,22]
        self.mesh.GetAssignment.return_value = [22, "11", 21, "12"]
        self.mesh.GetMeshOpAssignment.return_value = None
        self.logs = []

    def seed(self):
        return M["interface_seed"](self.d, self.spec, self.geom, self.logs.append)

    def test_four_faces_at_the_interface_with_and_without_blank_slots(self):
        # Coordinates are the actual board-local sweep endpoints in mm.
        for case, p_lo, p_hi in (("X01", .788, .858), ("X02", 1.379, 1.449)):
            with self.subTest(case=case):
                self.fixture(case)
                faces = self.seed()
                self.assertEqual(faces, [11,12,21,22])
                actual = []
                for (q,), _ in self.ed.GetFaceByPosition.call_args_list:
                    self.assertEqual(attr(q, "YPosition"), "0mm")
                    z = attr(q, "ZPosition")
                    self.assertTrue(z.endswith("mm"))
                    actual.append((attr(q, "BodyName"), attr(q, "XPosition"), float(z[:-2])))
                self.assertEqual(actual, [(body,x,z) for body,levels in
                    (("P1",(p_lo,p_hi)), ("S1",(.591,.661))) for z in levels for x in ("7mm","-7mm")])
                self.mesh.AssignSkinDepthOp.assert_called_once_with([
                    "NAME:InterfaceDepth","Faces:=",faces,"RestrictElem:=",False,
                    "NumMaxElem:=",1000000,"SkinDepth:=","0.030mm",
                    "SurfTriMaxLength:=","0.25mm","NumLayers:=",3])
                self.mesh.GetAssignment.assert_called_once_with("InterfaceDepth")

    def test_bad_face_stops_before_assignment(self):
        for hits in ([11,12], [0,0], [21,21], [11,11,11,11]):
            with self.subTest(hits=hits):
                self.fixture()
                self.ed.GetFaceByPosition.side_effect = hits
                with self.assertRaises(ValueError):
                    self.seed()
                self.mesh.AssignSkinDepthOp.assert_not_called()

    def test_assignment_fallback_and_incomplete_or_rejected_operation(self):
        self.fixture()
        self.mesh.GetAssignment.side_effect = AttributeError("API unavailable")
        self.mesh.GetMeshOpAssignment.return_value = [22,21,12,11]
        self.assertEqual(self.seed(), [11,12,21,22])
        self.fixture()
        self.mesh.GetAssignment.return_value = [11,12,21,23]
        with self.assertRaises(ValueError):
            self.seed()
        self.fixture()
        self.mesh.GetAssignment.return_value = []
        with self.assertRaises(RuntimeError):
            self.seed()
        self.fixture()
        self.mesh.AssignSkinDepthOp.return_value = False
        with self.assertRaises(RuntimeError):
            self.seed()


class LiveControl(unittest.TestCase):
    def setUp(self):
        self.d = Mock()
        self.setup = self.d.GetChildObject.return_value.GetChildObject.return_value
        self.setup.GetPropNames.return_value = ["Solver/Loss Adaptive Control"]
        self.logs = []

    def test_unique_numeric_readback_and_si_fallback(self):
        self.setup.GetPropValue.return_value = "1"
        self.assertEqual(M["read_weight"](self.d, self.logs.append), 1)
        self.d.GetChildObject.assert_called_once_with("Analysis")
        self.d.GetChildObject.return_value.GetChildObject.assert_called_once_with("Setup1")
        self.setup.GetPropValue.assert_called_once_with("Solver/Loss Adaptive Control")
        self.setup.GetPropNames.return_value = ["LossAdaptiveCtrl"]
        self.setup.GetPropValue.side_effect = AttributeError()
        self.setup.GetPropSIValue.return_value = 0.
        self.assertEqual(M["read_weight"](self.d, self.logs.append), 0.)

    def test_live_mismatch_is_fatal(self):
        for e, expected in ((9,0.), (10,1.)):
            spec = M["job_spec"](C,e,"X02")
            self.setup.GetPropValue.return_value = expected
            self.assertEqual(M["check_weight"](self.d,spec,self.logs.append), expected)
            self.setup.GetPropValue.return_value = 1.-expected
            with self.assertRaises(ValueError):
                M["check_weight"](self.d,spec,self.logs.append)

    def test_invalid_hidden_or_ambiguous_never_assumed_confirmed(self):
        spec = M["job_spec"](C,10,"X01")
        for keys, value in [([], 1), (["LossAdaptiveCtrl","Loss Adaptive Control"], 1)] + [
                (["LossAdaptiveCtrl"], v) for v in (True, False, float("nan"), -1, 2, None, "?")]:
            with self.subTest(keys=keys, value=value):
                self.setup.GetPropNames.return_value = keys
                self.setup.GetPropValue.return_value = self.setup.GetPropSIValue.return_value = value
                self.assertIsNone(M["check_weight"](self.d, spec, self.logs.append))
                self.assertIn("CHECK", self.logs[-1])


class NativePCB(unittest.TestCase):
    def test_original_opposing_ports_and_solver_with_only_requested_weight_change(self):
        for case in ("X01", "X02"):
            for e, weight in ((9,"0"), (10,"1")):
                with self.subTest(case=case, experiment=e):
                    spec = M["job_spec"](C,e,case)
                    self.assertEqual(spec["ports"], [[1.,0.],[-2.,0.]])
                    self.assertEqual(spec["turns"], [4,2])
                    project,d,ed,modules,geom = pcb_fixture(case)
                    native = dict(NATIVE, _verify=Mock())
                    self.assertIs(M["build_pcb"](project,spec,geom,native,lambda _:None), d)
                    project.InsertDesign.assert_called_once_with("Maxwell 3D",spec["design"],"AC Magnetic","")
                    geom["boundary_model"].assert_called_once_with(project,ed)
                    geom["walls"].assert_called_once_with(ed)
                    native["_verify"].assert_called_once()
                    b = modules["BoundarySetup"]
                    drives = [entry.args[0] for entry in b.AssignWindingGroup.call_args_list]
                    self.assertEqual([(r[0],attr(r,"Current"),attr(r,"Phase")) for r in drives],
                                     [("NAME:w_P1","1A","0deg"),("NAME:w_S1","2A","180deg")])
                    for r in drives:
                        self.assertTrue(attr(r,"IsSolid"))
                        self.assertEqual(attr(r,"Type"),"Current")
                        self.assertEqual(attr(r,"ParallelBranchesNum"),"1")
                    terminals = [entry.args[0] for entry in b.AssignCoilTerminal.call_args_list]
                    self.assertEqual([(attr(t,"Faces"),attr(t,"Point out of terminal")) for t in terminals],
                                     [([72],False),([71],True),([74],False),([73],True)])
                    b.SetCoreLoss.assert_called_once_with(["CORE_BOT","CORE_TOP"],False)
                    vector = b.SetEddyEffect.call_args.args[0][1][1:]
                    self.assertEqual([attr(v,"Object Name") for v in vector if attr(v,"Eddy Effect")],
                                     ["P1","S1"])
                    self.assertFalse(any(attr(v,"Displacement Current") for v in vector))
                    entries = modules["MaxwellParameterSetup"].AssignMatrix.call_args.args[0][1][1:]
                    self.assertEqual([attr(row,"Source") for row in entries],["w_P1","w_S1"])
                    solver, settings = modules["AnalysisSetup"].InsertSetup.call_args.args
                    self.assertEqual(solver,"AC Magnetic")
                    self.assertEqual(settings[0],"NAME:Setup1")
                    for key, value in (("LossAdaptiveCtrl",weight),("MinimumPasses",12),
                                       ("MaximumPasses",12),("PercentRefinement",15),
                                       ("PercentError",.2),("Frequency","500000Hz"),
                                       ("SaveAllFields",True),("SolveMatrixAtLast",True)):
                        self.assertEqual(attr(settings,key),value)
                    modules["MeshSetup"].AssignSkinDepthOp.assert_not_called()


def foil_ranges(geom):
    """Read z extents from the exported copper sweep commands, independently of job_spec."""
    ed = Mock()
    geom["boundary_model"](Mock(), ed)
    ranges = []
    for (polyline, attributes), _ in ed.CreatePolyline.call_args_list:
        name = attr(attributes, "Name")
        if not name.startswith(("P1_t", "S1_t")):
            continue
        points = next(row[1:] for row in polyline if isinstance(row, list) and
                      row[0] == "NAME:PolylinePoints")
        low, = set(float(attr(point, "Z")[:-2]) for point in points)
        sweep, = [s for (selection, s), _ in ed.SweepAlongVector.call_args_list
                  if attr(selection, "Selections") == name]
        high = low + float(attr(sweep, "SweepVectorZ")[:-2])
        ranges.append((name[:2], int(name.split("_L")[-1]), round(low, 8), round(high, 8)))
    return ranges


class PCBExtraction(unittest.TestCase):
    def read(self, case="X02", experiment=9, fail=False):
        spec = M["job_spec"](C, experiment, case)
        geom = C["geometry"](spec)
        foils = foil_ranges(geom)
        self.assertEqual([row[1] for row in foils], spec["layers"])
        self.assertEqual(len(foils), 8)
        design, editor = Mock(), Mock()
        totals = spec["studio"]
        board = geom["BOARD_Z_MM"]
        wall = geom["WALL_Z_MM"]
        results = {}
        for i, body in enumerate(spec["names"]):
            results[body, None] = totals["whole_mW"][i]
            results[body, (0., board)] = totals["pcb_mW"][i]
            results[body, (board, wall)] = totals["leads_mW"][i]
        slices = []
        for i, (body, _, low, high) in enumerate(foils):
            slices.append((i + 1) * .25)
            results[body, (low, high)] = slices[-1]
        active = []
        seen = []

        @contextmanager
        def volume(ed, low, high, box):
            self.assertIs(ed, editor)
            self.assertEqual(box, geom["REGION_MM"])
            slab = round(low, 8), round(high, 8)
            active.append(slab)
            try:
                yield slab
            finally:
                self.assertEqual(active.pop(), slab)

        def heat(d, body, conductivity, slab):
            self.assertIs(d, design)
            self.assertEqual(conductivity, 44130128.1)
            self.assertEqual(active, [] if slab is None else [slab])
            seen.append((body, slab))
            if fail and (body, slab) == ("P1", foils[3][2:]):
                raise RuntimeError("Missing L04 cut")
            return results[body, slab]

        def solid(report, axis, log):
            self.assertIs(report, design.GetModule.return_value)
            return {x: totals["total_mW"] for x in ([500000] if axis == "Freq" else range(12, 0, -1))}

        def matrix(d, signals, log):
            self.assertEqual(signals, ["w_P1", "w_S1"])
            if fail:
                raise RuntimeError("No RL data")
            return totals["R_mohm"], totals["L_uH"]

        native = dict(NATIVE, _verify=Mock(return_value=editor), _ports=Mock(return_value=spec["ports"]),
                      _FIELDS=dict(volume=volume, power_or_cut=heat, matrix=matrix, _solid=solid))
        data = M["read_pcb"](design, spec, geom, native, lambda _: None)
        self.assertEqual(active, [])
        self.assertCountEqual(seen, list(results))
        self.assertEqual(data["history_mW"], [[i, totals["total_mW"]] for i in range(1, 13)])
        self.assertEqual(data["ports"], spec["ports"])
        for key in ("whole_mW", "pcb_mW", "leads_mW", "total_mW"):
            self.assertEqual(data[key], totals[key])
        if fail:
            slices[3] = None
        self.assertEqual(data["slab_mW"], slices)
        data.update(loss_weight=spec["weight"], weight_before=spec["weight"],
                    seed_faces=[11, 12, 21, 22] if experiment == 9 else [])
        return spec, data

    def test_pcb_cuts_and_reports_follow_both_exported_stacks(self):
        for case in ("X01", "X02"):
            for experiment in (9, 10):
                with self.subTest(case=case, experiment=experiment), TemporaryDirectory() as root:
                    spec, data = self.read(case, experiment)
                    self.assertEqual(data["flags"], [])
                    grade = M["grade"](C, spec, data)
                    self.assertEqual((grade["status"], grade["studio_grade"]), ("READ", "PASS"))
                    M["write_job"](C, root, spec, data, grade)
                    with (Path(root) / "slices.csv").open(newline="") as f:
                        rows = list(csv.reader(f))
                    self.assertEqual([row[0] for row in rows[1:]], ["L%02d" % n for n in spec["layers"]])
                    self.assertEqual([row[1] for row in rows[1:]], ["P1"] * 4 + ["S1"] * 4)
                    self.assertEqual([float(row[2]) for row in rows[1:]], data["slab_mW"])

    def test_failed_matrix_and_single_slice_retain_independent_measurements(self):
        spec, data = self.read(fail=True)
        self.assertIsNone(data["R_mohm"])
        self.assertIsNone(data["L_uH"])
        self.assertTrue(any("L04" in s for s in data["flags"]))
        self.assertTrue(any("Matrix" in s for s in data["flags"]))
        self.assertEqual(M["grade"](C, spec, data)["status"], "REVIEW")

    def test_pre_and_post_solve_loss_control_checks(self):
        spec, data = self.read(experiment=10)
        for field in ("weight_before", "loss_weight"):
            for bad in (None, .5, 0.):
                with self.subTest(field=field, bad=bad):
                    check = M["grade"](C, spec, dict(data, **{field: bad}))
                    self.assertEqual(check["status"], "REVIEW")

    def test_no_seed_confirmation_without_four_distinct_faces(self):
        spec, data = self.read()
        data["seed_faces"] = [11, 11, 21, 22]
        self.assertEqual(M["grade"](C, spec, data)["status"], "REVIEW")


if __name__ == "__main__":
    unittest.main()
