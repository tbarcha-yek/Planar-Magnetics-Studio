# -*- coding: utf-8 -*-
"""PM_FWX_01, C2P direct cap terminals, standalone saved-field export.

Use Tools > Run Script after saving a completed 11_build_C2P_pins.py
solution in AEDT 2026 R1.4. Activate the unmodified PM_C2P_Pins_OpenP1
design in Global coordinates and mm. Clear the field calculator first.
Uses the same 70 PCB regions and two cap regions as the kit's C2 analysis.
Temporary non-model boxes and calculator expressions are removed after use.
No solver invocation, project save, drive edits or matrix extraction.
Files are written beside this script under runs/export_C2P_<unique>/.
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
SOLUTION = LAST = "Setup1 : LastAdaptive"
KIND = "AC Magnetic"
PLAIN = ["Domain:=", "Sweep"]
SIGMA = 44130128.1
BOARD = (-14., 14., -14., 14., 0., 2.040)
TOL = .02


CAP_CENTERS = (("IN", 2.581950, 10.745890), ("OUT", -2.581950, 10.745890))
CAP_RADIUS = .9775
CAP_BOTTOM = 2.040
CAP_TOP = 2.140


# (left, right, Y separation). P1 copper is below the separation in Y.
# On a P1 layer (+Y cutoff) only S1 via copper lies above the cut.
# On an S1 layer (-Y cutoffs) the cuts step around the curved P1 via row.
# Every other-winding box stays clear of the 9.525 mm foil body radius.
_P1_FOIL = ((-14., 14., 9.58),)
_S1_FOIL = ((-14., -5.1, -8.10), (-5.1, -2.7, -9.20),
            (-2.7, 2.7, -9.69), (2.7, 5.1, -9.20), (5.1, 14., -8.10))


def regions():
    """Yield (label, owner, (xmin, xmax, ymin, ymax, zmin, zmax)) in mm."""
    for layer in range(1, 12):
        # Split the 127 um dielectric gaps at their midplanes.
        bottom = (11 - layer) * .197
        zmin = max(0., round(bottom - .0635, 6))
        zmax = min(2.040, round(bottom + .070 + .0635, 6))
        strips = _S1_FOIL if layer % 2 else _P1_FOIL
        for i, (xmin, xmax, cut) in enumerate(strips):
            for owner, ymin, ymax in (("P1", -14., cut), ("S1", cut, 14.)):
                label = "L%02d_%s_%d" % (layer, owner, i)
                yield label, owner, (xmin, xmax, ymin, ymax, zmin, zmax)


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
        log("CHECK Verify Setup1 is 500 kHz. Frequency readback unavailable.")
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


def integral(design, volume, domain=None, pair=("J", "J")):
    """Real part of peak vector product integrated in SI."""
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    expr = "FWX_int_"+uuid.uuid4().hex[:12]
    fields.CalcStack("clear")
    fields.EnterQty(pair[0])
    fields.EnterQty(pair[1])
    for op in ("Conj", "Dot", "Real"):
        fields.CalcOp(op)
    if domain:
        fields.EnterVol(domain)
        fields.CalcOp("Domain")
    fields.EnterVol(volume)
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(expr, "Fields")
    try:
        data = []
        data = list(report.GetSolutionDataPerVariation("Fields", SOLUTION, [],
                    ["Freq:=", ["All"], "Phase:=", ["0deg"]], [expr]) or [])
        if len(data) != 1:
            raise ValueError("Expected one nominal variation. Check the saved fields.")
        row = data[0]
        freq = list(row.GetSweepValues("Freq", True))
        values = list(row.GetRealDataValues(expr, True))
        if len(freq) != 1 or len(values) != 1 or not abs(float(freq[0])-500000.) < .5:
            raise ValueError("Expected a single saved 500 kHz sample.")
        if row.IsDataComplex(expr) and float(row.GetImagDataValues(expr, True)[0]) != 0.:
            raise ValueError("Field integral is not real.")
        result = float(values[0])
        if math.isnan(result) or math.isinf(result) or (pair == ("J", "J") and result < 0.):
            raise ValueError("Invalid or nonfinite field integral.")
        return result
    finally:
        for entry in data:
            try:
                entry.ReleaseData()
            except Exception:
                pass
        fields.DeleteNamedExpr(expr)


def power(design, volume, domain=None):
    return 500. * integral(design, volume, domain) / SIGMA


def _relative(value, reference):
    if not reference > 0.:
        raise ValueError("Expected positive reference power.")
    return value / reference - 1.


def _row(a, b):
    return [a, b, a+b]


def cap_losses(d, ed, log, issues):
    """Measure both C2P copper caps above L01, independent of the PCB boxes."""
    z0, z1 = CAP_BOTTOM, CAP_TOP
    r = CAP_RADIUS
    if abs(z0 - BOARD[5]) > 1.e-8:
        raise ValueError("The cap layer must start at the top of L01.")
    # In this layer the only conductors are the two non-overlapping discs.
    # The surrounding air contributes no current with displacement off.
    caps = {}
    for side, x, y in CAP_CENTERS:
        box = (x-r, x+r, y-r, y+r, z0, z1)
        with mask(ed, box) as zone:
            caps[side] = power(d, zone)
        log("S1 %s cap bounds %s mm, loss %.9g mW." % (side, box, caps[side]))
        if not caps[side] > 0.:
            raise ValueError("Missing S1 "+side+" cap field. Check placement and mesh.")
    values = _row(caps["IN"], caps["OUT"])
    try:
        with mask(ed, BOARD[:4]+(z0, z1)) as zone:
            control = power(d, zone)
        error = _relative(values[2], control)
        log("Cap sum %.9g mW. Independent cap slab %.9g mW. Difference %+.6f%%." %
            (values[2], control, 100.*error))
        if abs(error) > TOL:
            issues.append("Cap sum differs from the cap slab by over 2%. Check geometry and mesh.")
    except Exception as exc:
        log("Cap slab cross-check failed. "+str(exc))
        issues.append("Independent cap slab check unavailable.")
    return values


def partition(d, ed, directory, log):
    # Layout copper is virtual. Use the exact same masks on the native
    # fixture as a cross-check against its separately named P1, S1 solids.
    with mask(ed, BOARD) as zone:
        control = power(d, zone)
    if not control > 0.:
        raise ValueError("No PCB field found in the board slab. Check component placement and saved J.")
    summed = {"P1": 0., "S1": 0.}
    with io.open(os.path.join(directory, "board_boxes.csv"), "w", encoding="utf-8") as out:
        out.write(u"zone,winding,xmin_mm,xmax_mm,ymin_mm,ymax_mm,zmin_mm,zmax_mm,mW\n")
        for name, key, bounds in regions():
            with mask(ed, bounds) as zone:
                mw = power(d, zone)
            summed[key] += mw
            out.write(u"%s,%s,%s,%.12g\n" % (name, key, ",".join("%.8f"%z for z in bounds), mw))
    board = _row(summed["P1"], summed["S1"])
    log("Boxes P1 %.9g S1 %.9g sum %.9g mW. Independent full slab %.9g mW." %
        tuple(board+[control]))
    if min(board) <= 0.:
        raise ValueError("Missing winding fields in the layout partition.")
    return board, control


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


def terminal_power(values, port, lines, issues):
    # Use exactly the two Solver View names from C2P. Ignore proxy totals.
    names = [port.lower()+suffix for suffix in ("_t1", "_t1_ref")]
    pins = {}
    for (tag, expr), value in values.items():
        if tag not in ("A", "V") or "(" not in expr or not expr.endswith(")"):
            continue
        pin = expr.split("(", 1)[1][:-1].strip().lower()
        if pin not in names:
            continue
        if (pin, tag) in pins:
            issues.append("Ambiguous individual terminal report for " + pin)
            return None
        pins[pin, tag] = value
    for i, pin in enumerate(names):
        current = pins.get((pin, "A"))
        if current is None:
            continue
        side = ("IN  T1", "OUT T1_Ref")[i]
        lines.append("S1 %-11s  %+.8g %+.8gj A" % (side, current.real, current.imag))
        if abs(current - (1. if i == 0 else -1.)) > TOL:
            issues.append("Check direction and magnitude at " + side)
    if len(pins) != 4:
        issues.append("Incomplete T1 and T1_Ref reports. Terminal power unavailable. See run_log.txt.")
        return None
    power_mw = 500. * math.fsum((pins[n, "V"] * pins[n, "A"].conjugate()).real for n in names)
    lines.append("Terminal power   %.9g mW" % power_mw)
    return power_mw


def compare(label, a, b, lines, issues):
    if a is None or b is None:
        return
    delta = _relative(a, b)
    lines.append("%s   %+.5g%%" % (label, 100.*delta))
    if abs(delta) > TOL:
        issues.append(label + " differs by over 2%.")


def export(d, ed, port, title, directory, log, issues):
    lines = [title+"   |   "+SOLUTION, "C2P   500 kHz target   S1 1 A peak   P1 open",
             "Individual cap pins. Inspect solver faces separately. Screening only."]
    try:
        d.ExportConvergence("Setup1", "", os.path.join(directory, "Setup1.conv"))
    except Exception as exc:
        log("Convergence unavailable. " + str(exc))
    report = d.GetModule("ReportSetup")
    values = read_context(report, SOLUTION, PLAIN, log)
    native = terminal = board = caps = total = None
    z = solid(values)
    if valid_loss(z):
        native = 1000.*z.real
        lines.append("Native Solid Loss   %.9g mW" % native)
    else:
        issues.append("No unique native Solid Loss at 500 kHz.")
    terminal = terminal_power(values, port, lines, issues)
    try:
        names = report.GetAvailableSolutions(KIND) or []
        sol = next((v for v in names if simple(v) == "setup1adaptivepass"), None)
        series = (solid(read_context(report, sol, PLAIN, log)) or {}) if sol else {}
        samples = [(int(k), 1000.*series[k].real) for k in sorted(series) if valid_loss(series[k])]
        if samples:
            lines.append("Solid Loss by pass (mW)   "+"   ".join("%d = %.8g" % pair for pair in samples))
            if len(samples) >= 2 and samples[-1][0] == samples[-2][0]+1:
                delta = _relative(samples[-1][1], samples[-2][1])
                lines.append("Change from pass %d to %d   %+.4f%%" %
                             (samples[-2][0], samples[-1][0], 100.*delta))
            if native and abs(_relative(samples[-1][1], native)) > 1.e-4:
                issues.append("Last available pass differs from LastAdaptive. Verify pass identity.")
        else:
            issues.append("Pass history unavailable. Check Solutions > Loss.")
    except Exception as exc:
        issues.append("Could not read pass history. "+str(exc))
    try:
        core = [500.*integral(d, name, pair=("E", "J")) for name in ("CORE_BOT", "CORE_TOP")]
        log("Ferrite conduction (mW)  " + str(core))
        if any(abs(v) > 1.e-6 for v in core):
            issues.append("Ferrite conduction detected. Check material thresholds.")
    except Exception as exc:
        issues.append("Check insulating ferrite. "+str(exc))
    try:
        board, control = partition(d, ed, directory, log)
        lines.extend(["PCB only (mW)        P1           S1          Total",
                      "70 boxes  "+(" %12.6f"*3)%tuple(board)])
        compare("PCB boxes vs PCB slab", board[2], control, lines, issues)
    except Exception as exc:
        issues.append("PCB split incomplete. Ignore partial CSV. "+str(exc))
    try:
        caps = cap_losses(d, ed, log, issues)
        lines.extend(["S1 caps (mW)         IN          OUT          Total",
                      "Two caps  "+(" %12.6f"*3)%tuple(caps)])
    except Exception as exc:
        issues.append("Cap loss unavailable. "+str(exc))
    if board and caps:
        total = board[2] + caps[2]
        lines.append("PCB + caps   %.9g mW     Caps %.3f%% of integrated copper loss" %
                     (total, 100.*caps[2]/total))
        compare("PCB + caps vs native Solid Loss", total, native, lines, issues)
        compare("Terminal vs PCB + caps", terminal, total, lines, issues)
    compare("Terminal vs native Solid Loss", terminal, native, lines, issues)
    lines += ["CHECK "+item for item in issues]
    lines.append("Check the convergence table and loss history independently.")
    path = os.path.join(directory, "summary.txt")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(u"\n".join(lines)+u"\n")
    if native is None and board is None:
        raise RuntimeError("Missing native and PCB losses. Check the saved 500 kHz fields.")
    log(("CHECK Partial results in " if issues else "Results in ") + path)


def run(desktop):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    directory = tempfile.mkdtemp(prefix="export_C2P_", dir=root)
    path = os.path.join(directory, "run_log.txt")
    issues = []

    def log(msg):
        with io.open(path, "a", encoding="utf-8") as f:
            f.write(u"%s\n" % msg)
        if msg.startswith("CHECK"):
            desktop.AddMessage("", "", 1, msg)
            if not msg.startswith("CHECK Partial"):
                issues.append(msg[6:].strip())
        elif msg.startswith("Results in "):
            desktop.AddMessage("", "", 0, msg)

    try:
        project = desktop.GetActiveProject()
        d = project.GetActiveDesign() if project else None
        ed = check(d, "C2P", log)
        port = drive(d, log)
        title = project.GetName()+" / "+LABELS["C2P"]
        log(title)
        export(d, ed, port, title, directory, log, issues)
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "C2P export incomplete. See "+path)
        raise
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
