"""Repeat the ER23 split-return study with an installed serial ElmerSolver.

For both cases use python benchmark_elmer3d.py --levels C D --output results.
For a smaller single-mesh check use --case X01 --levels A. The independent
Phase 2B Elmer measurements are consulted only after a mesh D solve.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from benchmark_elmer import DRIVES, FIXTURES
from benchmark_winding_field import load_design
from planar_magnetics_elmer import changes
from planar_magnetics_elmer_design import from_design


def fixture(case):
    """Return a centered 500 kHz, 100 °C ring problem and its nominal ER core."""
    design = load_design(FIXTURES / f"{case}.json")
    model = from_design(design.geometry, design.plan, design.stack, design.core, design.material,
                        500000., 100., design.gap_mm, design.adhesive_um)
    return model, design.core


def verify(case, study):
    """Check mesh D against independent direct P, S and opposing harmonic solves."""
    data = json.loads((FIXTURES / "phase2b_expected.json").read_text(encoding="utf-8"))[case]
    if tuple(f"L{i:02d}" for i in data["layers"]) != study.model.labels:
        raise ValueError(f"{case} physical foil order differs from Phase 2B.")
    result = study.final
    np.testing.assert_allclose(result.impedance.real*1e3, data["R_mohm"], rtol=.001)
    l_uh = result.impedance.imag*1e6/(2*np.pi*study.model.frequency_hz)
    np.testing.assert_allclose(l_uh, data["L_uH"], rtol=.001)
    # The opposing combination can be much smaller than any matrix entry.
    u = np.asarray(DRIVES["OPP"])
    np.testing.assert_allclose(u @ l_uh @ u, u @ data["L_uH"] @ u, rtol=.001)
    for key in ("P", "S", "OPP"):
        current = [complex(*pair) for pair in data[key]["current_A_peak"]]
        np.testing.assert_allclose(result.currents @ DRIVES[key], current, rtol=.001, atol=1e-6)
        np.testing.assert_allclose(result.heat_mw(DRIVES[key]), data[key]["foil_mW"], rtol=.001)


def _summary(case, study):
    drive = np.asarray(DRIVES["OPP"])
    scale = 1e9/(2*np.pi*study.model.frequency_hz)
    power = study.final.heat_mw(drive)
    opposed = scale*(drive @ study.final.impedance.imag @ drive)
    print(f"{case} Elmer 3D opposing loss {power.sum():.6f} mW    L(OPP) {opposed:.4f} nH")
    for name, solution in study.references.items():
        heat = solution.heat_mw(drive)
        delta = 100 * (heat / power - 1.)
        worst = int(np.argmax(abs(delta)))
        compare = scale*(drive @ solution.impedance.imag @ drive)
        print(f"{case} {name} {heat.sum():.6f} mW ({100*(heat.sum()/power.sum()-1):+.3f}%)"
              f"    L(OPP) {compare:.4f} nH ({100*(compare/opposed-1):+.3f}%)"
              f"    largest foil difference {study.model.labels[worst]} {delta[worst]:+.3f}%")
    if study.adaptive:
        from planar_magnetics_elmer3d import mesh_rows
        result = mesh_rows(study, drive)[-1]
        print(f"{case} radial refinement    {study.stop_reason}    {result[-1]}")
    elif len(study.levels) > 1:
        diffs = changes(study.levels[-2].solution, study.final, drive)
        status = "Within target" if max(diffs.values()) < study.tolerance_pct else "Review"
        print(f"{case} final mesh change    {status}    "
              + "    ".join(f"{k} {v:.4f}%" for k, v in diffs.items()))
    else:
        print(f"{case} single mesh, convergence untested")


def main():
    from planar_magnetics_elmer3d import Adaptive, PRESETS, export, solve

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("X01", "X02"), help="Default runs both designs")
    parser.add_argument("--solver", default="", help="Serial ElmerSolver executable")
    parser.add_argument("--levels", nargs="+", default=None, type=str.upper,
                        choices=tuple(PRESETS), help="Successive mesh presets, default C D")
    parser.add_argument("--adaptive", action="store_true", help="Refine one seed radially (default A)")
    parser.add_argument("--max-passes", type=int, default=4, help="Total adaptive passes including seed")
    parser.add_argument("--max-cells", type=int, default=100000, help="Adaptive cell ceiling")
    parser.add_argument("--growth-pct", type=float, default=10., help="Maximum cell growth per pass")
    parser.add_argument("--target-pct", type=float, default=1., help="Successive mesh change target")
    parser.add_argument("--no-studio", action="store_true", help="Skip the Studio reference solve")
    parser.add_argument("--output", type=Path, help="New directory for CSV tables")
    parser.add_argument("--raw", action="store_true", help="Also retain solver files in --output")
    args = parser.parse_args()
    args.levels = args.levels or (["A"] if args.adaptive else ["C", "D"])
    adaptive = None
    if args.adaptive:
        if len(args.levels) != 1:
            parser.error("Select one seed for adaptive radial refinement.")
        adaptive = Adaptive(args.max_passes, args.max_cells, args.growth_pct)
        try:
            adaptive.validate()
        except ValueError as exc:
            parser.error(str(exc))
    if not 0 < args.target_pct <= 100:
        parser.error("Use a positive mesh change target up to 100%.")
    if args.levels != sorted(set(args.levels)):
        parser.error("Choose meshes in increasing order, with no repeats.")
    if args.raw and not args.output:
        parser.error("Choose an --output directory with --raw.")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    meshes = tuple(PRESETS[k] for k in args.levels)
    for case in [args.case] if args.case else ["X01", "X02"]:
        raw = args.output / case if args.raw else None
        if raw:
            raw.mkdir()
        print(f"{case} ER23    500 kHz    100 °C    meshes {' '.join(args.levels)}", flush=True)
        study = solve(*fixture(case), meshes, executable=args.solver, output=raw, progress=print,
                      adaptive=adaptive, compare=not args.no_studio, tolerance_pct=args.target_pct)
        if args.output:
            for key, drive in DRIVES.items():
                path = args.output / f"{case}_{key}.csv"
                path.write_text(export(study, drive), encoding="utf-8-sig")
        _summary(case, study)
        if args.levels[-1] == "D" and not adaptive:
            verify(case, study)
            print(f"{case} matches the archived Phase 2B mesh D solves.")


if __name__ == "__main__":
    main()
