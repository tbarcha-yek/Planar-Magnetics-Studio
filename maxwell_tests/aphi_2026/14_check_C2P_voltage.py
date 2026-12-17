# -*- coding: utf-8 -*-
"""Compare a saved PM_FWX_01 C2P 1 V solution to the 1 A current test.

Standalone postprocessor for AEDT 2026 R1.4. Activate PM_C2P_Pins_OpenP1
with the original geometry from script 11, open P1, S1 at 1 V and 0 deg.
Use Global and mm. Save the solved project, finish Fields Calculator work,
then use Tools > Run Script. This clears the calculator stack. It adds
and removes temporary non-model integration objects and field expressions.
It never solves, changes excitations or saves the project.

The script writes runs/check_C2P_1V_*/voltage.txt beside this file.
measurements.csv retains actual values. The field table in voltage.txt
is scaled to 1 A peak and zero phase using the complex input current.
Numbers from the earlier 1 A run are comparisons only, never defaults
for missing data. Assumes the original linear fixture, displacement off,
500 kHz and unchanged copper conductivity. Check the mesh independently.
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
        raise ValueError("Activate the original C2P geometry in "+LABELS[case]+" AC Magnetic A-Phi design.")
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


KIND = "AC Magnetic"
LAST = SOLUTION
PLAIN = ["Domain:=", "Sweep"]


def drive(d, log):
    port = _pad_proxy_names(d, [("S1", "PM_W02")])["S1"]
    tree = d.GetChildObject("Excitations")
    if set(tree.GetChildNames() or []) != set([port]):
        raise ValueError("Expected one S1 proxy port and no P1 excitation.")
    node = tree.GetChildObject(port)
    if simple(node.GetPropValue("Excitation Type")) != "voltage":
        raise ValueError("Expected voltage excitation. Use scripts 12 and 13 for 1 A.")
    if not abs(_pad_read_si(node.GetPropValue("Voltage"), "V") - 1.) < 1.e-8:
        raise ValueError("Expected 1 V.")
    ref = str(node.GetPropValue("Negative Terminal")).strip()
    if simple(ref) not in ("idealground", "floating"):
        raise ValueError("Unknown negative terminal setting " + ref)
    if simple(ref) == "floating":
        log("CHECK Floating reference differs from the 1 A Ideal Ground case.")
    phase = False
    for key in list(node.GetPropNames() or []):
        if simple(key) in ("phase", "voltagephase", "phaseangle"):
            phase = True
            if not abs(_pad_read_si(node.GetPropValue(key), "deg")) < 1.e-8:
                raise ValueError("Expected zero phase.")
        if simple(key) == "directionswapped":
            if simple(node.GetPropValue(key)) in ("1", "true", "yes", "checked"):
                raise ValueError("Expected the original C2P direction.")
    if not phase:
        log("CHECK Confirm 0 deg in Maxwell. Phase readback unavailable.")
    return port, ref


def number(x):
    v = float(x)
    if math.isnan(v) or math.isinf(v):
        raise ValueError("nonfinite value %s" % x)
    return v


def simple(name):
    return re.sub("[^a-z0-9]", "", str(name).lower())


def fetch(report, sol, ctx, expr, axis, log):
    """Request exactly one quantity, preserving the native value and SI scale."""
    rows = list(report.GetSolutionDataPerVariation(
        KIND, sol, ctx, [axis + ":=", ["All"]], [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("expected one variation, got %d" % len(rows))
        row = rows[0]
        x = [number(v) for v in row.GetSweepValues(axis, True)]
        real = list(row.GetRealDataValues(expr, True))
        imag = (list(row.GetImagDataValues(expr, True)) if row.IsDataComplex(expr)
                else [0.] * len(real))
        if not x or len(real) != len(x) or len(imag) != len(x) or len(set(x)) != len(x):
            raise ValueError("ambiguous or missing sweep")
        try:
            units = row.GetDataUnits(expr)
            display = list(row.GetRealDataValues(expr, False))
        except Exception:
            units, display = "unknown", []
        out = {}
        for k, a in enumerate(x):
            log(u"%s | %s | %s=%s | %s | SI real,imag=%s,%s | displayed real=%s %s" %
                (sol, ctx, axis, a, expr, real[k], imag[k],
                 display[k] if k < len(display) else "?", units))
            try:
                out[a] = complex(number(real[k]), number(imag[k]))
            except (TypeError, ValueError, OverflowError):
                log("Invalid sample at %s=%s" % (axis, a))
        if axis == "Pass":
            if not out or any(a != int(a) or a < 1 for a in out):
                raise ValueError("no usable pass series")
            return out
        hits = [out[a] for a in out if abs(a - 500000.) < .5]
        if len(hits) != 1:
            raise ValueError("missing, nonfinite or ambiguous 500 kHz data")
        return hits[0]
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def quantities(report, sol, ctx, log):
    args = (KIND, "Data Table", sol, ctx)
    groups = list(report.GetAllCategories(*args) or [])
    log("%s | %s | groups %s" % (sol, ctx, groups))
    for group in groups:
        key = simple(group)
        if "loss" in key:
            tag = "W"
        elif "terminal" in key and "current" in key:
            tag = "A"
        elif "terminal" in key and "voltage" in key:
            tag = "V"
        else:
            continue
        if sol != LAST and tag != "W":
            continue
        try:
            found = list(report.GetAllQuantities(*(args + (group,))) or [])
        except Exception as exc:
            log("Cannot enumerate %s: %s" % (group, exc))
            continue
        for name in found:
            name = str(name).strip()
            if tag == "W" and simple(name) not in ("solidloss", "totalsolidloss", "coreloss"):
                continue
            yield tag, name


def read_context(report, sol, ctx, log):
    data = {}
    try:
        for tag, expr in quantities(report, sol, ctx, log):
            try:
                value = fetch(report, sol, ctx, expr, "Freq" if sol == LAST else "Pass", log)
                data[(tag, expr)] = value
            except Exception as exc:
                log("Unavailable %s: %s" % (expr, exc))
    except Exception as exc:
        log("Unavailable %s / %s: %s" % (sol, ctx, exc))
    return data


def solid(values):
    hits = [z for (tag, expr), z in values.items()
            if tag == "W" and simple(expr) in ("solidloss", "totalsolidloss")]
    return hits[0] if len(hits) == 1 else None


def valid_loss(z):
    return z is not None and z.imag == 0. and z.real > 0.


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
    lines = [title + "   |   " + SOLUTION, "Fields normalized to 1 A peak on S1. Currents in A and losses in mW at that drive.",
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


def describe(z):
    return "%+.9g %+.9gj" % (z.real, z.imag)


def terminal_data(values, port, ref, lines, log):
    names = [port.lower()+s for s in ("_t1", "_t1_ref")]
    pins = {}
    for (tag, expr), z in values.items():
        if tag not in ("A", "V") or "(" not in expr or not expr.endswith(")"):
            continue
        pin = expr.split("(", 1)[1][:-1].strip().lower()
        if pin not in names:
            continue
        if (pin, tag) in pins:
            raise ValueError("Ambiguous report for " + pin + " " + tag)
        pins[pin, tag] = z
    for name, label in zip(names, ("IN T1", "OUT T1_Ref")):
        for tag in ("A", "V"):
            z = pins.get((name, tag))
            if z is not None:
                lines.append("%-12s %s %s" % (label, describe(z), tag))
    i, ir = [pins.get((name, "A")) for name in names]
    a, b = [pins.get((name, "V")) for name in names]
    loss = solid(values)
    native = 1000.*loss.real if valid_loss(loss) else None
    if native is None:
        log("CHECK Native Solid Loss unavailable.")
    else:
        lines.append("Raw Solid Loss %.9g mW" % native)
    if i is None or not abs(i) > 1.e-12:
        raise ValueError("No usable T1 current. Cannot normalize. Check the report names.")
    lines.append("S1 peak current %.9g mA at %+.6f deg" %
                 (1000.*abs(i), math.degrees(math.atan2(i.imag, i.real))))
    if ir is None:
        log("CHECK Missing return current. Verify current balance separately.")
    else:
        mismatch = abs((i+ir)/i)
        lines.append("Terminal residual %.5g%% of input" % (100.*mismatch))
        if mismatch > TOL:
            log("CHECK IN and OUT currents do not balance within 2%.")
    if a is not None and b is not None:
        dv = a-b
        lines.append("Terminal difference %s V" % describe(dv))
        lines.append("Input impedance %s ohm" % describe(dv/i))
        if abs(dv-1.) > TOL:
            log("CHECK Measured voltage differs from 1 V at 0 deg. Check the saved solution.")
        if simple(ref) == "idealground" and abs(b) > TOL:
            log("CHECK Reference voltage exceeds 20 mV with Ideal Ground.")
        if ir is not None:
            power = 500.*(a*i.conjugate() + b*ir.conjugate()).real
            lines.append("Terminal power %.9g mW" % power)
            if native and abs(power/native-1.) > TOL:
                log("CHECK Terminal power differs from native Solid Loss by over 2%.")
    else:
        log("CHECK Missing terminal voltage. Verify the saved 1 V drive separately.")
    if native is not None:
        scaled = native/abs(i)**2
        lines.append("Solid Loss at 1 A peak %.6f mW   previous 5107.396 mW   change %+.3f%%" %
                     (scaled, 100.*(scaled/5107.39601-1.)))
        lines.append("Loss equivalent 2P/|I|^2 = %.8g ohm including caps and PCB" % (.002*scaled))
    return i, native


def run(desktop):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    folder = tempfile.mkdtemp(prefix="check_C2P_1V_", dir=root)
    result = os.path.join(folder, "voltage.txt")
    logfile = os.path.join(folder, "run_log.txt")
    issues, lines = [], []
    def log(msg):
        with io.open(logfile, "a", encoding="utf-8") as out:
            out.write(u"%s\n" % msg)
        if msg.startswith("CHECK"):
            issues.append(msg)
    def save():
        with io.open(result, "w", encoding="utf-8") as out:
            out.write(u"\n".join(lines + issues) + u"\n")
    try:
        project = desktop.GetActiveProject()
        d = project.GetActiveDesign() if project else None
        ed = check(d, "C2P", log)
        port, ref = drive(d, log)
        title = project.GetName()+" / "+LABELS["C2P"]
        lines.extend([title+"   |   "+SOLUTION,
                      "S1 1 V    Negative terminal "+ref+"    P1 open    500 kHz"])
        log(lines[0])
        try:
            d.ExportConvergence("Setup1", "", os.path.join(folder, "Setup1.conv"))
        except Exception as exc:
            log("Convergence export unavailable. "+str(exc))
        values = read_context(d.GetModule("ReportSetup"), SOLUTION, PLAIN, log)
        i, native = terminal_data(values, port, ref, lines, log)
        save()
        heat, missing = {}, []
        with io.open(os.path.join(folder, "measurements.csv"), "w", encoding="utf-8") as out:
            out.write(u"sample,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,raw_real_A,raw_imag_A,raw_mW,at_1A_real_A,at_1A_imag_A,at_1A_mW,status\n")
            def read(tag, box, unit):
                coords = ",".join("%.9f" % x for x in box)
                try:
                    raw = measure(d, ed, box, unit)
                except Exception:
                    missing.append(tag)
                    log("Unavailable "+tag+"\n"+traceback.format_exc())
                    out.write(u"%s,%s,,,,,,,unavailable\n" % (tag, coords))
                    return None
                if unit is None:
                    heat[tag] = raw
                    val = raw/abs(i)**2
                    data = ",,%.12g,,,%.12g" % (raw, val)
                else:
                    val = raw/i
                    data = "%.12g,%.12g,,%.12g,%.12g," % (raw.real, raw.imag, val.real, val.imag)
                out.write(u"%s,%s,%s,ok\n" % (tag, coords, data))
                return val
            detail, flags = evaluate(read, title)
        if missing:
            log("CHECK %d missing field samples. See run_log.txt." % len(missing))
        keys = ("cap_in", "cap_out", "in_side", "out_side")
        if native and all(k in heat for k in keys):
            fraction = sum(heat[k] for k in keys)/native
            lines.append("Caps and two inner L01 windows %.3f%% of Solid Loss   previous 95.234%%" %
                         (100.*fraction))
            if fraction > 1.02:
                log("CHECK Window losses exceed total Solid Loss by more than 2%.")
        lines += ["", "Previous 1 A case |ALL| in A, sheet / slab",
                  "L01-L02  0.47640 / 0.22814      L02-L03  0.07362 / 0.05168", ""]
        lines += detail[1:]
        lines.append("Compare mesh and convergence separately. Raw readings are in measurements.csv.")
        save()
        desktop.AddMessage("", "", 1 if (flags or issues) else 0, "C2P voltage report "+result)
    except Exception as exc:
        log(traceback.format_exc())
        log("CHECK Incomplete report. "+str(exc))
        save()
        desktop.AddMessage("", "", 2, "C2P voltage check incomplete. See "+logfile)
        raise
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
