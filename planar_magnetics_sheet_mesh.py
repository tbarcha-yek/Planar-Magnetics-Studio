"""Conserving current bases on the actual slit copper contour.

Horizontal and vertical bonds of the Cartesian sheet have unit conductance for a
unit sheet conductance. For coupled plated holes, the boundary voltage can vary
around each rim. The interiors carry no sheet current. The DC solution and
every test current satisfy Kirchhoff's law on every other copper node.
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


def _rim_values(flat, dx, dy, coords, holes):
    """Evaluate the first angular harmonic at each crossing of a circular rim.

    The step (dx,dy) goes from the exterior node to its neighbor in the
    hole. The potential belongs to this *bond's* intersection with the rim.
    Different bonds meeting the same grid node inside a bore need separate
    voltages, even for a hole represented by only one node.
    """
    y, x = np.divmod(flat, len(coords))
    cx, cy, radius = holes.T
    if dx:
        s = np.clip((coords[y]-cy)/radius, -1., 1.)
        c = -dx * np.sqrt(1.-s*s)
    else:
        c = np.clip((coords[x]-cx)/radius, -1., 1.)
        s = -dy * np.sqrt(1.-c*c)
    return np.sqrt(2.) * np.column_stack((c, s))


def _contact_currents(mask, electrode, n_sites, pitch_m, coords=None, holes=None):
    """Unit transport, transfers within a pad and optional angular rim modes.

    Use one factorization for all rim voltages. Green's identity on this
    resistor graph makes the Gram matrix of bond currents the map from
    prescribed voltage coefficients to outward current moments at the rims.
    """
    active = mask & (electrode < 0)
    flat = np.flatnonzero(active)
    node_id = np.full(mask.shape, -1, dtype=int)
    node_id.flat[flat] = np.arange(len(flat))
    row = []
    col = []
    coeff = []
    n_volt = n_sites if holes is None else 3*n_sites
    rhs = np.zeros((len(flat), n_volt))
    boundary = []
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
        rows = np.flatnonzero(contacts)
        ids = electrode.flat[neighbor[contacts]]
        rhs[rows, ids] += 1
        if holes is not None:
            nodes = flat[rows]
            cols = n_sites + 2*ids[:, None] + np.arange(2)
            weights = _rim_values(nodes, dx, dy, coords, holes[ids])
            rhs[rows[:, None], cols] += weights
            # Bond index is its left or lower node. Current is positive
            # rightward or upward, hence the minus sign for a positive step.
            boundary.append((dx != 0, np.minimum(nodes, neighbor[rows]),
                             cols, -(dx+dy)*weights))
    row.append(np.arange(len(flat)))
    col.append(row[-1])
    coeff.append(degree)
    laplace = coo_matrix((np.concatenate(coeff), (np.concatenate(row), np.concatenate(col))),
                         shape=(len(flat), len(flat))).tocsc()
    potential = np.zeros((*mask.shape, n_volt))
    potential.reshape(-1, n_volt)[flat] = splu(laplace).solve(rhs)
    contacts = electrode >= 0
    potential[contacts] = np.eye(n_sites, n_volt)[electrode[contacts]]
    # Unit square-sheet bond currents; the two trailing edge families are empty.
    dx = np.zeros_like(potential)
    dy = np.zeros_like(potential)
    dx[:, :-1] = (potential[:, :-1] - potential[:, 1:]) * (mask[:, :-1] & mask[:, 1:])[..., None]
    dy[:-1] = (potential[:-1] - potential[1:]) * (mask[:-1] & mask[1:])[..., None]
    for horizontal, indices, cols, values in boundary:
        bonds = (dx if horizontal else dy).reshape(-1, n_volt)
        bonds[indices[:, None], cols] += values
    # G_ij from the Dirichlet energy at unit contact voltages. Use the contact
    # voltages that produce the specified transfers, leaving other contacts open.
    g = dx.reshape(-1, n_volt).T @ dx.reshape(-1, n_volt)
    g += dy.reshape(-1, n_volt).T @ dy.reshape(-1, n_volt)
    n = n_sites // 2
    volts = np.zeros((n_volt, n_sites - 1))
    free = slice(0, n_sites-1)  # last mean voltage is the reference
    # Equal injections define the transport coordinate only. Independent
    # transfers below redistribute current in the coupled barrel solve.
    drive = np.zeros((n_sites, n_sites-1))
    drive[:, 0] = np.r_[np.ones(n), -np.ones(n)] / n
    for end in (0, 1):
        cols = slice(1+end*(n-1), 1+(end+1)*(n-1))
        drive[end*n, cols] = -1.
        drive[end*n+1:(end+1)*n, cols] = np.eye(n-1)
    volts[free] = np.linalg.solve(g[free, free], drive[free])
    moments = None
    if holes is not None:
        # Cancel the net current into every barrel before orthonormalizing
        # the angular fields. These columns redistribute current around a
        # rim while leaving all transport and contact-transfer DOFs intact.
        neutral = np.eye(n_volt)[:, n_sites:]
        neutral[free] = -np.linalg.solve(g[free, free], g[free, n_sites:])
        energy = neutral.T @ g @ neutral
        values, basis = np.linalg.eigh((energy+energy.T)/2)
        keep = values > np.finfo(float).eps * n_volt * np.linalg.norm(g, np.inf)
        angular = neutral @ (basis[:, keep] / np.sqrt(values[keep]))
        volts = np.column_stack((volts, angular))
        flux = g @ volts
        # Use prescribed net currents exactly, including structural zeros.
        flux[:n_sites] = 0.
        flux[:n_sites, :n_sites-1] = drive
        moments = np.concatenate((flux[:n_sites, None, :],
                                  flux[n_sites:].reshape(n_sites, 2, -1)), axis=1)
    return dx @ (volts / pitch_m), dy @ (volts / pitch_m), moments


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


def _field_streams(d, sx, sy, cells):
    """Current modes from normal flux through the perforated copper.

    On a unit-resistance sheet each plaquette emf drives a stream through
    the discrete Poisson operator curl.T @ curl. Solve for elementary
    piecewise flux patterns over the extended tips, roots and foil body.
    This separates the footprint of the flux from that of its return
    current. All modes carry zero terminal current. The independent rim
    loops supply the missing constants on the internal holes.
    """
    index = np.full(cells.shape,-1,dtype=int)
    count = np.count_nonzero(cells)
    if not count:
        return []
    index[cells] = np.arange(count)
    edges = []
    for u,v in ((index[1:],index[:-1]),(index[:,1:],index[:,:-1])):
        adjacent = (u>=0)&(v>=0)
        edges.append(np.stack([u[adjacent],v[adjacent]]))
    i,j = np.hstack(edges)
    a = coo_matrix((-np.ones(len(i)),(i,j)), shape=(count,count)).tocsc()
    a = a + a.T
    a.setdiag(4.)
    x,y = sx[cells],sy[cells]
    r = np.hypot(x,y)
    a0 = np.arctan2(x,y)
    flux = [np.ones(count),np.cos(2*a0),np.sin(2*a0),np.cos(4*a0),np.sin(4*a0)]
    # Along a free edge a narrow band of normal flux can return on
    # either side of the opening. Resolve that band independently of the
    # interior. Obtain the distance from the actual slit and hole contour.
    distance = distance_transform_edt(cells)[cells]
    for edge in (r < d.r_in_win+d.r_cap, r > d.r_out_win-d.r_cap):
        narrow = edge*np.exp(-distance)
        flux.extend([narrow,narrow*np.cos(2*a0),narrow*np.sin(2*a0)])
    for side in [-1,1]:
        pad = (side*x>0)&(r>d.r_out_win)
        root = (side*x>0)&(side*x<d.x_tab)&(y>d.r_out_win-d.r_cap)&~pad
        for group in (root,pad):
            if group.any():
                u,v = x-x[group].mean(),y-y[group].mean()
                flux.extend([group,group*u,group*v,group*u*v,group*u**2,group*v**2,
                             group*np.exp(-distance)])
    # Drop dependent forcing functions on a pad with very few cells.
    from scipy.linalg import qr
    q,t,_ = qr(np.asarray(flux).T,mode="economic",pivoting=True)
    modes = splu(a).solve(q[:,abs(np.diag(t))>1.e-10])
    streams = np.zeros((*cells.shape,modes.shape[1]))
    streams[cells] = modes
    return list(np.moveaxis(streams,-1,0))


def _rim_streams(mask, electrode, count, cells, pitch_mm, radius, individual=False):
    """Closed circulation around each resolved hole or a complete pad.

    Interior curls alone have zero stream function inside every bore, which
    removes this independent class of loop. A constant stream over the
    plaquettes incident on a rim cancels all currents inside that electrode.
    """
    full = mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:]
    rims = []
    if not individual:
        rims = [np.zeros_like(cells), np.zeros_like(cells)]
    for hole in range(2*count):
        contact = electrode == hole
        incident = (contact[:-1, :-1] | contact[1:, :-1]
                    | contact[:-1, 1:] | contact[1:, 1:])
        if individual:
            # Overlapping plaquettes imply a shared stream value. A loop
            # around only one of the holes would conduct through the other.
            for j in reversed(range(len(rims))):
                if np.any(incident & rims[j]):
                    incident |= rims.pop(j)
            rims.append(incident)
        elif not np.any(incident & ~full):
            rims[hole//count] |= incident
    streams = []
    for rim in rims:
        # A rim merged with an outside wall has no resolvable closed path.
        if not rim.any() or np.any(rim & ~full):
            continue
        others = ~(cells | rim)
        to_rim = distance_transform_edt(~rim) * pitch_mm
        to_other = distance_transform_edt(~others) * pitch_mm
        local = np.exp(-0.5 * (to_rim / radius)**2)
        streams.append(local * to_other / (to_rim + to_other))
    return streams


def _copper_nodes(d, coords, pitch_mm, rot_deg, chi):
    """Shared geometry for the planar and transverse bond spaces."""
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
    return mask, electrode, holes


@lru_cache(maxsize=2)
def _basis(geometry, rot_deg, pitch_mm, chi, enriched, coupled=False, plated=False):
    d = pm.Derived(*geometry)
    n = int(np.ceil(_outer_radius(d) / pitch_mm)) + 2
    if 2 * n + 1 > 337:
        raise ValueError("The XY mesh needed to resolve the slit and barrel rims exceeds "
                         "337 nodes across. Use the axisymmetric field model for this geometry.")
    coords = np.arange(-n, n + 1) * pitch_mm
    mask, electrode, holes = _copper_nodes(d, coords, pitch_mm, rot_deg, chi)
    x, y = np.meshgrid(coords, coords)
    pitch_m = pitch_mm / 1000
    finite = coupled and plated and d.via_drill_mm is not None
    tx, ty, moments = _contact_currents(mask, electrode, len(holes), pitch_m, coords,
                                       np.asarray(holes) if finite else None)
    active = mask & (electrode < 0)
    cells = active[:-1, :-1] & active[1:, :-1] & active[:-1, 1:] & active[1:, 1:]
    x = x[:-1, :-1] + pitch_mm / 2
    y = y[:-1, :-1] + pitch_mm / 2
    a = np.deg2rad(rot_deg)
    sx = np.cos(a) * x + np.sin(a) * y
    sy = -np.sin(a) * x + np.cos(a) * y
    streams = _loop_streams(d, sx, sy, cells, pitch_mm, enriched, coupled)
    if d.via_drill_mm is not None:
        streams.extend(_rim_streams(mask, electrode, len(holes) // 2, cells, pitch_mm,
                                    d.r_cap, individual=finite))
    if finite:
        streams.extend(_field_streams(d,sx,sy,cells))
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
        if finite:
            # Store both contributions to an interior bond at the same
            # precision so a constant stream over a bore cancels exactly.
            flow = flow.astype(jx.dtype)
        # Counterclockwise loop: +x on bottom, +y on right, -x on top,
        # -y on left. Adjacent plaquettes cancel on their shared edge.
        jx[:-1, :-1, retained] += flow
        jx[1:, :-1, retained] -= flow
        jy[:-1, 1:, retained] += flow
        jy[:-1, :-1, retained] -= flow
        retained += 1
    for array in (coords, jx, jy):
        array.flags.writeable = False
    if moments is not None:
        moments = np.pad(moments, ((0, 0), (0, 0), (0, retained-k_transport)))
        moments.flags.writeable = False
    return coords, jx[..., :retained], jy[..., :retained], moments


def _lookup(d, rot_deg, pitch_mm, chirality, enriched, coupled, plated):
    if not np.isfinite(pitch_mm) or pitch_mm <= 0 or chirality not in (-1, 1):
        raise ValueError("XY pitch must be positive and chirality must be +1 or -1.")
    geom = tuple(getattr(d, f.name) for f in fields(d))
    if enriched is None:
        enriched = pitch_mm < sheet_pitch_mm(d, "standard") * (1 - 1e-8)
    return _basis(geom, float(rot_deg) % 360, float(pitch_mm), chirality, enriched,
                  coupled, plated)


def sheet_basis(d, foil, pitch_mm, *, chirality=1, enriched=None, coupled=False, plated=False):
    """Return coords_mm and Jx/Jy[ny,nx,mode] in A/m per unit coefficient.

    Jx is located half a pitch right of its indexed grid node, Jy half a pitch
    above. Mode 0 carries one ampere through the winding. Other modes transfer
    current between barrels at a common pad or circulate strictly within copper.
    With coupled and plated both enabled, additional modes allow angular
    variation of the injection on each drilled barrel.
    The fine mesh adds radial, angular and terminal-root modes. An explicit
    enriched flag permits a fixed-grid test of the modal approximation.
    """
    return _lookup(d, foil.rot_deg, pitch_mm, chirality, enriched, coupled, plated)[:3]


def rim_injections(d, rot_deg, pitch_mm, chirality=1, *, enriched=None):
    """Outward currents from each plated barrel into the sheet, A per mode.

    Shape [hole, moment, mode] in the coupled plated basis. All IN holes
    precede the OUT holes. The three moments sum crossing-bond currents
    weighted by 1, sqrt(2) cos(theta) and sqrt(2) sin(theta) respectively,
    with theta measured from global +x about the barrel axis.
    """
    if d.via_drill_mm is None:
        raise ValueError("Rim injection moments require drilled vias.")
    return _lookup(d, rot_deg, pitch_mm, chirality, enriched, True, True)[3]


def contact_fractions(d, rot_deg, coords, pitch_mm, chirality):
    """Fraction of each staggered bond outside the drilled cylinder.

    The sheet current is a conserved bond flux. Its contribution to a line
    integral ends exactly at the outer plating radius. The wall takes over
    there. Weight magnetic moments by length, and Joule amplitudes by its
    square root. Only the two end groups of a sheet can meet the plating.
    """
    x, y = np.meshgrid(coords, coords)
    wx, wy = np.ones_like(x), np.ones_like(y)
    for side in (-chirality, chirality):
        angle = rot_deg + 90 + side*pm.via_pitch_deg(d)
        for cx, cy, radius in pm._site_barrels(d, angle):
            for a, b, w in ((x-cx, y-cy, wx), (y-cy, x-cx, wy)):
                local = (abs(b) < radius) & (a < radius) & (a+pitch_mm > -radius)
                reach = np.sqrt(radius**2-b[local]**2)
                length = np.minimum(a[local]+pitch_mm, reach) - np.maximum(a[local], -reach)
                w[local] -= np.clip(length/pitch_mm, 0., 1.)
    return wx, wy
