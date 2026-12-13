"""Check the exported physical boundary contacts against the actual PM_FWX_01 stack."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark_winding_field import load_design, TRANSFORMER
import planar_magnetics_toolkit as pm
from planar_magnetics_eddy_boundary import boundary_script, comparison_region, fixed_region_script, _lead_routes
from test_q3d_layers import _Recorder, keyed, mm, replay


class BoundaryFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = load_design(TRANSFORMER)

    def test_external_faces_and_terminal_directions(self):
        d = self.example
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "eddy.py"
            pm.export_maxwell_eddy_script(path, d.geometry, d.plan, d.stack, core=d.core,
                                          drive="current", f_hz=500e3, temp_C=100)
            jumper = path.read_text(encoding="utf-8")
            bounds = comparison_region(d.geometry, d.plan, d.stack, core=d.core)
            for chirality in ("CW", "CCW"):
                plan = replace(d.plan, chirality=chirality)
                if chirality == "CCW":
                    pm.export_maxwell_eddy_script(path, d.geometry, plan, d.stack, core=d.core,
                                                  drive="current", f_hz=500e3, temp_C=100)
                    jumper = path.read_text(encoding="utf-8")
                exported = boundary_script(jumper, d.geometry, plan, d.stack, core=d.core, temp_C=100)
                path.write_text(exported, encoding="utf-8")
                self.assertEqual(fixed_region_script(exported, bounds), exported)
                ids = iter(range(10, 14))
                def find_face(rec, params):
                    rec._log.append(("GetFaceByPosition", (params,)))
                    return next(ids)
                with patch.object(_Recorder, "GetFaceByPosition", find_face, create=True):
                    calls = replay(path)
                solids = {keyed(args[1])["Name"]: keyed(args[0]) for method, args in calls
                          if method == "CreateCylinder"}
                faces = [keyed(args[0]) for method, args in calls if method == "GetFaceByPosition"]
                terminals = [args[0] for method, args in calls if method == "AssignCoilTerminal"]
                self.assertEqual(len(faces), 4)
                self.assertEqual(len(terminals), 4)
                self.assertEqual([args for method, args in calls if method == "AddWindingTerminals"],
                                 [("pri", ["pri_IN", "pri_OUT"]), ("sec", ["sec_IN", "sec_OUT"])])
                self.assertFalse(any(method == "AssignCurrent" for method, _ in calls))
                self.assertNotIn("ISECT_", exported)
                self.assertNotIn("JMP_", exported)
                self.assertNotIn("PIN_", exported)
                self.assertIn("VIA_S1", exported)
                for i, (position, terminal) in enumerate(zip(faces, terminals)):
                    obj = position["BodyName"]
                    kind = terminal[0].split("_")[-1]
                    rod = solids["WALL_%s_%s" % (obj, kind)]
                    for coordinate in ("X", "Y"):
                        self.assertEqual(position[coordinate+"Position"], rod[coordinate+"Center"])
                    self.assertAlmostEqual(mm(rod["ZCenter"]), d.stack.total_thickness_mm(), places=6)
                    self.assertAlmostEqual(mm(rod["ZCenter"])+mm(rod["Height"]), mm(position["ZPosition"]))
                    self.assertAlmostEqual(mm(position["ZPosition"]), bounds[5])
                    self.assertEqual(keyed(terminal)["Faces"], [10+i])
                    self.assertEqual(keyed(terminal)["Conductor number"], "1")
                    is_outward = (kind == "IN") == (obj == "P1")
                    self.assertEqual(keyed(terminal)["Point out of terminal"], is_outward == (chirality == "CW"))

    def test_terminal_below_overhanging_yoke_uses_clear_window(self):
        d = self.example
        core = replace(d.core, bd_nom=17.)
        for bottom, expected_side in ((None, 1), (core.window_total_nom-d.stack.total_thickness_mm(), -1)):
            contacts, r, sign, lift, thickness = _lead_routes(
                d.geometry, d.plan, d.stack, core, {"pcb_bottom_clearance_mm": bottom})
            self.assertEqual(sign, expected_side)
            self.assertGreater(lift, 0.)
            self.assertGreater(thickness, 0.)
            self.assertTrue(any(start != end for _, _, _, start, end in contacts))
            for _, _, _, start, end in contacts:
                if start != end:
                    self.assertGreater(abs(end)-r, core.bd_nom/2)
