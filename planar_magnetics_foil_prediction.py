"""Studio reference for the Maxwell external-circuit annular foil fixture."""

import math

import planar_magnetics_toolkit as pm


def predict_foils(d, plan, stack, *, core, frequency_hz, temp_C, drive, peak_A,
                  mat=None, gap_mm=0.0, t_adh_um=0.0, pcb_bottom_clearance_mm=None,
                  mesh="standard"):
    """Predict signed peak sheet currents and time-average copper heat.

    Drive one winding at zero phase, leaving the other winding ports open.
    The interconnects are ideal. A passive parallel group can circulate current,
    and even a foil with zero net current can dissipate power. Use the same
    fixed permeability and physical core placement as the Maxwell export.

    Rows follow the physical stack from the top. Blank positions keep their
    layer numbers but have no row. Positive current crosses Section_Lxx in +X.
    """
    plan.validate()
    currents = {w.name: 0.0 for w in plan.windings}
    if drive not in currents:
        raise ValueError("Select a winding in the current design for the foil drive.")
    if not math.isfinite(peak_A) or peak_A <= 0:
        raise ValueError("Foil drive current must be finite and positive in A peak.")

    # The solver uses a common circulation sense and RMS amperes. Each
    # Maxwell terminal is on the side of the ring selected by ring_script.
    sense, _ = pm.maxwell_drive_phases(d, plan, stack)
    currents[drive] = sense[drive] * peak_A / math.sqrt(2)
    matrix = pm.ac_resistance_matrix(
        d, plan, stack, frequency_hz, temp_C, solver="rings", mesh=mesh,
        core=core, mat=mat, gap_mm=gap_mm, t_adh_um=t_adh_um,
        pcb_bottom_clearance_mm=pcb_bottom_clearance_mm, mating="ideal",
        terminal_feed="ideal")
    profile = pm.stackup_field_profile(matrix, currents)

    # Use the regional Joule integrals directly. Their sum must equal
    # 0.5 * I_peak**2 * R_drive,drive because the rings have no link losses.
    turns = matrix["branch"]["turns"]
    foils = profile["foils"]
    if len(foils) != len(turns) or len(foils) != plan.total_layers:
        raise ValueError("The ring solution does not cover every populated foil.")
    rows = []
    for foil, (winding, turn) in zip(foils, turns):
        current = sense[winding] * math.sqrt(2) * foil["I_A"]
        loss = 1000 * foil["P_W"]
        if loss < 0 or not all(map(math.isfinite, (current.real, current.imag, loss))):
            raise ValueError("Invalid ring field result at layer %d." % foil["layer"])
        rows.append(dict(layer=foil["layer"], winding=winding, turn=turn,
                         real_A_peak=current.real, imag_A_peak=current.imag, loss_mW=loss))
    if not math.isclose(math.fsum(r["loss_mW"] for r in rows), 1000 * profile["P_W"],
                        rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError("Foil heat does not sum to the winding input power.")
    return rows
