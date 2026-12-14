# -*- coding: utf-8 -*-
"""In 2024 R2 select an empty Maxwell 3D Eddy Current A-Phi design first.
Extract the entire archive. Run inside AEDT via Tools > Run Script.
"""
import os
import runpy

HALF_WIDTH_MM = 80.0

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_run.py")
    runpy.run_path(driver)["run"](oDesktop, "pair", radius=HALF_WIDTH_MM)
