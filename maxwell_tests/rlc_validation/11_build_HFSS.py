# -*- coding: utf-8 -*-
"""Independent one-port test. Requires HFSS 3D. Validate and solve before 12.
Extract the entire archive. Run inside AEDT via Tools > Run Script.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_run.py")
    runpy.run_path(driver)["run"](oDesktop, "hfss_build")
