"""Export the V3z branch operators only, without extracting any field references.

Pass a Stage2V release (with SHA256SUMS.txt) and a destination directory.
The stored target is a prescribed load map for the two benchmark cases.
The self-consistent branch map is computed in the application.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

CASES = ("X01", "X02")
SHAPES = {"Z": (8, 8), "G": (12, 8, 8), "turns": (8, 2),
          "loops": (8, 2), "target": (8, 2)}
COMPLEX_FIELDS = {"Z", "G", "target"}


def build(root: Path, case: str) -> dict:
    if case not in CASES:
        raise ValueError(f"Unknown V3z case {case!r}")
    path = Path("solutions") / "V3z" / f"{case}_solution.npz"
    digest = hashlib.sha256((root / path).read_bytes()).hexdigest()
    hashes = dict((name.strip(), value) for line in (root / "SHA256SUMS.txt").read_text().splitlines()
                  for value, name in [line.split(None, 1)])
    if hashes[path.as_posix()] != digest:
        raise ValueError(f"Archive integrity failure for {path}")
    with np.load(root / path, allow_pickle=False) as raw:
        data = {"schema": 1, "case": case, "frequency_hz": 500_000, "temperature_c": 100,
                "labels": raw["labels"].tolist(),
                "provenance": {"source": f"Stage2V/{path.as_posix()}", "sha256": digest,
                               "mesh": "V3z", "units": "ohm", "phasors": "peak",
                               "profile": "E3", "model": "D2", "basis": "turns+loops"}}
        expected = list(range(1, 5)) + list(range(5, 9) if case == "X01" else range(8, 12))
        if data["labels"] != [f"L{i:02d}" for i in expected]:
            raise ValueError(f"Unexpected {case} foil sequence")
        for name, shape in SHAPES.items():
            values = raw[name]
            if values.shape != shape or not np.isfinite(values).all():
                raise ValueError(f"Invalid V3z {case} {name}")
            if name in COMPLEX_FIELDS:
                values = np.stack((values.real, values.imag), axis=-1)
            elif np.iscomplexobj(values):
                raise ValueError(f"Expected a real basis for {name}")
            data[name] = values.tolist()
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        contents = json.dumps(build(args.root, case), allow_nan=False, separators=(",", ":")) + "\n"
        dest = args.destination / f"{case}.json"
        with dest.open("xb") as f:
            f.write(contents.encode("utf-8"))
        print(case, len(contents), hashlib.sha256(dest.read_bytes()).hexdigest())
