"""Replay the EDB contact calls and the Maxwell import without an AEDT install."""
import json
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import _pads as pads, build_kit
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

    def _contacts(self, spec, wrong_layer=None, wrong_terminal_layer=None):
        edb = Mock()
        edb.Utility.Value = float
        edb.Geometry.PointData.side_effect = lambda x, y: (x, y)
        cell = edb.Cell
        pad = cell.Primitive.PadstackInstance
        def create(layout, net, name, definition, point, angle, top, bottom, *args):
            obj = edb_object(name)
            obj.GetLayerRange.return_value = True, top, edb_object("WRONG") if name == wrong_layer else bottom
            return obj
        pad.Create.side_effect = create
        self.drill, self.contact = Mock(), Mock()
        edb.Definition.PadstackDefData.Create.side_effect = [self.drill, self.contact]
        self.limits = edb.Definition.PadstackHoleRange
        edb.Definition.PadstackDef.Create.side_effect = lambda db, name: edb_object(name)
        edb.Definition.ComponentDef.Create.return_value = edb_object("PM_TerminalLands")
        edb.Definition.ComponentDefPin.Create.side_effect = lambda cmp, name: edb_object(name)
        self.component = cell.Hierarchy.Component.Create.return_value = edb_object("PM_Lands")
        group = cell.Hierarchy.PinGroup
        group.Create.side_effect = lambda layout, name, pins: edb_object(name)
        terminal = cell.Terminal.PinGroupTerminal
        self.port_terms = {}

        def create_terminal(layout, net, name, g, ref):
            self.port_terms[name] = edb_object(name)
            return self.port_terms[name]

        def create_direct(layout, net, name, pin, layer, ref):
            term = self.port_terms[name] = edb_object(name)
            reported = edb_object("L01") if name == wrong_terminal_layer else layer
            term.GetParameters.return_value = True, pin, reported
            return term

        terminal.Create.side_effect = create_terminal
        self.direct = cell.Terminal.PadstackInstanceTerminal.Create
        self.direct.side_effect = create_direct
        layers = [edb_object(name) for _, name, _, mat in self.runtime["_pp_stackup"](spec)
                  if mat == "PM_Pad_Cu"]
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

    def test_packaged_caps_are_full_diameter_hole_free_pins(self):
        with TemporaryDirectory() as folder, patch.object(pads, "HERE", folder):
            with ZipFile(build_kit.ARCHIVE) as archive:
                archive.extractall(folder)
            self.runtime = pads._runtime()
            spec = pads.layout_spec(self.runtime, "C2")
            _, original, _, _ = self._contacts(self.baseline)
            bindings, actual, groups, terminals = self._contacts(spec)
        self.assertEqual(list(map(tuple, bindings)), [("S1", "PM_W02")])
        self.assertEqual(len(actual), 38)
        for name in original:
            if name.startswith("V"):
                self.assertEqual(actual[name], original[name])
        layer = "PM_S1_Caps"
        self.assertEqual(self.component.SetPlacementLayer.call_args.args[0].GetName(), layer)
        self.drill.SetHoleRange.assert_called_once_with(self.limits.UpperPadToLowerPad)
        self.assertEqual([c.args[0] for c in self.drill.SetPadParameters.call_args_list],
                         ["L%02d" % i for i in range(1, 12)])
        self.contact.SetHoleParameters.assert_not_called()
        self.contact.SetPadParameters.assert_called_once()
        args = self.contact.SetPadParameters.call_args.args
        self.assertEqual(args[0], layer)
        self.assertAlmostEqual(args[3][0], .001955, places=12)
        for side, x in (("IN", 2.581950), ("OUT", -2.581950)):
            name = "PM_W02_" + side + "_01"
            self.assertEqual(groups["PM_W02_" + side.lower()], [name])
            net, pad, pt, top, bottom = actual[name]
            self.assertEqual((net, pad, top, bottom), ("S1", "PM_TopContact", layer, layer))
            self.assertAlmostEqual(pt[0], x * .001, places=12)
            self.assertAlmostEqual(pt[1], .010745890, places=12)
        self.assertEqual(terminals, [("S1", "PM_W02", "PM_W02_in", False),
                                     ("S1", "PM_W02_Ref", "PM_W02_out", True)])

    def test_packaged_c2r_swaps_roles_at_fixed_c2_pins(self):
        spec = pads.layout_spec(self.runtime, "C2")
        _, instances, groups, _ = self._contacts(spec)
        with TemporaryDirectory() as folder, ZipFile(build_kit.ARCHIVE) as archive:
            script = archive.extract("10_build_C2R_swap.py", folder)
            self.runtime = runpy.run_path(script)
        swap = self.runtime["C2_MODEL"]
        self.assertEqual(swap, json.loads(json.dumps(spec)))
        bindings, actual, contacts, terminals = self._contacts(swap)
        self.assertEqual(list(map(tuple, bindings)), [("S1", "PM_W02")])
        self.assertEqual(actual, instances)
        self.assertEqual(contacts, groups)
        self.assertEqual(terminals, [("S1", "PM_W02_Ref", "PM_W02_in", True),
                                     ("S1", "PM_W02", "PM_W02_out", False)])
        source, ref = self.port_terms["PM_W02"], self.port_terms["PM_W02_Ref"]
        source.SetReferenceTerminal.assert_called_once_with(ref)
        source.SetImpedance.assert_called_once_with(50.)
        ref.SetReferenceTerminal.assert_not_called()
        self.contact.SetHoleParameters.assert_not_called()

    def test_packaged_c2p_uses_direct_terminals_on_the_original_caps(self):
        spec = pads.layout_spec(self.runtime, "C2")
        _, original, _, _ = self._contacts(spec)
        with TemporaryDirectory() as folder, ZipFile(build_kit.ARCHIVE) as archive:
            self.runtime = runpy.run_path(archive.extract("11_build_C2P_pins.py", folder))
        model = self.runtime["C2_MODEL"]
        self.assertEqual(model, json.loads(json.dumps(spec)))
        bindings, actual, groups, grouped_terms = self._contacts(model)
        self.assertEqual(list(map(tuple, bindings)), [("S1", "PM_W02")])
        self.assertEqual(actual, original)
        self.assertEqual((groups, grouped_terms), ({}, []))
        direct = [(net, name, pin.GetName(), layer.GetName(), ref)
                  for _, net, name, pin, layer, ref in (c.args for c in self.direct.call_args_list)]
        self.assertEqual(direct, [
            ("S1", "PM_W02", "PM_W02_IN_01", "PM_S1_Caps", False),
            ("S1", "PM_W02_Ref", "PM_W02_OUT_01", "PM_S1_Caps", True)])
        source, ref = self.port_terms["PM_W02"], self.port_terms["PM_W02_Ref"]
        source.SetReferenceTerminal.assert_called_once_with(ref)
        ref.SetReferenceTerminal.assert_not_called()
        for term in (source, ref):
            term.SetIsCircuitPort.assert_called_once_with(True)
        for name in ("PM_W02", "PM_W02_Ref"):
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "layer readback failed"):
                self._contacts(model, wrong_terminal_layer=name)

    def test_c2_wrong_range_or_extra_pin_fails(self):
        spec = pads.layout_spec(self.runtime, "C2")
        old = list(self.runtime["_pp_stackup"](self.baseline))
        with self.assertRaisesRegex(ValueError, "matching _layout.inc"):
            pads.layout_spec(dict(self.runtime, _pp_stackup=lambda s: old), "C2")
        for name in ("V001_01", "V007_02", "PM_W02_IN_01", "PM_W02_OUT_01"):
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, name):
                self._contacts(spec, wrong_layer=name)
        with self.assertRaisesRegex(ValueError, "one centered pin"):
            self._contacts(dict(spec, port_pins={"S1": (1, 2)}))

    def test_c2_layer_elevations_and_fill(self):
        spec = pads.layout_spec(self.runtime, "C2")
        edb, layout = Mock(), Mock()
        edb.Utility.Value = float
        layers = {}

        def create(name, kind, thickness, bottom, material):
            layer = layers[name] = edb_object(name)
            layer.GetType.return_value.GetProperty.return_value = None
            layer.GetMaterial.return_value = material
            layer.GetLowerElevation.return_value = bottom
            layer.GetUpperElevation.return_value = bottom + thickness
            return layer

        edb.Cell.StackupLayer.side_effect = create
        edb.Cell.Layer.side_effect = lambda name, kind: create(name, kind, 0., 0., "")
        edb.Cell.Layer.FindByName.side_effect = lambda collection, name: layers[name]
        reflection = SimpleNamespace(BindingFlags=SimpleNamespace(Instance=1, NonPublic=2))
        with patch.dict(sys.modules, {"System.Reflection": reflection}):
            signals = self.runtime["_pp_edb_layers"](edb, layout, spec)
            self.assertEqual([s.GetName() for s in signals], ["PM_S1_Caps"] +
                             ["L%02d" % n for n in range(1, 12)])
            cap = signals[0]
            cap.SetFillMaterial.assert_called_once_with("PM_Pad_Vacuum")
            self.assertEqual(cap.GetMaterial(), "PM_Pad_Cu")
            self.assertAlmostEqual(cap.GetLowerElevation(), .00204, places=12)
            self.assertAlmostEqual(cap.GetUpperElevation(), .00214, places=12)
            for layer in (signals[1], layers["PM_Laminate"]):
                self.assertAlmostEqual(cap.GetLowerElevation(), layer.GetUpperElevation(), places=12)
            def misplaced(collection, name):
                if name == "PM_S1_Caps":
                    layers[name].GetUpperElevation.return_value = .00204
                return layers[name]
            edb.Cell.Layer.FindByName.side_effect = misplaced
            with self.assertRaisesRegex(RuntimeError, "PM_S1_Caps"):
                self.runtime["_pp_edb_layers"](edb, layout, spec)
        editor = Mock()
        editor.GetModelBoundingBox.return_value = [-14, -14, 0, 14, 14, 2.04]
        with self.assertRaisesRegex(ValueError, "layout z bounds"):
            pads._check_position(editor, Mock(), top=2.14)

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
            pads.layout_spec(self.runtime, "C9")

    def test_secondary_only_proxy_and_readback(self):
        for case in ("C4", "C1", "C2"):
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
