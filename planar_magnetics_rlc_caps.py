"""Layer capacitance for isolated, distributed winding models.

The layer matrix retains every foil, including layers in one winding. Its
floating core and the solver reference each have a single potential over
all azimuths. Segmentation uses piecewise linear foil voltage and uniform
capacitance per azimuth. Thus a single turn can have capacitive current to
one end of a floating core and back from the other end.
"""
from dataclasses import replace
from pathlib import Path

import numpy as np

import planar_magnetics_toolkit as pm


def _isolated(matrix):
    """Append the solver reference to a Maxwell matrix and leave it floating.

    Rows belonging to named grounds have already been dropped. This ties
    them to the far reference. Reconstruct that single node from the row
    sums, retaining even indirect paths between layers. Only roundoff in
    the row sums of text exports is allowed below zero.
    """
    c = np.asarray(matrix)
    if c.ndim != 2 or not c.size or c.shape[0] != c.shape[1] or c.dtype.kind not in "fiu":
        raise ValueError("Expected a square, real layer capacitance matrix.")
    c = np.asarray(c, dtype=float)
    if not np.isfinite(c).all() or not np.allclose(c, c.T, atol=0., rtol=1e-10):
        raise ValueError("Layer capacitance must be finite and symmetric.")
    c = .5 * (c + c.T)
    self_c = c.diagonal().copy()
    shunts = c.sum(axis=1)
    if (shunts < -1e-6 * self_c).any() or (self_c < 0).any():
        raise ValueError("The layer matrix has negative capacitance to the reference.")
    np.fill_diagonal(c, 0.)
    if (c > 0).any():
        raise ValueError("Expected nonpositive off-diagonal entries in the layer Maxwell matrix.")
    shunts[shunts < 32 * np.finfo(float).eps * self_c] = 0.
    np.fill_diagonal(c, shunts - c.sum(axis=1))
    if shunts.any():
        c = np.block([[c, -shunts[:, None]], [-shunts[None, :], np.array([[shunts.sum()]])]])
    return c


def _eliminate(c, n):
    """Schur reduction with zero net external current on each extra node."""
    value = c[:n, :n]
    if len(c) > n:
        cross = c[:n, n:]
        # An isolated conductor with no paths can have arbitrary potential.
        value = value - cross @ np.linalg.pinv(c[n:, n:]) @ cross.T
    result = .5 * (value + value.T)
    # Remove roundoff on the common potential mode.
    result -= np.diag(result.sum(axis=1))
    return result


def layer_network(d, plan, stack, core, *, gap_mm=0., t_adh_um=0.,
                  pcb_bottom_clearance_mm=None, path=None, unit=None):
    """Obtain layer coefficients in farads from geometry or a Q3D layer file.

    C_F is the lossless layer matrix with the core and reference floated.
    raw_C_F and raw_board_F retain those nodes for distributed_capacitance.
    Q3D files require a C Units header or an explicit unit. Matching the
    electrical layer labels does not verify mechanical geometry or materials.
    """
    pm.validate_center_gap(core, gap_mm)
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("Adhesive thickness must be finite and nonnegative.")
    foils = sorted(pm.assemble_stack3d(d, plan, stack)[0], key=lambda p: p.layer)
    layers = tuple(p.layer for p in foils)
    n = len(layers)
    room = core.window_total_nom - stack.total_thickness_mm()
    bottom = room/2 if pcb_bottom_clearance_mm is None else pcb_bottom_clearance_mm
    if not np.isfinite(bottom) or not -1e-9 <= bottom <= room + 1e-9:
        raise ValueError("Stack and bottom clearance must fit in the nominal core window.")
    if path is None:
        # A bondline lifts the upper plate. The center-post recess does
        # not change the separation of the plates in the edge estimate.
        if t_adh_um:
            core = replace(core, window_nom=core.window_nom + t_adh_um*1e-3 / core.wound_halves)
        est = pm.layer_capacitance_matrix(d, plan, stack, core=core,
                                          pcb_bottom_clearance_mm=bottom)
        raw = _isolated(est["C_pF"] * 1e-12)
        # Only the fraction of face capacitance whose energy is inside
        # the board has board loss. Edges to the core are in air.
        board = raw.copy()
        for i, layer in enumerate(layers):
            air = est["strays"]["core_air_pF"][layer + 1] * 1e-12
            board[i, i] -= air
            board[n, n] -= air
            board[i, n] += air
            board[n, i] += air
        source = "Studio layer estimate"
        note = ("Adjacent layers, one intervening foil and a floating core. "
                "Board loss excludes the air contribution. The core edge estimate omits post recesses.")
    else:
        data = pm.read_capacitance_matrix(path, unit=unit)
        if data["unit_from"] == "assumed":
            raise ValueError("Specify the capacitance unit or include a C Units line in the layer file.")
        # Reuse Studio's stack and net validation, but keep the full layer
        # matrix, not the much smaller terminal reduction.
        checked = pm.reduce_layer_capacitance(data["names"], data["C_pF"], d, plan, stack)
        names = [p["net"] for p in checked["layers"]]
        if checked["core"]:
            names.extend(checked["core"]["nets"])
        order = [data["names"].index(name) for name in names]
        raw = _isolated(data["C_pF"][np.ix_(order, order)] * 1e-12)
        board = raw
        label = "Studio analytic expectation" if data["origin"] == "expected" else "Q3D layer file"
        source = f"{label} · {Path(path).name} ({data['unit']})"
        note = ("Core nets and the common reference float. The file has no air energy split, "
                "so the board loss tangent applies to all paths. Check geometry and materials.")
        if checked["unchecked_names"]:
            note += " Some net names identify only the layer number."
    # Positive current travels clockwise for the canonical PCB. The
    # mirrored PCB reverses that sense and the relative slit angles.
    return {"C_F": _eliminate(raw, n), "raw_C_F": raw, "raw_board_F": board,
            "turn_offsets": tuple(plan.chi_sign * p.rot_deg/360. for p in foils),
            "layer_indices": layers, "source": source, "note": note,
            "tan_delta": float(stack.tan_d)}


def _overlap(sections, shift):
    """Integral of the products of two foils' linear shape functions.

    At fraction y of the upper foil, the lower has progressed y + shift,
    wrapped at its slit. Split at both sets of segment boundaries, then
    integrate quadratics exactly with two Gauss points on each interval.
    """
    knots = np.linspace(0., 1., sections+1)
    bounds = np.unique(np.r_[knots, (knots[:-1] - shift) % 1.])
    half = np.diff(bounds)/2
    middle = bounds[:-1] + half
    y = np.r_[middle - half/np.sqrt(3.), middle + half/np.sqrt(3.)]
    weights = np.tile(half, 2)

    def shape(x):
        t = sections * x
        left = np.minimum(t.astype(int), sections-1)
        return ((left, 1-(t-left)), (left+1, t-left))

    overlap = np.zeros((sections+1, sections+1))
    for i, a in shape(y):
        for j, b in shape((y + shift) % 1.):
            np.add.at(overlap, (i, j), weights*a*b)
    return overlap


def distributed_capacitance(network, sections):
    """Return C_F, D_F for admittance omega*(D_F + j*C_F), in farads.

    Each foil occupies sections+1 consecutive nodes from IN to OUT, before
    connecting the foil ends. The nodal forms store nonnegative energy
    and dissipate nonnegative power. A consistent linear interpolation
    can give positive off-diagonals even with positive physical capacitors.

    Supply layer_network's result, or a bare Maxwell matrix as C_F with
    optional tan_delta and turn_offsets (slit positions in turns).
    """
    if (not isinstance(sections, (int, np.integer)) or isinstance(sections, bool)
            or sections < 1):
        raise ValueError("The number of foil sections must be a positive integer.")
    tangent = network.get("tan_delta", 0.)
    if not np.isfinite(tangent) or tangent < 0:
        raise ValueError("The dielectric loss tangent must be finite and nonnegative.")
    if "raw_C_F" in network:
        n = len(network["layer_indices"])
        c, board = network["raw_C_F"], network["raw_board_F"]
    else:
        c = board = _isolated(network["C_F"])
        n = len(network["C_F"])
    offsets = np.asarray(network.get("turn_offsets", np.zeros(n)))
    if offsets.shape != (n,) or not np.isfinite(offsets).all():
        raise ValueError("Supply one finite slit angle per foil.")
    y = c - 1j*tangent*board
    mass = _overlap(sections, 0.)
    mean = mass.sum(axis=0)
    # Only the mean potential couples each foil to an equipotential
    # conductor. Condense the core and reference in that subspace alone.
    reduced = _eliminate(y, n)
    result = np.kron(reduced - y[:n, :n], np.outer(mean, mean))
    blocks = result.reshape(n, sections+1, n, sections+1)
    for i in range(n):
        blocks[i, :, i, :] += y[i, i] * mass
        for j in range(i+1, n):
            if y[i, j]:
                shift = (offsets[j] - offsets[i]) % 1.
                product = _overlap(sections, shift) if shift else mass
                blocks[i, :, j, :] += y[i, j] * product
                blocks[j, :, i, :] += y[i, j] * product.T
    result = .5 * (result + result.T)
    return {"C_F": result.real, "D_F": -result.imag}
