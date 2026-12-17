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
    return _SCRIPT.replace("CASE_JSON", repr(json.dumps(metadata, allow_nan=False, ensure_ascii=True)))


# Keep this script compatible with both IronPython 2.7 and CPython.
_SCRIPT = r'''# -*- coding: utf-8 -*-
"""Run on the solved external-circuit design using AEDT Tools > Run Script.

Reads Setup1 LastAdaptive only. Clears the Fields Calculator stack, creates
temporary expressions, and removes them. Does not analyze or save the model.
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


def flag(boundary, method, body, expected, warn):
    try:
        value = str(getattr(boundary, method)(body)).strip().lower()
    except Exception:
        value = ""
    if value not in ("true", "1", "-1", "false", "0"):
        warn("Verify %s(%s) = %s in Maxwell. No Boolean readback." % (method, body, expected))
    elif (value in ("true", "1", "-1")) != expected:
        raise ValueError("Expected %s(%s) = %s" % (method, body, expected))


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


def verify(desktop, warn):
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
            flag(boundary, "GetCoreLossEffect", body, False, warn)
    return design


def sample(report, kind, context, expr):
    """Exactly one real SI sample at the requested frequency and nominal variation."""
    families = ["Freq:=", ["All"]]
    if kind == "Fields":
        families += ["Phase:=", ["0deg"]]
    rows = list(report.GetSolutionDataPerVariation(kind, SOLUTION, context, families, [expr]) or [])
    try:
        if len(rows) != 1:
            raise ValueError("Expected one saved variation for " + expr)
        row = rows[0]
        freq = [float(x) for x in row.GetSweepValues("Freq", True)]
        target = CASE["frequency_hz"]
        if len(freq) != 1 or not abs(freq[0] - target) <= max(1.e-6, 1.e-8 * target):
            raise ValueError("Expected a single %.12g Hz sample for %s, got %s" % (target, expr, freq))
        real = [float(x) for x in row.GetRealDataValues(expr, True)]
        if len(real) != 1 or math.isnan(real[0]) or math.isinf(real[0]):
            raise ValueError("Missing or non-finite field result for " + expr)
        if row.IsDataComplex(expr) and [float(x) for x in row.GetImagDataValues(expr, True)] != [0.]:
            raise ValueError("Expected a real result for " + expr)
        return real[0]
    finally:
        for row in rows:
            try:
                row.ReleaseData()
            except Exception:
                pass  # Some older solution-data objects are managed by the runtime.


def solid_mw(report):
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
                names = set(str(expr) for group in report.GetAllCategories(*args)
                            if "loss" in key(group)
                            for expr in report.GetAllQuantities(*(args + (group,)))
                            if key(expr) in ("solidloss", "totalsolidloss"))
            except Exception:
                names = set()
            if len(names) > 1:
                raise ValueError("Ambiguous SolidLoss report quantities")
            try:
                watts = sample(report, kind, context, next(iter(names)) if names else "SolidLoss")
            except Exception as exc:
                reasons.append("%s %s %s" % (kind, context, exc))
                continue
            if watts <= 0.:
                raise ValueError("Expected positive SolidLoss")
            return 1000. * watts
    raise ValueError("Missing solved SolidLoss. " + " | ".join(reasons))


def integral(fields, report, label, component):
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
            return sample(report, "Fields", [], expr)
        finally:
            fields.DeleteNamedExpr(expr)
    finally:
        fields.CalcStack("clear")


def measure(design, log):
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    total = solid_mw(report)
    rows = []
    for layer, port in CASE["foils"]:
        label = "L%02d" % layer
        log("Reading %s, %s" % (label, port))
        real, imag, watts = [integral(fields, report, label, part) for part in ("Real", "Imag", None)]
        if watts < 0.:
            raise ValueError("Negative copper loss on " + label)
        rows.append((CASE["case_id"], CASE["frequency_hz"], layer, real, imag, watts * 1000., total))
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
        rows = measure(verify(desktop, warn), log)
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
