# -*- coding: utf-8 -*-
"""Saved native Maxwell wall fields, P1 0 A and S1 1 A peak. AEDT IronPython 2.7."""
from contextlib import contextmanager
import io
import math
import os
import re
import runpy
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
SOLUTION = "Setup1 : LastAdaptive"
SIGMA = 44130128.1  # PM_COPPER at 100 C, S/m
BODIES = ("P1", "S1")
TOL = .02  # Loss accounting, separate from the adaptive error target.


def _matrix(design, log):
    path = os.path.join(HERE, "_read_matrix.py")
    if not os.path.isfile(path):
        path = os.path.join(HERE, "..", "aphi_2026", "_read_matrix.py")
    return runpy.run_path(path)["read"](design, ("pri", "sec"), log)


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


@contextmanager
def _slab(editor, low, high, left=-14., width=28.):
    name = "PM_wall_" + uuid.uuid4().hex[:12]
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", "%gmm" % left, "YPosition:=", "-14mm",
                      "ZPosition:=", "%.6fmm" % low, "XSize:=", "%gmm" % width, "YSize:=", "28mm",
                      "ZSize:=", "%.6fmm" % (high-low)],
                     ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#",
                      "Color:=", "(100 160 195)", "Transparency:=", .95,
                      "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
                      "SolveInside:=", False])
    try:
        if name not in list(editor.GetObjectsInGroup("Non Model") or []):
            raise ValueError("Missing non-model box " + name)
        yield name
    finally:
        editor.Delete(["NAME:Selections", "Selections:=", name])


def _power_or_cut(design, body, slab=None, part=None):
    """Copper heat in mW, or signed -Jz averaged across a 1 mm slice in A."""
    fields = design.GetModule("FieldsReporter")
    expr = "PM_loss_" + uuid.uuid4().hex[:12]
    added = False
    fields.CalcStack("clear")
    try:
        fields.EnterQty("J")
        if part:
            fields.EnterVector([0., 0., -1.])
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


def measure(design, editor, folder, log):
    """Return (available metrics, issues). Preserve independent results on failure."""
    metrics, issues = {}, []

    def flag(message):
        issues.append(message)
        log("CHECK " + message)

    def compare(name, value, reference):
        if value is None or reference is None:
            return
        if reference <= 0.:
            flag(name + " has a nonpositive reference.")
            return
        delta = value/reference - 1.
        log("%s %+.5f%%" % (name, 100.*delta))
        if abs(delta) > TOL:
            flag("%s differs by %+.3f%% (2%% accounting limit)." % (name, 100.*delta))

    try:
        resistance, inductance = _matrix(design, log)
        for symbol, values, unit in (("R", resistance, "mOhm"), ("L", inductance, "uH")):
            for ij, v in zip(("11", "12", "21", "22"), values):
                metrics[symbol+ij+"_"+unit] = float(v)
            a, b, c, d = values
            if abs(b-c) > 1.e-4 * max(abs(b), abs(c), 1.e-12):
                flag(symbol + "12 and " + symbol + "21 differ by over 0.01%.")
            if b >= 0. or c >= 0.:
                flag("Check wall terminal polarity for " + symbol + "12 and " + symbol + "21.")
            if a*d < (.5*(b+c))**2:
                flag("Check positive semidefiniteness of " + symbol + ".")
    except Exception as exc:
        flag("Matrix1 unavailable. " + str(exc))

    try:
        data = _solid(design.GetModule("ReportSetup"), "Freq", log)
        metrics["SolidLoss_mW"] = next(iter(data.values()))
    except Exception as exc:
        flag("Native Solid Loss unavailable. " + str(exc))
    try:
        history = _solid(design.GetModule("ReportSetup"), "Pass", log)
        with io.open(os.path.join(folder, "solid_loss_by_pass.csv"), "w", encoding="utf-8") as f:
            f.write(u"pass,SolidLoss_mW\n")
            for p in sorted(history):
                f.write(u"%d,%.12g\n" % (p, history[p]))
        last = max(history)
        native = metrics.get("SolidLoss_mW")
        if native is None:
            log("Pass history saved separately. LastAdaptive at 500 kHz could not be verified.")
        elif abs(history[last]/native-1.) > 1.e-4:
            flag("Last available pass differs from LastAdaptive. Verify pass identity.")
        elif last-1 in history:
            metrics["LastPassChange_pct"] = 100.*(history[last]/history[last-1]-1.)
            if abs(metrics["LastPassChange_pct"]) > 2.:
                flag("Solid Loss moved by more than 2% on the last two available passes.")
        else:
            flag("Two consecutive final Solid Loss passes unavailable.")
    except Exception as exc:
        flag("Solid Loss by pass unavailable. " + str(exc))

    def region(label, slab=None):
        values = []
        for body in BODIES:
            try:
                v = _power_or_cut(design, body, slab)
                if v == 0. and (label != "Leads" or body == "S1"):
                    raise ValueError("Zero copper loss. Verify saved fields.")
                metrics[label+"_"+body+"_mW"] = v
                values.append(v)
            except Exception as exc:
                flag("%s %s field unavailable. %s" % (label, body, exc))
        if len(values) == 2:
            metrics[label+"_total_mW"] = sum(values)

    region("Whole")
    for label, lo, hi in (("PCB", 0., 2.04), ("Leads", 2.04, 11.82)):
        try:
            with _slab(editor, lo, hi) as slab:
                region(label, slab)
        except Exception as exc:
            flag(label + " integration box error. " + str(exc))
    for body in BODIES + ("total",):
        key = "_" + body + "_mW"
        if "PCB"+key in metrics and "Leads"+key in metrics:
            compare(body+" PCB + leads vs whole", metrics["PCB"+key] + metrics["Leads"+key],
                    metrics.get("Whole"+key))
    whole, solid = metrics.get("Whole_total_mW"), metrics.get("SolidLoss_mW")
    compare("Whole vs native Solid Loss", whole, solid)
    if "R22_mOhm" in metrics:
        # P1 has zero net current. Driven S1 is 1 A peak, with both leads included.
        expected = .5*metrics["R22_mOhm"]
        compare("Whole vs R22/2", whole, expected)
        compare("Native Solid Loss vs R22/2", solid, expected)
    return metrics, issues


def currents(design, editor, drives, log):
    """One straight lead from each body crosses each half-space at z=6..7 mm."""
    metrics, issues = {}, []
    for left in (0., -14.):
        with _slab(editor, 6., 7., left, 14.) as slab:
            for body, name, signal, ret, amps in drives:
                pin, expected = (signal, amps) if left == 0. else (ret, -amps)
                try:
                    a = _power_or_cut(design, body, slab, "Real")
                    b = _power_or_cut(design, body, slab, "Imag")
                    metrics[pin+"_real_A"] = a
                    metrics[pin+"_imag_A"] = b
                    log("%s downward %+.8g %+.8gj A. Expected %d A." % (pin, a, b, expected))
                    if abs(complex(a, b)-expected) > .02:
                        issues.append(pin+" signed lead current differs by more than 0.02 A.")
                except Exception as exc:
                    issues.append(pin+" signed lead current unavailable. "+str(exc))
    return metrics, issues
