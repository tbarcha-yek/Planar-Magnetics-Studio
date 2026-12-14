"""Static 3D ferrite response of an ungapped, symmetric ER or EQ pair.

For one net ampere-turn, cut the post at the symmetry plane. Scalar
potential is +1/2 above and -1/2 below that cut, and zero in the middle of
both return legs. Solve div(mu grad V) = 0 in one quadrant of the upper
half, with zero normal flux on all other faces. This is the high-permeability
limit for the *core* field. Air leakage and copper currents are separate
problems. There is no fitted path length or material correction.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

_MU0 = 4e-7 * np.pi


@dataclass(frozen=True)
class CoreFlux:
    """Cell centers in the original geometry datum and potential in A per At.

    potential[k,j,i] corresponds to (x_mm[i], y_mm[j], z_mm[k]); NaN denotes
    air. first_plate is the z index of the first yoke cell above the window.
    Reflect x and y evenly. Reflect z about the joint with a sign reversal.
    """
    permeance_H: float
    x_mm: np.ndarray
    y_mm: np.ndarray
    z_mm: np.ndarray
    potential: np.ndarray
    first_plate: int


def supports_core_flux(geometry):
    """The ferrite cut requires two magnetic halves touching at all poles."""
    # An air-core reference preserves the nominal part geometry but assigns
    # mu_r=1 throughout. Cropping that field to the winding window would
    # impose an artificial high-permeability boundary at the former yokes.
    if geometry.mu_r <= 1.:
        return False
    poles, legs, plates = geometry.pole_z_mm, geometry.leg_z_mm, geometry.plate_z_mm
    if len(poles) != 2 or len(legs) != 2 or len(plates) != 2:
        return False
    def symmetric(pair):
        (lo, hi), (a, b) = pair
        return hi > lo and abs((hi-lo) - (b-a)) < 1e-10
    return (poles == legs and legs[0][1] == legs[1][0]
            and plates[0][1] == legs[0][0] and plates[1][0] == legs[1][1]
            and symmetric(legs) and symmetric(plates))


def core_permeance_H(geometry, mesh="standard"):
    """Return the static permeance of the ferrite pair in H per turn squared."""
    return core_flux(geometry, mesh).permeance_H


def core_flux(geometry, mesh="standard"):
    """Return the unit-MMF core solution for build_geometry's nominal outlines."""
    if not supports_core_flux(geometry):
        raise ValueError("3D core flux requires matching ungapped ferrite halves without a bondline.")
    if mesh not in ("standard", "fine"):
        raise ValueError("Expected standard or fine core mesh.")
    joint, ceiling = geometry.leg_z_mm[1]
    bottom, top = geometry.plate_z_mm[1]
    # The same normalized field serves all frequencies, stack placements and
    # linear permeabilities. Keep only the compact result, never the matrix.
    geom_mm, x, y, z, potential, first_plate = _solve(
        geometry.plate_polygon_mm, geometry.one_leg_polygon_mm,
        geometry.pole_radius_mm, round(ceiling-joint, 12), round(top-bottom, 12), mesh)
    z_mm = z + joint
    z_mm.flags.writeable = False
    return CoreFlux(float(geom_mm * 1e-3 * _MU0 * geometry.mu_r),
                    x, y, z_mm, potential, first_plate)


def _solve_system(matrix, rhs):
    """Jacobi-preconditioned CG using local reductions, without threaded BLAS."""
    inv = 1. / matrix.diagonal()
    u = np.zeros_like(rhs)
    residual = rhs.copy()
    p = inv * residual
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
        pre = inv * residual
        next_norm = dot("i,i->", residual, pre)
        if next_norm < target:
            return u
        p *= next_norm / norm
        p += pre
        norm = next_norm
    raise RuntimeError("3D core flux solve did not converge.")


@lru_cache(maxsize=8)
def _solve(yoke_polygon, leg_polygon, radius, window, thickness, mesh):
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
    edges = []
    scales = (2*dx*dy/(dz[:-1]+dz[1:]), dx*dz/dy, dy*dz/dx)
    for axis, scale in enumerate(scales):
        lo, hi = [slice(None)]*3, [slice(None)]*3
        lo[axis], hi[axis] = slice(None, -1), slice(1, None)
        lo, hi = tuple(lo), tuple(hi)
        g = np.minimum(fill[lo], fill[hi]) * scale[:, None, None]
        both = g > 0
        edges.append((-g[both], indices[lo][both], indices[hi][both]))
    values, rows, cols = map(np.concatenate, zip(*edges))
    a = coo_matrix((values, (rows, cols)), shape=(n, n)).tocsr()
    a = a + a.T
    # The two Dirichlet planes lie a half cell from the first cell centers.
    boundary = np.zeros(n)
    rhs = np.zeros(n)
    bottom = indices[0][active[0]]
    boundary[bottom] = fill[0][active[0]] * (2*dx*dy/dz[0])
    rhs[bottom] = post[active[0]] * (dx*dy/dz[0])
    a.setdiag(boundary - a.sum(axis=1).A1)
    solution = _solve_system(a, rhs)
    # Flux at the post, normalized to one ampere-turn over the pair.
    # Four x,y quadrants in parallel; the two z halves are in series.
    geom_mm = 4 * np.sum(rhs * (1 - 2*solution))
    v = np.full(fill.shape, np.nan)
    v[active] = solution
    x, y = (np.arange(nx)+.5)*dx, (np.arange(ny)+.5)*dy
    z = np.cumsum(dz) - .5*dz
    for array in (x, y, z, v):
        array.flags.writeable = False
    return geom_mm, x, y, z, v, nw
