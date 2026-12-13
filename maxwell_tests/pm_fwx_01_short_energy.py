# -*- coding: utf-8 -*-
"""Read the saved PM_DirectShort_500k fields in AEDT (IronPython 2.7).

With the *solved copy* active, choose Tools > Run Script. Keep this file in
the same folder as pm_fwx_01_direct_short.py. This script only postprocesses
the original finite-element fields; it does not mesh or solve a design.
"""
from __future__ import print_function

import io
import math
import os
import sys
import tempfile
import uuid

# AEDT can execute scripts with a working directory outside the script folder.
if globals().get("__file__"):
    script_folder = os.path.dirname(os.path.abspath(__file__))
    if script_folder not in sys.path:
        sys.path.insert(0, script_folder)
import pm_fwx_01_direct_short as direct


# The geometry builder cuts the winding and hole volumes out of PCB, and
# unites the closure, access pins, barrels and planar copper into P1 and S1.
BODIES = ("P1", "S1", "PCB", "CORE_BOT", "CORE_TOP")


def _integral(design, volume, expr):
    """Integrate Re(B dot H*)/4. Remove only this run's named expression."""
    fields = design.GetModule("FieldsReporter")
    direct.field_integral(design, "Wmag", volume, expr)
    try:
        value = direct.read_si(design.GetModule("ReportSetup"), "Fields", [], expr)
        return direct.nonnegative_real(value, volume)
    finally:
        fields.DeleteNamedExpr(expr)


def _peak_current(design):
    # A current-driven winding exposes InputCurrent on some AEDT releases.
    report = design.GetModule("ReportSetup")
    ctx = ["Context:=", "Matrix1", "Domain:=", "Sweep"]
    for category in direct.CATEGORIES:
        for expr in ("InputCurrent(pri)", "Current(pri)"):
            try:
                peak = abs(direct.read_si(report, category, ctx, expr))
            except Exception:
                continue
            if peak > 0 and not math.isinf(peak) and not math.isnan(peak):
                return peak


def _height_bands(editor):
    """Partition the complete rectangular solution region at the two PCB faces."""
    if str(editor.GetModelUnits()).lower() != "mm":
        raise ValueError("the bundled model uses mm; height boxes require these model units")
    domain = [float(x) for x in editor.GetObjectBoundingBox("Region")]
    board = [float(x) for x in editor.GetObjectBoundingBox("PCB")]
    if len(domain) != 6 or len(board) != 6 or not all(
            domain[i] < board[i] < board[i + 3] < domain[i + 3] for i in range(3)):
        raise ValueError("PCB and Region limits are unavailable or inconsistent")
    faces = (domain[2], board[2], board[5], domain[5])
    return [(name, (domain[0], domain[1], low, domain[3], domain[4], high))
            for name, low, high in zip(("below_PCB", "PCB_elevations", "above_PCB"),
                                       faces, faces[1:])]


def _height_partition(design, key, total, notes):
    """A second partition by location, with its own whole-energy closure check."""
    rows = []
    try:
        editor = design.SetActiveEditor("3D Modeler")
        bands = _height_bands(editor)
        # Imported only here; the required material partition uses original solids.
        from pm_fwx_01_short_breakdown import sample_box
        for label, bounds in bands:
            with sample_box(editor, key + "box_" + label, bounds) as volume:
                energy = _integral(design, volume, key + "energy_" + label)
            rows.append(("height", label, energy, "measured"))
        delta = (sum(row[2] for row in rows) - total) / total
        notes.append("Height bands span the entire solution region. "
                     "Their sum differs from the independent whole integral by %+.5g %%."
                     % (100 * delta))
        if abs(delta) > 0.01:
            notes.append("Height partition does not close within the 1% diagnostic threshold. "
                         "Use the original solids for quantitative comparison.")
            rows = [(g, n, w, "closure_warning") for g, n, w, _ in rows]
        notes.append("Height and material rows are two overlapping views of the same energy. "
                     "The upper band includes closure conductors and their surroundings, "
                     "as well as any core or window fields above the PCB.")
    except Exception as error:
        notes.append("Optional full-width height partition unavailable: %s" % error)
        rows = [(g, n, w, "partial_height_partition") for g, n, w, _ in rows]
    return rows


def _write_results(directory, rows, total, peak, notes):
    def number(value):
        return "" if value is None else "%.12g" % value

    with io.open(os.path.join(directory, "short_energy.csv"), "w", encoding="utf-8") as out:
        out.write(u"group,region,Wmag_avg_nJ,L_primary_nH,percent_of_all,status\n")
        for group, name, energy, status in rows:
            nj = None if energy is None else 1e9 * energy
            lh = None if nj is None or peak is None else 4 * nj / peak**2
            pct = None if not total or energy is None else 100 * energy / total
            out.write(u"%s,%s,%s,%s,%s,%s\n" %
                      (group, name, number(nj), number(lh), number(pct), status))

    summary = ["%-19s  %12s  %12s" % ("Region", "Energy (nJ)", "L equiv (nH)")]
    for group, name, energy, status in rows:
        nj = None if energy is None else 1e9 * energy
        nh = None if nj is None or peak is None else 4 * nj / peak**2
        summary.append("%-19s  %12s  %12s" %
                       (name, "--" if nj is None else "%.5g" % nj,
                        "--" if nh is None else "%.5g" % nh))
    with io.open(os.path.join(directory, "short_energy_notes.txt"), "w", encoding="utf-8") as out:
        out.write(u"\n".join(summary + [""] + notes) + u"\n")


def write_energy_breakdown(design, directory):
    """Write short_energy.csv and notes under an existing directory."""
    direct.validate_source(design)
    if direct.SETUP not in list(design.GetModule("AnalysisSetup").GetSetups()):
        raise ValueError("Activate the saved short-circuit project with setup " + direct.SETUP)
    solids = set(design.SetActiveEditor("3D Modeler").GetObjectsInGroup("Solids"))
    peak = _peak_current(design)
    notes = ["Setup: " + direct.SOLUTION + " at 500 kHz.",
             "Primary peak current for normalization: " +
             ("%.12g A." % peak if peak is not None else "unavailable; nH left blank."),
             "Whole-domain and individual solid measurements integrate Re(B dot H*)/4.",
             "Each equivalent nH is 4 Wavg / |Iprimary,peak|^2 for this shorted excitation.",
             "Sum only rows in group material. Winding volumes include all connected copper.",
             "The remaining domain is energy outside the five solids. Fields from the "
             "fixture and PCB extend through common space; this is a location breakdown, "
             "not an independent fixture inductance or a de-embedded port measurement."]
    key = "PMenergy_" + uuid.uuid4().hex[:12] + "_"
    energies = {}
    for name in ("AllObjects",) + BODIES:
        try:
            if name != "AllObjects" and name not in solids:
                raise ValueError("solid missing from the active design")
            energies[name] = _integral(design, name, key + name)
        except Exception as error:
            notes.append("%s integral unavailable: %s" % (name, error))
    total = energies.get("AllObjects")
    complete = total is not None and total > 0 and all(name in energies for name in BODIES)
    rows = [("reference", "AllObjects", total, "measured" if total is not None else "unavailable")]
    rows += [("material", name, energies.get(name), "measured" if name in energies else "unavailable")
             for name in BODIES]
    remainder = None
    status = "unavailable"
    if complete:
        remainder = total - sum(energies[name] for name in BODIES)
        status = "by_difference"
        if remainder < 0:
            status = "negative_residual"
            notes.append("Named solids exceed whole energy by %.6g %% of total. Check volume "
                         "overlap and integration precision before interpreting the remainder."
                         % (-100 * remainder / total))
            # Keep subtraction roundoff visible. Reject larger inconsistencies.
            if -remainder > 1e-12 * total:
                complete = False
    rows.append(("material", "remaining_domain", remainder, status))
    if complete:
        rows.extend(_height_partition(design, key, total, notes))
    _write_results(directory, rows, total, peak, notes)
    if not complete:
        raise RuntimeError("Incomplete magnetic-energy partition. See short_energy_notes.txt in " + directory)


def run(desktop):
    project = desktop.GetActiveProject()
    if project is None or project.GetActiveDesign() is None:
        raise ValueError("Activate the solved Maxwell direct-short project first.")
    path = project.GetPath()
    if not path or not os.path.isdir(path):
        raise ValueError("Open the saved direct-short project to postprocess its fields.")
    directory = tempfile.mkdtemp(prefix="PM_short_energy_", dir=path)
    desktop.AddMessage("", "", 0, "Short energy output: " + directory)
    write_energy_breakdown(project.GetActiveDesign(), directory)
    desktop.AddMessage("", "", 0, "Short energy completed: " + directory)
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)
