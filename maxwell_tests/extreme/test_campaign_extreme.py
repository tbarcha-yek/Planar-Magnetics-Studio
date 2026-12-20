"""Offline checks on the packaged inputs, launches, replay and cross-drive isolation."""
import csv
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

HERE=Path(__file__).resolve().parent


def reading(spec):
    return dict(spec['studio'], ports=spec['ports'], flags=[], loss_weight=0.,
                history_mW=[[i+1,spec['studio']['total_mW']] for i in range(spec['passes'])])


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=runpy.run_path(str(HERE/'campaign.py'))

    def test_every_drive_and_native_geometry(self):
        from test_native import Model
        count=0
        for code,case in self.c["BOOK"]["cases"].items():
            entries=[]
            for label,drive in case["drives"].items():
                spec=self.c["request"](code,label,"T",12)
                geom=self.c["geometry"](spec)
                assert geom["FERRITE_MU"]==case["mu_r"]
                model=Model(geom,spec["ports"])
                model.build()
                model.fields()
                result=model.read()
                self.assertEqual(result["ports"],spec["ports"])
                self.assertEqual(model.groups["Non Model"], [])
                self.assertEqual(len(model.bc.AssignCoilTerminal.call_args_list),2*len(case["names"]))
                record=reading(spec)
                grade=self.c["SCORE"](spec,record)
                self.assertEqual(grade["status"],"PASS",grade["summary"])
                entries.append(dict(spec=spec,data=record,status=grade["status"]))
                count+=1
            text="\n".join(self.c["CROSSCHECK"](entries))
            self.assertNotIn("REVIEW",text)
            self.assertNotIn("incomplete",text)
        self.assertEqual(count,43)

    def test_layout_pairs(self):
        book=self.c["BOOK"]
        self.assertEqual(len(book['screen']),9)
        cases={c:json.loads((HERE/'cases'/c/'studio.json').read_text()) for c in book["cases"]}
        for c,d in book['screen']:
            self.c["request"](c,d,"T",12)
        self.assertEqual(cases['X02']['stack']['layers'][4:7],['-']*3)
        for key in ('layers','layer_turns'):
            del cases['X02']['stack'][key][4:7]
        self.assertEqual(cases['X01'],cases['X02'])
        self.assertEqual(cases['X03']['coil'].pop("gap_mm"),"0.6")
        cases['X01']['coil'].pop("gap_mm")
        self.assertEqual(cases['X01'],cases['X03'])
        cases["X08"]["coil"]["margins"]["vias_per_site"]=4
        self.assertEqual(cases["X04"],cases["X08"])

    def test_selection_guards(self):
        for code,drive,series,passes in [
                ('X02','MIX','A',12),('X07','Q','A',12),('X10','S','A',12),
                ('X01','P','../',12),('X05','MIX','A',8)]:
            with self.assertRaises(ValueError):
                self.c["request"](code,drive,series,passes)


class Workflow(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        for file in ("campaign.py","catalog.json","settings.json","score.py","crosscheck.py"):
            shutil.copy2(HERE/file,self.folder/file)
        shutil.copytree(HERE/"cases",self.folder/"cases")
        self.c=runpy.run_path(str(self.folder/'campaign.py'))
        self.run_action=self.c["run"]
        self.desktop=MagicMock()
        p=self.p=self.desktop.NewProject.return_value
        self.desktop.GetActiveProject.return_value=p
        self.d=p.GetActiveDesign.return_value
        self.d.ValidateDesign.return_value=1
        p.SetActiveDesign.side_effect=lambda name: setattr(self.d.GetName,"return_value",name)
        p.SaveAs.side_effect=self.save_project
        self.run_action.__globals__["module"]=lambda m: dict(
            build=MagicMock(),read=lambda d,spec,geom,log: reading(spec))

    def save_project(self,path,overwrite):
        self.assertFalse(overwrite)
        self.p.GetName.return_value=Path(path).stem
        self.p.GetPath.return_value=str(Path(path).parent)
        Path(path).touch(exist_ok=False)

    def cfg(self,**changes):
        f=self.folder/"settings.json"
        f.write_text(json.dumps(dict(json.loads(f.read_text()),**changes)))

    def action(self,mode):
        return Path(self.run_action(self.desktop,mode))

    def test_screen_and_non_destructive_reread(self):
        for code,drive in self.c["BOOK"]["screen"]:
            project=self.action("next")
            self.assertTrue(project.name.startswith(code+"_"+drive+"_"))
            manifest=project.parent/'case.json'
            saved=manifest.read_bytes()
            self.p.Save.reset_mock()
            output=self.action("read")
            self.p.Save.assert_not_called()
            self.assertEqual(saved,manifest.read_bytes())
            self.assertIn("PASS",output.read_text())
        self.assertIsNone(self.run_action(self.desktop,"next"))
        prev=output.read_bytes()
        out=self.action("read")
        self.assertNotEqual(out,output)
        self.assertEqual(prev,output.read_bytes())
        with (out.parent/'screen.csv').open() as f:
            items=list(csv.DictReader(f))
        self.assertEqual(len(items),9)
        self.assertTrue(all(r["status"]=="PASS" for r in items))
        self.assertIn("All nine",(out.parent/'overview.txt').read_text())
        self.assertTrue((out.parent/'all_comparisons.csv').is_file())
        with (out.parent/'paired.csv').open() as f:
            diffs=list(csv.DictReader(f))
        self.assertEqual(len(diffs),16)
        self.assertTrue(all(abs(float(i['difference_pp']))<1.e-8 for i in diffs))
        self.assertAlmostEqual(float(diffs[3]['maxwell_change_pct']),74.15,delta=.1)
        reports=self.c['latest'](out.parents[2],print)
        reports[('X01','OPP')]['status']='REVIEW'
        self.c['pairs'](reports,self.folder)
        with (self.folder/'paired.csv').open() as f:
            good=list(csv.DictReader(f))
        self.assertEqual(len(good),12)
        self.assertFalse(any(i['test_case']=='X02' for i in good))
        self.cfg(passes=16)
        self.assertTrue(self.action("next").name.startswith("X01_OPP"))
        self.cfg(passes=12,series="B")
        self.assertTrue(self.action("next").name.startswith("X01_OPP"))

    def test_manifest_settings_and_wrong_project(self):
        path=self.action("selected")
        self.cfg(case="X05",drive="MIX",series="B")
        self.assertIn("X01   P",self.action("read").read_text())
        self.d.GetName.return_value="different"
        with self.assertRaises(ValueError):
            self.action("read")
        self.d.GetName.return_value="PM_X01_P"
        f=path.parent/"case.json"
        f.write_text(json.dumps(dict(json.loads(f.read_text()),drive="OPP")))
        with self.assertRaises(ValueError):
            self.action("read")

    def test_geometry_with_ironpython_binary_strings(self):
        # IronPython 2's built-in open(..., "rb") can return a native string.
        class NativeString(str):
            def replace(self, old, new, count=-1):
                if isinstance(old, bytes) or isinstance(new, bytes):
                    raise TypeError("expected a character buffer object")
                return super().replace(old, new, count)

        def native_open(path, mode="r", **kwargs):
            if mode != "rb":
                return open(path, mode, **kwargs)
            handle = MagicMock()
            handle.__enter__.return_value.read.return_value = NativeString(
                Path(path).read_bytes().decode("latin-1"))
            return handle

        spec = self.c["request"]("X01", "OPP", "A", 12)
        geometry = self.c["geometry"]
        with patch.dict(geometry.__globals__, open=native_open):
            self.assertIn("boundary_model", geometry(spec))

    def test_windows_newlines_and_edited_inputs(self):
        spec = self.c["request"]("X01", "OPP", "A", 12)
        for name in ("studio.json", "geometry.py"):
            with self.subTest(name=name):
                source = self.folder / "cases" / "X01" / name
                crlf = source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                source.write_bytes(crlf)
                self.assertIn("boundary_model", self.c["geometry"](spec))
                source.write_bytes(crlf + b" ")
                with self.assertRaisesRegex(ValueError, "Changed inputs"):
                    self.action("next")
                source.write_bytes(crlf)
        self.desktop.NewProject.assert_not_called()

    def test_failed_validation(self):
        self.d.ValidateDesign.return_value=0
        with self.assertRaisesRegex(ValueError,"validation"):
            self.action("next")
        self.assertFalse(list(self.folder.rglob('case.json')))

    def test_review_missing_solve_and_reconstruction(self):
        self.action("next")
        self.run_action.__globals__["module"]=lambda m: dict(read=lambda *args:
            dict(total_mW=None,ports=None,flags=["incomplete"],history_mW=[]))
        out=self.action("read")
        self.assertIn("REVIEW",out.read_text())
        self.assertIn("Next screen run   X01 OPP",out.read_text())
        self.run_action.__globals__["module"]=lambda m: dict(
            build=MagicMock(),read=lambda d,spec,geom,log: reading(spec))
        for label in ("OPP","P","S","Q"):
            self.cfg(drive=label)
            self.action("selected")
            out=self.action("read")
        self.assertIn("Terminal R from measured losses",out.read_text())
        self.assertIn("0.0000%",out.read_text())
