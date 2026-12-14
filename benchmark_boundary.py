"""PM_FWX_01 Maxwell matrix and copper-loss comparisons at 500 kHz, 100 °C.

Run python benchmark_boundary.py [--mesh fine] [--solver horseshoe].
The application never imports these reference and baseline measurements.
"""
import argparse

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design, pm
from planar_magnetics_barrels import partial_inductance
from planar_magnetics_fixture import closure_resistances
from planar_magnetics_eddy_boundary import _lead_routes, comparison_region


F_HZ = 500e3
OMEGA = 2*np.pi*F_HZ
NAMES = ("P1", "S1")
DRIVES = np.array([[1., 0.], [0., 1.], [1., -2.5]])  # Studio, peak A
# Inside PCB and external leads rows from three separate winding_loss.txt
# reports. Individual winding values are rounded independently to 1e-6 mW.
PCB_MW = np.array([[12.456986, 12.245772],
                   [0.978015, 2.680749],
                   [10.110545, 10.682309]])
LEADS_MW = np.array([[0.503708, 0.284707],
                     [0.051149, 0.321843],
                     [0.334347, 2.291578]])


def _symmetric(a, b, c):
    return np.array([[a, b], [b, c]])


def _impedance(r_mohm, l_uh):
    return _symmetric(*r_mohm)*1e-3 + 1j*OMEGA*_symmetric(*l_uh)*1e-6


# Maxwell 3D LastAdaptive "Winding R" and "Winding L" from the three
# maxwell_tests/eddy_comparison setups. Reverse S1 in BOTH matrices and
# in the balanced drive. Each impedance includes the fixture of that solve.
RINGS = _impedance((45.496876, 11.367580, 5.912143), (194.051775, 77.619155, 31.047690))
WALL = _impedance((52.018228, 11.123760, 8.070100), (194.611325, 77.836412, 31.143274))
JUMPER = _impedance((51.617405, 10.718278, 7.849493), (194.406929, 77.758030, 31.106036))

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


def reconstruct(loss_mw):
    """Recover real quadratic terms only. Peak amps require the factor 2."""
    p, s = DRIVES.T
    a, b, c = np.linalg.solve(np.column_stack((p*p, 2*p*s, s*s)), 2*loss_mw)
    return _symmetric(a, b, c)


def predict(report):
    values = []
    for drive in DRIVES:
        loss = pm.matrix_copper_loss(report, dict(zip(NAMES, drive/np.sqrt(2))))
        values.append([1e3*loss["windings"][w]["P_W"] for w in NAMES])
    return np.asarray(values)


def _axial_taps(design, sheet_currents):
    """Axial currents for the board/lead magnetic cross term.

    Superpose each sheet's IN and OUT paths from the board surface to its
    taps. Equal and opposite link currents cancel above the first occupied
    tap. Use uniform sharing among the barrels of a pad for this cross
    term only. The PCB solver retains its independent barrel currents.
    """
    d = design.geometry
    foils, _, meta = pm.assemble_stack3d(d, design.plan, design.stack)
    foils.sort(key=lambda f: f.layer)
    if len(sheet_currents) != len(foils):
        raise ValueError("Expected one current response per occupied sheet.")
    angle = pm.via_pitch_deg(d) * (1 if meta["chirality"] == "CW" else -1)
    top = design.stack.total_thickness_mm()
    segments, paths = [], []
    for foil, row in zip(foils, sheet_currents):
        if foil.z_mm == meta["stack_top_z"]:
            continue
        z = top - (meta["stack_top_z"] - foil.z_mm)
        for sign in (-1., 1.):
            barrels = pm._site_barrels(d, foil.rot_deg + 90 + sign*angle)
            for x, y, r in barrels:
                segments.append((x, y, z, top, r))
                paths.append(sign*row/len(barrels))
    return segments, np.asarray(paths)


def _wall_kernel(leads, taps, bottom, top, depth):
    """Mutual L from vertical sources to leads, with parallel wall images.

    AEDT 2024 R2 Help, Eddy Current T-Ω Boundaries. The exported region
    keeps the default Neumann outer faces, B normal = 0. Current normal
    to either horizontal plane has a same-direction image. Repeat in
    both planes. Project to paired leads before using the result, since
    single-wire partial terms do not converge in isolation.
    """
    n = len(leads)
    kernel = partial_inductance(leads+taps)[:n].copy()
    for k in range(-depth, depth+1):
        if not k:
            continue
        images = []
        offset = k*(top-bottom)
        for x, y, lo, hi, r in leads+taps:
            if k % 2:
                lo, hi = top+bottom-hi, top+bottom-lo
            images.append((x, y, lo+offset, hi+offset, r))
        kernel += partial_inductance(leads+images)[:n, n:]
    return kernel


def lead_impedance(design, sheet_currents, depth=64):
    """Series estimate for the four straight leads of the boundary export.

    Isolated round-wire internal impedance plus partial inductances among
    leads and between leads and axial PCB paths. Compute the incremental
    magnetic energy at fixed board currents. Omit side walls, coupling to
    ferrite, contact spreading and redistribution due to lead fields.
    Open-lead heat is outside this approximation.
    """
    from scipy.special import ive

    d, plan, stack = design.geometry, design.plan, design.stack
    opts = {"t_adh_um": design.adhesive_um}
    contacts, radius, side, lift, _ = _lead_routes(d, plan, stack, design.core, opts)
    if side != 1 or lift or any(y != exit_y for _, _, _, y, exit_y in contacts):
        raise ValueError("Benchmark requires straight vertical leads to the upper wall.")
    z_top = stack.total_thickness_mm()
    region = comparison_region(d, plan, stack, core=design.core, **opts)
    bottom, wall = region[2], region[5]
    paths = np.zeros((len(contacts), len(NAMES)))
    segments = []
    for i, (winding, end, x, y, _) in enumerate(contacts):
        paths[i, NAMES.index(winding)] = -1. if end == "in" else 1.
        segments.append((x, y, z_top, wall, radius))

    # Both Bessel functions have the same exponential scaling in ive.
    q = (1+1j)*radius/pm.skin_depth_mm(F_HZ, 100.)
    dc = pm._rho_cu(100.)*(wall-z_top)/(np.pi*radius**2)
    internal = dc*q*ive(0, q)/(2*ive(1, q))
    # Lead currents are real unit-port transfers. Only the in-phase
    # component of the sheet response enters the real energy cross term.
    taps, currents = _axial_taps(design, np.asarray(sheet_currents).real)
    kernel = _wall_kernel(segments, taps, bottom, wall, depth)
    n = len(segments)
    direct = paths.T @ kernel[:, :n] @ paths
    mutual = paths.T @ kernel[:, n:] @ currents
    return internal*(paths.T @ paths) + 1j*OMEGA*(direct + mutual + mutual.T)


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
    parts = closure_resistances(*args, resolve_edges=(solver == "coupled"))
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
    for i, measured in enumerate((10.874069, 12.668605)):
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
    leads = lead_impedance(design, board["sheet_current_real"])
    reference_r = reconstruct(PCB_MW.sum(axis=1))*1e-3
    print(f"PM_FWX_01   {mesh}   PCB solver {solver}   500 kHz   100 °C")
    print("Peak drives (P1, S1) in A: (1,0), (0,1), (1,-2.5). Reciprocal matrices, 21 = 12.")
    _matrix("Closed annuli, ideal connections", RINGS, rings, OLD_RINGS)
    _matrix("Top-fed board, excluding lead heat", reference_r, pcb, OLD_PCB)
    print("PCB-only L has no matching Maxwell reference. Studio L11, L12, L22 (µH):",
          *(f"{x:.6f}" for x in pcb.imag[np.triu_indices(2)]*1e6/OMEGA))
    print(f"Studio PCB-only Lsc (nH): {short_z(pcb).imag*1e9/OMEGA:.6f}")

    heat = predict(board)
    _title("PCB winding heat (mW), excluding external leads")
    for case, ref, result, old in zip(("P only", "S only", "Balanced"),
                                      PCB_MW, heat, OLD_PCB_MW):
        for name, a, b, c in zip((*NAMES, "total"), [*ref, ref.sum()],
                                 [*result, result.sum()], [*old, old.sum()]):
            _row(f"{case} {name} (mW)", a, b, c)

    _matrix("Boundary terminals, both PCB models with the analytical lead extension",
            WALL, pcb + leads, OLD_PCB + lead_impedance(design, OLD_SHEETS))
    print("Lead estimate includes axial mutual L and top/bottom images at fixed board currents.")
    print("Ferrite response to the leads, side images and lead proximity loss are omitted.")
    # The three independent adaptive meshes can change the extracted R.
    assembled = reconstruct((PCB_MW + LEADS_MW).sum(axis=1))*1e-3
    print("Maxwell consistency check, three whole-field heat solves vs boundary matrix.")
    print(f"Largest relative R discrepancy: {np.max(abs(assembled/WALL.real-1)):.2%}")
    _jumper(design, pcb, heat[-1], solver)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    parser.add_argument("--solver", choices=("coupled", "horseshoe"), default="coupled")
    compare(**vars(parser.parse_args()))
