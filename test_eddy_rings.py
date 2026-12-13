"""Regression tests for the physical-to-electrical mapping of solid foil rings."""
import planar_magnetics_toolkit as pm
from planar_magnetics_eddy_rings import ring_script
from test_q3d_layers import _Design, keyed, mm, replay


class EddyRingTests(_Design):
    def build(self, plan, stack):
        path = self.base / "rings.py"
        pm.export_maxwell_eddy_script(path, self.d, plan, stack, core=self.core,
                                     f_hz=500000, sweep_start_hz=500000, sweep_stop_hz=500000,
                                     temp_C=100, drive="current")
        text = ring_script(path.read_text(encoding="utf-8"), self.d, plan, stack)
        path.write_text(text, encoding="utf-8")
        return text, replay(path)

    def test_solid_rings_follow_actual_foil_elevations_and_terminal_polarity(self):
        plan, stack = self.platform
        text, calls = self.build(plan, stack)
        self.assertNotIn("JMP_", text)
        self.assertNotIn("VIA_", text)
        self.assertNotIn("PIN_", text)
        cylinders = {keyed(args[1])["Name"]: keyed(args[0])
                     for op, args in calls if op == "CreateCylinder"}
        sections = {keyed(args[1])["Name"]: keyed(args[0])
                    for op, args in calls if op == "CreateRectangle"}
        placed = pm.assemble_stack3d(self.d, plan, stack)[0]
        for p in placed:
            body = "Foil_L%02d" % (p.layer + 1)
            section = sections["Section_L%02d" % (p.layer + 1)]
            self.assertAlmostEqual(mm(cylinders[body]["Radius"]), self.d.r_out_win)
            self.assertAlmostEqual(mm(cylinders[body+"_Hole"]["Radius"]), self.d.r_in_win)
            self.assertAlmostEqual(mm(cylinders[body]["ZCenter"]), p.z_mm)
            self.assertAlmostEqual(mm(cylinders[body]["Height"]), 0.07)
            self.assertAlmostEqual(mm(section["ZStart"]), p.z_mm)
            self.assertAlmostEqual(mm(section["YStart"]), -self.d.r_out_win if p.winding == "P1" else self.d.r_in_win)
            self.assertEqual(section["WhichAxis"], "X")
        cuts = [(keyed(sel)["Blank Parts"], keyed(sel)["Tool Parts"], keyed(options)["KeepOriginals"])
                for op, args in calls if op == "Subtract" for sel, options in [args]]
        names = ["Foil_L%02d" % i for i in range(1,12)]
        for name in names:
            self.assertIn((name, name+"_Hole", False), cuts)
        self.assertIn(("PCB", ",".join(names), True), cuts)

    def test_matrix_joins_use_actual_coils_and_all_reported_cross_terms(self):
        plan, stack = self.platform
        _, calls = self.build(plan, stack)
        reductions = [(args[2][0][5:], keyed(args[2])["Type"], keyed(args[2])["Sources"])
                      for op, args in calls if op == "AddReduceOp"]
        self.assertEqual(reductions, [
            ("pri", "Join in Series", "Source_L02,Source_L04,Source_L06,Source_L08,Source_L10"),
            ("sec_T1", "Join in Parallel", "Source_L01,Source_L05,Source_L09"),
            ("sec_T2", "Join in Parallel", "Source_L03,Source_L07,Source_L11"),
            ("sec", "Join in Series", "sec_T1,sec_T2")])
        sources = [keyed(args[0]) for op, args in calls if op == "AssignWindingGroup"]
        self.assertTrue(all(s["ParallelBranchesNum"] == "1" and s["IsSolid"] for s in sources))
        self.assertEqual([s["Current"] for s in sources].count("0A"), 10)
        reports = {args[0]: args for op,args in calls if op == "CreateReport"}
        self.assertEqual(keyed(reports["Winding R"][4])["Matrix"], "Windings")
        self.assertEqual(keyed(reports["Winding R"][6])["Y Component"],
                         ["R(pri,pri)", "R(pri,sec)", "R(sec,pri)", "R(sec,sec)"])
        power = keyed(reports["Balanced copper loss"][6])["Y Component"][0]
        self.assertIn("(1A)*(2.5A)*R(pri,sec)", power)
        self.assertIn("(2.5A)*(1A)*R(sec,pri)", power)

    def test_single_foil_uses_original_matrix_without_artificial_reduction(self):
        plan = pm.WindingPlan("inductor", [pm.Winding("P1", "primary", 1)])
        stack = pm.Stackup(["P1"], cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        _, calls = self.build(plan, stack)
        self.assertFalse(any(op == "AddReduceOp" for op, args in calls))
        matrix_report = next(args for op,args in calls if op == "CreateReport" and args[0] == "Winding R")
        self.assertNotIn("Matrix:=", matrix_report[4])
        self.assertEqual(keyed(matrix_report[6])["Y Component"], ["R(pri,pri)"])
