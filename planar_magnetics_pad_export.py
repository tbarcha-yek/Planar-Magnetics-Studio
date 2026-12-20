"""Emit a self-contained native AEDT script for a pad-referenced winding comparison."""
import json
import math
import os
from inspect import getsource
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import indent

import planar_magnetics_toolkit as pm


def _core_commands(core, stack, gap_mm, t_adh_um, pcb_bottom_clearance_mm, mu_r):
    lines = ['oProject.GetDefinitionManager().AddMaterial(["NAME:PM_Pad_Ferrite", '
             '"CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, '
             '["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], '
             '"permittivity:=", "1", "permeability:=", "%.12g", "conductivity:=", "0"])' % mu_r]
    attrs, sweep = pm._maxwell_shape_writers(lines.append)
    pm._write_maxwell_core(lines.append, attrs, sweep, core, gap_mm, t_adh_um,
                           stack.total_thickness_mm(), pcb_bottom_clearance_mm, "PM_Pad_Ferrite")
    pm._write_maxwell_region(lines.append)
    return "def build_core_and_region(oProject, oDesign, oEditor):\n" + indent("\n".join(lines), "    ")


def _region_commands():
    # The transient layout contains the complete magnetic device.
    lines = []
    pm._write_maxwell_region(lines.append)
    return "def build_region(oProject, oDesign, oEditor):\n" + indent("\n".join(lines), "    ")


def _comparison_mu(mat, grade, frequency, freq_dep_material):
    # The reference frequency is fixed for every excitation. Use the same
    # real permeability as the jumper export; exclude ferrite dissipation from Rac.
    if mat is None:
        mat = pm.CORE_MATERIALS["ER23/3.6/13"]["3F36"]
    if (freq_dep_material and grade in pm.MATERIAL_LIBRARY and "loss_pts_100C" in mat
            and "mu" not in mat.get("_json", {})):
        value = pm.mu_e_at(mat, grade, frequency)
    elif mat.get("A_L_model") == "mu_i_chain":
        value = mat["mu_i"]
    else:
        value = mat.get("mu_e", mat.get("mu_i"))
    if value is None or not math.isfinite(value) or value <= 0:
        raise ValueError("Pad-port analysis needs a positive, real ferrite permeability")
    return float(value)


def export_pad_port_script(path, d, plan, stack, *, pcb_margin=1.5, core=None, gap_mm=0.,
                           mat=None, material_grade=None, f_hz=350e3, I_primary_A=1.,
                           t_adh_um=0., pcb_bottom_clearance_mm=None, temp_C=25.,
                           short_pair=None, freq_dep_material=True, match_jumper_barrels=False,
                           transient=False):
    """Write a single Tools > Run Script file. All distances in the layout spec are mm."""
    pm.validate_export_names(plan)
    if material_grade is not None:
        pm._check_aedt_label(material_grade, "material")
    from planar_magnetics_pad_layout import jumper_barrel_contacts, layout_spec

    if not all(math.isfinite(x) for x in (f_hz, I_primary_A, temp_C, pcb_margin, gap_mm, t_adh_um)):
        raise ValueError("Pad-port excitation, temperature and dimensions must be finite")
    if f_hz <= 0 or I_primary_A <= 0 or not -75 <= temp_C <= 250:
        raise ValueError("Supply positive frequency and peak current, and copper temperature from -75 to 250 °C")
    if t_adh_um < 0 or pcb_margin < 0 or (pcb_bottom_clearance_mm is not None
                                          and not math.isfinite(pcb_bottom_clearance_mm)):
        raise ValueError("Invalid PCB margin, bondline or placement")
    plan.validate()
    stack.validate(plan)
    names = [w.name for w in plan.windings]
    primary = plan.of_role("primary")[0].name
    if short_pair is None:
        others = [w.name for w in plan.of_role("secondary")] or [name for name in names if name != primary]
        secondary = next(iter(others), None)
    else:
        if (isinstance(short_pair, str) or len(short_pair) != 2 or short_pair[0] == short_pair[1]
                or any(name not in names for name in short_pair)):
            raise ValueError("Select two distinct design windings for the direct short")
        primary, secondary = short_pair

    core = core or pm.CoreDims()
    pm.validate_center_gap(core, gap_mm)
    mu_r = _comparison_mu(mat, material_grade, f_hz, freq_dep_material)
    geometry = layout_spec(d, plan, stack, pcb_margin, temp_C)
    barrel_geometry = jumper_barrel_contacts(geometry)
    parameters = dict(names=names, frequency_hz=float(f_hz), temp_C=float(temp_C), mu_r=mu_r,
                      copper_sigma_S_m=1000. / pm._rho_cu(temp_C), primary=primary,
                      secondary=secondary, short_peak_A=float(I_primary_A),
                      layout=geometry)
    if transient:
        from planar_magnetics_pad_arcs import align_winding_arcs
        from planar_magnetics_pad_core import core_slabs
        geometry["foils"] = align_winding_arcs(geometry, (d.r_in_win, d.r_out_win))
        geometry["core_mu_r"] = mu_r
        geometry["core_slabs"] = core_slabs(core, stack, gap_mm, t_adh_um, pcb_bottom_clearance_mm)
        model_commands = _region_commands()
        requirements = ("# Transient A-Phi. AEDT Tools > Run Script, 2024 R2 or newer.\n"
                        "# Requires Maxwell 3D and HFSS 3D Layout. Start with an empty session or an open project.\n")
        controls = ("# Set True to validate and generate the first case's initial mesh without taking time steps.\n"
                    "PRECHECK_ONLY = False\n"
                    "# Samples per period, initial and maximum settling periods, relative repeat tolerance,\n"
                    "# and a second solve at half the timestep to check numerical convergence.\n"
                    "TRANSIENT_SETTINGS = dict(steps_per_cycle=64, cycles=8, max_cycles=32, "
                    "repeat_tolerance=0.005, refine=True)\n")
    else:
        model_commands = _core_commands(core, stack, gap_mm, t_adh_um, pcb_bottom_clearance_mm, mu_r)
        requirements = ("# AEDT Tools > Run Script. Requires Maxwell 3D and HFSS 3D Layout, 2025 R2 or newer.\n"
                        "# The AC Magnetic A-Phi layout feature is beta in 2025 R2.\n")
        controls = ""
    project_note = ("# Each case builds its own Maxwell project in the output folder." if transient else
                    "# Each run creates a new project and output folder.")
    # Deterministic, ASCII JSON keeps user names and floats safe in IronPython source.
    header = ('# -*- coding: utf-8 -*-\n'
              '# Planar Magnetics Studio ' + pm.__version__ + ' | jumper-free pad-port comparison\n'
              + requirements + controls + project_note + ' Copper is the only dissipative material.\n'
              '# Set True to compare with the barrel-and-foil copper in the original jumper model.\n'
              'MATCH_JUMPER_BARRELS = ' + str(bool(match_jumper_barrels)) + '\n'
              'LEGACY_BARREL_CONTACTS = ' + repr(dict(sorted(barrel_geometry.items()))) + '\n'
              'import json\nPAD_MODEL = json.loads(' +
              repr(json.dumps(parameters, sort_keys=True, allow_nan=False, separators=(",", ":"))) + ')\n')
    folder = Path(__file__).resolve().parent
    parts = [header, model_commands,
             (folder / "planar_magnetics_pad_layout_aedt.py").read_text(encoding="utf-8")]
    if transient:
        # Both releases import the same EDB and expose its ports as Maxwell properties.
        # Embed only the common functions so the 2024 script can run on its own.
        import planar_magnetics_pad_aedt as ports
        parts.extend(getsource(fn) for fn in (ports._pad_insert_component, ports._pad_proxy_names,
                                               ports._pad_set_choice, ports._pad_read_si))
        files = ("planar_magnetics_transient_data.py", "planar_magnetics_transient_results.py",
                 "planar_magnetics_transient_aedt.py")
    else:
        files = ("planar_magnetics_pad_aedt.py", "planar_magnetics_pad_results.py")
    parts.extend((folder / name).read_text(encoding="utf-8") for name in files)
    parts.append(_native_main(transient))
    script = "\n\n".join(parts)
    compile(script, str(path), "exec")
    target = Path(path)
    # Replace only after the entire generated script is assembled and parsable.
    scratch = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=target.parent,
                                prefix=target.name + ".", delete=False) as out:
            scratch = out.name
            out.write(script)
        os.replace(scratch, target)
    finally:
        if scratch and os.path.exists(scratch):
            os.unlink(scratch)
    return path


def _native_main(transient):
    solver = "run_transient_padport_aedt" if transient else "run_padport_aedt"
    extra_arg = ", settings=TRANSIENT_SETTINGS, precheck_only=PRECHECK_ONLY" if transient else ""
    settings = ('    model["formulation"] = "Transient A-Phi"\n'
                '    model["core_representation"] = "insulating ferrite polygons in the winding layout"\n'
                '    model["precheck_only"] = PRECHECK_ONLY\n'
                '    model["transient_settings"] = dict(TRANSIENT_SETTINGS)\n' if transient else "")
    return (_NATIVE_MAIN.replace("@SOLVER@", solver).replace("@EXTRA_ARG@", extra_arg)
            .replace("@MODEL_SETTINGS@", settings)
            .replace("@COMPLETE@", '("Pad-port mesh precheck complete: " if PRECHECK_ONLY else "Pad-port comparison complete: ")'
                     if transient else '"Pad-port comparison complete: "')
            .replace("@PREFIX@", "PM_TransientPadPort_" if transient else "PM_PadPort_"))


_NATIVE_MAIN = '''
def run_padport_comparison(desktop):
    import io
    import os
    import tempfile
    import traceback
    model = dict(PAD_MODEL)
    layout = dict(model["layout"])
    if MATCH_JUMPER_BARRELS:
        layout.update(LEGACY_BARREL_CONTACTS)
    model["contact_geometry"] = "jumper-model barrels" if MATCH_JUMPER_BARRELS else "PCB annular lands"
    model["top_contact_diameter_mm"] = layout["contact_diameter_mm"]
    model["land_diameter_mm"] = layout["land_diameter_mm"]
@MODEL_SETTINGS@    # Prefer the user's AEDT projects directory even if no project is active.
    try:
        base = desktop.GetProjectDirectory()
    except Exception:
        base = None
    if not base or not os.path.isdir(base):
        base = os.path.expanduser("~")
    directory = tempfile.mkdtemp(prefix="@PREFIX@", dir=base)
    desktop.AddMessage("", "", 0, "Pad-port comparison output: " + directory)
    try:
        with io.open(os.path.join(directory, "run_inputs.json"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % json.dumps(dict((k, v) for k, v in model.items() if k != "layout"),
                                            sort_keys=True, indent=2))
        @SOLVER@(desktop, directory, layout, model["names"], model["frequency_hz"],
                         model["primary"], model["secondary"], model["short_peak_A"]@EXTRA_ARG@)
    except Exception:
        with io.open(os.path.join(directory, "run_error.txt"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % traceback.format_exc())
        desktop.AddMessage("", "", 2, "Pad-port comparison stopped. See run_error.txt in " + directory)
        raise
    desktop.AddMessage("", "", 0, @COMPLETE@ + directory)
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run_padport_comparison(oDesktop)
'''
