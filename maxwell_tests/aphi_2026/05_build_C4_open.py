# -*- coding: utf-8 -*-
"""Case C4. Leave P1 unconnected. Keep four S1 contacts per electrode.
Run with Tools > Run Script in AEDT 2026 R1. No automatic solve.
"""
import os
import runpy


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_case.py")
    runpy.run_path(driver)["run"](oDesktop, "C4")
