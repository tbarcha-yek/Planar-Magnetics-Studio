"""PM_FWX_01 with through-foil closure at 500 kHz and 100 °C.
Run python benchmark_foil_edges.py [--mesh fine] for a complete board and
lead comparison, including the normal share of each layer's heating.
"""
import argparse
import numpy as np
import benchmark_boundary_2026 as bench
import planar_magnetics_toolkit as pm


def report(mesh):
    print(f"Studio {pm.__version__}  plated  {mesh}", flush=True)
    pcb, wall = bench.solve(mesh=mesh)
    bench.display(bench.compare(pcb, wall), wall)
    drive = {"P1": 0., "S1": 1/np.sqrt(2.)}
    whole = pm.matrix_copper_loss(wall, drive)
    board = pm.matrix_copper_loss(pcb, drive)
    rows = pm.stackup_field_profile(wall, drive)["foils"]
    print("\nSecondary-only foil heat at 1 A peak. Jz is included in total foil heat.")
    print("layer,winding,foil_mW,Jz_uW,opposite_mW,facing_mW,tips_mW")
    for owner, foil in zip(wall["transverse_owners"], rows):
        zones = [foil["zone_loss_W"][name] for name in ("opposite", "facing", "tips")]
        np.testing.assert_allclose(sum(zones), foil["P_W"], atol=1.e-12, rtol=0.)
        assert 0. <= foil["P_z_W"] <= foil["P_W"]
        print(f"{foil['layer']},{owner},{foil['P_W']*1e3:.9g},{foil['P_z_W']*1e6:.9g},"
              + ",".join(f"{v*1e3:.9g}" for v in zones))
    for name, item in board["windings"].items():
        np.testing.assert_allclose(item["P_z_W"], whole["windings"][name]["P_z_W"],
                                   atol=1.e-14, rtol=0.)
        print(f"{name} PCB mW {item['P_W']*1e3:.10f}  included foil Jz µW {item['P_z_W']*1e6:.10f}")
    np.testing.assert_allclose(sum(row["P_z_W"] for row in rows), whole["P_z_W"],
                               atol=1.e-14, rtol=0.)
    print("Spatial patterns per active foil", wall["model_parts"]["transverse_modes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    report(parser.parse_args().mesh)
