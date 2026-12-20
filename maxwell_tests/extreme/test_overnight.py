"""Offline batch integration. Use the real campaign, score, queue, reports and paths."""
import csv
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SCREEN = [("X01", "OPP"), ("X02", "OPP"), ("X01", "P"), ("X03", "P"),
          ("X04", "OPP"), ("X08", "OPP"), ("X05", "MIX"), ("X06", "P"), ("X07", "P")]

# Replace only the native geometry and field calls in a private copy of the kit.
STUB = """
def build(project, design, spec, geom, log):
    project.configure(spec)

def read(d, spec, geom, log):
    return d.measure(spec)
"""


class Overnight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="PM batch ")
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("04_run_overnight.py", "campaign.py", "catalog.json", "settings.json",
                     "score.py", "crosscheck.py", "native_fields.py"):
            shutil.copy2(HERE/name, self.folder/name)
        shutil.copytree(HERE/"cases", self.folder/"cases")
        (self.folder/"native.py").write_text(STUB)
        self.settings = self.folder/"settings.json"
        self.root = self.folder/"runs"/"series_A"/"p12"
        self.events = []
        self.faults = {}
        self.responses = {}
        self.no_analyze = set()
        self.user = MagicMock()
        self.user.GetName.return_value = "UserProject"
        self.user.GetPath.return_value = str(self.folder)
        self.open = {"UserProject": self.user}
        self.active = self.user
        desktop = self.desktop = MagicMock()
        desktop.NewProject.side_effect = self.new
        desktop.GetActiveProject.side_effect = lambda: self.active
        desktop.SetActiveProject.side_effect = self.activate
        desktop.GetProjectList.side_effect = lambda: list(self.open)
        desktop.GetMessages.return_value = []
        desktop.AreThereSimulationsRunning.return_value = False
        desktop.CloseProjectNoForce.side_effect = self.close

    def activate(self, name):
        self.active = self.open[name]
        return self.active

    def new(self):
        self.active = p = MagicMock()
        d = p.GetActiveDesign.return_value
        p.SetActiveDesign.return_value = d

        def save_as(path, overwrite):
            file = Path(path)
            self.assertFalse(overwrite)
            file.touch(exist_ok=False)
            self.assertNotIn(file.stem, self.open)
            self.open[file.stem] = p
            p.GetPath.return_value = str(file.parent)
            p.GetName.return_value = file.stem

        def configure(spec):
            key = p.key = (spec["case"], spec["drive"])
            self.events.append(("build", key))
            d.GetName.return_value = spec["design"]
            d.ValidateDesign.return_value = int(self.faults.get(key) != "invalid")
            if key in self.no_analyze:
                del d.Analyze
                d.AnalyzeAll.side_effect = lambda: analyze("Setup1")

        def analyze(setup):
            self.events.append(("solve", p.key))
            self.assertEqual(setup, "Setup1")
            if self.faults.get(p.key) == "solve":
                raise RuntimeError("Synthetic solver exception")
            if self.faults.get(p.key) == "message":
                self.desktop.GetMessages.return_value = ["Error during Setup1"]
            p.solved = True
            return self.responses.get(p.key, 0)

        def save():
            if p.solved and not p.saved:
                if self.faults.get(p.key) == "save":
                    return False
                p.saved = True
                self.events.append(("save", p.key))

        def measure(spec):
            self.assertTrue(p.saved, "Expected a saved solve before field extraction")
            self.assertEqual(p.key, (spec["case"], spec["drive"]))
            self.events.append(("read", p.key))
            fault = self.faults.get(p.key)
            if fault == "read":
                raise RuntimeError("Synthetic field read failure")
            if fault == "stop":
                (self.folder/"STOP.txt").touch()
            data = dict(spec["studio"], ports=spec["ports"], loss_weight=0., flags=[],
                        history_mW=[[i+1, spec["studio"]["total_mW"]] for i in range(spec["passes"])])
            if fault == "review":
                data["history_mW"].pop()
            if fault == "miss":
                data["L_uH"] = [[v*1.2 for v in row] for row in data["L_uH"]]
            return data

        p.solved = p.saved = False
        p.SaveAs.side_effect = save_as
        p.configure.side_effect = configure
        p.Save.side_effect = save
        d.Analyze.side_effect = analyze
        d.measure.side_effect = measure
        return p

    def close(self, name):
        p = self.open.pop(name)
        self.events.append(("close", p.key))
        if p is self.active:
            self.active = self.user

    def batch(self, root=None):
        report = (root or self.root)/"overnight"
        self.events = []
        runpy.run_path(str(self.folder/"04_run_overnight.py"))["run"](self.desktop)
        self.assertIn("UserProject", self.open)
        self.user.Save.assert_not_called()
        self.user.GetActiveDesign.return_value.Analyze.assert_not_called()
        self.desktop.CloseProject.assert_not_called()
        self.desktop.OpenProject.assert_not_called()
        self.assertTrue((report/"overview.txt").is_file())
        with (report/"status.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([(r["case"], r["drive"]) for r in rows], SCREEN)
        return rows

    def test_all_nine_and_noop_restart(self):
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows], ["PASS"]*9)
        self.assertEqual(self.events, [(stage, k) for k in SCREEN
                                      for stage in ("build", "solve", "save", "read", "close")])
        self.assertEqual(list(self.open), ["UserProject"])
        report = self.root/"overnight"
        with ZipFile(report/"reports.zip") as z:
            self.assertIsNone(z.testzip())
            for filename in ("overview.txt", "status.csv"):
                name, = [n for n in z.namelist() if Path(n).name == filename and "read_" not in n]
                self.assertEqual(z.read(name), (report/filename).read_bytes())
            self.assertFalse(any(".aedt" in n for n in z.namelist()))
        reads = {f: f.read_bytes() for f in self.root.glob("*/read_*/result.json")}
        self.assertEqual(len(reads), 9)
        for path in reads:
            for name in ("summary.txt", "comparison.csv", "native_matrix.csv", "solid_loss_by_pass.csv"):
                self.assertTrue((path.parent/name).is_file())
        self.assertEqual([r["action"] for r in self.batch()], ["SKIP"]*9)
        self.assertEqual(self.events, [])
        self.assertEqual(reads, {f: f.read_bytes() for f in self.root.glob("*/read_*/result.json")})

    def test_failures_do_not_block_and_only_unusable_reads_retry(self):
        self.faults = dict(zip(SCREEN, ["miss", "invalid", "solve", "read", "review"]))
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows],
                         ["MISS", "ERROR", "ERROR", "ERROR", "REVIEW"] + ["PASS"]*4)
        self.assertNotIn(("solve", SCREEN[1]), self.events)
        self.assertNotIn(("read", SCREEN[2]), self.events)
        self.assertEqual([key for event, key in self.events if event == "build"], SCREEN)
        saved = {f: f.read_bytes() for f in self.root.glob("*/read_*/result.json")}
        self.faults.clear()
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows], ["MISS"] + ["PASS"]*8)
        self.assertEqual([key for event, key in self.events if event == "build"], SCREEN[1:5])
        self.assertTrue(all(f.read_bytes() == data for f, data in saved.items()))

    def test_manual_result_and_independent_mesh_series(self):
        manual = runpy.run_path(str(self.folder/"campaign.py"))["run"]
        manual(self.desktop, "next")
        self.active.GetActiveDesign().Analyze("Setup1")
        self.active.Save()
        old = self.active.GetName()
        saved = Path(manual(self.desktop, "read"))
        original = saved.read_bytes()
        rows = self.batch()
        self.assertEqual(rows[0]["action"], "SKIP")
        self.assertEqual([k for event, k in self.events if event == "solve"], SCREEN[1:])
        for series, passes in [("A", 16), ("B", 12)]:
            cfg = dict(json.loads(self.settings.read_text()), series=series, passes=passes)
            self.settings.write_text(json.dumps(cfg))
            root = self.folder/"runs"/("series_"+series)/("p%d"%passes)
            self.batch(root)
            self.assertEqual([k for event, k in self.events if event == "solve"], SCREEN)
        self.assertIn(old, self.open)
        self.assertEqual(original, saved.read_bytes())

    def test_stop_between_runs_and_resume_with_older_design_api(self):
        self.faults[SCREEN[0]] = "stop"
        self.no_analyze.add(SCREEN[0])
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows], ["PASS"] + ["PENDING"]*8)
        self.assertEqual([k for event, k in self.events if event == "solve"], SCREEN[:1])
        (self.folder/"STOP.txt").unlink(missing_ok=True)
        self.assertEqual([r["status"] for r in self.batch()], ["PASS"]*9)
        self.assertEqual([k for event, k in self.events if event == "solve"], SCREEN[1:])

    def test_unsuccessful_analysis_returns_do_not_start_extraction(self):
        self.responses = dict(zip(SCREEN, [None, False, 2, True]))
        self.responses[SCREEN[6]] = 1
        self.faults[SCREEN[4]] = "message"
        self.faults[SCREEN[5]] = "save"
        rows = self.batch()
        failed = (1, 2, 4, 5, 6)
        self.assertEqual([r["status"] for r in rows],
                         ["ERROR" if i in failed else "PASS" for i in range(9)])
        for i in failed:
            self.assertNotIn(("read", SCREEN[i]), self.events)
        self.assertIn(rows[5]["project"], self.open)
        self.assertIn("Error during Setup1", rows[4]["detail"])

    def test_overlap_guard_and_preexisting_stop_file(self):
        overnight = runpy.run_path(str(self.folder/"04_run_overnight.py"))
        with overnight["queue_lock"](str(self.folder/"overnight.lock")):
            with self.assertRaises(RuntimeError):
                overnight["run"](self.desktop)
        (self.folder/"STOP.txt").touch()
        self.assertEqual([r["status"] for r in self.batch()], ["PENDING"]*9)
        self.desktop.NewProject.assert_not_called()
