"""Exercise the real 04 queue, r4 campaign, scoring and 06 adapter without AEDT."""
import csv
import io
import json
from pathlib import Path
import runpy
import shutil
import unittest
from zipfile import ZipFile

try:
    from . import test_overnight
except ImportError:
    import test_overnight

HERE = Path(__file__).resolve().parent
SCRIPT = "06_run_mesh_study.py"
JOBS = [(e, code) for e in range(6, 11) for code in ("X01","X02")]


class MeshQueue(unittest.TestCase):
    def setUp(self):
        # Reuse the desktop/ownership simulator used to qualify the original queue.
        sim = self.sim = test_overnight.Overnight()
        sim.setUp()
        self.addCleanup(sim.doCleanups)
        self.kit = sim.folder
        shutil.copy2(HERE/SCRIPT,self.kit/SCRIPT)
        self.out = sim.root.parent/"mesh_06_10"
        self.stop = self.kit/"STOP.txt"
        self.settings = sim.settings.read_bytes()
        self.run = runpy.run_path(str(self.kit/SCRIPT))["run"]
        # Only the native build and fields calls are replaced.
        self.run.__globals__.update(build_control=self.build, build_pcb=self.build,
            read_control=self.measure, read_pcb=self.measure,
            interface_seed=lambda *args: [11,12,13,14])
        self.faults = {}
        self.reads = []
        self.builds = []

    def build(self,p,s,*args):
        job = s["experiment"],s["case"]
        self.builds.append(job)
        fault = self.faults.get(job)
        self.sim.faults[s["case"],"OPP"] = fault
        p.configure(s)
        d = p.GetActiveDesign()
        node = d.GetChildObject.return_value.GetChildObject.return_value
        node.GetPropNames.return_value = [] if fault=="hidden" else ["Solver/Loss Adaptive Control"]
        node.GetPropValue.return_value = .5 if fault=="wrong" else s["weight"]
        def export(setup, variation, path, *rest):
            self.assertEqual((setup,variation),("Setup1",""))
            Path(path).write_text("mock export")
        d.ExportConvergence.side_effect = d.ExportMeshStats.side_effect = export
        return d

    def measure(self,d,s,*args):
        job = e,code = s["experiment"],s["case"]
        self.assertTrue(self.sim.active.saved)
        self.assertEqual(d.GetName(),s["design"])
        self.reads.append(job)
        fault = self.faults.get(job)
        if fault=="stop":
            self.stop.touch()
        if fault=="read":
            raise RuntimeError("No field data")
        if e<9:
            gain = 1.012 if fault=="shift" else 1.
            data = dict(currents=s["currents"],foil_mW=[gain*x for x in s["foil_mW"]],
                        total_mW=gain*s["total_mW"],heat_source=["simulated"]*8,
                        loss_weight=s["weight"])
        else:
            data = dict(s["studio"],ports=s["ports"],slab_mW=[.3]*8)
            if fault=="miss":
                data["L_uH"] = [[v*1.2 for v in r] for r in data["L_uH"]]
            if fault=="bad_slice":
                data["slab_mW"][3] = data["total_mW"]
            if fault=="empty_slice":
                data["slab_mW"][3] = 0
        data.update(flags=[],history_mW=[[n+1,data["total_mW"]] for n in range(s["passes"])])
        if fault=="drift":
            data["history_mW"][-2][1] *= 1.02
        return data

    def baseline(self,code,weight=0.):
        c = runpy.run_path(str(self.kit/"campaign.py"))
        spec = c["request"](code,"OPP","A",12)
        name = code+"_OPP_12345678"
        root = self.sim.root/name
        folder = root/"read_test"
        folder.mkdir(parents=True)
        c["save"](root/"case.json",spec)
        data = dict(spec["studio"],ports=spec["ports"],flags=[],loss_weight=weight,
                    history_mW=[[n+1,spec["studio"]["total_mW"]] for n in range(12)])
        c["save"](folder/"result.json",dict(data=data,spec=spec,project=name,
                                          folder=folder.name,time=1.))
        (folder/"mesh.ms").write_text("earlier mesh")
        return folder

    def batch(self):
        self.builds.clear()
        self.reads.clear()
        self.sim.events.clear()
        self.assertEqual(self.run(self.sim.desktop),str(self.out))
        self.sim.user.Save.assert_not_called()
        self.sim.user.GetActiveDesign.return_value.Analyze.assert_not_called()
        self.sim.desktop.CloseProject.assert_not_called()
        self.sim.desktop.OpenProject.assert_not_called()
        self.assertEqual(self.sim.settings.read_bytes(),self.settings)
        with ZipFile(self.out/"reports.zip") as z:
            self.assertIsNone(z.testzip())
            files = self.files = {n:z.read(n) for n in z.namelist()}
            self.assertFalse(any(n.endswith((".log",".aedt","result.json","case.json")) for n in files))
        lines = files["status.csv"].decode()
        self.assertEqual((self.out/"status.csv").read_text(),lines)
        rows = list(csv.DictReader(io.StringIO(lines)))
        self.assertEqual([r["job"] for r in rows],["E%02d_%s"%j for j in JOBS])
        self.overview = files["overview.txt"].decode()
        self.changes = list(csv.DictReader(io.StringIO(files["comparisons.csv"].decode())))
        return rows

    def test_ten_solves_two_existing_baselines_restart_and_archive(self):
        base = self.baseline("X01",None)
        self.baseline("X02")
        raw = (base/"result.json").read_bytes()
        self.faults = {(9,"X02"):"miss",(7,"X01"):"shift"}
        rows = self.batch()
        self.assertEqual(self.builds,JOBS)
        self.assertEqual(self.reads,JOBS)
        self.assertEqual([r["status"] for r in rows],["READ"]*10,self.overview)
        self.assertEqual([a for a,b in self.sim.events],["build","solve","save","close"]*10)
        self.assertEqual(set(self.sim.open),{"UserProject"})
        self.assertIn("X01   REFINE",self.overview)
        self.assertIn("X02   BELOW 1%",self.overview)
        self.assertIn("weight unknown",self.overview)
        self.assertIn("MISS",self.overview)
        self.assertEqual(self.files["p12_X01/mesh.ms"],b"earlier mesh")
        self.assertIn("E08_X02/foils.csv",self.files)
        self.assertIn("E10_X02/native_matrix.csv",self.files)
        self.assertIn("E09_X01/ports.csv",self.files)
        self.assertIn("E10_X01/slices.csv",self.files)
        self.assertIn("E06_X02/setup.conv",self.files)
        self.assertEqual(self.files["E10_X01/mesh.ms"],b"mock export")
        self.assertTrue(any(r["metric"]=="L08_slice_mW" and r["case"]=="X02" and
                            r["base"]=="E09" and r["test"]=="E10" for r in self.changes))
        self.assertFalse(any(r["base"]=="E08" and r["test"]=="E09" for r in self.changes))
        self.assertEqual([r["action"] for r in self.batch()],["SKIP"]*10)
        self.assertFalse(self.builds)
        self.assertEqual((base/"result.json").read_bytes(),raw)
        self.assertIn("E08_X02/foils.csv",self.files)

    def test_stop_lock_resume_and_missing_baseline(self):
        self.stop.touch()
        self.assertIsNone(self.run(self.sim.desktop))
        self.assertFalse(self.out.exists())
        self.stop.unlink()
        runner = runpy.run_path(str(self.kit/"04_run_overnight.py"))
        with runner["queue_lock"](str(self.kit/"overnight.lock")):
            with self.assertRaises(RuntimeError):
                self.run(self.sim.desktop)
        self.faults[(6,"X02")]="stop"
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows],["READ"]*2+["PENDING"]*8)
        self.assertIn("STOPPED",self.overview)
        self.stop.unlink()
        rows = self.batch()
        self.assertEqual(self.builds,JOBS[2:])
        self.assertIn("Missing usable",self.overview)
        self.assertFalse(any(r["base"]=="overnight p12" for r in self.changes))
        self.assertEqual([r["status"] for r in rows],["READ"]*10)

    def test_no_retry_in_run_and_no_grade_from_unknown_weight_or_bad_cut(self):
        self.faults = dict(zip(JOBS,["invalid","solve","save","read","drift",None,
                                     "bad_slice","empty_slice","wrong","hidden"]))
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows],["ERROR"]*4+["REVIEW","READ",
                          "REVIEW","REVIEW","ERROR","REVIEW"],self.overview)
        self.assertEqual(sum(action=="solve" for action,_ in self.sim.events),8)
        self.assertIn(rows[1]["project"],self.sim.open)
        self.assertIn(rows[2]["project"],self.sim.open)
        self.assertIn("INCOMPLETE",self.overview)
        self.assertIn("Cannot verify loss control",rows[-1]["detail"])
        self.assertNotIn("E10_X01/summary.txt",self.files)
        self.faults.clear()
        self.assertEqual([r["status"] for r in self.batch()],["READ"]*10)
        self.assertEqual(self.builds,JOBS[:5]+JOBS[6:])

    def test_recompute_grade_and_reject_changed_provenance_or_nonfinite_data(self):
        rows = self.batch()
        for i in range(4):
            row = rows[i]
            path = self.out/row["job"]/row["project"]/row["read_folder"]/"result.json"
            rec = json.loads(path.read_text())
            if i==0:
                rec["data"]["foil_mW"][7] = float("nan")
            if i==1:
                rec["spec"]["experiment"]=8
            if i==2:
                rec["data"]["currents"][3] = [-1.,0.]
                rec["status"]="READ"
            if i==3:
                rec["project"]="other"
            path.write_text(json.dumps(rec))
        self.batch()
        self.assertEqual(self.builds,JOBS[:4])

    def test_changed_geometry_prevents_only_affected_builds(self):
        (self.kit/"cases"/"X01"/"geometry.py").write_text("raise AssertionError")
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows],["ERROR","READ"]*5)
        self.assertEqual(self.builds,JOBS[1::2])
        self.assertTrue(all(r["action"]=="INPUTS" for r in rows[::2]))


if __name__=="__main__":
    unittest.main()
