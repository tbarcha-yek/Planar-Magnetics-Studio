"""Three-dimensional return field for a symmetric, ungapped ER/EQ core pair.

The source is a single ampere-turn spread uniformly over the window
height and logarithmically over the annulus. H = K - grad(Phi), where
K = e_z F(r)/window_height inside the window and zero elsewhere.
F is one up to the inner foil radius, log(ro/r)/log(ro/ri) in the winding and
zero beyond it. The divergence of this prescribed field in the air
is concentrated at the two ends of the window *outside the yoke*.
The finite-volume unknown is the scalar potential in the air, with the
ferrite surface fixed by the high-permeability core solve. Reflecting in
the joint negates Phi. The x and y symmetry planes have zero normal flux.
"""
from functools import lru_cache

import numpy as np

from planar_magnetics_core_flux import core_flux, _solve_system


def _axis(extent, cells, far, uniform_to=0.):
    """Keep inner spacing uniform. Expand the outer air grid geometrically."""
    points = list(np.linspace(0., extent, cells+1))
    step = extent / cells
    while points[-1] + step*1.5 < far:
        points.append(points[-1] + step)
        if points[-1] >= uniform_to:
            step *= 1.35
    return np.r_[points, far]


def _boundary_data(geometry, core, x, y, z):
    """Transfer the high-mu potential from cell centers to air boundary nodes."""
    from scipy.ndimage import distance_transform_edt
    from scipy.interpolate import RegularGridInterpolator
    from planar_magnetics_toolkit import _polygon_grid_mask

    leg = _polygon_grid_mask(np.asarray(geometry.one_leg_polygon_mm), x, y)
    post = x[None, :]**2 + y[:, None]**2 <= geometry.pole_radius_mm**2
    plate = _polygon_grid_mask(np.asarray(geometry.plate_polygon_mm), x, y)
    # Include horizontal/vertical edges independent of the polygon winding
    # convention. Relative roundoff at the yoke outline can change edge ties.
    for p, mask in ((geometry.one_leg_polygon_mm, leg), (geometry.plate_polygon_mm, plate)):
        mask |= _polygon_grid_mask(np.asarray(p), x*(1-1e-12), y*(1-1e-12))

    joint, ceiling = geometry.leg_z_mm[1]
    top = geometry.plate_z_mm[1][1]
    height = ceiling-joint
    surface = np.zeros((len(z), len(y), len(x)))
    fixed = np.zeros(surface.shape, dtype=bool)
    for solid, indices, levels, subtract in (
            (post, slice(None, core.first_plate), z < height, True),
            (leg, slice(None, core.first_plate), z < height, False),
            (plate, slice(core.first_plate, None), (z >= height) & (z <= top-joint), False)):
        # Extend the nearest interior sample through the last half cell.
        # Every slice through a given extrusion has the same cross-section.
        v = core.potential[indices]
        ij = distance_transform_edt(np.isnan(v[0]), return_distances=False, return_indices=True)
        vol = v[:, ij[0], ij[1]]
        axes = (core.z_mm[indices]-joint, core.y_mm, core.x_mm)
        interpolator = RegularGridInterpolator(axes, vol, bounds_error=False, fill_value=None)
        k, j, i = np.nonzero(levels[:, None, None] & solid[None, :, :])
        coords = np.column_stack([np.clip(a, b[0], b[-1]) for a, b in zip((z[k], y[j], x[i]), axes)])
        values = interpolator(coords)
        if subtract:
            values -= (height-z[k])/(2*height)
        surface[k, j, i] = values
        fixed[k, j, i] = True
    fixed[0] = fixed[-1] = fixed[:, -1] = fixed[:, :, -1] = True
    surface[0] = 0.
    return fixed, surface


def _weights(axis):
    """Control-volume widths for unknowns at nodes including symmetry planes."""
    widths = np.diff(axis)
    return .5*(np.r_[0., widths] + np.r_[widths, 0.])


@lru_cache(maxsize=4)
def _air_grid(geometry, mesh, copper_radius=0., box=None):
    from scipy.sparse import coo_matrix
    from scipy.interpolate import RegularGridInterpolator

    core = core_flux(geometry, mesh)
    joint, ceiling = geometry.leg_z_mm[1]
    height = ceiling-joint
    top = geometry.plate_z_mm[1][1]-joint
    hx, hy = np.max(np.abs(geometry.plate_polygon_mm), axis=0)
    far = 5*max(hx, hy, top)
    # An external pad may extend well beyond the short edge of the
    # return plate. Resolve gradients there before stretching into air.
    xmax, ymax, zmax = box or (far, far, far)
    x = _axis(hx, len(core.x_mm), xmax, copper_radius)
    y = _axis(hy, len(core.y_mm), ymax, copper_radius)
    z = np.r_[np.linspace(0., height, core.first_plate, endpoint=False),
              height + _axis(top-height, len(core.z_mm)-core.first_plate, zmax-height)]
    # Avoid displacing the top plate surface by floating-point roundoff.
    z[len(core.z_mm)] = top
    z[-1] = zmax
    fixed, surface = _boundary_data(geometry, core, x, y, z)
    if box is not None:
        # The T-omega comparison region has insulating magnetic walls.
        # Omit the exterior face conductance (homogeneous Neumann) and
        # keep the zero-potential odd symmetry plane at the joint.
        fixed[-1] = fixed[1:, -1] = fixed[1:, :, -1] = False

    dx, dy, dz = map(_weights, (x, y, z))
    # Integrate -div K in each air control volume. The z=0 jump is on a
    # prescribed odd-symmetry plane and the opposite yoke is its mirror.
    source = np.zeros_like(surface)
    ri, ro = geometry.foil_inner_mm, geometry.foil_outer_mm
    r = np.hypot(y[:, None], x[None, :])
    enclosed = np.log(ro / np.clip(r, ri, ro)) / np.log(ro/ri)
    source[core.first_plate] = dy[:, None] * dx[None, :] * enclosed / (2*height)

    idx = np.cumsum(~fixed).reshape(fixed.shape) - 1
    n = idx.max()+1
    conductances = (dy[None, :, None]*dx[None, None, :]/np.diff(z)[:, None, None],
                    dz[:, None, None]*dx[None, None, :]/np.diff(y)[None, :, None],
                    dz[:, None, None]*dy[None, :, None]/np.diff(x)[None, None, :])
    diagonal = np.zeros_like(source)
    edges = []
    for axis, g in enumerate(conductances):
        lo, hi = [slice(None)]*3, [slice(None)]*3
        lo[axis], hi[axis] = slice(None, -1), slice(1, None)
        lo, hi = tuple(lo), tuple(hi)
        diagonal[lo] += g
        diagonal[hi] += g
        source[lo] += g * surface[hi]
        source[hi] += g * surface[lo]
        both = ~(fixed[lo] | fixed[hi])
        edges.append((-g[both], idx[lo][both], idx[hi][both]))
    vals, rows, cols = map(np.concatenate, zip(*edges))
    del edges, conductances
    a = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    a = a + a.T
    a.setdiag(diagonal[~fixed])
    del vals, rows, cols, diagonal, idx
    surface[~fixed] = _solve_system(a, source[~fixed])
    return RegularGridInterpolator((z, y, x), surface)


def window_potential(geometry, mesh, r_mm, z_mm, copper_radius=0., box=None):
    """Return angular mean Phi (A per At) at broadcastable r,z samples in mm.

    z uses geometry.foil_z_mm's datum. Queries should lie inside the core
    window or on its boundary. Only a quarter revolution needs sampling.
    """
    solver = _air_grid(geometry, mesh, copper_radius, box)
    r, z = np.broadcast_arrays(r_mm, z_mm)
    dz = z - geometry.leg_z_mm[1][0]
    n = 96 if mesh == "standard" else 144
    angles = (np.arange(n)+.5)*(.5*np.pi/n)
    c, s = np.cos(angles), np.sin(angles)
    values = solver((np.abs(dz)[..., None], r[..., None]*s, r[..., None]*c))
    return values.mean(axis=-1) * np.sign(dz)
