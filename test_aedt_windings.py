"""Check the winding solids actually requested from the AEDT 3D modeler."""
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

import planar_magnetics_toolkit as pm
from test_q3d_layers import keyed, mm, replay


def signed_area(vertices):
    x, y = np.asarray(vertices).T
    return 0.5 * (x @ np.roll(y, -1) - y @ np.roll(x, -1))


def circle(start, through, end):
    offsets = np.array([through - start, end - start])
    center = start + np.linalg.solve(2 * offsets, (offsets ** 2).sum(axis=1))
    a, b, c = (math.atan2(p[1] - center[1], p[0] - center[0]) for p in (start, through, end))
    sweep = (c - a) % math.tau
    if (b - a) % math.tau > sweep:
        sweep -= math.tau
    return center, np.linalg.norm(start - center), sweep


class AedtWindings(unittest.TestCase):
    def setUp(self):
        self.core = pm.CoreDims()
        self.plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 2),
                                                   pm.Winding("S1", "secondary", 1, 2)])
        self.stack = pm.Stackup(["P1", "S1", "-", "P1", "S1"], "2 oz", 0.127,
                                layer_turns=[1, 1, None, 2, 1])

    def check_sheet(self, params, placement, d):
        self.assertTrue(keyed(params)["IsPolylineClosed"])
        self.assertTrue(keyed(params)["IsPolylineCovered"])
        arrays = {row[0]: row[1:] for row in params if isinstance(row, list)}
        pts = [keyed(p) for p in arrays["NAME:PolylinePoints"]]
        np.testing.assert_allclose([mm(p["Z"]) for p in pts], placement.z_mm, atol=5.1e-7)
        xy = np.array([(mm(p["X"]), mm(p["Y"])) for p in pts])
        np.testing.assert_array_equal(xy[0], xy[-1])

        index = 0
        arc_area = 0.0
        ring_angle = {d.r_in_win: 0.0, d.r_out_win: 0.0}
        corners = []
        profile = pm.winding_segments(d, placement.rot_deg)
        emitted = arrays["NAME:PolylineSegments"]
        self.assertEqual(len(emitted), len(profile))
        for raw, (kind, *coords) in zip(emitted, profile):
            seg = keyed(raw)
            self.assertEqual(seg["SegmentType"], kind.title())
            self.assertEqual(seg["StartIndex"], index)
            count = 3 if kind == "arc" else 2
            self.assertEqual(seg["NoOfPoints"], count)
            nodes = xy[index:index + count]
            np.testing.assert_allclose(nodes, coords, rtol=0, atol=5.1e-10)
            corners.append(nodes[0])
            if kind == "arc":
                self.assertEqual(seg["NoOfSegments"], "0")
                center, radius, sweep = circle(*nodes)
                arc_area += 0.5 * radius**2 * (sweep - math.sin(sweep))
                if np.linalg.norm(center) < 1e-7:
                    nearest = min(ring_angle, key=lambda r: abs(r - radius))
                    self.assertAlmostEqual(radius, nearest, places=7)
                    ring_angle[nearest] += sweep
            index += count - 1
        self.assertEqual(index, len(xy) - 1)
        self.assertLess(ring_angle[d.r_out_win], -math.pi)
        self.assertGreater(ring_angle[d.r_in_win], math.pi)
        # The old dense plotting contour is a close area reference. Major arcs
        # choosing their short way around the opening would fail this check.
        reference = signed_area(pm.build_outline(d))
        self.assertAlmostEqual((signed_area(corners) + arc_area) / reference, 1, delta=5e-5)

    def test_windings_in_all_four_model_builds(self):
        d = pm.derive(self.core, pm.Margins())
        cu_mm = pm.CU_WEIGHTS_UM[self.stack.cu_weight] / 1000
        order = {pm.layer_net_name(pl): pl
                 for pl in pm.assemble_stack3d(d, self.plan, self.stack)[0]}
        modes = [(pm.export_maxwell_script, {}), (pm.export_maxwell_eddy_script, {"drive": "current"}),
                 (pm.export_q3d_script, {}), (pm.export_q3d_script, {"layers_as_nets": True})]
        with tempfile.TemporaryDirectory() as tmp:
            for i, (export, options) in enumerate(modes):
                with self.subTest(export=export.__name__, options=options):
                    script = Path(tmp) / ("model%d.py" % i)
                    export(script, d, self.plan, self.stack, core=self.core, **options)
                    calls = replay(script)
                    sheets = {}
                    heights = {}
                    for method, args in calls:
                        if method == "CreatePolyline":
                            sheets[keyed(args[1])["Name"]] = args[0]
                        elif method == "SweepAlongVector":
                            heights[keyed(args[0])["Selections"]] = mm(keyed(args[1])["SweepVectorZ"])
                    for name, pl in order.items():
                        self.check_sheet(sheets[name], pl, d)
                        self.assertAlmostEqual(heights[name], cu_mm, places=7)

    def test_legacy_step_and_zero_corner_radius(self):
        d = pm.derive(self.core, pm.Margins(r_fillet_outer=0, r_round_inner=0))
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "model.py"
            pm.export_maxwell_script(script, d, self.plan, self.stack, decimate=1)
            old = script.read_bytes()
            pm.export_maxwell_script(script, d, self.plan, self.stack, decimate=8)
            self.assertEqual(old, script.read_bytes())
            for method, args in replay(script):
                if method == "CreatePolyline" and keyed(args[1])["Name"] == "P1_t1_L01":
                    pl = next(pl for pl in pm.assemble_stack3d(d, self.plan, self.stack)[0] if pl.layer == 0)
                    self.check_sheet(args[0], pl, d)
                    break
            else:
                self.fail("missing P1 first turn")
            with self.assertRaises(ValueError):
                pm.export_maxwell_script(script, d, self.plan, self.stack, decimate=0)


if __name__ == "__main__":
    unittest.main()
