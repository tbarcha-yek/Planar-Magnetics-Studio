# -*- coding: utf-8 -*-
"""AEDT Tools > Run Script. Open the solved PM_FWX_01 Maxwell 3D design first.
Reads the existing Setup1 : LastAdaptive 500 kHz solution. The diagnostic expects
1 A peak primary and 0 A secondary. All signs refer to global +Y.
"""
from __future__ import division
import io
import math
import os
import re
import tempfile
import uuid

SOLUTION = "Setup1 : LastAdaptive"
# (winding, turn, layer, lower face z in mm) on the positive-X side of the core.
CUTS = [("P1", 1, 2, 1.773), ("S1", 1, 1, 1.970), ("S1", 1, 5, 1.182),
        ("S1", 1, 9, 0.394), ("S1", 2, 3, 1.576), ("S1", 2, 7, 0.788),
        ("S1", 2, 11, 0.000)]
LENGTH_M = 0.000200  # thickness of the averaging box along global Y
try:
    string_type = basestring
except NameError:
    string_type = str


def notify(desktop, level, text):
    desktop.AddMessage("", "", level, text)


def set_wcs(editor, name):
    editor.SetWCS(["NAME:SetWCS Parameter", "Working Coordinate System:=", name,
                   "RegionDepCSOk:=", False])


def add_probe(editor, name, z):
    # Bounds are wider than the whole copper trace, including its curvature
    # across this 0.20 mm interval. Each box contains just one foil thickness.
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", "4.40mm",
                      "YPosition:=", "-0.10mm", "ZPosition:=", "%.3fmm" % z,
                      "XSize:=", "5.20mm", "YSize:=", "0.20mm", "ZSize:=", "0.070mm"],
                     ["NAME:Attributes", "Name:=", name, "Flags:=", "NonModel#Wireframe",
                      "Color:=", "(80 180 255)", "Transparency:=", 90,
                      "PartCoordinateSystem:=", "Global", "MaterialValue:=", '"vacuum"',
                      "SolveInside:=", False])


def integral_in_amp_metres(result):
    """AEDT returns a real scalar as a string, normally unitless SI, in an array."""
    if not isinstance(result, string_type):
        items = list(result)
        if len(items) != 1:
            raise ValueError("Expected one real field value, got %r." % items)
        result = items[0]
    value = str(result).strip()
    match = re.match(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.*?)$", value)
    if not match:
        raise ValueError("Could not read the real field integral: %r" % value)
    number, units = match.groups()
    units = re.sub(r"[\s*_.()\[\]-]", "", units).lower()
    if not units:
        return float(number)
    amp_units = {"a": 1, "ma": 1e-3, "ua": 1e-6, "na": 1e-9,
                 "ampere": 1, "amp": 1}
    length_units = {"m": 1, "cm": 1e-2, "mm": 1e-3, "um": 1e-6, "meter": 1}
    for amp, current_scale in amp_units.items():
        for length, length_scale in length_units.items():
            if units in (amp + length, length + amp):
                return float(number) * current_scale * length_scale
    raise ValueError("Unexpected units in the field integral: %r" % value)


def get_component(fields, name, part, variations):
    fields.CalcStack("clear")
    fields.EnterQty("J")
    fields.CalcOp(part)
    fields.CalcOp("ScalarY")
    fields.EnterVol(name)
    fields.CalcOp("Integrate")
    fields.ClcEval(SOLUTION, variations)
    value = fields.GetTopEntryValue(SOLUTION, variations)
    return integral_in_amp_metres(value) / LENGTH_M


def measure(desktop, design, editor, variables):
    # Work in the exported Global coordinate system, restoring the user's WCS.
    original_wcs = editor.GetActiveCoordinateSystem()
    fields = design.GetModule("FieldsReporter")
    created = []
    token = uuid.uuid4().hex[:12]
    rows = []
    try:
        if original_wcs != "Global":
            set_wcs(editor, "Global")
        for winding, turn, layer, z in CUTS:
            bodies = editor.GetBodyNamesByPosition(["NAME:Parameters", "XPosition:=", "7mm",
                                                    "YPosition:=", "0mm", "ZPosition:=",
                                                    "%.3fmm" % (z + 0.035)])
            if winding not in list(bodies or []):
                raise ValueError("Expected %s at the center of layer %d. Check the active design and stack." %
                                 (winding, layer))
        for winding, turn, layer, z in CUTS:
            name = "PMS_Jprobe_%s_L%02d" % (token, layer)
            add_probe(editor, name, z)
            created.append(name)
            real = get_component(fields, name, "Real", variables)
            imag = get_component(fields, name, "Imag", variables)
            rows.append((winding, turn, "L%02d" % layer, complex(real, imag)))
    finally:
        try:
            fields.CalcStack("clear")
            if created:
                editor.Delete(["NAME:Selections", "Selections:=", ",".join(created)])
        except Exception as exc:
            notify(desktop, 1, "Temporary field probe cleanup: %s" % exc)
        if original_wcs != "Global":
            set_wcs(editor, original_wcs)
    for turn in (1, 2):
        total = sum(v for w, t, layer, v in rows if w == "S1" and t == turn and layer != "SUM")
        rows.append(("S1", turn, "SUM", total))
    return rows


def write_csv(project, design, rows):
    dirs = [project.GetPath(), os.path.join(os.path.expanduser("~"), "Documents"),
            tempfile.gettempdir()]
    name = re.sub(r"[^A-Za-z0-9_-]", "_", design.GetName())
    prefix = "PM_FWX_01_%s_500kHz_sheet_currents_" % name
    for folder in dirs:
        if folder and os.path.isdir(folder):
            try:
                fd, path = tempfile.mkstemp(prefix=prefix, suffix=".csv", dir=folder)
                break
            except (IOError, OSError):
                continue
    else:
        raise IOError("No writable project, Documents or temporary folder was found.")
    os.close(fd)
    try:
        with io.open(path, "w", encoding="utf-8") as out:
            out.write(u"winding,turn,layer,real_A_peak,imag_A_peak,mag_A_peak,phase_deg_global_plus_Y\n")
            for winding, turn, layer, current in rows:
                phase = ("%.8g" % math.degrees(math.atan2(current.imag, current.real))
                         if abs(current) else "")
                out.write(u"%s,%d,%s,%.10g,%.10g,%.10g,%s\n" %
                          (winding, turn, layer, current.real, current.imag, abs(current), phase))
    except Exception:
        os.remove(path)
        raise
    return path


def run(desktop):
    project = desktop.GetActiveProject()
    design = project.GetActiveDesign() if project else None
    if not design or design.GetDesignType() != "Maxwell 3D":
        raise ValueError("Activate the solved PM_FWX_01 Maxwell 3D design and run this script again.")
    variables = ["Freq:=", "500kHz", "Phase:=", "0deg"]
    for key, expected in (("N_pri", 5), ("N_sec", 2)):
        value = design.GetVariableValue(key)
        if float(value) != expected:
            raise ValueError("This diagnostic uses the PM_FWX_01 5:2 geometry.")
        variables.extend([key + ":=", value])
    rows = measure(desktop, design, design.SetActiveEditor("3D Modeler"), variables)
    path = write_csv(project, design, rows)
    primary, s1, s2 = rows[0][3], rows[-2][3], rows[-1][3]
    summary = ("500 kHz peak results: |I primary| %.5g A; |I secondary turn sums| %.5g A, %.5g A."
               % (abs(primary), abs(s1), abs(s2)))
    notify(desktop, 0, summary)
    if abs(abs(primary) - 1.0) > 0.05 or max(abs(s1), abs(s2)) > 0.05:
        notify(desktop, 1, "Drive/consistency check: expected 1 A peak primary and 0 A net secondary. "
               "Check the active solution and field integration before interpreting these results.")
    notify(desktop, 0, "Sheet-current CSV: " + path)
    return path


# AEDT's native IronPython host supplies oDesktop via ScriptEnv.Initialize.
if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        run(oDesktop)
    except Exception as exc:
        notify(oDesktop, 2, "Sheet-current readout failed: %s" % exc)
        raise
