# -*- coding: utf-8 -*-
"""Repeat extraction only from an original completed ER23 Light job."""
import os
import runpy
import traceback

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine.py")
        runpy.run_path(script)["run"](oDesktop, mode="read")
    except Exception:
        oDesktop.AddMessage("", "", 2, u"ER23 Light READ_ACTIVE stopped. "+traceback.format_exc())
        raise
