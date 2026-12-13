"""Exercise native transient-report selection and synchronization without AEDT."""
import unittest
from unittest.mock import Mock

import planar_magnetics_transient_data as td


class ReportData:
    def __init__(self, times, samples, report):
        self.times, self.samples, self.report = times, samples, report

    def GetSweepValues(self, name, si):
        assert name == "Time" and si is True
        return self.times

    def GetRealDataValues(self, expr, si):
        assert si is True
        return self.samples

    def IsDataComplex(self, expr):
        return False

    def ReleaseData(self):
        self.report.released += 1


class Report:
    kind = "TransientAPhiFormulation"
    times = [0., 1e-7, 2e-7, 3e-7, 4e-7]

    def __init__(self):
        node = "LC1_1_PM_W01_T1"
        self.signals = {"SolidLoss": (self.times, [0, .01, .02, .03, .04]),
                        "TotalLoss": (self.times, [20] * 5),
                        "TerminalVoltage(" + node + ")": (self.times, [5, 6, 4, 3, 2]),
                        "TerminalVoltage(" + node + "_Ref)": (self.times, [5, 4, 3, 2, 1]),
                        "TerminalCurrent(" + node + ")": (self.times, [0, 1, 2, -1, -2]),
                        "TerminalCurrent(" + node + "_Ref)": (self.times, [0,-1,-2,1,2])}
        self.field_traces = {}
        self.released = 0

    def GetAvailableReportTypes(self):
        return [self.kind,"Fields"]

    def GetAllCategories(self, kind, display, solution, ctx):
        assert kind == self.kind and display == "Data Table"
        return ["Loss","Terminal Voltage","Terminal Current"]

    def GetAllQuantities(self, kind, display, solution, ctx, cat):
        if cat == "Loss":
            return [key for key in self.signals if key.endswith("Loss")]
        return [key for key in self.signals if key.startswith(cat.replace(" ","") + "(")]

    def GetSolutionDataPerVariation(self, kind, sol, ctx, families, expr):
        assert families == ["Time:=", ["All"]] and sol == "Setup1 : Transient"
        signals = self.field_traces if kind == "Fields" else self.signals
        t,v = signals[expr[0]]
        return [ReportData(t,v,self)]


class TransientReportTests(unittest.TestCase):
    def setUp(self):
        self.report = Report()
        self.fields = Mock()
        self.design = Mock()
        self.design.GetModule.side_effect = {"ReportSetup":self.report,"FieldsReporter":self.fields}.__getitem__
        self.notes = []

    def read(self):
        return td.transient_read_traces(self.design, "Setup1 : Transient", {"P1":"PM_W01"}, self.notes)

    def test_loss_and_signed_terminal_pairs_in_si(self):
        traces = self.read()
        self.assertEqual(traces["time_s"], self.report.times)
        self.assertEqual(traces["copper_W"], [0,.01,.02,.03,.04])
        self.assertEqual(traces["ports"]["P1"], {"V":[0,2,1,1,1], "I":[0,1,2,-1,-2]})
        self.assertIn("SolidLoss", traces["copper_source"])
        self.assertEqual(self.report.released,5)

    def test_trims_ports_to_saved_field_interval(self):
        del self.report.signals["SolidLoss"]
        self.report.field_traces["PM_Transient_Copper_W"] = (self.report.times[2:], [0,.12,.13])
        traces = self.read()
        self.assertEqual(traces["time_s"], self.report.times[2:])
        self.assertEqual(traces["ports"]["P1"]["I"], [2,-1,-2])
        self.assertEqual(traces["copper_W"], [0,.12,.13])
        self.fields.EnterVol.assert_called_with("AllObjects")

    def test_zero_global_and_missing_field_never_become_copper_heat(self):
        self.report.signals["SolidLoss"] = (self.report.times,[0]*5)
        self.report.field_traces["PM_Transient_Magnetic_J"] = (self.report.times, [0.,1.,0.,1.,0.])
        traces = self.read()
        self.assertIsNone(traces["copper_W"])
        self.assertIsNone(traces["copper_source"])
        self.assertEqual(traces["magnetic_J"], [0,1,0,1,0])
        self.fields.EnterScalar.assert_called_with(.5)

    def test_no_time_interpolation_or_unbalanced_or_ambiguous_contact(self):
        q = "TerminalCurrent(LC1_1_PM_W01_T1_Ref)"
        v = self.report.signals[q][1]
        self.report.signals[q] = ([0.,1e-7,2.1e-7,3e-7,4e-7],v)
        with self.assertRaisesRegex(ValueError,"shifted"):
            self.read()
        self.report.signals[q] = (self.report.times,[0]*5)
        with self.assertRaisesRegex(ValueError,"currents disagree"):
            self.read()
        catalog = {"terminalcurrent(c1_a_t1)":None, "terminalcurrent(c2_a_t1)":None}
        self.assertIsNone(td._td_contact_ids("A","terminalcurrent",catalog))

    def test_one_contact_voltage_never_becomes_floating_port_drop(self):
        del self.report.signals["TerminalVoltage(LC1_1_PM_W01_T1_Ref)"]
        result = self.read()
        self.assertNotIn("V",result["ports"]["P1"])
        self.assertIsNotNone(result["ports"]["P1"]["I"])


if __name__ == "__main__":
    unittest.main()
