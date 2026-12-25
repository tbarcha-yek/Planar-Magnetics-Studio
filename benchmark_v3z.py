"""Evaluate routed X01 and X02, including both current conventions, in CSV."""
import argparse
from pathlib import Path

from benchmark_elmer_pcb import fixture
from planar_magnetics_v3z import CASES, Comparison, DRIVES, MODES, export_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory for one new CSV per board")
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--rebuild-studio", action="store_true",
                        help="Use a fresh standard Studio field solution in place of the packaged S0 operators")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    outputs = {k: args.output / (k + "_V3z.csv") for k in ([args.case] if args.case else CASES)}
    for path in outputs.values():
        if path.exists():
            parser.error(f"{path} exists. Choose a different output directory.")
    for case, path in outputs.items():
        comparison = Comparison.load(fixture(case), rebuild=args.rebuild_studio)
        if case != comparison.case:
            parser.error(f"{case} is not the expected fixture.")
        export_csv(path, comparison, [(name, v, m) for m in MODES for name, v in DRIVES.items()])
        print(case, "passive R12 (mOhm)", *(round(1000.*m.terminal[0, 1].real, 7)
              for m in (comparison.standard, comparison.trial)), path)


if __name__ == "__main__":
    main()
