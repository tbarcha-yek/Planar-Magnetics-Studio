"""Case C invariants. No AEDT installation required."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from maxwell_tests.aphi_2026 import _pads as pads, _r2_geometry as native


class Port(dict):
    GetPropNames = dict.keys
    GetPropValue = dict.__getitem__
    SetPropValue = dict.__setitem__


class PadTests(TestCase):
    def setUp(self):
        self.runtime = pads._runtime()
        self.spec = pads.layout_spec(self.runtime)

    def test_standalone_kit_matches_repo(self):
        source = (Path(pads.HERE).parent / "pm_fwx_01_pad_ports.py").read_bytes()
        with TemporaryDirectory() as temp, patch.object(pads, "HERE", temp):
            (Path(temp) / "_layout.inc").write_bytes(source.split(b"def _pad_clone(")[0])
            runtime = pads._runtime()
            self.assertNotIn("_pad_clone", runtime)
            for key in ("build_pad_layout", "_pad_insert_component", "_pad_proxy_names",
                        "_pad_set_drives", "_pad_read_si"):
                self.assertTrue(callable(runtime[key]))
            self.assertEqual(pads.layout_spec(runtime), self.spec)

    def test_r2_foils_and_barrels_with_artwork_lands(self):
        self.assertEqual(self.spec["land_diameter_mm"], .85)
        self.assertAlmostEqual(self.spec["contact_diameter_mm"], .14)
        self.assertAlmostEqual(self.spec["contact_offset_mm"], .3375)
        self.assertEqual(self.spec["drill_mm"], .5)
        self.assertAlmostEqual(self.spec["plating_percent"], 14.)
        self.assertEqual(len(native._SITES), len(self.spec["sites"]))
        for (key, coords), site in zip(native._SITES, self.spec["sites"]):
            self.assertEqual(key, site["winding"])
            for xy, pair in zip(coords, site["barrels"]):
                for ref, actual in zip(xy, pair):
                    self.assertAlmostEqual(float(ref[:-2]), actual, delta=5.01e-7)
            if site["kind"] != "link":
                self.assertTrue(all((x > 0) == (site["kind"] == "in")
                                    for x, y in site["barrels"]))
        # All arcs and endpoints of both fixtures should coincide.
        for foil in self.spec["foils"]:
            layer = int(foil["layer"][1:])
            tag = "S1_t%d" % (1 + (layer // 2) % 2) if layer % 2 else "P1_t%d" % (layer // 2)
            self.assertEqual(tag[:2], foil["winding"])
            kinds, xy = native._CONTOURS[tag]
            path = foil["contour"]
            self.assertEqual(kinds, "".join(seg[0][0].upper() for seg in path))
            points = [path[0][1]] + [p for seg in path for p in seg[2:]]
            self.assertEqual(len(points), len(xy))
            for ref, actual in zip(xy, points):
                for a, b in zip(ref, actual):
                    self.assertAlmostEqual(float(a), b, places=8)
        self.assertEqual(pads.layout_spec(self.runtime), self.spec)

    def test_edb_stack_has_one_continuous_laminate(self):
        layout = self.runtime["PAD_MODEL"]["layout"]
        self.assertEqual(len(layout["layers"]), 21)
        strata = list(self.runtime["_pp_stackup"](self.spec))
        dielectric = [(item, name, mat) for item, name, signal, mat in strata if not signal]
        self.assertEqual(len(dielectric), 1)
        sheet, name, mat = dielectric[0]
        self.assertEqual((name, mat), ("PM_Laminate", "PM_Pad_Diel"))
        self.assertAlmostEqual(sheet["z_mm"], 0.)
        self.assertAlmostEqual(sheet["thickness_mm"], 2.04)
        self.assertEqual(self.spec["cutouts"], layout["cutouts"])
        self.assertEqual(self.spec["outline"], layout["outline"])
        copper = [item for item, name, signal, mat in strata if signal and mat == "PM_Pad_Cu"]
        self.assertEqual(copper, layout["layers"][::2])
        for upper, lower in zip(copper, copper[1:]):
            self.assertAlmostEqual(upper["z_mm"] - lower["z_mm"] - lower["thickness_mm"], .127)

    def test_invalid_lands_barrels_and_contacts_fail_before_import(self):
        layout = self.runtime["PAD_MODEL"]["layout"]
        for override in (self.runtime["LEGACY_BARREL_CONTACTS"], {"land_diameter_mm": .49},
                         {"contact_offset_mm": .25}, {"contact_diameter_mm": .20},
                         {"drill_mm": .51}, {"plating_percent": 0}):
            with self.subTest(override=override), patch.dict(layout, override):
                with self.assertRaisesRegex(ValueError, "annular"):
                    pads.layout_spec(self.runtime)

    def test_edb_through_pad_calls_in_metres(self):
        # Replay the captured helper up to the first padstack instance.
        edb = Mock()
        edb.Utility.Value = float
        through, contact = Mock(), Mock()
        edb.Definition.PadstackDefData.Create.side_effect = [through, contact]
        edb.Definition.PadstackDef.Create.return_value.IsNull.return_value = False
        edb.Definition.ComponentDef.Create.return_value.IsNull.return_value = False
        edb.Cell.Primitive.PadstackInstance.Create.side_effect = StopIteration
        signals = []
        for layer in self.spec["layers"]:
            if layer["signal"]:
                signal = Mock()
                signal.GetName.return_value = layer["name"]
                signals.append(signal)
        modules = {"System": SimpleNamespace(Array={float: list}),
                   "System.Collections.Generic": SimpleNamespace(List=list)}
        with patch.dict(sys.modules, modules), self.assertRaises(StopIteration):
            self.runtime["_pp_edb_contacts"](edb, None, None, self.spec, signals, dict(pads.PORTS))
        self.assertAlmostEqual(through.SetHoleParameters.call_args.args[1][0], .00050)
        self.assertAlmostEqual(through.SetHolePlatingPercentage.call_args.args[0], 14.)
        through.SetHoleRange.assert_called_once_with(edb.Definition.PadstackHoleRange.Through)
        for data, expected, diameter in ((through, signals, .00085), (contact, signals[:1], .00014)):
            calls = data.SetPadParameters.call_args_list
            self.assertEqual([c.args[0] for c in calls], [s.GetName() for s in expected])
            for c in calls:
                self.assertAlmostEqual(c.args[3][0], diameter)
        contact.SetHoleParameters.assert_not_called()

    def test_stack_checks_include_dielectric_and_copper(self):
        for index, prop in ((0, "thickness_mm"), (3, "z_mm"), (5, "thickness_mm"), (20, "z_mm")):
            layer = self.runtime["PAD_MODEL"]["layout"]["layers"][index]
            with self.subTest(layer=layer["name"], prop=prop), patch.dict(layer, {prop: .01}):
                with self.assertRaisesRegex(ValueError, layer["name"]):
                    pads.layout_spec(self.runtime)

    def test_wrong_z_is_still_rejected(self):
        editor = Mock()
        for box in ([-13.701725, -13.701725, -.02, 13.701725, 13.701725, 2.04],
                    [-13.701725, -13.701725, 0., 13.701725, 13.701725, 1.97],
                    [-1., -1., -1., 1., 1., 1.01]):
            editor.GetModelBoundingBox.return_value = box
            with self.assertRaisesRegex(ValueError, "layout z bounds"):
                pads._check_position(editor, Mock())

    def test_proxy_drive_and_readback(self):
        self._build([-13.701725, -13.701725, 0, 13.701725, 13.701725, 2.04])

    def test_2026_r1_4_layout_only_readback(self):
        messages = self._build(["-1.0", "-1.0", "-1.0", "1.0", "1.0", "1.0"])
        self.assertTrue(any(m.startswith("CHECK") and "Show Layout" in m for m in messages))
        self.assertTrue(any("Imported layout ports" in m for m in messages))

    def test_cube_without_ports_cannot_pass(self):
        self._build([-1, -1, -1, 1, 1, 1], missing=True)

    def _build(self, box, missing=False):
        project, design, desktop, log = Mock(), Mock(), Mock(), Mock()
        editor = design.SetActiveEditor.return_value
        editor.GetModelUnits.return_value = "mm"
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetModelBoundingBox.return_value = box
        faces = [31, 32, 33, 34, 35, 36]
        editor.GetFaceIDs.return_value = list(map(str, faces))
        boundary = design.GetModule.return_value
        boundary.GetAssignment.return_value = list(reversed(faces))
        nodes = {"layout_" + name: Port({"Definition Port Name": name,
                                         "Excitation Type": "Voltage",
                                         "Negative Terminal": "Floating", "Phase": "15deg"})
                 for name in ("PM_W02", "PM_W01")}
        tree = design.GetChildObject.return_value
        tree.GetChildNames.return_value = list(nodes)
        tree.GetChildObject.side_effect = nodes.__getitem__
        self.runtime["build_pad_layout"] = Mock(return_value=("board.aedb", self.spec["windings"]))
        self.runtime["_pad_insert_component"] = Mock()
        with patch.object(pads, "_runtime", return_value=self.runtime):
            if missing:
                tree.GetChildNames.return_value = ["layout_PM_W01"]
                with self.assertRaisesRegex(RuntimeError, "proxy ports differ"):
                    pads.build(project, design, "work", log, desktop)
                editor.CreateRegion.assert_not_called()
                design.Analyze.assert_not_called()
                return
            result = pads.build(project, design, "work", log, desktop)
        self.runtime["build_pad_layout"].assert_called_once_with(desktop, "work", self.spec)
        self.runtime["_pad_insert_component"].assert_called_once_with(project, editor, "board.aedb")
        self.assertEqual(result, {"ports": {"P1": "layout_PM_W01", "S1": "layout_PM_W02"},
                                  "grounds": {}})
        self.assertEqual(nodes["layout_PM_W01"]["Current"], "0A")
        secondary = nodes["layout_PM_W02"]
        self.assertEqual(secondary["Current"], "1A")
        self.assertEqual(secondary["Phase"], "0deg")
        self.assertEqual(secondary["Negative Terminal"], "Ideal Ground")
        editor.CreateRegion.assert_called_once()
        editor.GetFaceIDs.assert_called_once_with("Region")
        boundary.AssignFluxTangential.assert_called_once_with(["NAME:PM_OuterFlux", "Faces:=", faces])
        boundary.GetAssignment.assert_called_once_with("PM_OuterFlux")
        editor.CreateCylinder.assert_called()  # core poles only
        self.assertEqual(editor.CreateCylinder.call_count, 2)
        design.Analyze.assert_not_called()
        for key, value in (("Current", "0A"), ("Phase", "45deg"), ("Negative Terminal", "Floating")):
            with patch.dict(secondary, {key: value}), self.assertRaises(ValueError):
                pads.check_ports(design, log, self.runtime)
        return [call.args[0] for call in log.call_args_list]
