"""Axisymmetric harmonic eddy-current solution for individually excited annular foils.

Foil ports have a common positive azimuthal sense. Their RMS complex currents
describe net currents; induced eddies are resolved inside the copper even at
zero net current. An external circuit connects these ports into winding turns.
The surrounding air and linear ferrite carry magnetic flux but dissipate no
power in this winding-loss calculation.
"""
from contextlib import nullcontext
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, pi
from threading import Lock

import numpy as np


_MU0 = 4e-7 * pi
_factor_lock = Lock()


@dataclass(frozen=True)
class FoilSolution:
    impedance: np.ndarray             # sheet voltage per unit sheet current, ohms
    region_resistance: np.ndarray     # [heated sheet, driven sheet, driven sheet]
    dc_resistance_ohm: np.ndarray     # exact DC result for each modeled annulus
    mesh_shape: tuple                 # (radial cells, axial cells)


def _graded_edges(breaks, edge_size, max_size, growth):
    """Conforming cells, geometrically graded away from prescribed interfaces."""
    pieces = []
    # Round-off from coincident layer and core faces must not create sliver cells.
    breaks = np.unique(np.round(breaks, 11))
    for left, right in zip(breaks[:-1], breaks[1:]):
        span = right - left
        step = min(edge_size, max_size)
        half = span / 2
        sizes = []
        length = 0.0
        while length + step < half:
            sizes.append(step)
            length += step
            step = min(max_size, step * growth)
        if not sizes:
            count = max(1, ceil(span / step))
            pieces.extend(np.linspace(left, right, count, endpoint=False))
            continue
        # Spread the remaining distance over the interval to avoid a tiny
        # center cell when the last geometric step almost fills the half-span.
        if (half - length) > step * 0.4:
            sizes.append(half - length)
        widths = np.array(sizes + sizes[::-1])
        widths *= span / widths.sum()
        pieces.extend(left + np.r_[0., np.cumsum(widths[:-1])])
    return np.r_[pieces, breaks[-1]]


def _mesh(geometry, rho, f_hz, refinement):
    """All dimensions from geometry in mm, solved dimensions in metres.

    Cell widths near copper edges follow the smaller of skin depth, foil
    thickness and winding width. The exterior air mesh expands geometrically.
    """
    inner, outer = geometry.foil_inner_mm, geometry.foil_outer_mm
    z_foil = np.array(geometry.foil_z_mm)
    thickness = np.min(z_foil[:, 1] - z_foil[:, 0])
    depth = 1000 * np.sqrt(rho / (pi * f_hz * _MU0))
    radial_scale = max(outer, *geometry.radial_breaks_mm)
    zmin = min(z_foil.min(), min(geometry.axial_breaks_mm))
    zmax = max(z_foil.max(), max(geometry.axial_breaks_mm))
    span = max(radial_scale, zmax - zmin)
    centre = 0.5 * (zmin + zmax)
    r_edges = [0., inner, outer, *geometry.radial_breaks_mm, 4 * span]
    z_edges = [centre - 4 * span, centre + 4 * span, *z_foil.ravel(),
               *geometry.axial_breaks_mm]
    # Resolve lateral edge currents and through-thickness skin currents, even
    # for a gap-free core. Mesh caps govern the *bulk* spacing only.
    r_small = min(thickness / 5, depth / 5, (outer - inner) / 30) / refinement
    z_small = min(thickness / 8, depth / 5) / refinement
    growth = 1 + 0.23 / refinement
    # Mesh the active device and exterior separately. The exterior is wide
    # enough to approximate open space without adding distant fine cells.
    r_stop = radial_scale
    r_device = _graded_edges([x for x in r_edges if x <= r_stop], r_small,
                              span / (32 * refinement), growth)
    r_air = _graded_edges([r_stop, 4 * span], span / (60 * refinement),
                           span / (3 * refinement), growth)
    z_device = _graded_edges([x for x in z_edges if zmin <= x <= zmax], z_small,
                              span / (64 * refinement), growth)
    air_edge = span / (80 * refinement)
    z_lower = _graded_edges([centre - 4 * span, zmin], air_edge, span / (3 * refinement), growth)
    z_upper = _graded_edges([zmax, centre + 4 * span], air_edge, span / (3 * refinement), growth)
    return (np.r_[r_device[:-1], r_air] * .001,
            np.r_[z_lower[:-1], z_device[:-1], z_upper] * .001)


def _field_matrix(r_edges, z_edges, mu_relative, copper_mass, omega):
    """FV for u=r*A_phi: -div[(mu*r)^(-1) grad u]+j*omega*sigma*u/r.

    Each face transmissivity includes both half-cell reluctances, including
    faces across air/ferrite interfaces. u vanishes on the symmetry axis
    and remote exterior boundaries.
    """
    from scipy.sparse import diags

    dr, dz = np.diff(r_edges), np.diff(z_edges)
    r = .5 * (r_edges[:-1] + r_edges[1:])
    mu = _MU0 * mu_relative
    nu = 1 / (mu * r[:, None])
    face = r_edges[1:-1]
    # Exact integral of mu*r dr across the two radial half-cells.
    radial = 2 * dz / (mu[:-1] * (face**2 - r[:-1]**2)[:, None]
                       + mu[1:] * (r[1:]**2 - face**2)[:, None])
    axial = dr[:, None] / (dz[:-1] / (2 * nu[:, :-1]) + dz[1:] / (2 * nu[:, 1:]))
    diag = np.zeros_like(mu)
    diag[:-1] += radial
    diag[1:] += radial
    diag[:, :-1] += axial
    diag[:, 1:] += axial
    diag[0] += 2 * dz / (mu[0] * r[0]**2)
    diag[-1] += 2 * dz / (mu[-1] * (r_edges[-1]**2 - r[-1]**2))
    diag[:, 0] += 2 * nu[:, 0] * dr / dz[0]
    diag[:, -1] += 2 * nu[:, -1] * dr / dz[-1]

    nr, nz = diag.shape
    # Flattening has z as the fast index. Block inter-row wraparound.
    side = np.pad(-axial, ((0, 0), (0, 1))).ravel()[:-1]
    return diags([(-radial).ravel(), side, (diag + 1j*omega*copper_mass).ravel(),
                  side, (-radial).ravel()],
                 [-nz, -1, 0, 1, nz], shape=(nr*nz, nr*nz), format="csc")


def _voltage_response(matrix, cells, conductances):
    from scipy.sparse.linalg import splu

    try:
        from threadpoolctl import threadpool_limits
    except ImportError:
        threadpool_limits = None
    active = np.concatenate(cells)
    fields = np.empty((len(active), len(cells)), dtype=complex)
    rhs = np.zeros(matrix.shape[0], dtype=complex)
    # Sparse elimination's many small BLAS operations can become orders of
    # magnitude slower with multiple BLAS workers. The setting is scoped but
    # process-wide; serialize its entry/exit when UI requests overlap.
    with _factor_lock:
        limit = threadpool_limits(limits=1, user_api="blas") if threadpool_limits else nullcontext()
        with limit:
            factor = splu(matrix, permc_spec="MMD_AT_PLUS_A")
            # Keep only the copper values of each full-domain voltage solve.
            for k, (idx, g) in enumerate(zip(cells, conductances)):
                rhs[idx] = g
                fields[:, k] = factor.solve(rhs)[active]
                rhs[idx] = 0.
    return fields


@lru_cache(maxsize=8)
def solve_foils(geometry, f_hz, resistivity_ohm_m, *, refinement=1.0):
    """Solve for all foil ports. Higher refinement increases interface resolution.

    region_resistance[k] is Hermitian and positive semidefinite. Its quadratic
    form gives the RMS Joule loss in foil k for arbitrary complex foil currents.
    In a reciprocal lossless-magnetic medium the summed matrix is real.
    Returned arrays are read-only so a repeated request can reuse the solution.
    """
    if not np.isfinite(f_hz) or f_hz < 0:
        raise ValueError("Winding-loss frequency must be finite and nonnegative.")
    if not np.isfinite(resistivity_ohm_m) or resistivity_ohm_m <= 0:
        raise ValueError("Copper resistivity must be finite and positive.")
    if not np.isfinite(refinement) or refinement <= 0:
        raise ValueError("Winding-loss mesh refinement must be finite and positive.")
    inner, outer = geometry.foil_inner_mm, geometry.foil_outer_mm
    bounds = np.asarray(geometry.foil_z_mm, dtype=float).reshape(-1, 2)
    if (len(bounds) == 0 or not (0 < inner < outer) or not np.isfinite(outer)
            or not np.isfinite(bounds).all() or np.any(bounds[:, 1] <= bounds[:, 0])):
        raise ValueError("A winding-loss field model needs copper annuli of positive dimensions.")
    ordered = bounds[np.argsort(bounds[:, 0])]
    if np.any(ordered[1:, 0] < ordered[:-1, 1] - 1e-10):
        raise ValueError("Winding-loss copper sheets overlap.")
    n = len(bounds)
    rho = resistivity_ohm_m
    dc = 2 * pi * rho / (np.diff(bounds, axis=1).ravel() * .001 * np.log(outer/inner))

    if f_hz == 0:
        impedance = np.diag(dc).astype(complex)
        regions = np.zeros((n, n, n), dtype=complex)
        ids = np.arange(n)
        regions[ids, ids, ids] = dc
        mesh_shape = (0, 0)
    else:
        r_edges, z_edges = _mesh(geometry, rho, f_hz, refinement)
        r = .5 * (r_edges[1:] + r_edges[:-1])
        z = .5 * (z_edges[1:] + z_edges[:-1])
        mesh_shape = (len(r), len(z))
        relative = np.asarray(geometry.permeability(1000*r[:, None], 1000*z[None, :]), dtype=float)
        mu = np.broadcast_to(relative, mesh_shape)
        if not np.all(np.isfinite(mu)) or np.min(mu) <= 0:
            raise ValueError("The winding-loss field requires positive finite permeability.")

        ir = np.flatnonzero((r*1000 > inner) & (r*1000 < outer))
        # g integrates sigma/(2*pi*r) dA exactly on every annular copper cell.
        # This makes the low-frequency limit independent of radial mesh density.
        g_radial = np.log(r_edges[ir+1] / r_edges[ir]) / (2*pi*rho)
        mass = np.zeros(mesh_shape)
        cells = []
        conductances = []
        for lo, hi in bounds:
            iz = np.flatnonzero((z*1000 > lo) & (z*1000 < hi))
            cells.append((ir[:, None] * len(z) + iz[None, :]).ravel())
            g = g_radial[:, None] * np.diff(z_edges)[iz]
            conductances.append(g.ravel())
            mass[np.ix_(ir, iz)] = 2*pi*g

        omega = 2*pi*f_hz
        matrix = _field_matrix(r_edges, z_edges, mu, mass, omega)
        fields = _voltage_response(matrix, cells, conductances)
        electromotive = -1j * 2*pi*omega * fields
        offsets = np.r_[0, np.cumsum([len(idx) for idx in cells])]
        admittance = np.empty((n, n), dtype=complex)
        for k, g in enumerate(conductances):
            e = electromotive[offsets[k]:offsets[k+1]]
            e[:, k] += 1.
            admittance[k] = np.einsum("i,ij->j", g, e)
        voltage = np.linalg.solve(admittance, np.eye(n))
        regions = np.empty((n, n, n), dtype=complex)
        for k, g in enumerate(conductances):
            e = electromotive[offsets[k]:offsets[k+1]]
            # Scale unit-voltage cell EMFs to unit net terminal currents.
            weighted = np.sqrt(g[:, None]) * np.einsum("ij,jk->ik", e, voltage)
            gram = np.einsum("ij,ik->jk", weighted.conj(), weighted)
            regions[k] = .5 * (gram + gram.conj().T)
        # Reciprocity makes Im(sum of regional loss matrices) vanish. Form
        # loss from the Joule integrals to avoid subtracting large reactive
        # voltages at a high-Q port. Use only the field solve for reactance.
        impedance = regions.sum(axis=0).real + 0.5j*(voltage.imag + voltage.imag.T)

    for a in (impedance, regions, dc):
        a.setflags(write=False)
    return FoilSolution(impedance, regions, dc, mesh_shape)
