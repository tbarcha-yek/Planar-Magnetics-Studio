# -*- coding: utf-8 -*-
"""Studio extreme validation | AEDT 2026 R1 | Extract the complete kit, then Tools > Run Script.
Read the saved active extreme case. Save any Fields Calculator work first. No solve is started.
"""
import os
import runpy

if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campaign.py")
    runpy.run_path(path)["run"](oDesktop, 'read')
