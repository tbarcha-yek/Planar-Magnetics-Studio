"""Developer-only precomputation with Studio 7.28.1. Python 3 outside AEDT.

Run from a checkout of the v7.28.0 branch. Only the model is used, never a
Maxwell measurement. The script prints predicted copper loss as JSON.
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
        def heat(m):
            return 500*(i.conj()@m@i).real
        def region(port):
            return heat(np.array(matrix["regions_ohm"][port]) +
                        1j*np.array(matrix["regions_imag_ohm"][port]))
        row = dict(total_mW=heat(matrix["R_ohm"]),primary_mW=region("P1"),secondary_mW=region("S1"))
        np.testing.assert_allclose(row["total_mW"],row["primary_mW"]+row["secondary_mW"],rtol=1e-7)
        if pcb is not None:
            row["pcb_mW"] = heat(pcb["R_ohm"])
            row["leads_mW"] = row["total_mW"]-row["pcb_mW"]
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
    design = bench.load_design(bench.TRANSFORMER)
    data["er"] = fixture(design.matrix(500.,solver="rings",mesh="standard",terminal_feed="ideal"))
    pcb, wall = bench.solve("standard","plated")
    data["board"] = fixture(wall,pcb)
    return data


if __name__ == "__main__":
    print(json.dumps(generate(),indent=2,sort_keys=True,allow_nan=False))
