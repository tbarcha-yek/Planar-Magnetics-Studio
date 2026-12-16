"""Case C invariants. No AEDT installation required."""
from pathlib import Path
from tempfile import TemporaryDirectory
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

    def test_r2_copper(self):
        self.assertEqual(self.spec["land_diameter_mm"], .5)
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

    def test_proxy_drive_and_readback(self):
        project, design, desktop, log = Mock(), Mock(), Mock(), Mock()
        editor = design.SetActiveEditor.return_value
        editor.GetModelUnits.return_value = "mm"
        editor.GetActiveCoordinateSystem.return_value = "Global"
        editor.GetModelBoundingBox.return_value = [-13.701725, -13.701725, 0, 13.701725, 13.701725, 2.04]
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
        editor.CreateCylinder.assert_called()  # core poles only
        self.assertEqual(editor.CreateCylinder.call_count, 2)
        design.Analyze.assert_not_called()
        for key, value in (("Current", "0A"), ("Phase", "45deg"), ("Negative Terminal", "Floating")):
            with patch.dict(secondary, {key: value}), self.assertRaises(ValueError):
                pads.check_ports(design, log, self.runtime)
        editor.GetModelBoundingBox.return_value[2] = -.02
        with self.assertRaises(ValueError):
            pads._check_position(editor, log)
