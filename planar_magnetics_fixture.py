"""Copper transport loss of the Maxwell export's above-board test closure.

The annular sector is evaluated between the terminal pin axes. Its DC
conductance follows from parallel radial strips; through-thickness skin
effect uses wide-slab diffusion or, for Coupled foil, a curved strip
filament solve including current crowding near the side edges. The actual jumper
overhangs the axes to cover the pins, so the overhang is not an additional
full-current series length. Each cylindrical top pin contributes from the PCB
top to the lower face of the jumper. Its skin factor is the isolated round
wire internal impedance (Schelkunoff), Re[z I0(z)/(2 I1(z))],
z=(1+j)radius/delta. See https://doi.org/10.1049/iet-smt.2013.0072 .

The pin-to-jumper transfer is represented at the pin axis in the plane of
the jumper underside. Spreading at this bend,
dead-end stubs, and proximity loss induced by other parts require 3D fields.
Bottom pins and the jumper overhang can have local eddy loss even though
they carry no net series current. Board barrels belong to the board model.
"""

import math

import numpy as np

import planar_magnetics_toolkit as pm


PIN_HEIGHT_MM = 1.0
JUMPER_HEIGHT_MM = 0.32
PIN_OVERLAP_MM = 0.02


def _round_skin_factor(radius_per_depth):
    """Real part of the normalized round-wire internal impedance, AC/DC."""
    z = (1 + 1j) * radius_per_depth
    if radius_per_depth > 100:
        # Large-z expansion of z I0/(2 I1); retained terms give relative
        # error below 3e-9 at the switch and improve with frequency.
        return (z / 2 + 0.25 + 3 / (16 * z) + 3 / (16 * z**2)).real
    # I_k/I_(k-1) = z / (2 k + z I_(k+1)/I_k). Backward recurrence
    # evaluates the ratio directly; I0 and I1 never need to be exponentiated.
    ratio = 0j
    for order in range(int(abs(z)) + 30, 1, -1):
        ratio = z / (2 * order + z * ratio)
    return (1 + z * ratio / 2).real


def _arc_resistance(radius, width, angle, rho, f_hz, nr=48, nz=8):
    """AC transport resistance of a curved strip with equipotential ends.

    Divide the cross section into parallel circular filaments and solve
    (R + jwL)i = 1. Integrating the Neumann kernel along the two arcs
    reduces to one integral over their angular separation. The result
    includes the strip's own edge and depth redistribution. The jumper
    and the PCB are still separate field problems. All distances in mm.
    """
    t = JUMPER_HEIGHT_MM
    edges = np.linspace(radius - width/2, radius + width/2, nr+1)
    dr, dz = width/nr, t/nz
    r = (edges[:-1] + edges[1:])/2
    # Exact sector DC conductance in each radial bin.
    resistance = np.tile(rho*angle/(dz*np.diff(np.log(edges))), nz)
    # The self integral has a logarithmic singularity. Use the geometric
    # mean distance of two uniformly sampled points in a dr by dz cell.
    x, w = np.polynomial.legendre.leggauss(40)
    x, w = (1+x)/2, w/2
    log_d = np.log(np.hypot(dr*x[:, None], dz*x[None, :]))
    pdf = 2*(1-x)*w
    gmd = np.exp(pdf @ log_d @ pdf)
    # Reuse each radial interaction for every identical row separation.
    product = np.outer(r, r)
    separation_sq = (r[:, None] - r[None, :])**2 + (dz*np.arange(nz)[:, None, None])**2
    np.fill_diagonal(separation_sq[0], gmd**2)
    partial = np.zeros_like(separation_sq)
    # u = angle*x² resolves the rapid variation at small separations.
    for u, weight in zip(angle*x*x, 2*angle*x*w):
        distance = np.sqrt(separation_sq + 4*product*np.sin(u/2)**2)
        partial += weight*(angle-u)*np.cos(u)/distance
    partial *= 2e-10*product  # mu0/(2 pi), mm to m
    k = np.arange(nz)
    inductance = partial[abs(k[:, None]-k)].transpose(0, 2, 1, 3).reshape(nr*nz, -1)
    impedance = np.diag(resistance) + 2j*np.pi*f_hz*inductance
    currents = np.linalg.solve(impedance, np.ones(len(resistance)))
    return float((1/currents.sum()).real)


def closure_resistances(d, plan, meta, f_hz, temp_C, *, resolve_edges=False):
    """Series transport resistances in ohms for each exported top closure."""
    if not math.isfinite(f_hz) or f_hz < 0:
        raise ValueError("Fixture frequency must be finite and nonnegative")
    radius, pin = meta["via_ring_r"], meta["via_cyl_r"]
    if not (math.isfinite(radius) and 0 < pin < radius):
        raise ValueError("The winding fixture requires a positive pin radius smaller than its via-ring radius")
    rho = pm._rho_cu(temp_C)
    delta = pm.skin_depth_mm(f_hz, temp_C) if f_hz else math.inf
    pin_length = PIN_HEIGHT_MM - PIN_OVERLAP_MM
    pins_dc = 2 * rho * pin_length / (math.pi * pin**2)
    pins_ac = pins_dc * _round_skin_factor(pin / delta)
    arc_skin, _ = pm._dowell_coefficients(JUMPER_HEIGHT_MM / delta)
    # Integral of dr/r over the sector width. log1p preserves precision
    # for small widths relative to the via-ring radius.
    log_radii = math.log1p(2 * pin / (radius - pin))
    pitch = math.radians(pm.via_pitch_deg(d))
    results = {}
    for winding in plan.windings:
        angle = 2 * winding.turns * pitch
        arc_dc = rho * angle / (JUMPER_HEIGHT_MM * log_radii)
        arc_ac = (_arc_resistance(radius, 2*pin, angle, rho, f_hz)
                  if resolve_edges and f_hz else arc_dc * arc_skin)
        results[winding.name] = {
            "f_hz": f_hz, "temp_C": temp_C,
            "pin_radius_mm": pin, "pin_length_each_mm": pin_length,
            "arc_radius_mm": radius, "arc_between_axes_mm": radius * angle,
            "arc_width_mm": 2 * pin, "arc_thickness_mm": JUMPER_HEIGHT_MM,
            "arc_dc_ohm": arc_dc, "pins_dc_ohm": pins_dc,
            "arc_ohm": arc_ac, "pins_ohm": pins_ac, "R_ohm": arc_ac + pins_ac,
        }
    return results


def _check_closures(matrix, closures):
    if set(closures) != set(matrix["names"]):
        raise ValueError("The fixture and PCB winding names must match")
    for part in closures.values():
        if part["f_hz"] != matrix["f_hz"] or part["temp_C"] != matrix["temp_C"]:
            raise ValueError("The fixture and PCB need the same frequency and temperature")


def copper_loss_comparison(matrix, currents, closures):
    """Add estimated jumper and pin heat to the PCB model at specified RMS currents."""
    _check_closures(matrix, closures)
    pcb = pm.matrix_copper_loss(matrix, currents)
    rows = {}
    for name in matrix["names"]:
        amps_squared = abs(currents[name])**2
        arc = amps_squared * closures[name]["arc_ohm"]
        pins = amps_squared * closures[name]["pins_ohm"]
        board = pcb["windings"][name]["P_W"]
        rows[name] = {"P_pcb_W": board, "P_arc_W": arc, "P_pins_W": pins,
                      "P_fixture_W": arc + pins, "P_total_W": board + arc + pins}
    fixture_heat = sum(row["P_fixture_W"] for row in rows.values())
    return {"windings": rows, "P_pcb_W": pcb["P_W"], "P_fixture_W": fixture_heat,
            "P_total_W": pcb["P_W"] + fixture_heat}


def shorted_copper_comparison(matrix, driven, shorted, closures):
    """1 A RMS short test with the jumper/pin series R on both ports.

    Only the series R of the closure is added. This current estimate uses
    the supplied PCB inductance matrix. The apparent L in the returned
    short result does not include the fixture's magnetic field.
    """
    _check_closures(matrix, closures)
    series = [closures[name]["R_ohm"] for name in matrix["names"]]
    comparison = dict(matrix, R_ohm=np.asarray(matrix["R_ohm"]) + np.diag(series))
    short = pm.shorted_winding_impedance(comparison, driven, shorted)
    loss = copper_loss_comparison(matrix, short["currents"], closures)
    return {"short": short, "loss": loss,
            "R_fixture_referred_ohm": loss["P_fixture_W"] / abs(short["currents"][driven])**2}
