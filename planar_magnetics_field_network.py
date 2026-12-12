"""Condense field or analytical foil impedances and physical link taps to winding ports.

All sheet and winding currents are RMS phasors with positive current entering IN.
Every foil has the same magnetic sense in this convention. Layer indices in the
result address the original stack (zero based); blanks contribute only spacing.
"""
import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_field import solve_foils
from planar_magnetics_field_geometry import build_geometry


def _winding_network(plan, placements, via_ohm_per_mm):
    """Particular unit-port currents, zero-net circulating modes, and via loss."""
    foils = sorted(placements, key=lambda p: p.layer)
    count = len(foils)
    unit = np.eye(count)
    equal_split = np.zeros((count, len(plan.windings)))
    loop_vectors = []
    via_loss = {}
    for col, winding in enumerate(plan.windings):
        groups = [[] for _ in range(winding.turns)]
        for i, foil in enumerate(foils):
            if foil.winding == winding.name:
                groups[foil.turn - 1].append(i)
        for group in groups:
            equal_split[group, col] = 1.0 / len(group)
            loop_vectors.extend(unit[i] - unit[group[-1]] for i in group[:-1])

        # The current in each vertical barrel segment equals the current
        # already injected into that link by the foil taps encountered so far.
        # Interdigitated parallel groups may both inject and withdraw partway
        # along a barrel. Terminal interconnects are ideal external nodes.
        loss = np.zeros((count, count))
        for upstream, downstream in zip(groups, groups[1:]):
            taps = sorted([(i, 1) for i in upstream] + [(i, -1) for i in downstream])
            carrying = np.zeros(count)
            for (i, sign), (next_i, _) in zip(taps, taps[1:]):
                carrying[i] += sign
                length_mm = abs(foils[next_i].z_mm - foils[i].z_mm)
                loss += via_ohm_per_mm * length_mm * np.outer(carrying, carrying)
        via_loss[winding.name] = loss
    loops = np.asarray(loop_vectors).reshape(-1, count).T
    return foils, equal_split, loops, via_loss


def _port_currents(impedance, equal_split, loops):
    """Solve zero loop voltage while enforcing each turn's required net current."""
    if loops.shape[1] == 0:
        return equal_split
    loop_voltage = loops.T @ impedance
    return equal_split - loops @ np.linalg.solve(loop_voltage @ loops, loop_voltage @ equal_split)


def solve_winding_matrix(d, plan, stack, f_hz, temp_C, *, core=None, mat=None,
                         gap_mm=0.0, t_adh_um=0.0, pcb_bottom_clearance_mm=None,
                         R_turn_dc=None, grid_mm=0.05, mating="catalog", mesh="standard",
                         solver="2d"):
    """Copper R and regional heat matrices in the application's winding-port order.

    The axisymmetric field solver or the 1D diffusion model supplies foil Z and heat.
    Each sheet's minimum (DC) loss for its net current is replaced with the
    FDM DC resistance of the actual slit horseshoe. The field solution supplies
    the full excess above this minimum, including loss with zero net current.
    Link-barrel drops enter the circuit *before* solving the current division.
    No ferrite, dielectric, terminal fixture, or external lead loss is added.
    """
    if not np.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("frequency must be finite and positive")
    if mating not in ("catalog", "ideal"):
        raise ValueError("mating must be 'catalog' or 'ideal'")
    if solver not in ("2d", "layers"):
        raise ValueError("Expected 2d field or coupled analytical layers")
    if mesh not in ("standard", "fine"):
        raise ValueError("mesh must be 'standard' or 'fine'")
    rho = pm._rho_cu(temp_C)
    if R_turn_dc is None:
        R_turn_dc = pm.turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
    if not np.isfinite(R_turn_dc) or R_turn_dc <= 0:
        raise ValueError("Single-turn DC resistance must be finite and positive.")
    placements, _, meta = pm.assemble_stack3d(d, plan, stack)
    link_ohm_per_mm = pm._link_via_ohm_per_mm(d, meta["via_cyl_r"], temp_C)
    foils, equal_split, loops, via = _winding_network(plan, placements, link_ohm_per_mm)
    core = core or pm.CoreDims()
    gap_mm = 0.0 if gap_mm is None else gap_mm
    geometry = build_geometry(d, stack, core, mat, gap_mm, t_adh_um, pcb_bottom_clearance_mm)
    bounds = np.asarray(geometry.foil_z_mm)
    spacer_mm = bounds[:-1, 0] - bounds[1:, 1]
    if solver == "2d":
        field = solve_foils(geometry, f_hz, rho * 1e-3, refinement=1.0 if mesh == "standard" else 1.6)
        desc = "2D axisymmetric winding field · coupled foil currents · physical gap and bondline"
        model_parts = {"kind": "2D axisymmetric estimate", "gap_fringing": "resolved",
                       "net_mmf": "solved winding fields", "mating": "physical faces"}
    else:
        from planar_magnetics_layer_energy import solve_layer_foils
        material = mat
        if mat is None or (mat.get("A_L_model") != "mu_i_chain" and "A_L0_nH" not in mat):
            material = {"A_L_model": "mu_i_chain", "mu_i": geometry.mu_r}
        return_path = pm.mmf_return_above(stack, core, gap_mm, t_adh_um, material,
                                          pcb_bottom_clearance_mm, mating)
        core_permeance = pm.resolve_A_L_nH(material, core, gap_mm, t_adh_um, mating) * 1e-9
        width_m = (geometry.foil_outer_mm - geometry.foil_inner_mm) * 1e-3
        length_m = np.pi * (geometry.foil_outer_mm + geometry.foil_inner_mm) * 1e-3
        ceiling = geometry.plate_z_mm[-1][0]
        floor = geometry.plate_z_mm[0][1]
        field = solve_layer_foils(
            length_m, width_m, (bounds[0, 1] - bounds[0, 0]) * 1e-3,
            spacer_mm * 1e-3, rho * 1e-3, f_hz, core_permeance,
            return_above=[return_path["above"][foil.layer] for foil in foils],
            exterior_m=(max(0., ceiling - bounds[0, 1]) * 1e-3,
                        max(0., bounds[-1, 0] - floor) * 1e-3))
        desc = "1D coupled foil diffusion · complex parallel sharing · window-energy estimate"
        model_parts = {"kind": "1D coupled foil estimate", "gap_fringing": "omitted",
                       "net_mmf": "core reluctance return approximation", "mating": mating}
    via_total = sum(via.values())
    foil_dc = np.eye(len(foils)) * R_turn_dc
    shape_delta = R_turn_dc - np.asarray(field.dc_resistance_ohm)
    branch_z = field.impedance + np.diag(shape_delta) + via_total
    currents = _port_currents(branch_z, equal_split, loops)
    port_z = equal_split.T @ branch_z @ currents
    dc_z = foil_dc + via_total
    dc_currents = _port_currents(dc_z, equal_split, loops)
    dc = np.diag(equal_split.T @ dc_z @ dc_currents)

    # Retain the imaginary skew terms for region heat under arbitrary phase
    # differences. They cancel in the sum over the whole reciprocal device.
    foil_grams = currents.conj().T @ field.region_resistance @ currents
    foil_grams += (currents.conj()[:, :, None] * currents[:, None, :]
                   * shape_delta[:, None, None])
    foil_owner = np.array([foil.winding for foil in foils])
    names = tuple(w.name for w in plan.windings)
    link_grams = {name: currents.conj().T @ matrix @ currents for name, matrix in via.items()}
    regions = {}
    for name in names:
        heat = foil_grams[foil_owner == name].sum(axis=0) + link_grams[name]
        regions[name] = (heat + heat.conj().T) * 0.5
    total_r = sum(regions.values()).real
    # L is a field-model diagnostic. Studio's main inductance model is separate.
    inductance = (port_z.imag + port_z.imag.T) / (4 * np.pi * f_hz)
    spacer_grams = currents.conj().T @ field.spacer_inductance_H @ currents
    report = {
        "solver": solver, "names": names, "R_ohm": total_r.tolist(),
        "regions_ohm": {key: val.real.tolist() for key, val in regions.items()},
        "regions_imag_ohm": {key: val.imag.tolist() for key, val in regions.items()},
        "foil_regions_ohm": foil_grams.real.tolist(), "foil_regions_imag_ohm": foil_grams.imag.tolist(),
        "via_regions_ohm": {name: matrix.real.tolist() for name, matrix in link_grams.items()},
        "via_regions_imag_ohm": {name: matrix.imag.tolist() for name, matrix in link_grams.items()},
        "spacer_layer_pairs": [[upper.layer, lower.layer] for upper, lower in zip(foils, foils[1:])],
        "spacer_thickness_mm": spacer_mm.tolist(),
        "spacer_L_H": spacer_grams.real.tolist(), "spacer_L_imag_H": spacer_grams.imag.tolist(),
        "R_dc_ohm": dict(zip(names, dc.tolist())),
        "Fr_alone": dict(zip(names, (np.diag(total_r) / dc).tolist())),
        "turns": {w.name: w.turns for w in plan.windings},
        "f_hz": f_hz, "temp_C": temp_C, "delta_mm": pm.skin_depth_mm(f_hz, temp_C),
        "R_turn_dc": R_turn_dc, "rule": "field", "mmf_return": None,
        "active_layer_indices": [foil.layer for foil in foils],
        "sheet_current_real": currents.real.tolist(), "sheet_current_imag": currents.imag.tolist(),
        "L_field_H": inductance.tolist(),
        "mesh_shape": list(field.mesh_shape) if solver == "2d" else [],
        "mesh": mesh if solver == "2d" else None,
        "model_parts": {**model_parts, "mu_r": geometry.mu_r, "material_assumed": mat is None},
        "model": desc, "note": "Positive winding current enters IN. Each diagonal is the other-ports-open condition.",
    }
    if solver == "layers":
        internal = currents.conj().T @ field.foil_inductance_H @ currents
        report["foil_L_H"] = internal.real.tolist()
        report["foil_L_imag_H"] = internal.imag.tolist()
    return report
