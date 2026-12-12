"""Print the release benchmark against the supplied Maxwell 3D Eddy Current reports.

Run from any directory: python /path/to/benchmark_winding_field.py
All electromagnetic inputs come from the two bundled designs. Reference values
in this script are observations only and never enter the application solver.
"""
import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import planar_magnetics_studio as ui
import planar_magnetics_toolkit as pm


ROOT = Path(__file__).resolve().parent
INDUCTOR = ROOT / "examples" / "03_inductor_gapped.json"
TRANSFORMER = ROOT / "PM_FWX_01_Q3D_layers_sample" / "PM_FWX_01_settings.json"
FREQUENCIES_KHZ = (400, 500, 600)
# Same Maxwell run, S1 driven at 1 A peak, P1 open. Keep its native dot
# convention here so only the comparison to Studio changes S1 polarity.
# Columns: R11, R12, R22 (mΩ), heat in P1, S1, all solids (mW).
SECONDARY_SWEEP = {
    400: (50.532982, -10.457495, 7.639334, 0.990704, 2.828963, 3.819667),
    500: (53.844392, -11.549736, 8.196151, 1.089602, 3.008474, 4.098075),
    600: (56.589038, -12.459768, 8.665560, 1.171503, 3.161277, 4.332780),
}
SECONDARY_L_UH_500 = np.array([[193.822436, -77.524272], [-77.524272, 31.012525]])


@dataclass
class Design:
    geometry: pm.Derived
    plan: pm.WindingPlan
    stack: pm.Stackup
    core: pm.CoreDims
    material: dict
    gap_mm: float
    adhesive_um: float

    def matrix(self, frequency_khz, solver="2d", **options):
        """Use the geometrically touching faces of the Maxwell export."""
        return pm.ac_resistance_matrix(
            self.geometry, self.plan, self.stack, frequency_khz * 1e3, 100.0,
            core=self.core, mat=self.material, gap_mm=self.gap_mm,
            t_adh_um=self.adhesive_um, mating="ideal", solver=solver, **options)


def load_design(path, six_series=False, gap_mm=None):
    """Use the application's settings migration and unit conversion for the fixtures."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    coil, winding, stack = (doc[name] for name in ("coil", "winding", "stack"))
    if six_series:
        winding["windings"][0].update(turns=6, parallel=1)
        stack["layer_turns"] = list(range(1, 7))
    core = ui.CORE_LIBRARY[coil["core"]]
    material = pm.mat_adapter(ui.CORE_JSON_LIBRARY[coil["core"]],
                              ui.MATERIAL_LIBRARY_JSON[coil["material"]])
    design = pm.derive(core, ui._margins_from_fields(coil["margins"], doc["settings_version"]))
    windings = [pm.Winding(w["name"], "primary" if w["name"].startswith("P") else "secondary",
                           w["turns"], w["parallel"]) for w in winding["windings"]]
    plan = pm.WindingPlan(winding["kind"].lower(), windings,
                          winding["axis_mode"], winding["chirality"])
    cu, spacing, er, tangent = ui._stack_globals(
        stack["cu_weight"], stack["diel_value"], stack["diel_unit"],
        stack["diel_material"], stack["er"], stack["tan_d"])
    pcb = pm.Stackup(stack["layers"], cu, spacing, er, tangent,
                     stack["diel_material"], stack["layer_turns"])
    return Design(design, plan, pcb, core, material,
                  float(coil["gap_mm"]) if gap_mm is None else gap_mm, float(coil["adhesive_um"]))


def header(solver):
    name = "2D" if solver == "2d" else "coupled 1D"
    print(f"| Case | kHz | Quantity | Studio {name} | Maxwell | Error |")
    print("|---|---:|---|---:|---:|---:|")


def row(label, freq, quantity, modeled, observed):
    error = (modeled - observed) / abs(observed)
    print(f"| {label} | {freq} | {quantity} | {modeled:.4f} | {observed:.4f} | {error:+.1%} |")


def inductor_comparison(mesh, solver="2d"):
    print("## Six-layer inductor\n")
    header(solver)
    for label, design, resistance in (
        ("3T × 2P, 0.30 mm gap", load_design(INDUCTOR), (53.670523, 59.059438, 63.741883)),
        ("6T × 1P, 0.30 mm gap", load_design(INDUCTOR, True), (207.709169, 228.858186, 247.262641)),
        ("6T × 1P, no gap", load_design(INDUCTOR, True, 0.0), (47.618990, 50.580247, 53.115054)),
    ):
        for i, freq in enumerate(FREQUENCIES_KHZ):
            report = design.matrix(freq, solver=solver, mesh=mesh)
            row(label, freq, "R11 (mΩ)", 1e3 * report["R_ohm"][0][0], resistance[i])
            if design.gap_mm == 0:
                inductance = (149.295731, 149.294473, 149.293580)
                loss_uw = (238.094949, 252.901235, 265.575272)
                row(label, freq, "L11 (µH)", 1e6 * report["L_field_H"][0][0], inductance[i])
                loss = pm.matrix_copper_loss(report, {"P1": 0.1 / np.sqrt(2)})
                row(label, freq, "Solid loss (µW)", 1e6 * loss["P_W"], loss_uw[i])


def transformer_comparison(mesh, solver="2d"):
    print("\n## PM_FWX_01 transformer\n")
    header(solver)
    design = load_design(TRANSFORMER)
    # The first run used 1 A peak in P and 2.5 A peak in S, opposing ampere-turns.
    pri_mw = (10.683385, 10.894519, 11.080368)
    sec_mw = (12.282989, 12.726336, 13.094070)
    total_mw = (22.966374, 23.620856, 24.174437)
    for i, freq in enumerate(FREQUENCIES_KHZ):
        report = design.matrix(freq, solver=solver, mesh=mesh)
        loss = pm.matrix_copper_loss(report, {"P1": 1 / np.sqrt(2), "S1": -2.5 / np.sqrt(2)})
        for name, reference in (("P1", pri_mw), ("S1", sec_mw)):
            row("Both ports driven", freq, f"{name} loss (mW)",
                1e3 * loss["windings"][name]["P_W"], reference[i])
        row("Both ports driven", freq, "Total solid loss (mW)", 1e3 * loss["P_W"], total_mw[i])
        compare_secondary_run(freq, report)
        if freq != 500:
            continue
        # Reference here is the positive current into Studio's IN terminal. Reversing
        # the secondary changes the sign of the raw Maxwell R12 and L12 only.
        entries = ((0, 0), (0, 1), (1, 1))
        for case, reference_r in (("Both ports driven", (52.964, 11.212, 8.0542)),
                                  ("Primary only", (52.753573, 11.176828, 7.971953))):
            for (j, k), ref in zip(entries, reference_r):
                row(case, freq, f"R{j + 1}{k + 1} (mΩ)", 1e3 * report["R_ohm"][j][k], ref)
        for (j, k), ref in zip(entries, (194.16, 77.657, 31.066)):
            row("Both ports driven", freq, f"L{j + 1}{k + 1} (µH)",
                1e6 * report["L_field_H"][j][k], ref)
        primary_only = pm.matrix_copper_loss(report, {"P1": 1 / np.sqrt(2), "S1": 0})
        for name, ref in (("P1", 13.069273), ("S1", 13.307513)):
            row("Primary only", freq, f"{name} loss (mW)",
                1e3 * primary_only["windings"][name]["P_W"], ref)
        row("Primary only", freq, "Total solid loss (mW)", 1e3 * primary_only["P_W"], 26.376787)


def compare_secondary_run(freq, report):
    r11, r12, r22, p1_mw, s1_mw, total_mw = SECONDARY_SWEEP[freq]
    for i, j, reference in ((0, 0, r11), (0, 1, -r12), (1, 1, r22)):
        row("Secondary only", freq, f"R{i+1}{j+1} (mΩ)",
            1e3 * report["R_ohm"][i][j], reference)
    loss = pm.matrix_copper_loss(report, {"P1": 0, "S1": 1 / np.sqrt(2)})
    for name, reference in (("P1", p1_mw), ("S1", s1_mw)):
        row("Secondary only", freq, f"{name} loss (mW)",
            1e3 * loss["windings"][name]["P_W"], reference)
    row("Secondary only", freq, "Total solid loss (mW)", 1e3 * loss["P_W"], total_mw)
    if freq != 500:
        return
    # Form the reference from R and L of the same solve at the same ports.
    # Its input impedance is invariant under a consistent port reversal.
    omega = 2 * np.pi * freq * 1e3
    z = 1e-3 * np.array([[r11, r12], [r12, r22]]) + 1j * omega * 1e-6 * SECONDARY_L_UH_500
    z_short = z[0, 0] - z[0, 1] * z[1, 0] / z[1, 1]
    studio = pm.shorted_winding_impedance(report, "P1", "S1")
    row("S1 shorted, matrix reduction", freq, "Rin (mΩ)",
        1e3 * studio["R_ohm"], 1e3 * z_short.real)
    row("S1 shorted, matrix reduction", freq, "Lin (nH)",
        1e9 * studio["L_H"], 1e9 * z_short.imag / omega)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    parser.add_argument("--solver", choices=("2d", "layers"), default="2d",
                        help="2D axisymmetric field or fast coupled analytical foils")
    args = parser.parse_args()
    inductor_comparison(args.mesh, args.solver)
    transformer_comparison(args.mesh, args.solver)
