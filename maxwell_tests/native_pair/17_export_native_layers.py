# -*- coding: utf-8 -*-
"""Read two saved native PM_FWX_01 Setup1 fields in AEDT IronPython 2.7.

Run via Tools > Run Script in the project from 15_build_native_pair.py.
Clears the Fields Calculator stack. Creates and removes non-model masks and
temporary expressions. Does not save, alter any source, mesh, or analyze.
The mask coordinates apply only to the original, unmodified wall geometry.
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

# Optional historical body disk. Not the same partition as Studio's Y zones.
INCLUDE_RADIAL = True
INCLUDE_SHARING = True
# Native _r2_geometry._board order, with t1 and t2 in series.
S1_TURNS = (("L01", "L05", "L09"), ("L03", "L07", "L11"))
SHARING_TOL_A = .02
BOARD, WALL = 2.040, 11.820
EDGE = 9.525
LIMIT_PCT = 2.
SOLUTION = "Setup1 : LastAdaptive"
SIGMA = 44130128.1  # PM_COPPER at 100 C, S/m
BODIES = ("P1", "S1")
# Case and field readers adapted from native_pair/_pair.py and _measure.py.
TW, AP = "PM_Wall_TOmega", "PM_Wall_APhi"
DESIGNS = (TW, AP)
TYPES = {TW: "AC Magnetic", AP: "AC Magnetic APhi"}
SOLIDS = ("P1", "S1", "PCB", "CORE_BOT", "CORE_TOP", "Region")
# Winding, matrix name, +X inward face, -X outward face, peak A.
# Preserve the existing T-Omega R2 polarity, including the P1 reversal.
DRIVES = (("P1", "pri", "P1_OUT", "P1_IN", 0),
          ("S1", "sec", "S1_IN", "S1_OUT", 1))


WALL_PINS = (
    ("P1_IN", "-6.144233mm", "-9.186350mm"),
    ("P1_OUT", "6.144233mm", "-9.186350mm"),
    ("S1_IN", "2.581950mm", "10.745890mm"),
    ("S1_OUT", "-2.581950mm", "10.745890mm"),
)

WALL_Z = "11.820000mm"


def simple(s):
    s = (u"%s" % s).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z0-9]", "", s.replace(u"\u03c9", "omega"))


def names(project):
    return set(v.split(";")[-1] for v in (project.GetTopDesignList() or []))


def editor(d, label):
    expected = ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega")
    if label == AP:
        expected = ("acmagneticaphi", "eddycurrentaphi", "acmagneticaphiformulation",
                    "eddycurrentaphiformulation")
    if (d is None or d.GetDesignType() != "Maxwell 3D" or
            d.GetName().split(";")[-1] != label or simple(d.GetSolutionType()) not in expected):
        raise ValueError("Expected Maxwell 3D " + TYPES[label] + " in " + label)
    ed = d.SetActiveEditor("3D Modeler")
    if str(ed.GetModelUnits()).lower() != "mm" or ed.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Use Global coordinates and mm in " + label)
    if set(ed.GetObjectsInGroup("Solids") or []) != set(SOLIDS) or list(ed.GetObjectsInGroup("Sheets") or []):
        raise ValueError("Expected the original six native solids and no sheets in "+label)
    return ed


def walls(ed):
    result = {}
    for pin, x, y in WALL_PINS:
        body = pin[:2]
        fid = int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", body,
                  "XPosition:=", x, "YPosition:=", y, "ZPosition:=", WALL_Z]) or 0)
        if fid <= 0 or fid in result.values() or fid not in set(map(int, ed.GetFaceIDs(body) or [])):
            raise ValueError("Missing, duplicate or incorrect terminal face for " + pin)
        result[pin] = fid
    return result


def numeric(d, group, name, key, target, log):
    try:
        node = d.GetChildObject(group).GetChildObject(name)
        prop = next(p for p in node.GetPropNames() if simple(p) == simple(key))
        value = float(node.GetPropSIValue(prop))
        if math.isnan(value) or math.isinf(value):
            raise ValueError("indeterminate")
    except Exception:
        log("CHECK %s %s %s expected %g SI. No numerical readback." %
            (d.GetName(), name, key, target))
        return
    if abs(value-target) > 1.e-8 * max(1., abs(target)):
        raise ValueError("%s %s %s is %g, expected %g SI" % (d.GetName(), name, key, value, target))


def state(b, method, body):
    try:
        value = str(getattr(b, method)(body)).lower().strip()
    except Exception:
        return None
    if value in ("true", "1", "-1"):
        return True
    if value in ("false", "0"):
        return False
    return None


def _finite(value):
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        raise ValueError("Nonfinite sample")
    return value


def _series(report, kind, solution, context, expr, axis):
    """Retrieve real SI values for one nominal variation. Never infer display units."""
    families = [axis + ":=", ["All"]]
    if kind == "Fields":
        families.extend(["Phase:=", ["0deg"]])
    rows = list(report.GetSolutionDataPerVariation(kind, solution, context, families, [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("Expected a single nominal variation for " + expr)
        row = rows[0]
        x = [_finite(v) for v in row.GetSweepValues(axis, True)]
        real = list(row.GetRealDataValues(expr, True))
        if not x or len(real) != len(x) or len(set(x)) != len(x):
            raise ValueError("Missing or ambiguous " + axis + " data for " + expr)
        if row.IsDataComplex(expr):
            imag = list(row.GetImagDataValues(expr, True))
            if len(imag) != len(x) or any(_finite(v) != 0. for v in imag):
                raise ValueError("Expected real data for " + expr)
        if axis == "Freq" and (len(x) != 1 or abs(x[0]-500000.) >= .5):
            raise ValueError("Expected a single 500 kHz sample for " + expr)
        if axis == "Pass" and any(p < 1 or p != int(p) for p in x):
            raise ValueError("Invalid pass number")
        return dict((int(p) if axis == "Pass" else p, _finite(v)) for p, v in zip(x, real))
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def _key(name):
    return re.sub("[^a-z0-9]", "", str(name).lower())


def _solid(report, axis, log):
    """Maxwell versions differ in report type and context for the same loss."""
    try:
        kinds = [k for k in report.GetAvailableReportTypes()
                 if any(s in _key(k) for s in ("acmagnetic", "eddycurrent", "aphi"))]
    except Exception:
        kinds = []
    for kind in kinds or ("AC Magnetic", "EddyCurrent"):
        solution = SOLUTION
        if axis == "Pass":
            try:
                solution = next(s for s in report.GetAvailableSolutions(kind)
                                if _key(s) == "setup1adaptivepass")
            except Exception:
                solution = "Setup1 : AdaptivePass"
        for context in (["Domain:=", "Sweep"], ["Context:=", "Matrix1", "Domain:=", "Sweep"]):
            args = (kind, "Data Table", solution, context)
            try:
                names = [str(expr) for g in report.GetAllCategories(*args)
                         if "loss" in _key(g)
                         for expr in report.GetAllQuantities(*(args + (g,)))
                         if _key(expr) in ("solidloss", "totalsolidloss")]
            except Exception:
                names = []
            try:
                if len(set(names)) > 1:
                    raise ValueError("Ambiguous Solid Loss expressions")
                expr = names[0] if names else "SolidLoss"
                loss = _series(report, kind, solution, context, expr, axis)
                if min(loss.values()) <= 0.:
                    raise ValueError("Expected positive total solid loss")
                log("%s %s %s %s in W: %s" % (kind, solution, context, expr, loss))
                return dict((x, 1000.*y) for x, y in loss.items())
            except Exception as exc:
                log("Solid Loss unavailable for %s %s %s. %s" % (kind, solution, context, exc))
    raise ValueError("Check Solution Data > Loss for " + axis)


def _power_or_cut(design, body, slab=None, part=None, across_foil=False):
    """Copper heat in mW, or signed -Jz (lead) or -Jy (foil) averaged across a 1 mm slice in A."""
    fields = design.GetModule("FieldsReporter")
    expr = "PM_loss_" + uuid.uuid4().hex[:12]
    added = False
    fields.CalcStack("clear")
    try:
        fields.EnterQty("J")
        if part:
            fields.EnterVector([0., -1., 0.] if across_foil else [0., 0., -1.])
            fields.CalcOp("Dot")
            fields.CalcOp(part)
        else:
            fields.EnterQty("J")
            for op in ("Conj", "Dot", "Real"):
                fields.CalcOp(op)
        fields.EnterVol(body)
        if slab is not None:
            fields.CalcOp("Domain")
            fields.EnterVol(slab)
        fields.CalcOp("Integrate")
        fields.AddNamedExpression(expr, "Fields")
        added = True
        values = _series(design.GetModule("ReportSetup"), "Fields", SOLUTION, [], expr, "Freq")
        if part:
            return next(iter(values.values())) / .001
        mw = 500.*next(iter(values.values()))/SIGMA
        if mw < 0.:
            raise ValueError("Negative integrated loss")
        return mw
    finally:
        try:
            if added:
                fields.DeleteNamedExpr(expr)
        finally:
            fields.CalcStack("clear")


def verify(design, label, log):
    ed = editor(design, label)
    walls(ed)
    # All eleven original annuli cross x=6 mm, y=0, clear of tips and bores.
    # Check BOTH faces to catch a changed stack with familiar design names.
    for body in BODIES:
        valid = set(map(int, ed.GetFaceIDs(body) or []))
        seen = set()
        for foil, key, low, high in intervals(body):
            if not foil:
                continue
            for z in (low, high):
                face = int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", body,
                           "XPosition:=", "6mm", "YPosition:=", "0mm", "ZPosition:=", mm(z)]) or 0)
                if face <= 0 or face not in valid or face in seen:
                    raise ValueError("Unexpected foil face %s %s at z=%s." % (body, key, mm(z)))
                seen.add(face)
    if list(design.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]:
        raise ValueError("Expected only Setup1.")
    numeric(design, "Analysis", "Setup1", "Frequency", 500000., log)
    boundary = design.GetModule("BoundarySetup")
    for body, name, signal, ret, amps in DRIVES:
        numeric(design, "Excitations", name, "Current", amps, log)
        numeric(design, "Excitations", name, "Phase", 0., log)
        if label == AP:
            numeric(design, "Excitations", name+"_ref", "Voltage", 0., log)
        elif state(boundary, "GetEddyEffect", body) is False:
            raise ValueError("Eddy currents disabled on " + body)
    displacement = [state(boundary, "GetDisplacementCurrent", obj) for obj in SOLIDS]
    if True in displacement:
        raise ValueError("Displacement current enabled.")
    if None in displacement:
        log("CHECK displacement current readback incomplete. Confirm OFF in AEDT.")
    return ed


def mm(value):
    return "%.6fmm" % value


@contextmanager
def mask(ed, lo, hi, ymin=-14., ymax=14., xmin=-14., xmax=14., disk=False):
    if not (0. <= lo < hi <= WALL and -14. <= ymin < ymax <= 14. and -14. <= xmin < xmax <= 14.):
        raise ValueError("Invalid mask dimensions.")
    name = "PM_foil_" + uuid.uuid4().hex[:12]
    attrs = ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
             "Color:=", "(100 160 195)", "Transparency:=", .95,
             "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
             "SolveInside:=", False]
    try:
        if disk:
            ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm",
                               "ZCenter:=", mm(lo), "Radius:=", mm(EDGE), "Height:=", mm(hi-lo),
                               "WhichAxis:=", "Z", "NumSides:=", "0"], attrs)
        else:
            ed.CreateBox(["NAME:BoxParameters", "XPosition:=", mm(xmin), "YPosition:=", mm(ymin),
                          "ZPosition:=", mm(lo), "XSize:=", mm(xmax-xmin),
                          "YSize:=", mm(ymax-ymin), "ZSize:=", mm(hi-lo)], attrs)
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise RuntimeError("Missing non-model mask " + name)
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def intervals(body):
    """Disjoint slabs and all intervening barrel-only gaps in global mm."""
    if body not in BODIES:
        raise ValueError("Unknown body.")
    previous, ceiling = None, 2040
    for layer in range(2 if body == "P1" else 1, 12, 2):
        low = (11-layer)*197
        high = low + 70
        if high < ceiling:
            key = "top_stub" if previous is None else "gap%02d_%02d" % (previous, layer)
            yield False, key, high/1000., ceiling/1000.
        yield True, "L%02d" % layer, low/1000., high/1000.
        previous, ceiling = layer, low
    if ceiling:
        yield False, "bottom_stub", 0., ceiling/1000.


def zones(body):
    direction = -1. if body == "P1" else 1.
    for a, b in ((-14., 0.), (0., EDGE), (EDGE, 14.)):
        yield tuple(sorted((a*direction, b*direction)))


HEADERS = {
    "layers": "design,winding,layer,z_low_mm,z_high_mm,slab_mW,opposite_mW,facing_mW,tips_mW,closure_pct",
    "gaps": "design,winding,interval,z_low_mm,z_high_mm,gap_mW",
    "totals": "design,winding,pcb_mW,leads_mW,whole_mW,slabs_mW,gaps_mW,stack_closure_pct,whole_closure_pct",
    "currents": "design,pin,real_A,imag_A,expected_real_A,error_A",
    "checks": "design,check,actual_mW,reference_mW,error_pct,limit_pct,status",
    "sharing": "design,winding,layer,real_A,imag_A",
    "sharing_checks": "design,group,real_A,imag_A,expected_real_A,error_A,limit_A,status",
    "radial": "design,winding,layer,r_le_9p525_mW",
}


def write_row(folder, table, values):
    values = [("%.12g" % v) if isinstance(v, float) else str(v) for v in values]
    path = os.path.join(folder, table + ".csv")
    new = not os.path.isfile(path)
    with io.open(path, "a", encoding="utf-8") as out:
        if new:
            out.write(u"%s\n" % HEADERS[table])
        out.write(u"%s\n" % ",".join(values))


def sharing(design, ed, row, log):
    """Peak transport current across the straight section on the +x side."""
    warnings = []
    phasors = {}
    for body in BODIES:
        for foil, key, low, high in intervals(body):
            if not foil:
                continue
            # All via barrels and leads lie outside this 1 mm window.
            with mask(ed, low, high, -.5, .5, 0., 14.) as slab:
                a, b = [_power_or_cut(design, body, slab, part, across_foil=True)
                        for part in ("Real", "Imag")]
            row("sharing", body, key, a, b)
            phasors[key] = complex(a,b)

    def test(name, measured, expected):
        err = abs(measured-expected)
        status = "OK" if err <= SHARING_TOL_A else "CHECK"
        if expected and abs(measured+expected) <= SHARING_TOL_A:
            status = "REVERSED"
        row("sharing_checks", name, measured.real, measured.imag, expected, err, SHARING_TOL_A, status)
        if status != "OK":
            warnings.append(name)
            log("CHECK sharing %s %s. Measured %+.7g %+.7gj A, expected %g A. "
                "Inspect cut direction and convergence. Signed data retained." %
                (name, status, measured.real, measured.imag, expected))

    for foil, key, low, high in intervals("P1"):
        if foil:
            test("P1_"+key, phasors[key], 0.)
    for turn, keys in enumerate(S1_TURNS, 1):
        test("S1_t%d" % turn, sum(phasors[key] for key in keys), 1.)
    return warnings


def measure(design, label, folder, log):
    ed = verify(design, label, log)
    warnings = []

    def row(table, *values):
        write_row(folder, table, (label,) + values)

    def check(key, actual, reference, limit=LIMIT_PCT):
        if reference <= 0.:
            raise ValueError("Nonpositive reference for " + key)
        error = 100.*(actual/reference-1.)
        ok = abs(error) <= limit
        row("checks", key, actual, reference, error, limit, "OK" if ok else "CHECK")
        if not ok:
            warnings.append(key)
            log("CHECK %s differs by %+.6g%%" % (key, error))
        return error

    # Reject a wrong saved drive independently of excitation property readback.
    for xmin, xmax in ((0., 14.), (-14., 0.)):
        with mask(ed, 6., 7., xmin=xmin, xmax=xmax) as slab:
            for body, name, signal, ret, amps in DRIVES:
                pin, expected = (signal, amps) if xmin == 0. else (ret, -amps)
                a, b = [_power_or_cut(design, body, slab, part) for part in ("Real", "Imag")]
                error = abs(complex(a,b)-expected)
                row("currents", pin, a, b, expected, error)
                if error > .02:
                    raise ValueError("Unexpected current at %s (error %.6g A)." % (pin, error))

    def power(body, *args, **kwargs):
        with mask(ed, *args, **kwargs) as slab:
            return _power_or_cut(design, body, slab)

    whole_sum = 0.
    for body in BODIES:
        whole = _power_or_cut(design, body)
        whole_sum += whole
        pcb = power(body, 0., BOARD)
        leads = power(body, BOARD, WALL)
        whole_error = check(body+"_board_plus_leads", pcb + leads, whole)
        slab_sum = gap_sum = opp_sum = 0.
        for foil, key, low, high in intervals(body):
            value = power(body, low, high)
            if not foil:
                row("gaps", body, key, low, high, value)
                gap_sum += value
                continue
            opposite, facing, tips = [power(body, low, high, a, b) for a, b in zones(body)]
            error = check(body+"_"+key, opposite + facing + tips, value)
            row("layers", body, key, low, high, value, opposite, facing, tips, error)
            slab_sum += value
            opp_sum += opposite
            log("%s %s  slab %.9g mW   opposite %.9g   facing %.9g   tips %.9g" %
                (body, key, value, opposite, facing, tips))
        stack_error = check(body+"_slabs_plus_gaps", slab_sum + gap_sum, pcb)
        row("totals", body, pcb, leads, whole, slab_sum, gap_sum, stack_error, whole_error)
        # No barrel or terminal conductor can enter the opposite half.
        a, b = next(zones(body))
        check(body+"_opposite", opp_sum, power(body, 0., BOARD, a, b))
        check(body+"_repeat", _power_or_cut(design, body), whole, .0001)
    try:
        native = next(iter(_solid(design.GetModule("ReportSetup"), "Freq", log).values()))
    except Exception as exc:
        warnings.append("SolidLoss unavailable")
        log("CHECK Native SolidLoss unavailable. " + str(exc))
    else:
        check("whole_vs_SolidLoss", whole_sum, native)
    if INCLUDE_RADIAL:
        try:
            for body in BODIES:
                values = []
                for foil, key, low, high in intervals(body):
                    if foil:
                        value = power(body, low, high, disk=True)
                        row("radial", body, key, value)
                        values.append(value)
                check(body+"_radial", sum(values), power(body, 0., BOARD, disk=True))
        except Exception as exc:
            warnings.append("radial incomplete")
            log("CHECK radial data incomplete. Discard radial.csv for this design. " + str(exc))
    if INCLUDE_SHARING:
        try:
            warnings.extend(sharing(design, ed, row, log))
        except Exception as exc:
            warnings.append("sharing incomplete")
            log("CHECK net current sharing incomplete. Discard sharing rows for this design. " + str(exc))
    return warnings


def run(desktop, root):
    project = desktop.GetActiveProject()
    if not project or not set(DESIGNS).issubset(names(project)):
        raise ValueError("Activate the saved native pair from script 15.")
    original = project.GetActiveDesign()
    before = original.GetName().split(";")[-1] if original else TW
    folder = tempfile.mkdtemp(prefix="PM_FWX_01_layers_", dir=root)
    failed, review = [], []
    try:
        for label in DESIGNS:
            def log(message):
                with io.open(os.path.join(folder, "run_log.txt"), "a", encoding="utf-8") as out:
                    out.write(u"%s %s\n" % (label, message))
            try:
                design = project.SetActiveDesign(label)
                log("Setup1 LastAdaptive, 500 kHz. Check 100 C and original geometry manually.")
                try:
                    design.ExportConvergence("Setup1", "", os.path.join(folder, label+".conv"))
                except Exception as exc:
                    log("CHECK Convergence export unavailable. " + str(exc))
                issues = measure(design, label, folder, log)
                status = "CHECK" if issues else "COMPLETE"
                if issues:
                    review.append(label)
            except Exception:
                status = "INCOMPLETE"
                failed.append(label)
                log(traceback.format_exc())
            log(status)
            with io.open(os.path.join(folder, "status.csv"), "a", encoding="utf-8") as out:
                if label == TW:
                    out.write(u"design,status\n")
                out.write(u"%s,%s\n" % (label, status))
    finally:
        project.SetActiveDesign(before)
    severity = 2 if failed else (1 if review else 0)
    desktop.AddMessage("", "", severity, "PM_FWX_01 layer export. Inspect status.csv and run_log.txt in " + folder)
    if failed:
        raise RuntimeError("Partial extraction in " + ", ".join(failed) + ". See " + folder)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop, os.path.dirname(os.path.abspath(__file__)))
