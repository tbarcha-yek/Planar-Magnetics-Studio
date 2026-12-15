"""PM_FWX_01 open-secondary copper loss at 500 kHz and 100 °C.

Run python benchmark_wall_heat.py --mesh both to compare both Studio meshes
with the same saved Maxwell fields. The references below are observations
only. The interrupted adaptive run did not establish mesh convergence.
"""
import argparse

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_rlc import _distributed_forms, solve_rlc
from planar_magnetics_rlc_caps import layer_network


# AEDT 2026.1.4 exports of PM_WALL_FINE_OFF and PM_WALL_FINE_ON, LastAdaptive.
# 02_export_Maxwell.py gives board-only P1 and whole S1. PM_FWX_01_S1_heat.py
# splits S1 at y = 0 and 9.525 mm. The last zone includes every barrel slice.
METRICS = ("P1 board", "S1 back", "S1 front", "S1 tabs + vias", "S1 total", "Board total")
MAXWELL_MW = np.array([
    [12.959137, 5.21546, 6.59634, 2.14717, 13.958972, 26.918110],
    [15.701500, 6.46148, 8.13305, 2.63896, 17.233484, 32.934984],
])


# Heights between the six S1 foils, excluding all plated intersections.
BETWEEN_MW = np.array([.383144, .477109])


def heat_mw(report, capacitance, *, split=False):
    """Partition the RLC solution using the solver's own angular approximation."""
    result = solve_rlc(report, {"P1": np.sqrt(.5), "S1": 0.}, capacitance, sections=4)
    branch = report["branch"]
    secondary = np.array([name == "S1" for name, _ in branch["turns"]])
    zones = branch["sheet_zones_ohm"]
    back, front, tips = (np.asarray(zones[key])[secondary].sum(axis=0)
                         for key in ("opposite", "facing", "tips"))
    regions = branch["regions_ohm"]
    vias = regions["S1"] - (back + front + tips)
    parts = {"P1": regions["P1"], "back": back, "front": front, "tips": tips, "vias": vias}
    if split:
        parts["between"] = branch["between_levels_ohm"]["S1"]
        parts["vias"] = vias - parts["between"]
    # Preserve the phase-dependent off-diagonal terms and the actual slit offsets.
    segments = result["segments_A"]
    offsets = np.zeros(len(segments)) if capacitance is None else capacitance["turn_offsets"]
    _, _, grams = _distributed_forms(dict(branch, regions_ohm=parts), parts, report["f_hz"],
                                     np.asarray(offsets), segments.shape[1])
    i = segments.ravel()
    heat = {key: np.vdot(i, gram @ i).real for key, gram in grams.items()}
    primary, total = (result["windings"][name]["P_W"] for name in ("P1", "S1"))
    at_levels = heat["tips"] + heat["vias"]
    ends = at_levels + heat.get("between", 0.)
    if not np.allclose([heat["P1"], heat["back"] + heat["front"] + ends],
                       [primary, total], rtol=1.e-8, atol=1.e-12):
        raise ArithmeticError("Regional heat does not reproduce the winding losses.")
    values = [primary, heat["back"], heat["front"], ends, total, result["P_W"]]
    if split:
        values.extend([at_levels, heat["between"]])
    return 1e3 * np.array(values)


def predict(mesh="standard", solver="plated"):
    design = load_design(TRANSFORMER)
    report = design.matrix(500, solver, terminal_feed="maxwell_top", mesh=mesh)
    full = layer_network(design.geometry, design.plan, design.stack, design.core,
                         gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)
    return np.array([heat_mw(report, cap, split=solver == "plated")
                     for cap in (None, dict(full, tan_delta=0.))])


def compare(mesh, solver):
    print(f"\nPM_FWX_01 | {solver} | {mesh} | 500 kHz | 100 °C | 1 A peak P1 | S1 open")
    values = predict(mesh, solver)
    metrics, reference = METRICS, MAXWELL_MW
    if solver == "plated":
        metrics += ("  at foil heights", "  between levels")
        reference = np.column_stack([MAXWELL_MW, MAXWELL_MW[:, 3]-BETWEEN_MW, BETWEEN_MW])
        print("Indented rows split S1 tabs + vias. Each is already included in the total.")
    print(f"{'Case':9} {'Region':18} {'Maxwell mW':>12} {'Studio mW':>12} {'Error':>10}")
    for case, ref, model in (("OFF", reference[0], values[0]), ("ON", reference[1], values[1]),
                             ("ON-OFF", reference[1]-reference[0], values[1]-values[0])):
        indices = (0, 1, 2, 3, 6, 7, 4, 5) if solver == "plated" else range(len(metrics))
        for j in indices:
            name, observed, predicted = metrics[j], ref[j], model[j]
            print(f"{case:9} {name:18} {observed:12.6f} {predicted:12.6f} "
                  f"{predicted/observed-1:+10.2%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine", "both"), default="standard")
    parser.add_argument("--solver", choices=("coupled", "plated"), default="plated")
    args = parser.parse_args()
    choice = args.mesh
    print("Provisional Maxwell fields. The run stopped before convergence was established.")
    print("Maxwell uses two P1 leads and a 0 V return. Board heat excludes lead losses.")
    print("Studio uses a floating top feed without leads. ON uses four sections and lossless PCB.")
    print("Maxwell leaves S1 bare. Studio joins the barrels at each end of S1 with an ideal pad.")
    print("The ON split estimates local heat by angular overlap. Regional errors can cancel.")
    for selected in (("standard", "fine") if choice == "both" else (choice,)):
        compare(selected, args.solver)
