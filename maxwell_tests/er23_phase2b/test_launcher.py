"""Offline smoke tests of the actual user entry points in an isolated copy."""
from pathlib import Path
import csv
import json
import runpy
import shutil
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile
import test_queue


class Launchers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"My PM2B [test]"
        self.root.mkdir()
        for src in Path(__file__).resolve().parent.iterdir():
            if src.suffix in (".py",".json") and not src.name.startswith("test_"):
                shutil.copy2(src,self.root/src.name)
        self.desktop = test_queue.Desktop(self.root)

    def call(self, launcher):
        api=types.ModuleType("ScriptEnv")
        api.Initialize=lambda name:self.assertEqual(name,"Ansoft.ElectronicsDesktop")
        with patch.dict("sys.modules", {"ScriptEnv":api}):
            runpy.run_path(str(self.root/(launcher+".py")),init_globals={"oDesktop":self.desktop},run_name="__main__")

    def test_real_entry_and_result_archive(self):
        self.call("RUN_ER23")
        self.assertEqual(len(self.desktop.solves),4)
        with zipfile.ZipFile(self.root/"runs"/"base"/"reports.zip") as z:
            self.assertEqual(z.testzip(),None)
            tab=list(csv.DictReader(z.read("losses.csv").decode("utf8").splitlines()))
            self.assertEqual(len(tab),44)
            self.assertTrue(all(r["quality"]=="READ" for r in tab))
            self.assertEqual(len([r for r in tab if r["region"]=="L11"]),2)
            rr=list(csv.DictReader(z.read("matrices.csv").decode("utf8").splitlines()))
            self.assertEqual(len(rr),36)
            for r in rr:
                self.assertTrue(r["Maxwell_vs_Elmer_pct"] and r["Maxwell_vs_Studio_pct"])
        self.call("RUN_ER23")
        self.assertEqual(len(self.desktop.solves),4)

    def test_preview_and_stop(self):
        self.call("BUILD_ONLY")
        self.assertFalse(self.desktop.solves)
        (self.root/"STOP.txt").touch()
        self.call("RUN_REFINED")
        self.assertFalse(self.desktop.solves)

    def test_reject_bad_fixed_current_before_build(self):
        p=self.root/"excitation.json"
        spec=json.loads(p.read_text())
        spec["X02"][6][0]*=-1.
        p.write_text(json.dumps(spec))
        with self.assertRaises(ValueError):
            self.call("RUN_ER23")
        self.assertEqual(len(self.desktop.projects),1)
        self.assertFalse(self.desktop.solves)

    def test_unrelated_project_read(self):
        with self.assertRaises(ValueError):
            self.call("READ_ACTIVE")
        self.assertEqual(self.desktop.existing.saves,0)
        self.assertFalse(self.desktop.solves)
