# -*- coding: utf-8 -*-
"""Run from Tools > Run Script after saving both Setup1 solves.
Finish any Fields Calculator work first. This script clears the stack.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_pair.py")
    runpy.run_path(driver)["run"](oDesktop, "compare")
