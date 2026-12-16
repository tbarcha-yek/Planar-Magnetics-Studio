# -*- coding: utf-8 -*-
"""Four wall terminals, P1 at zero net current, R2 face mesh.
Use Tools > Run Script in AEDT 2026 R1 with the other kit files beside this one.
"""
import os
import runpy


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_case.py")
    runpy.run_path(driver)["run"](oDesktop, "B")
