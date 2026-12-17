"""Reproduce the joint sweep without AEDT or any fitted loss factors.

Run python benchmark_magnetic_return.py [--mesh fine] [--solver plated].
All rows use 500 kHz, 100 C, device terminals, the bundled 3F36 ER23
inductor and the same turn ordering as benchmark_winding_field.py.
Only the three archived 500 kHz cases have comparison values.
"""
import argparse
import csv
from dataclasses import replace
import sys

from benchmark_winding_field import INDUCTOR, load_design

# Saved observations for reporting only. Neither solver nor material fit
# reads these data. The fixture and convergence histories are unavailable.
CASES = (
    ("6T1P", 0., 0., 50.580247),
    ("6T1P", .001, 0., None),
    ("6T1P", 0., .001, None),
    ("6T1P", 1., 0., None),
    ("6T1P", 0., 25., None),
    ("6T1P", 300., 0., 228.858186),
    ("6T1P", 300., 25., None),
    ("3T2P", 300., 0., 59.059438),
)


def run(mesh, solver, cases=CASES):
    for label, gap_um, bond_um, archive in cases:
        d = load_design(INDUCTOR, six_series=label=="6T1P", gap_mm=gap_um/1000)
        m = replace(d, adhesive_um=bond_um).matrix(500, solver, mesh=mesh)
        r = 1e3*m["R_ohm"][0][0]
        l = 1e6*m["L_field_H"][0][0]
        yield [solver, mesh, label, f"{gap_um:g}", f"{bond_um:g}",
               m["model_parts"]["core_3d"], f"{r:.7f}", f"{l:.7f}",
               "" if archive is None else archive,
               "" if archive is None else f"{100*(r/archive-1):+.4f}"]


def fixed_source(coil, mesh):
    """Isolate window resolution from AC current redistribution.

    Prescribe one ampere in each sheet with a DC log-radius profile and
    uniform depth. Solve for the static energy of this fixed source.
    Split clearance cells and spacers without changing the copper basis,
    3D return solution, or the sources. This is a convergence diagnostic,
    separate from the terminal AC resistance and inductance benchmark.
    """
    import numpy as np
    from planar_magnetics_coupled import _grid, _meridian
    from planar_magnetics_field_geometry import build_geometry

    g = build_geometry(coil.geometry, coil.stack, coil.core, coil.material,
                       coil.gap_mm, coil.adhesive_um)
    order = 3 if mesh == "standard" else 4
    r, z = _grid(g, mesh, order, mesh)
    edges = r[(r*1000 >= g.foil_inner_mm-1e-9) & (r*1000 <= g.foil_outer_mm+1e-9)]
    current = np.diff(np.log(edges))/np.log(edges[-1]/edges[0])
    n = len(g.foil_z_mm)
    slices = [slice(k*order, (k+1)*order) for k in range(n)]
    mid_r = .5*(r[1:]+r[:-1])
    mid_z = .5*(z[1:]+z[:-1])
    air_r = (mid_r < edges[0]) | (mid_r > edges[-1])
    air_z = np.ones(len(mid_z), bool)
    for lo, hi in g.foil_z_mm:
        air_z &= (1000*mid_z < lo) | (1000*mid_z > hi)
    finer = (np.sort(np.r_[r, mid_r[air_r]]), np.sort(np.r_[z, mid_z[air_z]]))
    values = []
    for grid in ((r, z), finer):
        m, _, _ = _meridian(g, mesh, mesh, grid, [current[:, None]]*n, slices, order)
        values.append(float(m[::order, ::order].sum()*1e6))
    return values


def grid_check(writer, mesh):
    writer.writerow(["mesh", "cut_um", "bond_um", "fixed_L_uH", "split_L_uH", "change_pct"])
    for cut_um, bond_um in ((0., 0.), (300., 0.), (0., 25.)):
        d = load_design(INDUCTOR, six_series=True, gap_mm=cut_um/1000)
        base, split = fixed_source(replace(d, adhesive_um=bond_um), mesh)
        writer.writerow([mesh, cut_um, bond_um, f"{base:.6f}", f"{split:.6f}",
                         f"{100*(split/base-1):+.5f}"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", default="standard", choices=["standard", "fine"])
    parser.add_argument("--solver", default="rings", choices=["rings", "coupled", "plated"])
    parser.add_argument("--archived", action="store_true", help="Only three historical R11 cases.")
    parser.add_argument("--grid-check", action="store_true",
                        help="Fixed-source six-turn magnetic window mesh check only.")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.grid_check:
        grid_check(writer, args.mesh)
        sys.exit(0)
    writer.writerow(["solver", "mesh", "layout", "cut_um", "bond_um", "core_3d",
                     "R11_mOhm", "L11_uH", "historical_R11_mOhm", "delta_R_pct"])
    for row in run(args.mesh, args.solver, [c for c in CASES if not args.archived or c[-1]]):
        writer.writerow(row)
        sys.stdout.flush()
