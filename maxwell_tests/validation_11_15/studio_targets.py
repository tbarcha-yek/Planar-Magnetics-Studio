"""Developer-only precomputation with Studio. Python 3 outside AEDT.

Run inside the Studio checkout. Only the model is used, never a Maxwell
measurement. The script prints predicted copper loss as JSON.
"""
from pathlib import Path
import sys
import json
from dataclasses import dataclass

from reference_fem import C, B, SIG, RI, RO, T, PITCH, np
from evaluate import DRIVES, pairs, vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from planar_magnetics_field import solve_foils
from planar_magnetics_toolkit import __version__, matrix_copper_loss
import benchmark_boundary_2026 as bench


def control(core, reference):
    pot = core == "closed"

    def mu(r, z):
        if not pot:
            return 1.
        wall = (r < 4.) | ((r > 10.1) & (r < 11.6))
        return 1.+2999.*((r < 11.6) & (abs(z) < 3.6) & (wall | (abs(z) > 1.6)))

    z = (5-np.arange(11))*PITCH*1000.
    @dataclass(frozen=True)
    class Geometry:
        foil_inner_mm: float
        foil_outer_mm: float
        foil_z_mm: tuple
        permeability: object
        radial_breaks_mm: tuple
        axial_breaks_mm: tuple

    geometry = Geometry(foil_inner_mm=RI*1000, foil_outer_mm=RO*1000,
        foil_z_mm=tuple(zip(z-T*500,z+T*500)), permeability=mu,
        radial_breaks_mm=(4.,10.1,11.6,15.,30.) if pot else (3.,11.,15.,30.),
        axial_breaks_mm=(-3.6,-1.6,1.6,3.6) if pot else (-2.,2.))
    sol = solve_foils(geometry, 500000., 1/SIG, refinement=1.)
    a = np.linalg.solve(sol.impedance,C)
    free = a@np.linalg.solve(C.T@a,B)
    result = {}
    for mode in ("fixed","free"):
        data = {}
        for name, drive in DRIVES.items():
            current = (np.asarray(vector(reference["cases"][name]["currents"],11))
                       if mode == "fixed" else free@drive)
            np.testing.assert_allclose(C.T@current,B@drive,atol=1e-7)
            heat = 500*np.einsum("i,kij,j->k",current.conj(),sol.region_resistance,current).real
            np.testing.assert_allclose(heat.sum(), 500*(current.conj()@sol.impedance@current).real,
                                       rtol=1.e-5)
            data[name] = dict(foil_mW=heat.tolist(),currents=pairs(current),
                              primary_mW=heat[1::2].sum(),secondary_mW=heat[::2].sum(),
                              total_mW=heat.sum())
        result[mode] = data
    return result


def fixture(matrix, pcb=None):
    if tuple(matrix["names"]) != ("P1","S1") or matrix["temp_C"] != 100. or matrix["f_hz"] != 500000.:
        raise ValueError("Unexpected fixture")
    results = {}
    for name, drive in DRIVES.items():
        i = np.array(drive)
        rms = dict(zip(matrix["names"], i/np.sqrt(2.)))
        def heat(m):
            return 500*(i.conj()@m@i).real
        whole = matrix_copper_loss(matrix, rms)
        row = dict(total_mW=1000*whole["P_W"],
                   primary_mW=1000*whole["windings"]["P1"]["P_W"],
                   secondary_mW=1000*whole["windings"]["S1"]["P_W"])
        np.testing.assert_allclose(row["total_mW"],row["primary_mW"]+row["secondary_mW"],rtol=1e-7)
        if pcb is not None:
            # The PCB and pins have opposite imaginary skew terms. Only
            # the whole terminal loss cancels them for a quadrature drive.
            board = matrix_copper_loss(pcb, rms)
            row["pcb_mW"] = 1000*board["P_W"]
            row["leads_mW"] = 0.
            for port in matrix["names"]:
                pins = heat(np.asarray(matrix["fixture_regions_ohm"][port]) +
                            1j*np.asarray(matrix["fixture_regions_imag_ohm"][port]))
                row["leads_mW"] += pins
                np.testing.assert_allclose(1000*board["windings"][port]["P_W"] + pins,
                                           1000*whole["windings"][port]["P_W"],rtol=1e-7,atol=1e-10)
            np.testing.assert_allclose(row["pcb_mW"]+row["leads_mW"],row["total_mW"],rtol=1e-7)
        else:
            current = (np.array(matrix["sheet_current_real"])+1j*np.array(matrix["sheet_current_imag"]))@i
            np.testing.assert_allclose(C.T@current,B@drive,atol=1e-7)
            row["currents"] = pairs(current)
            foil = np.array(matrix["foil_regions_ohm"]) + 1j*np.array(matrix["foil_regions_imag_ohm"])
            row["foil_mW"] = [heat(m) for m in foil]
            np.testing.assert_allclose(sum(row["foil_mW"]),row["total_mW"],rtol=1e-7)
        results[name] = row
    return results


def generate():
    reference = json.loads((HERE/"reference.json").read_text())
    data = {core: control(core,reference[core]) for core in ("air","closed")}
    data["studio_version"] = __version__
    design = bench.load_design(bench.TRANSFORMER)
    data["er"] = fixture(design.matrix(500.,solver="rings",mesh="standard",terminal_feed="ideal"))
    pcb, wall = bench.solve("standard","plated")
    data["board"] = fixture(wall,pcb)
    return data


def check_against_archive(current):
    """Compare every predicted quantity to the fixed 11–15 r2 reference."""
    import runpy
    driver = runpy.run_path(str(HERE/"campaign_driver.py"))
    archive = json.loads((HERE/"studio.json").read_text())
    if archive["studio_version"] != driver["STUDIO_VERSION"] or current["studio_version"] != __version__:
        raise AssertionError("Mismatched kit or application version")

    def check(ref, now, path):
        if isinstance(ref, dict):
            if not isinstance(now, dict) or ref.keys() != now.keys():
                raise AssertionError("Unexpected keys at " + path)
            for key in ref:
                check(ref[key], now[key], path + "/" + key)
        else:
            np.testing.assert_allclose(now, ref, rtol=1e-7, atol=1e-10, err_msg=path)

    check({k: v for k, v in archive.items() if k != "studio_version"},
          {k: v for k, v in current.items() if k != "studio_version"}, "predictions")


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Compare against the shipped kit without editing it.")
    args = cli.parse_args()
    result = generate()
    if args.check:
        check_against_archive(result)
        print("Studio", __version__, "matches the frozen 11–15 predictions.")
    else:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
