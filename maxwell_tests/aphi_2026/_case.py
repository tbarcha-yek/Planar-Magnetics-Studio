# -*- coding: utf-8 -*-
"""Native Maxwell AC Magnetic A-Phi. No Analyze commands in this kit."""
from __future__ import print_function
import io
import math
import os
import re
import runpy
import tempfile
import traceback
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LABELS = {"B": "PM_B_Wall_R2", "C": "PM_C_Pads",
          "C4": "PM_C4_OpenP1", "C1": "PM_C1_OpenP1", "C0": "PM_C0_Grouped",
          "C2": "PM_C2_Caps_OpenP1"}
# C0 repeats the original pin groups using the same light setup as C4 and C1.
SCREEN = ("C4", "C1", "C0", "C2")
FORMULATION = "AC Magnetic APhi"
FREQ = 500000


def load(name):
    # AEDT reuses the interpreter, so avoid importing an older copy from sys.path.
    return runpy.run_path(os.path.join(HERE, name + ".py"))


def aphi(d):
    if not d or d.GetDesignType() != "Maxwell 3D":
        return False
    text = (u"%s" % d.GetSolutionType()).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z]", "", text) in ("acmagneticaphi", "acmagneticaphiformulation",
                                         "eddycurrentaphi", "eddycurrentaphiformulation")


def blank(d):
    ed = d.SetActiveEditor("3D Modeler")
    return (not any(list(ed.GetObjectsInGroup(g) or []) for g in ("Solids", "Sheets", "Lines"))
            and not list(d.GetModule("BoundarySetup").GetExcitations() or [])
            and not list(d.GetModule("AnalysisSetup").GetSetups() or []))


def new_design(desktop, label, log):
    # A known-empty template can bypass release-specific solution type aliases.
    source = None
    try:
        old = desktop.GetActiveProject()
        active = old.GetActiveDesign() if old else None
        if aphi(active) and blank(active):
            source = old, active.GetName().split(";")[-1]
    except Exception as exc:
        log("No usable blank template. " + str(exc))
    if source:
        source[0].CopyDesign(source[1])
    project = desktop.NewProject()
    if source:
        project.Paste()
        names = [s.split(";")[-1] for s in (project.GetTopDesignList() or [])]
        if len(names) != 1:
            raise RuntimeError("Expected exactly one copied blank design in the new project.")
        d = project.SetActiveDesign(names[0])
        if names[0] != label:
            d.RenameDesignInstance(names[0], label)
    else:
        try:
            project.InsertDesign("Maxwell 3D", label, "AC Magnetic", "")
            project.SetActiveDesign(label).SetSolutionType(FORMULATION)
        except Exception as exc:
            raise RuntimeError("Design creation failed. Activate a blank AC Magnetic A-Phi design and retry. "
                               + str(exc))
    d = project.SetActiveDesign(label)
    if not aphi(d) or not blank(d):
        raise RuntimeError("Could not verify an empty Maxwell 3D AC Magnetic A-Phi design. "
                           "Activate a blank A-Phi design and retry.")
    log(u"Native formulation = %s" % d.GetSolutionType())
    d.SetActiveEditor("3D Modeler").SetModelUnits(
        ["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    # 2026.1.4 rejected the documented threshold setter even with the
    # intended values. Preserve the design settings and check in the UI.
    log("CHECK Design Settings > Material Thresholds before solving. Verify perfect conductor "
        ">= 1e30 S/m and insulator < 1 S/m. Script left both settings unchanged.")
    return project, d


def terminals(case, ports):
    """Matrix rows in winding order, then contact order within each winding."""
    if len(ports) != 2 or set(ports) != set(("P1", "S1")) or not all(ports.values()):
        raise ValueError("Expected exactly two winding names.")
    names = [str(ports[k]) for k in ("P1", "S1")]
    if len(set(names)) != 2:
        raise ValueError("Duplicate winding port.")
    if case == "B":
        return names, ["pri_ref", "sec_ref"]
    if case != "C":
        raise ValueError("Unknown fixture.")
    # The proxy tree has two drives. The 2026.1.4 RL tab exposes the EDB
    # component and pin names separately for each of their four terminals.
    # _pp_edb_contacts creates PM_Lands and PM_W0n_IN/OUT_01..04.
    signals, grounds = [], []
    for k, definition in load("_pads")["PORTS"]:
        stem = str(ports[k]) + "_PM_Lands_" + definition
        for i in range(1, 5):
            signals.append(stem + "_IN_%02d" % i)
            grounds.append(stem + "_OUT_%02d_ref" % i)
    return signals, grounds


def assign_matrix(d, signals, grounds):
    # Maxwell Scripting Guide 2026 R1, AssignMatrix, AC Magnetic A-Phi.
    # Use one copy of each physical path. The turns are drawn in the geometry.
    if (len(signals) not in (2, 8) or len(signals) != len(grounds)
            or len(set(signals+grounds)) != 2*len(signals)):
        raise ValueError("Invalid Matrix1 signal or ground list.")
    entries = [["NAME:MatrixEntry", "Source:=", name, "NumberOfTurns:=", "1"]
               for name in signals]
    d.GetModule("MaxwellParameterSetup").AssignMatrix([
        "NAME:Matrix1",
        ["NAME:RLMatrix", ["NAME:MatrixEntry"] + entries,
         ["NAME:MatrixGroup"], "GroundSources:=", ",".join(grounds)],
        ["NAME:GCMatrix", ["NAME:MatrixEntry"], ["NAME:MatrixGroup"], "GroundSources:=", ""]])


def configure(d, signals, grounds, log, screen=False):
    # Eddy currents are automatic in AC A-Phi. Displacement is a domain flag.
    d.GetModule("BoundarySetup").SetEddyEffect(
        ["NAME:Eddy Effect Setting", ["NAME:EddyEffectVector", "Displacement Current:=", False]])
    d.GetModule("AnalysisSetup").InsertSetup(FORMULATION, [
        "NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
        "MaximumPasses:=", 7 if screen else 15, "MinimumPasses:=", 4 if screen else 5,
        "MinimumConvergedPasses:=", 1 if screen else 2,
        "PercentRefinement:=", 20 if screen else 30, "SolveFieldOnly:=", screen,
        "PercentError:=", 1.0 if screen else 0.5,
        "SolveMatrixAtLast:=", not screen, "UseNonLinearIterNum:=", False,
        "NonLinearResidual:=", 0.0001, "Frequency:=", "%dHz" % FREQ,
        "HasSweepSetup:=", False, "SaveAllFields:=", True])
    if screen:
        log("Contact screening only. Setup1 requests fields only, 4-7 passes, 20% refinement, "
            "1% energy target and one converged pass. No RL or GC extraction.")
        return True
    if len(signals) == 8:
        log("Matrix1 RL expects 8 IN signals and 8 OUT_ref grounds. Four contacts per winding.")
        for s, g in zip(signals, grounds):
            log("RL Signal %s   Ground %s" % (s, g))
    else:
        log("Matrix1 RL signals P1,S1 = %s. Grounds = %s." % (signals, grounds))
    try:
        assign_matrix(d, signals, grounds)
    except Exception as exc:
        log("CHECK Matrix1 assignment failed. " + str(exc))
        log("CHECK Create or edit Matrix1 under Parameters BEFORE solving. Use the RL signals "
            "and grounds in run_log.txt. Leave GC unused if allowed. Validate again.")
        return False
    try:
        parameters = list(d.GetChildObject("Parameters").GetChildNames() or [])
    except Exception:
        log("CHECK Matrix1 readback unavailable. Inspect Parameters > Matrix1 > RL before solving.")
        return False
    if "Matrix1" not in parameters:
        log("CHECK Matrix1 absent from Parameters readback. Confirm assignment before solving.")
        return False
    log("Matrix1 found under Parameters. Check Signal and Ground selections in the RL tab.")
    return True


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
    if case == "B":
        known.update(("P1", "S1", "PCB"))
    if ((case == "B" and solids != known) or not known.issubset(solids)
            or (case != "B" and solids.intersection(("P1", "S1", "PCB")))):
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


def case_driver(case):
    return load("_boundary" if case == "B" else "_pads")


def driver_options(case):
    # B and the original C driver both have a working default configuration.
    return {"case": case} if case in ("C4", "C1", "C2") else {}


def report_sources(case, ports):
    """Field-only checks use the actual proxy names, never matrix signal names."""
    if case not in SCREEN:
        return terminals(case, ports)
    keys = ("P1", "S1") if case == "C0" else ("S1",)
    if (set(ports) != set(keys) or not all(ports.values()) or
            len(set(ports.values())) != len(keys)):
        raise ValueError("Unexpected proxy ports for "+case+". Check the layout excitations.")
    return [str(ports[key]) for key in keys], []


def check_screen_limit(design, log):
    """Check the requested cap on a new build when AEDT exposes the property."""
    try:
        setup = design.GetChildObject("Analysis").GetChildObject("Setup1")
        prop = next(p for p in setup.GetPropNames()
                    if re.sub("[^a-z]", "", str(p).lower()) in
                    ("maximumpasses", "maximumnumberofpasses", "maxpasses"))
        limit = float(setup.GetPropValue(prop))
        if not 0 < limit < float("inf"):
            raise ValueError("Invalid pass limit readback.")
    except Exception:
        log("CHECK Maximum pass count not readable. Verify Setup1 has at most 7 passes before Analyze.")
        return
    if limit > 7:
        raise ValueError("Setup1 allows %g passes. Expected at most 7. Stop before Analyze." % limit)
    log("Setup1 maximum pass count read back as %g." % limit)


def build(desktop, case, directory, log):
    label = LABELS[case]
    project, design = new_design(desktop, label, log)
    path = os.path.join(directory, "FWX_" + case + "_" + uuid.uuid4().hex[:8] + ".aedt")
    project.SaveAs(path, False)
    log("New project " + path)
    driver = case_driver(case)
    args = (project, design, directory, log)
    if case != "B":
        args += (desktop,)
    options = driver_options(case)
    data = driver["build"](*args, **options)
    signals, grounds = report_sources(case, data["ports"])
    if case == "B" and grounds != [data["grounds"][k] for k in ("P1", "S1")]:
        raise ValueError("Unexpected wall voltage references.")
    configured = configure(design, signals, grounds, log, screen=case in SCREEN)
    project.Save()
    check(design, case, log)
    if case in SCREEN:
        check_screen_limit(design, log)
    if driver["check_ports"](design, log, **options) != data["ports"]:
        raise ValueError("Excitations changed during setup.")
    if int(design.ValidateDesign()) != 1:
        try:
            for msg in desktop.GetMessages(project.GetName(), label, 2) or []:
                log(u"AEDT: %s" % msg)
        except Exception as exc:
            log("Message readback unavailable. " + str(exc))
        raise RuntimeError("Native validation failed. Inspect Message Manager before any solve.")
    if case in SCREEN:
        primary = "P1 grouped at 0 A" if case == "C0" else "P1 copper with NO port or ground"
        contacts = {"C1": "01 only", "C2": "one broad cap pin"}.get(case, "01-04")
        log("Validated "+label+". No solve started. Verify "+primary+", S1 1 A peak, contacts "+
            contacts+" per end, displacement OFF and PM_OuterFlux. Check Setup1 for 500 kHz, "
            "Solve Fields Only and 7 maximum passes. Skip Matrix1. Resolve checks and generate "
            "mesh before Analyze. Save, then run 03_export_active.py.")
        return
    if not configured:
        log("CHECK "+label+" passed design validation but Matrix1 is unconfirmed. "
            "Do not analyze until Matrix1 and the other checks are resolved.")
        return
    log("Validated "+label+". No solve started. Resolve CHECK messages. Inspect Matrix1 RL, PM_OuterFlux, "
        "displacement OFF, P1 0 A and S1 1 A peak. "+(
            "Right-click Setup1 > Generate Mesh before Analyze. Check the layout for mesh errors or skipped pads."
            if case == "C" else "Verify all four lead caps in Boundary Display before Analyze."))


def export(desktop, directory, log):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    label = design.GetName().split(";")[-1] if design else ""
    matches = [case for case in LABELS if LABELS[case] == label]
    if not matches:
        raise ValueError("Activate a saved design from the PM_FWX_01 A-Phi kit.")
    case = matches[0]
    ed = check(design, case, log)
    ports = case_driver(case)["check_ports"](design, log, **driver_options(case))
    signals, grounds = report_sources(case, ports)
    if case in SCREEN:
        log("%s field-only proxies %s." % (case, signals))
    else:
        log("Expected Matrix1 signal names %s, grounds %s." % (signals, grounds))
    title = "%s / %s" % (project.GetName(), label)
    load("_export")["export"](design, ed, case, signals, title, directory, log)


def run(desktop, action):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    directory = tempfile.mkdtemp(prefix=action+"_", dir=root)
    path = os.path.join(directory, "run_log.txt")

    def log(msg):
        with io.open(path, "a", encoding="utf-8") as f:
            f.write(u"%s\n" % msg)
        if msg.startswith(("CHECK", "Validated", "Results", "Matrix1 RL")):
            desktop.AddMessage("", "", 1 if msg.startswith("CHECK") else 0, msg)

    desktop.AddMessage("", "", 0, "PM_FWX_01 A-Phi folder " + directory)
    try:
        version = str(desktop.GetVersion())
        log("PM_FWX_01 "+action+" | AEDT "+version+" | 500 kHz, 100 C, S1 1 A peak")
        year = re.search(r"(20\d\d)\b", version)
        if year and int(year.group(1)) < 2026:
            raise ValueError("Use AEDT 2026 R1 or later for this kit.")
        if action in LABELS:
            if len(directory) > 130:
                log("CHECK Long path. Prefer a short writable path such as C:\\FWX before solving.")
            build(desktop, action, directory, log)
        elif action == "export":
            export(desktop, directory, log)
        else:
            raise ValueError("Unknown A-Phi action.")
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "Incomplete "+action+". See "+path)
        raise
    return directory
