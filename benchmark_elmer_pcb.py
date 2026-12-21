"""Run the ER23 X01/X02 routed PCB study with a serial ElmerSolver.

Example: python benchmark_elmer_pcb.py --case X01 --levels A --output report
Use --levels A B to compare through-thickness refinement on both boards.
Adaptive example: --levels D --adaptive --growth-pct 5 --max-passes 3 --max-cells 83000
"""
import argparse
from pathlib import Path

import numpy as np

from benchmark_elmer import DRIVES, FIXTURES
from benchmark_winding_field import load_design
from planar_magnetics_elmer_pcb import from_design


def fixture(case):
    """Return a centered, 500 kHz, 100 °C routed board with its nominal ER core."""
    z = load_design(FIXTURES / f"{case}.json")
    return from_design(z.geometry, z.plan, z.stack, z.core, z.material,
                       500000., 100., z.gap_mm, z.adhesive_um)


def verify(case, study):
    """Check the fixture and native wall-power balance, independent of Studio."""
    bottom = {"X01": 5, "X02": 8}[case]
    layers = (1, 2, 3, 4, *range(bottom, bottom+4))
    labels = tuple(f"L{i:02d}" for i in layers)
    ports = (0, 0, 0, 0, 1, 1, 1, 1)
    m = study.model
    if (m.names != ("P1", "S1") or m.labels != labels or m.ports != ports or
            m.turns != (1, 2, 3, 4, 1, 2, 1, 2) or
            m.frequency_hz != 500000. or m.temperature_c != 100.):
        raise ValueError(f"{case} port, stack or operating point differs from the ER23 study.")
    regions = study.grid.regions
    foils = {r.label: r.port for r in regions if r.kind == "foil"}
    if len(regions) != 44 or foils != dict(zip(labels, ports)):
        raise ValueError(f"{case} missing or misplaced PCB copper.")
    for port, barrels in enumerate((20, 12)):
        kinds = [r.kind for r in regions if r.port == port]
        if kinds.count("via") != barrels or any(kinds.count(k) != 1 for k in ("lead_in", "lead_out")):
            raise ValueError(f"{case} wrong barrel or terminal count on {m.names[port]}.")
    for level in study.levels:
        result = level.solution
        for key, drive in DRIVES.items():
            heat = result.heat_mw(drive)
            input_mw = 500*np.vdot(drive, result.impedance @ drive).real
            if (heat.shape != (len(regions),) or not np.isfinite(heat).all() or
                    np.any(heat < -1.e-9) or not input_mw > 0 or
                    not np.isclose(heat.sum(), input_mw, rtol=.001, atol=0.)):
                raise ArithmeticError(f"{case} {key} failed the terminal power check.")


def _summary(case, study):
    from planar_magnetics_elmer_pcb import mesh_rows

    drive = np.asarray(DRIVES["OPP"])
    heat = study.final.heat_mw(drive)
    board = sum(h for h, r in zip(heat, study.grid.regions) if r.kind in ("foil", "via"))
    scale = 1e9/(2*np.pi*study.model.frequency_hz)

    def describe(name, solution, pcb_mw):
        opposed = scale*(drive @ solution.impedance.imag @ drive)
        total = solution.heat_mw(drive).sum()
        print(f"{case} {name} OPP    PCB {pcb_mw:.6f} mW    leads {total-pcb_mw:.6f} mW"
              f"    total {total:.6f} mW    L(OPP) {opposed:.4f} nH")
        return total

    total = describe("Elmer 3D", study.final, board)
    for name, ref in study.references.items():
        pcb_mw = 500*(drive @ ref.pcb_grams.sum(axis=0) @ drive).real
        other = describe(name, ref, pcb_mw)
        print(f"{case} {name} relative to Elmer    PCB {100*(pcb_mw/board-1):+.3f}%"
              f"    total {100*(other/total-1):+.3f}%")
    if study.comparison_note:
        print(study.comparison_note)
    if len(study.levels) > 1:
        print(f"{case} OPP mesh change    {mesh_rows(study, drive)[-1][-1]}")
    else:
        print(f"{case} single mesh, convergence untested")


def main():
    from planar_magnetics_elmer_pcb import Adaptive, PRESETS, export, solve

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", choices=("X01", "X02"), help="Default runs both designs")
    parser.add_argument("--solver", default="", help="Serial ElmerSolver executable")
    parser.add_argument("--levels", nargs="+", default=["A"], type=str.upper,
                        choices=tuple(PRESETS), help="Successive mesh presets, default A")
    parser.add_argument("--output", type=Path, help="New directory for CSV tables")
    parser.add_argument("--raw", action="store_true", help="Also retain solver files in --output")
    parser.add_argument("--no-studio", action="store_true", help="Skip Studio winding-field comparison")
    parser.add_argument("--adaptive", action="store_true", help="Start from one seed, refine conductor sides")
    parser.add_argument("--max-passes", type=int, default=4, help="Include the initial mesh in this count")
    parser.add_argument("--max-cells", type=int, default=100000, help="Maximum adaptive prism count")
    parser.add_argument("--growth-pct", type=float, default=10., help="Cell growth budget for each pass")
    parser.add_argument("--target-pct", type=float, default=1., help="Successive change threshold in percent")
    args = parser.parse_args()
    adaptive = None
    if args.adaptive:
        if len(args.levels) != 1:
            parser.error("Adaptive runs start from one --levels value.")
        adaptive = Adaptive(args.max_passes, args.max_cells, args.growth_pct)
        try:
            adaptive.validate()
        except ValueError as exc:
            parser.error(str(exc))
    if not 0 < args.target_pct <= 100:
        parser.error("Target must be positive and at most 100 percent.")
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
        print(f"{case} ER23 PCB    500 kHz    100 °C    meshes {' '.join(args.levels)}", flush=True)
        study = solve(fixture(case), meshes, executable=args.solver, output=raw,
                      progress=print, compare=not args.no_studio, tolerance_pct=args.target_pct,
                      adaptive=adaptive, adaptive_drive=DRIVES["OPP"] if adaptive else None)
        verify(case, study)
        if args.output:
            for key, drive in DRIVES.items():
                path = args.output / f"{case}_{key}.csv"
                path.write_text(export(study, drive), encoding="utf-8-sig")
        _summary(case, study)


if __name__ == "__main__":
    main()
