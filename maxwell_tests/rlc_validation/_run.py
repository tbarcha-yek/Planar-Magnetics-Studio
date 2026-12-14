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


def _path_warning(root):
    # Reserve room for solver-generated subdirectories and scratch files.
    # This estimate is advisory, not a limit on the user's project name.
    sample = os.path.join(root, "pair_abcdefgh", "PM_FWX_01_pair_12345678.aedtresults",
                          "PM_WALL_OFF")
    if len(sample) + 64 > 259:
        return ("CHECK PATH. The estimated results path already uses %d characters. "
                "Some Windows solver files are limited to 259. Extract the ZIP in a short "
                "writable folder such as C:\\PMtest before building." % len(sample))


def _bundle(directory):
    """Bundle only reports. Publish the ZIP only after it closes successfully."""
    path = directory+".zip"
    temp = path+".part"
    try:
        archive = zipfile.ZipFile(temp, "w", zipfile.ZIP_STORED)
        try:
            for filename in sorted(os.listdir(directory)):
                if filename.endswith((".txt", ".csv", ".conv")):
                    archive.write(os.path.join(directory,filename),filename)
        finally:
            archive.close()
        os.rename(temp, path)
    finally:
        if os.path.isfile(temp):
            os.remove(temp)
    return path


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
        if message.startswith(("CHECK", "INCOMPLETE")):
            desktop.AddMessage("", "", 1, message)
        elif action == "preflight" or message.startswith(("READY.", "PATH ", "SOURCE ")):
            desktop.AddMessage("", "", 0, message)
    note("PM_FWX_01 | Studio 7.24.0 | "+action+" | AEDT "+str(desktop.GetVersion()))
    desktop.AddMessage("", "", 0, "Open S1 run folder "+directory)
    export = action in ("export","hfss_export")
    try:
        if not export and action != "hfss_refine":
            warning = _path_warning(root)
            if warning:
                note(warning)
        if action.startswith("hfss_"):
            h = runpy.run_path(os.path.join(HERE, "_hfss.py"))
            if action == "hfss_refine":
                note("Fine sweep center %s Hz." % h["refine"](desktop))
            else:
                h[action[5:]](desktop, directory)
        else:
            m = runpy.run_path(os.path.join(HERE, "_maxwell.py"))
            if action in ("preflight", "pair", "fine", "diagnostic"):
                try:
                    m["_references"]()
                except Exception as exc:
                    note("CHECK reference/studio.csv. Extract the full ZIP to enable Studio "
                         "comparisons. Raw results can still be exported. "+str(exc))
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
    except Exception:
        note(traceback.format_exc())
        desktop.AddMessage("", "", 2, "Incomplete "+action+". See "+logfile)
        raise
    finally:
        if export:
            try:
                path = _bundle(directory)
            except Exception as exc:
                # A packaging issue must not hide an earlier extraction error.
                desktop.AddMessage("", "", 1, "ZIP failed. Keep the reports in "+directory+". "+str(exc))
            else:
                desktop.AddMessage("", "", 0, "Results archive (check logs for warnings) "+path)
    return directory
