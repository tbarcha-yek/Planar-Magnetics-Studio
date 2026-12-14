# -*- coding: utf-8 -*-
"""Load the adjacent helper files afresh on every AEDT Run Script invocation."""
from __future__ import print_function
import io
import os
import runpy
import tempfile
import traceback
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def run(desktop, action, **kwargs):
    desktop.RestoreWindow()
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    directory = tempfile.mkdtemp(prefix=action+"_", dir=root)
    logfile = os.path.join(directory, "run_log.txt")
    def note(message):
        with io.open(logfile, "a", encoding="utf-8") as f:
            f.write(u"%s\n" % message)
        if action == "preflight":
            desktop.AddMessage("", "", 0, message)
        elif message.startswith(("CHECK", "INCOMPLETE")):
            desktop.AddMessage("", "", 1, message)
    note("PM_FWX_01 | Studio 7.24.0 | "+action+" | AEDT "+str(desktop.GetVersion()))
    desktop.AddMessage("", "", 0, "Open S1 run folder "+directory)
    export = action in ("export","hfss_export")
    try:
        if action.startswith("hfss_"):
            h = runpy.run_path(os.path.join(HERE, "_hfss.py"))
            if action == "hfss_refine":
                note("Fine sweep center %s Hz." % h["refine"](desktop))
            else:
                h[action[5:]](desktop, directory)
        else:
            m = runpy.run_path(os.path.join(HERE, "_maxwell.py"))
            if action == "preflight":
                if m["template"](desktop, note):
                    note("READY. Leave this empty A-Phi design active and run 01_build_Maxwell_pair.py.")
                else:
                    note("No blank A-Phi template selected. In an empty Maxwell 3D design open Solution Type "
                         "and select Eddy Current or AC Magnetic with A-Phi. Run this check again.")
            elif export:
                m["export"](desktop, directory, note)
            else:
                m["build"](desktop, directory, action, note, **kwargs)
                desktop.AddMessage("", "", 0, "Built only. Check displacement flags, Analyze All, "
                                   "save and run 02_export_Maxwell.py. "+directory)
    except Exception:
        note(traceback.format_exc())
        desktop.AddMessage("", "", 2, "Incomplete "+action+". See "+logfile)
        raise
    finally:
        if export:
            # Bundle only the new numerical reports. Never copy the user's model.
            path = directory+".zip"
            archive = zipfile.ZipFile(path,"w",zipfile.ZIP_STORED)
            try:
                for filename in sorted(os.listdir(directory)):
                    if filename.endswith((".txt",".csv",".conv")):
                        archive.write(os.path.join(directory,filename),filename)
            finally:
                archive.close()
            desktop.AddMessage("", "", 0, "Results archive (check logs for warnings) "+path)
    return directory
