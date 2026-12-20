"""Screen numerical sensitivity independently of external reference accuracy.

    python benchmark_mesh_sensitivity.py
    python benchmark_mesh_sensitivity.py --case sweep --solver coupled
    python benchmark_mesh_sensitivity.py --case board --strict

The default solves the shipped ER23 device on Standard and Fine. The sweep
adds twelve controls and a bonded flyback. Board runs both Standard solvers
against the saved PM_FWX_01 boundary and PCB results, without invoking AEDT.
"""
import argparse
from dataclasses import replace

import numpy as np

from benchmark_winding_field import ROOT, load_design
import planar_magnetics_toolkit as pm


def board_regressions(rows, solver):
    """Protect individual v7.29.0 passes, even if another metric improves."""
    if solver not in ("coupled", "plated"):
        raise ValueError("Expected coupled or plated")
    heat = ["P1 only total", "S1 only total", "Balanced P1"]
    if solver == "plated":
        heat.extend(["P1 only P1", "P1 only S1", "Balanced S1", "Balanced total"])
    required = {("Boundary", "L" + ij + " (µH)") for ij in ("11", "12", "22")}
    for scope in ("Boundary", "PCB"):
        required.update((scope, "Rac" + ij + " (mΩ)") for ij in ("11", "12", "22"))
        required.update((scope, quantity + " (mW)") for quantity in heat)
    if len({(r.scope, r.metric) for r in rows}) != 27 or len(rows) != 27:
        raise ValueError("Expected 27 distinct board comparisons")
    if not all(np.isfinite(r.error_pct) for r in rows):
        raise ValueError("Expected finite board errors")
    return sorted(required - {(r.scope, r.metric) for r in rows if r.passed})


def check_board():
    import benchmark_boundary_2026 as bench

    clean = True
    for solver in ("coupled", "plated"):
        print(f"PM_FWX_01   {solver}   Standard   500 kHz   100 °C", flush=True)
        rows = bench.compare(*bench.solve(solver=solver))
        lost = board_regressions(rows, solver)
        print(f"Within 5% of saved Maxwell results: {sum(r.passed for r in rows)}/27"
              f"   Previously passing metrics lost: {len(lost)}")
        for scope, metric in lost:
            print("  REVIEW", scope, metric)
        if lost:
            clean = False
    return clean


def worst_change(standard, fine):
    """Return signed fractional change and the drive maximizing its magnitude.

    The Hermitian Rayleigh quotient vᴴ F v / (vᴴ S v) is bounded by the two
    extreme generalized eigenvalues, for complex currents as well as real ones.
    Scale the largest component to +1 for readable current ratios.
    """
    from scipy.linalg import eigh

    s, f = np.asarray(standard), np.asarray(fine)
    if s.ndim != 2 or not len(s) or s.shape[0] != s.shape[1] or s.shape != f.shape:
        raise ValueError("Expected matching nonempty square matrices")
    for m in (s, f):
        if not np.isfinite(m).all() or not np.allclose(m, m.conj().T, rtol=1e-9, atol=1e-15):
            raise ValueError("Expected finite Hermitian matrices")
        if np.linalg.eigvalsh(m)[0] <= 0:
            raise ValueError("Expected positive definite matrices")
    ratios, drives = eigh(f, s)
    i = np.argmax(abs(ratios - 1))
    v = drives[:, i]
    return float(ratios[i] - 1), v / v[np.argmax(abs(v))]


def heat_mw(report, drive):
    """RMS current drive in Studio order, with a regional power balance check."""
    names = report["names"]
    result = pm.matrix_copper_loss(report, dict(zip(names, drive)))
    heat = np.array([result["P_W"]] + [result["windings"][n]["P_W"] for n in names])
    if (not np.isfinite(heat).all() or np.min(heat) < -1e-14 or
            not np.isclose(heat[0], heat[1:].sum(), rtol=1e-9, atol=1e-14)):
        raise ValueError("Invalid regional heat or winding heat does not sum to port power")
    return 1e3 * heat


def compare(standard, fine, limit=.02):
    """Print refinement changes and return whether all screened changes fit."""
    for key in ("_winding_design", "solver", "f_hz", "temp_C", "terminal_feed", "turns", "names"):
        if standard[key] != fine[key]:
            raise ValueError(f"Mismatched {key} in mesh comparison")
    if (standard["mesh"], fine["mesh"]) != ("standard", "fine"):
        raise ValueError("Expected Standard and Fine in that order")
    if tuple(standard["names"]) != ("P1", "S1"):
        raise ValueError("Expected P1, S1")
    if standard.get("model_warning"):
        print(standard["model_warning"])
    worst = 0.
    for label, key, scale in (("R (mΩ)", "R_ohm", 1e3), ("L (µH)", "L_field_H", 1e6)):
        a, b = (np.asarray(m[key])*scale for m in (standard, fine))
        drift, v = worst_change(a, b)
        worst = max(worst, abs(drift))
        print(f"{label}  Standard → Fine    worst change {drift:+.3%} at (P1,S1) {v}")
        for i, j in ((0, 0), (0, 1), (1, 1)):
            print(f"  {i+1}{j+1}   {a[i,j]:12.6f} → {b[i,j]:12.6f}")

    n = standard["turns"]["P1"] / standard["turns"]["S1"]
    print("Heat (mW)   (P1,S1) in A RMS   Standard → Fine   total, P1, S1")
    for label, drive in (("P", (1, 0)), ("S", (0, 1)), ("OPP", (1, -n)),
                         ("AID", (1, n)), ("Q", (1, 1j*n))):
        a, b = (heat_mw(m, drive) for m in (standard, fine))
        # Relative winding changes need a floor if the standard heat vanishes.
        changes = (b-a) / np.maximum(a, 1e-12*a[0])
        worst = max(worst, max(abs(changes)))
        line = "  ".join(f"{x:.5f} → {y:.5f} ({z:+.2%})" for x, y, z in zip(a, b, changes))
        print(f"  {label:3} {str(drive):12} {line}")
    ok = worst <= limit+1e-12
    print(f"{'OK' if ok else 'REVIEW'}   largest change {worst:.3%}   screen {limit:.1%}")
    return ok


def cases(selection):
    """Yield a design and temperature. Only the shipped example uses 25 °C."""
    er = load_design(ROOT / "ER23_5T_2T_example.json")
    if selection in ("shipped", "sweep"):
        yield er, 25.
    if selection == "sweep":
        for gap in (0., .05, .30):
            for bond in (0., 1., 10., 25.):
                yield replace(er, gap_mm=gap, adhesive_um=bond), 100.
    if selection in ("dry", "bonded", "bonded25"):
        bond = {"dry": 0., "bonded": 10., "bonded25": 25.}[selection]
        yield replace(er, gap_mm=0., adhesive_um=bond), 100.
    if selection in ("flyback", "sweep"):
        fly = load_design(ROOT / "examples" / "02_flyback_gapped.json")
        yield replace(fly, adhesive_um=25.), 100.


def run_case(d, temp, solver):
    turns = ":".join(str(w.turns) for w in d.plan.windings)
    print(f"\n{turns}   cut {d.gap_mm:g} mm   bond {d.adhesive_um:g} µm   "
          f"350 kHz   {temp:g} °C   {solver}   ideal ports", flush=True)

    def solve(mesh):
        return pm.ac_resistance_matrix(
            d.geometry, d.plan, d.stack, 350e3, temp, core=d.core, mat=d.material,
            gap_mm=d.gap_mm, t_adh_um=d.adhesive_um, solver=solver, mesh=mesh)

    return compare(solve("standard"), solve("fine"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", default="shipped",
                        choices=("shipped", "dry", "bonded", "bonded25", "flyback", "sweep", "board"))
    parser.add_argument("--solver", choices=("coupled", "plated", "rings", "2d"),
                        help="mesh case solver (default coupled)")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on mesh review or loss of a previous board pass")
    args = parser.parse_args(argv)
    if args.case == "board":
        if args.solver:
            parser.error("board always compares both coupled and plated")
        ok = check_board()
    else:
        print("Numerical sensitivity only. A stable mesh does not establish Maxwell accuracy.")
        ok = True
        for design, temp in cases(args.case):
            if not run_case(design, temp, args.solver or "coupled"):
                ok = False
    return int(args.strict and not ok)


if __name__ == "__main__":
    raise SystemExit(main())
