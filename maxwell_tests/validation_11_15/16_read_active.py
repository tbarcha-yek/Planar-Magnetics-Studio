# -*- coding: utf-8 -*-
"""PM_FWX_01 | AEDT 2026 R1 | Extract the complete kit, then Tools > Run Script.
Read the active saved campaign design. Save calculator work first. No solve is started.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campaign_driver.py")
    runpy.run_path(path)["run"](oDesktop, 'read')
