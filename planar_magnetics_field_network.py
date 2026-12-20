"""Condense field or analytical foil impedances and physical link taps to winding ports.

All sheet and winding currents are RMS phasors with positive current entering IN.
Every foil has the same magnetic sense in this convention. Layer indices in the
result address the original stack (zero based); blanks contribute only spacing.
"""
import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_field import solve_foils
from planar_magnetics_field_geometry import build_geometry


def _winding_network(plan, placements, top_tap_z):
    """Foil-current constraints and quadratic via lengths in the foil basis.

    top_tap_z uses the same layer datum as CoilPlacement.z_mm. Distances
    between top faces equal differences between these bottom-face coordinates
    because all copper layers have the same thickness.
    """
    foils = sorted(placements, key=lambda p: p.layer)
    count = len(foils)
    unit = np.eye(count)
    equal_split = np.zeros((count, len(plan.windings)))
    loop_vectors = []
    link_lengths = {}
    terminal_lengths = {}
    for col, winding in enumerate(plan.windings):
        groups = [[] for _ in range(winding.turns)]
        for i, foil in enumerate(foils):
            if foil.winding == winding.name:
                groups[foil.turn - 1].append(i)
        for group in groups:
            equal_split[group, col] = 1.0 / len(group)
            loop_vectors.extend(unit[i] - unit[group[-1]] for i in group[:-1])

        # Accumulate current up from the lowest tap. Without displacement
        # currents, KCL makes either traversal equivalent. With a shunt at
        # the turn junction, this references that node to the uppermost
        # tap of each link, matching barrel_network in the sheet solvers.
        loss = np.zeros((count, count))
        for upstream, downstream in zip(groups, groups[1:]):
            taps = sorted([(i, 1) for i in upstream] + [(i, -1) for i in downstream],
                          reverse=True)
            carrying = np.zeros(count)
            for (i, sign), (next_i, _) in zip(taps, taps[1:]):
                carrying[i] += sign
                length_mm = abs(foils[next_i].z_mm - foils[i].z_mm)
                loss += length_mm * np.outer(carrying, carrying)
        link_lengths[winding.name] = loss

        # In the Maxwell export both jumper pins approach from the top.
        # Each terminal segment carries the sum of currents at deeper taps.
        # Below the deepest tap the model carries zero axial transport current.
        # One-turn windings have two distinct terminal columns on the same group.
        terminal = np.zeros((count, count))
        for group in (groups[0], groups[-1]):
            carrying = np.zeros(count)
            for k in range(len(group) - 1, -1, -1):
                i = group[k]
                carrying[i] = 1.
                z_upper = foils[group[k-1]].z_mm if k else top_tap_z
                terminal += (z_upper - foils[i].z_mm) * np.outer(carrying, carrying)
        terminal_lengths[winding.name] = terminal
    loops = np.asarray(loop_vectors).reshape(-1, count).T
    return foils, equal_split, loops, link_lengths, terminal_lengths


def _port_currents(impedance, equal_split, loops):
    """Solve zero loop voltage while enforcing each turn's required net current."""
    if loops.shape[1] == 0:
        return equal_split
    # Orthonormal turn-nullspace coordinates avoid conditioning that
    # depends on the choice of reference foil in a large parallel group.
    basis, _ = np.linalg.qr(loops, mode="reduced")
    loop_voltage = basis.T @ impedance
    return equal_split - basis @ np.linalg.solve(loop_voltage @ basis, loop_voltage @ equal_split)


def solve_winding_matrix(d, plan, stack, f_hz, temp_C, *, core=None, mat=None,
                         gap_mm=0.0, t_adh_um=0.0, pcb_bottom_clearance_mm=None,
                         R_turn_dc=None, grid_mm=0.05, mating="catalog", mesh="standard",
                         solver="2d", terminal_feed="ideal", include_top_feed=False):
    """Copper R and regional heat matrices in the application's winding-port order.

    The finite horseshoe model supplies its own foil impedance, heat and DC
    resistance. The annular field and 1D diffusion models replace each
    sheet's minimum (DC) loss for its net current with the
    FDM DC resistance of the actual slit horseshoe. The field solution supplies
    the full excess above this minimum, including loss with zero net current.
    Link-barrel drops enter the circuit *before* solving the current division.
    The legacy 2D ideal-feed solver retains calibrated link barrels.
    The finite horseshoe and coupled models resolve spreading into the contacts
    and use the geometric barrel resistance for both references. With maxwell_top,
    geometric barrel resistance is used for the internal links and terminals,
    fed at the board's top face. Both exclude external pins, jumpers
    and local 3D crowding. Horseshoe and coupled include axial partial inductance.
    Plated resolves the mean and first harmonic of current around a drilled
    wall, its connections through the foil thickness and mutual inductances.
    Rings use annulus DC resistance with ideal interconnects and no taps.
    include_top_feed attaches a second reduction under maxwell_top_board.
    For the plated model a top-fed request also solves the straight boundary
    pins together with the PCB when that fixture is geometrically available.

    The in-memory branch result retains the coupled foil impedance before
    series/parallel reduction, in physical layer order. Each (winding, turn)
    pair runs from junction turn-1 to junction turn. Parallel foils share
    junctions. Z_ohm, dc_ohm and the Hermitian matrices in regions_ohm
    already include the selected feed and link terms. For complex RMS foil
    currents i, the heat in winding w is iᴴ regions_ohm[w] i.

    Where supported, transverse_ohm and transverse_imag_ohm give one
    Hermitian port form per active foil for the Jz component of foil heat.
    This subset of foil_regions_ohm excludes barrels and external pins.
    """
    if not np.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("frequency must be finite and positive")
    if mating not in ("catalog", "ideal"):
        raise ValueError("mating must be 'catalog' or 'ideal'")
    if solver not in ("2d", "layers", "horseshoe", "rings", "coupled", "plated"):
        raise ValueError("Expected 2d, layers, horseshoe, rings, coupled or plated winding-loss solver")
    if solver == "plated" and d.via_drill_mm is None:
        raise ValueError("Coupled foil + plated vias requires drilled vias with a copper wall.")
    if terminal_feed not in ("ideal", "maxwell_top"):
        raise ValueError("terminal_feed must be 'ideal' or 'maxwell_top'")
    if include_top_feed and terminal_feed != "ideal":
        raise ValueError("include_top_feed requires ideal terminals on the base matrix")
    if mesh not in ("standard", "fine"):
        raise ValueError("mesh must be 'standard' or 'fine'")
    rho = pm._rho_cu(temp_C)
    if solver == "rings" and (terminal_feed != "ideal" or include_top_feed):
        raise ValueError("Closed rings use ideal links and have no terminal vias.")
    if solver in ("horseshoe", "coupled", "plated", "rings"):
        if R_turn_dc is not None:
            raise ValueError("The selected solver derives DC resistance from its geometry. Omit R_turn_dc.")
    else:
        if R_turn_dc is None:
            R_turn_dc = pm.turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
        if not np.isfinite(R_turn_dc) or R_turn_dc <= 0:
            raise ValueError("Single-turn DC resistance must be finite and positive.")
    placements, _, meta = pm.assemble_stack3d(d, plan, stack)
    foils, equal_split, loops, link_lengths, terminal_lengths = _winding_network(
        plan, placements, meta["stack_top_z"])
    core = core or pm.CoreDims()
    gap_mm = 0.0 if gap_mm is None else gap_mm
    geometry = build_geometry(d, stack, core, mat, gap_mm, t_adh_um, pcb_bottom_clearance_mm)
    bounds = np.asarray(geometry.foil_z_mm)
    spacer_mm = bounds[:-1, 0] - bounds[1:, 1]
    core_mesh = None
    if solver in ("coupled", "plated", "rings"):
        from planar_magnetics_core_flux import supports_core_flux
        if supports_core_flux(geometry):
            core_mesh = mesh
    if solver in ("rings", "horseshoe"):
        rz = solve_foils(geometry, f_hz, rho * 1e-3, refinement=1. if mesh == "standard" else 1.6,
                         resolve_mirror=solver != "rings", core_mesh=core_mesh)
    lead_fixture = None
    if solver == "plated" and (terminal_feed == "maxwell_top" or include_top_feed):
        from planar_magnetics_lead_field import straight_fixture
        try:
            lead_fixture = straight_fixture(
                d, plan, stack, core, mesh, gap_mm=gap_mm, t_adh_um=t_adh_um,
                pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
        except ValueError as exc:
            lead_error = str(exc)
    if solver == "rings":
        field = rz
        turn_dc = np.asarray(field.dc_resistance_ohm)
        R_turn_dc = float(np.mean(turn_dc))
        desc = "Closed annular foils · ideal connections"
        model_parts = {"kind": desc, "gap_fringing": "axisymmetric",
                       "net_mmf": "axisymmetric core field", "mating": "physical faces"}
    elif solver in ("horseshoe", "coupled", "plated"):
        def sheet_solution(top, boundary=False):
            if solver in ("coupled", "plated"):
                from planar_magnetics_coupled import solve_coupled
                return solve_coupled(d, foils, meta, geometry, f_hz, rho*1e-3, mesh,
                                     top=top, core_mesh=core_mesh, plated=solver == "plated",
                                     lead_fixture=lead_fixture, boundary=boundary)
            from planar_magnetics_sheet_field import solve_horseshoe_foils
            return solve_horseshoe_foils(d, foils, meta, geometry, f_hz, rho*1e-3,
                                          mesh=mesh, top=top, rz=rz)
        field = sheet_solution(terminal_feed == "maxwell_top")
        desc = "Finite horseshoe sheets · coupled in-plane currents · axisymmetric core and gap"
        model_parts = {"kind": "Finite horseshoe sheet estimate", "gap_fringing": "axisymmetric",
                       "net_mmf": "axisymmetric core field", "mating": "physical faces",
                       "barrels": "coupled axial segments with partial inductance",
                       "contacts": "individual rim currents constrained at each tap"}
        turn_dc = np.asarray(field.dc_resistance_ohm)
        R_turn_dc = float(np.mean(turn_dc))   # conventional scalar summary; individual values retained below
    elif solver == "2d":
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
        from planar_magnetics_layer_energy import annular_strip_dimensions
        length_m, width_m = annular_strip_dimensions(
            geometry.foil_inner_mm * 1e-3, geometry.foil_outer_mm * 1e-3)
        ceiling = geometry.plate_z_mm[-1][0]
        floor = geometry.plate_z_mm[0][1]
        field = solve_layer_foils(
            length_m, width_m, (bounds[0, 1] - bounds[0, 0]) * 1e-3,
            spacer_mm * 1e-3, rho * 1e-3, f_hz, core_permeance,
            return_above=[return_path["above"][foil.layer] for foil in foils],
            exterior_m=(max(0., ceiling - bounds[0, 1]) * 1e-3,
                        max(0., bounds[-1, 0] - floor) * 1e-3))
        desc = "Cylindrical 1D coupled foil diffusion · complex parallel sharing · window-energy estimate"
        model_parts = {"kind": "1D coupled foil estimate", "gap_fringing": "omitted",
                       "net_mmf": "core reluctance return approximation", "mating": mating}
    if core_mesh:
        post_gap = geometry.pole_z_mm[1][0] - geometry.pole_z_mm[0][1]
        leg_gap = geometry.leg_z_mm[1][0] - geometry.leg_z_mm[0][1]
        description = "3D core and air potential"
        if solver == "rings":
            description += " · coupled angular return"
        elif solver == "plated":
            description += " · current-dependent mean return"
        model_parts.update(net_mmf=description,
                           gap_fringing=("joint potential in winding window"
                                         if post_gap or leg_gap else "ungapped"),
                           post_gap_mm=post_gap, leg_gap_mm=leg_gap)
    if solver in ("coupled", "plated", "rings"):
        model_parts["core_3d"] = bool(core_mesh)
        if geometry.mu_r == 1.:
            model_parts.update(net_mmf="axisymmetric air field", gap_fringing="air core")
    if solver in ("coupled", "plated"):
        desc = "Coupled foil · " + model_parts["net_mmf"]
        model_parts["kind"] = "Coupled foil"
    if solver == "plated":
        desc = "Coupled foil + plated vias · " + model_parts["net_mmf"]
        model_parts.update(kind="Coupled foil + plated vias",
                           barrels="axial and circumferential thin-wall currents with proximity",
                           contacts="depth-dependent transfer through finite plated rims")
    if solver not in ("horseshoe", "coupled", "plated", "rings"):
        turn_dc = np.full(len(foils), R_turn_dc)
    common = {
        "_winding_design": pm._winding_design(d, plan, stack, core, gap_mm, t_adh_um,
                                              mat, pcb_bottom_clearance_mm),
        "solver": solver,
        "active_layer_indices": [foil.layer for foil in foils],
        "spacer_layer_pairs": [[upper.layer, lower.layer] for upper, lower in zip(foils, foils[1:])],
        "spacer_thickness_mm": spacer_mm.tolist(),
        "turns": {w.name: w.turns for w in plan.windings},
        "f_hz": f_hz, "temp_C": temp_C, "delta_mm": pm.skin_depth_mm(f_hz, temp_C),
        "R_turn_dc": R_turn_dc, "rule": "field", "mmf_return": None,
        "mesh_shape": list(field.mesh_shape) if solver != "layers" else [],
        "mesh": mesh if solver != "layers" else None,
        "model_parts": {**model_parts, "mu_r": geometry.mu_r, "material_assumed": mat is None},
        "model": desc, "note": "Positive winding current enters IN. Each diagonal is the other-ports-open condition.",
    }

    if solver in ("horseshoe", "coupled", "plated"):
        common["foil_dc_ohm"] = turn_dc.tolist()

    def reduce(feed, boundary=False):
        rate = pm._link_via_ohm_per_mm(d, meta["via_cyl_r"], temp_C,
                                      apply_entry_factor=(feed == "ideal" and solver == "2d"))
        if solver == "rings":
            rate = 0.
        selected = field
        if boundary:
            selected = sheet_solution(True, boundary=True)
        elif solver in ("horseshoe", "coupled", "plated") and feed != terminal_feed:
            selected = sheet_solution(True)
        reduced = _reduce_foil_network(selected, foils, plan, turn_dc, f_hz, equal_split,
                                       loops, link_lengths, terminal_lengths, rate, feed)
        if getattr(selected, "transverse_modes", None) is not None:
            reduced["model_parts"] = dict(common["model_parts"],
                                          transverse_modes=tuple(selected.transverse_modes))
        # Attach the caution after feed selection. A plated top-feed solve
        # must not inherit the ideal-terminal warning from its parent.
        warning = pm.field_model_warning(solver, t_adh_um, feed)
        if solver == "coupled" and not core_mesh:
            warning = ""  # no angular return term in the axisymmetric fallback
        return {**common, **reduced, "model_warning": warning}

    report = reduce(terminal_feed)
    if include_top_feed and terminal_feed == "ideal":
        report["maxwell_top_board"] = reduce("maxwell_top")
    if solver == "plated" and (terminal_feed == "maxwell_top" or include_top_feed):
        pcb = report.get("maxwell_top_board", report)
        if lead_fixture is None:
            pcb["maxwell_boundary"] = {"unavailable": lead_error}
        else:
            boundary = reduce("maxwell_top", boundary=True)
            _split_fixture(boundary)
            pcb["maxwell_boundary"] = boundary
    return report


def _split_fixture(boundary):
    """Provide board-only heating at the solved boundary drive.

    A subset of the heat has no independent port voltage. Keep its complex
    quadratic form and the board-only DC heat without assigning any part of
    the inductance to it. The DC solution includes current redistribution
    between terminal clusters and the solid pins.
    """
    names = boundary["names"]
    board = {k: boundary[k] for k in ("names", "turns", "temp_C", "f_hz", "solver", "mesh",
                                       "sheet_current_real", "sheet_current_imag")}
    if "transverse_ohm" in boundary:
        # A board-only loss report removes pin heat but keeps the current
        # distribution from the boundary solution, including foil Jz.
        for k in ("transverse_ohm", "transverse_imag_ohm", "transverse_owners",
                  "active_layer_indices", "model_parts"):
            board[k] = boundary[k]
    board["R_dc_ohm"] = {n: boundary["R_dc_ohm"][n]-boundary["fixture_R_dc_ohm"][n]
                        for n in names}
    for key, total in (("regions_ohm", "R_ohm"), ("regions_imag_ohm", "R_imag_ohm")):
        heat = {n: np.asarray(boundary[key][n]) - boundary["fixture_"+key][n] for n in names}
        board[key] = {n: mat.tolist() for n, mat in heat.items()}
        board[total] = sum(heat.values()).tolist()
    boundary.update(board=board, terminal_feed="maxwell_boundary",
                    fixture_note="Straight solid pins coupled to plated holes and sheets. "
                                 "Includes skin and first angular proximity modes. "
                                 "Omits higher harmonics and side-wall images.")


def _reduce_foil_network(field, foils, plan, turn_dc, f_hz, equal_split, loops,
                         link_lengths, terminal_lengths, barrel_rate, terminal_feed):
    link = {name: length * barrel_rate for name, length in link_lengths.items()}
    terminal = {name: length * barrel_rate for name, length in terminal_lengths.items()}
    via_total = sum(link.values())
    top_fed = terminal_feed == "maxwell_top"
    if top_fed:
        via_total = via_total + sum(terminal.values())
    # Horseshoe impedance already includes the vertical conductors.
    if hasattr(field, "barrel_grams"):
        via_total = 0.
        link = {name: field.barrel_grams.get((name, False), np.zeros_like(field.impedance))
                for name in link}
        terminal = {name: field.barrel_grams.get((name, True), np.zeros_like(field.impedance))
                    for name in terminal}
    foil_dc = np.diag(turn_dc)
    shape_delta = turn_dc - np.asarray(field.dc_resistance_ohm)
    branch_z = field.impedance + np.diag(shape_delta) + via_total
    currents = _port_currents(branch_z, equal_split, loops)
    port_z = equal_split.T @ branch_z @ currents
    dc_z = getattr(field, "dc_network", foil_dc + via_total)
    dc_currents = _port_currents(dc_z, equal_split, loops)
    dc = np.diag(equal_split.T @ dc_z @ dc_currents)

    # Apply the contacted-turn DC correction in the foil basis so a shunt
    # changing the current from one turn to the next also changes its heat.
    foil_regions = field.region_resistance.copy()
    indices = np.arange(len(foils))
    foil_regions[indices, indices, indices] += shape_delta
    foil_grams = currents.conj().T @ foil_regions @ currents
    foil_owner = np.array([foil.winding for foil in foils])
    names = tuple(w.name for w in plan.windings)
    link_grams = {name: currents.conj().T @ matrix @ currents for name, matrix in link.items()}
    terminal_grams = {name: currents.conj().T @ matrix @ currents for name, matrix in terminal.items()} if top_fed else {}
    via_grams = {name: link_grams[name] + terminal_grams.get(name, 0.) for name in names}
    # Retain the imaginary skew terms for region heat under arbitrary phase
    # differences. They cancel in the sum over the whole reciprocal device.
    branch_regions, regions = {}, {}
    fixture = getattr(field, "fixture_grams", None)
    for name in names:
        branch_heat = foil_regions[foil_owner == name].sum(axis=0) + link[name]
        if top_fed:
            branch_heat += terminal[name]
        if fixture is not None:
            branch_heat += fixture[name]
        branch_regions[name] = (branch_heat + branch_heat.conj().T) * 0.5
        heat = currents.conj().T @ branch_regions[name] @ currents
        regions[name] = (heat + heat.conj().T) * 0.5
    total_r = sum(regions.values()).real
    # L is a field-model diagnostic. Studio's main inductance model is separate.
    inductance = (port_z.imag + port_z.imag.T) / (4 * np.pi * f_hz)
    spacer_grams = currents.conj().T @ field.spacer_inductance_H @ currents
    report = {
        "branch": {
            "Z_ohm": branch_z, "dc_ohm": dc_z, "regions_ohm": branch_regions,
            "turns": tuple((foil.winding, foil.turn) for foil in foils),
            "layer_indices": tuple(foil.layer for foil in foils),
        },
        "terminal_feed": terminal_feed,
        "barrel_ohm_per_mm": barrel_rate,
        "L_field_H": inductance.tolist(),
        "sheet_current_real": currents.real.tolist(), "sheet_current_imag": currents.imag.tolist(),
        "names": names, "R_ohm": total_r.tolist(),
        "regions_ohm": {key: val.real.tolist() for key, val in regions.items()},
        "regions_imag_ohm": {key: val.imag.tolist() for key, val in regions.items()},
        "foil_regions_ohm": foil_grams.real.tolist(), "foil_regions_imag_ohm": foil_grams.imag.tolist(),
        "via_regions_ohm": {name: matrix.real.tolist() for name, matrix in via_grams.items()},
        "via_regions_imag_ohm": {name: matrix.imag.tolist() for name, matrix in via_grams.items()},
        "spacer_L_H": spacer_grams.real.tolist(), "spacer_L_imag_H": spacer_grams.imag.tolist(),
        "R_dc_ohm": dict(zip(names, dc.tolist())),
        "Fr_alone": dict(zip(names, (np.diag(total_r) / dc).tolist())),
    }
    if getattr(field, "transverse_grams", None) is not None:
        # Project the same branch solution as the foil regions, including
        # circulating currents in parallel paths and complex mutual terms.
        raw = field.transverse_grams
        transverse = currents.conj().T @ raw @ currents
        transverse = 0.5 * (transverse + transverse.conj().swapaxes(-1, -2))
        report["branch"]["transverse_ohm"] = raw
        report["transverse_owners"] = foil_owner.tolist()
        report["transverse_ohm"] = transverse.real.tolist()
        report["transverse_imag_ohm"] = transverse.imag.tolist()
    if hasattr(field, "sheet_zones"):
        report["branch"]["sheet_zones_ohm"] = field.sheet_zones
        if field.barrel_gaps is not None:
            report["branch"]["between_levels_ohm"] = field.barrel_gaps
        # Transform each regional Joule functional with the same AC branch
        # currents as the terminal model. The mirror samples overlap the slices.
        zones = {name: currents.conj().T @ grams @ currents for name, grams in field.sheet_zones.items()}
        report["sheet_zones_ohm"] = {name: grams.real.tolist() for name, grams in zones.items()}
        report["sheet_zones_imag_ohm"] = {name: grams.imag.tolist() for name, grams in zones.items()}
    if top_fed:
        for key, grams in (("link_via", link_grams), ("terminal_via", terminal_grams)):
            report[key + "_regions_ohm"] = {name: mat.real.tolist() for name, mat in grams.items()}
            report[key + "_regions_imag_ohm"] = {name: mat.imag.tolist() for name, mat in grams.items()}
    if fixture is not None:
        grams = {name: currents.conj().T @ fixture[name] @ currents for name in names}
        report["fixture_regions_ohm"] = {name: mat.real.tolist() for name, mat in grams.items()}
        report["fixture_regions_imag_ohm"] = {name: mat.imag.tolist() for name, mat in grams.items()}
        # A self-drive summary only. The full forms above include induced lead heat.
        report["fixture_R_ohm"] = {name: float(grams[name][i, i].real) for i, name in enumerate(names)}
        report["fixture_R_dc_ohm"] = {
            name: float(dc_currents[:, i] @ field.fixture_dc_grams[name] @ dc_currents[:, i])
            for i, name in enumerate(names)}
        report["branch"]["fixture_regions_ohm"] = fixture
    if hasattr(field, "foil_inductance_H"):
        internal = currents.conj().T @ field.foil_inductance_H @ currents
        report["foil_L_H"] = internal.real.tolist()
        report["foil_L_imag_H"] = internal.imag.tolist()
    return report
