"""PM_FWX_01 Maxwell matrix and copper-loss comparisons at 500 kHz, 100 °C.

Run python benchmark_boundary.py [--mesh fine] [--solver horseshoe].
Studio shares the saved observations. Only this script uses archived model outputs.
"""
import argparse

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design, pm
from planar_magnetics_fixture import closure_resistances
from planar_magnetics_terminals import build_terminals
from planar_magnetics_references import (
    DRIVES, F_HZ, JUMPER, JUMPER_MW, LEADS_MW, NAMES, OMEGA, PCB_MW, RINGS,
    WALL, _impedance, _symmetric, reconstruct,
)


# Frozen Studio 7.20.0 standard mesh, ideal annuli without the DC
# replacement/vias, and top-fed horseshoes including PCB barrels.
OLD_RINGS = _impedance((50.25814924, 13.32554605, 6.70967808),
                       (222.40283559, 88.95962072, 35.58388961))
OLD_PCB = _impedance((53.97647557, 11.92705753, 8.02759479),
                     (222.41377407, 88.96024553, 35.58599559))
OLD_PCB_MW = np.array([[13.75349537, 13.23474242],
                       [0.66101591, 3.35278149],
                       [10.61072946, 11.64609821]])
# Real transport components of the same standard-mesh top-fed calculation.
# Only used for the historical fixture extension.
OLD_SHEETS = np.array([
    [.90944989, .60731359], [1., 0.], [-.20462256, .30360047], [1., 0.],
    [-.70507828, .10081409], [1., 0.], [-.70408019, .10469834], [1., 0.],
    [-.20437161, .29187232], [1., 0.], [.90870275, .59170119],
])


def predict(report):
    values = []
    for drive in DRIVES:
        loss = pm.matrix_copper_loss(report, dict(zip(NAMES, drive/np.sqrt(2))))
        values.append([1e3*loss["windings"][w]["P_W"] for w in NAMES])
    return np.asarray(values)


def lead_impedance(design, sheet_currents, depth=64):
    """Straight-wall incremental Z for this benchmark's winding order and drive."""
    from planar_magnetics_terminals import boundary_leads

    z, _ = boundary_leads(design.geometry, design.plan, design.stack, design.core,
                          sheet_currents, F_HZ, 100., names=NAMES, depth=depth,
                          gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)
    return z


def port_z(report):
    """Keep R and L from the same solve, terminal condition and port order."""
    if tuple(report["names"]) != NAMES or report["f_hz"] != F_HZ or report["temp_C"] != 100.:
        raise ValueError("Expected PM_FWX_01, P1/S1 at 500 kHz and 100 °C")
    return np.asarray(report["R_ohm"]) + 1j*OMEGA*np.asarray(report["L_field_H"])


def short_z(z):
    """Input Z at V_S1=0, distinct from driving the ideal turns ratio."""
    return z[0, 0] - z[0, 1]*z[1, 0]/z[1, 1]


def balanced_mw(z):
    return 0.5e3*(DRIVES[-1] @ z.real @ DRIVES[-1])


def _row(label, reference, value, previous):
    error = value/reference-1
    hit = "yes" if abs(error) <= .05 else "no"
    print(f"{label:24} {reference:12.6f} {previous:12.6f} {value:12.6f} {error:+9.2%} {hit:>5}")


def _title(title):
    print(f"\n{title}")
    print(f"{'Quantity':24} {'Maxwell':>12} {'7.20 std':>12} {'Studio':>12} {'Error':>9} {'≤5%':>5}")


def _matrix(title, reference, predicted, previous):
    _title(title)
    # A real-valued reference requests resistance/heat comparisons only.
    for name, transform in (("R", lambda z: z.real*1e3), ("L", lambda z: z.imag*1e6/OMEGA)):
        if name == "L" and not np.iscomplexobj(reference):
            continue
        unit = "mΩ" if name == "R" else "µH"
        for i, j in ((0, 0), (0, 1), (1, 1)):
            _row(f"{name}{i+1}{j+1} ({unit})", transform(reference)[i, j],
                 transform(predicted)[i, j], transform(previous)[i, j])
    if np.iscomplexobj(reference):
        ref, result, old = map(short_z, (reference, predicted, previous))
        _row("Rsc (mΩ)", ref.real*1e3, result.real*1e3, old.real*1e3)
        _row("Lsc (nH)", ref.imag*1e9/OMEGA, result.imag*1e9/OMEGA, old.imag*1e9/OMEGA)
    _row("Balanced total (mW)", *map(balanced_mw, (reference, predicted, previous)))


def _jumper(design, pcb, winding_mw, solver):
    """Add the exported closure's pin and arc transport R to each board."""
    _, _, meta = pm.assemble_stack3d(design.geometry, design.plan, design.stack)
    args = (design.geometry, design.plan, meta, F_HZ, 100.)
    parts = closure_resistances(*args, resolve_edges=(solver in ("coupled", "plated")))
    previous = closure_resistances(*args)
    series = np.array([parts[name]["R_ohm"] for name in NAMES])
    old_series = np.array([previous[name]["R_ohm"] for name in NAMES])
    current, old = pcb + np.diag(series), OLD_PCB + np.diag(old_series)
    _matrix("Jumper terminals, PCB plus series pin and arc resistance",
            JUMPER.real, current, old)
    _row("Rsc (mΩ)", *(short_z(z).real*1e3 for z in (JUMPER, current, old)))
    fixture_mw = .5e3 * DRIVES[-1]**2 * series
    previous_mw = .5e3 * DRIVES[-1]**2 * old_series
    # LastAdaptive Loss Table 1, both windings driven, including the jumper.
    for i, measured in enumerate(JUMPER_MW):
        _row(f"Balanced {NAMES[i]} (mW)", measured,
             winding_mw[i] + fixture_mw[i], OLD_PCB_MW[-1, i] + previous_mw[i])

    print("Diagnostic only. Maxwell includes jumper flux. Studio uses PCB fields only.")
    print("Rsc also uses PCB-only L. Differences below do not validate jumper inductance.")
    print(f"{'Quantity':24} {'Maxwell':>12} {'7.20 PCB':>12} {'Studio PCB':>12} {'Difference':>11}")
    for label, read in (("L11 (µH)", lambda z: z[0, 0].imag*1e6/OMEGA),
                        ("L12 (µH)", lambda z: z[0, 1].imag*1e6/OMEGA),
                        ("L22 (µH)", lambda z: z[1, 1].imag*1e6/OMEGA),
                        ("Lsc (nH)", lambda z: short_z(z).imag*1e9/OMEGA)):
        ref, baseline, value = map(read, (JUMPER, old, current))
        print(f"{label:24} {ref:12.6f} {baseline:12.6f} {value:12.6f} {value/ref-1:+11.2%}")


def compare(mesh="standard", solver="coupled"):
    design = load_design(TRANSFORMER)
    rings = port_z(design.matrix(500, "rings", mesh=mesh))
    board = design.matrix(500, solver, terminal_feed="maxwell_top", mesh=mesh)
    pcb = port_z(board)
    wall = build_terminals(board, design.geometry, design.plan, design.stack, design.core,
                           gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)["boundary"]
    if "unavailable" in wall:
        raise ValueError(wall["unavailable"])
    inside = wall.get("board", board)
    reference_r = reconstruct(PCB_MW.sum(axis=1))*1e-3
    print(f"PM_FWX_01   {mesh}   PCB solver {solver}   500 kHz   100 °C")
    print("Peak drives (P1, S1) in A: (1,0), (0,1), (1,-2.5). Reciprocal matrices, 21 = 12.")
    _matrix("Closed annuli, ideal connections", RINGS, rings, OLD_RINGS)
    _matrix("PCB copper at boundary terminals, excluding lead heat",
            reference_r, np.asarray(inside["R_ohm"]), OLD_PCB)
    print("Standalone PCB L has no matching Maxwell reference. Studio L11, L12, L22 (µH):",
          *(f"{x:.6f}" for x in pcb.imag[np.triu_indices(2)]*1e6/OMEGA))
    print(f"Studio PCB-only Lsc (nH): {short_z(pcb).imag*1e9/OMEGA:.6f}")

    heat = predict(inside)
    _title("PCB winding heat (mW), excluding external leads")
    for case, ref, result, old in zip(("P only", "S only", "Balanced"),
                                      PCB_MW, heat, OLD_PCB_MW):
        for name, a, b, c in zip((*NAMES, "total"), [*ref, ref.sum()],
                                 [*result, result.sum()], [*old, old.sum()]):
            _row(f"{case} {name} (mW)", a, b, c)

    _matrix("Boundary terminals, including solid leads",
            WALL, port_z(wall), OLD_PCB + lead_impedance(design, OLD_SHEETS))
    print(wall["fixture_note"])
    # The three independent adaptive meshes can change the extracted R.
    assembled = reconstruct((PCB_MW + LEADS_MW).sum(axis=1))*1e-3
    print("Maxwell consistency check, three whole-field heat solves vs boundary matrix.")
    print(f"Largest relative R discrepancy: {np.max(abs(assembled/WALL.real-1)):.2%}")
    _jumper(design, pcb, predict(board)[-1], solver)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    parser.add_argument("--solver", choices=("coupled", "plated", "horseshoe"), default="coupled")
    compare(**vars(parser.parse_args()))
