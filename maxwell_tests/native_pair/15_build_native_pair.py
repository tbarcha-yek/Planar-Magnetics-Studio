# -*- coding: utf-8 -*-
"""AEDT 2026 R1.4. Extract the entire kit, then use Tools > Run Script.
Build two Maxwell 3D designs in a fresh project. No solve is started.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_pair.py")
    runpy.run_path(driver)["run"](oDesktop, "build")
