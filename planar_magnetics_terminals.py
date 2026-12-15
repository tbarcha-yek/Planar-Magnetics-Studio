"""Port and copper-loss predictions for the Studio and Maxwell terminals.

The field solve supplies independent ideal-terminal and top-fed PCB reductions.
The plated model solves a third reduction with straight pins coupled into
the field. Other wall and jumper predictions extend the fixed top-fed PCB.
All drives are RMS, positive entering IN, in the winding order of the report.
"""

import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_barrels import partial_inductance
from planar_magnetics_eddy_boundary import _lead_routes, comparison_region
from planar_magnetics_fixture import closure_resistances


def _axial_taps(d, plan, stack, sheet_currents):
    """Axial currents for the board/lead magnetic cross term.

    Superpose each sheet's IN and OUT paths from the board surface to its
    taps. Equal and opposite link currents cancel above the first occupied
    tap. Use uniform sharing among the barrels of a pad for this cross
    term only. The PCB solver retains its independent barrel currents.
    """
    foils, _, meta = pm.assemble_stack3d(d, plan, stack)
    foils.sort(key=lambda f: f.layer)
    ports = len(plan.windings)
    if sheet_currents.shape != (len(foils), ports) or not np.isfinite(sheet_currents).all():
        raise ValueError("Expected one finite current response per occupied sheet and winding.")
    angle = pm.via_pitch_deg(d) * plan.chi_sign
    top = stack.total_thickness_mm()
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
    # A single occupied foil at the surface has no axial taps.
    return segments, np.asarray(paths).reshape(-1, ports)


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
    # Only lead rows enter this correction. Building the full tap-to-tap
    # image matrix at every reflection is quadratic in the via panel count.
    x, y, lo, hi, radius = np.asarray(leads+taps).T
    spacing = np.maximum(np.hypot(x[:n, None]-x, y[:n, None]-y),
                         np.sqrt(radius[:n, None]*radius))

    def primitive(z):
        return z*np.arcsinh(z/spacing)-np.hypot(z, spacing)

    for k in range(-depth, depth+1):
        if not k:
            continue
        offset = k*(top-bottom)
        lower, upper = (top+bottom-hi, top+bottom-lo) if k % 2 else (lo, hi)
        lower, upper = lower + offset, upper + offset
        kernel += 1.e-10*(primitive(hi[:n, None]-lower) + primitive(lo[:n, None]-upper)
                          - primitive(hi[:n, None]-upper) - primitive(lo[:n, None]-lower))
    return kernel


def boundary_leads(d, plan, stack, core, sheet_currents, f_hz, temp_C, *, names=None,
                   gap_mm=0., t_adh_um=0., pcb_bottom_clearance_mm=None, depth=64):
    """Return incremental port impedance and per-pair DC resistance in ohms.

    Each winding has two round leads from the upper board surface to the
    same wall. Use the export's actual routes, pin radii and region bounds.
    A ground pole gap removes ferrite without moving the walls. Adhesive
    and board placement can change the lead lengths.

    Magnetic energy is evaluated at fixed board currents. This omits side
    walls, ferrite response to the leads, contact spreading, proximity
    loss in the leads and current redistribution due to lead fields.
    """
    from scipy.special import ive

    pm.validate_center_gap(core, gap_mm)
    z_top = stack.total_thickness_mm()
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("Adhesive thickness must be finite and nonnegative.")
    if pcb_bottom_clearance_mm is not None and not (
            -1.e-9 <= pcb_bottom_clearance_mm <= core.window_total_nom - z_top + 1.e-9):
        raise ValueError("Board placement must fit within the nominal core window.")
    if not isinstance(depth, (int, np.integer)) or depth < 0:
        raise ValueError("Wall image depth must be a nonnegative integer.")
    windings = tuple(w.name for w in plan.windings)
    names = windings if names is None else tuple(names)
    if len(names) != len(windings) or set(names) != set(windings):
        raise ValueError("Lead ports must match the winding plan.")
    opts = dict(gap_mm=gap_mm, t_adh_um=t_adh_um,
                pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
    contacts, radius, side, lift, _ = _lead_routes(d, plan, stack, core, opts)
    if side != 1 or lift or any(y != exit_y for _, _, _, y, exit_y in contacts):
        raise ValueError("Boundary prediction requires straight vertical leads to the upper wall. "
                         "The exported route needs a jog or a lower exit.")
    region = comparison_region(d, plan, stack, core=core, **opts)
    bottom, wall = region[2], region[5]
    paths = np.zeros((len(contacts), len(names)))
    segments = []
    for i, (winding, end, x, y, _) in enumerate(contacts):
        paths[i, names.index(winding)] = -1. if end == "in" else 1.
        segments.append((x, y, z_top, wall, radius))

    # Both Bessel functions have the same exponential scaling in ive.
    q = (1+1j)*radius/pm.skin_depth_mm(f_hz, temp_C)
    dc = pm._rho_cu(temp_C)*(wall-z_top)/(np.pi*radius**2)
    internal = dc*q*ive(0, q)/(2*ive(1, q))
    # Lead currents are real unit-port transfers. Only the in-phase
    # component of the sheet response enters the real energy cross term.
    taps, currents = _axial_taps(d, plan, stack, np.asarray(sheet_currents).real)
    kernel = _wall_kernel(segments, taps, bottom, wall, depth)
    n = len(segments)
    direct = paths.T @ kernel[:, :n] @ paths
    mutual = paths.T @ kernel[:, n:] @ currents
    z = internal*(paths.T @ paths) + 2j*np.pi*f_hz*(direct + mutual + mutual.T)
    if not np.isfinite(z).all():
        raise ValueError("Boundary lead impedance is outside the numerical range.")
    return z, 2*dc


def _extend(pcb, resistance, dc, note, extra_L=None):
    """Add independent series copper to the terminal and winding heat matrices."""
    names = pcb["names"]
    resistance, dc = np.asarray(resistance), np.asarray(dc)
    total_r = np.asarray(pcb["R_ohm"]) + np.diag(resistance)
    regions = {}
    combined_dc = {}
    for i, name in enumerate(names):
        # Preserve all the PCB's mutual and imaginary region terms. The
        # fixture of an open port adds no heat even if its foils get hot.
        region = np.array(pcb["regions_ohm"][name], dtype=float, copy=True)
        region[i, i] += resistance[i]
        regions[name] = region.tolist()
        combined_dc[name] = float(pcb["R_dc_ohm"][name] + dc[i])
    result = dict(pcb, R_ohm=total_r.tolist(), regions_ohm=regions, R_dc_ohm=combined_dc,
                  Fr_alone={n: float(total_r[i, i]/combined_dc[n]) for i, n in enumerate(names)},
                  fixture_R_ohm=dict(zip(names, resistance.tolist())),
                  fixture_R_dc_ohm=dict(zip(names, dc.tolist())), fixture_note=note)
    if extra_L is not None:
        result["L_field_H"] = (np.asarray(pcb["L_field_H"]) + extra_L).tolist()
    return result


def build_terminals(matrix, d, plan, stack, core, *, gap_mm=0., t_adh_um=0.,
                    pcb_bottom_clearance_mm=None):
    """Return device, pcb, jumper and boundary reports for matrix_copper_loss.

    Use ac_resistance_matrix(..., include_top_feed=True) for all four.
    A direct maxwell_top result supplies the last three only. A missing
    reduction or unsupported fixture yields {"unavailable": reason} only
    for affected choices. The legacy 1D device has no field inductance.

    Fixture reports retain the PCB's individual foil and via contributions.
    fixture_R_ohm gives each pair's heat per squared ampere when driven alone.
    Where present, fixture_regions_ohm and fixture_regions_imag_ohm give
    its response to all winding currents, already included in regions_ohm.
    The jumper uses board-only L. Boundary L includes the straight leads.
    """
    if matrix.get("terminal_feed") == "maxwell_top":
        device = {"unavailable": "An ideal-terminal device solve is required."}
        pcb = matrix
    else:
        device = matrix
        pcb = matrix.get("maxwell_top_board")
    results = {"device": device}
    if pcb is None:
        reason = "This solve has no top-fed PCB matrix. Select a field model with terminal vias."
        results.update({mode: {"unavailable": reason} for mode in ("pcb", "jumper", "boundary")})
        return results

    results["pcb"] = pcb
    names = pcb["names"]
    f_hz, temp_C = pcb["f_hz"], pcb["temp_C"]
    try:
        _, _, meta = pm.assemble_stack3d(d, plan, stack)
        parts = closure_resistances(d, plan, meta, f_hz, temp_C,
                                    resolve_edges=pcb.get("solver") in ("coupled", "plated"))
        if set(parts) != set(names):
            raise ValueError("Jumper ports must match the winding plan.")
        results["jumper"] = _extend(
            pcb, [parts[n]["R_ohm"] for n in names],
            [parts[n]["arc_dc_ohm"] + parts[n]["pins_dc_ohm"] for n in names],
            "Includes series pin and jumper heat. Inductance uses the PCB field only.")
    except (ValueError, np.linalg.LinAlgError) as exc:
        results["jumper"] = {"unavailable": str(exc)}

    if "maxwell_boundary" in pcb:
        results["boundary"] = pcb["maxwell_boundary"]
        return results
    try:
        if "sheet_current_real" not in pcb or "L_field_H" not in pcb:
            raise ValueError("Boundary prediction requires PCB foil currents and inductance.")
        z, dc = boundary_leads(
            d, plan, stack, core, pcb["sheet_current_real"], f_hz, temp_C,
            names=names, gap_mm=gap_mm, t_adh_um=t_adh_um,
            pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
        results["boundary"] = _extend(
            pcb, np.diag(z.real), np.full(len(names), dc),
            "Straight leads at fixed PCB currents. Omits lead proximity loss, side-wall images "
            "and ferrite response to the leads.", extra_L=z.imag/(2*np.pi*f_hz))
    except ImportError:
        results["boundary"] = {"unavailable": "Straight boundary leads require SciPy."}
    except ValueError as exc:
        results["boundary"] = {"unavailable": str(exc)}
    return results
