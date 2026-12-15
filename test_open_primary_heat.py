"""Geometric field double. Synthetic region powers reproduce only the saved winding totals."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import re
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from maxwell_tests.eddy_comparison import pm_fwx_01_boundary_p1_heat as heat


SCRIPTS = Path(__file__).resolve().parent / "maxwell_tests" / "eddy_comparison"


def p1_points():
    # Read via coordinates independently from the actual builder, in mm.
    text = (SCRIPTS / "pm_fwx_01_boundary_secondary_only.py").read_text(encoding="utf-8")
    centers = re.findall(r'XCenter:=", "(-?[\d.]+)mm", "YCenter:=", "(-?[\d.]+)mm".*?\n.*?"VIA_P1_\d_\d"', text)
    assert len(centers) == 24
    # (x, y, z, mW). Per layer, two foil halves, a tab and 0.012 mW in plating.
    points, levels = [], []
    for i, z in enumerate((1.808, 1.414, 1.020, .626, .232), 1):
        pad = centers[4*i-4:4*i]
        x, y = (sum(map(float, axis))/4 for axis in zip(*pad))
        points += [(3., 6., z, .020*i), (7., -2., z, .025*i), (x, y, z, .010*i)]
        levels.append((z, .012))
    # Two through-board stubs and four gaps. Each sample sits in the .215-.250 mm wall.
    levels.extend([(1.94, .025), (.10, .010118)] + [(z, .018) for z in (1.611, 1.217, .823, .429)])
    for z, mw in levels:
        points.extend((float(x)+.23, float(y), z, mw/24) for x, y in centers)
    return points + [(-6.144233, -9.186350, 6., .020), (6.144233, -9.186350, 6., .031035)]


def saved_aedt(folder):
    desktop, editor, fields, report = (MagicMock() for _ in range(4))
    project = desktop.GetActiveProject.return_value
    design = project.GetActiveDesign.return_value
    desktop.GetVersion.return_value = "2026.1.4"
    project.GetPath.return_value = str(folder)
    project.GetName.return_value = "PM_FWX_01_secondary_only_test"
    design.GetName.return_value = "pm_fwx_01_eddy_boundary"
    design.GetDesignType.return_value = "Maxwell 3D"
    design.GetSolutionType.return_value = "EddyCurrent"
    design.SetActiveEditor.return_value = editor
    setup = MagicMock()
    setup.GetSetups.return_value = ["Setup1"]
    design.GetModule.side_effect = {"FieldsReporter": fields, "ReportSetup": report, "AnalysisSetup": setup}.__getitem__
    currents = {"pri": 0., "sec": 1.}
    def winding(name):
        node = MagicMock()
        node.GetPropNames.return_value = ["Current"]
        node.GetPropSIValue.side_effect = lambda prop: currents[name]
        return node
    design.GetChildObject.return_value.GetChildObject.side_effect = winding
    design.ExportConvergence.side_effect = lambda setup, variation, path: Path(path).write_text(
        "Setup : Setup1\nCompleted : 7\nTarget : (0.5, 0.5)\nCurrent : (0.102, 0.213)\n")
    editor.GetModelUnits.return_value = "mm"
    editor.GetActiveCoordinateSystem.return_value = "Global"
    boxes = {"PCB": (-13.701725, -13.701725, 0., 13.701725, 13.701725, 2.04),
             "P1": (-9.525, -12.125, 0., 9.525, 9.525, 11.82),
             "S1": (-9.525, -9.525, 0., 9.525, 12.2, 11.82)}
    editor.GetObjectBoundingBox.side_effect = boxes.__getitem__
    masks, expressions, traces, stack = {}, {}, [], []
    editor.GetObjectsInGroup.side_effect = lambda group: {
        "Solids": list(boxes)+["CORE_BOT", "CORE_TOP", "Region"], "Non Model": list(masks), "Sheets": []}[group]
    def create(props, attrs):
        def mm(key):
            return float(props[props.index(key+":=")+1].removesuffix("mm"))
        name = attrs[attrs.index("Name:=")+1]
        assert attrs[attrs.index("Flags:=")+1] == "NonModel#" and name not in masks
        assert attrs[attrs.index("PartCoordinateSystem:=")+1] == "Global"
        if props[0] == "NAME:BoxParameters":
            bounds = [(mm(d+"Position"), mm(d+"Size")) for d in "XYZ"]
            masks[name] = lambda *p: all(a <= v <= a+w for (a, w), v in zip(bounds, p))
        else:
            assert props[0] == "NAME:CylinderParameters" and props[props.index("WhichAxis:=")+1] == "Z"
            a, b, c = (mm(d+"Center") for d in "XYZ")
            r, h = mm("Radius"), mm("Height")
            masks[name] = lambda x, y, z: c <= z <= c+h and (x-a)**2+(y-b)**2 <= r*r
        return name
    editor.CreateBox.side_effect = editor.CreateCylinder.side_effect = create
    editor.Delete.side_effect = lambda args: masks.pop(args[args.index("Selections:=")+1])
    fields.CalcStack.side_effect = lambda cmd: stack.clear()
    fields.EnterQty.side_effect = fields.EnterVol.side_effect = fields.CalcOp.side_effect = stack.append
    points = p1_points()
    def expression(name, category):
        assert category == "Fields" and name not in expressions
        traces.append(tuple(stack))
        assert stack[:2] == ["OhmicLoss", "P1"] and stack[-1] == "Integrate"
        if len(stack) == 3:
            expressions[name] = sum(p[3] for p in points)
        else:
            assert len(stack) == 5 and stack[2] == "Domain"
            expressions[name] = sum(mw for x, y, z, mw in points if masks[stack[3]](x, y, z))
    fields.AddNamedExpression.side_effect = expression
    fields.DeleteNamedExpr.side_effect = expressions.pop
    reports = {"PerWindingSolidLoss(pri)": 1.043153, "PerWindingSolidLoss(sec)": 3.025664}
    def data(category, solution, ctx, families, names):
        assert solution == "Setup1 : LastAdaptive"
        name, = names
        mw = {"Fields": expressions, "EddyCurrent": reports}[category][name]
        d = MagicMock()
        d.GetSweepValues.return_value = [500000.]
        d.GetRealDataValues.side_effect = lambda expr, si: [mw/1000 if si else mw]
        d.IsDataComplex.return_value = False
        return [d]
    report.GetSolutionDataPerVariation.side_effect = data
    return SimpleNamespace(desktop=desktop, project=project, design=design, fields=fields, editor=editor,
                           report=report, currents=currents, reports=reports, points=points, masks=masks,
                           expressions=expressions, traces=traces)


class SavedPrimaryHeatTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.case = saved_aedt(self.root)

    def tearDown(self):
        case = self.case
        self.assertFalse(case.masks or case.expressions)
        case.project.Save.assert_not_called()
        case.project.SaveAs.assert_not_called()
        case.design.Analyze.assert_not_called()
        case.design.AnalyzeAll.assert_not_called()
        case.design.ChangeProperty.assert_not_called()
        case.desktop.NewProject.assert_not_called()

    def test_geometry_and_studio_accounting(self):
        # Every occupied height is from the builder, independent of the masks.
        src = (SCRIPTS / "pm_fwx_01_boundary_secondary_only.py").read_text()
        for k, (lo, hi) in zip(heat.LAYERS, heat.LEVELS):
            poly = src.split('_'+k+'", "Flags:="')[0].split("oEditor.CreatePolyline(")[-1]
            self.assertAlmostEqual(float(re.search(r"'Z:=', '([.\d]+)mm'", poly)[1]), lo)
            self.assertAlmostEqual(hi-lo, .07)
        intervals = sorted([(lo, hi) for k, lo, hi, _, _, _ in heat.regions()
                            if k in heat.GAPS+heat.LAYERS])
        self.assertEqual([0.]+[b for _, b in intervals], [a for a, _ in intervals]+[2.04])
        self.assertEqual(len(heat.SITES), 6)
        for site in heat.SITES:
            self.assertEqual(len(site), 4)
            for x, y in site:
                self.assertGreater((x*x+y*y)**.5-.25, heat.R_BODY)
                self.assertLess(y+.25, 0.)
        # Rebuild every derived Studio row from the values an export samples.
        raw = {k: heat.STUDIO[k] for k, *_ in heat.regions() if k != "leads"}
        raw.update(leads=.01, whole=raw["board"]+.01, repeat=raw["board"]+.01, report=raw["board"]+.01)
        self.assertTrue(heat.partition(raw)[0])
        for k, q in heat.STUDIO.items():
            self.assertAlmostEqual(raw[k], q, places=10, msg=k)
        self.assertAlmostEqual(raw["board"], .54213048243)

    def test_standalone_direct_run_checks_all_regions_and_units(self):
        d = self.case
        file = SCRIPTS / "pm_fwx_01_boundary_p1_heat.py"
        env = MagicMock()
        with patch.dict("sys.modules", {"ScriptEnv": env}):
            exec(compile(file.read_text(), str(file), "exec"), {"__name__": "__main__", "oDesktop": d.desktop})
        env.Initialize.assert_called_once_with("Ansoft.ElectronicsDesktop")
        folder, = self.root.iterdir()
        summary = (folder/"summary.txt").read_text()
        for marker in ("Partition OK", "Passes 7", "PCB 0.992118", "leads 0.051035", "+0.449988"):
            self.assertIn(marker, summary)
        with (folder/"regions.csv").open() as f:
            rows = {row["region"]: row for row in csv.DictReader(f)}
        self.assertEqual(set(rows), set(heat.STUDIO))
        for key, value in {"board": .992118, "opposite": .300, "front": .375, "body": .675,
                           "tabs": .150, "barrels": .167118, "terminals": .055706, "links": .111412,
                           "at_levels": .060, "top_stub": .025, "inner_gaps": .072, "bottom_stub": .010118,
                           "L02_body": .045, "L10": .287, "L04_tips": .032}.items():
            self.assertAlmostEqual(float(rows[key]["Maxwell_mW"]), value)
            self.assertAlmostEqual(float(rows[key]["Maxwell_minus_Studio_mW"]), value-heat.STUDIO[key])
        self.assertAlmostEqual(float(rows["board"]["Studio_error_pct"]), -45.35625, places=5)
        self.assertEqual(d.editor.CreateCylinder.call_count, 30)
        self.assertEqual(d.editor.CreateBox.call_count, 25)
        with (folder/"raw_areas.csv").open() as f:
            raw = list(csv.DictReader(f))
        self.assertTrue(all(None not in row and None not in row.values() for row in raw))
        self.assertEqual(len(raw), 57)
        self.assertEqual(len(d.traces), 57)

    def test_refuses_incorrect_case_and_missing_field(self):
        self.case.currents["pri"] = 1.
        with self.assertRaisesRegex(ValueError, "Wrong drive"):
            heat.run(self.case.desktop)
        self.case.editor.CreateBox.assert_not_called()
        self.case.currents["pri"] = 0.
        self.case.design.GetName.return_value = "PM_WALL_FINE_ON"
        with self.assertRaisesRegex(ValueError, "boundary"):
            heat.run(self.case.desktop)
        self.case.design.GetName.return_value = "pm_fwx_01_eddy_boundary"
        report = self.case.report.GetSolutionDataPerVariation
        read = report.side_effect
        def invalid(*args):
            row = read(*args)
            if args[0] == "Fields":
                row[0].GetSweepValues.return_value = [501000.]
            return row
        report.side_effect = invalid
        with self.assertRaisesRegex(ValueError, "500 kHz"):
            heat.run(self.case.desktop)
        self.assertFalse(list(self.root.glob("*/regions.csv")))

    def test_late_read_failure_keeps_partial_samples(self):
        report = self.case.report.GetSolutionDataPerVariation
        read = report.side_effect
        def missing(*args):
            if self.case.editor.CreateCylinder.call_count == 9:
                raise RuntimeError("No field data")
            return read(*args)
        report.side_effect = missing
        with self.assertRaisesRegex(RuntimeError, "No field data"):
            heat.run(self.case.desktop)
        folder, = self.root.iterdir()
        summary = (folder/"summary.txt").read_text()
        self.assertIn("INCOMPLETE at via0_2", summary)
        self.assertIn("Foil bodies 0.675000", summary)
        self.assertTrue((folder/"raw_areas.csv").stat().st_size)
        self.assertFalse((folder/"regions.csv").exists())

    def test_reject_bad_split_and_suppress_scores(self):
        # Deliberately change the repeated total. Field and winding report
        # still match on the first read.
        read = heat.power
        def drift(*a):
            value = read(*a)
            return value*1.01 if self.case.editor.CreateCylinder.call_count == 30 and not self.case.masks else value
        with patch.object(heat, "power", drift):
            out = Path(heat.run(self.case.desktop))
        self.assertIn("Partition REVIEW", (out/"summary.txt").read_text())
        with (out/"regions.csv").open() as f:
            self.assertTrue(all(not row["Studio_mW"] and not row["Studio_error_pct"] for row in csv.DictReader(f)))

    def test_source_fallback_checks_both_winding_reports(self):
        self.case.design.GetChildObject.side_effect = AttributeError("no sources")
        self.case.design.ExportConvergence.side_effect = RuntimeError("no history")
        out = Path(heat.run(self.case.desktop))
        summary = (out/"summary.txt").read_text()
        self.assertIn("CHECK current readback", summary)
        self.assertIn("Convergence unavailable", summary)
        self.assertIn("Partition OK", summary)
        self.case.reports["PerWindingSolidLoss(sec)"] = 13.111681
        with self.assertRaisesRegex(ValueError, "reports differ"):
            heat.run(self.case.desktop)
        self.assertEqual(len(list(self.root.glob("*/regions.csv"))), 1)


if __name__ == "__main__":
    unittest.main()
