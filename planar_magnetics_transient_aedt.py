# -*- coding: utf-8 -*-
"""Maxwell 3D Transient A-Phi assembly, embedded in the standalone IronPython export."""
from collections import Counter
from numbers import Integral
import io
import os
import re
import traceback


def _td_formulation(version):
    match = re.search(r"(20\d{2})\.(\d+)", str(version))
    if not match:
        raise RuntimeError("Could not identify the AEDT release from " + str(version))
    release = tuple(map(int, match.groups()))
    if release < (2024, 2):
        raise RuntimeError("This transient layout export requires AEDT 2024 R2 or newer. Found " + str(version))
    # The native solution/setup identifiers changed with the Maxwell solver names.
    return "TransientAPhiFormulation" if release < (2025, 2) else "Transient APhi"


def _td_sine_text(value):
    """Normalize trivial display formatting when AEDT reads back a time expression."""
    compact = re.sub(r"\s+", "", str(value)).lower()
    compact = re.sub(r"(\d)(?:a|hz)(?=[*)])", r"\1", compact)
    compact = re.sub(r"(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?",
                     lambda match: "%.12g" % float(match.group()), compact)
    return re.sub(r"^1\*(?=sin\()", "", compact)


def _td_set_drives(design, ports, drives, frequency_hz):
    """Set sine drives at physical positive nodes; zero-voltage shorts are floating."""
    if set(drives) != set(ports):
        raise ValueError("Each pad port requires an explicit drive")
    excitations = design.GetChildObject("Excitations")
    for winding, port in ports.items():
        mode, amplitude = drives[winding]
        if mode not in ("Current", "Voltage") or (mode == "Voltage" and amplitude != 0):
            raise ValueError("Use current drives and a floating zero-volt short for the transient comparison")
        node = excitations.GetChildObject(port)
        _pad_set_choice(node, "Excitation Type", mode)
        node = excitations.GetChildObject(port)
        properties = list(node.GetPropNames())
        reference = next((p for p in ("Ground Terminal", "Negative Terminal") if p in properties), None)
        if reference is None or mode not in properties:
            raise RuntimeError("Cannot access %s source and reference on proxy %s: %s" % (mode, port, properties))
        _pad_set_choice(node, reference, "Floating" if mode == "Voltage" else "Ideal Ground")
        unit = "A" if mode == "Current" else "V"
        if amplitude == 0:
            node.SetPropValue(mode, "0" + unit)
            if _pad_read_si(node.GetPropValue(mode), unit) != 0:
                raise RuntimeError("Maxwell did not apply a zero %s at %s" % (mode, port))
        else:
            # AEDT's 2024 R2 ECAD tutorial uses SI coefficients and the reserved
            # Time variable in the proxy's Current expression. All drives use peak A.
            expression = "%.12g*sin(2*pi*%.12g*Time)" % (amplitude, frequency_hz)
            node.SetPropValue(mode, expression)
            actual = node.GetPropValue(mode)
            if _td_sine_text(actual) != _td_sine_text(expression):
                raise RuntimeError("Expected %s at %s; Maxwell returned %s" % (expression, port, actual))


def _td_setup_args(frequency_hz, steps_per_cycle, cycles):
    step = 1. / (float(frequency_hz) * steps_per_cycle)
    stop = float(cycles) / frequency_hz
    # Use the documented "Every N Steps" time window. Scalar time histories
    # are available throughout; expensive full fields only cover the final
    # three periods. Start one step early so AEDT's comparison of rounded
    # time values cannot discard the boundary sample used in cycle averaging.
    start = max(0., (cycles - 3.) / frequency_hz - step)
    return ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
            "StopTime:=", "%.16gs" % stop, "TimeStep:=", "%.16gs" % step,
            "OutputPerObjectSolidLoss:=", True, "FastReachSteadyState:=", False,
            "AutoDetectSteadyState:=", False, "IsGeneralTransient:=", True,
            "IsHalfPeriodicTransient:=", False, "SaveFieldsType:=", "Every N Steps",
            "N Steps:=", "1", "Steps From:=", "%.16gs" % start, "Steps To:=", "%.16gs" % stop]


def _td_build_geometry(project, design, edb_path, bindings):
    """Import the winding layout and configure the case boundary and mesh."""
    editor = design.SetActiveEditor("3D Modeler")
    editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    _pad_insert_component(project, editor, edb_path)
    ports = _pad_proxy_names(design, bindings)
    build_region(project, design, editor)
    # A-Phi defaults to normal flux at the outer boundary. Apply the
    # tangential flux used by the conventional Eddy Current benchmark.
    region_faces = [int(face_id) for face_id in editor.GetFaceIDs("Region")]
    if len(set(region_faces)) != 6 or len(region_faces) != 6:
        raise RuntimeError("Expected six exterior faces on the rectangular vacuum Region; found %s" % region_faces)
    design.GetModule("BoundarySetup").AssignFluxTangential(["NAME:PM_OuterFlux", "Faces:=", region_faces])
    # Maxwell's 2024 R2 ECAD example recommends the Classic/Phi mesher.
    # The layout contains real solid copper, not stranded source conductors.
    design.GetModule("MeshSetup").InitialMeshSettings(["NAME:MeshSettings",
        ["NAME:GlobalSurfApproximation", "CurvedSurfaceApproxChoice:=", "UseSlider", "SliderMeshSettings:=", 5],
        ["NAME:GlobalCurvilinear", "Apply:=", False],
        ["NAME:GlobalModelRes", "UseAutoLength:=", True],
        "MeshMethod:=", "AnsoftClassic", "AllowPhiForLayeredGeometry:=", True])
    return ports


def _td_case_messages(desktop, project_name):
    # Empty design means all messages in this single-design project, including
    # project-level mesher errors. An empty project would include other users' solves.
    warning_or_higher = [u"%s" % m for m in (desktop.GetMessages(project_name, "", 1) or ())]
    errors = [u"%s" % m for m in (desktop.GetMessages(project_name, "", 2) or ())]
    errors_seen = set(errors)
    warnings = [m for m in warning_or_higher if m not in errors_seen]
    return warnings, errors


def _td_new_messages(before, after):
    # Reopening a project with a previously used name can expose older messages.
    # Subtract counts so a repeated error with identical text is still detected.
    old = Counter(before)
    new = []
    for message in after:
        if old[message]:
            old[message] -= 1
        else:
            new.append(message)
    return new


def _td_run_step(desktop, project_name, label, step, operation, before, notes):
    failure = None
    try:
        status = operation()
        # ValidateDesign uses 1 for success. GenerateMesh and Analyze use 0.
        # Some automation bindings expose Analyze as void after a blocking solve.
        if step == "ValidateDesign":
            ok = status == 1
        else:
            ok = (isinstance(status, Integral) and not isinstance(status, bool) and status == 0)
            if step == "Analyze" and status is None:
                ok = True
        if not ok:
            failure = u"Maxwell %s returned %s for %s." % (step, status, label)
    except Exception as exc:
        failure = u"Maxwell %s failed for %s: %s" % (step, label, exc)
    try:
        after = _td_case_messages(desktop, project_name)
    except Exception as exc:
        raise RuntimeError(u"%sCould not read Maxwell messages for %s: %s" %
                           ((failure + u"\n") if failure else u"", project_name, exc))
    warnings = _td_new_messages(before[0], after[0])
    errors = _td_new_messages(before[1], after[1])
    notes.extend(warnings)
    ambiguous = [m for m in warnings if "ambiguous net assignment" in m.lower()]
    if failure or errors or ambiguous:
        details = [failure or u"Maxwell %s reported a blocking diagnostic for %s." % (step, label)]
        if ambiguous:
            details.append(u"%d ambiguous net assignment warning(s); full list in the case report." % len(ambiguous))
            details.extend(ambiguous[:3])
        details.extend(errors)
        raise RuntimeError(u"\n".join(details))
    return after


def run_transient_padport_aedt(desktop, directory, layout_spec, names, frequency_hz,
                               primary, secondary, short_peak_A=1., settings=None, precheck_only=False):
    """Solve each drive in an independent project referencing the same physical winding layout."""
    formulation = _td_formulation(desktop.GetVersion())
    edb_path, bindings = build_pad_layout(desktop, directory, layout_spec)
    if [w for w, port in bindings] != list(names):
        raise ValueError("Layout winding order differs from the requested matrix")
    cases_dir = os.path.join(directory, "cases")
    os.mkdir(cases_dir)

    def analyze_case(label, drives, steps_per_cycle, cycles):
        if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", label):
            raise ValueError("Invalid transient case name " + str(label))
        case_dir = os.path.join(cases_dir, label)
        os.mkdir(case_dir)
        # AEDT identifies open projects by name even if saved in different directories.
        open_names = set(str(name).lower() for name in (desktop.GetProjectList() or []))
        stem = label
        suffix = 2
        while stem.lower() in open_names:
            stem = "%s_%d" % (label, suffix)
            suffix += 1
        path = os.path.join(case_dir, stem + ".aedt")
        notes = ["Project: " + path, "Case: " + label, "Solver: " + formulation,
                 "Frequency (Hz): %.12g" % frequency_hz, "Steps per period: %d" % steps_per_cycle,
                 "Simulated periods: %d" % cycles,
                 "Outer boundary: Flux Tangential on the six exterior vacuum Region faces.",
                 "Volume fields are saved at each time step in the final three periods."]
        stage = "creating and saving the case project"
        try:
            project = desktop.NewProject()
            project.InsertDesign("Maxwell 3D", label, formulation, "")
            case = project.SetActiveDesign(label)
            actual = str(case.GetSolutionType())
            if re.sub("[^a-z]", "", actual.lower()) not in ("transientaphi", "transientaphiformulation"):
                raise RuntimeError("Expected Maxwell Transient A-Phi, found " + actual)
            project.SaveAs(path, False)
            # AEDT accepts only an open project name. Snapshot its messages after
            # SaveAs establishes that name and before layout import can emit warnings.
            project_name = project.GetName()
            before = _td_case_messages(desktop, project_name)
            stage = "building case geometry"
            ports = _td_build_geometry(project, case, edb_path, bindings)
            stage = "assigning pad excitations and transient setup"
            _td_set_drives(case, ports, drives, frequency_hz)
            case.GetModule("AnalysisSetup").InsertSetup(formulation, _td_setup_args(frequency_hz, steps_per_cycle, cycles))
            project.Save()
            stage = "validating the model"
            before = _td_run_step(desktop, project_name, label, "ValidateDesign", case.ValidateDesign, before, notes)
            notes.append("Maxwell ValidateDesign passed.")
            stage = "generating the initial mesh"
            before = _td_run_step(desktop, project_name, label, "GenerateMesh",
                                  lambda: case.GenerateMesh(["Setup1"]), before, notes)
            notes.append("Maxwell generated the initial mesh without reporting ambiguous net assignment.")
            if precheck_only:
                project.Save()
                notes.append("Mesh precheck complete. The saved project has no transient time steps.")
                return path
            stage = "solving the transient case"
            desktop.AddMessage(project.GetName(), label, 0, "Solving " + label)
            _td_run_step(desktop, project_name, label, "Analyze", lambda: case.Analyze("Setup1"), before, notes)
            project.Save()
            stage = "reading transient results"
            traces = transient_read_traces(case, "Setup1 : Transient", ports, notes)
            project.Save()
            stage = "closing the saved case"
            desktop.CloseProject(project.GetName())
            return traces
        except Exception:
            notes.extend(["Stopped while " + stage, traceback.format_exc()])
            raise
        finally:
            with io.open(os.path.join(directory, label + "_report_notes.txt"), "w", encoding="utf-8") as out:
                out.write(u"\n".join(notes) + u"\n")

    return td_write_comparison(directory, names, frequency_hz, primary, secondary,
                               analyze_case, short_peak_A=short_peak_A, precheck_only=precheck_only,
                               **(settings or {}))
