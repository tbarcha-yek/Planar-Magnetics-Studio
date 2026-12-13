"""The layout-embedded ferrite must reproduce the native Maxwell comparison core."""
from dataclasses import replace
import unittest

from benchmark_winding_field import TRANSFORMER, load_design
import planar_magnetics_toolkit as pm
from planar_magnetics_pad_core import core_slabs
from planar_magnetics_pad_layout import _contour


class PadCoreGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(TRANSFORMER)

    def test_pm_fwx_matches_native_geometry(self):
        core, stack = self.design.core, self.design.stack
        slabs = core_slabs(core, stack)
        self.assertEqual([round(s["z_mm"], 6) for s in slabs], [-2.58, -.58, 1.02, 2.62])
        self.assertEqual([round(s["thickness_mm"], 6) for s in slabs], [2., 1.6, 1.6, 2.])
        sweeps = {}
        def capture(name, profile, z, height, color, material):
            sweeps[name] = (_contour(profile), z, height)
        pm._write_maxwell_core(lambda line: None, lambda *args: "", capture, core, 0., 0.,
                               stack.total_thickness_mm(), None, "ferrite")
        for slab, names in zip(slabs, (["CORE_BOT"], ["LEG_BOT_L", "LEG_BOT_R"],
                                       ["LEG_TOP_L", "LEG_TOP_R"], ["CORE_TOP"])):
            contours = slab["contours"]
            if len(names) == 2:
                pole, *contours = contours
                self.assertEqual(pole, [("arc", (4., 0.), (0., 4.), (-4., 0.)),
                                        ("arc", (-4., 0.), (0., -4.), (4., 0.))])
            self.assertEqual(len(contours), len(names))
            for name, contour in zip(names, contours):
                expected, z, height = sweeps[name]
                self.assertEqual(contour, expected)
                self.assertAlmostEqual(slab["z_mm"], z)
                self.assertAlmostEqual(slab["thickness_mm"], height)

    def test_ground_gap_and_bondline_with_offset(self):
        slabs = core_slabs(self.design.core, self.design.stack, .3, 35., .2)
        self.assertEqual([len(s["contours"]) for s in slabs], [1, 3, 2, 2, 3, 1])
        self.assertEqual([round(s["z_mm"], 6) for s in slabs],
                         [-2.2, -.2, 1.25, 1.435, 1.585, 3.035])
        self.assertEqual([round(s["thickness_mm"], 6) for s in slabs],
                         [2., 1.45, .15, .15, 1.45, 2.])

    def test_single_er_half_and_thicker_sharp_cornered_i_plate(self):
        core = replace(self.design.core, assembly_type="ER+I", window_nom=3., half_h_nom=4.,
                       plate_h_nom=2.3, r_outer=0.)
        slabs = core_slabs(core, self.design.stack, .5, 25., .1)
        self.assertEqual([len(s["contours"]) for s in slabs], [1, 3, 2, 1])
        self.assertEqual([round(s["z_mm"], 6) for s in slabs], [-1.1, -.1, 2.4, 2.925])
        self.assertEqual([round(s["thickness_mm"], 6) for s in slabs], [1., 2.5, .5, 2.3])
        face = slabs[-1]["contours"][0]
        self.assertEqual([seg[0] for seg in face], ["line"] * 4)
        self.assertEqual(set(seg[-1] for seg in face),
                         {(core.a_nom / 2 * x, core.bd_nom / 2 * y)
                          for x in (-1, 1) for y in (-1, 1)})

    def test_invalid_stack_or_gap(self):
        for options in [dict(gap_mm=3.2), dict(t_adh_um=-1), dict(pcb_bottom_clearance_mm=2.0)]:
            with self.subTest(**options), self.assertRaises(ValueError):
                core_slabs(self.design.core, self.design.stack, **options)


if __name__ == "__main__":
    unittest.main()
