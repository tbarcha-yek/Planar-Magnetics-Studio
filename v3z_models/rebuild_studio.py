"""Rebuild S0 operators for inspection in a separate folder."""
from pathlib import Path
import sys
import json
import hashlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmark_elmer_pcb import fixture
from planar_magnetics_v3z import configuration, solve_studio, CASES


def pairs(a):
    return np.stack([a.real, a.imag], axis=-1).tolist()


def generate(case, folder):
    d = fixture(case)
    z, g, turns, loops = solve_studio(d)
    np.testing.assert_allclose(g.sum(0), (z + z.conj().T)/2, atol=2.e-10, rtol=2.e-8)
    record = dict(schema=1, case=case, design=configuration(d), mesh="standard",
                  Z=pairs(z), G=pairs(g), turns=turns.tolist(), loops=loops.tolist())
    data = (json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n").encode()
    name = case + "_S0.json"
    with (folder / name).open("xb") as f:
        f.write(data)
    print(name, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        generate(case, dest)
