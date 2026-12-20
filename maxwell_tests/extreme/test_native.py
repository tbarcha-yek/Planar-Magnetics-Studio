"""Simulate native Maxwell property, field and report APIs without launching AEDT."""
import math
from pathlib import Path
import runpy
import unittest
from unittest.mock import MagicMock

NATIVE = runpy.run_path(str(Path(__file__).with_name("native.py")))


def prop(args, name):
    return args[args.index(name+":=")+1]


def fixture(n=2):
    names = {1: ["P1"], 2: ["P1", "S1"], 4: ["P1", "P2", "S1", "S2"]}[n]
    pins = [(name+"_"+end, "%gmm" % (x+4*i), "4mm")
            for i, name in enumerate(names) for end, x in (("IN", .5), ("OUT", 2.))]
    ids = {tag: i+1 for i, (tag, x, y) in enumerate(pins)}
    return dict(WALL_PINS=pins, SOLIDS=names+["PCB", "CORE_BOT", "CORE_TOP", "Region"],
                walls=lambda ed: ids, boundary_model=MagicMock(), PIN_RADIUS_MM=.52,
                POSITIVE_END="OUT", REGION_MM=(-41., -41., -9., 41., 41., 12.25),
                WALL_Z_MM=12.25, BOARD_Z_MM=1.25, SIGMA_CU=44130128.1)


class Model:
    def __init__(self, geom, ports, passes=12):
        self.geom = geom
        self.names = names = list(geom["SOLIDS"][:-4])
        self.spec = dict(names=names, ports=ports, passes=passes, f_hz=500000)
        self.log = []
        self.project = MagicMock()
        self.d = self.project.SetActiveDesign.return_value
        self.d.GetDesignType.return_value = "Maxwell 3D"
        self.d.GetSolutionType.return_value = "AC Magnetic"
        self.ed = self.d.SetActiveEditor.return_value
        self.ed.GetActiveCoordinateSystem.return_value = "Global"
        self.ed.GetModelUnits.return_value = "mm"
        self.groups = {"Solids": geom["SOLIDS"], "Non Model": [], "Sheets": []}
        self.ed.GetObjectsInGroup.side_effect = self.groups.__getitem__
        self.faces = {tag: i+1 for i, (tag, _, _) in enumerate(geom["WALL_PINS"])}
        coords = {(x, y): self.faces[tag] for tag, x, y in geom["WALL_PINS"]}
        self.ed.GetFaceByPosition.side_effect = lambda a: coords[(prop(a, "XPosition"), prop(a, "YPosition"))]
        self.ed.GetFaceIDs.side_effect = lambda s: [v for k, v in self.faces.items() if k.startswith(s+"_")]

        def create(params, attrs):
            if prop(attrs, "Flags") == "NonModel#":
                self.groups["Non Model"].append(prop(attrs, "Name"))
        self.ed.CreateCylinder.side_effect = create
        self.ed.CreateBox.side_effect = create
        self.ed.Delete.side_effect = lambda a: self.groups["Non Model"].remove(prop(a, "Selections"))
        self.bc, self.an, self.fr, self.report, self.mat = [MagicMock() for _ in range(5)]
        self.d.GetModule.side_effect = {
            "BoundarySetup": self.bc, "AnalysisSetup": self.an, "FieldsReporter": self.fr,
            "ReportSetup": self.report, "MaxwellParameterSetup": self.mat}.__getitem__
        self.bc.GetEddyEffect.side_effect = lambda name: name in names
        self.bc.GetDisplacementCurrent.return_value = False
        self.bc.GetExcitations.return_value = [v for s in names for v in ("w_"+s, "Winding Group")]
        self.bc.GetExcitations.return_value += [v for tag in self.faces for v in ("w_"+tag, "Coil Terminal")]
        self.bc.GetAssignment.side_effect = lambda name: [str(self.faces[name[2:]])]
        self.an.GetSetups.return_value = ["Setup1"]
        self.props = {"Setup1": {"Frequency": 500000., "LossAdaptiveCtrl": 0.}}
        def assigned(entry):
            self.props[entry[0][5:]] = {
                "Current": float(prop(entry, "Current")[:-1]),
                "Phase": math.radians(float(prop(entry, "Phase")[:-3])),
                "Type": "Winding Group", "Winding Type": "Current", "Is Solid": "Solid"}
        self.bc.AssignWindingGroup.side_effect = assigned
        def child(name):
            node = MagicMock()
            node.GetPropNames.return_value = list(self.props[name])
            node.GetPropValue.side_effect = self.props[name].__getitem__
            node.GetPropSIValue.side_effect = self.props[name].__getitem__
            return node
        self.d.GetChildObject.return_value.GetChildObject.side_effect = child

    def build(self):
        return NATIVE["build"](self.project, "PCB", self.spec, self.geom, self.log.append)

    def fields(self, fault=None):
        names, ports = self.names, self.spec["ports"]
        pos = 1. if self.geom["POSITIVE_END"] == "OUT" else -1.
        samples = [sign*v*.001 for port in ports for sign in (-pos, pos) for v in port]
        if fault == "inductor_return":
            samples[0] = -0.085 * 0.001
        for fraction in (1., .75, .25):
            samples.extend(fraction*(i+1)*self.geom["SIGMA_CU"]/500. for i in range(len(names)))
        self.report.GetAvailableReportTypes.return_value = ["AC Magnetic"]
        self.report.GetAvailableDisplayTypes.return_value = ["Data Table"]
        self.report.GetAvailableSolutions.return_value = ["Setup1 : LastAdaptive", "Setup1 : AdaptivePass"]
        self.report.GetAllCategories.return_value = ["R", "L", "Loss"]
        matrices = {"%s(w_%s,w_%s)" % (op, a, b): (i+1 if a == b else -.1)*scale
                    for op, scale in [("R", .001), ("L", 1.e-6)]
                    for i, a in enumerate(names) for b in names}
        def expressions(*args):
            return ["SolidLoss"] if args[-1] == "Loss" else sorted(
                (k for k in matrices if k.startswith(args[-1])), reverse=True)
        self.report.GetAllQuantities.side_effect = expressions
        def query(kind, solution, context, families, expressions):
            row = MagicMock()
            row.IsDataComplex.return_value = False
            row.GetSweepValues.return_value = [500000.]
            if kind == "Fields":
                v = samples.pop(0)
                if fault == "field" and len(samples) == len(names)*3-1:
                    raise RuntimeError("Field failure")
                row.GetRealDataValues.return_value = [v]
            elif solution.endswith("AdaptivePass"):
                row.GetSweepValues.return_value = [2., 1.]
                row.GetRealDataValues.return_value = [.003, .002]
            elif expressions == ["SolidLoss"]:
                row.GetRealDataValues.return_value = [.003]
            else:
                if fault == "matrix":
                    return [row, row]
                row.GetRealDataValues.side_effect = lambda k, si: [matrices[k]] if si else []
            return [row]
        self.report.GetSolutionDataPerVariation.side_effect = query

    def read(self):
        return NATIVE["read"](self.d, self.spec, self.geom, self.log.append)


class NativeCampaign(unittest.TestCase):
    def test_builder_and_reader(self):
        for n, positive, passes in ((1, "OUT", 16), (2, "OUT", 12), (4, "IN", 12), (4, "OUT", 12)):
            with self.subTest(n=n, positive=positive):
                ports = [[1., 0.], [0., 2.5], [-.5, 0.], [.2, -.4]][:n]
                model = Model(dict(fixture(n), POSITIVE_END=positive), ports, passes)
                self.assertIs(model.build(), model.d)
                args = model.an.InsertSetup.call_args.args[1]
                for key, val in (("MaximumPasses", passes), ("MinimumPasses", passes),
                                 ("PercentError", .2), ("PercentRefinement", 15),
                                 ("SaveAllFields", True), ("LossAdaptiveCtrl", "0"),
                                 ("Frequency", "500000Hz")):
                    self.assertEqual(prop(args, key), val)
                entry = model.mat.AssignMatrix.call_args.args[0][1]
                self.assertEqual([prop(e, "Source") for e in entry[1:]], ["w_"+s for s in model.names])
                coils = model.bc.AssignCoilTerminal.call_args_list
                self.assertEqual(len(coils), 2*n)
                for call in coils:
                    a = call.args[0]
                    pin = a[0][7:]
                    self.assertEqual(prop(a, "Faces"), [model.faces[pin]])
                    self.assertEqual(prop(a, "Point out of terminal"), not pin.endswith("_"+positive))
                for e in model.bc.SetEddyEffect.call_args.args[0][1][1:]:
                    self.assertFalse(prop(e, "Displacement Current"))
                    self.assertEqual(prop(e, "Eddy Effect"), prop(e, "Object Name") in model.names)
                model.fields()
                data = model.read()
                self.assertFalse(data["flags"], model.log)
                self.assertEqual(data["ports"], ports)
                self.assertEqual(data["history_mW"], [[1, 2.], [2, 3.]])
                self.assertEqual(data["total_mW"], 3.)
                for i in range(n):
                    for k, frac in (("whole_mW", 1.), ("pcb_mW", .75), ("leads_mW", .25)):
                        self.assertAlmostEqual(data[k][i], frac*(i+1))
                    for j in range(n):
                        for key in ("R_mohm", "L_uH"):
                            self.assertAlmostEqual(data[key][i][j], i+1 if i == j else -.1)
                self.assertFalse(model.groups["Non Model"])
                self.assertEqual(model.ed.Delete.call_count, 2*n+2)
                self.assertEqual(model.fr.DeleteNamedExpr.call_count, 7*n)
                # All contacts in the synthetic geometry share one quadrant.
                # Each box covers the intended circular cross section and
                # stays clear of its return even in the four-winding case.
                for i, call in enumerate(model.ed.CreateBox.call_args_list[:2*n]):
                    args = call.args[0]
                    x = float(prop(args, "XPosition")[:-2])
                    width = float(prop(args, "XSize")[:-2])
                    center = float(model.geom["WALL_PINS"][i][1][:-2])
                    other = float(model.geom["WALL_PINS"][i^1][1][:-2])
                    self.assertAlmostEqual(x+width/2., center)
                    self.assertGreater(width/2., model.geom["PIN_RADIUS_MM"])
                    self.assertLess(width/2.+model.geom["PIN_RADIUS_MM"], abs(other-center))
                    self.assertEqual(float(prop(args, "ZSize")[:-2]), 1.)
                model.d.Analyze.assert_not_called()
                model.project.Save.assert_not_called()

    def test_invalid_input_rejected_before_insert(self):
        for changes in (dict(passes=7), dict(f_hz=400000), dict(names=["P1", "P1"]),
                        dict(ports=[[0., 0.]]*2), dict(ports=[[1., 0.]])):
            model = Model(fixture(), [[1., 0.], [0., 0.]])
            model.spec.update(changes)
            with self.assertRaises(ValueError):
                model.build()
            model.project.InsertDesign.assert_not_called()

    def test_unexpected_state_and_phase(self):
        model = Model(fixture(), [[1., 0.], [0., 2.5]])
        model.build()
        model.props["w_S1"]["Phase"] *= -1.
        with self.assertRaisesRegex(ValueError, "phase"):
            model.read()
        model.props["w_S1"]["Phase"] *= -1.
        model.bc.GetDisplacementCurrent.return_value = True
        with self.assertRaisesRegex(ValueError, "Displacement"):
            model.read()
        model.bc.GetDisplacementCurrent.return_value = False
        model.props["Setup1"]["Frequency"] = 600000.
        with self.assertRaisesRegex(ValueError, "Frequency"):
            model.read()

    def test_readers_reject_extra_sweep_points(self):
        row = MagicMock()
        row.GetSweepValues.return_value = [450000., 500000.]
        row.GetRealDataValues.return_value = [.001, .001]
        row.IsDataComplex.return_value = False
        report = MagicMock()
        report.GetSolutionDataPerVariation.return_value = [row]
        funcs = NATIVE["_FIELDS"]
        with self.assertRaisesRegex(ValueError, "single 500 kHz"):
            funcs["_series"](report, "AC Magnetic", "Setup1 : LastAdaptive", [], "SolidLoss", "Freq")
        row.ReleaseData.assert_called_once()
        with self.assertRaisesRegex(ValueError, "single 500 kHz"):
            funcs["_values"](row, ["R(w_P1,w_P1)", "L(w_P1,w_P1)"], 1)

    def test_failed_measurement_does_not_erase_other_channels(self):
        for fault in ("matrix", "field"):
            model = Model(fixture(), [[1., 0.], [0., 0.]])
            model.build()
            model.fields(fault)
            data = model.read()
            self.assertEqual(len(data["flags"]), 1, model.log)
            self.assertEqual(data["R_mohm"] is None, fault == "matrix")
            self.assertEqual(data["whole_mW"][0] is None, fault == "field")
            self.assertAlmostEqual(data["whole_mW"][1], 2.)
            self.assertAlmostEqual(data["leads_mW"][0], .25)
            self.assertFalse(model.groups["Non Model"])
            self.assertEqual(model.fr.DeleteNamedExpr.call_count, 14)

    def test_inductor_rejects_fifteen_percent_return_imbalance(self):
        model = Model(fixture(1),[[0.1,0.]])
        model.build()
        model.fields("inductor_return")
        data = model.read()
        self.assertAlmostEqual(data["ports"][0][0],0.1)
        self.assertTrue(any("mismatch" in e and "0.002 A" in e for e in data["flags"]))
