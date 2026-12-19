"""Terminal comparison checks independent of the desktop and field solver."""
import unittest

import numpy as np

from planar_magnetics_comparison import compare, matching_heat


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        # Loss in either region includes a contribution from the other winding.
        self.report = {
            "names": ["P", "S"], "turns": {"P": 2, "S": 1},
            "R_dc_ohm": {"P": .005, "S": .002},
            "R_ohm": [[.009, .002], [.002, .004]],
            "regions_ohm": {"P": [[.008, .001], [.001, .001]],
                            "S": [[.001, .001], [.001, .003]]},
            "L_field_H": np.array([[42., -19.], [-19., 10.]]) * 1e-6,
        }
        self.reference = {
            "R_mohm": np.array([[9., 2.], [2., 4.]]),
            "L_uH": [[40., -20.], [-20., 10.]],
            "drives": [((1., -2.), (8., 10.)), ((0., 1.), (1., 3.))],
        }

    def test_signed_errors_and_exact_limit(self):
        result = compare(self.report, "pcb", (1., -2.), self.reference)
        self.assertEqual(result["R"][1][0], result["R"][0][1])
        self.assertAlmostEqual(result["R"][0][0].studio, 9.)
        self.assertTrue(result["R"][0][0].passed)
        for cell in result["L"][0]:
            self.assertAlmostEqual(cell.error, 5.)
            self.assertTrue(cell.passed)
        self.assertEqual(result["fixture_mw"], [0., 0.])
        self.assertAlmostEqual(result["loss"][0].studio, 8.)
        self.assertAlmostEqual(result["loss"][1].error, -10.)
        self.assertFalse(result["loss"][1].passed)
        self.assertAlmostEqual(result["total"].studio, 17.)
        self.assertEqual(result["total"].maxwell, 18.)  # measured sum, not inferred
        self.assertEqual(result["total_source"], "Sum of winding losses")

    def test_drive_sign_and_rounding(self):
        self.reference["drives"] = [((1 / np.sqrt(2), -2.5 / np.sqrt(2)), (1., 2.))]
        self.assertEqual(matching_heat(self.reference, (.707107, -1.767767)), (1., 2.))
        for amps in ((.707107, 1.767767), (1., -2.5), (.707107, -1.767766)):
            self.assertIsNone(matching_heat(self.reference, amps))
        result = compare(self.report, "boundary", (1., 2.), self.reference)
        self.assertIsNone(result["loss"][0].maxwell)
        self.assertIsNone(result["loss"][1].passed)
        self.assertEqual(result["total"].maxwell, 33.)
        self.assertEqual(result["total_source"], "From Maxwell R")

    def test_common_reversal_preserves_region_weights_and_total_source(self):
        for drive in ((1., -2.), (0., 1.)):
            first = compare(self.report, "boundary", drive, self.reference)
            other = compare(self.report, "boundary", tuple(-i for i in drive), self.reference)
            self.assertEqual(first, other)
            self.assertEqual(other["total_source"], "Sum of winding losses")
        self.assertIsNone(matching_heat(self.reference, (-1., -2.)))

    def test_nonpassive_manual_matrix_never_scores_green(self):
        for key in ("R_mohm", "L_uH"):
            for scale in (1e-6, 1., 1e6):
                # Loss of precision in a strongly coupled pair can make
                # the stored energy negative even when each entry agrees.
                bad = np.array([[194.5, 77.8], [77.8, 31.1]]) * scale
                with self.assertRaisesRegex(ValueError, "negative eigenvalue"):
                    compare(self.report, "boundary", (1., -2.5), {key: bad})
                ideal = np.array([[4., -2.], [-2., 1.]]) * scale
                compare(self.report, "boundary", (1., -2.), {key: ideal})

    def test_open_winding_loss_and_series_heat_are_counted_once(self):
        self.report["fixture_R_ohm"] = {"P": .001, "S": .002}
        result = compare(self.report, "boundary", (0., 1.), self.reference)
        self.assertEqual(result["fixture_mw"], [0., 2.])
        self.assertAlmostEqual(result["loss"][0].studio, 1.)
        self.assertAlmostEqual(result["loss"][1].studio, 3.)
        self.assertAlmostEqual(result["total"].studio, 4.)
        self.assertTrue(result["total"].passed)

    def test_jumper_l_is_diagnostic_only_even_if_equal(self):
        rows = compare(self.report, "jumper", (1., -2.), self.reference)
        self.assertTrue(rows["R"][1][1].passed)
        self.assertAlmostEqual(rows["L"][1][1].studio, 10.)
        self.assertEqual(rows["L"][1][1].maxwell, 10.)
        for row in rows["L"]:
            for cell in row:
                self.assertIsNone(cell.error)
                self.assertIsNone(cell.passed)

    def test_missing_zero_and_partial_data(self):
        del self.report["L_field_H"]
        result = compare(self.report, "device", (1., -2.))
        self.assertIsNone(result["R"][0][0].maxwell)
        self.assertIsNone(result["L"][1][1].studio)
        self.assertEqual(result["total_source"], "")
        partial = {"R_mohm": [[0., None], [None, 4.]],
                   "drives": [((1., -2.), (0., None))]}
        result = compare(self.report, "device", (1., -2.), partial)
        self.assertEqual(result["R"][0][0].maxwell, 0.)
        self.assertIsNone(result["R"][0][0].passed)
        self.assertIsNone(result["R"][0][1].maxwell)
        self.assertTrue(result["R"][1][1].passed)
        self.assertEqual(result["loss"][0].maxwell, 0.)
        self.assertIsNone(result["loss"][0].error)
        self.assertIsNone(result["total"].maxwell)
        self.assertEqual(result["total_source"], "")

    def test_validation(self):
        for amps in [(1.,), (np.nan, 0.), (1., 2j), (1., np.inf), (None, 2.)]:
            with self.assertRaises(ValueError):
                compare(self.report, "device", amps)
        for reference in ({"R_mohm": [[1.]]}, {"L_uH": [[1., 2.], [2., np.nan]]},
                          {"drives": [((0., 1.), (1.,))]},
                          {"drives": [((0., 1.), (-1., 2.))]}):
            with self.assertRaises(ValueError):
                compare(self.report, "pcb", (0., 1.), reference)
        with self.assertRaises(ValueError):
            compare(self.report, "unknown", (0., 1.))


if __name__ == "__main__":
    unittest.main()
