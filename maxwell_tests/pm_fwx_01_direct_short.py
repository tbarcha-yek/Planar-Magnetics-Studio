# -*- coding: utf-8 -*-
"""Run in AEDT with the Studio PM_FWX_01 Maxwell Eddy Current design active.

The new test project, short_circuit.csv and adaptive.conv are written beside
the active project in a new directory. Compatible with AEDT IronPython 2.7.
"""
from __future__ import print_function

import io
import math
import os
import tempfile

# For an independent convergence check, run again from the original design
# with FINE_MESH = True. The second run gets its own project and CSV.
FINE_MESH = False
FREQ_HZ = 500000.0
I_PEAK_A = 1.0
SETUP = "PM_DirectShort_500k"
SOLUTION = SETUP + " : LastAdaptive"
CATEGORIES = ("EddyCurrent", "AC Magnetic")
SIGMA_CU = 1.0 / (1.724e-8 * (1.0 + 0.00393 * (100.0 - 20.0)))


def validate_source(design):
    if design is None or design.GetDesignType() != "Maxwell 3D":
        raise ValueError("Activate the Studio PM_FWX_01 Maxwell 3D design.")
    kind = str(design.GetSolutionType()).lower().replace(" ", "")
    if "eddycurrent" not in kind and "acmagnetic" not in kind:
        raise ValueError("This test needs a Maxwell 3D Eddy Current design.")
    for var, expected in (("N_pri", 5), ("N_sec", 2)):
        if float(design.GetVariableValue(var)) != expected:
            raise ValueError("Use the PM_FWX_01 5:2 transformer design.")
    solids = set(design.SetActiveEditor("3D Modeler").GetObjectsInGroup("Solids"))
    for name in ("P1", "S1", "CORE_BOT", "CORE_TOP"):
        if name not in solids:
            raise ValueError("Missing Studio solid " + name)
    excitations = list(design.GetModule("BoundarySetup").GetExcitations())
    groups = set(name for name, kind in zip(excitations[::2], excitations[1::2])
                 if "winding" in str(kind).lower())
    if groups != set(["pri", "sec"]):
        raise ValueError("Expected exactly the 'pri' and 'sec' winding groups.")


def configure_short(project, design):
    # The closure, terminal pins, each foil and all barrels are already
    # united into P1 or S1. Set only these conductors to Studio's 100 C value.
    mat = "PM_DirectShort_Cu100C"
    project.GetDefinitionManager().AddMaterial(
        ["NAME:" + mat, "CoordinateSystemType:=", "Cartesian",
         "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
         "conductivity:=", "%.12g" % SIGMA_CU, "permeability:=", "1"])
    editor = design.SetActiveEditor("3D Modeler")
    editor.ChangeProperty(["NAME:AllTabs", ["NAME:Geometry3DAttributeTab",
        ["NAME:PropServers", "P1", "S1"], ["NAME:ChangedProps",
        ["NAME:Material", "Value:=", '"' + mat + '"']]]])
    winding = design.GetModule("BoundarySetup")
    for name, kind, amps in (("pri", "Current", "1A"), ("sec", "Voltage", "0A")):
        winding.EditWindingGroup(name, ["NAME:" + name, "Type:=", kind,
            "IsSolid:=", True, "Current:=", amps, "Voltage:=", "0V",
            "Resistance:=", "0ohm", "Inductance:=", "0nH",
            "ParallelBranchesNum:=", "1", "Phase:=", "0deg"])
    analysis = design.GetModule("AnalysisSetup")
    analysis.InsertSetup("EddyCurrent", ["NAME:" + SETUP, "Enabled:=", True,
        "MaximumPasses:=", 30 if FINE_MESH else 20, "MinimumPasses:=", 10 if FINE_MESH else 6,
        "MinimumConvergedPasses:=", 3, "PercentError:=", 0.1 if FINE_MESH else 0.25, "PercentRefinement:=", 30, "Frequency:=", "500kHz",
        "HasSweepSetup:=", False, "SolveFieldOnly:=", False, "UseCacheFor:=", ["Pass"],
        "SaveAllFields:=", True, "UseHighOrderShapeFunc:=", False])


def field_integral(design, quantity, volume, name):
    fields = design.GetModule("FieldsReporter")
    fields.CalcStack("clear")
    if quantity == "Wmag":
        # Maxwell AC magnetic solutions use peak phasors: the time-average
        # magnetic energy density is Re(B dot H*)/4 in linear material.
        fields.EnterQty("B")
        fields.EnterQty("H")
        fields.CalcOp("Conj")
        fields.CalcOp("Dot")
        fields.CalcOp("Real")
        fields.EnterScalar(0.25)
        fields.CalcOp("*")
    else:
        fields.EnterQty(quantity)
    fields.EnterVol(volume)
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(name, "Fields")


def read_si(report, category, ctx, expression):
    families = ["Freq:=", ["All"]]
    if category == "Fields":
        families += ["Phase:=", ["0deg"]]
    data = report.GetSolutionDataPerVariation(category, SOLUTION, ctx, families, [expression])
    if len(data) != 1:
        raise ValueError("Expected exactly one design variation for " + expression)
    result = data[0]
    frequencies = result.GetSweepValues("Freq", True)
    indices = [i for i, f in enumerate(frequencies) if abs(float(f) - FREQ_HZ) < 0.5]
    if len(indices) != 1:
        raise ValueError("Expected one 500 kHz sample for " + expression)
    idx = indices[0]
    real = float(result.GetRealDataValues(expression, True)[idx])
    imag = (float(result.GetImagDataValues(expression, True)[idx])
            if result.IsDataComplex(expression) else 0.0)
    if any(math.isnan(x) or math.isinf(x) for x in (real, imag)):
        raise ValueError("Nonfinite value for " + expression)
    return complex(real, imag)


def nonnegative_real(value, label):
    if value.imag != 0 or value.real < 0:
        raise ValueError("Invalid integrated " + label)
    return value.real


def read_report_values(report, measurements, notes):
    # Report availability differs by version and source type. Use complex
    # terminal voltage if present. A back EMF does not include the full drop.
    ctx = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    for category in CATEGORIES:
        available = set()
        for kind in ("Winding", "Loss"):
            try:
                names = list(report.GetAllQuantities(category, "Data Table", SOLUTION, ctx, kind))
                available.update(names)
                if kind == "Winding" and names:
                    notes.append("Available winding quantities: " + ", ".join(names))
            except Exception as error:
                notes.append("%s/%s report: %s" % (category, kind, error))
        for key, candidates in (
                ("Vpri", ("TerminalVoltage(pri)", "InputVoltage(pri)")),
                ("Ipri", ("Current(pri)", "InputCurrent(pri)")),
                ("Isec", ("Current(sec)", "InputCurrent(sec)")),
                ("P1_W", ("PerWindingSolidLoss(pri)",)),
                ("S1_W", ("PerWindingSolidLoss(sec)",))):
            if key in measurements:
                continue
            for expr in candidates:
                if expr not in available:
                    continue
                try:
                    value = read_si(report, category, ctx, expr)
                    if key in ("Isec", "Ipri", "Vpri") and value == 0:
                        notes.append("Ignoring zero %s on the driven transformer." % expr)
                        continue
                    measurements[key] = nonnegative_real(value, key) if key.endswith("_W") else value
                    break
                except Exception as error:
                    notes.append("%s: %s" % (expr, error))
        if available:
            break


def record_results(design, directory, source_label):
    report = design.GetModule("ReportSetup")
    # Integrate actual driven fields. Here 1/2 |Ipeak|^2 R = Pavg and
    # 1/4 |Ipeak|^2 L = Wmag,avg, for a linear magnetic loss experiment.
    integrations = (("P1_W", "OhmicLoss", "P1", "PMsc_P1"),
                    ("S1_W", "OhmicLoss", "S1", "PMsc_S1"),
                    ("Wmag_avg_J", "Wmag", "AllObjects", "PMsc_Wmag"))
    measurements = {}
    notes = []
    for key, quantity, volume, name in integrations:
        try:
            field_integral(design, quantity, volume, name)
            value = read_si(report, "Fields", [], name)
            measurements[key] = nonnegative_real(value, key)
        except Exception as error:
            notes.append("%s (%s in %s): %s" % (key, quantity, volume, error))

    read_report_values(report, measurements, notes)

    rows = [("frequency_Hz", FREQ_HZ), ("primary_peak_A", I_PEAK_A),
            ("copper_sigma_S_per_m", SIGMA_CU), ("fine_mesh", int(FINE_MESH))]
    for name in ("P1_W", "S1_W", "Wmag_avg_J"):
        if name in measurements:
            rows.append((name, measurements[name]))
    if "P1_W" in measurements and "S1_W" in measurements:
        watts = measurements["P1_W"] + measurements["S1_W"]
        rows.append(("Rsc_copper_mOhm", 2000 * watts / I_PEAK_A**2))
    if "Wmag_avg_J" in measurements:
        rows.append(("Lsc_energy_nH", 4e9 * measurements["Wmag_avg_J"] / I_PEAK_A**2))
    primary_current = measurements.get("Ipri", complex(I_PEAK_A))
    if "Ipri" in measurements:
        rows.extend([("Ipri_peak_real_A", primary_current.real),
                     ("Ipri_peak_imag_A", primary_current.imag)])
        if abs(primary_current - I_PEAK_A) > 1e-5 * I_PEAK_A:
            notes.append("Reported primary current differs from the imposed 1 A at zero phase; "
                         "check winding orientation and amplitude.")
    if "Vpri" in measurements:
        z = measurements["Vpri"] / primary_current
        rows.extend([("Vpri_peak_real_V", measurements["Vpri"].real),
                     ("Vpri_peak_imag_V", measurements["Vpri"].imag)])
        if z.real <= 0 or z.imag <= 0:
            notes.append("Reported primary voltage/current has a non-passive or zero "
                         "component. Verify terminal orientation and report definition.")
            del measurements["Vpri"]
        else:
            rows.extend([("Rsc_terminal_mOhm", 1000 * z.real),
                         ("Lsc_terminal_nH", 1e9 * z.imag / (2 * math.pi * FREQ_HZ))])
            if "Wmag_avg_J" in measurements:
                field_l = 4 * measurements["Wmag_avg_J"] / I_PEAK_A**2
                if field_l > 0:
                    rows.append(("terminal_minus_energy_L_percent",
                                 100 * (z.imag / (2 * math.pi * FREQ_HZ) / field_l - 1)))
    if "Isec" in measurements:
        rows.extend([("Isec_peak_real_A", measurements["Isec"].real),
                     ("Isec_peak_imag_A", measurements["Isec"].imag)])
    try:
        design.ExportConvergence(SETUP, "", os.path.join(directory, "adaptive.conv"))
    except Exception as error:
        notes.append("ExportConvergence: %s" % error)

    with io.open(os.path.join(directory, "short_circuit.csv"), "w", encoding="utf-8") as out:
        out.write(u"quantity,value\n")
        for label, value in rows:
            out.write(u"%s,%.12g\n" % (label, value))
    with io.open(os.path.join(directory, "run_notes.txt"), "w", encoding="utf-8") as out:
        out.write(u"Source: %s\nSolution: %s\n" % (source_label, SOLUTION))
        out.write(u"\n".join(notes))
    if not (("Vpri" in measurements or "Wmag_avg_J" in measurements) and
            "P1_W" in measurements and "S1_W" in measurements):
        raise RuntimeError("Incomplete report; the solved project can be postprocessed. "
                           "See run_notes.txt in " + directory)


def run(desktop):
    source_project = desktop.GetActiveProject()
    if source_project is None:
        raise ValueError("Open the Studio PM_FWX_01 Maxwell project first.")
    source = source_project.GetActiveDesign()
    validate_source(source)
    source_label = source_project.GetName() + "/" + source.GetName()
    base = source_project.GetPath()
    if not base or not os.path.isdir(base):
        base = os.path.expanduser("~")
    directory = tempfile.mkdtemp(prefix="PM_FWX_01_short_fine_" if FINE_MESH else "PM_FWX_01_short_", dir=base)
    desktop.AddMessage("", "", 0, "Direct short test output: " + directory)
    source_project.CopyDesign(source.GetName())
    project = desktop.NewProject()
    project.Paste()
    design = project.GetActiveDesign()
    if design is None:
        design = project.SetActiveDesign(source.GetName())
    validate_source(design)
    configure_short(project, design)
    project.SaveAs(os.path.join(directory, "PM_FWX_01_short.aedt"), True)
    design.Analyze(SETUP)
    try:
        record_results(design, directory, source_label)
    finally:
        project.Save()
    desktop.AddMessage("", "", 0, "Direct short test completed: " + directory)


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
