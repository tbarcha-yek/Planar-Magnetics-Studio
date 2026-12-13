# -*- coding: utf-8 -*-
"""Run in AEDT on the saved PM_DirectShort_500k solution. IronPython 2.7."""
from __future__ import print_function

import io
import os
import sys
import tempfile


def write_review(desktop, stages):
    project = desktop.GetActiveProject()
    if project is None or project.GetActiveDesign() is None:
        raise ValueError("Open PM_FWX_01_short.aedt and activate the solved Maxwell design.")
    design = project.GetActiveDesign()
    directory = project.GetPath()
    if not directory or not os.path.isdir(directory):
        raise ValueError("Reopen the saved PM_FWX_01_short.aedt project with its results.")
    if "PM_DirectShort_500k" not in list(design.GetModule("AnalysisSetup").GetSetups()):
        raise ValueError("The active design needs the PM_DirectShort_500k setup. Open the direct-short project.")

    output = tempfile.mkdtemp(prefix="PM_Field_Diagnostics_", dir=directory)
    desktop.AddMessage("", "", 0, "Saved-field review output: " + output)
    summary = os.path.join(output, "field_summary.txt")
    failures = []
    with io.open(summary, "w", encoding="utf-8") as report:
        report.write(u"PM_FWX_01 | 500 kHz direct-short field review\n")
        for label, function, notes in stages:
            report.write(u"\n--- {0} ---\n".format(label))
            try:
                function(design, output)
            except Exception as error:
                failures.append(label)
                report.write(u"Incomplete: {0}\n".format(error))
            note_path = os.path.join(output, notes)
            if os.path.isfile(note_path):
                with io.open(note_path, encoding="utf-8-sig") as note:
                    report.write(note.read() + u"\n")
            report.flush()
    if failures:
        desktop.AddMessage("", "", 1, "Field review incomplete for " + ", ".join(failures) +
                           ". See " + summary)
    else:
        desktop.AddMessage("", "", 0, "Field review finished: " + summary)
    return summary


def run(desktop, script_path):
    # AEDT can start a script with a working directory outside its folder.
    directory = os.path.dirname(os.path.abspath(script_path))
    sys.path.insert(0, directory)
    try:
        from pm_fwx_01_short_breakdown import write_copper_breakdown
        from pm_fwx_01_short_energy import write_energy_breakdown
        return write_review(desktop, (
            ("Magnetic energy", write_energy_breakdown, "short_energy_notes.txt"),
            ("Winding copper", write_copper_breakdown, "breakdown_summary.txt")))
    finally:
        sys.path.remove(directory)


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop, __file__)
