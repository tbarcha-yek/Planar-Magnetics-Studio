"""Generate a self-contained, saved-field reader for the external foil circuit."""

import json
import math
import re


def readback_script(case):
    """Build a native AEDT script. Embed identifiers, never predicted currents or heat."""
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", case["case_id"]):
        raise ValueError("Expected an alphanumeric foil case ID")
    frequency = case["frequency_hz"]
    if type(frequency) not in (int, float) or not math.isfinite(frequency) or frequency <= 0:
        raise ValueError("Expected a positive finite setup frequency")
    foils = [(foil["layer"], foil["port"]) for foil in case["foils"]]
    if (not foils or len(set(n for n, _ in foils)) != len(foils)
            or any(type(n) is not int or n < 1 for n, _ in foils)
            or len(set(port for _, port in foils)) != len(foils)):
        raise ValueError("Expected unique foil layers and ports")
    metadata = dict(case_id=case["case_id"], design=case["design"],
                    frequency_hz=float(frequency), foils=foils)
    if case.get("version") in ("7.28.0", "7.28.1") and case.get("material"):
        metadata["core_material"] = "FERRITE_" + case["material"]
    return _SCRIPT.replace("CASE_JSON", repr(json.dumps(metadata, allow_nan=False, ensure_ascii=True)))


# Keep this script compatible with both IronPython 2.7 and CPython.
_SCRIPT = r'''# -*- coding: utf-8 -*-
"""Run on the solved external-circuit design using AEDT Tools > Run Script.

Reads Setup1 LastAdaptive and logs optional loss history. Clears the Fields
Calculator stack, creates temporary expressions, and removes them.
Does not analyze or save the model.
"""
import io
import json
import math
import os
import re
import tempfile
import traceback
import uuid

CASE = json.loads(CASE_JSON)
SOLUTION = "Setup1 : LastAdaptive"
HEADER = "case_id,frequency_hz,layer,real_A_peak,imag_A_peak,loss_mW,solid_loss_mW"


def key(text):
    return re.sub("[^a-z0-9]", "", (u"%s" % text).lower().replace(u"\u03c9", "omega"))


def read_flag(boundary, method, body):
    try:
        value = str(getattr(boundary, method)(body)).strip().lower()
    except Exception:
        return None
    if value in ("true", "1", "-1", "false", "0"):
        return value in ("true", "1", "-1")
    return None


def flag(boundary, method, body, expected, warn):
    value = read_flag(boundary, method, body)
    if value is None:
        warn("Verify %s(%s) = %s in Maxwell. No Boolean readback." % (method, body, expected))
    elif value != expected:
        raise ValueError("Expected %s(%s) = %s" % (method, body, expected))


def check_cores(boundary, editor, root, log, warn):
    bodies = ("CORE_BOT", "CORE_TOP")
    flags = [read_flag(boundary, "GetCoreLossEffect", b) for b in bodies]
    log("GetCoreLossEffect: CORE_BOT=%s, CORE_TOP=%s" % tuple(flags))
    if True not in flags:
        if None in flags:
            warn("Verify core loss is off. No Boolean readback for one or both halves.")
        return False

    # The original 7.28.0/1 builder listed both bodies for loss reporting
    # even though its real, linear ferrite had no core-loss definition.
    # Require a matching original script AND live material assignment.
    material = CASE.get("core_material")
    if flags != [True, True] or not material:
        raise ValueError("Expected GetCoreLossEffect off for both core halves.")
    path = os.path.join(root, "01_build_foil_circuit.py")
    with io.open(path, "r", encoding="utf-8-sig") as stream:
        source = stream.read()
    if ('oModule.SetCoreLoss(["CORE_BOT", "CORE_TOP"], False)' not in source
            or ('"Maxwell 3D", "' + CASE["design"] + '"') not in source
            or ('AddMaterial(["NAME:' + material + '"') not in source
            or "core_loss" in source.lower() or "EditMaterial(" in source):
        raise ValueError("Unexpected core loss selection. Check the original 01 script and material.")
    try:
        assigned = set(editor.GetObjectsByMaterial(material) or [])
    except Exception:
        assigned = set()
    for body in bodies:
        if body not in assigned:
            name = editor.GetPropertyValue("Geometry3DAttributeTab", body, "Material")
            if str(name).strip().strip('"').lower() != material.lower():
                raise ValueError("Expected %s on %s" % (material, body))
    log("Original foil kit: both cores selected for reporting, no field feedback. "
        "Both use %s. Original material has no core-loss model." % material)
    return True


def check_external(design, port, warn):
    # AEDT may expose Type as the tree category rather than the drive mode.
    try:
        node = design.GetChildObject("Excitations").GetChildObject(port)
        props = list(node.GetPropNames() or [])
    except Exception:
        props = []
    verified = False
    for name in props:
        prop = key(name)
        if prop not in ("type", "windingtype", "excitationtype", "issolid", "parallelbranchesnum"):
            continue
        try:
            mode = key(node.GetPropValue(name))
        except Exception:
            continue
        if prop == "issolid":
            if mode in ("false", "0", "stranded"):
                raise ValueError("Expected solid copper at " + port)
        elif prop == "parallelbranchesnum":
            if mode.isdigit() and int(mode) != 1:
                raise ValueError("Expected one external branch at " + port)
        elif mode in ("current", "voltage", "0", "1"):
            raise ValueError("Expected External drive at " + port)
        elif mode in ("external", "externalcircuit"):
            verified = True
    if not verified:
        warn("Verify External winding type for " + port + " in Excitations.")


def verify(desktop, root, log, warn):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if (not design or design.GetName().split(";")[-1] != CASE["design"]
            or design.GetDesignType() != "Maxwell 3D"
            or key(design.GetSolutionType()) not in ("acmagnetic", "eddycurrent",
                                                    "acmagnetictomega", "eddycurrenttomega")):
        raise ValueError("Activate the solved Maxwell 3D AC Magnetic design " + CASE["design"])
    if list(design.GetModule("AnalysisSetup").GetSetups() or []) != ["Setup1"]:
        raise ValueError("Expected only Setup1 in " + CASE["design"])
    editor = design.SetActiveEditor("3D Modeler")
    if editor.GetActiveCoordinateSystem() != "Global" or key(editor.GetModelUnits()) != "mm":
        raise ValueError("Use Global coordinates and mm for the exported foil design.")
    labels = ["L%02d" % n for n, port in CASE["foils"]]
    copper = set("Foil_" + label for label in labels)
    solids = copper.union(("PCB", "CORE_BOT", "CORE_TOP", "Region"))
    sheets = set("Section_" + label for label in labels)
    if (set(editor.GetObjectsInGroup("Solids") or []) != solids
            or set(editor.GetObjectsInGroup("Sheets") or []) != sheets):
        raise ValueError("Unexpected foil geometry. Use the original solids and section sheets.")
    boundary = design.GetModule("BoundarySetup")
    raw = list(boundary.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    ports = set(port for n, port in CASE["foils"])
    allowed = ports.union("CT_" + label for label in labels)
    if (len(raw) != 2 * len(kinds) or not ports.issubset(kinds)
            or set(kinds) - allowed or any("winding" not in key(kinds[p]) for p in ports)):
        raise ValueError("Unexpected winding assignments for the external circuit.")
    for port in sorted(ports):
        check_external(design, port, warn)
    for body in sorted(solids):
        flag(boundary, "GetDisplacementCurrent", body, False, warn)
        if body in copper:
            flag(boundary, "GetEddyEffect", body, True, warn)
        elif body in ("CORE_TOP", "CORE_BOT"):
            flag(boundary, "GetEddyEffect", body, False, warn)
    return design, check_cores(boundary, editor, root, log, warn)


class MissingSample(ValueError):
    """An empty report can be retried. Contradictory data must stop the export."""


def report_values(method, *args):
    """Some AEDT interfaces raise a COM error instead of returning an empty array."""
    try:
        values = method(*args)
    except Exception as exc:
        raise MissingSample("Report data unavailable: %s" % exc)
    return list(values) if values is not None else []


def sample(report, kind, context, expr, fixed_hz=None):
    """Exactly one real SI sample at the requested frequency and nominal variation."""
    families = ["Freq:=", [fixed_hz or "All"]]
    if kind == "Fields":
        families += ["Phase:=", ["0deg"]]
    rows = report_values(report.GetSolutionDataPerVariation, kind, SOLUTION, context, families, [expr])
    try:
        if not rows:
            raise MissingSample("No saved variation for " + expr)
        if len(rows) != 1:
            raise ValueError("Expected one saved variation for " + expr)
        row = rows[0]
        freq = [float(x) for x in report_values(row.GetSweepValues, "Freq", True)]
        target = CASE["frequency_hz"]
        # A fixed Fields request can omit the axis. Only field_value() makes
        # that request, after SolidLoss verified the one LastAdaptive frequency.
        if not freq and not (kind == "Fields" and fixed_hz):
            raise MissingSample("Missing Freq for " + expr)
        if freq and (len(freq) != 1 or not abs(freq[0] - target) <= max(1.e-6, 1.e-8 * target)):
            raise ValueError("Expected a single %.12g Hz sample for %s, got %s" % (target, expr, freq))
        real = [float(x) for x in report_values(row.GetRealDataValues, expr, True)]
        if not real:
            raise MissingSample("Missing data for " + expr)
        if len(real) != 1 or math.isnan(real[0]) or math.isinf(real[0]):
            raise ValueError("Ambiguous or non-finite field result for " + expr)
        if row.IsDataComplex(expr):
            imag = [float(x) for x in report_values(row.GetImagDataValues, expr, True)]
            if not imag:
                raise MissingSample("Missing imaginary data for " + expr)
            if imag != [0.]:
                raise ValueError("Expected a real result for " + expr)
        return real[0]
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass  # Some older solution-data objects are managed by the runtime.


def log_history(report, kind, context, expr, last_w, log):
    """Optional convergence diagnostic. Never use pass data as field measurements."""
    rows = []
    try:
        solutions = report.GetAvailableSolutions(kind) or []
        adaptive = next((s for s in solutions if key(s) == "setup1adaptivepass"), None)
        if not adaptive:
            log("No Setup1 adaptive loss history listed.")
            return
        rows = list(report.GetSolutionDataPerVariation(
            kind, adaptive, context, ["Pass:=", ["All"]], [expr]) or [])
        if len(rows) != 1:
            raise ValueError("Expected one pass history")
        row = rows[0]
        passes = [float(v) for v in (row.GetSweepValues("Pass", True) or [])]
        losses = [float(v) for v in (row.GetRealDataValues(expr, True) or [])]
        if (not passes or len(passes) != len(losses) or len(set(passes)) != len(passes)
                or any(p < 1 or p != int(p) for p in passes)
                or any(not v > 0. or math.isinf(v) for v in losses)
                or (row.IsDataComplex(expr) and
                    [float(v) for v in (row.GetImagDataValues(expr, True) or [])] != [0.]*len(passes))):
            raise ValueError("Invalid pass history")
        history = dict(zip(passes, losses))
        for p in sorted(history):
            log("Pass %d SolidLoss = %.12g mW" % (p, 1000.*history[p]))
        n = max(history)
        if abs(history[n]/last_w-1.) > 1.e-4:
            log("Last available pass differs from LastAdaptive. Check the pass table.")
        elif n-1 in history:
            log("SolidLoss change, pass %d to %d = %+.6g%%" %
                (n-1, n, 100.*(history[n]/history[n-1]-1.)))
    except Exception as exc:
        log("Optional pass history unavailable: %s" % exc)
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass


def check_reported_core_loss(report, kind, context, quantities, log, warn):
    names = sorted(q for q in quantities if key(q) in ("coreloss", "totalcoreloss"))
    if not names:
        log("No total CoreLoss quantity listed. No zero result inferred.")
        return
    for expr in names:
        try:
            watts = sample(report, kind, context, expr)
        except Exception as exc:
            warn("Could not read %s. Verify the original ferrite model. %s" % (expr, exc))
            continue
        log("%s = %.12g W" % (expr, watts))
        if watts != 0.:
            raise ValueError("Nonzero %s in the saved solution. Check core settings." % expr)


def solid_mw(report, legacy, log, warn):
    """Read the independent built-in total. Never substitute the sum of foil losses."""
    try:
        kinds = [k for k in report.GetAvailableReportTypes()
                 if key(k) in ("acmagnetic", "eddycurrent", "acmagnetictomega", "eddycurrenttomega")]
    except Exception:
        kinds = []
    reasons = []
    for kind in kinds or ("AC Magnetic", "EddyCurrent"):
        for context in (["Domain:=", "Sweep"], []):
            args = (kind, "Data Table", SOLUTION, context)
            try:
                quantities = set(str(expr) for group in report.GetAllCategories(*args)
                            if "loss" in key(group)
                            for expr in report.GetAllQuantities(*(args + (group,))))
            except Exception:
                quantities = set()
            names = set(q for q in quantities if key(q) in ("solidloss", "totalsolidloss"))
            if len(names) > 1:
                raise ValueError("Ambiguous SolidLoss report quantities")
            expr = next(iter(names)) if names else "SolidLoss"
            try:
                watts = sample(report, kind, context, expr)
            except Exception as exc:
                reasons.append("%s %s %s" % (kind, context, exc))
                continue
            if watts <= 0.:
                raise ValueError("Expected positive SolidLoss")
            log("LastAdaptive %s = %.12g mW" % (expr, 1000.*watts))
            if legacy:
                check_reported_core_loss(report, kind, context, quantities, log, warn)
            log_history(report, kind, context, expr, watts, log)
            return 1000. * watts
    raise ValueError("Missing solved SolidLoss. " + " | ".join(reasons))


def calculator_value(fields, expr, frequency, unit):
    """Evaluate the same real integral directly when the report has no data."""
    values = ["Freq:=", frequency, "Phase:=", "0deg"]
    fields.CalcStack("clear")
    fields.CopyNamedExprToStack(expr)
    fields.ClcEval(SOLUTION, values)
    result = list(fields.GetTopEntryValue(SOLUTION, values) or [])
    if len(result) != 1:
        raise ValueError("Expected one calculator value in %s, got %s" % (unit, result))
    # The stack returns strings. Accept a bare SI scalar or a matching unit.
    match = re.match(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(\S*)$",
                     (u"%s" % result[0]).strip())
    scales = {"": 1., unit: 1., "m"+unit: 1.e-3, "u"+unit: 1.e-6,
              u"\u00b5"+unit: 1.e-6, u"\u03bc"+unit: 1.e-6, "n"+unit: 1.e-9}
    if not match or match.group(2) not in scales:
        raise ValueError("Invalid calculator value in %s: %s" % (unit, result))
    number = float(match.group(1)) * scales[match.group(2)]
    if math.isnan(number) or math.isinf(number):
        raise ValueError("Non-finite calculator value in " + unit)
    return number


def field_value(fields, report, expr, label, component, log):
    name = label + " " + (component or "OhmicLoss")
    frequency = "%.16gHz" % CASE["frequency_hz"]
    try:
        return sample(report, "Fields", [], expr)
    except MissingSample as exc:
        log("%s: %s. Retrying at %s, 0deg." % (name, exc, frequency))
    try:
        return sample(report, "Fields", [], expr, frequency)
    except MissingSample as exc:
        log("%s: %s. Using Fields Calculator at %s, 0deg." % (name, exc, frequency))
    return calculator_value(fields, expr, frequency, "A" if component else "W")


def integral(fields, report, label, component, log):
    expr = "PM_foil_" + uuid.uuid4().hex[:12]
    fields.CalcStack("clear")
    try:
        if component:
            # Each section is on its winding's selected side of the annulus.
            # +X defines positive port current regardless of CAD face orientation.
            fields.EnterQty("J")
            fields.EnterVector([1., 0., 0.])
            fields.CalcOp("Dot")
            fields.CalcOp(component)
            fields.EnterSurf("Section_" + label)
        else:
            # AC Magnetic OhmicLoss already includes the peak-to-average factor.
            fields.EnterQty("OhmicLoss")
            fields.EnterVol("Foil_" + label)
        fields.CalcOp("Integrate")
        fields.AddNamedExpression(expr, "Fields")
        try:
            return field_value(fields, report, expr, label, component, log)
        finally:
            fields.DeleteNamedExpr(expr)
    except Exception as exc:
        log("Failed at %s %s: %s" % (label, component or "OhmicLoss", exc))
        raise
    finally:
        fields.CalcStack("clear")


def measure(design, legacy, log, warn):
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    total = solid_mw(report, legacy, log, warn)
    rows = []
    for layer, port in CASE["foils"]:
        label = "L%02d" % layer
        log("Reading %s, %s" % (label, port))
        real, imag, watts = [integral(fields, report, label, part, log) for part in ("Real", "Imag", None)]
        if watts < 0.:
            raise ValueError("Negative copper loss on " + label)
        log("%s Real=%.12g A, Imag=%.12g A, OhmicLoss=%.12g mW" %
            (label, real, imag, watts * 1000.))
        rows.append((CASE["case_id"], CASE["frequency_hz"], layer, real, imag, watts * 1000., total))
    heat = sum(row[5] for row in rows)
    log("Foil sum = %.12g mW, difference from SolidLoss = %+.6g%%" %
        (heat, 100.*(heat/total - 1.)))
    return rows


def run(desktop, root):
    path = os.path.join(root, "foil_measurements.csv")
    log_path = os.path.join(root, "foil_readback.log")
    warnings = []

    def log(message):
        with io.open(log_path, "a", encoding="utf-8") as f:
            f.write(u"%s\n" % message)

    def warn(message):
        warnings.append(message)
        log("CHECK " + message)

    log("Reading %s, %s, %.12g Hz" % (CASE["design"], SOLUTION, CASE["frequency_hz"]))
    try:
        if os.path.exists(path):
            raise ValueError("Move the previous foil_measurements.csv before exporting again.")
        design, legacy = verify(desktop, root, log, warn)
        rows = measure(design, legacy, log, warn)
        # Collect all measurements before publishing a complete CSV.
        fd, temp_path = tempfile.mkstemp(dir=root, prefix="foil_", suffix=".tmp")
        os.close(fd)
        try:
            with io.open(temp_path, "w", encoding="utf-8") as f:
                f.write(u"%s\n" % HEADER)
                for row in rows:
                    f.write(u"%s,%.17g,%d,%.17g,%.17g,%.17g,%.17g\n" % row)
            os.rename(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
    except Exception as exc:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "Foil export failed. %s See %s" % (exc, log_path))
        raise
    status = "REVIEW foil_readback.log before comparing." if warnings else "Complete."
    log(status)
    desktop.AddMessage("", "", 1 if warnings else 0, "Foil data in %s. %s" % (path, status))
    return path


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop, os.path.dirname(os.path.abspath(__file__)))
'''
