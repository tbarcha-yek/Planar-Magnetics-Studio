# -*- coding: utf-8 -*-
"""Optional A-Phi field sweep. Analyze separately. Use 02 for export.
Extract the entire archive. Run inside AEDT via Tools > Run Script.
"""
import os
import runpy

HALF_WIDTH_MM = 80.0
SWEEP_HZ = (1000000, 2100000, 50000)  # start, end, spacing. All fields are saved.

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    driver = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_run.py")
    runpy.run_path(driver)["run"](oDesktop, "sweep", radius=HALF_WIDTH_MM, sweep=SWEEP_HZ)
