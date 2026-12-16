# -*- coding: utf-8 -*-
"""Optional C0 control. Original Case C ports with the lighter C4/C1 settings.
Run with Tools > Run Script in AEDT 2026 R1. No automatic solve.
"""
import os
import runpy


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_case.py")
    runpy.run_path(driver)["run"](oDesktop, "C0")
