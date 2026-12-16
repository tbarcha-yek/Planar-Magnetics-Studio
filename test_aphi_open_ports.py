"""Replay the EDB contact calls and the Maxwell import without an AEDT install."""
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from maxwell_tests.aphi_2026 import _pads as pads
from test_aphi_pads import Port


class Members(list):
    Add = list.append


def edb_object(name):
    result = Mock()
    result.IsNull.return_value = False
    result.GetName.return_value = name
    return result


class OpenPorts(TestCase):
    def setUp(self):
        self.runtime = pads._runtime()
        self.baseline = pads.layout_spec(self.runtime)

    def _contacts(self, spec):
        edb = Mock()
        edb.Utility.Value = float
        edb.Geometry.PointData.side_effect = lambda x, y: (x, y)
        cell = edb.Cell
        pad = cell.Primitive.PadstackInstance
        pad.Create.side_effect = lambda layout, net, name, *rest: edb_object(name)
        edb.Definition.PadstackDef.Create.side_effect = lambda db, name: edb_object(name)
        edb.Definition.ComponentDef.Create.return_value = edb_object("PM_TerminalLands")
        edb.Definition.ComponentDefPin.Create.side_effect = lambda cmp, name: edb_object(name)
        cell.Hierarchy.Component.Create.return_value = edb_object("PM_Lands")
        group = cell.Hierarchy.PinGroup
        group.Create.side_effect = lambda layout, name, pins: edb_object(name)
        terminal = cell.Terminal.PinGroupTerminal
        terminal.Create.side_effect = lambda layout, net, name, g, ref: edb_object(name)
        layers = [edb_object("L%02d" % i) for i in range(1, 12)]
        modules = {"System": SimpleNamespace(Array={float: list}),
                   "System.Collections.Generic": SimpleNamespace(List={pad: Members})}
        with patch.dict(sys.modules, modules):
            bindings = self.runtime["_pp_edb_contacts"](
                edb, None, None, spec, layers, {"P1": "P1", "S1": "S1"})
        instances = {name: (net, defn.GetName(), xy, top.GetName(), bottom.GetName())
                     for _, net, name, defn, xy, _, top, bottom, _, _ in
                     (c.args for c in pad.Create.call_args_list)}
        groups = {c.args[1]: [p.GetName() for p in c.args[2]] for c in group.Create.call_args_list}
        terminals = [(net, name, g.GetName(), ref)
                     for _, net, name, g, ref in (c.args for c in terminal.Create.call_args_list)]
        return bindings, instances, groups, terminals

    def test_only_excitation_patches_are_removed(self):
        raw, instances, groups, terminals = self._contacts(self.baseline)
        self.assertEqual(raw, self.baseline["windings"])
        self.assertEqual((len(instances), len(groups), len(terminals)), (52, 4, 4))
        barrels = {k: v for k, v in instances.items() if k.startswith("V")}
        self.assertEqual(sum(v[0] == "P1" for v in barrels.values()), 24)
        self.assertEqual(len(barrels), 36)
        for case, count in (("C4", 4), ("C1", 1)):
            with self.subTest(case=case):
                spec = pads.layout_spec(self.runtime, case)
                bindings, actual, groups, terminals = self._contacts(spec)
                self.assertEqual({k: v for k, v in spec.items() if k != "port_pins"}, self.baseline)
                self.assertEqual(list(map(tuple, bindings)), [("S1", "PM_W02")])
                expected = dict(barrels)
                for side in ("in", "out"):
                    keys = ["PM_W02_%s_%02d" % (side.upper(), i + 1) for i in range(count)]
                    self.assertEqual(groups["PM_W02_" + side], keys)
                    expected.update((k, instances[k]) for k in keys)
                self.assertEqual(len(groups), 2)
                self.assertEqual(actual, expected)
                self.assertEqual(terminals, [("S1", "PM_W02", "PM_W02_in", False),
                                             ("S1", "PM_W02_Ref", "PM_W02_out", True)])
        self.assertEqual(self.baseline, pads.layout_spec(self.runtime))

    def test_invalid_selection(self):
        for pins in ({}, {"unknown": (1,)}, {"S1": ()}, {"S1": (1, 1)}, {"S1": (5,)}):
            with self.subTest(pins=pins), self.assertRaises(ValueError):
                self._contacts(dict(self.baseline, port_pins=pins))
        with self.assertRaisesRegex(ValueError, "Unknown PCB pad case"):
            pads.layout_spec(self.runtime, "C2")

    def test_secondary_only_proxy_and_readback(self):
        for case in ("C4", "C1"):
            design, desktop = Mock(), Mock()
            editor = design.SetActiveEditor.return_value
            editor.GetModelUnits.return_value = "mm"
            editor.GetActiveCoordinateSystem.return_value = "Global"
            editor.GetModelBoundingBox.return_value = pads.UNIT_BOX
            editor.GetFaceIDs.return_value = [1, 2, 3, 4, 5, 6]
            design.GetModule.return_value.GetAssignment.return_value = editor.GetFaceIDs.return_value
            secondary = Port({"Definition Port Name": "PM_W02", "Excitation Type": "Voltage",
                              "Negative Terminal": "Floating", "Phase": "45deg"})
            ports = {"board_PM_W02": secondary}
            tree = design.GetChildObject.return_value
            tree.GetChildNames.side_effect = ports.keys
            tree.GetChildObject.side_effect = ports.__getitem__
            self.runtime["build_pad_layout"] = Mock(return_value=("board.aedb", [("S1", "PM_W02")]))
            self.runtime["_pad_insert_component"] = Mock()
            with patch.object(pads, "_runtime", return_value=self.runtime):
                result = pads.build(Mock(), design, "work", Mock(), desktop, case=case)
            self.assertEqual(result, {"ports": {"S1": "board_PM_W02"}, "grounds": {}})
            self.assertEqual(secondary, {"Definition Port Name": "PM_W02", "Excitation Type": "Current",
                                        "Negative Terminal": "Ideal Ground", "Phase": "0deg", "Current": "1A"})
            for extra in (Port({"Definition Port Name": "PM_W01"}), Port({"Current": "0A"})):
                with patch.dict(ports, {"primary": extra}), self.assertRaises((RuntimeError, ValueError)):
                    pads.check_ports(design, Mock(), self.runtime, case)
            with patch.dict(secondary, {"Current": "0A"}), self.assertRaises(ValueError):
                pads.check_ports(design, Mock(), self.runtime, case)
            design.Analyze.assert_not_called()
