"""Offline checks for the optional open-secondary HFSS one-port drivers."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock, patch


HF = runpy.run_path(str(Path(__file__).resolve().parent / "maxwell_tests" / "rlc_validation" / "_hfss.py"))


class HfssOnePortTests(unittest.TestCase):
    def setUp(self):
        self.desktop = MagicMock()
        self.design = self.desktop.GetActiveProject.return_value.GetActiveDesign.return_value
        self.design.GetDesignType.return_value = "HFSS"
        self.design.GetName.return_value = HF["DESIGN"]
        self.design.GetSolutionType.return_value = "HFSS Modal Network"
        self.module = self.design.GetModule.return_value
        self.module.GetExcitations.return_value = ["1", "Lumped Port"]
        self.module.GetSweeps.return_value = ["Check500", "Wide"]
        self.module.GetAvailableReportTypes.return_value = ["Modal Solution Data", "Fields"]
        self.module.GetSolutionDataPerVariation.side_effect = self.read
        self.center = 1545000
        self.grids = {"Check500": [500000, 550000], "Wide": list(range(600000, 2500001, 50000)),
                      "Fine": list(range(self.center-10000, self.center+10001, 500))}

    def read(self, category, solution, context, selection, exprs):
        freq = self.grids[solution.split(" : ")[1]]
        # Passive one-port with Im(Y) crossing through zero at the test center.
        y = [1.e-6 + 1.e-9j*(f-self.center) for f in freq]
        s = [(1.-1000.*v)/(1.+1000.*v) for v in y]
        data = MagicMock()
        data.GetSweepValues.return_value = freq
        data.GetRealDataValues.return_value = [v.real for v in s]
        data.GetImagDataValues.return_value = [v.imag for v in s]
        return [data]

    def test_refinement_and_export_share_one_grid(self):
        self.design.GetSolutionType.return_value = "DrivenModal"
        self.module.GetExcitations.return_value = ["1:1", "LumpedPort"]
        mid = HF["refine"](self.desktop)
        self.assertEqual(mid, self.center)
        args = self.module.InsertFrequencySweep.call_args.args[1]
        self.assertEqual(args[args.index("RangeStart:=")+1], "1535000Hz")
        self.assertEqual(args[args.index("RangeEnd:=")+1], "1555000Hz")
        self.assertEqual(args[args.index("RangeStep:=")+1], "500Hz")
        self.assertEqual(len(HF["_response"](self.module, "Fine", mid)), 41)
        self.design.Analyze.assert_not_called()

    def test_mismatched_solver_or_port_stops_before_refinement(self):
        for solver in ("HFSS Terminal Network", "HFSS Modal Composite", "Eigenmode"):
            self.design.GetSolutionType.return_value = solver
            with self.assertRaisesRegex(ValueError, "Driven Modal"):
                HF["refine"](self.desktop)
        self.design.GetSolutionType.return_value = "HFSS Modal Network"
        for exc in ([], ["1", "Wave Port"], ["2", "Lumped Port"],
                    ["1", "Lumped Port", "2", "Lumped Port"]):
            self.module.GetExcitations.return_value = exc
            with self.assertRaisesRegex(ValueError, "lumped port"):
                HF["refine"](self.desktop)
        self.module.InsertFrequencySweep.assert_not_called()

    def test_alternate_modal_category_never_used_for_fields(self):
        self.module.GetAvailableReportTypes.return_value = ["Modal S Parameters", "Fields"]
        HF["_response"](self.module, "Check500")
        query = self.module.GetSolutionDataPerVariation
        self.assertEqual(query.call_args.args[0], "Modal S Parameters")
        HF["_data"](self.module, "Check500", "Loss", field=True)
        self.assertEqual(query.call_args.args[0], "Fields")
        self.module.GetAvailableReportTypes.side_effect = AttributeError()
        HF["_response"](self.module, "Check500")
        self.assertEqual(query.call_args.args[0], "Modal Solution Data")

    def test_reject_changed_fine_grids(self):
        valid = self.grids["Fine"]
        for bad in (valid[:-1], [v+500 for v in valid], valid[:1]+[valid[1]+1]+valid[2:]):
            self.grids["Fine"] = bad
            with self.assertRaisesRegex(ValueError, "frequency grid"):
                HF["_response"](self.module, "Fine", self.center)

    def test_partial_fine_export_retains_complete_coarse_sweeps(self):
        self.grids["Fine"].pop()
        self.module.GetSweeps.return_value.append("Fine")
        with tempfile.TemporaryDirectory() as folder, patch.dict(HF["export"].__globals__, _fields=MagicMock()):
            output = HF["export"](self.desktop, folder)
            self.assertEqual(len(Path(output).read_text().splitlines()), 42)
            summary = (Path(folder) / "hfss_summary.txt").read_text()
            self.assertIn("Incomplete Fine sweep", summary)
            self.assertNotIn("Fine highest sampled", summary)
