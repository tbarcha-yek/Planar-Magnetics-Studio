# -*- coding: utf-8 -*-
"""Run on either saved PM_FWX_01 A-Phi case with the field stack clear.
Use Tools > Run Script in AEDT 2026 R1 with the other kit files beside this one.
"""
import os
import runpy


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_case.py")
    runpy.run_path(driver)["run"](oDesktop, "export")
