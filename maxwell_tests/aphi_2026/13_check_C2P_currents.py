# -*- coding: utf-8 -*-
"""PM_FWX_01 C2P signed current and loss checks. AEDT 2026 R1.4.

Run from Tools > Run Script on the saved, unmodified PM_C2P_Pins_OpenP1.
Use Global and mm. Finish other Fields Calculator work first. The script
clears the calculator stack and creates temporary non-model sample objects
and expressions. It does not solve, save or change excitations.
No helper files or via CSV needed. Results go beside this script under
runs/check_C2P_*/currents.txt, measurements.csv and run_log.txt.

The two upper cuts have no S1 foil or pad inside the gap. Each direct
sheet samples signed -Jz. The second check uses a central 80 um slab
and divides the integral by thickness in metres. The two foil body checks
average over 0.30 mm along Y and report each turn's 3-layer current sum.
All use the SAME saved field. They test the field readout and conservation,
using no new solve. Assumes the C2P topology and displacement off.
"""
from __future__ import print_function
from contextlib import contextmanager
import io
import math
import os
import re
import tempfile
import traceback
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LABELS = {"C2P": "PM_C2P_Pins_OpenP1"}
FREQ = 500000
SOLUTION = "Setup1 : LastAdaptive"
SIGMA = 44130128.1
TOL = 0.02  # Diagnostic threshold in A for a 1 A drive.

def _pad_proxy_names(design, bindings):
    """Map the imported layout definitions to actual Maxwell excitation names."""
    excitations = design.GetChildObject("Excitations")
    nodes = {}
    for name in excitations.GetChildNames():
        node = excitations.GetChildObject(name)
        props = list(node.GetPropNames())
        if "Definition Port Name" in props:
            original = str(node.GetPropValue("Definition Port Name"))
            if original in nodes:
                raise RuntimeError("Two Maxwell proxy ports reference the same layout port " + original)
            nodes[original] = str(name)
    if set(nodes) != set(port for winding, port in bindings):
        raise RuntimeError("Layout port definitions and imported Maxwell proxy ports differ. "
                           "Expected %s; found %s." % (list(bindings), sorted(nodes)))
    return dict((winding, nodes[port]) for winding, port in bindings)


def _pad_read_si(text, unit):
    """Read an AEDT literal from an excitation with explicit or implicit SI unit."""
    match = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-z]*)\s*$",
                     str(text))
    if not match:
        raise ValueError("Unexpected proxy excitation value: %s" % text)
    factor = {"": 1., unit: 1., "m" + unit: .001, "u" + unit: 1.e-6, "k" + unit: 1000.}
    if match.group(2) not in factor:
        raise ValueError("Unexpected proxy excitation unit: %s" % text)
    return float(match.group(1)) * factor[match.group(2)]


def aphi(d):
    if not d or d.GetDesignType() != "Maxwell 3D":
        return False
    text = (u"%s" % d.GetSolutionType()).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z]", "", text) in ("acmagneticaphi", "acmagneticaphiformulation",
                                         "eddycurrentaphi", "eddycurrentaphiformulation")


def check(d, case, log):
    if not aphi(d) or d.GetName().split(";")[-1] != LABELS[case]:
        raise ValueError("Activate the unmodified "+LABELS[case]+" AC Magnetic A-Phi design.")
    ed = d.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or str(ed.GetModelUnits()).lower() != "mm":
        raise ValueError("Use Global coordinates and mm.")
    if "Setup1" not in list(d.GetModule("AnalysisSetup").GetSetups() or []):
        raise ValueError("Missing Setup1.")
    try:
        setup = d.GetChildObject("Analysis").GetChildObject("Setup1")
        if "Frequency" not in list(setup.GetPropNames() or []):
            raise ValueError("Frequency not exposed.")
        hz = float(setup.GetPropSIValue("Frequency"))
        if math.isnan(hz):
            raise ValueError("Frequency not available.")
    except Exception:
        log("CHECK Setup1 frequency property unavailable. Verify its nominal setting in the UI.")
    else:
        if not abs(hz-FREQ) < 0.01:
            raise ValueError("Expected 500 kHz. Found %s Hz." % hz)
    solids = set(ed.GetObjectsInGroup("Solids") or [])
    known = set(("CORE_TOP", "CORE_BOT", "Region"))
    if not known.issubset(solids) or solids.intersection(("P1", "S1", "PCB")):
        raise ValueError("Unexpected geometry. Verify the active project and the supplied fixture.")
    boundary = d.GetModule("BoundarySetup")
    missing = []
    for name in sorted(known):
        try:
            state = str(boundary.GetDisplacementCurrent(name)).strip().lower()
        except Exception:
            state = ""
        if state in ("true", "1", "-1"):
            raise ValueError("Displacement current reads ON for "+name+". This comparison requires OFF.")
        if state not in ("false", "0"):
            missing.append(name)
    if missing:
        log("CHECK Verify global displacement OFF. No readback on "+", ".join(missing))
    else:
        log("Displacement reads OFF on "+", ".join(sorted(known)))
    return ed


def drive(d, log):
    ports = _pad_proxy_names(d, [("S1", "PM_W02")])
    tree = d.GetChildObject("Excitations")
    port = ports["S1"]
    if set(tree.GetChildNames() or []) != set([port]):
        raise ValueError("Expected a single S1 port and open primary.")
    node = tree.GetChildObject(port)
    if (str(node.GetPropValue("Excitation Type")).strip().lower() != "current" or
            str(node.GetPropValue("Negative Terminal")).strip().lower() != "ideal ground" or
            not abs(_pad_read_si(node.GetPropValue("Current"), "A") - 1.) < 1.e-9):
        raise ValueError("Expected C2P with 1 A peak and Ideal Ground.")
    phase = False
    for key in list(node.GetPropNames() or []):
        if simple(key) in ("phase", "currentphase", "phaseangle"):
            phase = True
            if not abs(_pad_read_si(node.GetPropValue(key), "deg")) < 1.e-8:
                raise ValueError("Expected zero phase.")
        if simple(key) == "directionswapped":
            if str(node.GetPropValue(key)).strip().lower() in ("1", "-1", "true", "yes", "checked"):
                raise ValueError("Expected C2P with original direction.")
    if not phase:
        log("CHECK Confirm phase is 0 degrees. Phase readback unavailable.")
    log("S1 proxy %s at 1 A peak with Ideal Ground." % port)
    return port


@contextmanager
def mask(ed, bounds):
    x0, x1, y0, y1, z0, z1 = bounds
    if not (-14 <= x0 < x1 <= 14 and -14 <= y0 < y1 <= 14 and 0 <= z0 < z1 <= 11.82):
        raise ValueError("Invalid copper sampling volume.")
    name = "FWX_zone_"+uuid.uuid4().hex[:12]
    args = ["NAME:BoxParameters"]
    for axis, a, b in (("X", x0, x1), ("Y", y0, y1), ("Z", z0, z1)):
        args += [axis+"Position:=", "%.8fmm" % a, axis+"Size:=", "%.8fmm" % (b-a)]
    ed.CreateBox(args, ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
                        "Color:=", "(120 160 190)", "Transparency:=", .95,
                        "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
                        "SolveInside:=", False])
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise ValueError("Could not verify non-model integration box.")
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def simple(name):
    return re.sub("[^a-z0-9]", "", str(name).lower())



# Nominal center coordinates for the direct -Z midgap sections, in mm.
BARRELS = {
    "V007": (
        (3.269488882, 10.580693146),
        (1.894410881, 10.911087591),
        (2.416752659, 10.058351368),
        (2.747147104, 11.433429369),
    ),
    "V008": (
        (0.707106781, 11.051724978),
        (-0.707106781, 11.051724978),
        (0.000000000, 10.344618197),
        (0.000000000, 11.758831760),
    ),
    "V009": (
        (-1.894410881, 10.911087591),
        (-3.269488882, 10.580693146),
        (-2.416752659, 10.058351368),
        (-2.747147104, 11.433429369),
    ),
}

GAPS = (("01-02", 1.9065), ("02-03", 1.7095))
GROUPS = (("V007", 1.30, 3.95), ("V008", -1.30, 1.30),
          ("V009", -3.95, -1.30), ("ALL", -3.95, 3.95))
TURNS = ((1, 5, 9), (3, 7, 11))
DOWN = (0., 0., -1.)


@contextmanager
def sheet(ed, bounds):
    x0, x1, y0, y1, z, z2 = bounds
    if not (-4 <= x0 < x1 <= 4 and 9.5 <= y0 < y1 <= 12.3 and z == z2
            and z in (1.9065, 1.7095)):
        raise ValueError("Invalid C2P via section.")
    name = "FWX_cut_" + uuid.uuid4().hex[:12]
    ed.CreateRectangle(["NAME:RectangleParameters", "IsCovered:=", True,
        "XStart:=", "%.9fmm" % x0, "YStart:=", "%.9fmm" % y0, "ZStart:=", "%.9fmm" % z,
        "Width:=", "%.9fmm" % (x1-x0), "Height:=", "%.9fmm" % (y1-y0),
        "WhichAxis:=", "Z"], ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
        "Color:=", "(120 160 190)", "Transparency:=", .95, "PartCoordinateSystem:=", "Global",
        "MaterialValue:=", '"vacuum"', "SolveInside:=", False])
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise ValueError("Could not verify non-model integration sheet.")
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def sample(d, name, surface, unit, part):
    """A signed component of J or the real J dot conjugate(J), integrated in SI."""
    fields = d.GetModule("FieldsReporter")
    report = d.GetModule("ReportSetup")
    expr = "FWX_read_" + uuid.uuid4().hex[:12]
    data = []
    added = False
    fields.CalcStack("clear")
    try:
        fields.EnterQty("J")
        if unit is None:
            fields.EnterQty("J")
            fields.CalcOp("Conj")
        else:
            fields.EnterVector(list(unit))
        fields.CalcOp("Dot")
        fields.CalcOp(part)
        if surface:
            fields.EnterSurf(name)
        else:
            fields.EnterVol(name)
        fields.CalcOp("Integrate")
        fields.AddNamedExpression(expr, "Fields")
        added = True
        data = list(report.GetSolutionDataPerVariation(
            "Fields", SOLUTION, [], ["Freq:=", ["All"], "Phase:=", ["0deg"]], [expr]) or [])
        if len(data) != 1:
            raise ValueError("Missing or ambiguous saved variation.")
        row = data[0]
        hz = list(row.GetSweepValues("Freq", True))
        vals = list(row.GetRealDataValues(expr, True))
        if len(hz) != 1 or len(vals) != 1 or not abs(float(hz[0])-FREQ) < .5:
            raise ValueError("Expected one saved 500 kHz field sample.")
        if row.IsDataComplex(expr):
            imag = list(row.GetImagDataValues(expr, True))
            if len(imag) != 1 or float(imag[0]) != 0.:
                raise ValueError("Expected a real field component.")
        v = float(vals[0])
        if math.isnan(v) or math.isinf(v) or (unit is None and v < 0.):
            raise ValueError("Invalid field sample.")
        return v
    finally:
        for entry in data:
            try:
                entry.ReleaseData()
            except Exception:
                pass
        try:
            if added:
                fields.DeleteNamedExpr(expr)
        finally:
            fields.CalcStack("clear")


def measure(d, ed, bounds, unit):
    surface = bounds[4] == bounds[5]
    geometry = sheet if surface else mask
    with geometry(ed, bounds) as name:
        a = sample(d, name, surface, unit, "Real")
        if unit is None:
            return 500.*a/SIGMA
        b = sample(d, name, surface, unit, "Imag")
        scale = 1.
        if not surface:
            axis = next(i for i in range(3) if abs(unit[i]) == 1.)
            scale = (bounds[2*axis+1]-bounds[2*axis])*1.e-3
        return complex(a, b)/scale


def foil_bounds(layer, sign):
    z = (11-layer)*.197
    # No caps or other conductor layers in these windows at either side of the post.
    return ((4.15, 9.88) if sign == 1 else (-9.88, -4.15)) + (
        -.15, .15, max(0., round(z-.03, 6)), min(2.04, round(z+.10, 6)))


def windows():
    # The four sub-volumes below partition the entire exporter-12 L01_S1_2 box.
    # XY labels describe location only. No individual via loss is inferred.
    yield "strip", (-2.7, 2.7, -9.69, 14., 1.9065, 2.04)
    yield "body", (-2.7, 2.7, -9.69, 9.58, 1.9065, 2.04)
    yield "out_side", (-2.7, -1.30, 9.58, 14., 1.9065, 2.04)
    yield "middle", (-1.30, 1.30, 9.58, 14., 1.9065, 2.04)
    yield "in_side", (1.30, 2.7, 9.58, 14., 1.9065, 2.04)
    for tag, x in (("cap_in", 2.581950), ("cap_out", -2.581950)):
        yield tag, (x-.9775, x+.9775, 10.74589-.9775, 10.74589+.9775, 2.04, 2.14)


def show(v):
    if v is None:
        return "     unavailable      "
    return "%+.5f%+.5fj" % (v.real, v.imag)


def total(vals):
    if any(v is None for v in vals):
        return None
    return sum(vals)


def evaluate(read, title):
    lines = [title + "   |   " + SOLUTION, "500 kHz saved fields required. S1 1 A peak, open P1. All currents in A.",
             "Via cuts use -Z positive. Expected V009 = -1+j0 and ALL = 0+j0.",
             "Gap     Method     V007                  V008                  V009                  ALL (direct)          |sum of groups|"]
    flags = []
    def compare(tag, a, b, tol=TOL):
        if a is not None and b is not None and abs(a-b) > tol:
            flags.append(tag)
    for label, z in GAPS:
        rows = {}
        for method, dz in (("sheet", 0.), ("slab", .040)):
            row = {}
            for group, x0, x1 in GROUPS:
                box = (x0, x1, 9.55, 12.25, z-dz, z+dz)
                row[group] = read(label+"_"+method+"_"+group, box, DOWN)
            rows[method] = row
            vs = [row[g[0]] for g in GROUPS]
            combined = total(vs[:3])
            value = "n/a" if combined is None else "%.5f" % abs(combined)
            lines.append("%-8s%-11s%s  %s" % (label, method, "  ".join("%-20s" % show(v) for v in vs), value))
            prefix = label+" "+method
            compare(prefix+" return", row["V009"], -1.)
            compare(prefix+" all S1", row["ALL"], 0.)
            compare(prefix+" partition", combined, row["ALL"])
        for group, _, _ in GROUPS:
            compare(label+" "+group+" sheet vs slab", rows["sheet"][group], rows["slab"][group])
        if rows["sheet"]["V009"] is not None:
            vals = []
            for i, (x, y) in enumerate(BARRELS["V009"]):
                # 0.30 mm half-width encloses a barrel of radius 0.25 mm.
                vals.append(read(label+"_sheet_V009_%02d" % (i+1),
                           (x-.30, x+.30, y-.30, y+.30, z, z), DOWN))
            lines.append("V009 01..04 sheet  " + "  ".join(show(v) for v in vals))
            compare(label+" V009 individual vs group", total(vals), rows["sheet"]["V009"])
    lines += ["", "Foil sections at Y=0, averaged over 0.30 mm. Expected +1+j0 per turn on each side.",
              "Side       Direction    T1 (L01+05+09)           T2 (L03+07+11)"]
    for sign in (1, -1):
        side = "right" if sign == 1 else "left"
        vals = []
        for j, layers in enumerate(TURNS):
            val = total([read(side+"_L%02d" % layer, foil_bounds(layer, sign),
                              (0., -float(sign), 0.)) for layer in layers])
            compare(side+" T%d" % (j+1), val, 1.)
            vals.append(val)
        lines.append("%-11s%-13s%-25s%s" % (side, "-Y" if sign == 1 else "+Y", show(vals[0]), show(vals[1])))
    heat = dict((name, read(name, box, None)) for name, box in windows())
    def mw(tag):
        return "n/a" if heat[tag] is None else "%.6f" % heat[tag]
    parts = ("out_side", "middle", "in_side", "body")
    aggregate = total([heat[k] for k in parts])
    if heat["strip"] is not None:
        compare("L01 heat partition", aggregate, heat["strip"], max(1.e-6, .02*heat["strip"]))
    lines += ["", "L01_S1_2 strip "+mw("strip")+" mW. Its four nonoverlapping parts in mW",
              "OUT side "+mw("out_side")+"   middle "+mw("middle")+"   IN side "+mw("in_side")+"   below Y=9.58 "+mw("body"),
              "Separate cap heat in mW   IN "+mw("cap_in")+"   OUT "+mw("cap_out"),
              "Side labels describe regions of the board. Each may include multiple copper features.",
              "Sheet = exact midgap location. Slab = average across central 80 um. Same field solution.",
              "Diagnostic flags use 0.02 A absolute or 2% for the heat partition. See measurements.csv for details."]
    if flags:
        lines.append("CHECK " + ", ".join(flags))
    return lines, flags


def run(desktop):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    folder = tempfile.mkdtemp(prefix="check_C2P_", dir=root)
    result = os.path.join(folder, "currents.txt")
    logfile = os.path.join(folder, "run_log.txt")
    issues = []
    count = [0, 0]
    def log(msg):
        with io.open(logfile, "a", encoding="utf-8") as out:
            out.write(u"%s\n" % msg)
        if msg.startswith("CHECK"):
            issues.append(msg)
    try:
        project = desktop.GetActiveProject()
        d = project.GetActiveDesign() if project else None
        ed = check(d, "C2P", log)
        drive(d, log)
        title = project.GetName()+" / "+LABELS["C2P"]
        log(title)
        with io.open(os.path.join(folder, "measurements.csv"), "w", encoding="utf-8") as out:
            out.write(u"sample,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,real_A,imag_A,mag_A,mW,status\n")
            def read(tag, box, unit):
                coords = ",".join("%.9f" % x for x in box)
                try:
                    value = measure(d, ed, box, unit)
                except Exception:
                    count[1] += 1
                    log("Unavailable "+tag+"\n"+traceback.format_exc())
                    out.write(u"%s,%s,,,,,unavailable\n" % (tag, coords))
                    return None
                if unit is None:
                    values = ",,,%.12g" % value
                else:
                    count[0] += 1
                    values = "%.12g,%.12g,%.12g," % (value.real, value.imag, abs(value))
                out.write(u"%s,%s,%s,ok\n" % (tag, coords, values))
                return value
            lines, flags = evaluate(read, title)
        if count[1]:
            issues.append("CHECK %d measurements unavailable. See run_log.txt." % count[1])
        if not count[0]:
            issues.append("CHECK No usable current measurements. Disregard the current tables.")
        if count[0]:
            lines.insert(2, "Each reported current was checked against a saved 500 kHz field sample.")
        lines.extend(issues)
        with io.open(result, "w", encoding="utf-8") as out:
            out.write(u"\n".join(lines)+u"\n")
        desktop.AddMessage("", "", 1 if (flags or issues) else 0, "C2P saved-field checks " + result)
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "C2P checks incomplete. See "+logfile)
        raise
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
