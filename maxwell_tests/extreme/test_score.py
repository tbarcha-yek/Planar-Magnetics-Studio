"""Checks for the single-drive evaluator. All inputs are synthetic."""
import json
import unittest
from copy import deepcopy
from pathlib import Path
from runpy import run_path

evaluate = run_path(str(Path(__file__).with_name("score.py")))["score"]


def fixture(n=2):
    names = {1: ["P1"], 2: ["P1", "S1"], 4: ["P1", "P2", "S1", "S2"]}[n]
    # P1=1 A, S1=-2j A. Orthogonal drives cancel real mutual power.
    ports = [[0., 0.] for _ in names]
    ports[0] = [1., 0.]
    if n > 1:
        ports[names.index("S1")] = [0., -2.]
    total = 10. if n == 1 else 50.
    model = dict(total_mW=total,
                 whole_mW=[total/n]*n,
                 pcb_mW=[.9*total/n]*n,
                 leads_mW=[.1*total/n]*n,
                 R_mohm=[[20. if i == j else -2. for i in range(n)] for j in range(n)],
                 L_uH=[[12. if i == j else 10. for i in range(n)] for j in range(n)])
    spec = dict(names=names, passes=12, f_hz=500000, ports=ports, studio=model)
    data = dict(deepcopy(model), ports=deepcopy(ports), flags=[],
                history_mW=[[k, total] for k in range(1, 13)])
    return spec, data


def row(result, key):
    return next(dict(zip(result["rows"][0], values))
                for values in result["rows"][1:] if values[0] == key)


class MetricsTests(unittest.TestCase):
    def test_all_port_counts_and_both_triangles(self):
        for n in (1, 2, 4):
            spec, data = fixture(n)
            result = evaluate(spec, data)
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["matrix_mW"], data["total_mW"])
            self.assertEqual(result["max_error_pct"], 0.)
            for i in spec["names"]:
                for j in spec["names"]:
                    for m in ("R", "L"):
                        self.assertEqual(row(result, m+" "+i+" "+j)["result"], "OK")
            self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_common_rotation_cannot_hide_reversed_phase(self):
        spec, data = fixture()
        data["ports"] = [[0., -1.], [-2., 0.]]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "PASS")
        self.assertAlmostEqual(result["rotation_deg"], 90.)
        self.assertEqual(result["aligned_A"], spec["ports"])
        data["ports"][1] = [2., 0.]
        self.assertEqual(evaluate(spec, data)["status"], "REVIEW")

    def test_small_drive_and_idle_integral(self):
        spec, data = fixture(1)
        spec["ports"] = [[.1, 0]]
        data["ports"] = [[.103, 0]]
        for dataset in (spec["studio"], data):
            dataset["R_mohm"] = [[2000.]]
        self.assertIn("port magnitude", evaluate(spec, data)["summary"])
        spec, data = fixture(4)
        data["ports"][3] = [.021, 0.]
        self.assertIn("S2 port", evaluate(spec, data)["summary"])

    def test_signed_mutual_at_five_percent_and_above(self):
        spec, data = fixture()
        mat = spec["studio"]["R_mohm"]
        mat[0][1] = mat[1][0] = -1.9
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "PASS")
        self.assertAlmostEqual(float(row(result,"R P1 S1")["error_pct"]), 5.)
        mat[0][1] = mat[1][0] = 2.
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "MISS")
        self.assertEqual(result["max_error_pct"], 200.)
        self.assertIn("R S1 P1", result["missed"])

    def test_opposing_drive_projection_and_leakage(self):
        spec, data = fixture()
        spec["ports"] = data["ports"] = [[2., 0.], [-2., 0.]]
        for dataset in (spec["studio"], data):
            dataset.update(total_mW=88., whole_mW=[44.]*2,
                           pcb_mW=[40.]*2, leads_mW=[4.]*2)
        data["history_mW"] = [[i+1, 88.] for i in range(12)]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(float(row(result,"R drive/P1")["studio"]), 44.)
        self.assertEqual(float(row(result,"L drive/P1")["studio"]), 4.)
        self.assertEqual(result["matrix_mW"], 88.)

    def test_leads_and_pcb_partitions_are_diagnostic(self):
        spec, data = fixture()
        data["pcb_mW"] = [20.25, 24.75]
        data["leads_mW"] = [4.75, .25]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(row(result, "Leads S1")["result"], "DIAG")
        self.assertEqual(row(result, "PCB P1")["role"], "diagnostic")
        data["pcb_mW"] = [20., 20.]
        data["leads_mW"] = [5., 5.]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "MISS")
        self.assertEqual(result["missed"], ["PCB"])

    def test_winding_misses_despite_perfect_totals(self):
        spec, data = fixture()
        data["whole_mW"] = [23., 27.]
        data["pcb_mW"] = [20.5, 24.5]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "MISS")
        self.assertEqual(result["missed"], spec["names"])

    def test_no_division_by_zero_or_tiny_mutual(self):
        spec, data = fixture()
        data["R_mohm"][0][1] = data["R_mohm"][1][0] = 1.e-12
        mat = spec["studio"]["R_mohm"]
        mat[0][1] = mat[1][0] = 0.
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(row(result, "R P1 S1")["error_pct"], "")
        self.assertEqual(row(result, "R P1 S1")["result"], "ABS")
        mat[0][1] = mat[1][0] = .001
        self.assertEqual(evaluate(spec, data)["status"], "MISS")

    def test_history_adequacy_and_drift(self):
        spec, data = fixture()
        history = data["history_mW"]
        history[-3][1] = 48.
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "REVIEW")
        self.assertAlmostEqual(result["pass_drift_pct"], 100.*2./48.)
        history[-3][1] = 50.
        history[-1][1] = 50.01
        self.assertIn("LastAdaptive", evaluate(spec, data)["summary"])
        history[-1][1] = 50.
        spec["passes"] = 16
        self.assertIn("Expected 16", evaluate(spec, data)["summary"])
        spec["passes"] = 12
        history[2][0] = 4.
        self.assertIn("incomplete", evaluate(spec, data)["summary"])

    def test_unusable_or_missing_channels(self):
        for key in ("total_mW", "R_mohm", "L_uH", "ports", "history_mW",
                    "whole_mW", "leads_mW", "pcb_mW"):
            spec, data = fixture()
            data.pop(key)
            result = evaluate(spec, data)
            self.assertEqual(result["status"], "REVIEW", key)
            json.dumps(result, allow_nan=False)
        spec, data = fixture()
        data["whole_mW"][0] = float("nan")
        data["R_mohm"][0][1] = float("inf")
        data["leads_mW"][0] = None
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "REVIEW")
        json.dumps(result, allow_nan=False)
        self.assertEqual(row(result,"Leads")["result"], "N/A")

    def test_negative_loss_power_balance_and_external_flags(self):
        spec, data = fixture()
        data["R_mohm"][0][0] = 30.
        data["leads_mW"] = [-.1, 5.1]
        data["flags"] = ["Wrong setup"]
        result = evaluate(spec,data)
        self.assertEqual(result["status"], "REVIEW")
        self.assertIn("Wrong setup", result["issues"])
        self.assertIn("matrix power", result["summary"])
        self.assertIn("negative loss", result["summary"])
        self.assertIn("PCB plus leads vs winding", result["summary"])

    def test_matrix_reciprocity_and_whole_matrix_passivity(self):
        spec, data = fixture(4)
        data["R_mohm"][2][3] = -3.
        # Every 2x2 principal minor is positive, but the full matrix is indefinite.
        data["L_uH"] = [[1. if i == j else -.4 for i in range(4)] for j in range(4)]
        result = evaluate(spec, data)
        self.assertEqual(result["status"], "REVIEW")
        self.assertIn("reciprocity", result["summary"])
        self.assertIn("passivity", result["summary"])


if __name__ == "__main__":
    unittest.main()
