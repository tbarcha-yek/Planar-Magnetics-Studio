# -*- coding: utf-8 -*-
"""Optional HFSS 3D cross-check for PM_FWX_01. Native AEDT IronPython 2.7.
Load from the numbered drivers. No changes to existing projects during build.
"""
from __future__ import print_function
import io
import math
import os
import runpy
import uuid

DESIGN = "PM_FWX_01_HFSS"
SETUP = "Setup1"
ZREF = 1000.   # real ohms for both physical lumped port and reporting
EXTENT_MM = 80.  # half-side of a closed vacuum box
BODIES = ("P1", "S1", "FeedL", "FeedR", "PCB", "CORE_BOT", "CORE_TOP")
HERE = os.path.dirname(os.path.abspath(__file__))


def _mm(d):
    return "%.9fmm" % d


def _attr(name, material, flags=""):
    return ["NAME:Attributes", "Name:=", name, "Flags:=", flags,
            "Color:=", "(185 142 80)", "Transparency:=", 0,
            "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"%s"' % material,
            "SolveInside:=", True]


def _drive(ed, design):
    # Rectangular contacts cover the four exposed barrel annuli at each end.
    # Leave separate touching solids to keep contact losses out of PCB totals.
    x, y, z, half = 6.144233, -9.186350, 2.040, 1.
    for name, xc in (("FeedL", -x), ("FeedR", x)):
        ed.CreateBox(["NAME:BoxParameters", "XPosition:=", _mm(xc-half), "YPosition:=", _mm(y-half),
                      "ZPosition:=", _mm(z), "XSize:=", _mm(2*half), "YSize:=", _mm(2*half),
                      "ZSize:=", "1.25mm"], _attr(name, "PM_COPPER"))
    # Lift the bottom edge off the exposed S1 layer, which crosses below it.
    z += .25
    a = x-half
    pts = [(-a, z), (a, z), (a, z+1.), (-a, z+1.), (-a, z)]
    ed.CreatePolyline(["NAME:PolylineParameters", "IsPolylineCovered:=", True,
                       "IsPolylineClosed:=", True,
                       ["NAME:PolylinePoints"] + [
                           ["NAME:PLPoint", "X:=", _mm(u), "Y:=", _mm(y), "Z:=", _mm(v)]
                           for u, v in pts],
                       ["NAME:PolylineSegments"] + [
                           ["NAME:PLSegment", "SegmentType:=", "Line", "StartIndex:=", k,
                            "NoOfPoints:=", 2] for k in range(4)],
                       ["NAME:PolylineXSection", "XSectionType:=", "None", "XSectionOrient:=", "Auto",
                        "XSectionWidth:=", "0mm", "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
                        "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
                      _attr("PortSheet", "vacuum"))
    faces = [int(k) for k in ed.GetFaceIDs("PortSheet")]
    if len(faces) != 1:
        raise ValueError("The HFSS port needs one rectangular face.")
    ref = "%gohm" % ZREF
    design.GetModule("BoundarySetup").AssignLumpedPort([
        "NAME:1", "Faces:=", faces, "DoDeembed:=", False, "RenormalizeAllTerminals:=", True,
        ["NAME:Modes", ["NAME:Mode1", "ModeNum:=", 1, "UseIntLine:=", True,
          ["NAME:IntLine", "Coordinate System:=", "Global",
           "Start:=", [_mm(-a), _mm(y), _mm(z+.5)], "End:=", [_mm(a), _mm(y), _mm(z+.5)]],
          "AlignmentGroup:=", 0, "CharImp:=", "Zpi", "RenormImp:=", ref]],
        "ShowReporterFilter:=", False, "ReporterFilter:=", [True], "Impedance:=", ref])


def _inside(ed, name):
    def on():
        flag = ed.GetPropertyValue("Geometry3DAttributeTab", name, "Solve Inside")
        return str(flag).strip().lower() in ("true", "1", "-1")
    if not on():
        ed.ChangeProperty(["NAME:AllTabs", ["NAME:Geometry3DAttributeTab", ["NAME:PropServers", name],
                           ["NAME:ChangedProps", ["NAME:Solve Inside", "Value:=", True]]]])
    if not on():
        raise RuntimeError("HFSS did not enable Solve Inside on " + name)


def _sweep(module, name, start, stop, step, fields=False):
    module.InsertFrequencySweep(SETUP, ["NAME:"+name, "IsEnabled:=", True,
        "RangeType:=", "LinearStep", "RangeStart:=", "%dHz" % start, "RangeEnd:=", "%dHz" % stop,
        "RangeStep:=", "%dHz" % step, "Type:=", "Discrete", "SaveFields:=", fields,
        "SaveRadFields:=", False, "ExtrapToDC:=", False])


def build(desktop, directory):
    geometry = runpy.run_path(os.path.join(HERE, "_geometry.py"))
    project = desktop.NewProject()
    project.InsertDesign("HFSS", DESIGN, "DrivenModal", "")
    design = project.SetActiveDesign(DESIGN)
    ed = design.SetActiveEditor("3D Modeler")
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    geometry["materials"](project)
    geometry["board"](ed)
    _drive(ed, design)
    for name in BODIES:
        _inside(ed, name)
    args = ["NAME:RegionParameters"]
    for axis in "XYZ":
        for sign, side in (("+", 1), ("-", -1)):
            prefix = sign+axis+"Padding"
            args += [prefix+"Type:=", "Absolute Position", prefix+":=", _mm(side*EXTENT_MM)]
    ed.CreateRegion(args, _attr("Region", "vacuum", "Wireframe#"))
    analysis = design.GetModule("AnalysisSetup")
    analysis.InsertSetup("HfssDriven", ["NAME:"+SETUP, "AdaptMultipleFreqs:=", False,
        "Frequency:=", "1.8MHz", "MaxDeltaS:=", 0.002, "PortsOnly:=", False,
        "UseMatrixConv:=", False, "MaximumPasses:=", 15, "MinimumPasses:=", 4,
        "MinimumConvergedPasses:=", 2, "PercentRefinement:=", 25, "IsEnabled:=", True,
        ["NAME:MeshLink", "ImportMesh:=", False], "BasisOrder:=", 1, "DoLambdaRefine:=", False,
        "UseDomains:=", False, "UseIterativeSolver:=", False, "EnhancedLowFreqAccuracy:=", True,
        "SaveRadFieldsOnly:=", False, "SaveAnyFields:=", True])
    _sweep(analysis, "Check500", 500000, 550000, 50000, True)
    _sweep(analysis, "Wide", 600000, 2500000, 50000)
    path = os.path.join(directory, DESIGN+"_"+uuid.uuid4().hex[:8]+".aedt")
    project.SaveAs(path, False)
    desktop.AddMessage("", "", 0, "HFSS project "+path+". Validate and analyze Setup1 including Check500 and Wide.")
    return path


def _active(desktop):
    p = desktop.GetActiveProject()
    d = p.GetActiveDesign() if p else None
    if d is None or str(d.GetDesignType()) != "HFSS" or str(d.GetName()).split(";")[-1] != DESIGN:
        raise ValueError("Activate the PM_FWX_01_HFSS design before running this script.")
    # A terminal or composite solution has different source normalization.
    # The single-port power balance below also assumes there is no S1 port.
    solver = str(d.GetSolutionType()).lower().replace(" ", "")
    if solver not in ("drivenmodal", "modal", "hfssmodal", "hfssmodalnetwork"):
        raise ValueError("Use the original HFSS Driven Modal network design. Found "+solver)
    exc = list(d.GetModule("BoundarySetup").GetExcitations() or [])
    if (len(exc) != 2 or str(exc[0]) not in ("1", "1:1") or
            str(exc[1]).lower().replace(" ", "") != "lumpedport"):
        raise ValueError("Expected only lumped port 1 on P1. Found "+str(exc))
    return d


def _data(report, sweep, expr, field=False):
    selection = ["Freq:=", ["All"]]
    category = "Modal Solution Data"
    ctx = ["Domain:=", "Sweep"]
    if field:
        category, ctx = "Fields", []
        selection += ["Phase:=", ["0deg"]]
    else:
        # The 2024 R2 CreateReport guide lists both modal category names.
        try:
            available = list(report.GetAvailableReportTypes() or [])
        except Exception:
            available = []
        if category not in available and "Modal S Parameters" in available:
            category = "Modal S Parameters"
    values = list(report.GetSolutionDataPerVariation(category, SETUP+" : "+sweep, ctx, selection, [expr]))
    if len(values) != 1:
        raise ValueError("Need one nominal solution for "+expr+" in "+sweep)
    data = values[0]
    freq = list(map(float, data.GetSweepValues("Freq", True)))
    real = list(map(float, data.GetRealDataValues(expr, True)))
    imag = (list(map(float, data.GetImagDataValues(expr, True)))
            if not field or data.IsDataComplex(expr) else [0.]*len(real))
    if (not freq or len(freq) != len(real) or len(freq) != len(imag)
            or len(set(freq)) != len(freq)
            or any(math.isnan(x) or math.isinf(x) for x in freq+real+imag)):
        raise ValueError("Incomplete or invalid "+sweep+" values for "+expr)
    return sorted((f, complex(r, i)) for f, r, i in zip(freq, real, imag))


def _response(report, sweep, center=None):
    rows = []
    for f, s in _data(report, sweep, "S(1,1)"):
        if min(abs(1.-s), abs(1.+s)) < 1.e-13:
            raise ValueError("Singular S11 at %.12g Hz. Inspect port and convergence." % f)
        z = ZREF*(1.+s)/(1.-s)
        rows.append((f, s, z, 1./z))
    if sweep == "Check500":
        expected = [500000, 550000]
    elif sweep == "Wide":
        expected = range(600000, 2500001, 50000)
    elif sweep == "Fine" and center is not None:
        expected = range(center-10000, center+10001, 500)
    else:
        raise ValueError("No reference frequency grid for "+sweep)
    if len(rows) != len(expected) or any(abs(a-r[0]) > .1 for a, r in zip(expected, rows)):
        raise ValueError("Incomplete or changed frequency grid in "+sweep)
    return rows


def _cross(rows):
    # A parallel resonance goes from inductive to capacitive at the input.
    for r, s in zip(rows, rows[1:]):
        if r[3].imag < 0 <= s[3].imag:
            return r[0], s[0], r[0]-r[3].imag*(s[0]-r[0])/(s[3].imag-r[3].imag)
    return None


def _fine_center(check, wide):
    if not check or not wide:
        raise ValueError("Need complete Check500 and Wide results to verify the Fine sweep center.")
    cross = _cross(check+wide)
    if not cross:
        raise ValueError("No inductive-to-capacitive crossing in 0.5 to 2.5 MHz. Inspect the wide result first.")
    return int(round(cross[2]/500.))*500


def refine(desktop):
    design = _active(desktop)
    a = design.GetModule("AnalysisSetup")
    if "Fine" in list(a.GetSweeps(SETUP)):
        raise ValueError("Fine already exists. No setup changed.")
    report = design.GetModule("ReportSetup")
    mid = _fine_center(_response(report, "Check500"), _response(report, "Wide"))
    _sweep(a, "Fine", mid-10000, mid+10000, 500)
    desktop.AddMessage("", "", 0, "Added Fine near %d Hz. Save and analyze Fine, then export again." % mid)
    return mid


def _fields(design, s, folder, note):
    report = design.GetModule("ReportSetup")
    fields = design.GetModule("FieldsReporter")
    def read(expr):
        points = [x for f, x in _data(report, "Check500", expr, True) if abs(f-500000.) < .1]
        if len(points) != 1 or points[0].imag:
            raise ValueError("No unique 500 kHz scalar for "+expr)
        return points[0].real
    def loss(body):
        expr = "PMloss_"+uuid.uuid4().hex[:10]
        fields.CalcStack("clear")
        fields.EnterQty("VolumeLossDensity")
        fields.EnterVol(body)
        fields.CalcOp("Integrate")
        fields.AddNamedExpression(expr, "Fields")
        try:
            value = read(expr)
            if value < 0.:
                raise ValueError("Negative HFSS loss for "+body)
            return value
        finally:
            fields.DeleteNamedExpr(expr)
    # Default 1 W incident wave and a real port impedance. Compute, never fit,
    # the port current. Keep P1 contact masses separate from PCB copper.
    accepted = 1.-abs(s)**2
    current = (1.-s)/math.sqrt(ZREF)
    watts = [(name, loss(name)) for name in BODIES]
    heat = sum(w for _, w in watts)
    note.write(u"HFSS 500 kHz, default 1 W incident. Accepted %.10g W, integrated %.10g W.\n" %
               (accepted, heat))
    ok = accepted > 0. and abs(heat-accepted) <= .05*accepted
    factor = .5/abs(current)**2
    with io.open(os.path.join(folder, "hfss_loss.csv"), "w", encoding="utf-8") as out:
        out.write(u"body,actual_field_W,normalized_1A_peak_mW\n")
        for name, value in watts:
            out.write(u"%s,%.12g,%s\n" % (name, value, "%.12g" % (value*factor*1000.) if ok else ""))
    if not ok:
        raise ValueError("Accepted vs integrated power mismatch exceeds 5% or accepted power is nonpositive. "
                         "Normalized losses and section currents withheld. Check the mesh and source.")
    note.write(u"Normalized 1 A peak P1 drive. PCB copper %.8g mW, excluding both feed blocks.\n" %
               ((watts[0][1]+watts[1][1])*factor*1000.))
    cuts = runpy.run_path(os.path.join(HERE, "_cuts.py"))
    # HFSS Jvol is a peak phasor. Rotate into the terminal current datum and
    # convert the target 1 A peak to RMS. Port orientation may reverse all signs.
    coil = cuts["measure"](design, read, os.path.join(folder, "hfss_cuts.csv"),
                           peak_to_rms=.5/current, quantity="Jvol")
    if coil is None:
        raise ValueError("Partial Jvol data. Inspect hfss_cuts.csv.")
    note.write(u"Four-cut S1 mean magnitude %.9g mA RMS. Check P1 polarity before comparing phase.\n" %
               (1000.*abs(coil)))


def export(desktop, directory):
    design = _active(desktop)
    report = design.GetModule("ReportSetup")
    sets = list(design.GetModule("AnalysisSetup").GetSweeps(SETUP))
    path = os.path.join(directory, "hfss_impedance.csv")
    with io.open(os.path.join(directory, "hfss_summary.txt"), "w", encoding="utf-8") as note:
        with io.open(path, "w", encoding="utf-8") as out:
            note.write(u"PM_FWX_01_HFSS. S(1,1) with real %.8g ohm reference. Check convergence separately.\n" % ZREF)
            out.write(u"sweep,Hz,S_re,S_im,Z_re_ohm,Z_im_ohm,Z_abs_ohm,Y_re_S,Y_im_S\n")
            rows, wide, dataset = [], [], []
            for name in ("Check500", "Wide", "Fine"):
                if name in sets:
                    try:
                        center = _fine_center(rows, wide) if name == "Fine" else None
                        current = _response(report, name, center)
                        dataset.append((name, current))
                        if name == "Check500":
                            rows = current
                        elif name == "Wide":
                            wide = current
                    except Exception as err:
                        note.write(u"Incomplete %s sweep. %s\n" % (name, err))
                        desktop.AddMessage("", "", 1, "Incomplete "+name+" sweep. See hfss_summary.txt.")
                elif name != "Fine":
                    note.write(u"%s sweep missing.\n" % name)
            if not dataset:
                raise ValueError("No HFSS data available. Analyze Setup1 and check the sweep names.")
            for name, data in dataset:
                for f, s, z, y in data:
                    out.write(u"%s,%.12g,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g\n" %
                              (name, f, s.real, s.imag, z.real, z.imag, abs(z), y.real, y.imag))
                if any(abs(r[1]) > 1. for r in data):
                    note.write(u"%s has |S11| > 1. Inspect passivity and convergence.\n" % name)
                if name == "Check500":
                    note.write(u"500 kHz |Z| = %.8g ohm, including feed blocks.\n" % abs(data[0][2]))
                    continue
                search = rows+data if name == "Wide" else data
                peak = max(search, key=lambda r: abs(r[2]))
                note.write(u"%s highest sampled |Z| %.9g ohm at %.9g Hz.\n" %
                           (name, abs(peak[2]), peak[0]))
                cross = _cross(search)
                if cross:
                    note.write(u"%s inductive-to-capacitive bracket %.9g to %.9g Hz, interpolated Im(Y)=0 near %.9g Hz.\n" %
                               ((name,)+cross))
                else:
                    note.write(u"%s contains no bracketed inductive-to-capacitive crossing.\n" % name)
        try:
            if not rows:
                raise ValueError("Check500 has no valid solution.")
            _fields(design, rows[0][1], directory, note)
        except Exception as err:
            note.write(u"Field extraction incomplete. %s\n" % err)
            desktop.AddMessage("", "", 1, "HFSS field extraction incomplete. See hfss_summary.txt.")
    desktop.AddMessage("", "", 0, "HFSS output "+path)
    return path
