"""Fixture identity and normalization of the archived PM_FWX_01 comparisons."""
from dataclasses import replace
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_references import saved_reference


class MaxwellReferences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Same settings migration, units, core and material adapters as Studio.
        design = load_design(TRANSFORMER)
        cls.args = dict(d=design.geometry, plan=design.plan, stack=design.stack,
                        core=design.core, mat=design.material, gap_mm=design.gap_mm,
                        t_adh_um=design.adhesive_um, f_hz=500e3, temp_C=100.)

    def fixture(self, **changes):
        return saved_reference(**{**self.args, **changes})

    def test_only_the_measured_conditions_are_available(self):
        ref = self.fixture()
        self.assertEqual(set(ref), {"pcb", "boundary", "jumper"})
        self.assertIsNone(ref["pcb"]["L_uH"])
        np.testing.assert_allclose(ref["pcb"]["R_mohm"],
                                   [[49.405516, 10.7108716], [10.7108716, 7.317528]])
        np.testing.assert_allclose(ref["boundary"]["L_uH"],
                                   [[194.611325, 77.836412], [77.836412, 31.143274]])
        np.testing.assert_allclose(ref["jumper"]["R_mohm"],
                                   [[51.617405, 10.718278], [10.718278, 7.849493]])
        np.testing.assert_allclose(ref["jumper"]["L_uH"],
                                   [[194.406929, 77.758030], [77.758030, 31.106036]])
        self.assertEqual(len(ref["jumper"]["drives"]), 1)
        i, p = ref["jumper"]["drives"][0]
        np.testing.assert_allclose(i, np.array([1., -2.5])/np.sqrt(2.))
        np.testing.assert_allclose(p, [10.874069, 12.668605])

    def test_pcb_and_boundary_use_individual_field_reports(self):
        ref = self.fixture()
        pcb = ref["pcb"]["drives"]
        wall = ref["boundary"]["drives"]
        drives = np.array([[1., 0.], [0., 1.], [1., -2.5]])/np.sqrt(2.)
        np.testing.assert_allclose([i for i, _ in pcb], drives)
        np.testing.assert_allclose([i for i, _ in wall], drives)
        np.testing.assert_allclose([p for _, p in wall],
                                   [[12.960694, 12.530479], [1.029164, 3.002592], [10.444892, 12.973887]])
        for drive, loss in pcb:
            self.assertAlmostEqual(drive @ ref["pcb"]["R_mohm"] @ drive, sum(loss))
        # Independently meshed single drives must not overwrite terminal R.
        self.assertAlmostEqual(ref["boundary"]["R_mohm"][0, 0], 52.018228)
        self.assertNotAlmostEqual(2*sum(wall[0][1]), 52.018228)

    def test_reject_other_physical_configurations(self):
        a = self.args
        self.assertTrue(self.fixture(pcb_bottom_clearance_mm=.58))
        for key, value in (("pcb_bottom_clearance_mm", .57), ("gap_mm", .01),
                           ("t_adh_um", 1.), ("f_hz", 499999.), ("temp_C", 99.9),
                           ("mat", None), ("core", None)):
            with self.subTest(key=key):
                self.assertEqual(self.fixture(**{key: value}), {})
        for name, changes in (
                ("d", dict(via_drill_mm=.4, via_plating_um=25., vias_per_site=3,
                           half_slit=.2, r_ri=1., r_out_win=9.51, y_tab_top=12.2)),
                ("core", dict(name="ER23/5/13", window_nom=1.7, din_nom=7.9, r_tip=.9)),
                ("plan", dict(chirality="CCW", axis_mode="split", kind="inductor",
                              windings=list(reversed(a["plan"].windings)))),
                ("stack", dict(cu_weight="1 oz", dielectric_mm=.12, diel_name="FR4",
                               er=4., tan_d=.01, layer_turns=None,
                               layer_windings=["P1"]*5+["S1"]*6)),
        ):
            for key, value in changes.items():
                with self.subTest(field=key):
                    self.assertEqual(self.fixture(**{name: replace(a[name], **{key: value})}), {})
        for key, value in (("mu_i", 2900), ("model_name", "3F36"), ("bulk_conductivity_S_m", .1)):
            self.assertEqual(self.fixture(mat={**a["mat"], key: value}), {})
        # Preserve winding names, total turns and layer counts but rewire the parallel paths.
        turns = list(a["stack"].layer_turns)
        turns[0], turns[2] = turns[2], turns[0]
        self.assertEqual(self.fixture(stack=replace(a["stack"], layer_turns=turns)), {})
        p, s = a["plan"].windings
        moved = replace(a["plan"], windings=[replace(p, axis_deg=265.), s])
        self.assertEqual(self.fixture(plan=moved), {})

    def test_lookup_does_not_return_shared_mutable_data(self):
        first = self.fixture()
        first["boundary"]["R_mohm"][0, 0] = 0
        first["jumper"]["drives"].clear()
        second = self.fixture()
        self.assertEqual(len(second["jumper"]["drives"]), 1)
        self.assertAlmostEqual(second["boundary"]["R_mohm"][0, 0], 52.018228)
