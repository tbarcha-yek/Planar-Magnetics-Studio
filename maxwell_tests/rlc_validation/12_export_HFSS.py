# -*- coding: utf-8 -*-
"""Run with the open-S1 HFSS design active after solving. No re-solve.
Extract the entire archive. Run inside AEDT via Tools > Run Script.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_run.py")
    runpy.run_path(driver)["run"](oDesktop, "hfss_export")
