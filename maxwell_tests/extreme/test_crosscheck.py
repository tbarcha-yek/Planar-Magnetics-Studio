"""Synthetic copper matrices for the cross-drive checks."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

crosscheck = runpy.run_path(str(Path(__file__).with_name("crosscheck.py")))["crosscheck"]


def records(n):
    if n == 1:
        names, turns, r = ["P1"], [6], [[28.6]]
        vectors = {"P": [.1]}
    elif n == 2:
        names, turns, r = ["P1", "S1"], [4, 1], [[39., -1.25], [-1.25, 3.2]]
        vectors = {"P": [1, 0], "S": [0, 1], "OPP": [1, -4], "Q": [1, 4j], "AID": [1, 4]}
    else:
        names, turns = ["P1", "P2", "S1", "S2"], [2, 2, 1, 1]
        r = [[20., 1., 2., 3.], [1., 17., -1., .5], [2., -1., 6., 0.], [3., .5, 0., 9.]]
        vectors = {"P1": [1, 0, 0, 0], "P2": [0, 1, 0, 0], "S1": [0, 0, 1, 0],
                   "S2": [0, 0, 0, 1], "D12": [1, -1, 0, 0], "D13": [1, 0, -2, 0],
                   "D14": [1, 0, 0, -2], "D23": [0, 1, -2, 0], "D24": [0, 1, 0, -2],
                   "D34": [0, 0, 1, -1], "MIX": [1, 1j, -2, -2j], "LOAD": [1, 1, -2, -2]}
    out = {}
    for key, v in vectors.items():
        loss = sum(x.real*y.real*r[i][j]+x.imag*y.imag*r[i][j]
                   for i, x in enumerate(v) for j, y in enumerate(v))/2.
        spec = dict(case={1: "X07", 2: "X04", 4: "X05"}[n], series="A", passes=12,
                    drive=key, names=names, turns=turns, ports=[[x.real, x.imag] for x in v],
                    studio=dict(R_mohm=deepcopy(r)))
        out[key] = dict(spec=spec, data=dict(total_mW=loss, R_mohm=deepcopy(r)), status="PASS")
    return out


def report(rows):
    return "\n".join(crosscheck(list(rows.values())))


class Crosschecks(unittest.TestCase):
    def test_single_winding_tenth_amp_peak(self):
        rows = records(1)
        self.assertIn("28.6", report(rows))
        self.assertNotIn("REVIEW", report(rows))
        rows["P"]["spec"]["ports"] = [[1., 0.]]
        self.assertIn("withheld", report(rows))

    def test_signed_error_ratio_and_independent_residuals(self):
        rows = records(2)
        for row in rows.values():
            row["spec"]["studio"]["R_mohm"] = [[39., -1.0], [-1.0, 3.2]]
        rows["P"]["status"] = "MISS"
        rows["Q"]["data"]["total_mW"] *= 1.05
        rows["AID"]["data"]["total_mW"] *= .99
        s = report(rows)
        self.assertRegex(s, r'P1/S1\s+-1.25\s+-1\s+\+20.000%')
        self.assertIn("REVIEW   Q residual +5.0000%", s)
        self.assertIn("AID residual -1.0000%", s)

    def test_four_winding_pairs_and_complex_holdout(self):
        rows = records(4)
        lines = crosscheck(list(reversed(list(rows.values()))))
        self.assertEqual(10, sum(line.startswith(("P1/", "P2/", "S1/", "S2/")) for line in lines))
        self.assertIn("MIX residual +0.0000%", report(rows))
        self.assertNotIn("REVIEW", report(rows))
        rows["LOAD"]["data"]["total_mW"] *= .9
        self.assertIn("REVIEW   LOAD residual -10.0000%", report(rows))
        self.assertRegex(report(rows), r'S1/S2\s+0\s+0\s+\+0 mOhm')
        rows["D14"]["status"] = "REVIEW"
        self.assertIn("needed   D14", report(rows))
        self.assertNotIn("P1/S2", report(rows))

    def test_missing_and_duplicate_rows(self):
        self.assertIn("incomplete", crosscheck([])[0])
        rows = records(2)
        del rows["Q"]
        self.assertIn("Q independent residual unavailable", report(rows))
        rows["other"] = rows["S"]
        self.assertIn("withheld", report(rows))

    def test_mixed_group_wrong_drive_and_invalid_power(self):
        changes = [("spec", "series", "B"), ("spec", "passes", 16),
                   ("spec", "drive", "T"), ("spec", "ports", [[1, 0], [4, 0]]),
                   ("data", "total_mW", float("nan")), ("data", "total_mW", 0.),
                   ("data", "loss_weight", 1.)]
        for part, key, value in changes:
            rows = records(2)
            rows["OPP"][part][key] = value
            self.assertIn("withheld", report(rows))

    def test_nonpassive_inferred_matrix_and_native_difference(self):
        rows = records(4)
        rows["D23"]["data"]["total_mW"] = 150.
        self.assertIn("nonpassive", report(rows))
        self.assertIn("REVIEW   Max native vs fit", report(rows))
