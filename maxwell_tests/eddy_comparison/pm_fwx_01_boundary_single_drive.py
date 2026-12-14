# -*- coding: utf-8 -*-
"""Produce the two standalone AEDT scripts from the bundled balanced boundary export."""
import os
import runpy


def standalone_source(boundary_source, driven):
    """Keep the recorded geometry, setup and winding tables. Set peak currents at assignment."""
    if driven not in ("pri", "sec"):
        raise ValueError("Expected pri or sec.")
    case = "primary" if driven == "pri" else "secondary"
    setup, marker, _ = boundary_source.partition("# === MAXWELL-EXCITATION-END ===")
    if not marker or "oProject = oDesktop.NewProject()" not in setup:
        raise ValueError("Expected the PM_FWX_01 boundary export.")

    for group, original in (("pri", "1A"), ("sec", "1A*(N_pri)/N_sec")):
        assignment = ('oModule.AssignWindingGroup(["NAME:%s", "Type:=", "Current", '
                      '"IsSolid:=", True, "Current:=", ' % group)
        old = assignment + '"%s"' % original
        if setup.count(old) != 1:
            raise ValueError("Expected one exported current source for " + group)
        setup = setup.replace(old, assignment + ('"1A"' if group == driven else '"0A"'))

    setup = setup.replace("# turns as local variables: the secondary currents stay\n"
                          "# parametric, so ampere-turn balance survives a turns edit",
                          "# Keep the original turn-count variables for nominal report variations.")
    setup = setup.replace("# Opposite primary/secondary terminal orientations give cancellation\n"
                          "# for the equal-phase, ampere-turn balanced current-drive vector.",
                          "# Keep the original boundary terminal orientation on both windings.")
    setup = setup.replace("# Run inside AEDT: Tools -> Run Script. Units: mm.",
                          "# %s only, 1 A peak; other winding open. Run directly via Tools > Run Script." % case)
    return setup + '''
# Save this single-drive project under a fresh name even if a previous run is still open.
import os
import tempfile

base = oProject.GetPath()
if not base or not os.path.isdir(base):
    base = os.path.expanduser("~")
directory = tempfile.mkdtemp(prefix="PM_FWX_01_%(case)s_only_", dir=base)
case_path = os.path.join(directory, os.path.basename(directory) + ".aedt")
oProject.SaveAs(case_path, True)
oDesktop.AddMessage("", "", 0, "PM_FWX_01 %(case)s only, 1 A peak. Analyze Setup1, then run "
                    "pm_fwx_01_boundary_winding_loss.py on this design. Project: " + case_path)
''' % {"case": case}


def build_case(desktop, driven):
    """Compatibility entry for callers of the old helper. The shipped cases run directly in AEDT."""
    if driven not in ("pri", "sec"):
        raise ValueError("Expected pri or sec.")
    label = "primary" if driven == "pri" else "secondary"
    folder = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(folder, "pm_fwx_01_boundary_%s_only.py" % label)
    return runpy.run_path(path, init_globals={"oDesktop": desktop})["case_path"]
