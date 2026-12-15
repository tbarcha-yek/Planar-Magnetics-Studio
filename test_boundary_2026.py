"""Maxwell 2026 boundary benchmark checks without a field solve."""
import unittest

import numpy as np

import benchmark_boundary_2026 as bench
from planar_magnetics_comparison import compare
from planar_magnetics_references import plated_reference_2026


def report(r_mohm):
    """Synthetic Studio port signs. Give P1 and S1 different region shares."""
    r = np.array(r_mohm)*1e-3
    return dict(names=["P1", "S1"], f_hz=500e3, temp_C=100., turns={"P1": 5, "S1": 2},
                L_field_H=np.array([[195., 78.], [78., 31.3]])*1e-6, R_ohm=r,
                regions_ohm={"P1": .25*r, "S1": .75*r}, R_dc_ohm={"P1": .01, "S1": .001})


class Boundary2026Tests(unittest.TestCase):
    def test_maxwell_peak_drives_and_independent_meshes(self):
        drives = np.array([[1., 0.], [0., 1.], [1., 2.5]])
        for heat in (bench.PCB_MW, bench.BOUNDARY_MW):
            np.testing.assert_allclose(heat[:, :2].sum(axis=1), heat[:, 2], atol=1.1e-6, rtol=0)
            r = bench.heat_r_mohm(heat)
            np.testing.assert_allclose(.5*np.diag(drives @ r @ drives.T), heat[:, 2])
        np.testing.assert_allclose(bench.heat_r_mohm(bench.PCB_MW),
                                   [[50.820374, -11.0328182], [-11.0328182, 7.390556]])
        v = drives[-1]
        self.assertAlmostEqual(.5*v @ bench.R_MOHM @ v, bench.BOUNDARY_MW[-1, 2], delta=1e-8)
        self.assertAlmostEqual(250*v @ bench.L_UH @ v, 18.707, delta=.0005)  # nJ
        spread = np.max(abs(bench.heat_r_mohm(bench.BOUNDARY_MW)/bench.R_MOHM - 1))
        self.assertTrue(.013 < spread < .014)

    def test_matrix_signs_and_region_heat_for_all_drives(self):
        pcb = report([[50., 10.], [10., 8.]])
        boundary = report([[52., 10.], [10., 9.]])
        rows = {(r.scope, r.metric): r for r in bench.compare(pcb, boundary)}
        self.assertEqual(len(rows), 27)
        mutual = rows["Boundary", "Rac12 (mΩ)"]
        self.assertAlmostEqual(mutual.studio, -10.)
        self.assertAlmostEqual(mutual.maxwell, -11.36187766)
        self.assertFalse(mutual.passed)
        self.assertAlmostEqual(rows["Boundary", "L12 (µH)"].studio, -78.)
        self.assertNotIn(("PCB", "L12 (µH)"), rows)
        for scope, totals in (("PCB", [25., 4., 25.]), ("Boundary", [26., 4.5, 29.125])):
            for case, total in zip(bench.CASES, totals):
                for name, share in (("P1", .25), ("S1", .75), ("total", 1.)):
                    self.assertAlmostEqual(rows[scope, f"{case} {name} (mW)"].studio, total*share)
        pcb["regions_ohm"]["P1"] *= .9
        with self.assertRaisesRegex(ValueError, "winding heat"):
            bench.compare(pcb, boundary)

    def test_projected_impedance_keeps_balanced_cancellation(self):
        wall = report([[52., 10.], [10., 9.]])
        rows = list(bench.drive_projections(wall))
        self.assertEqual(len(rows), 6)
        self.assertAlmostEqual(rows[-2].maxwell/2, bench.BOUNDARY_MW[2, 2], places=7)
        self.assertAlmostEqual(rows[-1].maxwell, .074828375, places=8)
        self.assertAlmostEqual(rows[-2].studio, 52. - 5*10. + 6.25*9.)
        self.assertAlmostEqual(rows[-1].studio, 195. - 5*78. + 6.25*31.3)

    def test_coupled_leads_use_their_own_board_currents(self):
        pcb = report([[50., 10.], [10., 8.]])
        boundary = report([[52., 10.], [10., 9.]])
        board = report([[51., 10.], [10., 8.]])
        del board["L_field_H"]
        boundary["board"] = board
        rows = {(r.scope, r.metric): r for r in bench.compare(pcb, boundary)}
        self.assertAlmostEqual(rows["PCB", "Rac11 (mΩ)"].studio, 51.)
        self.assertAlmostEqual(rows["PCB", "P1 only total (mW)"].studio, 25.5)
        self.assertAlmostEqual(rows["Boundary", "P1 only total (mW)"].studio, 26.)

    def test_signed_errors_and_inclusive_threshold(self):
        for err in (-5.1, -5., 5., 5.1):
            row = bench.Row("Boundary", "Rac12", -100., -100.-err)
            self.assertAlmostEqual(row.error_pct, err)
            self.assertEqual(row.passed, abs(err) <= 5.)

    def test_studio_reference_scope_polarity_and_drives(self):
        pcb = report([[50., 10.], [10., 8.]])
        del pcb["L_field_H"]
        wall = report([[52., 10.], [10., 9.]])
        wall["board"] = pcb
        result = dict(maxwell={"pcb": {}, "boundary": {}}, matrix={"solver": "plated"},
                      terminals={"boundary": wall})
        for change in (dict(maxwell={}), dict(matrix={"solver": "coupled"}),
                       dict(terminals={"boundary": {"unavailable": "no lead solve"}})):
            self.assertEqual(plated_reference_2026({**result, **change}), {})
        refs = plated_reference_2026(result)
        self.assertEqual(set(refs), {"boundary", "pcb"})
        self.assertIsNone(refs["pcb"]["L_uH"])
        self.assertAlmostEqual(refs["boundary"]["R_mohm"][0, 1], 11.36187766)
        self.assertAlmostEqual(refs["boundary"]["L_uH"][0, 1], 77.79070886)
        for mode, model, losses in (("boundary", wall, bench.BOUNDARY_MW),
                                    ("pcb", pcb, bench.PCB_MW)):
            for drive, measurements in zip(((1., 0.), (0., 1.), (1., -2.5)), losses):
                data = compare(model, mode, np.array(drive)/np.sqrt(2.), refs[mode])
                np.testing.assert_allclose([c.maxwell for c in data["loss"]], measurements[:2])
                self.assertAlmostEqual(data["total"].maxwell, measurements[2], delta=1.1e-6)


if __name__ == "__main__":
    unittest.main()
