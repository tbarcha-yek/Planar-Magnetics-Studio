# -*- coding: utf-8 -*-
"""PM_FWX_01 500 kHz AC Magnetic A-Phi. Read saved fields, never solve."""
from __future__ import print_function
from contextlib import contextmanager
import io
import math
import os
import runpy
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REGIONS = runpy.run_path(os.path.join(HERE, "_zones.py"))["regions"]
READ = runpy.run_path(os.path.join(HERE, "_read_matrix.py"))["read"]
SOLUTION = "Setup1 : LastAdaptive"
SIGMA = 44130128.1
BOARD = (-14., 14., -14., 14., 0., 2.040)
LEADS = (-14., 14., -14., 14., 2.040, 11.820)
TOL = .02  # accounting only, not a convergence criterion
# Active contacts per electrode in winding order (P1, S1). Primary copper
# stays in all cases, even when its proxy port has been removed.
SCREEN = {"C0": (4, 4), "C4": (0, 4), "C1": (0, 1), "C2": (0, 1)}
# T-Omega R2 photos. Reference values are used only for reporting.
REFERENCE = {"PCB": [1.036790, 2.788085, 3.824875],
             "Leads": [.057192, .335111, .392303],
             "Whole": [1.093982, 3.123195, 4.217178]}
R2 = ([54.077804, -11.952519, -11.952519, 8.434356],
      [193.777204, -77.502723, -77.502723, 31.009816])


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
        fields.DeleteNamedExpr(expr)


def power(design, volume, domain=None):
    return 500. * integral(design, volume, domain) / SIGMA


def _relative(value, reference):
    if not reference > 0.:
        raise ValueError("Expected positive reference power.")
    return value / reference - 1.


def _row(a, b):
    return [a, b, a+b]


def wall_losses(d, ed):
    out = {}
    for name, slab in (("PCB", BOARD), ("Leads", LEADS)):
        with mask(ed, slab) as zone:
            out[name] = _row(power(d, zone, "P1"), power(d, zone, "S1"))
    out["Whole"] = _row(power(d, "P1"), power(d, "S1"))
    return out


def cap_losses(d, ed, log, issues):
    """Measure both C2 copper caps above L01, independent of the PCB boxes."""
    fixture = runpy.run_path(os.path.join(HERE, "_caps.py"))
    z0, z1 = fixture["CAP_BOTTOM"], fixture["CAP_TOP"]
    r = fixture["CAP_RADIUS"]
    if abs(z0 - BOARD[5]) > 1.e-8:
        raise ValueError("The cap layer must start at the top of L01.")
    # In this layer the only conductors are the two non-overlapping discs.
    # The surrounding air contributes no current with displacement off.
    caps = {}
    for side, x, y in fixture["CAP_CENTERS"]:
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
        for name, key, bounds in REGIONS():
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


def losses(d, ed, case, directory, log):
    rows = wall_losses(d, ed) if case == "B" else {}
    issues = []
    try:
        ferrite = [500.*integral(d, core, pair=("E", "J")) for core in ("CORE_BOT", "CORE_TOP")]
        log("Ferrite 0.5 Re(integral E dot conj(J)), mW: %s." % ferrite)
        if any(abs(v) > 1.e-6 for v in ferrite):
            issues.append("Ferrite conduction. Verify the insulator threshold.")
    except Exception as exc:
        log("Ferrite check unavailable. " + str(exc))
        issues.append("Verify ferrite is insulating.")
    if case == "B":
        if min(rows["Whole"]+rows["PCB"]) <= 0.:
            raise ValueError("Missing P1 or S1 fields.")
        for n, key in enumerate(("P1", "S1")):
            diff = _relative(rows["PCB"][n]+rows["Leads"][n], rows["Whole"][n])
            log("%s slab closure %+.6f%%." % (key, 100.*diff))
            if abs(diff) > TOL:
                issues.append(key+" slab split differs from whole.")
    try:
        board, control = partition(d, ed, directory, log)
        if case != "B":
            rows["PCB"] = board
        errors = [_relative(board[2], control)]
        if case == "B":
            errors.extend(_relative(board[n], rows["PCB"][n]) for n in (0, 1))
        log("Box closure errors in percent: " + str([100.*e for e in errors]))
        if max(map(abs, errors)) > TOL:
            issues.append("Box closure exceeds 2%. Review board_boxes.csv.")
    except Exception as exc:
        if case != "B":
            raise
        log("Box cross-check unavailable. " + str(exc))
        issues.append("B solid integrals only. Box cross-check failed.")
    if case == "C2":
        try:
            rows["Caps"] = cap_losses(d, ed, log, issues)
        except Exception as exc:
            log("Cap integration failed. "+str(exc))
            issues.append("Cap losses unavailable. PCB loss excludes both caps. See run_log.txt.")
    return rows, issues


def summary(case, title, signals, rows, matrix, issues):
    lines = [title+"   |   "+SOLUTION, "Target 500 kHz   100 C   P1 0 A   S1 1 A peak   A-Phi   displacement OFF",
             "B: four R2 leads" if case == "B" else
             "C: PCB pad ports, no leads. Verify 0.85 mm lands. B/R2 omit the extra lands.",
             ("Matrix1 P1, S1 = "+", ".join(signals)) if case == "B" else
             "Matrix1 expected: 4 IN signals per winding, all OUT_ref grounded"]
    if matrix:
        r, l = matrix
        if case == "C":
            lines.append("8x8 contact Z reduced to P1, S1 at equal pin voltages. See matrix_contacts.csv.")
        lines += ["                 11             12             21             22",
                  "R mOhm  "+(" %13.6f"*4)%tuple(r), "L uH    "+(" %13.6f"*4)%tuple(l)]
        for label, vals in (("R", r), ("L", l)):
            if abs(vals[1]-vals[2]) > 1.e-4*max(abs(vals[1]), abs(vals[2]), 1.e-12):
                issues.append(label+" is not reciprocal within 0.01%.")
            if vals[1] >= 0 or vals[2] >= 0:
                issues.append("Check "+label+" polarity against R2.")
            if vals[0]*vals[3] < (.5*(vals[1]+vals[2]))**2:
                issues.append("Check "+label+" positive semidefiniteness.")
        if case == "B":
            for label, values, ref in zip(("R","L"), matrix, R2):
                lines.append(label+" vs R2 %"+(" %+12.3f"*4)%tuple(100.*(v/t-1.) for v,t in zip(values,ref)))
    else:
        lines.append("Capture R and L from Solutions > Matrix > Matrix1.")
    if rows:
        lines.append("Copper mW             P1           S1          Total")
        for key in ("PCB", "Leads", "Whole"):
            if key in rows:
                lines.append("%-11s"%key+(" %12.6f"*3)%tuple(rows[key]))
        if case == "B":
            lines.append("PCB vs R2 % "+(" %+11.3f"*3)%tuple(
                100.*_relative(a,b) for a,b in zip(rows["PCB"],REFERENCE["PCB"])))
        else:
            lines.append("C uses 70 PCB boxes. Confirm B box agreement before comparing.")
        if matrix:
            total = rows["Whole" if case == "B" else "PCB"][2]
            ratio = _relative(total, .5*matrix[0][3])
            lines.append("R22/2 %.6f mW   Integrated vs R22/2 %+.4f%%" % (.5*matrix[0][3], 100.*ratio))
            if abs(ratio) > TOL:
                issues.append("Power differs by over 2%. Check matrix, drive and field selection.")
    lines += ["CHECK "+s for s in issues] if issues else ["Accounting checks OK. Verify mesh convergence separately."]
    lines.append("Review run_log.txt for any manual source or setup checks.")
    return lines


def _contacts(values, contact, case, signals, lines, issues):
    """Use only the individual terminals for the actual imported proxy names."""
    active = [(key, n) for key, n in zip(("P1", "S1"), SCREEN[case]) if n]
    if len(signals) != len(active):
        issues.append("Unexpected number of active proxy ports.")
        return None
    pins = {}
    for (tag, expr), z in values.items():
        if tag not in ("A", "V") or "(" not in expr or not expr.endswith(")"):
            continue
        name = expr.split("(", 1)[1][:-1].strip().lower()
        if not contact.search(name):
            continue  # Overall proxy totals would double count their members.
        if (tag, name) in pins:
            issues.append("Ambiguous terminal data for " + name)
            return None
        pins[tag, name] = z
    expected = set()
    for (key, n), port in zip(active, signals):
        stem = str(port).lower() + "_pm_lands_pm_w0" + ("1" if key == "P1" else "2")
        for side, sign in (("IN", 1.), ("OUT", -1.)):
            names = [stem + "_%s_%02d%s" % (side.lower(), i, "_ref" if side == "OUT" else "")
                     for i in range(1, n+1)]
            expected.update(names)
            if not all(("A", name) in pins for name in names):
                issues.append("Missing " + key + " " + side + " contact current data.")
                continue
            currents = [pins["A", name] for name in names]
            net = sum(currents)
            lines.append("%s %-3s   sum %+.7g %+.7gj A   max |pin| %.7g A" %
                         (key, side, net.real, net.imag, max(map(abs, currents))))
            if abs(net - (sign if key == "S1" else 0.)) > TOL:
                issues.append(key + " " + side + " phasor sum differs from target by over 0.02 A.")
    if any(name not in expected for tag, name in pins):
        issues.append("Unexpected contacts. Verify the active design and port groups.")
        return None
    if not all(("V", name) in pins for name in expected):
        issues.append("Incomplete contact voltages. Terminal power unavailable.")
        return None
    if not all(("A", name) in pins for name in expected):
        return None
    # Opposing pin powers may be orders of magnitude larger than their total.
    mw = 500. * math.fsum((pins["V", name]*pins["A", name].conjugate()).real for name in expected)
    lines.append("All active contacts, 0.5 Re sum(V conj(I))   %.9g mW" % mw)
    return mw


def _screen_summary(d, case, signals, title, rows, issues, log):
    feed = {"C1": "S1 contact 01 on each end", "C2": "One centered contact per S1 copper cap"}
    lines = [title+"   |   "+SOLUTION,
             case+"   A-Phi targets   500 kHz   100 C   displacement OFF   S1 1 A peak",
             ("P1 0 A, four contacts per electrode" if case == "C0" else "P1 copper, no port") +
             "   |   "+feed.get(case, "S1 four contacts per electrode"),
             "Field-only screening, 4-7 passes requested. Verify pass and convergence separately."]
    label = "PCB + caps" if case == "C2" else "PCB"
    total = None
    if rows:
        lines.extend(["PCB loss (mW)         P1           S1          Total",
                      "70 boxes   "+(" %12.6f"*3)%tuple(rows["PCB"])])
        if case != "C2":
            total = rows["PCB"][2]
        elif "Caps" in rows:
            total = rows["PCB"][2] + rows["Caps"][2]
            lines.extend(["S1 caps (mW)          IN          OUT          Total",
                          "Two caps   "+(" %12.6f"*3)%tuple(rows["Caps"]),
                          "PCB + caps   %.9g mW" % total])
    native, terminal = None, None
    history = []
    try:
        # Import only the saved-report helpers. Never run the Case C launcher
        # or request a matrix context for these field-only setups.
        reader = runpy.run_path(os.path.join(HERE, "04_check_C_saved.py"), run_name="_saved_reports")
        report = d.GetModule("ReportSetup")
        ctx = reader["PLAIN"]
        values = reader["read_context"](report, SOLUTION, ctx, log)
        z = reader["solid"](values)
        if reader["valid_loss"](z):
            native = 1000.*z.real
            lines.append("Native Solid Loss   %.9g mW" % native)
        terminal = _contacts(values, reader["CONTACT"], case, signals, lines, issues)
        names = report.GetAvailableSolutions(reader["KIND"]) or []
        sol = next((s for s in names if reader["simple"](s) == "setup1adaptivepass"), None)
        if sol:
            series = reader["solid"](reader["read_context"](report, sol, ctx, log)) or {}
            history = ["%d = %.8g" % (p, 1000.*series[p].real) for p in sorted(series)
                       if reader["valid_loss"](series[p])]
    except Exception as exc:
        log("Saved report read interrupted. "+str(exc))
    if history:
        lines.append("Solid Loss by pass (mW)   "+"   ".join(history))
    else:
        lines.append("Pass history unavailable. Check Solutions > Loss.")
    if native is None:
        issues.append("Native Solid Loss unavailable. Check Solutions > Loss at 500 kHz.")
    else:
        for name, measured in ((label, total), ("Terminal", terminal)):
            if measured is not None:
                delta = _relative(measured, native)
                lines.append("%s vs native Solid Loss   %+.4f%%" % (name, 100.*delta))
                if abs(delta) > TOL:
                    issues.append(name+" power differs from native Solid Loss by over 2%.")
    if case == "C2" and total is not None and terminal is not None:
        delta = _relative(terminal, total)
        lines.append("Terminal vs PCB + caps   %+.4f%%" % (100.*delta))
        if abs(delta) > TOL:
            issues.append("Terminal power differs from PCB + caps by over 2%.")
    lines.extend("CHECK "+s for s in issues)
    lines.append("See run_log.txt for individual contact phasors and setup checks.")
    return lines, native


def export(d, ed, case, signals, title, directory, log):
    issues = []
    try:
        d.ExportConvergence("Setup1", "", os.path.join(directory, "Setup1.conv"))
    except Exception as exc:
        log("CHECK Keep a convergence screenshot. " + str(exc))
    matrix, native = None, None
    if case not in SCREEN:
        try:
            matrix = READ(d, signals, log, directory)
        except Exception as exc:
            log("CHECK " + str(exc))
            issues.append("Matrix report unavailable.")
    try:
        rows, warnings = losses(d, ed, case, directory, log)
        issues.extend(warnings)
    except Exception as exc:
        log("CHECK Copper integration failed. " + str(exc))
        issues.append("No validated copper split. See run_log.txt.")
        rows = {}
    if case in SCREEN:
        lines, native = _screen_summary(d, case, signals, title, rows, issues, log)
    else:
        lines = summary(case, title, signals, rows, matrix, issues)
    path = os.path.join(directory, "summary.txt")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(u"\n".join(lines)+u"\n")
    if case in SCREEN and native is None and not rows:
        raise RuntimeError("No PCB or native loss available. Verify saved 500 kHz fields and run_log.txt.")
    if case not in SCREEN and not matrix and not rows:
        raise RuntimeError("No matrix or copper data. Check saved 500 kHz fields, Matrix1 and run_log.txt.")
    log(("CHECK Partial or flagged results " if issues else "Results ") + path)
