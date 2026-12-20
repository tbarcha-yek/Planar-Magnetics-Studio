"""CPython checks of the native queue using synthetic Maxwell-shaped data only.

No solver, live projects or installed libraries are used. This verifies orchestration,
signs, peak/SI units and reporting. Only a run in AEDT can check the actual bindings.
"""
import cmath
import csv
import math
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
import zipfile


def arg(args, name):
    key = name + ':='
    return args[args.index(key) + 1]


def labelled(args):
    assert args[0].startswith("NAME:")
    return args[0][5:]


class Variation:
    def __init__(self, axis, samples, columns):
        self.axis, self.x, self.y = axis, samples, columns

    def GetSweepValues(self, axis, si):
        assert si and axis == self.axis
        return self.x

    def GetRealDataValues(self, expr, si):
        assert si
        return self.y[expr]

    def IsDataComplex(self, expr):
        return False

    def ReleaseData(self):
        pass


class Design:
    """Use a positive diagonal network with additional common flux and resistance.

    The common terms vanish for the opposing drive. Each pair then has a known
    independent voltage-divider solution. All returned report samples are SI.
    """
    def __init__(self, project, name):
        self.project, self.name = project, name
        self.shapes, self.groups, self.ids = {}, {}, {}
        self.face_ids, self.mesh, self.setup = {}, {}, {}
        self.sources, self.coils, self.effects = {}, {}, {}
        self.matrix, self.stack, self.expressions = [], [], {}
        self.solved = False
        self.shifted = False

    def GetName(self):
        return self.name

    def GetDesignType(self):
        return "Maxwell 3D"

    def GetSolutionType(self):
        return "AC Magnetic"

    def GetModule(self, name):
        assert name in ("BoundarySetup", "MeshSetup", "AnalysisSetup", "MaxwellParameterSetup",
                        "ReportSetup", "FieldsReporter")
        return self

    def SetActiveEditor(self, name):
        assert name == "3D Modeler"
        return self

    def GetActiveCoordinateSystem(self):
        return "Global"

    def SetModelUnits(self, args):
        assert arg(args, "Units") == "mm"

    def GetModelUnits(self):
        return "mm"

    def FitAll(self):
        pass

    def add(self, params, attrs, group):
        name = arg(attrs, "Name")
        assert name not in self.shapes
        self.groups[name] = group
        self.shapes[name] = params
        self.ids[name] = len(self.ids) + 1

    def CreateCylinder(self, params, attrs):
        self.add(params, attrs, "Solids")

    def CreateRegion(self, params, attrs):
        self.add(params, attrs, "Solids")

    def CreateRectangle(self, params, attrs):
        self.add(params, attrs, "Sheets")

    CreatePolyline = CreateRectangle

    def CreateBox(self, params, attrs):
        assert arg(attrs, "Flags") == "NonModel#"
        self.add(params, attrs, "Non Model")

    def SweepAlongVector(self, selection, params):
        self.groups[arg(selection, "Selections")] = "Solids"

    def remove(self, name):
        del self.groups[name], self.shapes[name]

    def Delete(self, selection):
        name = arg(selection, "Selections")
        assert self.groups[name] == "Non Model"
        self.remove(name)

    def Subtract(self, selection, params):
        assert not arg(params, "KeepOriginals")
        self.remove(arg(selection, "Tool Parts"))

    def Unite(self, selection, params):
        for name in arg(selection, "Selections").split(",")[1:]:
            self.remove(name)

    def GetObjectsInGroup(self, group):
        return [n for n in self.groups if self.groups[n] == group]

    def GetObjectIDByName(self, name):
        return self.ids[name]

    def GetFaceIDs(self, name):
        start = self.ids[name] * 100
        return list(range(start, start + 50))

    def GetFaceByPosition(self, params):
        name = arg(params, "BodyName")
        xyz = tuple(float(arg(params, axis+"Position")[:-2]) for axis in "XYZ")
        key = (name, xyz if name.startswith("CORE") else xyz[2])
        return self.face_ids.setdefault(key, self.GetFaceIDs(name)[len(self.face_ids) % 50])

    def AssignWindingGroup(self, params):
        assert arg(params, "Type") == "Current" and arg(params, "IsSolid")
        amp = float(arg(params, "Current")[:-1])
        angle = math.radians(float(arg(params, "Phase")[:-3]))
        self.sources[labelled(params)] = cmath.rect(amp, angle)

    def AssignCoilTerminal(self, params):
        name = labelled(params)
        self.coils[name] = arg(params, "Objects")[0]
        assert self.coils[name] in self.shapes and not arg(params, "Point out of terminal")

    def AddWindingTerminals(self, source, names):
        assert self.coils[names[0]] == source.replace("Source_", "Section_")

    def GetExcitations(self):
        return [v for n in self.sources for v in (n, "Winding Group")]

    def SetEddyEffect(self, params):
        self.effects = {arg(r, "Object Name"): r for r in params[1][1:]}

    def GetEddyEffect(self, name):
        return arg(self.effects[name], "Eddy Effect")

    def GetDisplacementCurrent(self, name):
        return arg(self.effects[name], "Displacement Current")

    def SetCoreLoss(self, names, flag):
        assert not flag

    def AssignLengthOp(self, params):
        self.mesh[labelled(params)] = [self.ids[n] for n in arg(params, "Objects")]

    def AssignSkinDepthOp(self, params):
        self.mesh[labelled(params)] = arg(params, "Faces")

    def GetAssignment(self, name):
        return self.mesh[name]

    def InsertSetup(self, kind, params):
        assert kind == "AC Magnetic" and arg(params, "Frequency") == "500000Hz"
        assert arg(params, "SolveMatrixAtLast") and arg(params, "SaveAllFields")
        self.setup[labelled(params)] = params

    def GetSetups(self):
        return list(self.setup)

    def AssignMatrix(self, params):
        assert labelled(params) == "Matrix1"
        self.matrix = [arg(r, "Source") for r in params[1][1:]]
        assert self.matrix == sorted(self.sources) and len(self.matrix) == 8

    def ValidateDesign(self):
        assert len(self.coils) == 8 and len(self.matrix) == 8
        assert len(self.GetObjectsInGroup("Solids")) == 11
        assert all(self.GetEddyEffect(n) == n.startswith("Foil_") and
                   not self.GetDisplacementCurrent(n) for n in self.effects)
        return 1

    def Analyze(self, setup):
        assert setup == "Setup1" and not self.solved
        self.solved = True
        desktop = self.project.desktop
        # A deterministic change on the first FREE mesh for X01, retained on replay.
        self.shifted = (desktop.shift and "Source_L05" in self.sources and
                        any("Source_L05" in d.sources for d in desktop.solves))
        desktop.solves.append(self)
        if desktop.switch:
            desktop.active = desktop.existing
        if desktop.stop:
            (desktop.root / "STOP.txt").touch()
        return 0

    def GetAvailableReportTypes(self):
        return ["AC Magnetic", "Fields"]

    def GetAvailableDisplayTypes(self, kind):
        return ["Data Table"]

    def GetAvailableSolutions(self, kind):
        return ["Setup1 : LastAdaptive", "Setup1 : AdaptivePass"]

    def GetAllCategories(self, kind, table, solution, context):
        return ["Loss", "L", "R"]

    def series_resistance(self, index):
        return .001 * (index + 1 + (2 if self.shifted and index == 4 else 0))

    def entries(self, kind):
        # Reverse order to detect reports that silently assume trace order.
        for i, a in reversed(list(enumerate(self.matrix))):
            for j, b in reversed(list(enumerate(self.matrix))):
                value = (.0002 + self.series_resistance(i)*(i == j)) if kind == "R" else (
                    5.e-6 + 1.e-9*(i == j))
                yield "%s(%s,%s)" % (kind, a, b), value

    def GetAllQuantities(self, kind, table, solution, context, category):
        if category == "Loss":
            return ["SolidLoss"]
        assert "Matrix1" in context
        if self.project.desktop.no_matrix:
            return []
        return list(dict(self.entries(category)))

    def loss_W(self, index):
        return .5 * self.series_resistance(index) * abs(self.sources[self.matrix[index]])**2

    def CalcStack(self, op):
        assert op.lower() == "clear"
        self.stack = []

    def push(self, value):
        self.stack.append(value)

    CalcOp = EnterQty = EnterVol = EnterSurf = EnterVector = push

    def AddNamedExpression(self, name, category):
        assert category == "Fields" and self.stack[-1] == "Integrate"
        selected = next(s for s in self.stack if str(s).startswith(("Section_", "Foil_")))
        source = "Source_" + selected.split("_")[-1]
        loss = self.loss_W(self.matrix.index(source))
        if selected.startswith("Section_"):
            jx = -self.sources[source]
            if self.project.desktop.bad_cut and source == 'Source_L01':
                jx *= -1
            value = jx.real if "Real" in self.stack else jx.imag
        elif "OhmicLoss" in self.stack:
            value = loss
        else:
            assert "Conj" in self.stack and "Dot" in self.stack
            frac = 1.
            if "Domain" in self.stack:
                box = self.shapes[self.stack[-2]]
                h = float(arg(box, "YSize")[:-2])
                frac = .6 if math.isclose(h, 12.5) else .2
            value = 2 * 44130128.1 * loss * frac
        self.expressions[name] = value

    def DeleteNamedExpr(self, name):
        del self.expressions[name]

    def GetSolutionDataPerVariation(self, kind, solution, context, families, expressions):
        assert self.solved
        axis = families[0][:-2]
        count = arg(self.setup["Setup1"], "MaximumPasses")
        x = [500000.] if axis == "Freq" else list(range(1, count + 1))
        samples = {"SolidLoss": sum(self.loss_W(i) for i in range(8))}
        samples.update(self.entries("R"))
        samples.update(self.entries("L"))
        samples.update(self.expressions)
        return [Variation(axis, x, {k: [samples[k]]*len(x) for k in expressions})]


class Project:
    def __init__(self, desktop, path=None):
        self.desktop, self.path = desktop, path
        self.saves = 0

    def GetName(self):
        return self.path.stem if self.path else "Unnamed"

    def GetPath(self):
        return str(self.path.parent)

    def SaveAs(self, path, overwrite):
        assert not overwrite and not self.path
        self.path = Path(path)
        self.path.touch(exist_ok=False)

    def Save(self):
        self.saves += 1

    def GetDefinitionManager(self):
        return self

    def AddMaterial(self, params):
        if labelled(params) == "PM_COPPER":
            assert float(arg(params, "conductivity")) == 44130128.1

    def InsertDesign(self, kind, name, solver, options):
        assert kind == "Maxwell 3D" and solver == "AC Magnetic"
        self.design = Design(self, name)

    def GetActiveDesign(self):
        return self.design

    def SetActiveDesign(self, name):
        assert name == self.design.name
        return self.design


class Desktop:
    def __init__(self, folder):
        self.root = folder
        self.existing = self.active = Project(self, folder / "unrelated.aedt")
        self.projects, self.solves, self.messages = [self.existing], [], []
        self.switch = self.stop = self.no_matrix = self.shift = self.bad_cut = False

    def GetVersion(self):
        return "2026.1.4"

    def GetProjectList(self):
        return [p.GetName() for p in self.projects]

    def NewProject(self):
        self.active = Project(self)
        self.projects.append(self.active)
        return self.active

    def GetActiveProject(self):
        return self.active

    def CloseProjectNoForce(self, name):
        assert name == self.active.GetName() and self.active is not self.existing
        self.projects.remove(self.active)
        self.active = self.existing

    def GetMessages(self, project, design, severity):
        return []

    def AddMessage(self, project, design, severity, text):
        self.messages.append(text)


class TestNative(unittest.TestCase):
    """Check both meshes against analytic SI rows before involving the runner."""
    def test_ironpython_call_sequences(self):
        native = runpy.run_path(str(Path(__file__).with_name("maxwell.py")))
        applied = [[1.,0.]] * 4 + [[-1.3,.2],[-1.6,.4],[-.7,-.2],[-.4,-.4]]
        for last in (8, 11):
            layers = [1,2,3,4] + list(range(last-3, last+1))
            for profile in ("base", "refined"):
                spec = dict(design="synthetic", profile=profile, passes=12, length_mm=.5,
                            layers=layers, labels=["L%02d" % i for i in layers],
                            centers_mm=[((last+1)/2.-i)*.197 for i in layers], currents=applied)
                desktop = Desktop(Path("."))
                d, faces = native["build_control"](desktop.NewProject(), spec, lambda msg: None)
                self.assertEqual(len(set(faces)), 16 if profile == "refined" else 0)
                d.ValidateDesign()
                d.Analyze("Setup1")
                data = native["read_control"](d, spec, lambda msg: None)
                self.assertEqual(data["flags"], [])
                self.assertAlmostEqual(data["R_mohm"][7][7], 8.2)
                self.assertAlmostEqual(data["L_uH"][4][4], 5.001)
                self.assertAlmostEqual(data["L_uH"][4][5], 5.)
                expected = [.5*(i+1)*abs(complex(*v))**2 for i, v in enumerate(applied)]
                self.assertAlmostEqual(data["total_mW"], sum(expected))
                for i, value in enumerate(expected):
                    self.assertAlmostEqual(data["foil_mW"][i], value)
                    self.assertAlmostEqual(data["regions"][i]["exposed_mW"], .4*value)
                    self.assertEqual(data["regions"][i]["flags"], [])
                    self.assertAlmostEqual(complex(*data["currents"][i]), complex(*applied[i]))
                self.assertFalse(d.expressions)
                self.assertFalse(d.GetObjectsInGroup("Non Model"))


class TestQueue(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for src in Path(__file__).resolve().parent.iterdir():
            if src.suffix in (".py", ".json"):
                shutil.copy2(src, self.root / src.name)
        self.run_queue = runpy.run_path(str(self.root / "engine.py"))["run"]
        self.desktop = Desktop(self.root)
        self.out = self.root / "runs" / "base"

    def launch(self):
        self.run_queue(self.desktop, profile="base", mode="solve")

    def status(self, name="status", profile="base"):
        with (self.root / "runs" / profile / (name+".csv")).open(encoding="utf-8-sig") as source:
            return list(csv.DictReader(source))

    def tearDown(self):
        self.assertEqual(self.desktop.existing.saves, 0)
        self.assertIn(self.desktop.existing, self.desktop.projects)

    def test_batch_and_resume(self):
        self.launch()
        d = self.desktop
        self.assertEqual(len(d.solves), 4, (self.status(), d.messages[-8:]))
        self.assertEqual(d.projects, [d.existing])
        for i, design in enumerate(d.solves):
            self.assertFalse(design.expressions)
            self.assertFalse(design.GetObjectsInGroup("Non Model"))
            currents = [design.sources[k] for k in design.matrix]
            self.assertLess(abs(sum(currents)), 1.e-9)
            if i >= 2:
                for j in (4, 5):
                    # Equal voltages across each independent parallel pair.
                    z1, z2 = (j+1)+1j*math.pi, (j+3)+1j*math.pi
                    self.assertLess(abs(z1*currents[j] - z2*currents[j+2]), 1.e-9)
        self.assertEqual([v["status"] for v in self.status()], ["READ"]*4)
        for name, size in (("losses",44),("currents",32),("regions",32),("raw_matrix",256),
                           ("matrices",36),("quality",4),("convergence",48)):
            self.assertEqual(len(self.status(name)), size)
        self.assertTrue(all(abs(float(v["exposed_pct"])-40.) < 1.e-8 for v in self.status("regions")))
        for row in self.status("losses"):
            expected = 100.*(float(row["Maxwell_mW"])/float(row["Elmer_mW"])-1.)
            self.assertAlmostEqual(float(row["Maxwell_vs_Elmer_pct"]), expected)
        with zipfile.ZipFile(self.out / "reports.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertFalse(any(n.lower().endswith(".aedt") for n in z.namelist()))
        self.launch()
        self.assertEqual(len(d.solves), 4, self.status())

    def test_preview_and_independent_refinement(self):
        self.run_queue(self.desktop, profile="base", mode="build")
        self.assertEqual(len(self.desktop.solves), 0)
        self.assertEqual(len(list((self.root/"runs"/"preview").rglob("*.aedt"))), 2)
        self.launch()
        base_snapshot = (self.out/"reports.zip").read_bytes()
        self.run_queue(self.desktop, profile="refined", mode="solve")
        self.assertEqual(len(self.desktop.solves), 8)
        self.assertEqual((self.out/"reports.zip").read_bytes(), base_snapshot)
        q = self.status("quality", "refined")
        self.assertTrue(all(x["seed_face_count"] == "16" for x in q))
        changes = self.status("mesh_changes", "refined")
        self.assertEqual(len(changes), 4*(11+9))
        self.assertTrue(all(abs(float(r["refined_vs_base_pct"])) < 1.e-9 for r in changes))

    def test_reread_only_generated_solved_project(self):
        with self.assertRaises(ValueError):
            self.run_queue(self.desktop, mode="read")
        self.launch()
        p = self.desktop.solves[0].project
        self.desktop.active = p
        self.desktop.projects.append(p)
        count = p.saves
        self.run_queue(self.desktop, mode="read")
        self.assertEqual(p.saves, count)
        self.assertEqual(len(self.desktop.solves), 4)
        self.assertEqual(len(list(p.path.parent.glob("read_*.json"))), 2)
        self.assertIs(self.desktop.active, p)

    def test_pause(self):
        self.desktop.stop = True
        self.launch()
        self.assertEqual(len(self.desktop.solves), 1)
        self.desktop.stop = False
        (self.root / "STOP.txt").unlink()
        self.launch()
        self.assertEqual(len(self.desktop.solves), 4, self.status())

    def test_no_matrix_no_free_solve(self):
        self.desktop.no_matrix = True
        self.launch()
        self.assertLessEqual(len(self.desktop.solves), 2)
        self.assertTrue(any(row["status"] in ("ERROR", "REVIEW") for row in self.status()))

    def test_one_bad_current_direction_blocks_free_solve(self):
        self.desktop.bad_cut = True
        self.launch()
        self.assertLessEqual(len(self.desktop.solves), 2)
        self.assertTrue(any(row["status"] == "REVIEW" for row in self.status()))

    def test_changed_matrix_triggers_one_corrective_solve(self):
        self.desktop.shift = True
        self.launch()
        solved = self.desktop.solves
        self.assertEqual(len(solved), 5, self.status())
        first, second = [d for d in solved if d.shifted]
        self.assertGreater(abs(first.sources["Source_L05"] - second.sources["Source_L05"]), .005)
        # Branches five and seven now have the same impedance.
        self.assertAlmostEqual(second.sources["Source_L05"], -1.)
        self.assertAlmostEqual(second.sources["Source_L07"], -1.)
        self.launch()
        self.assertEqual(len(solved), 5, self.status())

    def test_changed_active_project_never_saved_or_closed(self):
        self.desktop.switch = True
        self.launch()
        self.assertEqual(len(self.desktop.solves), 1)
        self.assertEqual(self.status()[0]["status"], "ERROR")
        self.assertIn(self.desktop.solves[0].project, self.desktop.projects)


if __name__ == "__main__":
    unittest.main()
