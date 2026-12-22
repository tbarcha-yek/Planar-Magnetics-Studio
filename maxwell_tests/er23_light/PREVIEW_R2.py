# -*- coding: utf-8 -*-
"""Build and generate the initial mesh only for R2."""
import os
import runpy
import traceback

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine.py")
        runpy.run_path(script)["run"](oDesktop, profile="R2", mode="mesh")
    except Exception:
        oDesktop.AddMessage("", "", 2, u"ER23 Light PREVIEW_R2 stopped. "+traceback.format_exc())
        raise
