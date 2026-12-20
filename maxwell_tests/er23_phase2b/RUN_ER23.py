# -*- coding: utf-8 -*-
"""Run after 09 and 10 have exited. Starts the base ER23 solves immediately."""
import os
import runpy
import traceback

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine.py")
        runpy.run_path(script)["run"](oDesktop, profile="base", mode="solve")
    except Exception:
        oDesktop.AddMessage("", "", 2, u"ER23 Phase 2B stopped. "+traceback.format_exc())
        raise
