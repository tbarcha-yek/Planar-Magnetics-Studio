# -*- coding: utf-8 -*-
"""Compare locally saved ER23 Light results. No projects opened or solved."""
import os
import runpy
import traceback

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine.py")
        runpy.run_path(script)["run"](oDesktop, mode="compare")
    except Exception:
        oDesktop.AddMessage("", "", 2, u"ER23 Light COMPARE stopped. "+traceback.format_exc())
        raise
