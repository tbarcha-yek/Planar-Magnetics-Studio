# -*- coding: utf-8 -*-
"""PM_FWX_01 secondary-only refinement, Studio 7.25.0 Fine reference. Standalone AEDT IronPython.

Open PM_FWX_01_secondary_only_*.aedt and activate pm_fwx_01_eddy_boundary.
Leave its results alongside the project. Use Global coordinates and mm.
Start with an empty field calculator stack. Tools > Run Script > this file.
Reads Setup1 LastAdaptive at 500 kHz. No Analyze, Save or source changes.
Use the identical file for the original, R1 and R2 solutions.
Temporary non-model masks and calculator expressions are removed after use.
"""
from __future__ import print_function

import io
import math
import os
import re
import tempfile
import uuid
from contextlib import contextmanager

SOLUTION = "Setup1 : LastAdaptive"
TOP, WALL = 2.040, 11.820
R_BODY = 9.525
LAYERS = ("L02", "L04", "L06", "L08", "L10")
# Heights in global mm, ordered from the lead entry face down.
LEVELS = ((1.773, 1.843), (1.379, 1.449), (.985, 1.055), (.591, .661), (.197, .267))
GAPS = ("top_stub", "gap02_04", "gap04_06", "gap06_08", "gap08_10", "bottom_stub")
# pm_fwx_01_boundary_secondary_only.py. Sites 0 and 5 are the two terminals.
# Full-height copper is already bored to r=.215 mm in the saved P1 solid.
SITES = (
    ((-6.731990, -8.793232), (-5.556476, -9.579468), (-5.751115, -8.598593), (-6.537351, -9.774107)),
    ((-4.491384,-10.122653), (-3.164716,-10.612502), (-3.583125, -9.704243), (-4.072975,-11.030911)),
    ((-2.002198,-10.891824), (-0.597802,-11.058176), (-1.216824,-10.272802), (-1.383176,-11.677198)),
    (( 0.597802,-11.058176), ( 2.002198,-10.891824), ( 1.216824,-10.272802), ( 1.383176,-11.677198)),
    (( 3.164716,-10.612502), ( 4.491384,-10.122653), ( 3.583125, -9.704243), ( 4.072975,-11.030911)),
    (( 5.556476, -9.579468), ( 6.731990, -8.793232), ( 5.751115, -8.598593), ( 6.537351, -9.774107)),
)
# Target of the integration checks, independent of the 5% model target.
TOL_PCT = 2.0


def milliwatts(report, expression, field=False):
    families = ["Freq:=", ["All"], "N_pri:=", ["Nominal"], "N_sec:=", ["Nominal"]]
    context = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    if field:
        families += ["Phase:=", ["0deg"]]
        context = []
    data = list(report.GetSolutionDataPerVariation(
        "Fields" if field else "EddyCurrent", SOLUTION, context, families, [expression]) or [])
    if len(data) != 1:
        raise ValueError("Expected one nominal saved variation for " + expression)
    row = data[0]
    frequencies = list(row.GetSweepValues("Freq", True))
    values = list(row.GetRealDataValues(expression, True))
    hits = [i for i, f in enumerate(frequencies) if abs(float(f)-500000.) < .5]
    if len(hits) != 1 or len(values) != len(frequencies):
        raise ValueError("Expected one saved 500 kHz value for " + expression)
    i = hits[0]
    q = 1000. * float(values[i])
    if (math.isnan(q) or math.isinf(q) or q < 0. or
            (row.IsDataComplex(expression) and float(row.GetImagDataValues(expression, True)[i]) != 0.)):
        raise ValueError("Invalid time-average power for " + expression)
    return q


def power(calc, report, mask=None):
    # Same SI cycle-average density as pm_fwx_01_boundary_winding_loss.py.
    # Restrict the field to P1 BEFORE applying each sampling volume.
    name = "PM_P1_heat_" + uuid.uuid4().hex[:12]
    calc.CalcStack("clear")
    calc.EnterQty("OhmicLoss")
    calc.EnterVol("P1")
    if mask:
        calc.CalcOp("Domain")
        calc.EnterVol(mask)
    calc.CalcOp("Integrate")
    calc.AddNamedExpression(name, "Fields")
    try:
        return milliwatts(report, name, True)
    finally:
        calc.DeleteNamedExpr(name)


def bounds(ed, name):
    try:
        box = tuple(map(float, ed.GetObjectBoundingBox(name)))
        if len(box) == 6:
            return box
    except Exception:
        pass
    pts = [list(map(float, ed.GetVertexPosition(int(v)))) for v in ed.GetVertexIDsFromObject(name)]
    if not pts:
        raise ValueError("No geometry for " + name)
    axes = list(zip(*pts))
    return tuple(min(a) for a in axes) + tuple(max(a) for a in axes)


def check_case(project, design, log):
    label = str(design.GetName()).split(";")[-1].lower()
    if (label != "pm_fwx_01_eddy_boundary" or design.GetDesignType() != "Maxwell 3D" or
            str(design.GetSolutionType()).lower().replace(" ", "") not in ("eddycurrent", "acmagnetic")):
        raise ValueError("Activate pm_fwx_01_eddy_boundary in the solved secondary-only project.")
    ed = design.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or str(ed.GetModelUnits()).lower() != "mm":
        raise ValueError("Use the original Global coordinates and mm.")
    if not set(("PCB", "P1", "S1")).issubset(ed.GetObjectsInGroup("Solids") or []):
        raise ValueError("Expected PCB and united P1 and S1 solids.")
    for name, top in (("PCB", TOP), ("P1", WALL), ("S1", WALL)):
        b = bounds(ed, name)
        if not (abs(b[2]) < .002 and abs(b[5]-top) < .002 and
                max(abs(b[i]) for i in (0, 1, 3, 4)) < 14.):
            raise ValueError("Unexpected PM_FWX_01 boundary geometry at " + name)
    # Some versions do not expose the winding current property. The two
    # independent winding report readings below provide a second case check.
    verified = True
    for name, expected in (("pri", 0.), ("sec", 1.)):
        try:
            node = design.GetChildObject("Excitations").GetChildObject(name)
            if "Current" not in list(node.GetPropNames() or []):
                raise ValueError("No Current property")
            current = float(node.GetPropSIValue("Current"))
        except Exception:
            verified = False
            continue
        if not abs(current-expected) < 1.e-8:
            raise ValueError("Wrong drive on %s. Expected pri=0 A and sec=1 A peak." % name)
    if not verified:
        if not str(project.GetName()).lower().startswith("pm_fwx_01_secondary_only"):
            raise ValueError("Cannot verify sources. Open a supplied PM_FWX_01_secondary_only_* project.")
        log("CHECK current readback unavailable. Verify 0 A pri, 1 A peak sec in the saved case.")
    return ed, verified


def mm(value):
    return "%.7fmm" % value


@contextmanager
def sample(ed, z0, z1, y0=-14., y1=14., disk=None):
    if not (0. <= z0 < z1 <= WALL and -14. <= y0 < y1 <= 14.):
        raise ValueError("Invalid sampling limits.")
    name = "PM_P1_mask_" + uuid.uuid4().hex[:12]
    attrs = ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#", "Color:=", "(100 160 195)",
             "Transparency:=", .95, "PartCoordinateSystem:=", "Global",
             "MaterialValue:=", '"vacuum"', "SolveInside:=", False]
    if disk:
        x, y, r = disk
        ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", mm(x), "YCenter:=", mm(y),
                           "ZCenter:=", mm(z0), "Radius:=", mm(r), "Height:=", mm(z1-z0),
                           "WhichAxis:=", "Z", "NumSides:=", "0"], attrs)
    else:
        ed.CreateBox(["NAME:BoxParameters", "XPosition:=", "-14mm", "YPosition:=", mm(y0),
                      "ZPosition:=", mm(z0), "XSize:=", "28mm", "YSize:=", mm(y1-y0),
                      "ZSize:=", mm(z1-z0)], attrs)
    try:
        if name not in list(ed.GetObjectsInGroup("Non Model") or []):
            raise RuntimeError("Temporary mask was not recognized as non-model.")
        yield name
    finally:
        ed.Delete(["NAME:Selections", "Selections:=", name])


def regions():
    # Write the box samples first so that the layer heat survives a failed
    # cylinder read. No barrel heat can appear above the y=0 cut.
    yield "board", 0., TOP, -14., 14., None
    yield "leads", TOP, WALL, -14., 14., None
    yield "opposite", 0., TOP, 0., 14., None
    yield "facing_all", 0., TOP, -14., 0., None
    for key, (lo, hi) in zip(LAYERS, LEVELS):
        yield key, lo, hi, -14., 14., None
        yield key+"_opp", lo, hi, 0., 14., None
        yield key+"_end", lo, hi, -14., 0., None
    lower = [pair[1] for pair in LEVELS] + [0.]
    upper = [TOP] + [pair[0] for pair in LEVELS]
    for key, lo, hi in zip(GAPS, lower, upper):
        yield key, lo, hi, -14., 14., None
    yield "body", 0., TOP, -14., 14., (0., 0., R_BODY)
    for key, (lo, hi) in zip(LAYERS, LEVELS):
        yield key+"_body", lo, hi, -14., 14., (0., 0., R_BODY)
    for site, holes in enumerate(SITES):
        for hole, (x, y) in enumerate(holes):
            yield "via%d_%d" % (site, hole), 0., TOP, -14., 14., (x, y, .250)


def convergence(design, folder):
    """Export native pass history when available. Never request more passes."""
    path = os.path.join(folder, "Setup1.conv")
    try:
        design.ExportConvergence("Setup1", "", path)
        with io.open(path, "rb") as f:
            data = f.read()
        if not data:
            raise ValueError("Empty convergence export")
    except Exception:
        return "Convergence unavailable. See Setup1 > Convergence."
    text = data.replace(b"\x00", b"").decode("ascii", "ignore")
    counts = re.search(r"Completed\s*:\s*(\d+)", text, re.I)
    pairs = [re.search(label + r"\s*:\s*\(([^()\r\n]{1,45})\)", text, re.I)
             for label in ("Current", "Target")]
    if counts and all(pairs):
        row = re.search(r"(?m)^[ \t]*\|?[ \t]*"+counts.group(1)+r"\s*\|\s*([\d,]+)\s*\|", text)
        cells = row.group(1) if row else "see Setup1"
        return "Passes %s   Tets %s   Energy error / delta (%%)  %s   target %s" % (
            counts.group(1), cells, pairs[0].group(1), pairs[1].group(1))
    return "See Setup1.conv for the native pass history."


def pct(q, ref):
    if ref <= 0.:
        raise ValueError("Nonpositive reference for a required integration check.")
    return 100.*(q-ref)/ref


def partition(v):
    """Check independent integrals, then derive nonoverlapping regions in mW."""
    checks = [pct(v["whole"], v["report"]), pct(v["board"]+v["leads"], v["whole"]),
              pct(v["opposite"]+v["facing_all"], v["board"])]
    gap_sum = sum(v[k] for k in GAPS)
    checks += [pct(sum(v[k] for k in LAYERS)+gap_sum, v["board"]),
               pct(sum(v[k+"_opp"] for k in LAYERS), v["opposite"]),
               pct(sum(v[k+"_end"] for k in LAYERS)+gap_sum, v["facing_all"]),
               pct(sum(v[k+"_body"] for k in LAYERS), v["body"])]
    nonnegative = []
    for key in LAYERS:
        checks.append(pct(v[key+"_opp"]+v[key+"_end"], v[key]))
        v[key+"_tips"] = v[key]-v[key+"_body"]
        v[key+"_front"] = v[key+"_body"]-v[key+"_opp"]
        nonnegative.extend([v[key+"_tips"], v[key+"_front"]])
    for i in range(6):
        v["site%d"%i] = sum(v["via%d_%d"%(i, j)] for j in range(4))
    v["terminals"] = v["site0"]+v["site5"]
    v["links"] = sum(v["site%d"%i] for i in range(1, 5))
    v["barrels"] = v["terminals"]+v["links"]
    v["front"] = v["body"]-v["opposite"]
    v["tabs"] = v["board"]-v["body"]-v["barrels"]
    v["inner_gaps"] = sum(v[k] for k in GAPS[1:-1])
    v["at_levels"] = v["barrels"]-gap_sum
    nonnegative.extend([v["front"], v["at_levels"], v["tabs"]])
    checks.append(pct(sum(v[k+"_tips"] for k in LAYERS)+gap_sum, v["board"]-v["body"]))
    worst = max(map(abs, checks))
    drift = abs(pct(v["repeat"], v["whole"]))
    ok = (worst <= TOL_PCT and drift <= .0001 and min(nonnegative) >= 0.
          and min(v["via%d_%d"%(s, j)] for s in range(6) for j in range(4)) > 0.)
    return ok, worst, drift


# Frozen Studio 7.25.0 Fine values from benchmark_p1_refinement.py.
# Comparisons only. These numbers never determine the field values or validation.
STUDIO = {
    "L02": 0.235433568637,
    "L02_body": 0.147428857431,
    "L02_bot": 0.035116449205,
    "L02_center": 0.036143811872,
    "L02_end": 0.168503441485,
    "L02_front": 0.080498730278,
    "L02_inner": 0.043725421197,
    "L02_mid": 0.072922312203,
    "L02_opp": 0.066930127153,
    "L02_rim": 0.067559624362,
    "L02_tips": 0.088004711207,
    "L02_to9": 0.079869233068,
    "L02_top": 0.039390096023,
    "L04": 0.120763564112,
    "L04_body": 0.063007984390,
    "L04_end": 0.092498321675,
    "L04_front": 0.034742741953,
    "L04_opp": 0.028265242437,
    "L04_tips": 0.057755579722,
    "L06": 0.104190341045,
    "L06_body": 0.050332840776,
    "L06_bot": 0.012591852773,
    "L06_center": 0.008232253831,
    "L06_end": 0.082079011242,
    "L06_front": 0.028221510972,
    "L06_inner": 0.015734812727,
    "L06_mid": 0.025106432710,
    "L06_opp": 0.022111329804,
    "L06_rim": 0.026365774218,
    "L06_tips": 0.053857500270,
    "L06_to9": 0.023967066558,
    "L06_top": 0.012634555293,
    "L08": 0.119197459581,
    "L08_body": 0.062134621009,
    "L08_end": 0.091334670982,
    "L08_front": 0.034271832410,
    "L08_opp": 0.027862788599,
    "L08_tips": 0.057062838572,
    "L10": 0.231905451372,
    "L10_body": 0.144607962946,
    "L10_bot": 0.038703781640,
    "L10_center": 0.035303037205,
    "L10_end": 0.165490650277,
    "L10_front": 0.078193161851,
    "L10_inner": 0.041430916209,
    "L10_mid": 0.071379543267,
    "L10_opp": 0.066414801095,
    "L10_rim": 0.067874009533,
    "L10_tips": 0.087297488425,
    "L10_to9": 0.076733953414,
    "L10_top": 0.034524638040,
    "at_levels": 0.012426081333,
    "barrels": 0.071850165401,
    "board": 0.870914468815,
    "body": 0.467512266552,
    "bottom_stub": 0.005702084228,
    "facing_all": 0.659330179728,
    "front": 0.255927977465,
    "gap02_04": 0.009613525253,
    "gap04_06": 0.008513279040,
    "gap06_08": 0.008628736514,
    "gap08_10": 0.009736171392,
    "inner_gaps": 0.036491712199,
    "leads": 0.071171801940,
    "links": 0.035549661258,
    "opposite": 0.211584289087,
    "site0": 0.018293484459,
    "site1": 0.009307611929,
    "site2": 0.008454657702,
    "site3": 0.008407073279,
    "site4": 0.009380318348,
    "site5": 0.018007019684,
    "tabs": 0.331552036862,
    "terminals": 0.036300504143,
    "top_stub": 0.017230287641,
    "via0_0": 0.005076225405,
    "via0_1": 0.006365754517,
    "via0_2": 0.004798953057,
    "via0_3": 0.002052551480,
    "via1_0": 0.003083539026,
    "via1_1": 0.003132951829,
    "via1_2": 0.001307944286,
    "via1_3": 0.001783176788,
    "via2_0": 0.002867217606,
    "via2_1": 0.002702659324,
    "via2_2": 0.000887181357,
    "via2_3": 0.001997599415,
    "via3_0": 0.002698136997,
    "via3_1": 0.002845281863,
    "via3_2": 0.000877052191,
    "via3_3": 0.001986602227,
    "via4_0": 0.003081386918,
    "via4_1": 0.003156343393,
    "via4_2": 0.001337799063,
    "via4_3": 0.001804788973,
    "via5_0": 0.006282965838,
    "via5_1": 0.004643971909,
    "via5_2": 0.005376443384,
    "via5_3": 0.001703638554,
    "whole": 0.942086270755,
}


# Separate experimental prediction, order 8 on Fine. Comparison only.
TRIAL = {
    "L02": 0.250488652435,
    "L02_body": 0.162576511526,
    "L02_bot": 0.038606839183,
    "L02_center": 0.034221592805,
    "L02_end": 0.171831000779,
    "L02_front": 0.083918859870,
    "L02_inner": 0.044178105254,
    "L02_mid": 0.080481167961,
    "L02_opp": 0.078657651656,
    "L02_rim": 0.084176813467,
    "L02_tips": 0.087912140909,
    "L02_to9": 0.078399698059,
    "L02_top": 0.043488504382,
    "L04": 0.127547059382,
    "L04_body": 0.069247081304,
    "L04_end": 0.095098670784,
    "L04_front": 0.036798692706,
    "L04_opp": 0.032448388598,
    "L04_tips": 0.058299978078,
    "L06": 0.107323455466,
    "L06_body": 0.053459878093,
    "L06_bot": 0.013375022761,
    "L06_center": 0.008236308196,
    "L06_end": 0.082689432252,
    "L06_front": 0.028825854879,
    "L06_inner": 0.015676422752,
    "L06_mid": 0.026667538983,
    "L06_opp": 0.024634023214,
    "L06_rim": 0.029547147144,
    "L06_tips": 0.053863577374,
    "L06_to9": 0.023912730949,
    "L06_top": 0.013417316349,
    "L08": 0.126046893778,
    "L08_body": 0.068434549200,
    "L08_end": 0.093824515232,
    "L08_front": 0.036212170653,
    "L08_opp": 0.032222378546,
    "L08_tips": 0.057612344579,
    "L10": 0.247169013296,
    "L10_body": 0.160011626587,
    "L10_bot": 0.042865275150,
    "L10_center": 0.033451675051,
    "L10_end": 0.168471256448,
    "L10_front": 0.081313869739,
    "L10_inner": 0.041898347835,
    "L10_mid": 0.079065831427,
    "L10_opp": 0.078697756848,
    "L10_rim": 0.084661603700,
    "L10_tips": 0.087157386709,
    "L10_to9": 0.075350022886,
    "L10_top": 0.038080520010,
    "at_levels": 0.012232472687,
    "barrels": 0.070979301750,
    "board": 0.917321903421,
    "body": 0.513729646709,
    "bottom_stub": 0.005626509469,
    "facing_all": 0.670661704559,
    "front": 0.267069447847,
    "gap02_04": 0.009489057492,
    "gap04_06": 0.008460754627,
    "gap06_08": 0.008574556708,
    "gap08_10": 0.009602803329,
    "inner_gaps": 0.036127172156,
    "leads": 0.071340800995,
    "links": 0.034990401013,
    "opposite": 0.246660198862,
    "site0": 0.018134622711,
    "site1": 0.009120730622,
    "site2": 0.008359546356,
    "site3": 0.008313279138,
    "site4": 0.009196844898,
    "site5": 0.017854278025,
    "tabs": 0.332612954962,
    "terminals": 0.035988900737,
    "top_stub": 0.016993147438,
    "via0_0": 0.005104149742,
    "via0_1": 0.006261315103,
    "via0_2": 0.004738351651,
    "via0_3": 0.002030806216,
    "via1_0": 0.003026498387,
    "via1_1": 0.003074880916,
    "via1_2": 0.001272724357,
    "via1_3": 0.001746626962,
    "via2_0": 0.002830913856,
    "via2_1": 0.002668265131,
    "via2_2": 0.000889854557,
    "via2_3": 0.001970512811,
    "via3_0": 0.002664051970,
    "via3_1": 0.002810035857,
    "via3_2": 0.000879312651,
    "via3_3": 0.001959878660,
    "via4_0": 0.003022585676,
    "via4_1": 0.003100089325,
    "via4_2": 0.001306621305,
    "via4_3": 0.001767548592,
    "via5_0": 0.006127753888,
    "via5_1": 0.004625366529,
    "via5_2": 0.005413848886,
    "via5_3": 0.001687308722,
    "whole": 0.988662704415,
}


# Use the center turn as a control on the same solve. Each radial integral
# spans the full foil thickness. Each thin slice spans the entire foil body.
DETAIL = ("L02", "L06", "L10")


def refinement_regions():
    for item in regions():
        yield item
    for k, (lo, hi) in zip(LAYERS, LEVELS):
        if k in DETAIL:
            for label, radius in (("inner", 5.), ("to9", 9.)):
                yield k+"_"+label, lo, hi, -14., 14., (0., 0., radius)
            h = (hi-lo)/4.
            for label, start, end in (("bot", lo, lo+h), ("mid", lo+h, hi-h), ("top", hi-h, hi)):
                yield k+"_"+label, start, end, -14., 14., (0., 0., R_BODY)


def mesh_case(project, design, log):
    # A project name is a label only. Confirm the named operation on these
    # four faces when the API exposes it. Never infer solution convergence.
    name = str(project.GetName()).lower()
    tier = next((k for k in ("R1", "R2") if name.startswith(
        "pm_fwx_01_secondary_only_"+k.lower()+"_")), None)
    if not tier:
        return "Original or other mesh", True
    op = "P1_L02_L10_"+tier
    try:
        mesh = design.GetModule("MeshSetup")
        assigned = set(int(x) for x in (mesh.GetAssignment(op) or ()))
        ed = design.SetActiveEditor("3D Modeler")
        expected = set()
        for lo, hi in (LEVELS[0], LEVELS[-1]):
            for z in (lo, hi):
                params = ["NAME:FaceParameters", "BodyName:=", "P1",
                          "XPosition:=", "0mm", "YPosition:=", "7mm", "ZPosition:=", mm(z)]
                expected.add(int(ed.GetFaceByPosition(params)))
        if len(expected) == 4 and min(expected) > 0 and assigned == expected:
            return op+"  four P1 faces confirmed", True
    except Exception:
        pass
    log("CHECK %s assignment manually. Raw results retained." % op)
    return op+"  assignment unverified", False


# P1 reference in mW, from the original user-supplied secondary-only
# boundary run at 500 kHz. The comparison is independent of the mesh checks.
ORIGINAL = dict(board=.992118, leads=.051035, whole=1.043153, body=.552495,
                tabs=.377210, barrels=.062413, L02_body=.182692, L04_body=.076174,
                L06_body=.055935, L08_body=.072352, L10_body=.165343)


def summarize(v, folder, log, verified):
    ok, worst, drift = partition(v)
    depth = []
    for k in DETAIL:
        body = v[k+"_body"]
        v[k+"_rim"] = body-v[k+"_to9"]
        v[k+"_center"] = v[k+"_to9"]-v[k+"_inner"]
        if body <= 0. or min(v[k+"_"+s] for s in ("inner", "center", "rim", "top", "mid", "bot")) <= 0.:
            ok = False
        if body > 0.:
            depth.append(abs(pct(sum(v[k+"_"+s] for s in ("top", "mid", "bot")), body)))
    thin = max(depth) if depth else float("inf")
    valid_depth = len(depth) == len(DETAIL) and thin <= TOL_PCT
    log("P1 integration %s   closure %.4f%%   repeat %.4g%%   depth closure %.4f%%" %
        ("OK" if ok and valid_depth else "CHECK", worst, drift, thin))
    log("Whole P1 report %.6f mW    S1 report %.6f mW (leads included)" %
        (v["report"], v["sec_report"]))
    compare = verified and ok and valid_depth
    if not compare:
        log("REVIEW before comparison. Verify sources, mesh and cuts. Raw mW retained.")
    log("P1 mW       This run   Original    Change     Studio    Error      Trial     Error")
    for k in ("board", "leads", "whole", "body", "tabs", "barrels"):
        q = v[k]
        error = "%+7.2f%%"%pct(STUDIO[k], q) if compare and q > 0. else "      --"
        trial_err = "%+7.2f%%"%pct(TRIAL[k], q) if compare and q > 0. else "      --"
        log("%-9s  %9.6f  %9.6f  %+7.2f%%  %9.6f %s  %9.6f %s" %
            (k, q, ORIGINAL[k], pct(q, ORIGINAL[k]), STUDIO[k], error, TRIAL[k], trial_err))
    log("Body mW     This run   Original    Change     Studio      Trial      y>=0        y<0")
    for k in LAYERS:
        name = k+"_body"
        log("%-9s  %9.6f  %9.6f  %+7.2f%%  %9.6f  %9.6f  %9.6f  %9.6f" %
            (k, v[name], ORIGINAL[name], pct(v[name], ORIGINAL[name]), STUDIO[name],
             TRIAL[name], v[k+"_opp"], v[k+"_front"]))
    log("Body mW      r<5       5..9     9..9.525 | top 1/4   mid 1/2   bot 1/4")
    for k in DETAIL:
        log("%s       "%k+"  ".join("%.6f"%v[k+"_"+s] for s in
                                     ("inner", "center", "rim", "top", "mid", "bot")))
    log("Radii in mm. Radius and depth each partition the same body. Top = higher z.")
    log("Studio 7.25.0 plated Fine. Trial adds edge currents on Fine. Change vs original AEDT.")
    log("Error = 100*(prediction/this run - 1). Both y columns are from this Maxwell run.")
    log("Check mesh stability across runs. Partition checks test integration only.")
    with io.open(os.path.join(folder, "regions.csv"), "w", encoding="utf-8") as out:
        out.write(u"region,Maxwell_mW,original_mW,change_pct,Studio_Fine_mW,Studio_error_pct,trial_mW,trial_error_pct\n")
        for k in sorted(v):
            q = v[k]
            first = "%.12g,%.9g"%(ORIGINAL[k],pct(q,ORIGINAL[k])) if k in ORIGINAL else ","
            value = "%.12g"%STUDIO[k] if k in STUDIO else ""
            err = "%.9g"%pct(STUDIO[k], q) if k in STUDIO and compare and q > 0. else ""
            trial = "%.12g"%TRIAL[k] if k in TRIAL else ""
            trial_err = "%.9g"%pct(TRIAL[k], q) if k in TRIAL and compare and q > 0. else ""
            out.write(u"%s,%.12g,%s,%s,%s,%s,%s\n"%(k, q, first, value, err, trial, trial_err))
    return compare


def run(desktop):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if design is None or not project.GetPath() or not os.path.isdir(project.GetPath()):
        raise ValueError("Open the saved secondary-only project with its matching .aedtresults folder.")
    folder = tempfile.mkdtemp(prefix="PM_P1_refine_", dir=project.GetPath())
    path = os.path.join(folder, "summary.txt")
    desktop.AddMessage("", "", 0, "P1 mesh check output " + path)
    v = {}
    stage = "checking the design"
    with io.open(path, "w", encoding="utf-8") as txt:
        def log(msg):
            txt.write(u"%s\n"%msg)
            txt.flush()
        try:
            log(u"%s   %s   AEDT %s"%(project.GetName(), SOLUTION, desktop.GetVersion()))
            log("PM_FWX_01 boundary   500 kHz   expected 100 C   pri 0 A   sec 1 A peak")
            ed, verified = check_case(project, design, log)
            report = design.GetModule("ReportSetup")
            calc = design.GetModule("FieldsReporter")
            stage = "reading the saved winding reports"
            v = {"report": milliwatts(report, "PerWindingSolidLoss(pri)"),
                 "sec_report": milliwatts(report, "PerWindingSolidLoss(sec)")}
            if v["report"] <= 0. or v["sec_report"] <= 0.:
                raise ValueError("Both winding reports must be positive for this drive.")
            tier, mesh_ok = mesh_case(project, design, log)
            log(tier+"    winding currents "+("confirmed" if verified else "unverified"))
            log(convergence(design, folder))
            stage = "reading P1 saved fields (check the matching .aedtresults folder)"
            with io.open(os.path.join(folder, "raw_areas.csv"), "w", encoding="utf-8") as raw:
                raw.write(u"region,shape,z_min_mm,z_max_mm,y_min_mm,y_max_mm,cx_mm,cy_mm,r_mm,P1_mW\n")
                def record(key, spec, q):
                    v[key] = q
                    raw.write(u"%s,%s,%.12g\n"%(key, spec, q))
                    raw.flush()
                record("whole", "whole,,,,,,,", power(calc, report))
                if v["whole"] <= 0.:
                    raise ValueError("No positive P1 loss for the saved case.")
                for key, lo, hi, y0, y1, disk in refinement_regions():
                    stage = key
                    with sample(ed, lo, hi, y0, y1, disk) as mask:
                        q = power(calc, report, mask)
                    spec = ("disk,%.6f,%.6f,,,%.6f,%.6f,%.6f"%((lo, hi)+disk) if disk else
                            "box,%.6f,%.6f,%.6f,%.6f,,,"%(lo, hi, y0, y1))
                    record(key, spec, q)
                stage = "rechecking the whole P1 field"
                record("repeat", "whole,,,,,,,", power(calc, report))
            stage = "checking partitions"
            ok = summarize(v, folder, log, verified and mesh_ok)
        except Exception as exc:
            log(u"INCOMPLETE at %s. %s"%(stage, exc))
            if all(key in v for key in LAYERS+GAPS):
                log("Partial P1 samples (mW), unchecked. See raw_areas.csv.")
                log("PCB %.6f    leads %.6f    whole %.6f"%(v["board"], v["leads"], v["whole"]))
                for key in LAYERS:
                    log("%s   all %.6f    opposite %.6f    terminal side %.6f"%
                        (key, v[key], v[key+"_opp"], v[key+"_end"]))
                log("Barrels outside foil heights %.6f"%sum(v[key] for key in GAPS))
                if all(key+"_body" in v for key in LAYERS):
                    log("Foil bodies %.6f    tabs with vias %.6f"%(v["body"], v["board"]-v["body"]))
            desktop.AddMessage("", "", 2, "Incomplete P1 heat export. See " + path)
            raise
    desktop.AddMessage("", "", 0 if ok else 1, ("P1 mesh check complete. " if ok else "Review P1 heat. ")+path)
    return folder


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
