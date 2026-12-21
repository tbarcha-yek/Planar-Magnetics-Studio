"""Repeat the X01/X02 annular study with an installed ElmerSolver.

Run python benchmark_elmer.py --output results. Stored measurements are
read only by the verifier, after the field solve. The independent Phase 1
OPP and quadrature solves exercise the phase-sensitive loss cross terms.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from benchmark_winding_field import load_design
from planar_magnetics_elmer import Mesh, solve
from planar_magnetics_elmer_design import from_design
from planar_magnetics_elmer_report import export, mesh_rows


FIXTURES = Path(__file__).resolve().parent / "examples" / "elmer"
DRIVES = {"P": [1., 0.], "S": [0., 1.], "OPP": [1., -2.], "Q": [1., 2j]}


def fixture(case):
    design = load_design(FIXTURES / f"{case}.json")
    return from_design(design.geometry, design.plan, design.stack, design.core, design.material,
                       500000., 100., design.gap_mm, design.adhesive_um)


def verify(case, study):
    """Compare to archived direct solves, including imaginary branch currents."""
    reference = json.loads((FIXTURES / "phase1_expected.json").read_text(encoding="utf-8"))[case]
    if tuple(f"L{i:02}" for i in reference["layers"]) != study.model.labels:
        raise ValueError(f"{case} physical foil order differs from Phase 1")
    result = study.final
    np.testing.assert_allclose(result.impedance.real*1000, reference["R_mohm"], rtol=.001)
    np.testing.assert_allclose(result.impedance.imag*1e6/(2*np.pi*study.model.frequency_hz),
                               reference["L_uH"], rtol=.001)
    for key, drive in DRIVES.items():
        recorded = reference[key]
        i = np.array([complex(*pair) for pair in recorded["current_A_peak"]])
        np.testing.assert_allclose(result.currents @ drive, i, rtol=.001, atol=1e-6)
        np.testing.assert_allclose(result.heat_mw(drive), recorded["foil_mW"], rtol=.001)
        if mesh_rows(study, drive)[-1][-1] != "Within target":
            raise ValueError(f"{case} {key} requires mesh review")
    for name, sol in (("Elmer", result), *study.references.items()):
        heat = sol.heat_mw(DRIVES["OPP"])
        delta = 100*np.max(abs(heat/result.heat_mw(DRIVES["OPP"])-1))
        print(f"{case} {name:10} {heat.sum():.6f} mW    max foil difference {delta:.4f}%")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("X01", "X02"), help="Default runs both designs")
    parser.add_argument("--solver", default="", help="Serial ElmerSolver executable")
    parser.add_argument("--levels", type=int, default=3, choices=(2, 3))
    parser.add_argument("--output", type=Path, help="New directory for CSV tables")
    parser.add_argument("--raw", action="store_true", help="Also retain solver files in --output")
    args = parser.parse_args()
    if args.raw and not args.output:
        parser.error("Choose an --output directory with --raw")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    for case in [args.case] if args.case else ["X01", "X02"]:
        study = solve(fixture(case), Mesh(2, 80), levels=args.levels, executable=args.solver,
                      directory=args.output if args.raw else None, progress=print)
        if args.output:
            for key, drive in DRIVES.items():
                (args.output / f"{case}_{key}.csv").write_text(export(study, drive), encoding="utf-8-sig")
        verify(case, study)


if __name__ == "__main__":
    main()
