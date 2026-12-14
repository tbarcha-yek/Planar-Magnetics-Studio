# -*- coding: utf-8 -*-
"""Run on the saved boundary design with pm_fwx_01_boundary_secondary_loss.py beside this file."""
import os
import runpy


def run(desktop):
    filename = "pm_fwx_01_boundary_secondary_loss.py"
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
    if not os.path.isfile(helper):
        raise IOError("Place the matching " + filename + " beside this script.")
    # Load this copy each time in a persistent AEDT IronPython session.
    return runpy.run_path(helper)["run"](desktop, both_windings=True)


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
