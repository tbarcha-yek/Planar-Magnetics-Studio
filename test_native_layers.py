"""Offline tests for the saved-field script. The fake data are mathematical fixtures."""
import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

KIT = Path(__file__).resolve().parent / "maxwell_tests" / "native_pair"
SCRIPT = KIT / "17_export_native_layers.py"
spec = importlib.util.spec_from_file_location("export", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def table(folder, name):
    with open(Path(folder)/(name+".csv"), encoding="utf-8") as fp:
        return list(csv.DictReader(fp))


def arg(args, key):
    return args[args.index(key + ":=") + 1]


def mm(args, key):
    return float(arg(args, key)[:-2])


class FakeSolution:
    def __init__(self, freq, real):
        self.freq, self.real, self.released = freq, real, False

    def GetSweepValues(self, axis, si):
        assert axis == "Freq" and si
        return [self.freq]

    def GetRealDataValues(self, expr, si):
        assert si
        return [self.real]

    def IsDataComplex(self, expr):
        return False

    def ReleaseData(self):
        self.released = True


class Design:
    def __init__(self, label):
        self.label = label
        self.freq = 500000.
        self.current = 1.
        self.bad_subregion = False
        self.fail_field = False
        # Layer lower z coordinate in um -> signed net peak A.
        # Individual complex branch currents sum to 1+0j per turn.
        self.sharing = {1970:.8+.2j, 1182:.3-.1j, 394:-.1-.1j,
                        1576:.1-.2j, 788:.2+.5j, 0:.7-.3j,
                        1773:0j, 1379:0j, 985:0j, 591:0j, 197:0j}
        self.fail_sharing = False
        self.named, self.objects, self.reports, self.stack = {}, {}, [], []
        self.points = {"P1": [], "S1": []}
        # Independent PM stack in top to bottom order, heights in um. Distinct
        # point powers in three sectors make swapped signs or labels visible.
        for i, z in enumerate([2005, 1808, 1611, 1414, 1217, 1020, 823, 626, 429, 232, 35], 1):
            name, side = ("S1", 1) if i % 2 else ("P1", -1)
            for y, value in [(-6., .01*i), (6., .02*i), (10., .03*i)]:
                self.points[name].append((side*y,z*.001,value))
        for name, heights, y in (("P1", [1.95,1.56,1.22,.78,.44,.09], -10.),
                                 ("S1", [1.78,1.41,1.01,.62,.21], 10.)):
            self.points[name] += [(y,z,.005) for z in heights] + [(y,9.,.1)]

    def GetName(self): return self.label
    def GetDesignType(self): return "Maxwell 3D"
    def GetSolutionType(self): return m.TYPES[self.label]
    def SetActiveEditor(self, name): return self
    def GetModelUnits(self): return "mm"
    def GetActiveCoordinateSystem(self): return "Global"
    def GetFaceIDs(self, name):
        return ([1,2] if name=="P1" else [3,4]) + [
            10+197*j+offset for j in range(11) for offset in (0,70)
            if j%2 == (1 if name=="P1" else 0)]

    def GetSetups(self): return ["Setup1"]
    def GetModule(self, name): return self
    def GetEddyEffect(self, name): return True
    def GetDisplacementCurrent(self, name): return False
    def GetObjectsInGroup(self, group):
        return {"Solids": m.SOLIDS, "Sheets": [], "Non Model": list(self.objects)}[group]

    def GetFaceByPosition(self, args):
        if mm(args,"XPosition") == 6. and mm(args,"YPosition") == 0.:
            return 10 + round(1000*mm(args,"ZPosition"))
        assert arg(args, "ZPosition") == "11.820000mm"
        return next(i for i, (name,x,y) in enumerate(m.WALL_PINS,1)
                    if x==arg(args,"XPosition") and y==arg(args,"YPosition"))

    def CreateBox(self, args, attrs):
        assert arg(attrs, "Flags") == "NonModel#"
        x, y, z = (mm(args, ax+"Position") for ax in "XYZ")
        if y == -.5:
            assert x == 0. and mm(args,"XSize") == 14.
        self.objects[arg(attrs,"Name")] = x, y, y+mm(args,"YSize"), z, z+mm(args,"ZSize")

    def CreateCylinder(self, args, attrs):
        assert arg(attrs,"Flags") == "NonModel#"
        z, r = mm(args,"ZCenter"), mm(args,"Radius")
        self.objects[arg(attrs,"Name")] = -r,-r,r,z,z+mm(args,"Height")

    def Delete(self, args): del self.objects[arg(args,"Selections")]
    def CalcStack(self, command):
        assert command == "clear"
        self.stack = []

    def EnterQty(self,v): self.stack.append(v)
    def EnterVol(self,v): self.stack.append(v)
    def EnterVector(self,v): self.stack.append(v)
    def CalcOp(self,v): self.stack.append(v)
    def AddNamedExpression(self,name,kind): self.named[name] = self.stack[:]
    def DeleteNamedExpr(self,name): del self.named[name]

    def GetSolutionDataPerVariation(self, kind, solution, context, families, exprs):
        assert solution == "Setup1 : LastAdaptive"
        if kind != "Fields":
            assert exprs == ["SolidLoss"]
            value = .001*sum(p for pts in self.points.values() for y,z,p in pts)
        else:
            assert families == ["Freq:=", ["All"], "Phase:=", ["0deg"]]
            ops = self.named[exprs[0]]
            assert ops[-1] == "Integrate"
            if "Domain" in ops:
                assert ops[-3] == "Domain"
                x,y0,y1,z0,z1 = self.objects[ops[-2]]
                body = ops[-4]
            else:
                x,y0,y1,z0,z1 = -14.,-14.,14.,0.,11.82
                body = ops[-2]
            if "Conj" in ops:
                assert ops[:6] == ["J","J","Conj","Dot","Real",body]
                if self.fail_field:
                    raise ValueError("Simulated missing field")
                value = 44130128.1/500.*sum(p for y,z,p in self.points[body] if y0<y<y1 and z0<z<z1)
                if self.bad_subregion and z1-z0 < .071 and y0 == 0.:
                    value *= 2
            elif y0 == -.5:
                assert ops[:3] == ["J",[0.,-1.,0.],"Dot"]
                assert x == 0 and y1 == .5 and abs(z1-z0-.070) < 1e-9
                if self.fail_sharing:
                    raise RuntimeError("Missing vector field")
                current = self.sharing[round(z0*1000)]
                assert ops[3] in ("Real","Imag")
                value = .001*(current.real if ops[3]=="Real" else current.imag)
            else:
                assert ops[:3] == ["J",[0.,0.,-1.],"Dot"] and z0 == 6. and z1 == 7.
                value = self.current*(.001 if x == 0 else -.001) if body=="S1" and ops[3]=="Real" else 0.
        row = FakeSolution(self.freq, value)
        self.reports.append(row)
        return [row]


class Desktop:
    def __init__(self):
        self.designs = {name: Design(name) for name in m.DESIGNS}
        self.active = m.TW

    def GetActiveProject(self): return self
    def GetTopDesignList(self): return list(self.designs)
    def GetActiveDesign(self): return self.designs[self.active]
    def SetActiveDesign(self,name):
        self.active = name
        return self.GetActiveDesign()

    def AddMessage(self,project,design,severity,message): self.severity = severity


class LayerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.desktop = Desktop()

    def tearDown(self):
        self.assertEqual(self.desktop.active, m.TW)
        for d in self.desktop.designs.values():
            self.assertFalse(d.objects or d.named or d.stack)
            self.assertTrue(all(r.released for r in d.reports))

    def test_distributed_exporter_matches_source(self):
        from zipfile import ZipFile
        with ZipFile(KIT / "PM_FWX_01_Native_Maxwell.zip") as archive:
            self.assertEqual(archive.read(SCRIPT.name), SCRIPT.read_bytes())
            self.assertIn("LAYERS.md", archive.namelist())

    def test_coverage(self):
        for name, count in (("P1",5),("S1",6)):
            parts = list(m.intervals(name))
            self.assertEqual(sum(foil for foil,*rest in parts),count)
            self.assertEqual(parts[0][3],2.04)
            self.assertEqual(parts[-1][2],0.)
            for item,nxt in zip(parts,parts[1:]):
                self.assertEqual(item[2],nxt[3])

    def test_full_export(self):
        folder = m.run(self.desktop,self.tmp.name)
        self.assertEqual(self.desktop.severity,0)
        self.assertEqual(len(table(folder,"layers")),22)
        self.assertEqual(len(table(folder,"radial")),22)
        self.assertEqual(len(table(folder,"totals")),4)
        self.assertEqual(len(table(folder,"currents")),8)
        self.assertEqual(len(table(folder,"gaps")),22)
        for row in table(folder,"layers"):
            i = int(row["layer"][1:])
            for col, scale in (("slab",.06),("opposite",.01),("facing",.02),("tips",.03)):
                self.assertAlmostEqual(float(row[col+"_mW"]),i*scale)
        for row in table(folder,"radial"):
            self.assertAlmostEqual(float(row["r_le_9p525_mW"]),.03*int(row["layer"][1:]))
        for row in table(folder,"checks"):
            self.assertEqual(row["status"],"OK")
        for row in table(folder,"totals"):
            self.assertAlmostEqual(float(row["leads_mW"]),.1)
            self.assertAlmostEqual(float(row["gaps_mW"]), .03 if row["winding"]=="P1" else .025)

    def test_complex_sharing(self):
        folder = m.run(self.desktop,self.tmp.name)
        rows = table(folder,"sharing")
        self.assertEqual(len(rows),22)
        self.assertEqual(list(rows[0]),["design","winding","layer","real_A","imag_A"])
        self.assertEqual(len(table(folder,"sharing_checks")),14)
        self.assertTrue(all(row["status"]=="OK" for row in table(folder,"sharing_checks")))
        for row in rows:
            key = int(row["layer"][1:])
            self.assertEqual(row["winding"],"P1" if key%2 == 0 else "S1")
            current = complex(float(row["real_A"]),float(row["imag_A"]))
            self.assertAlmostEqual(current,self.desktop.designs[row["design"]].sharing[197*(11-key)])

    def test_reversed_turn_and_open_primary(self):
        d = self.desktop.designs[m.AP]
        for low in (1970,1182,394):
            d.sharing[low] *= -1.
        d.sharing[197] = .021j
        folder = m.run(self.desktop,self.tmp.name)
        issues = [(r["group"],r["status"]) for r in table(folder,"sharing_checks") if r["status"]!="OK"]
        self.assertEqual(issues,[("P1_L10","CHECK"),("S1_t1","REVERSED")])
        self.assertEqual(len(table(folder,"layers")),22)
        self.assertEqual([r["status"] for r in table(folder,"status")],["COMPLETE","CHECK"])

    def test_missing_sharing_preserves_heat(self):
        self.desktop.designs[m.TW].fail_sharing = True
        folder = m.run(self.desktop,self.tmp.name)
        self.assertEqual([r["status"] for r in table(folder,"status")],["CHECK","COMPLETE"])
        self.assertEqual(len(table(folder,"layers")),22)
        self.assertEqual(len(table(folder,"radial")),22)
        self.assertEqual([r["design"] for r in table(folder,"sharing")],[m.AP]*11)

    def test_failed_balance(self):
        self.desktop.designs[m.AP].bad_subregion = True
        folder = m.run(self.desktop,self.tmp.name)
        self.assertEqual([r["status"] for r in table(folder,"status")],["COMPLETE","CHECK"])
        self.assertEqual(self.desktop.severity,1)

    def test_failed_radial_preserves_slabs(self):
        with patch.object(self.desktop.designs[m.TW],"CreateCylinder",side_effect=RuntimeError("No support")):
            folder = m.run(self.desktop,self.tmp.name)
        self.assertEqual([r["status"] for r in table(folder,"status")],["CHECK","COMPLETE"])
        self.assertEqual(len(table(folder,"layers")),22)
        self.assertEqual([r["design"] for r in table(folder,"radial")],[m.AP]*11)

    def test_changed_foil_height(self):
        with patch.object(self.desktop.designs[m.TW],"GetFaceIDs",return_value=[1,2,3,4]):
            with self.assertRaisesRegex(ValueError,"Unexpected foil face"):
                m.verify(self.desktop.designs[m.TW],m.TW,lambda msg: None)

    def test_failure_preserves_other_design(self):
        self.desktop.designs[m.TW].fail_field = True
        with self.assertRaises(RuntimeError):
            m.run(self.desktop,self.tmp.name)
        folder = next(Path(self.tmp.name).iterdir())
        self.assertEqual([r["status"] for r in table(folder,"status")],["INCOMPLETE","COMPLETE"])
        self.assertEqual(len(table(folder,"layers")),11)

    def test_wrong_frequency_and_current(self):
        self.desktop.designs[m.TW].freq = 400000.
        self.desktop.designs[m.AP].current = .7
        with self.assertRaises(RuntimeError):
            m.run(self.desktop,self.tmp.name)
        folder = next(Path(self.tmp.name).iterdir())
        self.assertFalse((folder/"layers.csv").exists())
        self.assertEqual(self.desktop.severity,2)


if __name__ == "__main__":
    unittest.main()
