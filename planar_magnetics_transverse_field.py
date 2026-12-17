"""Magnetic energy of the through-foil currents in the coupled copper solve.

For a planar bond pattern G and a normalized nonconstant depth mode p_n,
the upward current density is -div(G) F_n(u), with F_n the primitive of p_n
from the bottom face. The factors of copper thickness here come from dz.
The planar components already enter the sheet operators. In free space the
Neumann dot product couples this component only to other vertical currents.
"""
import numpy as np
from scipy import special

from planar_magnetics_sheet_field import _polar_transform


def vertical_spectrum(coords, divergence, pitch, grid):
    """Transform div(G) at cell centers, with the sheet kernel normalization.

    Coordinates are mm, pitch is m, and the last axis indexes the additional
    planar patterns. No azimuthal mean is removed from the z component.
    """
    transform, scale, _, _ = _polar_transform(coords, pitch, grid)
    modes = divergence.shape[-1]
    result = np.empty((len(scale), modes), dtype=np.complex64)
    for first in range(0, modes, 4):
        columns = slice(first, first+4)
        result[:, columns] = scale[:, None]*transform(divergence[:, :, columns])
    return result


def _shell_gram(a, b, grid):
    """Real products of conjugate-paired waves on each polar shell."""
    _, _, starts, counts, _ = grid
    return np.array([(a[i:i+n].conj().T @ b[i:i+n]).real
                     for i, n in zip(starts, counts)])


def _axial_spectrum(centers, radius, grid):
    """Axial cylinder moments [1, sqrt(2) cos, sqrt(2) sin], with lengths in mm.

    q is the angular integral of wall current per moment. Its transform
    uses the angular average, with no extra circumference multiplier.
    """
    k, theta, _, counts, dk = grid
    x, y = np.asarray(centers).T*.001
    u, v = np.cos(theta), np.sin(theta)
    ka = k*radius*.001
    dipole = -1j*np.sqrt(2.)*special.j1(ka)
    moments = np.column_stack((special.j0(ka), u*dipole, v*dipole))
    moments *= np.sqrt(1.e-7*dk/np.repeat(counts, counts))[:, None]
    result = np.empty((len(k), len(centers), 3), dtype=np.complex64)
    for j, (cx, cy) in enumerate(zip(x, y)):
        phase = np.exp(-1j*k*(u*cx+v*cy))
        result[:, j] = phase[:, None]*moments
    return result.reshape(len(k), -1)


def _panel_kernel(k, bound, intervals, primitive):
    """Integral of F_n times exp(-k |z-z'|) over foil and panel, in m².

    Integrate the panel coordinate exactly, using expm1 for short panels.
    Split the foil at any interior panel endpoint for smooth quadrature.
    """
    a, b = bound
    order = len(primitive)-1
    nodes, weights = np.polynomial.legendre.leggauss(max(12, order+3))
    norm = np.sqrt(2*np.arange(order+1)+1)
    result = np.zeros((len(intervals), order-1, len(k)))
    for row, (lo, hi) in zip(result, intervals):
        cuts = [a] + [p for p in (lo, hi) if a < p < b] + [b]
        for x, y in zip(cuts, cuts[1:]):
            z = .5*((x+y) + (y-x)*nodes)
            depths = np.polynomial.legendre.legvander(2*(z-a)/(b-a)-1, order)
            basis = (depths*norm) @ primitive
            if x >= hi or y <= lo:
                distance = z-hi if x >= hi else lo-z
                panel = np.exp(-distance[:, None]*k)*(-np.expm1(-k*(hi-lo))/k)
            else:
                panel = -(np.expm1(-(z-lo)[:, None]*k)
                          + np.expm1(-(hi-z)[:, None]*k))/k
            row += (.5*(y-x)*basis.T*weights) @ panel
    return result


def _panel_cross(panels, radius, profiles, active, grid, bounds, primitive):
    """Mutual H with each downward panel mode, in compact foil coordinates.

    Both the prescribed downward q and the -div(G) F_n term carry a minus
    sign relative to +z, giving a positive product in this convention.
    """
    if not panels:
        return None
    centers, slots = np.unique([p.center for p in panels], axis=0, return_inverse=True)
    intervals, levels = np.unique([(p.bottom, p.top) for p in panels], axis=0,
                                  return_inverse=True)
    intervals = intervals*.001
    slots, levels = slots.ravel(), levels.ravel()
    circle = _axial_spectrum(centers, radius, grid)
    k = grid[0][grid[2]]
    matrix = np.empty((len(panels)*3, active[-1].stop))
    for key in dict.fromkeys(key for key, _ in profiles):
        layers = [i for i, (label, _) in enumerate(profiles) if label == key]
        spectrum = profiles[layers[0]][1]
        if not spectrum.shape[1]:
            continue
        gram = _shell_gram(circle, spectrum, grid)
        gram = gram.reshape(len(k), len(centers), -1).transpose(1, 0, 2)
        for i in layers:
            kernel = _panel_kernel(k, bounds[i], intervals, primitive)
            for start in range(0, len(panels), 32):
                part = slice(start, start+32)
                prod = kernel[levels[part]] @ gram[slots[part]]
                values = prod.reshape(len(prod), prod.shape[1], 3, -1).transpose(0, 2, 1, 3)
                matrix[3*start:3*(start+len(prod)), active[i]] = values.reshape(3*len(prod), -1)
    return matrix


def vertical_operators(profiles, slices, grid, bounds, order, panels=(), radius=None, pins=None):
    """Return compact z-z inductance, full sheet indices and two mutual matrices.

    Each sheet slice is depth-major. The last columns of every nonconstant
    depth block contain the transverse patterns. Bounds are bottom/top pairs
    in m in the same top-to-bottom order as the planar solver. Cylinders
    use the mm convention of wall_panels and LeadFixture.
    """
    from planar_magnetics_coupled import _depth_kernel
    from planar_magnetics_transverse import primitive_matrix

    primitive = primitive_matrix(order)
    active, rows = [], []
    end = 0
    for (_, spec), sl in zip(profiles, slices):
        width = spec.shape[1]
        columns = np.arange(sl.start, sl.stop).reshape(order, -1)
        take = columns[1:, columns.shape[1]-width:].ravel()
        rows.append(take)
        active.append(slice(end, end+len(take)))
        end += len(take)

    k = grid[0][grid[2]]
    matrix = np.zeros((end, end))
    cache = {}
    for i, (key_a, a) in enumerate(profiles):
        for j, (key_b, b) in enumerate(profiles[:i+1]):
            key = key_a, key_b
            if not a.shape[1] or not b.shape[1]:
                continue
            if key not in cache:
                cache[key] = _shell_gram(a, b, grid)
            # Kernel rows belong to the upper foil j and columns to i.
            # F_n is an exact two-term combination of p_(n+1), p_(n-1).
            weights = primitive.T @ _depth_kernel(k, bounds[j], bounds[i], order+1) @ primitive
            weights *= (bounds[i][1]-bounds[i][0])*(bounds[j][1]-bounds[j][0])
            block = np.tensordot(weights, cache[key], axes=(0, 0)).transpose(1, 2, 0, 3)
            block = block.reshape((order-1)*a.shape[1], -1)
            if i == j:
                block = .5*(block+block.T)
            matrix[active[i], active[j]] = block
            matrix[active[j], active[i]] = block.T
    del cache
    args = profiles, active, grid, bounds, primitive
    via_cross = _panel_cross(panels, radius, *args)
    pin_cross = None if pins is None else _panel_cross(pins.panels, pins.radius, *args)
    return matrix, np.concatenate(rows), via_cross, pin_cross
