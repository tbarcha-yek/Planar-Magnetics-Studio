"""Offline geometry and schematic replay for 13/14. No need for AEDT."""
from ast import literal_eval
from collections import defaultdict
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parent)] + sys.path):
    ring = runpy.run_path(str(Path(__file__).with_name('rings_build.py')))
    from rings_lib.circuit import plan, check_schematic_netlist, _foil_cards


def keyed(data):
    return {k[:-2]: data[i+1] for i, k in enumerate(data)
            if isinstance(k, str) and k.endswith(':=')}


# Adapted from Studio test_foil_schematic.py. Derive the circuit graph
# from the editor calls, including the actual phase delay of each source.
class SchematicRecorder:
    """Ideal pin offsets in 100 mil ticks, with independent node IDs per page."""
    def __init__(self):
        self.parts, self.grounds, self.edges, self.labels = {}, {}, [], []
        self.pages = ["Page1"]
        self.export_path = None
        self.export_filter = lambda s: s

    def SetActiveEditor(self, name):
        assert name == "SchematicEditor"
        return self

    def CreatePage(self, page):
        assert page not in self.pages
        self.pages.append(page)

    def ZoomToFit(self):
        pass

    def CreateText(self, props, attr):
        self.labels.append((keyed(attr)["Page"], keyed(props)["Text"]))

    def _point(self, p, x, y):
        assert 1 <= p <= len(self.pages)
        assert abs(x/.00254 - round(x/.00254)) < 1e-6
        assert abs(y/.00254 - round(y/.00254)) < 1e-6
        return (p, round(x/.00254), round(y/.00254))

    def CreateGround(self, data, attr):
        info = keyed(attr)
        p, x, y = self._point(info["Page"], info["X"], info["Y"])
        assert p not in self.grounds
        self.grounds[p] = (p, x, y+1)

    def CreateWire(self, props, attr):
        points = keyed(props)["Points"]
        p = keyed(attr)["Page"]
        a,b = [self._point(p, *literal_eval(v)) for v in points]
        assert a != b and ((a[1] == b[1]) != (a[2] == b[2]))
        assert (a,b) not in self.edges and (b,a) not in self.edges
        self.edges.append((a,b))

    def CreateComponent(self, props, attr):
        info = keyed(attr)
        ref = "CompInst@part;%s;1" % keyed(props)["Id"]
        assert ref not in self.parts
        self.parts[ref] = dict(pos=self._point(info["Page"], info["X"], info["Y"]),
                                kind=keyed(props)["Name"], angle=info["Angle"])
        return ref

    def GetComponentPins(self, ref):
        return ["1", "2"]

    def GetComponentPinLocation(self, ref, pin, x_axis):
        p, x, y = self.parts[ref]["pos"]
        return (x + (2 if pin == "1" else -2) if x_axis else y) * .00254

    def GetProperties(self, tab, ref):
        return ["Name", "Ia", "IFreq", "Phase"]

    def ChangeProperty(self, data):
        tab, servers, changed = data[1]
        prop = changed[1]
        assert tab == "NAME:PassedParameterTab" and servers[0] == "NAME:PropServers"
        self.parts[servers[1]][prop[0][5:]] = keyed(prop)["Value"]

    def ExportNetlist(self, options, path):
        assert options == ""
        self.export_path = path
        graph = defaultdict(set)
        for a,b in self.edges:
            graph[a].add(b)
            graph[b].add(a)
        names = {}
        for node in graph:
            if node in names:
                continue
            component = set()
            pending = {node}
            while pending:
                v = pending.pop()
                component.add(v)
                pending.update(graph[v]-component)
            key = "0" if any(g in component for g in self.grounds.values()) else "n_" + str(len(names))
            names.update(dict.fromkeys(component, key))
        cards = []
        terminals = set(self.grounds.values())
        for part in self.parts.values():
            page, x, y = part["pos"]
            a, b = (page, x-2, y), (page, x+2, y)
            terminals.update([a,b])
            left, right = names[a], names[b]
            if part["kind"] == r"Maxwell Circuit Elements\Dedicated Elements:Winding":
                assert part["angle"] == 0
                cards.append("L%s %s %s 1 Winding" % (part["Name"], left, right))
            else:
                assert part["kind"] == r"Maxwell Circuit Elements\Sources:ISin"
                assert part["angle"] in (-90, 270)
                cards.append("I%d %s %s SIN (0 %s %s 0 0 %s)" %
                             (640+page, right, left, part["Ia"][:-1], part["IFreq"], part["Phase"]))
        assert all(node in terminals or len(neighbors) > 1 for node, neighbors in graph.items())
        text = "* Design: Foil_Circuit\n" + "\n".join(reversed(cards)) + "\n.end\n"
        Path(path).write_text(self.export_filter(text), encoding="ascii")


class Geometry:
    """Track boolean operations, keep copies of primitive dimensions."""
    def __init__(self):
        self.objects = {}
        self.solids = set()
        self.sheets = set()

    def SetModelUnits(self, args):
        assert keyed(args)["Units"] == "mm"

    def CreateCylinder(self, data, attrs):
        name = keyed(attrs)["Name"]
        assert name not in self.objects
        self.objects[name] = data
        self.solids.add(name)

    CreateRegion = CreatePolyline = CreateBox = CreateCylinder

    def CreateRectangle(self, data, attrs):
        name = keyed(attrs)["Name"]
        self.objects[name] = data
        self.sheets.add(name)

    def SweepAlongVector(self, selection, vector):
        assert keyed(selection)["Selections"] in self.solids

    def Unite(self, selections, settings):
        parts = keyed(selections)["Selections"].split(",")
        assert parts[0] in self.solids
        for name in parts[1:]:
            self.solids.remove(name)

    def Subtract(self, selections, settings):
        assert keyed(selections)["Blank Parts"] in self.solids
        for name in keyed(selections)["Tool Parts"].split(","):
            assert name in self.solids
            if not keyed(settings)["KeepOriginals"]:
                self.solids.remove(name)

    def GetObjectsInGroup(self, group):
        return {"Sheets": self.sheets, "Solids": self.solids}[group]

    def FitAll(self):
        pass


class RingBuild(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.desktop = MagicMock()
        self.desktop.GetVersion.return_value = "2026.1"
        self.project = MagicMock()
        self.design = MagicMock()
        self.editor = Geometry()
        self.diagram = SchematicRecorder()
        self.project.SetActiveDesign.side_effect = {
            "Field": self.design, "Foil_Circuit": self.diagram}.__getitem__
        self.design.SetActiveEditor.return_value = self.editor
        self.boundary, self.setup, self.mesh = MagicMock(), MagicMock(), MagicMock()
        self.design.GetModule.side_effect = {
            "BoundarySetup": self.boundary, "AnalysisSetup": self.setup,
            "MeshSetup": self.mesh}.__getitem__
        self.boundary.GetExcitations.side_effect = lambda: [
            item for call in self.boundary.AssignWindingGroup.call_args_list
            for item in [call.args[0][0][5:], "Winding Group"]]

    def build(self, experiment, drive, mesh="standard", fixed=False):
        spec = dict(experiment=experiment, drive=drive, mesh=mesh, fixed=fixed)
        design = ring["build"](self.desktop, self.project, "Field", spec,
                               str(self.folder), lambda message: None)
        self.assertIs(design, self.design)
        self.project.SetActiveDesign.assert_called_with("Field")
        self.design.Analyze.assert_not_called()
        self.design.AnalyzeAll.assert_not_called()
        self.project.AnalyzeAll.assert_not_called()
        self.boundary.EditExternalCircuit.assert_called_once_with(
            self.diagram.export_path, ["I642", "I641"], [1, 1], [], [])
        self.assertEqual(self.boundary.AssignCoilTerminal.call_count, 11)
        self.assertEqual(self.boundary.AddWindingTerminals.call_count, 11)
        self.assertEqual(self.boundary.AssignWindingGroup.call_count, 11)
        for index, call in enumerate(self.boundary.AssignWindingGroup.call_args_list):
            props = keyed(call.args[0])
            self.assertEqual((props["Type"], props["IsSolid"], props["ParallelBranchesNum"]),
                             ("External", True, "1"))
            section = keyed(self.editor.objects["Section_L%02d" % (index+1)])
            self.assertEqual(section["YStart"], "4.475000000mm")
            self.assertAlmostEqual(float(section["ZStart"][:-2]), (10-index)*.197)
        for item in self.boundary.SetEddyEffect.call_args.args[0][1][1:]:
            props = keyed(item)
            self.assertFalse(props["Displacement Current"])
            self.assertEqual(props["Eddy Effect"], props["Object Name"].startswith("Foil_L"))
        self.assertEqual(keyed(self.editor.objects["Region"])["+ZPadding"], "121.020000000mm")
        self.assertEqual(self.setup.InsertSetup.call_args.args[0], "AC Magnetic")
        params = keyed(self.setup.InsertSetup.call_args.args[1])
        self.assertEqual(params["PercentRefinement"], 15)
        self.assertEqual(params["LossAdaptiveCtrl"], "0")
        self.assertEqual(params["MaximumPasses"], 8 if mesh == "standard" else 12)
        self.assertEqual(params["MinimumPasses"], 4 if mesh == "standard" else 6)
        self.assertEqual(params["PercentError"], .5 if mesh == "standard" else .2)
        self.assertEqual(keyed(self.mesh.AssignLengthOp.call_args.args[0])["Objects"], ring["FOILS"])
        _, sources = _foil_cards(Path(self.diagram.export_path).read_text())
        return [(s[2], s[4]) for s in reversed(sources)]

    def test_closed_S(self):
        self.assertEqual(self.build(13, "S"), [(0., 0.), (1., 0.)])
        self.assertNotIn("PCB", self.editor.solids)
        for half in ("TOP", "BOT"):
            self.assertEqual(keyed(self.editor.objects["WALL_"+half])["Radius"], "11.600000000mm")
            self.assertEqual(keyed(self.editor.objects["WALL_"+half+"_Hole"])["Radius"], "10.100000000mm")

    def test_closed_P(self):
        self.assertEqual(self.build(13, "P", "fine"), [(1., 0.), (0., 0.)])

    def test_er_opposing(self):
        self.assertEqual(self.build(14, "OPP"), [(1., 0.), (2.5, -180.)])
        self.assertIn("PCB", self.editor.solids)
        for half in ("TOP", "BOT"):
            for side, x in [("L", "-10.100000000mm"), ("R", "10.100000000mm")]:
                leg = self.editor.objects["LEG_%s_%s" % (half, side)]
                self.assertEqual(keyed(leg[5][9])["X"], x)
                self.assertEqual(keyed(leg[6][6])["SegmentType"], "Arc")

    def test_er_quadrature(self):
        self.assertEqual(self.build(14, "Q", "fine"), [(1., 0.), (2.5, -90.)])

    def test_reversed_phase_stops_attachment(self):
        self.diagram.export_filter = lambda text: text.replace("-90deg", "90deg")
        with self.assertRaisesRegex(ValueError, "phase delay"):
            self.build(13, "Q")
        self.boundary.EditExternalCircuit.assert_not_called()
        self.project.SetActiveDesign.assert_called_with("Field")

    def test_reference_rejects_corrupt_netlist(self):
        text = plan("Q")[1]
        for left, right in [("500000", "400000"), ("2.5", "2.6"), ("net_1 net_2", "net_2 net_1"),
                            ("LSource_L01", "LSource_L11"), ("-90", "0")]:
            with self.assertRaises(ValueError):
                check_schematic_netlist(text, text.replace(left, right))
        self.assertEqual(check_schematic_netlist(text, text.replace("-90", "270")), ["I1", "I2"])

    def test_unsupported_modes_rejected_before_design_creation(self):
        with self.assertRaises(ValueError):
            self.build(13, "Q", fixed=True)
        with self.assertRaises(ValueError):
            self.build(15, "S")
        self.project.InsertDesign.assert_not_called()


if __name__ == "__main__":
    unittest.main()
