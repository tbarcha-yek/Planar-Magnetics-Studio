import csv
import math
from pathlib import Path
import tempfile
import unittest

from planar_magnetics_transient_results import _td_cycle_metrics, td_write_comparison


def network_trace(label, drives, steps, cycles, field=True, step_artifact=False, sec_offset=0.):
    """Analytic linear terminal model. Copper loss is the instantaneous quadratic form."""
    names = list(drives)
    position = {"P":0, "S":1, "T":2}
    r = ((.05,.011,-.003),(.011,.008,.001),(-.003,.001,.015))
    x = ((20.,7.98,-1.1),(7.98,3.2,.4),(-1.1,.4,2.))
    z = {(a,b):complex(r[position[a]][position[b]],x[position[a]][position[b]]) for a in names for b in names}
    currents = {p:complex(amp) for p,(mode,amp) in drives.items() if mode=="Current"}
    for a in names:
        if drives[a][0]=="Voltage":
            currents[a] = -sum(z[a,b]*i for b,i in currents.items())/z[a,a]
    potentials = {a:sum(i*z[a,b] for b,i in currents.items()) for a in names}
    t = [(cycles-3+k/steps)/500e3 for k in range(3*steps+1)]
    report = {p:{"V":[],"I":[]} for p in names}
    watts=[]
    for k in range(len(t)):
        w=2*math.pi*k/steps
        values = {a:i.real*math.sin(w)+i.imag*math.cos(w) for a,i in currents.items()}
        watts.append(sum(values[a]*r[position[a]][position[b]]*values[b] for a in names for b in names))
        for a in names:
            report[a]["I"].append(values[a]+(sec_offset if a=="S" and drives[a][0]=="Voltage" else 0))
            v=potentials[a]
            if step_artifact:
                v+=currents[a]*(5./steps)
            report[a]["V"].append(v.real*math.sin(w)+v.imag*math.cos(w))
    return dict(time_s=t,ports=report,copper_W=watts if field else None,copper_source="all PCB Joule")


def csv_rows(root,file):
    with (Path(root)/file).open() as source:
        return list(csv.DictReader(source))


class TransientResultsTests(unittest.TestCase):
    def test_three_winding_signed_matrix_and_independent_short(self):
        calls=[]
        def analyze(*args):
            calls.append(args)
            return network_trace(*args)
        with tempfile.TemporaryDirectory() as tmp:
            td_write_comparison(tmp,["P","S","T"],500e3,"P","S",analyze,.25,
                                steps_per_cycle=24,cycles=4,max_cycles=4)
            self.assertEqual(len(calls),14)
            self.assertTrue(any(c[0].startswith("DirectShort") and c[1]["S"]==("Voltage",0.)
                                and c[1]["T"]==("Current",0.) for c in calls))
            mat={(r["row_port"],r["column_port"]):r for r in csv_rows(tmp,"rac_matrix.csv")}
            self.assertAlmostEqual(float(mat["P","S"]["Rac_mOhm"]),11.)
            self.assertAlmostEqual(float(mat["T","P"]["Rac_mOhm"]),-3.)
            self.assertAlmostEqual(float(mat["P","P"]["Lterminal_uH"]),20e6/(math.tau*500e3))
            short={r["quantity"]:float(r["value"]) for r in csv_rows(tmp,"direct_short.csv")}
            zin=complex(.05,20.)-complex(.011,7.98)**2/complex(.008,3.2)
            self.assertAlmostEqual(short["Lsc_terminal_nH"],zin.imag*1e9/(math.tau*500e3))
            self.assertAlmostEqual(short["Rsc_copper_mOhm"],zin.real*1000)
            for key in ("Rsc_from_terminal_matrix_mOhm","Rsc_from_copper_matrix_mOhm",
                        "Rsc_from_copper_matrix_at_measured_I_mOhm"):
                self.assertAlmostEqual(short[key],short["Rsc_copper_mOhm"])
            self.assertAlmostEqual(short["Isec_peak_imag_A"],(-.25*complex(.011,7.98)/complex(.008,3.2)).imag)
            summary = (Path(tmp)/"pad_port_summary.txt").read_text()
            self.assertIn("passed periodic and time-step", summary)
            for port, reactance in (("P", 20.), ("S", 3.2), ("T", 2.)):
                self.assertIn("Lopen(%s) = %.8g uH" % (port, 1.e6*reactance/(math.tau*500e3)), summary)

    def test_open_self_inductance_flags_missing_voltage_and_time_step_disagreement(self):
        def analyze(label, drives, steps, cycles):
            traces = network_trace(label, drives, steps, cycles)
            if label.startswith("Open01") and steps == 32:
                traces["ports"]["P"]["V"] = [1.1*v for v in traces["ports"]["P"]["V"]]
            if label.startswith("Open02"):
                del traces["ports"]["S"]["V"]
            return traces
        with tempfile.TemporaryDirectory() as tmp:
            td_write_comparison(tmp, ["P","S"], 500e3, "P", None, analyze,
                                steps_per_cycle=32, cycles=4, max_cycles=4)
            summary = (Path(tmp)/"pad_port_summary.txt").read_text()
            self.assertIn("Lopen(P): time-step change", summary)
            self.assertIn("Lopen(S) = unavailable", summary)
            self.assertIn("review diagnostics", summary)

    def test_terminal_fallback_with_step_dependent_loss_is_withheld(self):
        def analyze(*args):
            return network_trace(*args,field=False,step_artifact=True)
        with tempfile.TemporaryDirectory() as tmp:
            td_write_comparison(tmp,["P"],500e3,"P",None,analyze,steps_per_cycle=32,cycles=3,max_cycles=3)
            r=csv_rows(tmp,"rac_matrix.csv")[0]
            self.assertEqual(r["Rac_mOhm"],"")
            self.assertGreater(float(r["Rterminal_mOhm"]),50.)
            self.assertIn("terminal-only copper estimate unavailable", (Path(tmp)/"pad_port_summary.txt").read_text())

    def test_stable_terminal_fallback_and_one_step_exclusion(self):
        def analyze(*args):
            return network_trace(*args,field=False)
        for refine in (True,False):
            with tempfile.TemporaryDirectory() as tmp:
                td_write_comparison(tmp,["P"],500e3,"P",None,analyze,steps_per_cycle=32,cycles=3,
                                    max_cycles=3,refine=refine)
                r=csv_rows(tmp,"rac_matrix.csv")[0]["Rac_mOhm"]
                if refine:
                    self.assertEqual(float(r),50.)
                else:
                    self.assertEqual(r,"")
                self.assertFalse((Path(tmp)/"direct_short.csv").exists())

    def test_short_dc_residue_extends_then_excludes_nonperiodic_heat(self):
        calls=[]
        def analyze(*args):
            calls.append(args[0])
            return network_trace(*args,sec_offset=.10)
        with tempfile.TemporaryDirectory() as tmp:
            td_write_comparison(tmp,["P","S"],500e3,"P","S",analyze,steps_per_cycle=32,cycles=3,
                                max_cycles=6,refine=False)
            self.assertIn("DirectShort_s32_c6",calls)
            row=csv_rows(tmp,"transient_convergence.csv")[-1]
            self.assertEqual(row["periodic"],"unsettled")
            self.assertIn("Idc",row["test"])
            short={r["quantity"]:r["value"] for r in csv_rows(tmp,"direct_short.csv")}
            self.assertNotIn("Rsc_copper_mOhm",short)
            self.assertNotIn("Lsc_terminal_nH",short)
            self.assertNotIn("Isec_peak_imag_A",short)

    def test_missing_sample_or_stop_time_refused(self):
        drives={"P":("Current",1.)}
        for channel in ("time_s","copper_W"):
            x=network_trace("",drives,32,6)
            x[channel].pop(-2)
            with self.assertRaises(ValueError):
                _td_cycle_metrics(x,drives,500e3,32,6,.005)

    def test_terminal_power_excludes_reactive_energy_drift(self):
        drives={"P":("Current",1.)}
        traces=network_trace("",drives,32,6,field=False)
        traces["magnetic_J"]=[.01+.005*t for t in traces["time_s"]]
        result=_td_cycle_metrics(traces,drives,500e3,32,6,.005)
        self.assertGreater(result["residual"],.1)
        self.assertIn("stored-energy drift",result["residual_channel"])

    def test_false_terminal_resistance_does_not_overwrite_converged_field_heat(self):
        with tempfile.TemporaryDirectory() as tmp:
            td_write_comparison(tmp,["P"],500e3,"P",None,
                                lambda *a:network_trace(*a,step_artifact=True),
                                steps_per_cycle=32,cycles=3,max_cycles=3)
            r=csv_rows(tmp,"rac_matrix.csv")[0]
            self.assertEqual(float(r["Rac_mOhm"]),50.)
            self.assertGreater(float(r["Rterminal_mOhm"]),50.)


if __name__=="__main__":
    unittest.main()
