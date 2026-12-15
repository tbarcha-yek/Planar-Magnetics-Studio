"""Compare PM_FWX_01 with Maxwell 2026 R1.4 Eddy Current at 500 kHz and 100 °C.

Run python benchmark_boundary_2026.py [--mesh fine] [--solver plated].
Studio and this benchmark share the same observations for comparison only.
"""
import argparse
from dataclasses import dataclass

import numpy as np

from benchmark_boundary import predict
from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_references import (
    F_HZ, NAMES, OMEGA, PCB_2026_MW as PCB_MW, WALL_2026, WALL_2026_MW as BOUNDARY_MW, reconstruct,
)
from planar_magnetics_terminals import build_terminals


# The Studio tab uses Studio signs. This CLI prints Maxwell's native signs.
REVERSE = np.diag([1., -1.])
R_MOHM = REVERSE @ WALL_2026.real @ REVERSE * 1e3
L_UH = REVERSE @ WALL_2026.imag @ REVERSE * (1e6/OMEGA)
CASES = ("P1 only", "S1 only", "Balanced")


@dataclass(frozen=True)
class Row:
    scope: str
    metric: str
    maxwell: float
    studio: float

    @property
    def error_pct(self):
        return 100*(self.studio/self.maxwell - 1)

    @property
    def passed(self):
        return bool(abs(self.error_pct) <= 5 + 1e-12)


def solve(mesh="standard", solver="plated"):
    """Return the board heat and the whole boundary report at the same drive."""
    design = load_design(TRANSFORMER)
    pcb = design.matrix(500, solver, mesh=mesh, terminal_feed="maxwell_top")
    boundary = build_terminals(pcb, design.geometry, design.plan, design.stack, design.core,
                               gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)["boundary"]
    if "unavailable" in boundary:
        raise ValueError(boundary["unavailable"])
    return boundary.get("board", pcb), boundary


def heat_r_mohm(losses):
    """Recover a real symmetric R from three peak-drive totals in Maxwell signs."""
    return REVERSE @ reconstruct(losses[:, 2]) @ REVERSE


def compare(pcb, boundary):
    """Reuse two Studio reports. The same linear matrices apply to all drives."""
    # With a coupled lead solve the PCB currents can change. Older series-only
    # lead extensions leave the original top-fed PCB currents unchanged.
    pcb = boundary.get("board", pcb)
    rows = []
    for scope, report, ref in (("Boundary", boundary, BOUNDARY_MW), ("PCB", pcb, PCB_MW)):
        if tuple(report["names"]) != NAMES or report["f_hz"] != F_HZ or report["temp_C"] != 100.:
            raise ValueError("Expected P1/S1 at 500 kHz and 100 °C")
        r = REVERSE @ np.asarray(report["R_ohm"]) @ REVERSE * 1e3
        heat = predict(report)  # Studio signs, RMS amps and physical region matrices
        heat = np.column_stack((heat, heat.sum(axis=1)))
        if not np.allclose(heat_r_mohm(heat), r, rtol=1e-9, atol=1e-9):
            raise ValueError(f"{scope} winding heat does not sum to matrix power")
        matrices = [("Rac", "mΩ", R_MOHM if scope == "Boundary" else heat_r_mohm(ref), r)]
        if scope == "Boundary":
            inductance = REVERSE @ np.asarray(report["L_field_H"]) @ REVERSE * 1e6
            matrices.append(("L", "µH", L_UH, inductance))
        for label, unit, actual, model in matrices:
            if not np.allclose(model, model.T, rtol=1e-9, atol=1e-12):
                raise ValueError(f"{scope} {label} violates reciprocity")
            for i, j in ((0, 0), (0, 1), (1, 1)):
                rows.append(Row(scope, f"{label}{i+1}{j+1} ({unit})", actual[i, j], model[i, j]))
        for case, actual, model in zip(CASES, ref, heat):
            for name, a, b in zip((*NAMES, "total"), actual, model):
                rows.append(Row(scope, f"{case} {name} (mW)", a, b))
    return rows


def drive_projections(boundary):
    """Project each common matrix along the three peak current ratios.

    Balanced: the reference current is the primary. Single drives use
    their own driven port. These are derived values, never extra scores.
    """
    from planar_magnetics_references import DRIVES
    r = REVERSE @ np.asarray(boundary["R_ohm"]) @ REVERSE * 1e3
    l = REVERSE @ np.asarray(boundary["L_field_H"]) @ REVERSE * 1e6
    for case, v in zip(CASES, DRIVES @ REVERSE):
        for key, model, measured in (("Rac (mΩ)", r, R_MOHM), ("L (µH)", l, L_UH)):
            yield Row("Boundary", f"{case} {key}", v @ measured @ v, v @ model @ v)


def display(rows, boundary=None):
    print("PM_FWX_01  Maxwell 2026 R1.4  Eddy Current  500 kHz  100 °C")
    print("Maxwell peak A (P1, S1)  (1,0)  (0,1)  (1,2.5). Studio reverses S1.")
    print("Reciprocal matrices share entries Rac21 = Rac12 and L21 = L12.")
    print("Boundary includes leads. Direct Rac and L come from the balanced setup only.")
    print("Single-drive exports provide heat only. PCB Rac is reconstructed from the three")
    print("PCB totals. PCB L is unavailable. Errors are 100 × (Studio/Maxwell − 1).")
    print(f"{'Scope':10} {'Metric':21} {'Maxwell':>12} {'Studio':>12} {'Error':>9} {'≤5%':>4}")
    for r in rows:
        print(f"{r.scope:10} {r.metric:21} {r.maxwell:12.6f} {r.studio:12.6f} "
              f"{r.error_pct:+8.3f}% {'yes' if r.passed else 'no':>4}")
    diff = np.max(abs(heat_r_mohm(BOUNDARY_MW)/R_MOHM - 1))
    print(f"Within 5% on {sum(r.passed for r in rows)}/{len(rows)} comparisons.")
    print(f"Maxwell boundary Rac from three separate heat solves differs by up to {diff:.3%} "
          "from the direct matrix.")
    if boundary is not None:
        print("\nDerived boundary projections vᵀMv, excluded from the score.")
        print("v is the peak current ratio, referenced to P1 for balanced drive.")
        for r in drive_projections(boundary):
            print(f"{r.scope:10} {r.metric:21} {r.maxwell:12.6f} {r.studio:12.6f} "
                  f"{r.error_pct:+8.3f}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    parser.add_argument("--solver", choices=("plated", "coupled"), default="plated")
    args = parser.parse_args()
    print(f"Studio  {args.solver}  {args.mesh}")
    pcb, wall = solve(**vars(args))
    display(compare(pcb, wall), wall)
