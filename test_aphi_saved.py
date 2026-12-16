"""Exercise the standalone Case C diagnostic on synthetic saved reports."""
import ast
from pathlib import Path
import runpy
from shutil import copyfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from maxwell_tests.aphi_2026 import _zones


SCRIPT = Path(__file__).resolve().parent / "maxwell_tests" / "aphi_2026" / "04_check_C_saved.py"


def pins():
    for winding in ("PM_W01", "PM_W02"):
        for side, suffix in (("IN", ""), ("OUT", "_ref")):
            for i in range(1, 5):
                yield f"PM_PCB1_{winding}_PM_Lands_{winding}_{side}_0{i}{suffix}"


class Reports:
    def __init__(self, mode):
        self.mode = mode
        self.released = []

    def GetAvailableSolutions(self, kind):
        return ["Setup1 : AdaptivePass", "Setup1 : LastAdaptive"]

    def GetAllCategories(self, *args):
        return ["Terminal Current", "Terminal Voltage", "Loss", "L", "R"]

    def GetAllQuantities(self, kind, table, sol, ctx, group):
        if group == "Loss":
            return ["SolidLoss", "PerWindingSolidLoss(x)"]
        if group in ("L", "R"):
            return [f"{group}({p},{p})" for p in pins()]
        names = [f"{group.replace(' ', '')}({p})" for p in pins()]
        if group == "Terminal Current":
            names.append("TerminalCurrent(PM_PCB1_PM_W02)")  # Do not double count.
        return names

    @staticmethod
    def value(expr):
        if expr == "SolidLoss":
            return .00403
        if expr.startswith(("L(", "R(")):
            return 0. if expr.startswith("L") else float("nan")
        if expr == "TerminalCurrent(PM_PCB1_PM_W02)":
            return 1.
        if expr.startswith("TerminalVoltage"):
            return .00806 + 66j if "W02_IN" in expr else 0j
        # The imaginary terms cancel within each four-pin group.
        current = .25 if "W02_" in expr else 0.
        current += .03j if "_01" in expr or "_03" in expr else -.03j
        return -current if "_OUT" in expr else current

    def GetSolutionDataPerVariation(self, kind, sol, ctx, families, expressions):
        expr, = expressions
        if self.mode == "empty" or (self.mode == "no_voltage" and expr.startswith("TerminalVoltage")):
            return []
        if "AdaptivePass" in sol:
            axis, data = [11, 12, 13, 14], [.00401, .00402, .00403, float("nan")]
        else:
            axis, data = [400000 if self.mode == "wrong_freq" else 500000], [self.value(expr)]
        i = len(self.released)
        self.released.append(False)
        return [SimpleNamespace(
            GetSweepValues=lambda name, si: axis,
            GetRealDataValues=lambda name, si: [z.real * (1 if si else 1000) for z in data],
            GetImagDataValues=lambda name, si: [z.imag for z in data],
            IsDataComplex=lambda name: any(z.imag for z in data),
            GetDataUnits=lambda name: "mW" if name == "SolidLoss" else "",
            ReleaseData=lambda: self.released.__setitem__(i, True),
        )]


class SavedCaseTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        path = copyfile(SCRIPT, self.folder / SCRIPT.name)
        self.reader = runpy.run_path(str(path))["run"]
        (self.folder / "summary.txt").write_text(
            "Example / PM_C_Pads | Setup1 : LastAdaptive\nPCB 35 35 70\n", encoding="utf-8")
        self.boxes = self.folder / "board_boxes.csv"
        self.boxes.write_text(
            "zone,winding,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,mW\n" +
            "".join(f"{key},{owner},{','.join(map(str, bounds))},1\n"
                    for key, owner, bounds in _zones.regions()), encoding="utf-8")

    def trial(self, mode="ok", project="Example", name="PM_C_Pads"):
        reports = Reports(mode)
        design = SimpleNamespace(GetName=lambda: name, GetSolutionType=lambda: "AC Magnetic APhi",
                                 GetModule={"ReportSetup": reports}.__getitem__)
        active = SimpleNamespace(GetActiveDesign=lambda: design, GetName=lambda: project)
        desktop = SimpleNamespace(GetActiveProject=lambda: active, AddMessage=lambda *args: None)
        result = Path(self.reader(desktop))
        self.assertTrue(all(reports.released))
        self.assertNotIn("Traceback", (result.parent / "details.txt").read_text(encoding="utf-8"))
        return result.read_text(encoding="utf-8")

    def test_partial_solve_preserves_valid_passes_and_independent_loss(self):
        text = self.trial()
        self.assertIn("Solid Loss 0.00403 W = 4.03 mW", text)
        self.assertIn("03 / native Solid Loss = 17.369727", text)
        self.assertIn("13 = 4.03", text)
        self.assertNotIn("14 =", text)
        self.assertIn("No valid sampled contact diagonals", text)

    def test_pin_phasors_and_peak_power(self):
        text = self.trial()
        for label, expected in (("P1 IN", "+0"), ("S1 IN", "+1"), ("S1 OUT", "-1")):
            self.assertIn(f"{label:<6}  four-pin current sum  {expected} +0j A", text)
        self.assertIn("0.5 Re sum(V conj(I)) = 0.00403 W", text)

    def test_missing_or_wrong_frequency_reports_are_not_zeros(self):
        for mode in ("empty", "wrong_freq"):
            with self.subTest(mode=mode):
                text = self.trial(mode)
                self.assertIn("No usable native", text)
                self.assertNotIn("03 / native", text)
                self.assertNotIn("Re sum", text)

    def test_missing_voltage_preserves_current_without_inferring_power(self):
        text = self.trial("no_voltage")
        self.assertIn("four-pin current sum", text)
        self.assertNotIn("Re sum", text)

    def test_reject_different_project_or_truncated_boxes(self):
        self.assertNotIn("03 / native", self.trial(project="Other"))
        self.boxes.write_text(self.boxes.read_text().splitlines()[0] + "\n")
        self.assertNotIn("03 / native", self.trial())

    def test_wrong_design(self):
        with self.assertRaises(ValueError):
            self.trial(name="PM_B_Wall_R2")

    def test_aedt_calls_are_read_only(self):
        calls = {n.func.attr for n in ast.walk(ast.parse(SCRIPT.read_bytes()))
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr[0].isupper()}
        allowed = {"GetSolutionDataPerVariation", "GetSweepValues", "GetRealDataValues",
                   "GetImagDataValues", "IsDataComplex", "GetDataUnits", "GetAvailableSolutions",
                   "ReleaseData", "GetAllCategories", "GetAllQuantities", "GetActiveProject",
                   "GetActiveDesign", "GetName", "GetSolutionType", "GetModule", "AddMessage",
                   "Initialize"}
        self.assertFalse(calls - allowed, calls - allowed)
