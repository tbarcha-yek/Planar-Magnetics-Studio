"""Thin conducting cylinders joined to the finite-thickness foil basis.

The transverse basis around each plated hole is 1, sqrt(2)cos(theta),
sqrt(2)sin(theta), with theta measured about the GLOBAL x axis. The incoming
normal traces on the foil edge have exactly these three moments. A wall panel
carries three axial currents q (positive down, A) and three circumferential
currents c (positive CCW, A integrated over the panel height). The two
nonconstant axial moments are continuous unknowns at panel interfaces.
The circumferential dipole follows from surface continuity. The mean ring
current is an independent eddy loop. No current crosses the bore.

Dimensions are mm except for Fourier wave numbers (1/m), resistivity (ohm m)
and SI field operators. Only the coupled plated option uses this module.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy import sparse, special

from planar_magnetics_barrels import barrel_network
from planar_magnetics_toolkit import _site_barrels, via_pitch_deg


@dataclass(frozen=True)
class Panel:
    center: tuple
    owner: tuple
    bottom: float
    top: float
    tap: tuple = ()  # occupied foil index and hole index in the sheet basis

    @property
    def height(self):
        return self.top - self.bottom


def wall_panels(d, foils, meta, thickness_mm, mesh):
    """Split through-holes at both faces of every participating foil.

    Include the blind ends of the current path all the way to the surfaces
    of the PCB. Their net transport is zero on an internal connection.
    """
    if d.via_drill_mm is None:
        raise ValueError("The cylindrical wall model requires drilled vias.")
    chi = 1 if meta["chirality"] == "CW" else -1
    sites = {}
    for layer, foil in enumerate(foils):
        for end in (0, 1):
            key = foil.winding, foil.turn-1+end
            angle = foil.rot_deg + 90 + chi*(2*end-1)*via_pitch_deg(d)
            sites.setdefault(key, []).append((foil.z_mm, layer, end, angle))
    limit = d.via_drill_mm / (1 if mesh == "standard" else 2)
    board_top = meta["stack_top_z"] + thickness_mm
    panels = []
    for (name, _), taps in sites.items():
        terminal = len({t[2] for t in taps}) == 1
        holes = _site_barrels(d, taps[0][3])
        for hole, (x, y, _) in enumerate(holes):
            def add(a, b, tap=()):
                count = 1 if tap else int(np.ceil((b-a)/limit - 1.e-10))
                if count > 0:
                    edges = np.linspace(a, b, count+1)
                    panels.extend(Panel((x, y), (name, terminal), lo, hi, tap)
                                  for lo, hi in zip(edges, edges[1:]))
            lower = 0.
            for bottom, layer, end, angle in sorted(taps):
                add(lower, bottom)
                lower = bottom + thickness_mm
                add(bottom, lower, (layer, hole + len(holes)*end))
            add(lower, board_top)
    return tuple(panels)


def _wall_fields(panels, radius, samples):
    """Partial inductance of axial and transverse cylindrical current modes.

    Piecewise height averages for the magnetic field. Integrate both axial
    coordinates analytically as for the axial filament model. Off-axis
    filament pairs resolve barrel-to-barrel proximity. Two panels on the
    same cylinder admit an exact average over common rotation, leaving a
    one-dimensional integral over their angular separation.
    """
    angle = np.arange(samples)*2*np.pi/samples
    x, y = np.cos(angle), np.sin(angle)
    modes = np.column_stack([np.ones(samples), np.sqrt(2)*x, np.sqrt(2)*y])/samples
    centers = np.array([p.center for p in panels])
    loc = centers[:, None, :] + radius*np.stack((x, y), axis=1)
    lo = np.array([p.bottom for p in panels])
    hi = np.array([p.top for p in panels])
    tangent = np.cos(angle[:, None]-angle)
    axial = np.empty((len(lo), 3, len(lo), 3))
    azimuth = np.empty_like(axial)

    def kernel(i, j, r):
        def primitive(a, b):
            z = a[i]-b[j]
            return z*np.arcsinh(z/r) - np.hypot(z, r)
        return 1.e-10*(primitive(hi, lo) + primitive(lo, hi)
                        - primitive(hi, hi) - primitive(lo, lo))

    # The self kernel diverges logarithmically at zero separation.
    # theta = pi*u^3 yields an integrable, vanishing endpoint u^2 log(u).
    nodes, w = np.polynomial.legendre.leggauss(32)
    u = (1.+nodes)/2
    theta = np.pi*u**3
    chord = 2*radius*np.sin(theta/2)
    cosine = np.cos(theta)
    weights = (1.5*u**2*w)[:, None] * np.column_stack((np.ones_like(u), cosine, cosine**2))
    for start in range(0, len(lo), 16):
        same = np.all(centers[start:start+16, None] == centers[None, :], axis=-1)
        i, j = np.nonzero(~same)
        i += start
        diff = loc[i, :, None] - loc[j, None, :]
        r = np.hypot(diff[..., 0], diff[..., 1])
        pair = kernel(i[:, None, None], j[:, None, None], r)
        axial[i, :, j, :] = modes.T @ pair @ modes
        azimuth[i, :, j, :] = modes.T @ (pair*tangent) @ modes

        # The mean and the two first harmonics decouple by rotational
        # symmetry. The tangent dot product contributes one extra cosine.
        i, j = np.nonzero(same)
        i += start
        moments = kernel(i[:, None], j[:, None], chord) @ weights
        axial[i, :, j, :] = np.eye(3)*moments[:, None, [0, 1, 1]]
        azimuth[i, :, j, :] = np.eye(3)*moments[:, None, [1, 2, 2]]
    scale = 2*np.pi*radius/(hi-lo)
    azimuth *= scale[:, None, None, None] * scale[None, None, :, None]
    return tuple(a.reshape(len(lo)*3, -1) for a in (axial, azimuth))


def _ring_spectrum(centers, radius, grid):
    """Continuous Fourier transform of 1 A azimuthal currents in each ring.

    Integrating the unit tangent over the circular path gives Bessel functions
    of orders zero to two. Use the same radial/transverse Fourier frame,
    phase and normalization as the XY sheets. Flatten hole and harmonic
    into the column index, with one row per wave.
    """
    k, theta, _, counts, dk = grid
    u, v = np.cos(theta), np.sin(theta)
    x, y = np.asarray(centers).T*.001
    a = radius*.001
    phase = np.exp(-1j*k[:, None]*(u[:, None]*x+v[:, None]*y))
    phase *= (2*np.pi*a*np.sqrt(1.e-7*dk/np.repeat(counts, counts)))[:, None]
    j0, j1, j2 = [special.jv(i, k*a) for i in range(3)]
    longitudinal = (j0+j2)/np.sqrt(2)
    transverse = (j0-j2)/np.sqrt(2)
    radial = np.column_stack([np.zeros_like(k), v*longitudinal, -u*longitudinal])
    azimuth = np.column_stack([-1j*j1, u*transverse, v*transverse])
    return tuple((phase[:, :, None]*p[:, None, :]).reshape(len(k), -1).astype(np.complex64)
                 for p in (radial, azimuth))


def magnetic_operators(panels, radius, profiles, slices, grid, bounds, order):
    """Free-space mutual H between horizontal wall currents and planar modes.

    A straight z filament has zero Neumann dot product with XY bonds.
    Coupling to the sheets occurs through ring currents and continuity
    constraints at every plated joint, with a symmetric reaction voltage.
    """
    axial, rings = _wall_fields(panels, radius, 8 if order == 3 else 12)
    centers = list(dict.fromkeys(p.center for p in panels))
    circle = _ring_spectrum(centers, radius, grid)
    k, _, starts, counts, _ = grid
    k = k[starts]
    slots = np.array([centers.index(p.center) for p in panels])
    z0 = np.array([p.bottom for p in panels])[:, None]*.001
    z1 = np.array([p.top for p in panels])[:, None]*.001
    nodes, weights = np.polynomial.legendre.leggauss(order+2)
    projection = (np.polynomial.legendre.legvander(nodes, order-1)
                  * np.sqrt(2*np.arange(order)+1) * (weights/2)[:, None])
    cross = np.empty((len(panels)*3, slices[-1].stop))
    keys = list(dict.fromkeys(key for key, _ in profiles))
    for key in keys:
        indices = [i for i, (label, _) in enumerate(profiles) if label == key]
        spectrum = profiles[indices[0]][1]
        block = np.array([sum((u[m:m+n].conj().T @ v[m:m+n]).real
                              for u, v in zip(circle, spectrum))
                          for m, n in zip(starts, counts)])
        block = block.reshape(len(k), len(centers), 3, -1).transpose(1, 0, 2, 3)
        for i in indices:
            a, b = bounds[i]
            kernel = np.zeros((len(panels), order, len(k)))
            for node, row in zip(nodes, projection):
                z = .5*((a+b)+node*(b-a))
                # Exact average of exp(-k |z-z'|) on the receiving panel.
                def antiderivative(x):
                    return -np.sign(x)*np.expm1(-k*np.abs(x))
                avg = (antiderivative(z1-z)-antiderivative(z0-z))/(k*(z1-z0))
                kernel += row[:, None]*avg[:, None, :]
            prod = kernel @ block.reshape(len(centers), len(k), -1)[slots]
            cross[:, slices[i]] = prod.reshape(len(panels), order, 3, -1).transpose(
                0, 2, 1, 3).reshape(len(panels)*3, -1)
    return axial, rings, cross


@lru_cache(maxsize=4)
def _depth_integrals(order):
    """Integral of each normalized depth mode from the bottom face to u."""
    t, w = np.polynomial.legendre.leggauss(order+1)
    basis = [np.polynomial.legendre.Legendre.basis(k).integ() for k in range(order)]
    integral = np.column_stack([.5*np.sqrt(2*k+1)*(p(t)-p(-1))
                                for k, p in enumerate(basis)])
    return (1+t)/2, w/2, integral


def _spreading_integral(inner, outer):
    """Radial Joule integral for uniform transfer into the wall cross section.

    The current crossing radius r equals the incoming current times
    (r² - inner²)/(outer² - inner²). Integrate its square with dr/r.
    Positive quadrature avoids subtracting nearly equal thin-wall terms.
    """
    t, w = np.polynomial.legendre.leggauss(8)
    r = inner+(outer-inner)*(1+t)/2
    fraction = (r-inner)*(r+inner)/((outer-inner)*(outer+inner))
    return (outer-inner)/2*np.dot(w, fraction**2/r)


def _wall_map(panels, transform, moments, slices, order, thickness, radius, top_faces=None):
    """Construct panel current maps in the independent sheet/loop basis.

    q'_0 = j_0, q'_x = j_x + 2π c_y, q'_y = j_y - 2π c_x,
    for normalized panel height and foil-to-wall trace j (out of barrel).
    Keep the complete Legendre profile inside an intersection. Only its
    constant coefficient transports current from one panel to the next.
    """
    u, weights, integral = _depth_integrals(order)
    n = transform.shape[1]
    # Each port's external equipotential face can exchange dipole currents.
    # A floating end has zero axial current in every retained harmonic.
    ends = [i+1 == len(panels) or panels[i+1].center != p.center
            for i, p in enumerate(panels)]
    size = n + len(panels) + 2*sum(not last or p.owner[1] for p, last in zip(panels, ends))
    # Work only in the coupled columns. The sheet circulations have zero trace.
    contact = np.unique(np.concatenate([
        np.arange(s.start, s.stop)[np.tile(np.any(m, axis=(0, 1)), order)]
        for s, m in zip(slices, moments)]))
    used = np.unique(transform[contact].indices)
    cols = np.r_[used, np.arange(n, size)]
    width = len(cols)
    restricted = transform[:, used]
    lower = np.zeros((3, width))
    free = len(used)
    current, ring, dissipate, owners, gap_loss = [], [], [], [], []
    area = 2*np.pi*radius*thickness
    spreading = _spreading_integral(radius-thickness/2, radius+thickness/2)

    top_taps = {p.center: i for i, p in enumerate(panels) if p.tap}
    # A barrel can pass an occupied foil without touching it. Split its
    # heat at that foil's faces for the height diagnostic, keeping the
    # same current unknowns and exactly the same physical Joule integral.
    levels = {}
    for p in panels:
        if p.tap:
            levels.setdefault(p.owner[0], set()).add((p.bottom, p.top))
    gaps = {}
    for name, planes in levels.items():
        planes = sorted(planes)
        gaps[name] = [(a[1], b[0]) for a, b in zip(planes, planes[1:])]

    for i, (last, panel) in enumerate(zip(ends, panels)):
        h = panel.height
        trace = np.zeros((order, 3, width))
        if panel.tap:
            layer, hole = panel.tap
            m = moments[layer][hole]
            basis = restricted[slices[layer]].toarray().reshape(order, m.shape[-1], -1)
            trace[:, :, :len(used)] = m @ basis
        upper = np.zeros_like(lower)
        upper[0] = lower[0] + trace[0, 0]
        c = np.zeros_like(lower)
        c[0, free] = 1.
        free += 1
        if not last or panel.owner[1]:
            upper[1, free] = upper[2, free+1] = 1.
            free += 2
        if last and panel.owner[1] and top_faces is not None:
            top_faces[panel.center] = sparse.csr_matrix(upper)
        delta = upper-lower-trace[0]
        c[1], c[2] = -delta[2]/(2*np.pi), delta[1]/(2*np.pi)
        profile = lower + u[:, None, None]*delta
        profile += (integral @ trace.reshape(order, -1)).reshape(len(u), 3, width)
        current.append(np.einsum('i,ijk->jk', weights, profile))
        ring.append(c)
        # Gram factors for axial, azimuthal and radial heat. Lengths are
        # in mm, the common factor rho*1000 is applied once in the solve.
        heat = [(np.sqrt(weights*h/area)[:, None, None]*profile).reshape(-1, width),
                np.sqrt(2*np.pi*radius/(thickness*h))*c]
        if panel.tap:
            heat.append(np.sqrt(spreading/(2*np.pi*h))*trace.reshape(-1, width))
        else:
            for a, b in gaps[panel.owner[0]]:
                lo, hi = max(a, panel.bottom), min(b, panel.top)
                if lo >= hi:
                    continue
                # Two Gauss points exactly integrate the squared linear
                # axial profile here. Ring current density is constant.
                span = hi-lo
                pos = (.5*(hi+lo) + np.array([-1., 1.])*span/np.sqrt(12) - panel.bottom)/h
                q = lower + pos[:, None, None]*(upper-lower)
                rows = np.vstack([np.sqrt(span/(2*area))*q.reshape(-1, width),
                                  np.sqrt(span/h)*heat[1]])
                gap_loss.append((panel.owner[0], sparse.csr_matrix(rows)))
        dissipate.append(sparse.csr_matrix(np.vstack(heat)))
        owners.extend([panel.owner]*sum(len(item) for item in heat))
        lower = np.zeros_like(lower) if last else upper
        # A turn-to-turn shunt attaches at the highest tap. Its branch
        # imbalance must not flow up a floating stub above that junction.
        if not panel.owner[1] and top_taps[panel.center] == i:
            lower[0] = 0.
    if free != width:
        raise ArithmeticError("Inconsistent plated wall coordinates.")
    return (cols, size, sparse.csr_matrix(np.vstack(current)), sparse.csr_matrix(np.vstack(ring)),
            sparse.vstack(dissipate, format="csr"), owners, gap_loss)


def assemble(d, foils, meta, slices, top, order, plating, planar, inductance, rho,
             *, boundary=None, vertical=None):
    """Combine sheet and wall Galerkin matrices. Return uncondensed R,L.

    Full-height panels belong to floating interturn links or to the top
    feed. Ideal terminals omit terminal cylinders just as in the base model.
    """
    panels, moments, (lz, lt, cross), face_linkage = plating
    transform = sparse.csr_matrix(barrel_network(d, foils, meta, slices, top, transform_only=True))
    n = transform.shape[1]
    keep = np.array([top or not panel.owner[1] for panel in panels])
    if not keep.any():
        return (transform, transform.T @ planar @ transform, transform.T @ inductance @ transform,
                lambda ac: ({}, {}))
    selected = [p for p, use in zip(panels, keep) if use]
    indices = np.repeat(keep, 3)
    wall = d.via_plating_um*.001
    radius = (d.via_drill_mm-wall)/2
    top_faces = {}
    cols, size, axial, ring, loss, owners, gaps = _wall_map(
        selected, transform, moments, slices, order, wall, radius, top_faces)
    transform = sparse.hstack((transform, sparse.csr_matrix((transform.shape[0], size-n))),
                              format="csr")
    r = transform.T @ planar @ transform
    l = transform.T @ inductance @ transform
    loss *= np.sqrt(rho*1000)
    r[np.ix_(cols, cols)] += (loss.T @ loss).toarray()
    l[np.ix_(cols, cols)] += (axial.T @ lz[np.ix_(indices, indices)] @ axial
                               + ring.T @ lt[np.ix_(indices, indices)] @ ring)
    mutual = ring.T @ cross[indices] @ transform
    if vertical is not None:
        # Positive axial q points down. The same mutual term enters both
        # the wall and the through-foil equations below.
        columns, via_cross, pin_cross = vertical
        mutual += axial.T @ via_cross[indices] @ transform[columns]
    if top and boundary is None and face_linkage:
        # Close the face at board height only for standalone PCB ports.
        # In the boundary solve the cylinder continues up to the wall.
        for center, face in top_faces.items():
            mutual[:, :len(foils)] += (face.T @ face_linkage[center])[:, None]
    l[cols, :] += mutual
    l[:, cols] += mutual.T

    def dissipation(ac):
        heat = loss @ ac[cols]
        out = {}
        for key in set(owners):
            currents = heat[np.array([owner == key for owner in owners])]
            out[key] = currents.conj().T @ currents
        # This is a subset of the barrel loss above, never an extra term.
        between = {}
        for name, part in gaps:
            currents = part @ ac[cols]
            between[name] = between.get(name, 0.) + (rho*1000)*(currents.conj().T @ currents)
        return out, between

    if boundary is not None:
        from planar_magnetics_lead_field import couple_pins
        fixture, pin_fields, frequency = boundary
        transform, r, l, pin_loss, pin_dc = couple_pins(
            fixture, pin_fields, foils, selected, radius, cols, axial, ring,
            transform, r, l, rho, frequency, top_faces=top_faces,
            vertical=(columns, pin_cross) if vertical is not None else None)
        return transform, r, l, dissipation, pin_loss, pin_dc
    return transform, r, l, dissipation


def ring_return(panels, radius, pitch, chirality, joint, at_mid, primitive, polar, order):
    """Unit magnetizing vector potential integrated around each cylinder.

    Project the same non-axisymmetric return used by the sheet currents onto
    the horizontal wall currents. In this gauge the axial component vanishes.
    Distances in the air interpolator are mm, the line element is in m.
    """
    theta = (np.arange(16)+.5)*(2*np.pi/16)
    co, si = np.cos(theta), np.sin(theta)
    x, y = np.array([p.center for p in panels]).T
    x, y = x[:, None]+radius*co, y[:, None]+radius*si
    r, t = polar(x, y)
    tangent = (x*co+y*si)/r*at_mid((r, t))
    scale = pitch*1000.
    lo = np.array([p.bottom for p in panels])[:, None]
    hi = np.array([p.top for p in panels])[:, None]
    nodes, weights = np.polynomial.legendre.leggauss(order)
    # A_x = -dF/dy, A_y = dF/dx. Its projection onto the tangent is
    # the outward derivative of F at the same radius.
    plus = polar(x+.5*scale*co, y+.5*scale*si)
    minus = polar(x-.5*scale*co, y-.5*scale*si)
    for t, w in zip(nodes, weights):
        z = np.abs(.5*(lo+hi+t*(hi-lo))-joint)
        tangent += (w*.5/scale)*(primitive((z, *plus))-primitive((z, *minus)))
    harmonics = np.column_stack((np.ones(len(theta)), np.sqrt(2)*co, np.sqrt(2)*si))
    factor = -chirality*(4*np.pi*1.e-7)*(2*np.pi*radius*.001)/len(theta)
    return factor*(tangent @ harmonics).ravel()

def terminal_return(panels, holes, radius, pitch, chirality, joint, at_mid, primitive, polar):
    """Close a top-fed electrode at its center in the axial return gauge.

    Integrate the vector potential from the cluster center to the via rims
    on the board surface. A constant A then induces zero EMF between two
    holes on a common electrode. Wall pins close at the remote wall instead.
    The integration paths only define port voltages and add no resistance.
    """
    centers = tuple(dict.fromkeys(p.center for p in panels if p.owner[1]))
    if not centers:
        return {}
    xy = np.asarray(centers).reshape(-1, holes, 2)
    cx, cy = np.repeat(xy.mean(axis=1),holes,axis=0).T[:,:,None]
    theta = (np.arange(16)+.5)*(2*np.pi/16)
    co,si = np.cos(theta),np.sin(theta)
    dx = xy[:,:,0].ravel()[:,None] + radius*co - cx
    dy = xy[:,:,1].ravel()[:,None] + radius*si - cy
    h = pitch*500
    dz = abs(max(p.top for p in panels)-joint)
    voltage = np.zeros_like(dx)
    for t,w in zip(*np.polynomial.legendre.leggauss(6)):
        x,y = cx + (.5+.5*t)*dx,cy + (.5+.5*t)*dy
        r,a = polar(x,y)
        def field(x,y):
            return primitive((dz,*polar(x,y)))
        v = (x*dy-y*dx)*at_mid((r,a))/r
        v += (dy*(field(x+h,y)-field(x-h,y))-dx*(field(x,y+h)-field(x,y-h)))/(2*h)
        voltage += w*.5*v
    harmonics = np.column_stack((np.ones(len(theta)),np.sqrt(2)*co,np.sqrt(2)*si))
    factor = -chirality*4*np.pi*1.e-10/len(theta)
    return dict(zip(centers,factor*(voltage @ harmonics)))
