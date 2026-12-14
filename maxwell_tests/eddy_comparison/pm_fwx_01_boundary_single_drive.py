# -*- coding: utf-8 -*-
"""Build one single-winding excitation using the bundled Maxwell boundary export."""
import os
import tempfile


def build_case(desktop, driven):
    if driven not in ("pri", "sec"):
        raise ValueError("Expected pri or sec.")
    folder = os.path.dirname(os.path.abspath(__file__))
    builder = os.path.join(folder, "pm_fwx_01_eddy_boundary.py")
    with open(builder, "rb") as source:
        setup, marker, _ = source.read().partition(b"# === MAXWELL-EXCITATION-END ===")
    if not marker or b"oProject = oDesktop.NewProject()" not in setup:
        raise ValueError("Expected the bundled PM_FWX_01 boundary export beside this script.")

    # Run the export's geometry, terminals, analysis and winding tables. Its
    # balanced-drive report, Save and STEP export follow this marker.
    scope = {"oDesktop": desktop, "__file__": builder, "__name__": "pm_boundary_build"}
    eval(compile(setup, builder, "exec"), scope)
    project, design = scope["oProject"], scope["oDesign"]
    windings = design.GetModule("BoundarySetup")
    for name in ("pri", "sec"):
        peak = "1A" if name == driven else "0A"
        windings.EditWindingGroup(name, ["NAME:" + name, "Type:=", "Current", "IsSolid:=", True,
                                  "Current:=", peak, "Resistance:=", "0ohm", "Inductance:=", "0nH",
                                  "Voltage:=", "0mV", "ParallelBranchesNum:=", "1", "Phase:=", "0deg"])

    # A unique project basename also avoids AEDT adding a suffix when a
    # previous instance of the same drive is still open.
    label = "primary" if driven == "pri" else "secondary"
    base = project.GetPath()
    if not base or not os.path.isdir(base):
        base = os.path.expanduser("~")
    directory = tempfile.mkdtemp(prefix="PM_FWX_01_%s_only_" % label, dir=base)
    filename = os.path.join(directory, os.path.basename(directory) + ".aedt")
    project.SaveAs(filename, True)
    desktop.AddMessage("", "", 0, "PM_FWX_01 %s only, 1 A peak. Analyze Setup1, then run "
                       "pm_fwx_01_boundary_winding_loss.py on this design. Project: %s" % (label, filename))
    return filename
