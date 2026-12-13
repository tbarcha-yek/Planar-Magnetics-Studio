# -*- coding: utf-8 -*-
"""Native AEDT runtime for Studio's layout-port AC Magnetic A-Phi export.

This module is embedded in the generated Tools > Run Script file with the
layout builder, core/region builder and results processor. Its syntax also
works in the embedded IronPython 2.7 interpreter.
"""
import os
import re


def _pad_insert_component(project, editor, edb_path):
    """Reference a single-design EDB at its board-global origin, in millimetres."""
    manager = project.GetDefinitionManager().GetManager("Component")
    requested = "PM_LayoutDefinition"
    definition = manager.Add(["NAME:" + requested, "Info:=", [], "CircuitEnv:=", 0,
        "Refbase:=", "U", "NumParts:=", 1, "ModSinceLib:=", True,
        "Terminal:=", [], "CompExtID:=", 9, "ModelEDBFilePath:=", edb_path,
        "EDBCompPassword:=", ""])
    # Some AEDT automation bindings expose this creation call as void.
    defined = list(manager.GetNames())
    if definition not in defined:
        if requested not in defined:
            raise RuntimeError("AEDT did not register the layout component from " + edb_path)
        definition = requested
    editor.InsertNativeComponent(["NAME:InsertNativeComponentData",
        "TargetCS:=", "Global", "SubmodelDefinitionName:=", "PM_PCB",
        ["NAME:ComponentPriorityLists"], "NextUniqueID:=", 0,
        "MoveBackwards:=", False, "DatasetType:=", "ComponentDatasetType",
        ["NAME:DatasetDefinitions"], ["NAME:BasicComponentInfo", "ComponentName:=", "PM_PCB",
        "Company:=", "", "Company URL:=", "", "Model Number:=", "", "Help URL:=", "",
        "Version:=", "1.0", "Notes:=", "", "IconType:=", "Layout Component"],
        ["NAME:GeometryDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:DesignDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:MaterialDefinitionParameters", ["NAME:VariableOrders"]],
        "DefReferenceCSID:=", 1, "MapInstanceParameters:=", "DesignVariable",
        "UniqueDefinitionIdentifier:=", "", "OriginFilePath:=", "", "IsLocal:=", False,
        "ChecksumString:=", "", "ChecksumHistory:=", [], "VersionHistory:=", [],
        ["NAME:NativeComponentDefinitionProvider", "Type:=", "Layout Component",
         "Unit:=", "mm", "EDBDefinition:=", definition, ["NAME:VariableMap"],
         "ReferenceCS:=", "Global", "CSToImport:=", ["Global"]],
        ["NAME:InstanceParameters", "GeometryParameters:=", "", "MaterialParameters:=", "",
         "DesignParameters:=", ""]])


def _pad_proxy_names(design, bindings):
    """Map the imported layout definitions to actual Maxwell excitation names."""
    excitations = design.GetChildObject("Excitations")
    nodes = {}
    for name in excitations.GetChildNames():
        node = excitations.GetChildObject(name)
        props = list(node.GetPropNames())
        if "Definition Port Name" in props:
            original = str(node.GetPropValue("Definition Port Name"))
            if original in nodes:
                raise RuntimeError("Two Maxwell proxy ports reference the same layout port " + original)
            nodes[original] = str(name)
    if set(nodes) != set(port for winding, port in bindings):
        raise RuntimeError("Layout port definitions and imported Maxwell proxy ports differ. "
                           "Expected %s; found %s." % (list(bindings), sorted(nodes)))
    return dict((winding, nodes[port]) for winding, port in bindings)


def _pad_set_choice(node, prop, value):
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        node.SetPropValue(prop, value)
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        raise RuntimeError("Could not set proxy property %s to %s" % (prop, value))


def _pad_read_si(text, unit):
    """Read an AEDT literal from an excitation with explicit or implicit SI unit."""
    match = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-z]*)\s*$",
                     str(text))
    if not match:
        raise ValueError("Unexpected proxy excitation value: %s" % text)
    factor = {"": 1., unit: 1., "m" + unit: .001, "u" + unit: 1.e-6, "k" + unit: 1000.}
    if match.group(2) not in factor:
        raise ValueError("Unexpected proxy excitation unit: %s" % text)
    return float(match.group(1)) * factor[match.group(2)]


def _pad_set_drives(design, ports, drive_modes):
    if set(drive_modes) != set(ports):
        raise ValueError("Each winding needs an explicit current or voltage drive")
    excitations = design.GetChildObject("Excitations")
    for winding, port in ports.items():
        mode, value = drive_modes[winding]
        if mode not in ("Current", "Voltage"):
            raise ValueError("Expected a current or differential-voltage excitation")
        node = excitations.GetChildObject(port)
        _pad_set_choice(node, "Excitation Type", mode)
        # Refresh the dynamic property list after changing from voltage to current.
        node = excitations.GetChildObject(port)
        unit = "A" if mode == "Current" else "V"
        node.SetPropValue(mode, "%.12g%s" % (value, unit))
        reading = _pad_read_si(node.GetPropValue(mode), unit)
        if abs(reading - value) > 1.e-10 * max(1., abs(value)):
            raise RuntimeError("AEDT read back the wrong %s for %s" % (mode, port))
        # Floating 0 V ties the two secondary electrodes together at the
        # device plane. The primary current enters the positive node.
        _pad_set_choice(node, "Negative Terminal", "Floating" if mode == "Voltage" else "Ideal Ground")
        phases = [prop for prop in node.GetPropNames() if str(prop).strip().lower() in
                  ("phase", "current phase", "voltage phase", "phase angle")]
        for prop in phases:
            node.SetPropValue(prop, "0deg")
            phase = _pad_read_si(node.GetPropValue(prop), "deg")
            if abs(phase) > 1.e-9:
                raise RuntimeError("Expected zero excitation phase for " + port)


def _pad_clone(project, template, label):
    before = set(project.GetTopDesignList())
    project.CopyDesign(template)
    project.Paste()
    added = set(project.GetTopDesignList()) - before
    if len(added) != 1:
        raise RuntimeError("Could not identify a unique new Maxwell design after copying the pad-port geometry")
    original = str(added.pop()).split(";")[-1]
    design = project.SetActiveDesign(original)
    design.RenameDesignInstance(original, label)
    return project.SetActiveDesign(label)


def run_padport_aedt(desktop, directory, layout_spec, names, frequency_hz, primary, secondary,
                     short_peak_A=1.0):
    """Build one layout, then solve independent open-port, pair and direct-short drives."""
    version = str(desktop.GetVersion())
    match = re.search(r"(20\d{2})\.(\d+)", version)
    if match and (int(match.group(1)), int(match.group(2))) < (2025, 2):
        raise RuntimeError("Maxwell AC Magnetic A-Phi layout ports require AEDT 2025 R2 or newer. Found " + version)
    edb_path, bindings = build_pad_layout(desktop, directory, layout_spec)
    bindings = list(bindings)
    if [key for key, port in bindings] != list(names):
        raise ValueError("Layout winding order does not match the requested resistance matrix")
    project = desktop.NewProject()
    project_path = os.path.join(directory, "PM_pad_ports.aedt")
    template = "PadPortGeometry"
    formulation = "AC Magnetic APhi"
    try:
        project.InsertDesign("Maxwell 3D", template, formulation, "")
        design = project.SetActiveDesign(template)
        actual = str(design.GetSolutionType()).replace("-", "").replace(" ", "").lower()
        if actual != "acmagneticaphi":
            raise RuntimeError("AEDT selected " + str(design.GetSolutionType()))
    except Exception as exc:
        raise RuntimeError("Cannot create a Maxwell 3D AC Magnetic A-Phi design. In AEDT 2025 R2, "
                           "enable Maxwell AC Magnetic A-Phi Solution in Tools > Options > General Options "
                           "> Desktop Configuration > Beta Options. AEDT: " + str(exc))
    project.SaveAs(project_path, False)
    editor = design.SetActiveEditor("3D Modeler")
    editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    _pad_insert_component(project, editor, edb_path)
    _pad_proxy_names(design, bindings)
    build_core_and_region(project, design, editor)
    analysis = design.GetModule("AnalysisSetup")
    analysis.InsertSetup(formulation, ["NAME:Setup1", "Enabled:=", True,
        ["NAME:MeshLink", "ImportMesh:=", False], "MaximumPasses:=", 20,
        "MinimumPasses:=", 6, "MinimumConvergedPasses:=", 3, "PercentRefinement:=", 30,
        "SolveFieldOnly:=", False, "PercentError:=", 0.25, "SolveMatrixAtLast:=", True,
        "Frequency:=", "%.12gHz" % frequency_hz, "HasSweepSetup:=", False])
    project.Save()

    def analyze_design(label, drive_modes):
        label = re.sub(r"[^A-Za-z0-9_]", "_", label)
        case = _pad_clone(project, template, label)
        ports = _pad_proxy_names(case, bindings)
        _pad_set_drives(case, ports, drive_modes)
        project.Save()
        if int(case.ValidateDesign()) != 1:
            raise RuntimeError("Maxwell validation failed for %s. See AEDT Message Manager and %s"
                               % (label, project_path))
        desktop.AddMessage(project.GetName(), label, 0, "Solving pad-port drive " + label)
        case.Analyze("Setup1")
        project.Save()
        try:
            case.ExportConvergence("Setup1", "", os.path.join(directory, label + ".conv"))
        except Exception as exc:
            desktop.AddMessage(project.GetName(), label, 1,
                               "Convergence report export failed for %s: %s" % (label, exc))
        return case, "Setup1 : LastAdaptive", ports

    try:
        return padport_write_comparison(directory, names, frequency_hz, primary, secondary,
                                        analyze_design, short_peak_A=short_peak_A)
    finally:
        project.Save()
