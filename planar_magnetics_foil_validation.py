"""Portable Maxwell 3D AC Magnetic kit for an external circuit of solid foils."""
import cmath
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import planar_magnetics_toolkit as pm
from planar_magnetics_eddy_boundary import comparison_region, fixed_region_script
from planar_magnetics_eddy_rings import ring_geometry
from planar_magnetics_foil_circuit import circuit_netlist, circuit_attach_script, schematic_pages
from planar_magnetics_foil_preview import schematic_svg
from planar_magnetics_foil_prediction import predict_foils
from planar_magnetics_foil_readback import readback_script
from planar_magnetics_foil_results import SCHEMA, case_id, compare_measurements, safe_name, turn_checks


def _geometry(template, d, plan, stack, placements, *, core, mat, material_grade,
              temp_C, gap_mm, t_adh_um, pcb_bottom_clearance_mm):
    # Use the same nominal physical assembly and fixed comparison region as
    # the original ring export. No loss fit, matrix, pins or jumper are needed.
    settings = dict(core=core, mat=mat, material_grade=material_grade,
                    temp_C=temp_C, gap_mm=gap_mm, t_adh_um=t_adh_um,
                    pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
    pm.export_maxwell_script(template, d, plan, stack, design_name="FOIL_DESIGN", **settings)
    src = template.read_text(encoding="utf-8")
    sense, _ = pm.maxwell_drive_phases(d, plan, stack)
    lines, solids = ring_geometry(src, d, plan, stack, placements, sense)
    bounds = comparison_region(d, plan, stack, **settings)
    src = fixed_region_script("\n".join(lines), bounds)
    if src.count('"Magnetostatic"') != 1 or src.count('"FOIL_DESIGN"') != 2:
        raise ValueError("Unexpected Maxwell geometry template.")
    src = src.replace('"Magnetostatic"', 'foil_solver')
    # Follow the native 2026 R1 T-Omega script for both design and setup.
    # Earlier AEDT versions use the older "EddyCurrent" token.
    src = src.replace("oProject = oDesktop.NewProject()", '''year = str(oDesktop.GetVersion()).split(".")[0]
foil_solver = "AC Magnetic" if year.isdigit() and int(year) >= 2026 else "EddyCurrent"
oProject = oDesktop.NewProject()''', 1)
    return src, solids


def _build_script(case, geometry, solids):
    # The builder only receives circuit ports and topology. Predicted values
    # are never substituted as excitations or as field measurements.
    src = geometry.replace('"FOIL_DESIGN"', '"%s"' % case["design"])
    startup = '''import os
output_dir = os.path.dirname(os.path.abspath(__file__))
project_path = os.path.join(output_dir, "%s.aedt")
if any(os.path.exists(project_path + s) for s in ("", ".lock", "results")):
    raise IOError("Project or results already exist. Export a fresh kit.")
''' % case["design"]
    parts = [src.replace("import ScriptEnv", startup + "import ScriptEnv", 1)]
    for f in case["foils"]:
        label = "L%02d" % f["layer"]
        group = ["NAME:"+f["port"], "Type:=", "External", "IsSolid:=", True,
                 "Current:=", "0A", "Resistance:=", "0ohm", "Inductance:=", "0nH",
                 "Voltage:=", "0mV", "ParallelBranchesNum:=", "1", "Phase:=", "0deg"]
        terminal = ["NAME:CT_"+label, "Objects:=", ["Section_"+label],
                    "Conductor number:=", "1", "Point out of terminal:=", False]
        parts.extend(["oModule.AssignWindingGroup(%r)" % group,
                      "oModule.AssignCoilTerminal(%r)" % terminal,
                      "oModule.AddWindingTerminals(%r, %r)" % (f["port"], ["CT_"+label])])
    eddy = ["NAME:EddyEffectVector"]
    for name in solids + ["PCB", "CORE_BOT", "CORE_TOP", "Region"]:
        eddy.append(["NAME:Data", "Object Name:=", name, "Eddy Effect:=", name in solids,
                     "Displacement Current:=", False])
    setup = ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
             "MaximumPasses:=", 15, "MinimumPasses:=", 5, "MinimumConvergedPasses:=", 2,
             "PercentRefinement:=", 30, "PercentError:=", 0.5,
             "Frequency:=", "%.16gHz" % case["frequency_hz"], "HasSweepSetup:=", False,
             "SaveAllFields:=", True, "LossAdaptiveCtrl:=", "0"]
    # SetCoreLoss takes the list of ENABLED objects. The second argument
    # controls field feedback and does not deselect those objects.
    parts.extend(["oModule.SetEddyEffect(%r)" % ["NAME:Eddy Effect Setting", eddy],
                  'oModule.SetCoreLoss([], False)',
                  'oDesign.GetModule("AnalysisSetup").InsertSetup(foil_solver, %r)' % setup,
                  "oEditor.FitAll()", circuit_attach_script(case)])
    return "\n".join(parts) + "\n"


def _instructions(case):
    return """Planar Magnetics Studio {version} | External foil circuit
Design {design}    Case {case_id}
{drive} at {peak_A:g} A peak, phase 0 deg. All other winding ports open.
{frequency_hz:g} Hz, copper {temp_C:g} C, fixed relative permeability {mu_r:g}.
Ideal annuli only. No terminal pads, vias, leads, core losses or displacement current.

1. Extract the complete folder to a short writable path. Keep the files together.
   Open foil_schematic.svg for an immediate preview without AEDT.
2. In AEDT use Tools > Run Script on 01_build_foil_circuit.py. This creates a
   new project, draws Foil_Circuit and leaves it open. No analysis is started.
   {pages}
   The build checks Foil_Circuit_from_AEDT.sph against foil_circuit.sph before
   linking the graphical circuit. Inspect foil_build.log if the build stops.
   Check the original unedited circuit for the baseline comparison.
3. To solve later, activate {design} in Project Manager and analyze Setup1
   in Maxwell 3D AC Magnetic T-Omega. Check loss and energy convergence.
4. Leave that solved design active. Use Tools > Run Script on 02_read_foil_results.py.
   Check foil_readback.log for warnings. The script reads saved fields only.
5. In Studio use Design review > Export > Compare foil currents and select
   foil_measurements.csv. Keep case.json beside it. The comparison uses the
   exported prediction, independent of the open Studio design.

studio_prediction.csv contains predictions, never Maxwell measurements.
Each row is a physical layer. Positive current crosses its section in +X.
Each driven turn sums to {peak_A:g} + j0 A peak. Each passive turn sums to 0.
Parallel foils may circulate current even on an open winding. Zero net current
does not imply zero local loss. The import checks each complex turn sum and
the agreement of total integrated heat with SolidLoss to 2 percent before
reporting errors. These are consistency checks, not convergence criteria.
Use a fresh kit for another build. Preserve the previous CSV before re-reading.
""".format(pages="\n   ".join("Page {number}  {winding}  ({peak_A:g} A peak)".format(**page)
                                for page in schematic_pages(case)), **case)


def export_foil_kit(output_dir, d, plan, stack, *, core, frequency_hz, temp_C,
                    drive, peak_A=1., mat=None, material_grade=None, gap_mm=0.,
                    t_adh_um=0., pcb_bottom_clearance_mm=None):
    """Create a new self-contained case under output_dir. Never overwrite a run."""
    pm.validate_export_names(plan)
    if material_grade is not None:
        pm._check_aedt_label(material_grade, "material")
    plan.validate()
    peak_A, frequency_hz, temp_C = map(float, (peak_A, frequency_hz, temp_C))
    if not all(map(math.isfinite, (peak_A, frequency_hz, temp_C))) or min(peak_A, frequency_hz) <= 0:
        raise ValueError("Enter a positive peak current and frequency and a finite temperature.")
    if drive not in {w.name for w in plan.windings}:
        raise ValueError("Choose a driven winding in this stack.")
    if mat is None:
        mat = {"mu_i": 1600, "A_L_model": "mu_i_chain"}
        material_grade = "Linear_1600"
    else:
        mat = dict(mat)
    mu = mat.get("mu_i") if mat.get("A_L_model") == "mu_i_chain" else mat.get("mu_e", mat.get("mu_i"))
    if mu is None or not math.isfinite(mu) or mu < 1:
        raise ValueError("The foil circuit needs a fixed linear relative permeability of at least 1.")
    # The shared Maxwell geometry builder emits an integer permeability.
    # Match it exactly, including when a catalog supplies noninteger mu_e.
    mu = int(mu)
    mat["mu_i" if mat.get("A_L_model") == "mu_i_chain" else "mu_e"] = mu
    grade = re.sub(r"[^A-Za-z0-9_.-]", "_", material_grade or "Linear")
    if any(c in stack.diel_name for c in "\r\n"):
        raise ValueError("Use a single-line dielectric name.")
    settings = dict(core=core, mat=mat, temp_C=temp_C, gap_mm=gap_mm, t_adh_um=t_adh_um,
                    pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
    placements = sorted(pm.assemble_stack3d(d, plan, stack)[0], key=lambda p: p.layer)
    root = Path(output_dir).resolve()
    root.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=root) as work:
        tmp = Path(work)
        geometry, solids = _geometry(tmp/"base.py", d, plan, stack, placements,
                                     material_grade=grade, **settings)
        predicted = predict_foils(d, plan, stack, frequency_hz=frequency_hz, drive=drive,
                                  peak_A=peak_A, **settings)
        foils = []
        for p, row in zip(placements, predicted):
            layer = int(p.layer + 1)
            if (layer, p.winding, p.turn) != (row["layer"], row["winding"], row["turn"]):
                raise ValueError("Studio and Maxwell disagree on physical foil order.")
            foils.append(dict(layer=layer, winding=p.winding, turn=int(p.turn),
                              port="Source_L%02d" % layer, z_mm=float(p.z_mm),
                              real_A_peak=float(row["real_A_peak"]), imag_A_peak=float(row["imag_A_peak"]),
                              loss_mW=float(row["loss_mW"])))
        if not foils or len(solids) != len(foils) or len(predicted) != len(foils):
            raise ValueError("Incomplete physical foil mapping.")
        case = dict(schema=SCHEMA, version=pm.__version__, foils=foils, drive=drive, peak_A=peak_A,
                    frequency_hz=frequency_hz, temp_C=temp_C, material=grade, mu_r=mu,
                    copper_um=float(pm.CU_WEIGHTS_UM[stack.cu_weight]),
                    gap_mm=float(gap_mm), t_adh_um=float(t_adh_um),
                    geometry_sha256=hashlib.sha256(geometry.encode("utf-8")).hexdigest())
        turn_checks(case, {f["layer"]: complex(f["real_A_peak"], f["imag_A_peak"]) for f in foils}, 1e-7)
        net = circuit_netlist(case)
        case["netlist_sha256"] = hashlib.sha256(net.encode("ascii")).hexdigest()
        case["design"] = "Foils_" + case_id(case)[:12]
        case["case_id"] = case_id(case)

        stage = tmp / "kit"
        stage.mkdir()
        for filename, script in (("01_build_foil_circuit.py", _build_script(case, geometry, solids)),
                                 ("02_read_foil_results.py", readback_script(case))):
            compile(script, filename, "exec")
            (stage/filename).write_text(script, encoding="utf-8")
        (stage/"foil_circuit.sph").write_text(net, encoding="ascii")
        (stage/"foil_schematic.svg").write_text(schematic_svg(case, schematic_pages(case)), encoding="utf-8")
        (stage/"case.json").write_text(json.dumps(case, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        (stage/"README.txt").write_text(_instructions(case), encoding="utf-8")
        with (stage/"studio_prediction.csv").open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=[*foils[0], "magnitude_A_peak", "phase_deg"])
            writer.writeheader()
            for foil in foils:
                current = complex(foil["real_A_peak"], foil["imag_A_peak"])
                phase = math.degrees(cmath.phase(current)) if abs(current) > .001 * peak_A else None
                writer.writerow(dict(foil, winding=safe_name(foil["winding"]),
                                     magnitude_A_peak=abs(current), phase_deg=phase))
        dest = root / case["design"]
        i = 1
        while dest.exists() or dest.is_symlink():
            i += 1
            dest = root / (case["design"] + "_%d" % i)
        stage.rename(dest)
    return dict(case, output_dir=str(dest))
