"""Conserving current bases on the actual slit copper contour.

Horizontal and vertical bonds of the Cartesian sheet have unit conductance for a
unit sheet conductance. Contact disks are ideal electrodes on the barrel outer
rim. Their interiors carry no sheet current. The DC solution and every test
current satisfy Kirchhoff's law on every other copper node.
"""
from dataclasses import fields
from functools import lru_cache

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

import planar_magnetics_toolkit as pm


def _outer_radius(d):
    # Both the circular body and the rounded ends must fit for any layer angle.
    return max(d.r_out_win, pm.via_ring_r(d) + d.r_cap)


def sheet_pitch_mm(d, mesh="standard"):
    """Target multiple cells across the narrowest slit, hole, and foil width."""
    if mesh not in ("standard", "fine"):
        raise ValueError("Unknown XY sheet mesh.")
    diameter = 2 * _outer_radius(d)
    hole_radius = 0.85 * d.r_cap if d.via_drill_mm is None else d.via_drill_mm / 2
    pitch = min(diameter / 128, 0.85 * hole_radius, 1.6 * d.half_slit,
                (d.r_out_win - d.r_in_win) / 8)
    return pitch if mesh == "standard" else pitch / 1.4


def _contact_currents(mask, electrode, n_sites, pitch_m):
    """Unit transport plus independent transfer modes within each pad."""
    active = mask & (electrode < 0)
    flat = np.flatnonzero(active)
    node_id = np.full(mask.shape, -1, dtype=int)
    node_id.flat[flat] = np.arange(len(flat))
    row = []
    col = []
    coeff = []
    rhs = np.zeros((len(flat), n_sites))
    degree = np.zeros(len(flat))
    # The grid is padded with insulating cells on all sides.
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        neighbor = flat + dy * mask.shape[1] + dx
        degree += mask.flat[neighbor]
        interior = active.flat[neighbor]
        active_rows = np.flatnonzero(interior)
        row.append(active_rows)
        col.append(node_id.flat[neighbor[interior]])
        coeff.append(-np.ones(len(active_rows)))
        contacts = electrode.flat[neighbor] >= 0
        rhs[np.flatnonzero(contacts), electrode.flat[neighbor[contacts]]] += 1
    row.append(np.arange(len(flat)))
    col.append(row[-1])
    coeff.append(degree)
    laplace = coo_matrix((np.concatenate(coeff), (np.concatenate(row), np.concatenate(col))),
                         shape=(len(flat), len(flat))).tocsc()
    potential = np.zeros((*mask.shape, n_sites))
    potential.reshape(-1, n_sites)[flat] = splu(laplace).solve(rhs)
    contacts = electrode >= 0
    potential[contacts] = np.eye(n_sites)[electrode[contacts]]
    # Unit square-sheet bond currents; the two trailing edge families are empty.
    dx = np.zeros_like(potential)
    dy = np.zeros_like(potential)
    dx[:, :-1] = (potential[:, :-1] - potential[:, 1:]) * (mask[:, :-1] & mask[:, 1:])[..., None]
    dy[:-1] = (potential[:-1] - potential[1:]) * (mask[:-1] & mask[1:])[..., None]
    # G_ij from the Dirichlet energy at unit contact voltages. Use the contact
    # voltages that produce the specified transfers, leaving other contacts open.
    g = dx.reshape(-1, n_sites).T @ dx.reshape(-1, n_sites)
    g += dy.reshape(-1, n_sites).T @ dy.reshape(-1, n_sites)
    n = n_sites // 2
    volts = np.zeros((n_sites, n_sites - 1))
    # Equal injections define the transport coordinate only. Independent
    # transfers below redistribute current in the coupled barrel solve.
    drive = np.r_[np.ones(n), -np.ones(n)] / n
    volts[:-1, 0] = np.linalg.solve(g[:-1, :-1], drive[:-1])
    if n > 1:
        transfers = []
        for start in (0, n):
            for j in range(start + 1, start + n):
                transfer = np.zeros(n_sites)
                transfer[j] = 1
                transfer[start] = -1
                transfers.append(transfer[:-1])
        # Last contact is voltage reference; each prescribed column sums to zero.
        volts[:-1, 1:] = np.linalg.solve(g[:-1, :-1], np.asarray(transfers).T)
    return dx @ (volts / pitch_m), dy @ (volts / pitch_m)


def _loop_streams(d, sx, sy, cells, pitch_mm, enriched, coupled=False):
    """Finite radial/angular body modes and localized modes at each root and pad.

    A scalar stream function lives on each complete elementary loop (plaquette).
    Extending it by zero outside the sheet makes its discrete curl an exactly
    divergence-free bond current, even along the slit and drilled electrodes.
    """
    r = np.hypot(sx, sy)
    # Smooth the approach to every insulating wall. A stream on a plaquette
    # touching the wall may be nonzero; the loop's return edge follows the wall.
    distance = distance_transform_edt(cells) * pitch_mm
    width = d.r_out_win - d.r_in_win
    u = np.clip((r - d.r_in_win) / width, 0, 1)
    angle = np.arctan2(sx, sy)
    streams = []
    for order in range(1, 5 if enriched else 4):
        radial = np.sin(order * np.pi * u)
        # The sine already goes linearly to zero at each radial edge. Limit its
        # magnitude near the slit and holes, retaining edge-parallel currents.
        radial = np.sign(radial) * np.minimum(np.abs(radial), order * np.pi * distance / width)
        streams.append(radial)
        if order <= 3:
            streams.extend((radial * np.cos(angle), radial * np.sin(angle)))
        if order <= (3 if enriched else 2):
            streams.extend((radial * np.cos(2 * angle), radial * np.sin(2 * angle)))
        if order <= (2 if enriched else 1):
            streams.extend((radial * np.cos(3 * angle), radial * np.sin(3 * angle)))
    if coupled:
        # Resolve current return near the two radial edges and its angular
        # modulation by the two legs. Stream functions vanish on the slit.
        for edge in (r-d.r_in_win, d.r_out_win-r):
            for scale in (pitch_mm, max(2*pitch_mm, width/8)):
                wall = np.maximum(0.,edge)
                envelope = np.exp(-wall/scale)*np.minimum(wall, distance)/scale
                streams.extend([envelope, envelope*np.cos(2*angle), envelope*np.sin(2*angle)])
    for sign in (-1, 1):
        # Centers in the two broad pad transitions and in the narrower ends.
        # The scales are set by actual foil and pad dimensions.
        cx = sign * (d.half_slit + d.r_cap)
        for cy, sigma in ((d.r_out_win - 0.45 * width, width / 2),
                          (d.r_out_win, d.r_cap),
                          (d.y_tab_top - d.r_cap, d.r_cap)):
            gauss = np.exp(-((sx - cx) ** 2 + (sy - cy) ** 2) / (2 * sigma**2))
            local = gauss * np.minimum(distance / sigma, 1)
            streams.append(local)
            if enriched and cy == d.r_out_win:
                streams.extend((local * (sx - cx) / sigma, local * (sy - cy) / sigma))
    return streams


def _rim_streams(mask, electrode, count, cells, pitch_mm, radius):
    """Two collective closed circulation modes enclosing the holes of each pad.

    Interior curls alone have zero stream function inside every bore, which
    removes this independent class of loop. A constant stream over the
    plaquettes incident on a rim cancels all currents inside that electrode.
    """
    full = mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:]
    streams = []
    for start in (0, count):
        rim = np.zeros_like(cells)
        for hole in range(start, start + count):
            contact = electrode == hole
            incident = (contact[:-1, :-1] | contact[1:, :-1]
                        | contact[:-1, 1:] | contact[1:, 1:])
            # A rim merged with an outside wall has no independently
            # resolvable closed path on this grid.
            if not np.any(incident & ~full):
                rim |= incident
        if not rim.any():
            continue
        others = ~(cells | rim)
        to_rim = distance_transform_edt(~rim) * pitch_mm
        to_other = distance_transform_edt(~others) * pitch_mm
        local = np.exp(-0.5 * (to_rim / radius)**2)
        streams.append(local * to_other / (to_rim + to_other))
    return streams


@lru_cache(maxsize=2)
def _basis(geometry, rot_deg, pitch_mm, chi, enriched, coupled=False):
    d = pm.Derived(*geometry)
    n = int(np.ceil(_outer_radius(d) / pitch_mm)) + 2
    if 2 * n + 1 > 337:
        raise ValueError("The XY mesh needed to resolve the slit and barrel rims exceeds "
                         "337 nodes across. Use the axisymmetric field model for this geometry.")
    coords = np.arange(-n, n + 1) * pitch_mm
    polygon = pm._rot2d(pm.build_outline(d, max_sagitta_mm=pitch_mm / 25), rot_deg)
    mask = pm._polygon_grid_mask(polygon, coords, coords)
    x, y = np.meshgrid(coords, coords)
    pitch_angle = pm.via_pitch_deg(d)
    # IN is clockwise of the slit for the CW drawing; a CCW drawing reverses
    # this order on every sheet, preserving a common winding magnetic sense.
    holes = []
    for side in (-chi, chi):
        holes.extend(pm._site_barrels(d, rot_deg + 90 + side * pitch_angle))
    electrode = np.full(mask.shape, -1, dtype=int)
    for i, (cx, cy, radius) in enumerate(holes):
        disk = mask & ((x - cx)**2 + (y - cy)**2 <= radius**2)
        if not disk.any() or (electrode[disk] >= 0).any():
            raise ValueError("Distinct terminal barrel rims are unresolved on the XY mesh.")
        electrode[disk] = i
    pitch_m = pitch_mm / 1000
    tx, ty = _contact_currents(mask, electrode, len(holes), pitch_m)
    active = mask & (electrode < 0)
    cells = active[:-1, :-1] & active[1:, :-1] & active[:-1, 1:] & active[1:, 1:]
    x = x[:-1, :-1] + pitch_mm / 2
    y = y[:-1, :-1] + pitch_mm / 2
    a = np.deg2rad(rot_deg)
    sx = np.cos(a) * x + np.sin(a) * y
    sy = -np.sin(a) * x + np.cos(a) * y
    streams = _loop_streams(d, sx, sy, cells, pitch_mm, enriched, coupled)
    if d.via_drill_mm is not None:
        streams.extend(_rim_streams(mask, electrode, len(holes) // 2, cells, pitch_mm, d.r_cap))
    k_transport = tx.shape[-1]
    jx = np.zeros((*mask.shape, k_transport + len(streams)), dtype=np.float32)
    jy = np.zeros_like(jx)
    jx[..., :k_transport] = tx
    jy[..., :k_transport] = ty
    retained = k_transport
    for stream in streams:
        norm = np.max(np.abs(stream))
        if norm < 1e-9:
            continue
        flow = stream / (norm * pitch_m)
        # Counterclockwise loop: +x on bottom, +y on right, -x on top,
        # -y on left. Adjacent plaquettes cancel on their shared edge.
        jx[:-1, :-1, retained] += flow
        jx[1:, :-1, retained] -= flow
        jy[:-1, 1:, retained] += flow
        jy[:-1, :-1, retained] -= flow
        retained += 1
    for array in (coords, jx, jy):
        array.flags.writeable = False
    return coords, jx[..., :retained], jy[..., :retained]


def sheet_basis(d, foil, pitch_mm, *, chirality=1, enriched=None, coupled=False):
    """Return coords_mm and Jx/Jy[ny,nx,mode] in A/m per unit coefficient.

    Jx is located half a pitch right of its indexed grid node, Jy half a pitch
    above. Mode 0 carries one ampere through the winding. Other modes transfer
    current between barrels at a common pad or circulate strictly within copper.
    The fine mesh adds radial, angular and terminal-root modes. An explicit
    enriched flag permits a fixed-grid test of the modal approximation.
    """
    if not np.isfinite(pitch_mm) or pitch_mm <= 0 or chirality not in (-1, 1):
        raise ValueError("XY pitch must be positive and chirality must be +1 or -1.")
    geom = tuple(getattr(d, f.name) for f in fields(d))
    if enriched is None:
        enriched = pitch_mm < sheet_pitch_mm(d, "standard") * (1 - 1e-8)
    return _basis(geom, float(foil.rot_deg) % 360, float(pitch_mm), chirality, enriched, coupled)
