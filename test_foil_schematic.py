"""Reconstruct the SPH from recorded Maxwell editor *geometry*, not the model."""
from ast import literal_eval
from collections import defaultdict
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

from planar_magnetics_foil_circuit import circuit_attach_script, circuit_netlist
from test_foil_circuit import fixture
from test_q3d_layers import keyed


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
                assert part["Phase"] == "0deg"
                cards.append("I%d %s %s SIN (0 %s %s 0 0 0)" %
                             (640+page, right, left, part["Ia"][:-1], part["IFreq"]))
        assert all(node in terminals or len(neighbors) > 1 for node, neighbors in graph.items())
        text = "* Design: Foil_Circuit\n" + "\n".join(reversed(cards)) + "\n.end\n"
        Path(path).write_text(self.export_filter(text), encoding="ascii")


def instrument(desktop, design):
    project = desktop.NewProject.return_value
    field = MagicMock()
    schematic = SchematicRecorder()
    project.SetActiveDesign.side_effect = {design:field, "Foil_Circuit":schematic}.__getitem__
    desktop.field_design = field
    desktop.schematic = schematic
    return project, field, schematic


class SchematicTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Maxwell Circuit ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.ref = self.folder / "foil_circuit.sph"
        self.desktop = MagicMock()
        self.project, self.field, self.editor = instrument(self.desktop, "Foils_test")

    def build(self, case):
        script = circuit_attach_script(dict(case, design="Foils_test"))
        env = dict(oDesktop=self.desktop, oProject=self.project, oDesign=self.field,
                   project_path=str(self.folder/"Foils_test.aedt"))
        exec(script, env)

    def test_multiside_nonsymmetric_stack_graph(self):
        case = dict(drive="aux", peak_A=0.32, frequency_hz=435000, foils=[])
        for side, turns in [("input", [[1,7], [3,11]]), ("s1", [[2]]),
                            ("aux", [[8,12,13]]), ("sense", [[4], [5]])]:
            for turn, layers in enumerate(turns,1):
                for n in layers:
                    case["foils"].append(dict(layer=n, port="Source_L%02d" % n, turn=turn, winding=side))
        self.ref.write_text(circuit_netlist(case))
        self.build(case)
        self.assertEqual(self.editor.pages, ["Page1","Page2","Page3","Page4"])
        self.assertEqual(len(self.editor.parts), 14)
        self.assertEqual(len(self.editor.grounds), 4)
        self.assertNotIn("Source_L06", Path(self.editor.export_path).read_text())
        self.field.GetModule.return_value.EditExternalCircuit.assert_called_once_with(
            self.editor.export_path, ["I644","I643","I642","I641"], [1,1,1,1], [], [])

    def test_no_silent_fallback_to_reference(self):
        case = fixture()
        self.ref.write_text(circuit_netlist(case))
        self.editor.export_filter = lambda text: text.replace("LSource_L01", "LSource_L88")
        with self.assertRaisesRegex(ValueError, "winding"):
            self.build(case)
        self.field.GetModule.return_value.EditExternalCircuit.assert_not_called()
        self.assertIn("LSource_L88", (self.folder/"foil_build.log").read_text())
        self.project.Save.assert_not_called()

    def test_mismatch_stops_before_drawing(self):
        case = fixture()
        self.ref.write_text(circuit_netlist(dict(case,drive="P1")))
        with self.assertRaisesRegex(ValueError, "Circuit mismatch"):
            self.build(case)
        self.project.InsertDesign.assert_not_called()
        self.field.GetModule.return_value.EditExternalCircuit.assert_not_called()
