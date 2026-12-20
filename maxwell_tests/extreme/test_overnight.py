"""Offline batch integration. Use the real campaign, score, queue, reports and paths."""
import csv
import io
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch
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
        log = (self.root/"overnight"/"overnight.log").read_text()
        self.assertLess(log.index("8/8 pending designs verified"), log.index("BUILD"))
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

    def test_preflight_isolates_bad_board_and_retry_preserves_other_reads(self):
        source = self.folder/"cases"/"X01"/"studio.json"
        original = source.read_bytes()
        source.write_bytes(original+b" ")
        rows = self.batch()
        for row in rows:
            if row["case"] == "X01":
                self.assertEqual((row["status"], row["action"], row["project"]),
                                 ("ERROR", "INPUTS", ""))
                self.assertIn("studio.json", row["detail"])
            else:
                self.assertEqual(row["status"], "PASS")
        self.assertEqual(self.desktop.NewProject.call_count, 7)
        source.write_bytes(original)
        self.assertEqual([r["status"] for r in self.batch()], ["PASS"]*9)
        self.assertEqual([k for e, k in self.events if e == "solve"], [SCREEN[0], SCREEN[2]])

    def test_input_error_keeps_file_and_original_message_before_newproject(self):
        original = io.open
        def broken(path, *args, **kwargs):
            if str(path).endswith("geometry.py"):
                raise TypeError("expected a character buffer object")
            return original(path, *args, **kwargs)
        with patch.object(io, "open", side_effect=broken):
            rows = self.batch()
        self.desktop.NewProject.assert_not_called()
        for row in rows:
            self.assertEqual((row["status"], row["action"]), ("ERROR", "INPUTS"))
            self.assertIn(row["case"]+"/geometry.py", row["detail"])
            self.assertIn("expected a character buffer object", row["detail"])
        self.assertFalse(list(self.root.glob("X*")))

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

    def test_postsolve_message_query_failure_does_not_discard_solution(self):
        first = SCREEN[0]
        failed_queries = []

        def messages(name, design, level):
            p = self.open[name]
            if p.key == first and p.solved:
                failed_queries.append(name)
                raise RuntimeError("Message Manager unavailable")
            return []

        self.desktop.GetMessages.side_effect = messages
        rows = self.batch()
        self.assertTrue(failed_queries)
        self.assertEqual([e for e, k in self.events if k == first],
                         ["build", "solve", "save", "read", "close"])
        self.assertTrue((self.root/rows[0]["project"]/rows[0]["read_folder"]/"result.json").exists())
        self.assertEqual([r["status"] for r in rows[1:]], ["PASS"]*8)

    def test_reported_solver_error_preserves_returned_solution(self):
        self.faults[SCREEN[0]] = "message"
        rows = self.batch()
        self.assertEqual([r["status"] for r in rows], ["ERROR"] + ["PASS"]*8)
        self.assertEqual([e for e, k in self.events if k == SCREEN[0]],
                         ["build", "solve", "save", "close"])

    def test_project_switch_cannot_save_an_unrelated_project(self):
        # r2 fetched an unchecked handle immediately after checking the active
        # project. Simulate AEDT returning a different handle on that query.
        def switch():
            if self.desktop.GetActiveProject.call_count == 4:
                return self.user
            return self.active

        self.desktop.GetActiveProject.side_effect = switch
        rows = self.batch()
        self.assertGreaterEqual(self.desktop.GetActiveProject.call_count, 4)
        self.user.Save.assert_not_called()
        self.assertEqual([r["status"] for r in rows[1:]], ["PASS"]*8)

    def test_locked_progress_log_does_not_abort_queue(self):
        original = io.open
        locked = []

        def lock_after_first_solve(path, *args, **kwargs):
            if str(path).endswith("overnight.log") and ("solve", SCREEN[0]) in self.events:
                locked.append(path)
                raise PermissionError("Log in use")
            return original(path, *args, **kwargs)

        with patch.object(io, "open", side_effect=lock_after_first_solve):
            rows = self.batch()
        self.assertTrue(locked)
        self.assertEqual([r["status"] for r in rows], ["PASS"]*9)
        self.assertEqual([k for e, k in self.events if e == "save"], SCREEN)

    def test_resume_in_literal_bracket_directory(self):
        kit = self.folder/"PM [trial]"
        kit.mkdir()
        for item in self.folder.iterdir():
            if item != kit:
                item.rename(kit/item.name)
        self.root = kit/self.root.relative_to(self.folder)
        self.folder = kit
        self.settings = kit/"settings.json"
        self.assertEqual([r["status"] for r in self.batch()], ["PASS"]*9)
        self.assertEqual([r["action"] for r in self.batch()], ["SKIP"]*9)
        self.assertEqual(self.events, [])

    def test_status_screen_archive_agree_after_errors(self):
        self.faults = {SCREEN[0]: "invalid", SCREEN[3]: "solve", SCREEN[5]: "review",
                       SCREEN[6]: "miss", SCREEN[8]: "read"}
        rows = self.batch()
        report = self.root/"overnight"
        with ZipFile(report/"reports.zip") as z:
            for f in ("status.csv","screen.csv","overview.txt","all_comparisons.csv"):
                self.assertEqual(z.read(f),(report/f).read_bytes())
            screen = list(csv.DictReader(io.StringIO(z.read("screen.csv").decode())))
            self.assertEqual([r["status"] for r in rows],[r["status"] for r in screen])
            self.assertIn("Synthetic solver exception",screen[3]["issues"])
            self.assertIn("ERROR 3",z.read("overview.txt").decode())
            self.assertIn("REVIEW 1",z.read("overview.txt").decode())
        self.assertNotIn("Snapshot failed",(report/"overnight.log").read_text())

    def test_resume_recovers_missing_tables_and_summary_without_solving(self):
        self.batch()
        archived = self.root/"overnight"/"reports.zip"
        with ZipFile(archived) as z:
            matrix = z.read("X07_P/native_matrix.csv")
        case = next(self.root.glob("X07_P_*/read_*"))
        for f in ("native_matrix.csv","summary.txt","comparison.csv"):
            (case/f).unlink()
        self.batch()
        self.assertFalse(self.events)
        with ZipFile(archived) as z:
            self.assertEqual(matrix,z.read("X07_P/native_matrix.csv"))
            self.assertIn(b"X07",z.read("X07_P/summary.txt"))
            self.assertIn(b"Terminal",z.read("X07_P/comparison.csv"))
        self.assertFalse((case/"native_matrix.csv").exists())

    def test_preserve_previous_report_when_stopped_at_start(self):
        self.faults = {k:"review" for k in SCREEN}
        self.batch()
        path = self.root/"overnight"/"reports.zip"
        original = path.read_bytes()
        (self.folder/"STOP.txt").touch()
        self.batch()
        self.assertEqual(path.read_bytes(),original)
        self.assertFalse(self.events)

    def test_locked_zip_retains_last_snapshot_and_new_alternate(self):
        path = self.root/"overnight"/"reports.zip"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old")
        import os
        replace = os.replace
        def locked(source, target):
            if Path(target) == path:
                raise PermissionError("in use")
            replace(source,target)
        with patch.object(os,"replace",side_effect=locked):
            self.assertEqual([r["status"] for r in self.batch()],["PASS"]*9)
        self.assertEqual(path.read_bytes(),b"old")
        alternate, = path.parent.glob("reports_*.zip")
        with ZipFile(alternate) as z:
            self.assertIn(b"PASS 9",z.read("overview.txt"))
        self.assertIn(alternate.name,(path.parent/"overnight.log").read_text())

    def test_save_error_reported_with_void_api_return(self):
        def errors(name, design, level):
            p = self.open[name]
            if p.key == SCREEN[2] and p.saved:
                return ["Disk error while saving"]
            return []
        self.desktop.GetMessages.side_effect = errors
        rows = self.batch()
        self.assertEqual(rows[2]["status"],"ERROR")
        self.assertEqual(rows[2]["action"],"SAVE")
        self.assertIn(rows[2]["project"],self.open)
        self.assertNotIn(("read", SCREEN[2]), self.events)
        self.assertEqual(rows[-1]["status"],"PASS")
