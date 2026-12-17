"""Static 3D ferrite return of a symmetric ER or EQ pair with finite joints.

Solve div(mu grad V) = 0 in a quadrant of the upper half for one net
ampere-turn. Half of the post-to-leg potential difference lies above the
midplane. Each face cell sees its own half-cell of ferrite in series with
the actual length of nonmagnetic joint. The pole and the two discrete legs
can have different gaps. The high-permeability approximation neglects
normal flux through the other ferrite surfaces in this subproblem.
The air and winding domains supply the spatial fringe and leakage fields.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

_MU0 = 4e-7 * np.pi


@dataclass(frozen=True)
class CoreFlux:
    """Cell centers in the original geometry datum and potential in A per At.

    potential[k,j,i] uses (x_mm[i], y_mm[j]) and either post_z_mm[k]
    on the post or z_mm[k] on legs and yoke. NaN denotes air.
    first_plate is the z index of the first yoke cell above the window.
    Reflect x and y evenly. Reflect z about the joint with a sign reversal.
    """
    permeance_H: float
    x_mm: np.ndarray
    y_mm: np.ndarray
    z_mm: np.ndarray
    potential: np.ndarray
    first_plate: int
    # The post and leg extrusions have different heights after grinding.
    # z_mm indexes legs and yoke. The following coordinates index the post.
    post_z_mm: np.ndarray
    # Mean potential drop at the post from symmetry plane to ferrite, A/At.
    post_drop: float


def joint_midplane_mm(g):
    """Odd potential symmetry is about the middle of the bond, in PCB mm."""
    return .5 * (g.leg_z_mm[0][1] + g.leg_z_mm[1][0])


def supports_core_flux(geometry):
    """Require two reflected halves, a continuous yoke and a common midplane."""
    if geometry.mu_r <= 1.:
        return False
    poles, legs, plates = geometry.pole_z_mm, geometry.leg_z_mm, geometry.plate_z_mm
    if any(len(pair) != 2 for pair in (poles, legs, plates)):
        return False
    mid = joint_midplane_mm(geometry)
    def reflected(pair):
        (a, b), (c, d) = pair
        return (a < b and b <= c and c < d and abs(a+d-2*mid) < 1e-10
                and abs(b+c-2*mid) < 1e-10)
    return (all(reflected(pair) for pair in (legs, poles, plates))
            and plates[0][1] == legs[0][0] == poles[0][0]
            and plates[1][0] == legs[1][1] == poles[1][1]
            and poles[1][0] >= legs[1][0])


def core_permeance_H(geometry, mesh="standard"):
    """Return the static permeance of the ferrite pair in H per turn squared."""
    return core_flux(geometry, mesh).permeance_H


def core_flux(geometry, mesh="standard"):
    """Return the unit-MMF core solution for build_geometry's nominal outlines."""
    if not supports_core_flux(geometry):
        raise ValueError("3D core flux requires two matching ferrite halves about a shared midplane.")
    if mesh not in ("standard", "fine"):
        raise ValueError("Expected standard or fine core mesh.")
    leg, ceiling = geometry.leg_z_mm[1]
    bottom, top = geometry.plate_z_mm[1]
    # Measure intervals directly to retain small gaps at arbitrary PCB offsets.
    half_post = .5*(geometry.pole_z_mm[1][0] - geometry.pole_z_mm[0][1])
    half_leg = .5*(leg - geometry.leg_z_mm[0][1])
    height = round(ceiling-leg, 12)
    cut = half_post-half_leg
    # In ferrite-equivalent mm the interface contributes mu_r times its
    # physical length. At contact this vanishes for every permeability.
    geom_mm, x, y, z, potential, first_plate, drop = _solve(
        geometry.plate_polygon_mm, geometry.one_leg_polygon_mm,
        geometry.pole_radius_mm, height, round(top-bottom, 12), mesh,
        cut, geometry.mu_r*half_post, geometry.mu_r*half_leg)
    z_mm = z + leg
    post_z_mm = z_mm[:first_plate] + cut * (1 - z[:first_plate]/height)
    z_mm.flags.writeable = post_z_mm.flags.writeable = False
    return CoreFlux(float(geom_mm * 1e-3 * _MU0 * geometry.mu_r),
                    x, y, z_mm, potential, first_plate, post_z_mm, drop)


def _preconditioner(matrix, lines):
    """Jacobi with optional tridiagonal blocks for shortened post columns."""
    diagonal = matrix.diagonal()
    inv = 1. / diagonal
    if lines is None:
        return lambda r: inv*r
    # Factor all the independent z lines at once (symmetric LDLᵀ).
    # This changes only the convergence rate, never the physical operator.
    d = diagonal[lines]
    off = matrix[lines[1:].ravel(), lines[:-1].ravel()]
    sub = np.asarray(off).reshape(lines[1:].shape).copy()
    for i in range(len(sub)):
        sub[i] /= d[i]
        d[i+1] -= sub[i]**2 * d[i]
    d_inv = 1. / d

    def apply(r):
        out = inv*r
        work = r[lines]
        for i in range(len(sub)):
            work[i+1] -= sub[i]*work[i]
        work *= d_inv
        for i in range(len(sub)-1, -1, -1):
            work[i] -= sub[i]*work[i+1]
        out[lines] = work
        return out

    return apply


def _solve_system(matrix, rhs, lines=None):
    """Preconditioned CG using local reductions, without threaded BLAS."""
    precondition = _preconditioner(matrix, lines)
    u = np.zeros_like(rhs)
    residual = rhs.copy()
    p = precondition(residual)
    dot = np.einsum
    norm = dot("i,i->", residual, p)
    if norm == 0:
        return u
    target = norm * 1e-20
    for _ in range(2000):
        ap = matrix @ p
        alpha = norm / dot("i,i->", p, ap)
        u += alpha * p
        residual -= alpha * ap
        pre = precondition(residual)
        next_norm = dot("i,i->", residual, pre)
        if next_norm < target:
            return u
        p *= next_norm / norm
        p += pre
        norm = next_norm
    raise RuntimeError("3D core flux solve did not converge.")


@lru_cache(maxsize=8)
def _solve(yoke_polygon, leg_polygon, radius, window, thickness, mesh,
           cut, post_joint, leg_joint):
    from scipy.sparse import coo_matrix
    from planar_magnetics_toolkit import _polygon_grid_mask

    yoke = np.asarray(yoke_polygon)
    hx, hy = np.abs(yoke).max(axis=0)
    # Keep resolution proportional to part size and align the core-window
    # corners exactly with the z grid. Midpoint integration of partial
    # cross sections resolves the round post, leg tips and recesses.
    step = max(hx, hy) / (64 if mesh == "standard" else 96)
    nx, ny, nw, nt = np.ceil(np.array([hx, hy, window, thickness])/step).astype(int)
    dx, dy = hx/nx, hy/ny
    dz = np.r_[np.full(nw, window/nw), np.full(nt, thickness/nt)]
    samples = 8
    xs = (np.arange(nx*samples) + .5)*dx/samples
    ys = (np.arange(ny*samples) + .5)*dy/samples

    def fraction(mask):
        return mask.reshape(ny, samples, nx, samples).mean(axis=(1, 3))

    post = fraction(xs[None, :]**2 + ys[:, None]**2 <= radius**2)
    leg = fraction(_polygon_grid_mask(np.asarray(leg_polygon), xs, ys))
    plate = fraction(_polygon_grid_mask(yoke, xs, ys))
    if not post.any() or not leg.any() or np.any((post > 0) & (leg > 0)):
        raise ValueError("The core mesh cannot resolve separate post and leg faces.")

    fill = np.array([leg+post]*nw + [plate]*nt)
    active = fill > 0
    indices = np.cumsum(active).reshape(fill.shape) - 1
    n = indices.max() + 1
    # Face permeances in mm, with a shared face limited to the smaller
    # of the two fill fractions. Each face flux cancels in the global sum.
    # At a given k below the yoke the post and legs are disjoint. Their
    # coordinates can be stretched separately without adding sliver cells.
    # All distances are physical ferrite lengths, including at the yoke.
    depth = np.broadcast_to(dz[:, None, None], fill.shape).copy()
    if cut:
        if cut >= window:
            raise ValueError("Post cut must leave positive ferrite height.")
        depth[:nw, post > 0] = (window-cut)/nw
    edges = []
    for axis in range(3):
        lo, hi = [slice(None)]*3, [slice(None)]*3
        lo[axis], hi[axis] = slice(None, -1), slice(1, None)
        lo, hi = tuple(lo), tuple(hi)
        if axis == 0:
            scale = 2*dx*dy / (depth[lo] + depth[hi])
        elif axis == 1:
            scale = dx*depth[lo]/dy
        else:
            scale = dy*depth[lo]/dx
        g = np.minimum(fill[lo], fill[hi]) * scale
        both = g > 0
        edges.append((-g[both], indices[lo][both], indices[hi][both]))
    values, rows, cols = map(np.concatenate, zip(*edges))
    a = coo_matrix((values, (rows, cols)), shape=(n, n)).tocsr()
    a = a + a.T
    # Robin conditions after eliminating the face potentials. Each column
    # sees its actual face area A and reluctance (dz/2 + mu_r*s)/A in
    # normalized units. s=0 gives the original contact problem exactly.
    boundary = np.zeros(n)
    rhs = np.zeros(n)
    bottom = indices[0][active[0]]
    post_g = post[active[0]] * (dx*dy / (.5*(window-cut)/nw + post_joint))
    leg_g = leg[active[0]] * (dx*dy / (.5*dz[0] + leg_joint))
    boundary[bottom] = post_g + leg_g
    rhs[bottom] = .5 * post_g
    a.setdiag(boundary - a.sum(axis=1).A1)
    # A nearly removed post can place the full axial mesh within one
    # lateral cell. Solve its stiff stacks together in the preconditioner.
    lines = indices[:nw, post > 0] if nw > 1 and window-cut < step else None
    solution = _solve_system(a, rhs, lines)
    # Flux at the post, normalized to one ampere-turn over the pair.
    # Four x,y quadrants in parallel; the two z halves are in series.
    geom_mm = 4 * np.sum(rhs * (1 - 2*solution))
    v = np.full(fill.shape, np.nan)
    v[active] = solution
    x, y = (np.arange(nx)+.5)*dx, (np.arange(ny)+.5)*dy
    z = np.cumsum(dz) - .5*dz
    for array in (x, y, z, v):
        array.flags.writeable = False
    # Mean post drop = flux * half-gap / (mu0 * area) for unit MMF.
    drop = float(geom_mm * post_joint / (4 * dx * dy * post.sum()))
    return geom_mm, x, y, z, v, nw, drop
