"""Replay both launchers without AEDT. Numeric fixtures in this file are synthetic."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zipfile import ZipFile
import csv
import runpy
import ast

from maxwell_tests.native_pair import build_kit, _measure
from test_aphi_boundary import face


def attrs(args):
    return dict(zip(args[1::2], args[2::2]))


class NativePairTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        with ZipFile(build_kit.ARCHIVE) as kit:
            kit.extractall(self.root)
        self.pair = runpy.run_path(str(self.root / "_pair.py"))
        self.tw, self.ap = self.pair["DESIGNS"]
        self.desktop, self.project = MagicMock(), MagicMock()
        self.desktop.GetVersion.return_value = "2026.1.4"
        self.desktop.NewProject.return_value = self.project
        self.desktop.GetActiveProject.return_value = self.project
        self.designs, self.bounds, self.an = {}, {}, {}
        self.winding_props = {}
        self.mode_key = "Winding Type"
        self.project.SetActiveDesign.side_effect = lambda name: self.designs[name]
        self.project.GetTopDesignList.side_effect = lambda: list(self.designs)
        self.project.GetActiveDesign.side_effect = lambda: self.designs[self.tw]
        self.project.InsertDesign.side_effect = lambda *args: self.create(args[1], 0)
        self.project.Paste.side_effect = lambda: self.create("copy", 100)

    def create(self, name, shift):
        d, b, a = MagicMock(), MagicMock(), MagicMock()
        label = self.tw if shift == 0 else self.ap
        self.designs[name] = d
        self.bounds[label], self.an[label] = b, a
        d.RenameDesignInstance.side_effect = lambda old, new: self.designs.update({new: self.designs.pop(old)})
        d.GetDesignType.return_value = "Maxwell 3D"
        d.GetName.return_value = "Maxwell 3D;" + label
        d.GetSolutionType.side_effect = lambda: (d.SetSolutionType.call_args.args[0]
                                                if d.SetSolutionType.called else "AC Magnetic")
        d.ValidateDesign.return_value = 1
        ed = d.SetActiveEditor.return_value
        ed.GetModelUnits.return_value = "mm"
        ed.GetActiveCoordinateSystem.return_value = "Global"
        ed.GetObjectsInGroup.side_effect = lambda group: self.pair["SOLIDS"] if group == "Solids" else []
        ed.GetFaceByPosition.side_effect = lambda p: shift + face(p)
        ed.GetFaceIDs.side_effect = lambda body: [shift+i for i in {
            "P1": [1, 2], "S1": [3, 4], "Region": [5, 6, 7, 8, 9, 10]}.get(body, [12])]
        d.GetModule.side_effect = {"BoundarySetup": b, "AnalysisSetup": a,
                                   "MaxwellParameterSetup": MagicMock()}.__getitem__
        a.GetSetups.side_effect = lambda: ["Setup1"] if a.InsertSetup.called else []
        b.GetDisplacementCurrent.return_value = False
        b.GetEddyEffect.return_value = True
        exc, assignments, props = [], {}, {"Setup1": {"Frequency": 500000.}}
        def add(args, kind):
            key = args[0][5:]
            values = attrs(args)
            if kind != "Flux":
                exc.extend((key, kind))
            if "Faces:=" in values:
                assignments[key] = values["Faces:="]
            props[key] = {"Phase": 0.}
            for k in ("Current", "Voltage"):
                if k+":=" in values:
                    props[key][k] = float(values[k+":="][0])
            if kind == "Winding Group":
                # AEDT's property tree displays a label for the Boolean assignment.
                conductor = "Solid" if values["IsSolid:="] else "Stranded"
                props[key].update({"Type": kind, "Is Solid": conductor})
                if self.mode_key:
                    props[key][self.mode_key] = values["Type:="]
                self.winding_props[key] = props[key]
            else:
                props[key]["Excitation Model"] = "Single Potential"
        for op, tag in [("AssignWindingGroup","Winding Group"), ("AssignCoilTerminal","CoilTerminal"),
                        ("AssignCurrent","Current"), ("AssignVoltage","Voltage"),
                        ("AssignFluxTangential","Flux")]:
            getattr(b, op).side_effect = lambda args, k=tag: add(args, k)
        b.GetExcitations.side_effect = lambda: exc
        b.GetAssignment.side_effect = assignments.__getitem__
        node = d.GetChildObject.return_value
        node.GetChildNames.return_value = ["Matrix1"]
        def prop(key):
            child = MagicMock()
            child.GetPropNames.return_value = list(props[key])
            child.GetPropSIValue.side_effect = props[key].__getitem__
            child.GetPropValue.side_effect = props[key].__getitem__
            return child
        node.GetChildObject.side_effect = prop

    def run_build(self):
        folder = self.pair["run"](self.desktop, "build")
        self.assertNotIn("CHECK", (Path(folder)/"run_log.txt").read_text())
        return self.bounds[self.tw], self.bounds[self.ap]

    def test_archive_is_standalone(self):
        target = self.root / "rebuilt.zip"
        build_kit.build(target)
        with ZipFile(target) as kit:
            self.assertIsNone(kit.testzip())
            for name in kit.namelist():
                self.assertEqual(kit.read(name), (self.root/name).read_bytes())
                if not name.endswith(".py"):
                    continue
                attrs_used = {n.attr for n in ast.walk(ast.parse(kit.read(name))) if isinstance(n, ast.Attribute)}
                self.assertFalse(any(n.startswith("Analyze") for n in attrs_used))
                self.assertNotIn("Insert3DComponent", attrs_used)
                runpy.run_path(str(self.root/name))

    def test_copy_before_binding_and_matched_setup(self):
        tw, ap = self.run_build()
        self.project.CopyDesign.assert_called_once_with(self.tw)
        self.assertEqual(set(self.designs), {self.tw, self.ap})
        self.designs[self.tw].SetActiveEditor.return_value.CreateRegion.assert_called_once()
        self.designs[self.ap].SetActiveEditor.return_value.CreateRegion.assert_not_called()
        self.designs[self.ap].SetSolutionType.assert_called_once_with("AC Magnetic APhi")
        self.assertEqual([attrs(c.args[0])["Current:="] for c in tw.AssignWindingGroup.call_args_list],
                         ["0A", "1A"])
        self.assertEqual([(attrs(c.args[0])["Faces:="], attrs(c.args[0])["Point out of terminal:="])
                          for c in tw.AssignCoilTerminal.call_args_list],
                         [([2], False), ([1], True), ([3], False), ([4], True)])
        self.assertEqual([(attrs(c.args[0])["Faces:="], attrs(c.args[0])["Current:="])
                          for c in ap.AssignCurrent.call_args_list], [([102], "0A"), ([103], "1A")])
        self.assertEqual([(attrs(c.args[0])["Faces:="], attrs(c.args[0])["Voltage:="])
                          for c in ap.AssignVoltage.call_args_list], [([101], "0V"), ([104], "0V")])
        tw.AssignFluxTangential.assert_not_called()
        ap.AssignFluxTangential.assert_called_once()
        self.assertEqual(ap.SetEddyEffect.call_args.args[0][1], ["NAME:EddyEffectVector","Displacement Current:=",False])
        self.assertEqual([(r[2], r[4], r[6]) for r in tw.SetEddyEffect.call_args.args[0][1][1:]],
                         [(s,s in ("P1","S1"),False) for s in self.pair["SOLIDS"]])
        t, u = [self.an[v].InsertSetup.call_args.args for v in (self.tw, self.ap)]
        self.assertEqual((t[0], u[0]), ("AC Magnetic", "AC Magnetic APhi"))
        self.assertEqual(t[1][:-2], u[1])
        expected = {"MinimumPasses:=": 5, "MaximumPasses:=": 15,
                    "MinimumConvergedPasses:=": 2, "PercentRefinement:=": 30,
                    "PercentError:=": 0.5}
        for solver, setup in (t, u):
            for key, value in expected.items():
                with self.subTest(solver=solver, setting=key):
                    self.assertEqual(setup.count(key), 1)
                    self.assertEqual(setup[setup.index(key) + 1], value)
        for label in self.designs:
            m = self.designs[label].GetModule("MaxwellParameterSetup").AssignMatrix.call_args.args[0]
            ent = m[1][1] if label == self.ap else m[1]
            self.assertEqual([x[2] for x in ent[1:]], ["pri", "sec"])
            if label == self.ap:
                self.assertEqual(m[1][-1], "pri_ref,sec_ref")

    def test_winding_group_alone_needs_manual_mode_check_and_validates_both(self):
        self.mode_key = None
        folder = self.pair["run"](self.desktop, "build")
        log = (Path(folder)/"run_log.txt").read_text()
        for name in ("pri", "sec"):
            self.assertIn("CHECK Verify %s winding drive is Current" % name, log)
        for label in (self.tw, self.ap):
            self.designs[label].ValidateDesign.assert_called_once()
        self.winding_props["sec"]["Current"] = 0.
        with self.assertRaisesRegex(ValueError, "sec Current"):
            self.pair["verify"](self.designs[self.tw], self.tw, lambda msg: None)

    def test_winding_mode_readback_variants_and_invalid_drives(self):
        self.run_build()
        pri = self.winding_props["pri"]
        del pri["Winding Type"]
        for key in ("Excitation Type", "WindingType", "Type"):
            with self.subTest(key=key):
                with patch.dict(pri, {key: "Current"}):
                    notes = []
                    self.pair["verify"](self.designs[self.tw], self.tw, notes.append)
                    self.assertFalse(any(n.startswith("CHECK") for n in notes))
                    for invalid in ("Voltage", "External"):
                        pri[key] = invalid
                        with self.assertRaisesRegex(ValueError, invalid):
                            self.pair["verify"](self.designs[self.tw], self.tw, notes.append)

    def test_solid_winding_readback_on_both_windings(self):
        self.run_build()
        for name in ("pri", "sec"):
            self.assertEqual(self.winding_props[name]["Is Solid"], "Solid")
            for value in ("Solid", "  SOLID ", True, "True", 1, "1"):
                with self.subTest(name=name, value=value):
                    with patch.dict(self.winding_props[name], {"Is Solid": value}):
                        notes = []
                        self.pair["verify"](self.designs[self.tw], self.tw, notes.append)
                        self.assertFalse(any(n.startswith("CHECK") for n in notes))

    def test_stranded_or_invalid_conductor_is_still_rejected(self):
        self.run_build()
        for name in ("pri", "sec"):
            for value in ("Stranded", False, "False", 0, "0", "Not Solid"):
                with self.subTest(name=name, value=value):
                    with patch.dict(self.winding_props[name], {"Is Solid": value}):
                        with self.assertRaisesRegex(ValueError, "Unexpected " + name + " Is Solid"):
                            self.pair["verify"](self.designs[self.tw], self.tw, lambda msg: None)

    def test_bad_displacement_and_wrong_solver(self):
        tw, ap = self.run_build()
        ap.GetDisplacementCurrent.return_value = True
        with self.assertRaisesRegex(ValueError, "Displacement current"):
            self.pair["verify"](self.designs[self.ap], self.ap, print)
        self.designs[self.tw].GetSolutionType.side_effect = lambda: "AC Magnetic APhi"
        with self.assertRaisesRegex(ValueError, "AC Magnetic"):
            self.pair["verify"](self.designs[self.tw], self.tw, print)

    def test_two_solutions_and_signed_delta(self):
        self.run_build()
        self.project.Save.reset_mock()
        vals = iter([({"R12_mOhm": -10., "PCB_total_mW": 2.}, []), ({"R12_mOhm": -11.}, [])])
        reader = {"measure": lambda *args: next(vals), "currents": lambda *args: ({}, [])}
        compare = self.pair["compare"]
        with patch.dict(compare.__globals__, load=lambda name: reader):
            path, warnings = compare(self.desktop, str(self.root), lambda msg: None)
        self.assertFalse(warnings)
        with Path(path).with_suffix(".csv").open() as f:
            data = {row[0]: row[1:] for row in csv.reader(f)}
        self.assertEqual(data["R12_mOhm"], ["-10", "-11", "-1", "10"])
        self.assertEqual(data["PCB_total_mW"], ["2", "", "", ""])
        self.project.Save.assert_not_called()
        self.assertEqual(self.project.SetActiveDesign.call_args.args, (self.tw,))

    def test_actual_lead_signs_and_scale(self):
        d, ed, fields, report = (MagicMock() for _ in range(4))
        d.GetModule.side_effect = {"FieldsReporter":fields, "ReportSetup":report}.__getitem__
        ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
        row = report.GetSolutionDataPerVariation.return_value = [MagicMock()]
        row[0].GetSweepValues.return_value = [500000.]
        row[0].IsDataComplex.return_value = False
        row[0].GetRealDataValues.side_effect = [[v] for v in (0.,0.,.001,0.,0.,0.,-.001,.00001)]
        metrics, issues = _measure.currents(d, ed, self.pair["DRIVES"], lambda msg: None)
        self.assertFalse(issues)
        self.assertEqual(metrics["S1_IN_real_A"], 1.)
        self.assertEqual(metrics["S1_OUT_real_A"], -1.)
        self.assertAlmostEqual(metrics["S1_OUT_imag_A"], .01)
        self.assertEqual(fields.EnterVector.call_count, 8)
        self.assertEqual(ed.Delete.call_count, 2)
        self.assertEqual(row[0].ReleaseData.call_count, 8)
