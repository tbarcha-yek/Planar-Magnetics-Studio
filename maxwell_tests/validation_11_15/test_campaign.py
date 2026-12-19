"""Campaign-level checks, using synthetic readbacks. No active AEDT required."""
import csv
import json
import shutil
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock

HERE = Path(__file__).resolve().parent
driver = runpy.run_path(str(HERE / "campaign_driver.py"))
e = driver["E"]
settings = driver["load"](str(HERE / "settings.json"))


class Targets(unittest.TestCase):
    def test_all_presets(self):
        for n in range(11,16):
            for mesh in ("standard","fine"):
                for mode in ("fixed","free"):
                    for drive in driver["ORDER"]:
                        spec = driver["config"](n,dict(settings,drive=drive,mesh=mesh,rz_split=mode))
                        driver["verify"](json.loads(json.dumps(spec)))
                        self.assertEqual(spec["fixed"],mode=="fixed" and n<13)
                        self.assertEqual(spec["target"] is None,n>13)
                        d = spec["studio"].copy()
                        if n==15:
                            d["ports"] = spec["ports"]
                            self.assertAlmostEqual(d["total_mW"],d["pcb_mW"]+d["leads_mW"])
                        else:
                            self.assertAlmostEqual(d["total_mW"],sum(d["foil_mW"]))
                        before = d["primary_mW"]
                        check = e["evaluate"](spec,d,spec["target"])
                        self.assertAlmostEqual(d["primary_mW"],before)
                        self.assertEqual(check["issues"],[])

    def test_sign_and_rotation(self):
        spec = driver["config"](12,dict(settings,drive="Q"))
        raw = [complex(*v)*1j for v in spec["currents"]]
        data = spec["target"].copy()
        data.update(currents=e["pairs"](raw))
        test = e["evaluate"](spec,data,spec["target"])
        self.assertAlmostEqual(test["phasors"]["rotation_deg"],-90.)
        self.assertLess(test["phasors"]["max_foil_delta_A"],1.e-7)
        for bad in (raw[:3]+[-raw[3]]+raw[4:], [i.conjugate() for i in raw],
                    [i*.707 for i in raw], [0j]*11):
            data["currents"] = e["pairs"](bad)
            self.assertTrue(e["evaluate"](spec,data,spec["target"])["issues"])
        data["currents"] = None
        self.assertTrue(e["evaluate"](spec,data,None)["issues"])

    def test_no_silent_bad_data(self):
        spec = driver["config"](11,settings)
        for bad in (dict(drive="SP"),dict(rz_split="no"),dict(series="../tmp"),
                    dict(mesh="ultra"),dict(other="bad")):
            with self.assertRaises(ValueError):
                driver["config"](11,dict(settings,**bad))
        for change in (dict(total_mW=float("nan")), dict(foil_mW=[1.]*10),
                       dict(currents=[[1.,float("inf")]]*11)):
            with self.assertRaises(ValueError):
                e["evaluate"](spec,dict(spec["target"],**change),None)

    def test_loss_weight(self):
        notes = []
        d = Mock()
        node = d.GetChildObject().GetChildObject()
        node.GetPropNames.return_value = ["Frequency"]
        self.assertIsNone(driver["check_weight"](d,{"experiment":14},notes.append))
        node.GetPropNames.return_value = ["Loss Adaptive Control"]
        node.GetPropValue.return_value = "0.5"
        self.assertEqual(driver["check_weight"](d,{"experiment":14},notes.append),.5)
        self.assertIn("REVIEW",notes[-1])

    def test_quadrature_is_independent(self):
        heat = dict(S=3.,P=15.,OPP=16.,Q=33.75)
        mat = e["matrix"](heat)
        self.assertEqual(mat["R_mohm"],[[30.,7.1],[7.1,6.]])
        self.assertEqual(mat["issues"],[])
        self.assertTrue(e["matrix"](dict(heat,Q=25.))["issues"])
        self.assertTrue(e["matrix"](dict(heat,OPP=40.))["issues"])
        self.assertEqual(e["extremes"]([[2.,0],[0,1.]],[[1.,0],[0,2.]]),[-50,100])

    def test_control_numbers(self):
        expected = {"air":(3.21132930,8.36219884),"closed":(3.10098861,9.54953090)}
        ref = driver["load"](str(HERE / "reference.json"))
        for tag,(total,depth) in expected.items():
            c = ref[tag]["cases"]
            self.assertAlmostEqual(c["S"]["total_mW"],total,places=6)
            self.assertAlmostEqual(c["S"]["sample_depth_uW"][0],depth,places=5)
            for row in c.values():
                self.assertTrue(all(0 < a < b for a,b in zip(row["sample_depth_uW"],row["sampled_uW"])))
            m = e["matrix"]({k:v["total_mW"] for k,v in c.items()},ref[tag]["R_mohm"])
            self.assertLess(max(map(abs,m["matrix_error_range_pct"])),.0001)
            self.assertLess(abs(m["Q_error_pct"]),.001)


class Launcher(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        for f in ("settings.json","reference.json","studio.json","studio_7_28_1.json",
                  "evaluate.py","campaign_driver.py"):
            shutil.copy(HERE/f,self.root/f)
        script = str(self.root/"campaign_driver.py")
        self.run_case = runpy.run_path(script)["run"]
        self.desktop = Mock()
        p = self.p = self.desktop.NewProject.return_value
        self.desktop.GetActiveProject.return_value = p
        self.d = p.GetActiveDesign.return_value
        p.SaveAs.side_effect = self.save
        self.d.ValidateDesign.return_value = 1
        self.d.GetName.return_value = "wrong"
        p.SetActiveDesign.side_effect = lambda n: setattr(self.d.GetName,"return_value",n)
        def fake(*args):
            return self.d
        def read(design,path,log,spec):
            if spec["target"]:
                return dict(spec["target"],depth_uW=spec["target"]["sample_depth_uW"])
            return dict(spec["studio"],ports=spec["ports"])
        self.run_case.__globals__["module"] = lambda name: dict(build=fake,read=read)

    def save(self,path,overwrite):
        self.assertFalse(overwrite)
        self.p.GetPath.return_value = str(Path(path).parent)
        self.p.GetName.return_value = Path(path).stem
        Path(path).touch(exist_ok=False)

    def build(self,n,**options):
        (self.root/"settings.json").write_text(json.dumps(dict(settings,**options)))
        return Path(self.run_case(self.desktop,n))

    def read(self):
        return Path(self.run_case(self.desktop,"read"))

    def test_partial_read_identifies_missing_channels_without_losing_heat(self):
        self.build(11)
        def partial(design, path, log, spec):
            return dict(total_mW=spec["target"]["total_mW"],
                        foil_mW=spec["target"]["foil_mW"], foil_source="OhmicLoss RZIntegrate",
                        currents=None, depth_uW=None)
        self.run_case.__globals__["module"] = lambda name: dict(read=partial)
        out = self.read()
        summary = out.read_text()
        self.assertIn("OhmicLoss RZIntegrate", summary)
        self.assertIn("Maxwell vs RZ   Largest foil loss difference L01  +0.000%", summary)
        self.assertIn("Studio vs Maxwell   Largest foil loss difference L06  +0.459%", summary)
        self.assertIn("Foil currents   unavailable", summary)
        self.assertIn("REVIEW Six-slice depth unavailable", summary)
        self.assertIn("REVIEW Current integrals unavailable", summary)
        self.assertEqual(self.desktop.AddMessage.call_args.args[2], 1)
        self.assertIn("run.log", self.desktop.AddMessage.call_args.args[3])
        self.assertTrue((out.parent/"foils.csv").is_file())
        self.d.Analyze.assert_not_called()

    def test_sweep_and_immutable_reads(self):
        for n in range(11,16):
            for k in ("S","Q","OPP","P"):
                path = self.build(n,drive=k)
                (self.root/"settings.json").write_text("{}")
                out = self.read()
                self.assertEqual(out.parents[1],path.parent)
                self.assertTrue(out.is_file())
                record = json.loads((out.parent/"result.json").read_text())
                self.assertEqual(record["case"]["drive"],k)
                self.assertEqual(record["checks"]["issues"],[])
                self.assertIn("Studio vs Maxwell",out.read_text())
                self.assertEqual((out.parent/"matrix.json").is_file(),k=="P")
                if n<15:
                    with open(out.parent/"foils.csv") as f:
                        rows = list(csv.reader(f))
                    self.assertEqual(len(rows),12)
                    self.assertEqual(len(set(map(len,rows))),1)
            m = json.loads((out.parent/"matrix.json").read_text())
            self.assertFalse(m["issues"])
            self.assertEqual("studio_vs_maxwell_range_pct" in m,n>=13)
        two = self.read()
        self.assertNotEqual(out,two)
        self.assertTrue(out.is_file())
        self.p.AnalyzeAll.assert_not_called()
        self.d.Analyze.assert_not_called()

    def test_no_matrix_between_meshes_modes_or_series(self):
        for k in ("S","P","Q"):
            self.build(11,drive=k)
            self.read()
        for change in (dict(mesh="fine"),dict(rz_split="free"),dict(series="B")):
            self.build(11,drive="OPP",**change)
            self.assertFalse((self.read().parent/"matrix.json").exists())

    def test_old_cases_remain_verifiable_and_use_one_prediction_table(self):
        # Deliberately distinguish new board targets from the archived ones.
        table = self.root/"studio.json"
        rows = json.loads(table.read_text())
        for row in rows["board"].values():
            for key in row:
                if key.endswith("_mW"):
                    row[key] *= 1.02
        table.write_text(json.dumps(rows))
        for drive in ("S","P","OPP","Q"):
            path = self.build(15,drive=drive).parent/"case.json"
            if drive in ("S","Q"):
                old = driver["config"](15,dict(settings,drive=drive),driver["LEGACY_REVISION"])
                path.write_text(json.dumps(old))
            original = path.read_bytes()
            out = self.read()
            self.assertEqual(path.read_bytes(),original)
            record = json.loads((out.parent/"result.json").read_text())
            self.assertEqual(record["case"],json.loads(original))
            self.assertEqual(record["studio"],rows["board"][drive])
            self.assertIn(record["studio_version"],out.read_text())
        self.assertIn("7.28.1",out.read_text())
        self.assertIn("%.7f" % rows["board"]["Q"]["pcb_mW"], out.read_text())
        matrix = json.loads((out.parent/"matrix.json").read_text())
        self.assertEqual(matrix["studio_version"],record["studio_version"])
        self.assertEqual(matrix["studio_R_mohm"],
                         e["matrix"]({k:v["total_mW"] for k,v in rows["board"].items()})["R_mohm"])
        old["studio"]["total_mW"] += .01
        path.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            self.read()

    def test_reject_unversioned_table_and_unknown_case_revision(self):
        spec = driver["config"](15,settings)
        with self.assertRaisesRegex(ValueError, "revision"):
            driver["verify"](dict(spec,revision="unknown"))
        shutil.copy(self.root/"studio_7_28_1.json",self.root/"studio.json")
        with self.assertRaisesRegex(ValueError, "studio.json"):
            self.build(15)

    def test_unrelated_or_invalid_project(self):
        path = self.build(11)
        with self.assertRaises(ValueError):
            self.run_case(self.desktop,"probe")
        self.d.GetName.return_value = "Foil_Circuit"
        with self.assertRaises(ValueError):
            self.read()
        (path.parent/"case.json").unlink()
        with self.assertRaises(ValueError):
            self.read()
        self.d.ValidateDesign.return_value = 0
        self.desktop.GetMessages.return_value = []
        with self.assertRaises(RuntimeError):
            self.build(12)
        self.assertFalse((Path(self.p.GetPath())/"case.json").exists())
