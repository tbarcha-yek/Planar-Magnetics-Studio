"""Angular field and current response of closed annular foil windings.

A symmetric ER or EQ return excites cos(m theta) potentials, m even.  Nonzero
orders can carry local eddy currents but no terminal circulation.  The
discrete one-forms are radial and axial integrals of H, and q = r H_theta
with sin(m theta) dependence.  In air these derive from a scalar potential.
Inside copper they are independent and their oriented curls give the three
current fluxes. The winding stack uses its physical z coordinates, including
any offset or unoccupied layers.
"""

import numpy as np
from scipy import sparse as sp
from scipy.sparse.linalg import splu

from planar_magnetics_core_flux import joint_midplane_mm

_MU0 = 4.e-7 * np.pi


def _trace(g, r, z, potentials, count):
    """Project the quarter-domain scalar maps to the window perimeter."""
    rb = np.r_[np.repeat(r[0], len(z)-2), np.repeat(r[-1], len(z)-2), r, r]
    zb = np.r_[z[1:-1], z[1:-1], np.repeat(z[0], len(r)), np.repeat(z[-1], len(r))]
    height = zb * 1000 - joint_midplane_mm(g)
    theta = (np.arange(8*count) + .5) * (np.pi/(16*count))
    basis = 2*np.cos(np.outer(np.arange(1, count+1)*2, theta))/len(theta)
    points = (abs(height[:, None]), 1000*rb[:, None]*np.sin(theta),
              1000*rb[:, None]*np.cos(theta))
    return np.stack([basis @ air(points).T * np.sign(height) for air in potentials], axis=-1)


def _inside(layer, axis):
    """Edge belongs to metal only when both incident cells are in the foil."""
    mask = np.minimum(layer.take(range(1, layer.shape[axis]), axis=axis),
                      layer.take(range(layer.shape[axis]-1), axis=axis))
    pad = [(0,0), (0,0)]
    pad[axis] = (1,1)
    return np.pad(mask, pad)


def _assemble(r, z, m, layer, rho, omega):
    """One cosine order. Rows correspond to all cells or edges of one type."""
    dr, dz = np.diff(r), np.diff(z)
    rc, zc = .5*(r[1:] + r[:-1]), .5*(z[1:] + z[:-1])
    re, ze = np.r_[r[0], rc, r[-1]], np.r_[z[0], zc, z[-1]]
    log_r, dz_dual = np.diff(np.log(re)), np.diff(ze)
    ir, iz = _inside(layer, 1), _inside(layer, 0)
    iq = _inside(ir, 0)
    n = 0

    def allocate(mask):
        nonlocal n
        ids = np.full(mask.shape, -1)
        ids[mask] = np.arange(n, n + mask.sum())
        n += mask.sum()
        return ids

    potential = allocate(iq == 0)
    radial, axial, tangent = allocate(ir > 0), allocate(iz > 0), allocate(iq > 0)

    def select(ids):
        cols = ids.ravel()
        rows = np.flatnonzero(cols >= 0)
        return sp.csr_matrix((np.ones(len(rows)), (rows, cols[rows])), shape=(cols.size, n))

    def gradient(ids, left, right):
        return select(ids) + select(np.where(ids < 0, left, -1)) - select(np.where(ids < 0, right, -1))

    hr = gradient(radial, potential[:-1], potential[1:])
    hz = gradient(axial, potential[:, :-1], potential[:, 1:])
    hq = select(tangent) + m*select(potential)
    rr, zz, qq = (np.arange(a.size).reshape(a.shape) for a in (radial, axial, tangent))
    jp = (hr[rr[:, 1:].ravel()] - hr[rr[:, :-1].ravel()] +
          hz[zz[:-1].ravel()] - hz[zz[1:].ravel()])
    jr = -m*hz - hq[qq[:, 1:].ravel()] + hq[qq[:, :-1].ravel()]
    jz = m*hr + hq[qq[1:].ravel()] - hq[qq[:-1].ravel()]

    def gram(a, w):
        return a.T @ sp.diags(w.ravel()) @ a

    magnetic = ((hr, (rc / dr)[:, None] * dz_dual),
                (hz, .5*np.diff(re**2)[:, None] / dz),
                (hq, log_r[:, None] * dz_dual))
    power = ((jp, layer, rho*(rc/dr)[:, None] / dz),
             (jr, iz, rho*log_r[:, None] / dz),
             (jz, ir, rho*dz_dual / (rc*dr)[:, None]))
    system = sum(gram(a, w*(labels > 0)) for a, labels, w in power)
    system = system + 1j*omega*_MU0*sum(gram(a, w) for a, w in magnetic)
    trace = np.r_[potential[0, 1:-1], potential[-1, 1:-1], potential[:, 0], potential[:, -1]]
    return system.tocsc(), trace, power, (hr, hz, hq)


def _condense(matrix, boundary, values):
    """Balanced Galerkin boundary coupling, using the same trace for testing."""
    if np.any(boundary < 0):
        raise ArithmeticError("The modal trace must be outside the copper.")
    free = np.ones(matrix.shape[0], bool)
    free[boundary] = False
    x = np.zeros((len(free), values.shape[1]), complex)
    x[boundary] = values
    lu = splu(matrix[free][:, free], permc_spec="MMD_AT_PLUS_A",
              diag_pivot_thresh=0, options={"SymmetricMode": True})
    x[free] = lu.solve(-(matrix @ x)[free])
    return np.pi*(values.T @ (matrix @ x)[boundary]), x


def _spacer_weights(g, r, z):
    """Clip the three magnetic dual volumes to the annular spacer spans.

    Flux on a foil interface contributes only its spacer-side half-cell.
    Mesh alignment of the mean and angular windows is not required.
    """
    rc, zc = .5*(r[1:] + r[:-1]), .5*(z[1:] + z[:-1])
    inner, outer = 1.e-3*g.foil_inner_mm, 1.e-3*g.foil_outer_mm
    re = np.clip(np.r_[r[0], rc, r[-1]], inner, outer)
    ze = np.r_[z[0], zc, z[-1]]
    radial = .5*np.diff(np.clip(r, inner, outer)**2) / np.diff(r)**2
    axial = .5 * np.diff(re**2)
    azimuth = np.diff(np.log(re))
    weights = []
    for lo, hi in g.spacer_z_mm:
        zd = np.diff(np.clip(ze, lo*1.e-3, hi*1.e-3))
        dz = np.diff(np.clip(z, lo*1.e-3, hi*1.e-3)) / np.diff(z)**2
        factors = []
        for u, v in ((radial, zd), (axial, dz), (azimuth, zd)):
            gram = np.outer(u, v).ravel()
            active = np.flatnonzero(gram)
            factors.append((active, np.sqrt(np.pi*_MU0*gram[active])))
        weights.append(factors)
    return weights


def _angular(g, mesh, rho, omega, potentials):
    """Modal impedance change relative to the same trace in empty air."""
    from planar_magnetics_field import _mesh
    from planar_magnetics_return import window_edges
    # Mean transport uses the fine skin-depth mesh. Nonuniform forcing
    # decays into the window. Refine its mesh and angular bandwidth together.
    count, refinement = (12, .55) if mesh == "standard" else (20, .9)
    r, z = window_edges(g, *_mesh(g, rho, omega/(2*np.pi), refinement))
    rc, zc = 500*(r[1:] + r[:-1]), 500*(z[1:] + z[:-1])
    footprint = (rc > g.foil_inner_mm) & (rc < g.foil_outer_mm)
    owner = np.zeros(len(zc), int)
    for j, (lo, hi) in enumerate(g.foil_z_mm, 1):
        owner[(lo < zc) & (zc < hi)] = j
    layer = footprint[:, None] * owner
    traces = _trace(g, r, z, potentials, count)
    impedance = np.zeros((len(potentials), len(potentials)), complex)
    heat = np.zeros((len(g.foil_z_mm), *impedance.shape), complex)
    weights = _spacer_weights(g, r, z)
    spacers = np.zeros((len(weights), *impedance.shape), complex)
    for i, values in enumerate(traces, 1):
        matrix, boundary, forms, magnetic = _assemble(r, z, 2*i, layer, rho, omega)
        loaded, x = _condense(matrix, boundary, values)
        vacuum, idx, _, _ = _assemble(r, z, 2*i, np.zeros_like(layer), rho, omega)
        empty, _ = _condense(vacuum, idx, values)
        impedance += loaded - empty
        for a, labels, w in forms:
            current = (a @ x) * np.sqrt(np.pi*w.ravel())[:, None]
            for j in range(len(heat)):
                part = current[labels.ravel() == j+1]
                heat[j] += part.conj().T @ part
        for component, operator in enumerate(magnetic):
            h = operator @ x
            for j, span in enumerate(weights):
                indices, root = span[component]
                part = h[indices] * root[:, None]
                spacers[j] += part.conj().T @ part
    return impedance, heat, spacers


def ring_response(g, mesh, r, z, rho, matrix, cells, conductances, observed, source, omega):
    """Couple the meridian flux and the even-order eddies at the air trace.

    Introduce the projected trace amplitudes as extra generalized currents.
    The mean problem already stores their window energy. Subtract this from
    the full-space normalized Gram and shift the reference by the distributed
    source used by the air solve. The modal reaction uses one common port for
    net turns and one for every trace amplitude.
    """
    from planar_magnetics_air_return import _air_grid
    from planar_magnetics_reaction import responses

    d, ref, modes = responses(g, mesh, r, z)
    angular, heat, spacers = _angular(g, mesh, rho, omega, (_air_grid(g, mesh), *modes))
    n, k = len(cells), len(modes)
    scale = 2j*np.pi*omega
    size = matrix.shape[0]
    idx = np.concatenate(cells)
    owner = np.repeat(np.arange(n), list(map(len, cells)))
    weights = sp.coo_matrix((np.concatenate(conductances), (idx, owner)), shape=(size, n)).tocsc()
    port = sp.diags(np.asarray(weights.sum(axis=0)).ravel())
    block = sp.bmat([[matrix, -weights], [-scale*weights.T, port]], format="csc")
    b = np.column_stack((np.broadcast_to(source[:, None], (size, n)), d))
    rhs = np.vstack((-b[1:], np.eye(n, n+k)))
    solved = splu(block[1:,1:], permc_spec="MMD_AT_PLUS_A").solve(rhs)
    u = np.vstack([np.zeros((1,n+k)),solved[:size-1]])
    voltage = solved[size-1:]
    terminal = -scale*(b.T @ u)
    terminal[:n] += voltage

    projection = np.zeros((k+1, n+k))
    projection[0, :n] = 1.
    projection[1:, n:] = np.eye(k)
    static = splu(matrix.real[1:, 1:].tocsc(), permc_spec="MMD_AT_PLUS_A")
    # G = 2π K0^-1 with one grounded flux cell. The static correction
    # q = DᵀG(J - ref sum(I)) follows from varying q at fixed J. The
    # window solve already includes DᵀGD from the unknown flux response.
    gram = 2*np.pi*(d[1:].T @ static.solve(np.column_stack((ref[1:] - source[1:], d[1:]))))
    angular[1:, 1:] += 1j*omega*(np.eye(k)-gram[:, 1:])
    angular[1:, 0] += 1j*omega*gram[:, 0]
    angular[0, 1:] += 1j*omega*gram[:, 0]
    terminal += projection.T @ angular @ projection

    amplitudes = np.linalg.solve(terminal[n:, n:], -terminal[n:, :n])
    basis = np.vstack((np.eye(n), amplitudes))
    currents = (voltage[owner] - scale*u[idx]) @ basis
    lift = projection @ basis
    return (u[observed] @ basis, terminal[:n] @ basis, currents,
            lift.conj().T @ heat @ lift, lift.conj().T @ spacers @ lift)
