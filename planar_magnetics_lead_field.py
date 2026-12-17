"""Solid, straight Maxwell boundary leads in the plated foil network.

The round pin carries current on an equivalent cylindrical surface. Each
cylinder uses local circular diffusion impedances and the same free-space
magnetic operator as the via panels. Axial transport, proximity and ring
currents all participate in the reciprocal board solve. A planar end face
transfers the net current and its first spatial moments from the via cluster.
The finite cylinder end field and higher angular harmonics remain approximate.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy import sparse, special

from planar_magnetics_eddy_boundary import _lead_routes, comparison_region
from planar_magnetics_plating import Panel
from planar_magnetics_toolkit import MU0


@dataclass(frozen=True)
class LeadFixture:
    panels: tuple
    radius: float
    contacts: tuple
    bottom: float
    wall: float
    samples: int
    half_widths: tuple = ()


def straight_fixture(d, plan, stack, core, mesh, **options):
    """Return the actual vertical pin centers, radius and wall in PCB mm."""
    contacts, radius, side, lift, _ = _lead_routes(d, plan, stack, core, options)
    if side != 1 or lift or any(y != exit_y for _, _, _, y, exit_y in contacts):
        raise ValueError("Boundary prediction requires straight vertical leads to the upper wall. "
                         "The exported route needs a jog or a lower exit.")
    region = comparison_region(d, plan, stack, core=core, **options)
    bottom, wall = region[2], region[5]
    board = stack.total_thickness_mm()
    # Resolve the rapidly varying field nearest the actual contact.
    count = int(np.ceil((wall-board)/radius * (.5 if mesh == "standard" else 1.)))
    z = board + (wall-board)*np.linspace(0., 1., count+1)**1.5
    panels = tuple(Panel((x, y), (winding, True), lo, hi)
                   for winding, _, x, y, _ in contacts for lo, hi in zip(z, z[1:]))
    return LeadFixture(panels, radius, tuple(contacts), bottom, wall,
                       12 if mesh == "standard" else 20, tuple(region[3:5]))


def _surface_z(radius, rho, f_hz):
    """Ohms/square of Cartesian cylindrical harmonics 0, 1 and 2.

    Eliminate the solid interior with boundary values I_m(u r/a)/I_m(u).
    Subtract the free-space interior derivative m/a since the free-space
    magnetic kernel already includes that field. The Bessel recurrence
    u I'_m - m I_m = u I_(m+1) gives the differential surface impedance.
    The m=0 resistance per length is the usual solid wire result.
    """
    a = radius*.001
    u = (1+1j)*a*np.sqrt(np.pi*f_hz*MU0/rho)
    m = np.arange(3)
    if abs(u) < 1.e-3:
        return rho/a * (2*(m+1) + u**2/(2*(m+2)))
    values = special.ive(np.arange(4), u)
    return (rho/a)*u*values[:-1]/values[1:]


@lru_cache(maxsize=1)
def _pin_via_fields(fixture, vias, radius):
    """Mutual inductance between differently sized cylinders (H).

    Use the axial primitive of the Neumann kernel. The two sets touch at
    most in the board plane, without a common interval of axial length.
    """
    pins, a = fixture.panels, fixture.radius
    n = fixture.samples
    angle = 2*np.pi*np.arange(n)/n
    direction = np.column_stack((np.cos(angle), np.sin(angle)))
    modes = np.column_stack((np.ones(n), np.sqrt(2.)*direction))/n
    tangent = direction @ direction.T
    centers = np.array([p.center for p in vias])
    via_xy = centers[:, None, :] + radius*direction
    lo = np.array([p.bottom for p in vias])[:, None, None]
    hi = np.array([p.top for p in vias])[:, None, None]
    axial = np.empty((len(pins), 3, len(vias), 3))
    rings = np.empty_like(axial)
    for i, pin in enumerate(pins):
        xy = pin.center + a*direction
        delta = xy[None, :, None, :] - via_xy[:, None, :, :]
        distance = np.maximum(np.hypot(delta[..., 0], delta[..., 1]), np.finfo(float).eps)

        def primitive(z):
            return z*np.arcsinh(z/distance)-np.hypot(z, distance)
        field = 1.e-10*(primitive(pin.top-lo)+primitive(pin.bottom-hi)
                         -primitive(pin.top-hi)-primitive(pin.bottom-lo))
        axial[i] = (modes.T @ field @ modes).transpose(1, 0, 2)
        ring = modes.T @ (field*tangent) @ modes
        rings[i] = ((2*np.pi)**2*a*radius/(pin.height*(hi-lo))*ring).transpose(1, 0, 2)
    return tuple(x.reshape(3*len(pins), -1) for x in (axial, rings))


@lru_cache(maxsize=1)
def _wall_images(fixture, vias, radius):
    """Axial wall reflections, to monopole order, separated from direct L."""
    from planar_magnetics_terminals import _wall_kernel
    bottom, wall = fixture.bottom, fixture.wall
    leads = [(x, y, fixture.panels[0].bottom, wall, fixture.radius)
             for _, _, x, y, _ in fixture.contacts]
    taps = [(*p.center, p.bottom, p.top, radius) for p in vias]
    # The leading image correction uses the axes of the two cylinders,
    # including when the pin passes directly over an individual via.
    return (_wall_kernel(leads, taps, bottom, wall, 64)
            - _wall_kernel(leads, taps, bottom, wall, 0))


def _pin_basis(fixture, foils, via_radius, cols, top_faces, size):
    """Maps independent network coordinates to pin surface currents.

    q is positive down, c is CCW about global +z. The mean transports
    exactly the first or last turn's current. Matching the two first
    moments translates barrel currents into the larger pin coordinates.
    The dipoles vary linearly between interfaces. Their change determines
    the horizontal return by surface current continuity. The top faces are
    equipotential, so only the total injected current is constrained there.
    """
    n = len(fixture.panels)
    a = fixture.radius
    used = np.unique(np.concatenate([mat.indices for mat in top_faces.values()]))
    active = np.r_[cols[used], np.arange(size, size+3*n)]
    width = len(active)
    q = np.zeros((n, 3, width))
    slope = np.zeros_like(q)
    c = np.zeros_like(q)
    centers = np.array([(x, y) for _, _, x, y, _ in fixture.contacts])
    bottom = np.zeros((len(centers), 3, width))
    for center, mat in top_faces.items():
        j = np.argmin(np.linalg.norm(centers-center, axis=1))
        offset = np.sqrt(2.)*(center-centers[j])/a
        trace = mat[:, used].toarray()
        bottom[j, 0, :len(used)] += trace[0]
        bottom[j, 1:, :len(used)] += (via_radius/a)*trace[1:] + offset[:, None]*trace[0]
    for j, (name, end, *_) in enumerate(fixture.contacts):
        turn = 1 if end == "in" else max(f.turn for f in foils if f.winding == name)
        expected = np.array([(f.winding, f.turn) == (name, turn) for f in foils], float)
        expected *= 1 if end == "in" else -1
        target = np.zeros(size)
        target[active[:len(used)]] = bottom[j, 0, :len(used)]
        if not np.allclose(target[:len(foils)], expected, atol=1.e-10) or np.any(
                abs(target[len(foils):]) > 1.e-10):
            raise ArithmeticError("A round pin does not conserve its terminal cluster current.")
    count = n//len(centers)
    for i in range(n):
        if i % count == 0:
            lower = bottom[i//count]
        upper = np.zeros_like(lower)
        upper[0] = lower[0]
        k = len(used)+3*i
        upper[1, k] = upper[2, k+1] = c[i, 0, k+2] = 1.
        slope[i] = upper-lower
        c[i, 1:] = np.array([-slope[i, 2], slope[i, 1]])/(2*np.pi)
        q[i] = .5*(upper+lower)
        lower = upper
    return active, q, slope, c, bottom[:, 0]


def _pin_impedance(fixture, q, slope, c, surface):
    """Per-panel Gram of internal impedance including local proximity.

    In Cartesian components the mean ring excites harmonic one. Either
    ring dipole excites equal power weights of harmonics zero and two.
    The complex diffusion law is local in z. The axial linear profiles
    integrate exactly with mean and slope contributions.
    """
    z0, z1, z2 = surface
    length = np.array([p.height for p in fixture.panels])[:, None]
    axial = length/(2*np.pi*fixture.radius)*[z0, z1, z1]
    ring = 2*np.pi*fixture.radius/length*[z1, .5*(z0+z2), .5*(z0+z2)]
    basis = np.concatenate((q, slope/np.sqrt(12.), c), axis=1)
    weights = np.concatenate((axial, axial, ring), axis=1)
    return basis, weights


def couple_pins(lead_fixture, pin_fields, foils, selected, radius, cols, axial, ring,
                transform, r, l, rho, f_hz, *, top_faces, vertical=None):
    """Augment PCB operators before condensation. Add each self term once."""
    pins = lead_fixture
    active, q, slope, c, net = _pin_basis(pins, foils, radius, cols, top_faces, len(r))
    width = len(active)
    transport = q.reshape(-1, width)
    loops = c.reshape(-1, width)
    z_axial, z_ring, sheet = pin_fields[:3]
    va, vr = _pin_via_fields(pins, tuple(selected), radius)
    images = _wall_images(pins, tuple(selected), radius)
    m = len(net)
    self_l = (transport.T @ z_axial @ transport + loops.T @ z_ring @ loops
              + net.T @ images[:, :m] @ net)
    mutual = (transport.T @ va @ axial + loops.T @ vr @ ring
              + net.T @ images[:, m:] @ axial[::3])
    transverse = loops.T @ sheet @ transform
    if vertical is not None:
        columns, cross = vertical
        transverse += transport.T @ cross @ transform[columns]
    if len(pin_fields) == 4:
        # In the axial gauge the current dipoles at the equipotential
        # wall need a closing horizontal moment. Extending q_top to zero
        # gives c_x = +q_y/(2π), c_y = -q_x/(2π). This removes linkage
        # to a spatially constant vector potential. No physical copper
        # or extra free-space winding is introduced on the wall.
        end = np.asarray(pin_fields[3])
        count = len(q)//m
        top = q[count-1::count] + .5*slope[count-1::count]
        correction = (end[:, 1] @ top[:, 2] - end[:, 2] @ top[:, 1])/(2*np.pi)
        transverse[:, :len(foils)] += correction[:, None]
    block = np.ix_(active, active)
    extra = 3*len(pins.panels)
    board = len(r)
    # The new coordinates do not directly carry any sheet current.
    transform = sparse.hstack((transform, sparse.csr_matrix((transform.shape[0], extra))),
                              format="csr")
    l = np.pad(l, ((0, extra), (0, extra)))
    l[block] += self_l
    l[np.ix_(active, cols)] += mutual
    l[np.ix_(cols, active)] += mutual.T
    l[active, :board] += transverse
    l[:board, active] += transverse.T

    bases, weights = _pin_impedance(pins, q, slope, c, _surface_z(pins.radius, rho, f_hz))
    modes = bases.reshape(-1, width)
    r = np.pad(r, ((0, extra), (0, extra)))
    dc_weights = _pin_impedance(pins, q, slope, c, _surface_z(pins.radius, rho, 0.))[1].real
    pin_dc = r.copy()
    pin_dc[block] += modes.T @ (dc_weights.ravel()[:, None]*modes)
    r[block] += modes.T @ (weights.real.ravel()[:, None]*modes)
    l[block] += modes.T @ (weights.imag.ravel()[:, None]*modes)/(2*np.pi*f_hz)

    def pin_loss(ac, dc=False):
        rows = (bases @ ac[active])*np.sqrt(dc_weights if dc else weights.real)[..., None]
        owner = np.array([p.owner[0] for p in pins.panels])
        result = {}
        for name in set(owner):
            current = rows[owner == name].reshape(-1, ac.shape[1])
            result[name] = current.conj().T @ current
        return result

    return transform, r, l, pin_loss, pin_dc
