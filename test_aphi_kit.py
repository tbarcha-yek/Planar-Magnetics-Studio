"""Offline checks of the standalone kit, shared setup and saved-field export."""
import ast
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

from maxwell_tests.aphi_2026 import _case as kit, _export as out, _pads, build_kit


class KitTests(TestCase):
    def test_archive_is_current_and_independent(self):
        with TemporaryDirectory() as tmp:
            temp = Path(tmp)
            dest = temp / "rebuilt.zip"
            build_kit.build(dest)
            with ZipFile(build_kit.ARCHIVE) as actual, ZipFile(dest) as rebuilt:
                self.assertIsNone(actual.testzip())
                self.assertEqual(actual.namelist(), rebuilt.namelist())
                for name in actual.namelist():
                    self.assertEqual(actual.read(name), rebuilt.read(name), name)
                    if name.endswith((".py", ".inc")):
                        tree = ast.parse(actual.read(name))
                        self.assertFalse(any(isinstance(n, ast.Attribute) and
                                             n.attr.startswith("Analyze") for n in ast.walk(tree)))
                actual.extractall(tmp)
            # Run outside the source tree. No AEDT dependency until a launcher is invoked.
            driver = runpy.run_path(str(temp / "_case.py"))
            for fixture in ("B", "C"):
                self.assertTrue(callable(driver["case_driver"](fixture)["build"]))
            self.assertEqual(driver["case_driver"]("C")["layout_spec"](), _pads.layout_spec())
            self.assertEqual(driver["case_driver"]("C2")["layout_spec"](case="C2"),
                             _pads.layout_spec(case="C2"))
            self.assertTrue(callable(driver["load"]("_export")["export"]))

    def test_setup_and_matrix(self):
        # AEDT 2026.1.4 displays each member of PM_Lands in Matrix1.
        stems = ["PM_PCB1_PM_W01_PM_Lands_PM_W01", "PM_PCB1_PM_W02_PM_Lands_PM_W02"]
        inputs = [s + "_IN_" + i for s in stems for i in ("01", "02", "03", "04")]
        returns = [s + "_OUT_" + i + "_ref" for s in stems for i in ("01", "02", "03", "04")]
        for fixture, ports, signals, grounds in (
                ("B", {"S1": "sec", "P1": "pri"}, ["pri", "sec"], ["pri_ref", "sec_ref"]),
                ("C", {"S1": "PM_PCB1_PM_W02", "P1": "PM_PCB1_PM_W01"}, inputs, returns)):
            self.assertEqual(kit.terminals(fixture, ports), (signals, grounds))
            d = MagicMock()
            mod = d.GetModule.return_value
            d.GetChildObject.return_value.GetChildNames.return_value = ["Matrix1"]
            messages = []
            self.assertTrue(kit.configure(d, signals, grounds, messages.append))
            mod.SetEddyEffect.assert_called_once_with(
                ["NAME:Eddy Effect Setting", ["NAME:EddyEffectVector", "Displacement Current:=", False]])
            mode, args = mod.InsertSetup.call_args.args
            self.assertEqual(mode, "AC Magnetic APhi")
            self.assertEqual(args[0], "NAME:Setup1")
            for key, value in (("Frequency", "500000Hz"), ("MinimumPasses", 5),
                               ("MaximumPasses", 15), ("PercentError", .5),
                               ("MinimumConvergedPasses", 2), ("SaveAllFields", True),
                               ("SolveFieldOnly", False), ("SolveMatrixAtLast", True)):
                self.assertEqual(args[args.index(key + ":=")+1], value)
            name, rl, gc = mod.AssignMatrix.call_args.args[0]
            self.assertEqual(name, "NAME:Matrix1")
            self.assertEqual(rl[1][1:], [["NAME:MatrixEntry", "Source:=", s, "NumberOfTurns:=", "1"]
                                        for s in signals])
            self.assertEqual(rl[-1], ",".join(grounds))
            self.assertEqual(gc[1], ["NAME:MatrixEntry"])
            self.assertFalse(any(m.startswith("CHECK") for m in messages))
            d.GetChildObject.return_value.GetChildNames.return_value = []
            self.assertFalse(kit.configure(d, signals, grounds, messages.append))
            self.assertTrue(any("Matrix1 absent" in m for m in messages))
            mod.AssignMatrix.side_effect = RuntimeError("no API")
            self.assertFalse(kit.configure(d, signals, grounds, messages.append))
            self.assertTrue(any("BEFORE solving" in m for m in messages))
        with self.assertRaises(ValueError):
            kit.terminals("C", {"P1": "same", "S1": "same"})
        with self.assertRaises(ValueError):
            kit.assign_matrix(d, inputs, returns[:4])

    def test_screen_cap_readback(self):
        d = MagicMock()
        setup = d.GetChildObject.return_value.GetChildObject.return_value
        setup.GetPropNames.return_value = ["Maximum Number of Passes"]
        messages = []
        setup.GetPropValue.return_value = "15"
        with self.assertRaisesRegex(ValueError, "at most 7"):
            kit.check_screen_limit(d, messages.append)
        setup.GetPropValue.return_value = 7
        kit.check_screen_limit(d, messages.append)
        self.assertIn("read back as 7", messages[-1])
        setup.GetPropNames.return_value = []
        kit.check_screen_limit(d, messages.append)
        self.assertTrue(messages[-1].startswith("CHECK"))

    def test_packaged_screen_launchers_and_export(self):
        """Run the unpacked entry points on a fake desktop with no matrix API."""
        from test_aphi_open_export import Reports, source_ports
        from test_aphi_pads import Port

        run = runpy.run_path
        for case, launcher, pins in (("C4", "05_build_C4_open.py", (1, 2, 3, 4)),
                                     ("C1", "06_build_C1_single.py", (1,)),
                                     ("C2", "09_build_C2_caps.py", (1,)),
                                     ("C0", "07_build_C0_control.py", None)):
            with self.subTest(case=case), TemporaryDirectory() as folder:
                with ZipFile(build_kit.ARCHIVE) as archive:
                    archive.extractall(folder)
                desktop, project, d, ed = (MagicMock() for _ in range(4))
                desktop.GetVersion.return_value = "2026.1.4"
                desktop.GetActiveProject.side_effect = [None, project]
                desktop.NewProject.return_value = project
                project.SetActiveDesign.return_value = project.GetActiveDesign.return_value = d
                project.GetName.return_value = "Synthetic"
                d.GetName.return_value = kit.LABELS[case]
                d.GetDesignType.return_value = "Maxwell 3D"
                d.GetSolutionType.return_value = "AC Magnetic APhi"
                d.ValidateDesign.return_value = 1
                d.SetActiveEditor.return_value = ed
                ed.GetModelUnits.return_value = "mm"
                ed.GetActiveCoordinateSystem.return_value = "Global"
                ed.GetFaceIDs.return_value = [1, 2, 3, 4, 5, 6]
                top = 2.14 if case == "C2" else 2.04
                ed.GetModelBoundingBox.return_value = [-13.701725]*2+[0, 13.701725, 13.701725, top]
                b, setup, tree = MagicMock(), MagicMock(), MagicMock()
                d.GetModule.side_effect = {"BoundarySetup": b, "AnalysisSetup": setup,
                                           "ReportSetup": Reports(case)}.__getitem__
                b.GetAssignment.return_value = ed.GetFaceIDs.return_value
                b.GetDisplacementCurrent.return_value = False
                setup.GetSetups.side_effect = lambda: ["Setup1"] if setup.InsertSetup.called else []
                ed.GetObjectsInGroup.side_effect = lambda key: (
                    ["CORE_TOP", "CORE_BOT", "Region"] if ed.CreateRegion.called else [])
                nodes = {key: Port({"Definition Port Name": key[-6:], "Phase": "0deg",
                                    "Excitation Type": "Current", "Negative Terminal": "Ideal Ground"})
                         for key in source_ports(case)}
                tree.GetChildNames.side_effect = nodes.keys
                tree.GetChildObject.side_effect = nodes.__getitem__
                d.GetChildObject.side_effect = {"Excitations": tree}.__getitem__

                def create_layout(desktop, path, spec):
                    self.assertEqual(spec.get("port_pins"), {"S1": pins} if pins else None)
                    self.assertEqual("contact_layer" in spec, case == "C2")
                    if case == "C2":
                        self.assertEqual(spec["contact_layer"]["name"], "PM_S1_Caps")
                        self.assertEqual(spec["contact_diameter_mm"], 1.955)
                    return "PCB.aedb", [p for p in spec["windings"] if not pins or p[0] == "S1"]

                def load(path, *args, **kwargs):
                    env = run(path, *args, **kwargs)
                    if Path(path).name == "_layout.inc":
                        env.update(build_pad_layout=create_layout, _pad_insert_component=MagicMock())
                    return env

                with patch.dict(sys.modules, {"ScriptEnv": MagicMock()}), patch("runpy.run_path", load):
                    for script in (launcher, "03_export_active.py"):
                        run(str(Path(folder)/script), {"oDesktop": desktop}, run_name="__main__")
                args = setup.InsertSetup.call_args.args[1]
                for key, value in (("MaximumPasses", 7), ("MinimumPasses", 4),
                                   ("MinimumConvergedPasses", 1), ("PercentRefinement", 20),
                                   ("PercentError", 1.), ("Frequency", "500000Hz"),
                                   ("SolveFieldOnly", True), ("SolveMatrixAtLast", False)):
                    self.assertEqual(args[args.index(key + ":=")+1], value)
                b.SetEddyEffect.assert_called_once_with(
                    ["NAME:Eddy Effect Setting", ["NAME:EddyEffectVector", "Displacement Current:=", False]])
                d.Analyze.assert_not_called()
                d.AnalyzeAll.assert_not_called()
                project.Save.assert_called_once()
                runs = Path(folder) / "runs"
                self.assertEqual(len(list(runs.glob(case + "_*/run_log.txt"))), 1)
                if case == "C2":
                    log = next(runs.glob("C2_*/run_log.txt")).read_text()
                    self.assertIn("Boundary Display (Solver View)", log)
                    self.assertIn("V008 stays uncapped", log)
                    self.assertNotIn("0.14 mm", log)
                result = next(runs.glob("export_*/summary.txt")).read_text()
                self.assertIn(kit.LABELS[case], result)
                self.assertIn("Native Solid Loss   4 mW", result)
                self.assertIn("No validated copper split", result)  # No FieldsReporter in this mock
                self.assertNotIn("Matrix1", result)
                self.assertNotIn("Missing S1", result)

    def test_pin_names_match_the_edb_pin_generator(self):
        runtime = _pads._runtime()
        spec = _pads.layout_spec(runtime)
        self.assertEqual([len(s["barrels"]) for s in spec["sites"] if s["kind"] != "link"], [4]*4)
        signals, grounds = kit.terminals("C", {"S1": "Board7_PM_W02", "P1": "Board7_PM_W01"})
        self.assertEqual(signals[3], "Board7_PM_W01_PM_Lands_PM_W01_IN_04")
        self.assertEqual(grounds[4], "Board7_PM_W02_PM_Lands_PM_W02_OUT_01_ref")
        self.assertEqual(len(set(signals+grounds)), 16)

    def test_design_guard_and_frequency(self):
        desktop = MagicMock()
        desktop.GetActiveProject.return_value = None
        project = desktop.NewProject.return_value
        d = project.SetActiveDesign.return_value
        d.GetDesignType.return_value = "Maxwell 3D"
        d.GetName.return_value = kit.LABELS["B"]
        d.GetSolutionType.return_value = "AC Magnetic A-Phi"
        editor = d.SetActiveEditor.return_value
        editor.GetModelUnits.return_value = "mm"
        editor.GetActiveCoordinateSystem.return_value = "Global"
        logs = []
        self.assertEqual(kit.new_design(desktop, kit.LABELS["B"], logs.append), (project, d))
        d.SetSolutionType.assert_called_once_with("AC Magnetic APhi")
        d.SetConductivityThreshold.assert_not_called()
        self.assertTrue(any("CHECK Design Settings" in m and "1e30" in m for m in logs))
        editor.GetObjectsInGroup.return_value = ["P1", "S1", "PCB", "CORE_TOP", "CORE_BOT", "Region"]
        m = d.GetModule.return_value
        m.GetSetups.return_value = ["Setup1"]
        m.GetDisplacementCurrent.return_value = False
        setup = d.GetChildObject.return_value.GetChildObject.return_value
        setup.GetPropNames.return_value = ["Frequency"]
        setup.GetPropSIValue.return_value = 500000
        for solver in ("EddyCurrentAPhiFormulation", "AC Magnetic A-Φ", "AC Magnetic APhi"):
            d.GetSolutionType.return_value = solver
            self.assertIs(kit.check(d, "B", logs.append), editor)
        d.GetSolutionType.return_value = "AC Magnetic"
        with self.assertRaises(ValueError):
            kit.check(d, "B", logs.append)
        d.GetSolutionType.return_value = "AC Magnetic APhi"
        setup.GetPropSIValue.return_value = 50000
        with self.assertRaises(ValueError):
            kit.check(d, "B", logs.append)
        setup.GetPropSIValue.return_value = float("nan")
        kit.check(d, "B", logs.append)
        self.assertTrue(any("Frequency readback unavailable" in m for m in logs))
        m.GetDisplacementCurrent.return_value = True
        with self.assertRaises(ValueError):
            kit.check(d, "B", logs.append)


class CopperTests(TestCase):
    def test_conversion_and_cleanup_on_failure(self):
        ed, d = MagicMock(), MagicMock()
        field, report = MagicMock(), MagicMock()
        d.GetModule.side_effect = {"ReportSetup": report, "FieldsReporter": field}.__getitem__
        row = MagicMock()
        report.GetSolutionDataPerVariation.return_value = [row]
        row.GetSweepValues.return_value = [500000]
        row.GetRealDataValues.return_value = [out.SIGMA / 500.]
        row.IsDataComplex.return_value = False
        self.assertAlmostEqual(out.power(d, "slab", "P1"), 1.)
        self.assertEqual([c.args[0] for c in field.CalcOp.call_args_list],
                         ["Conj", "Dot", "Real", "Domain", "Integrate"])
        ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
        row.GetSweepValues.return_value = [300000]
        with self.assertRaises(ValueError):
            with out.mask(ed, out.BOARD) as zone:
                out.power(d, zone)
        self.assertEqual(field.DeleteNamedExpr.call_count, 2)
        ed.Delete.assert_called_once_with(["NAME:Selections", "Selections:=", zone])

    def test_saved_results_and_box_closure(self):
        for case in ("B", "C"):
            d, ed = MagicMock(), MagicMock()
            ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
            powers = []
            if case == "B":
                for k in ("PCB", "Leads", "Whole"):
                    powers.extend(out.REFERENCE[k][:2])
            powers.append(3.824875)
            powers.extend(1.036790/35 if key == "P1" else 2.788085/35
                          for _, key, _ in out.REGIONS())
            r = list(out.R2[0])
            if case == "C":
                r[3] = 2*3.824875
            with (TemporaryDirectory() as tmp, patch.object(out, "READ", return_value=(r, out.R2[1])),
                  patch.object(out, "power", side_effect=powers),
                  patch.object(out, "integral", return_value=0)):
                out.export(d, ed, case, ["p", "s"], "example", tmp, lambda s: None)
                summary = (Path(tmp) / "summary.txt").read_text()
                self.assertIn("Accounting checks OK", summary)
                self.assertIn("1.036790", summary)
                self.assertIn("R22/2 %.6f" % (r[3]/2), summary)
                self.assertEqual("0.392303" in summary, case == "B")
                self.assertEqual(len((Path(tmp) / "board_boxes.csv").read_text().splitlines()), 71)
                self.assertEqual(ed.Delete.call_count, 73 if case == "B" else 71)
                d.Analyze.assert_not_called()

    def test_failed_checks_are_visible(self):
        wrong = ([54., -11., -12., 9.], out.R2[1])
        summary = "\n".join(out.summary("B", "example", ["p", "s"], out.REFERENCE, wrong, []))
        self.assertIn("not reciprocal", summary)
        self.assertIn("Power differs", summary)
        self.assertNotIn("checks OK", summary)
        with (TemporaryDirectory() as tmp, patch.object(out, "READ", side_effect=ValueError("no report")),
              patch.object(out, "losses", return_value=(out.REFERENCE, []))):
            out.export(MagicMock(), None, "B", ["p", "s"], "example", tmp, lambda s: None)
            summary = (Path(tmp) / "summary.txt").read_text()
            self.assertIn("CHECK Matrix report unavailable", summary)
            self.assertIn("Solutions > Matrix", summary)
            self.assertIn("4.217178", summary)
