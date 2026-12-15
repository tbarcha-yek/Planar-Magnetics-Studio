"""Regression checks for the independent PM_FWX_01 local mesh builders."""
from itertools import count
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import numpy as np
from matplotlib.path import Path as Polygon

from maxwell_tests.eddy_comparison import build_refined_boundary as build
from planar_magnetics_toolkit import _distances_to_polygon
from test_aedt_windings import circle
from test_q3d_layers import keyed, mm


SCRIPTS = Path(build.__file__).parent
HEIGHTS = {1.773: 121, 1.843: 122, .197: 129, .267: 130}


def source(suffix):
    return (SCRIPTS / (build.STEM + suffix + ".py")).read_text(encoding="utf-8")


def exported_outline(poly):
    """Sample the actual recorded lines and 3-point arcs, including major arcs."""
    xy = np.array([(mm(p[2]), mm(p[4])) for p in poly[5][1:]])
    outline = []
    for row in poly[6][1:]:
        segment = keyed(row)
        start = segment["StartIndex"]
        if segment["SegmentType"] == "Line":
            outline.append(xy[start])
        else:
            center, radius, angle = circle(*xy[start:start+3])
            a = np.arctan2(*(xy[start]-center)[::-1]) + np.linspace(0, angle, 720, endpoint=False)
            outline.extend(center + radius*np.column_stack((np.cos(a), np.sin(a))))
    return np.asarray(outline)


class RefinedBoundaryTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.desktop = MagicMock()
        self.project = self.desktop.NewProject.return_value
        self.project.GetPath.return_value = temp.name
        self.design = self.project.SetActiveDesign.return_value
        editor = self.design.SetActiveEditor.return_value
        editor.GetFaceIDs.return_value = ["91", "92", "121", "122", "129", "130", "131"]
        self.probes = []
        self.face_ids = dict(HEIGHTS)
        self.wall = count(91)
        editor.GetFaceByPosition.side_effect = self.locate
        self.mesh = MagicMock()
        self.mesh.GetAssignment.return_value = ["130", "129", "122", "121"]
        self.modules = {"MeshSetup": self.mesh}
        self.design.GetModule.side_effect = lambda name: self.modules.setdefault(name, MagicMock())

    def locate(self, params):
        body = params[2]
        x, y, z = (float(s.removesuffix("mm")) for s in params[4::2])
        if z == 11.820:
            return next(self.wall)
        self.assertEqual(body, "P1")
        self.probes.append((x, y, z))
        return self.face_ids[z]

    def launch(self, suffix):
        script = self.root / (build.STEM + suffix + ".py")
        script.write_text(source(suffix), encoding="utf-8")
        env = {"oDesktop": self.desktop, "__file__": str(script), "__name__": "__main__"}
        with patch.dict(sys.modules, {"ScriptEnv": MagicMock()}):
            exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), env)
        return Path(env["case_path"])

    def test_aedt_download_contains_the_three_scripts_and_guide(self):
        with ZipFile(SCRIPTS / build.ARCHIVE) as package:
            self.assertEqual(package.namelist(), list(build.FILES))
            for name in build.FILES:
                self.assertEqual(package.read(name), (SCRIPTS / name).read_bytes())

    def test_standalone_sources_preserve_every_exported_model_command(self):
        original = source("only")
        self.assertEqual(build.refined_source(original), source("refined"))
        for tier, (suffix, _) in build.TIERS.items():
            refined = source(suffix)
            self.assertEqual(build.refined_source(original, tier), refined)
            model = original[original.index("import ScriptEnv"):original.index("# Save this single-drive")]
            self.assertIn(model, refined)
            self.assertEqual([line for line in refined.splitlines() if line.startswith("import ")],
                             ["import ScriptEnv", "import os", "import tempfile"])
        with self.assertRaises(ValueError):
            build.refined_source(original.replace("PM_FWX_01_secondary_only_", "PM_FWX_01_primary_only_"))

    def test_two_tiers_seed_exactly_four_owned_faces_and_leave_analysis_manual(self):
        for suffix, tier, edge in (("refined", "R1", "0.25mm"), ("finer", "R2", "0.16mm")):
            with self.subTest(tier=tier):
                self.probes.clear()
                self.wall = count(91)
                path = self.launch(suffix)
                self.assertEqual(path.parent.parent, self.root)
                self.assertTrue(path.name.startswith("PM_FWX_01_secondary_only_" + tier + "_"))
                self.assertEqual(path.stem, path.parent.name)
                self.project.SaveAs.assert_called_with(str(path), True)
                self.project.SetActiveDesign.assert_called_with("pm_fwx_01_eddy_boundary")
                groups = self.modules["BoundarySetup"].AssignWindingGroup.call_args_list[-2:]
                self.assertEqual([args.args[0][args.args[0].index("Current:=")+1] for args in groups],
                                 ["0A", "1A"])
                self.assertEqual(len(set(self.probes)), 20)
                op = "P1_L02_L10_" + tier
                self.mesh.AssignLengthOp.assert_called_with([
                    "NAME:" + op, "RefineInside:=", False, "Faces:=", [121, 122, 129, 130],
                    "RestrictElem:=", False, "RestrictLength:=", True, "MaxLength:=", edge,
                    "ApplyToInitialMesh:=", True])
                self.mesh.GetAssignment.assert_called_with(op)
                message = self.desktop.AddMessage.call_args.args[-1]
                self.assertIn("pm_fwx_01_p1_refinement.py", message)
                self.assertIn(op, message)
                self.design.Analyze.assert_not_called()
                self.design.AnalyzeAll.assert_not_called()
                self.project.AnalyzeAll.assert_not_called()
                self.desktop.GetActiveProject.assert_not_called()
        self.assertEqual(self.desktop.NewProject.call_count, 2)
        self.assertEqual(self.mesh.AssignLengthOp.call_count, 2)
        self.assertEqual(self.project.SaveAs.call_count, 2)

    def test_probe_heights_and_tab_centers_match_exported_geometry(self):
        self.launch("refined")
        editor = self.design.SetActiveEditor.return_value
        # Recover z and the four via axes per tab directly from the CAD calls.
        polys = {attr[2]: poly for poly, attr in (c.args for c in editor.CreatePolyline.call_args_list)}
        depths = {select[2]: float(sweep[-1][:-2])
                  for select, sweep in (c.args for c in editor.SweepAlongVector.call_args_list)
                  if select[2].startswith("P1_t")}
        vias = {attr[2]: (float(row[2][:-2]), float(row[4][:-2]))
                for row, attr in (c.args for c in editor.CreateCylinder.call_args_list)
                if attr[2].startswith("VIA_P1_") and not attr[2].endswith("_H")}
        self.assertEqual(len(vias), 24)
        for foil, sites in (("P1_t1_L02", (0, 1)), ("P1_t5_L10", (4, 5))):
            expected = {(0., 7.), (-7., 0.), (7., 0.)}
            for site in sites:
                axes = [vias[f"VIA_P1_{site}_{n}"] for n in range(4)]
                expected.add(tuple(round(sum(axis)/4, 6) for axis in zip(*axes)))
            start = mm(polys[foil][5][1][-1])
            for z in (start, start+depths[foil]):
                self.assertEqual({(x, y) for x, y, h in self.probes if abs(h-z) < 1.e-9}, expected)
            points = np.array(sorted(expected))
            outline = exported_outline(polys[foil])
            self.assertTrue(Polygon(outline).contains_points(points).all())
            self.assertGreater(_distances_to_polygon(points, outline).min(), .4)
            distances = np.linalg.norm(points[:, None, :] - list(vias.values()), axis=-1)
            self.assertGreater(distances.min() - .250, .4)

    def test_missing_foreign_terminal_and_duplicate_faces_cannot_be_saved(self):
        for invalid in (None, 0, -1, 777, 91, 121):
            self.wall = count(91)
            self.face_ids[.267] = invalid
            with self.subTest(face=invalid), self.assertRaisesRegex(RuntimeError, "Invalid P1 face"):
                self.launch("refined")
        self.mesh.AssignLengthOp.assert_not_called()
        self.project.SaveAs.assert_not_called()

    def test_tab_and_foil_must_share_the_same_face(self):
        editor = self.design.SetActiveEditor.return_value
        editor.GetFaceByPosition.side_effect = lambda p: 131 if len(self.probes) == 4 else self.locate(p)
        with self.assertRaisesRegex(RuntimeError, "Ambiguous P1 face"):
            self.launch("refined")
        self.mesh.AssignLengthOp.assert_not_called()
        self.project.SaveAs.assert_not_called()

    def test_mesh_assignment_must_match_geometric_selection(self):
        self.mesh.GetAssignment.return_value = [121, 122, 129]
        with self.assertRaisesRegex(RuntimeError, "Mesh assignment differs"):
            self.launch("finer")
        self.project.SaveAs.assert_not_called()
