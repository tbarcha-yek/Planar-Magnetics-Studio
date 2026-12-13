"""Print the release benchmark against the supplied Maxwell 3D Eddy Current reports.

Run from any directory: python /path/to/benchmark_winding_field.py
All electromagnetic inputs come from the two bundled designs. Reference values
in this script are observations only and never enter the application solver.
"""
import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import planar_magnetics_fixture as fixture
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
    name = {"2d": "2D", "layers": "coupled 1D", "horseshoe": "horseshoe sheet"}[solver]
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
        report = design.matrix(freq, solver=solver, mesh=mesh, include_top_feed=(freq == 500))
        loss = pm.matrix_copper_loss(report, {"P1": 1 / np.sqrt(2), "S1": -2.5 / np.sqrt(2)})
        for name, reference in (("P1", pri_mw), ("S1", sec_mw)):
            row("Both ports driven", freq, f"{name} loss (mW)",
                1e3 * loss["windings"][name]["P_W"], reference[i])
        row("Both ports driven", freq, "Total solid loss (mW)", 1e3 * loss["P_W"], total_mw[i])
        compare_secondary_run(design, freq, report)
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


def fixture_shorts(design, matrix):
    top = matrix["maxwell_top_board"]
    meta = pm.assemble_stack3d(design.geometry, design.plan, design.stack)[2]
    closures = fixture.closure_resistances(design.geometry, design.plan, meta, matrix["f_hz"], 100.0)
    top_board = pm.shorted_winding_impedance(top, "P1", "S1")
    combined = fixture.shorted_copper_comparison(top, "P1", "S1", closures)["short"]
    return top_board, combined, closures


def compare_secondary_run(design, freq, report):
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
    top_board, combined, _ = fixture_shorts(design, report)
    row("S1 shorted, top-fed PCB", freq, "Rin (mΩ)", 1e3 * top_board["R_ohm"], 1e3 * z_short.real)
    row("S1 shorted, top-fed PCB and fixture series R", freq, "Rin (mΩ)",
        1e3 * combined["R_ohm"], 1e3 * z_short.real)
    row("S1 shorted, top-fed PCB and fixture series R", freq, "Lin (nH, PCB fields only)",
        1e9 * combined["L_H"], 1e9 * z_short.imag / omega)


def read_direct_short_csv(path):
    """Read the native AEDT runner's quantity,value output in SI or labeled units."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        if next(reader, None) != ["quantity", "value"]:
            raise ValueError("Expected the quantity,value header from short_circuit.csv")
        data = {}
        for record in reader:
            if not record:
                continue
            if len(record) != 2:
                raise ValueError(f"Expected two CSV columns on line {reader.line_num}")
            key, number = (v.strip() for v in record)
            if not key or key in data:
                raise ValueError(f"Missing or duplicate quantity on line {reader.line_num}")
            try:
                value = float(number)
            except ValueError as exc:
                raise ValueError(f"Invalid numeric value for {key}") from exc
            if not math.isfinite(value):
                raise ValueError(f"Expected a finite value for {key}")
            data[key] = value
    for key in ("frequency_Hz", "primary_peak_A", "P1_W", "S1_W"):
        if key not in data:
            raise ValueError(f"Missing required quantity {key}")
    if data["primary_peak_A"] <= 0 or data["frequency_Hz"] <= 0:
        raise ValueError("Supply a positive peak primary current and frequency")
    if any(data.get(key, 0.0) < 0 for key in ("P1_W", "S1_W", "Wmag_avg_J")):
        raise ValueError("Winding heat and magnetic energy must be nonnegative")
    if "copper_sigma_S_per_m" in data:
        sigma = 1e3 / pm._rho_cu(100.0)  # _rho_cu returns Ω mm
        if not math.isclose(data["copper_sigma_S_per_m"], sigma, rel_tol=.005):
            raise ValueError("The reported copper conductivity differs from the 100 °C benchmark")
    i2 = data["primary_peak_A"] ** 2
    def check_derived(key, computed):
        if key in data and not math.isclose(data[key], computed, rel_tol=.005, abs_tol=1e-9):
            raise ValueError(f"{key} is inconsistent with the integrated fields or peak current")
        data[key] = computed
    check_derived("Rsc_copper_mOhm", 2000 * (data["P1_W"] + data["S1_W"]) / i2)
    if "Wmag_avg_J" in data:
        check_derived("Lsc_energy_nH", 4e9 * data["Wmag_avg_J"] / i2)
    for prefix in ("Ipri", "Isec"):
        real = f"{prefix}_peak_real_A" in data
        imag = f"{prefix}_peak_imag_A" in data
        if real != imag:
            raise ValueError(f"Supply both the real and imaginary peak components of {prefix}")
    return data


def direct_drive_currents(data):
    """Convert the benchmark's native complex peak currents to Studio RMS polarity."""
    peak = data["primary_peak_A"]
    pri = complex(data.get("Ipri_peak_real_A", peak), data.get("Ipri_peak_imag_A", 0))
    if not math.isclose(abs(pri), peak, rel_tol=.005):
        raise ValueError("Reported primary phasor magnitude differs from primary_peak_A")
    if "Isec_peak_real_A" not in data:
        return None
    sec = complex(data["Isec_peak_real_A"], data["Isec_peak_imag_A"])
    return {"P1": pri / math.sqrt(2), "S1": -sec / math.sqrt(2)}


def direct_short_comparison(path, mesh, solver):
    """Compare a local field result with the bundled PM_FWX_01 model and fixture."""
    data = read_direct_short_csv(path)
    measured_currents = direct_drive_currents(data)
    freq = data["frequency_Hz"]
    design = load_design(TRANSFORMER)
    matrix = design.matrix(freq / 1000, mesh=mesh, solver=solver, include_top_feed=True)
    top = matrix["maxwell_top_board"]
    pcb = pm.shorted_winding_impedance(matrix, "P1", "S1")
    top_board, combined, closures = fixture_shorts(design, matrix)
    print(f"## PM_FWX_01 direct short at {freq / 1000:g} kHz and 100 °C\n")
    print(f"Primary {data['primary_peak_A']:g} A peak, secondary shorted. "
          "Resistance is primary-referred. The fixture estimate includes series copper loss.\n")
    print("| Quantity | Studio | Maxwell | Maxwell − Studio |")
    print("|---|---:|---:|---:|")
    def compare(label, predicted, measured):
        print(f"| {label} | {predicted:.5g} | {measured:.5g} | {measured - predicted:+.5g} |")
    compare("Intrinsic winding short R vs. complete winding bodies (mΩ)", pcb["R_ohm"] * 1e3,
            data["Rsc_copper_mOhm"])
    compare("Top-fed PCB short R vs. complete winding bodies (mΩ)", top_board["R_ohm"] * 1e3,
            data["Rsc_copper_mOhm"])
    compare("Top-fed PCB with fixture series R vs. complete winding bodies (mΩ)", combined["R_ohm"] * 1e3,
            data["Rsc_copper_mOhm"])
    for key, kind in (("Lsc_energy_nH", "field energy"), ("Lsc_terminal_nH", "terminal voltage")):
        if key in data:
            compare(f"Top-fed PCB with fixture series R vs. complete fixture {kind} L (nH)",
                    combined["L_H"] * 1e9, data[key])
    if measured_currents is not None:
        compare("Magnitude of secondary / primary current with fixture series R",
                abs(combined["current_ratio"]), abs(measured_currents["S1"] / measured_currents["P1"]))
    print("\nThe inductance comparison uses PCB winding fields. The full fixture's magnetic "
          "energy and coupling remain outside this estimate.\n")
    if not ({"Lsc_energy_nH", "Lsc_terminal_nH"} & data.keys()):
        print("The CSV supplies no Maxwell inductance or magnetic energy for comparison.\n")
    if measured_currents is not None:
        currents = measured_currents
        print("Winding heat at the measured complex currents. Maxwell's secondary direction "
              "is reversed on conversion to Studio.\n")
    else:
        scale = data["primary_peak_A"] / math.sqrt(2)
        currents = {name: scale * phasor for name, phasor in combined["currents"].items()}
        print("The CSV omits the secondary phasor. The heat prediction uses the short-circuit "
              "currents calculated with fixture series resistance.\n")
    loss = fixture.copper_loss_comparison(top, currents, closures)
    print("| Winding | PCB (mW) | Arc (mW) | Pins (mW) | Combined (mW) | Maxwell (mW) | Maxwell − combined (mW) |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    rows = []
    for name, winding in loss["windings"].items():
        values = [winding[k] * 1e3 for k in ("P_pcb_W", "P_arc_W", "P_pins_W", "P_total_W")]
        measured = data[f"{name}_W"] * 1e3
        rows.append([*values, measured, measured - values[3]])
        print("| " + name + " | " + " | ".join(f"{x:.5f}" for x in rows[-1]) + " |")
    print("| Total | " + " | ".join(f"{x:.5f}" for x in np.sum(rows, axis=0)) + " |")
    profile = pm.stackup_field_profile(top, currents)
    print("\n| Modeled PCB copper | Foils (mW) | Series links (mW) | Top terminal feeds (mW) |")
    print("|---|---:|---:|---:|")
    for name, winding in loss["windings"].items():
        links = profile["series_link_loss_W"][name]
        feeds = profile["terminal_feed_loss_W"][name]
        foils = winding["P_pcb_W"] - links - feeds
        print(f"| {name} | {1e3 * foils:.5f} | {1e3 * links:.5f} | {1e3 * feeds:.5f} |")
    if solver == "horseshoe":
        print("\nFinite-sheet heat at the currents used above. The three regions sum to foil heat. "
              "Axial barrel heat is reported separately. The mirror columns sample overlapping copper.\n")
        print("| Layer | Winding | Opposite (mW) | Facing (mW) | Tips (mW) | Mirror − (µW) | Mirror + (µW) |")
        print("|---|---|---:|---:|---:|---:|---:|")
        for foil in profile["foils"]:
            heat = foil["zone_loss_W"]
            layer = foil["layer"]
            name = design.stack.layer_windings[layer - 1]
            print(f"| L{layer:02d} | {name} | {1e3*heat['opposite']:.5f} | {1e3*heat['facing']:.5f} "
                  f"| {1e3*heat['tips']:.5f} | {1e6*heat['mirror_minus']:.4f} | {1e6*heat['mirror_plus']:.4f} |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    parser.add_argument("--solver", choices=("2d", "layers", "horseshoe"), default="2d",
                        help="Axisymmetric field, coupled analytical foils, or finite horseshoe sheets")
    parser.add_argument("--direct-short-csv", type=Path, metavar="PATH",
                        help="Compare only the PM_FWX_01 short_circuit.csv from the native AEDT test")
    args = parser.parse_args()
    if args.direct_short_csv:
        try:
            direct_short_comparison(args.direct_short_csv, args.mesh, args.solver)
        except (OSError, csv.Error, ValueError) as error:
            parser.error(str(error))
    else:
        inductor_comparison(args.mesh, args.solver)
        transformer_comparison(args.mesh, args.solver)
