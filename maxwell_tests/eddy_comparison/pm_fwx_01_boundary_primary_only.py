# -*- coding: utf-8 -*-
"""Build a fresh PM_FWX_01 boundary case at 1 A primary, 0 A secondary (peak)."""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pm_fwx_01_boundary_single_drive.py")
    runpy.run_path(helper)["build_case"](oDesktop, "pri")
