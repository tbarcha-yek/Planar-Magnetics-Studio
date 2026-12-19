"""Harmonic eddy-current solution for individually excited annular foils.

Foil ports have a common positive azimuthal sense. Their RMS complex currents
describe net currents; induced eddies are resolved inside the copper even at
zero net current. An external circuit connects these ports into winding turns.
The surrounding air and linear ferrite carry magnetic flux but dissipate no
power in this winding-loss calculation.
"""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, pi
from threading import Lock
from typing import Optional

import numpy as np
from planar_magnetics_field_geometry import dielectric_spans_mm


_MU0 = 4e-7 * pi
_factor_lock = Lock()


@dataclass(frozen=True)
class FoilSolution:
    impedance: np.ndarray             # sheet voltage per unit sheet current, ohms
    region_resistance: np.ndarray     # [heated sheet, driven sheet, driven sheet]
    dc_resistance_ohm: np.ndarray     # exact DC result for each modeled annulus
    mesh_shape: tuple                 # (radial cells, axial cells)
    # [spacer, foil, foil]; 0.5 * I_rms† L I_rms is the mean joules in the
    # annular dielectric span. The DC resistance-only shortcut has no field.
    spacer_inductance_H: Optional[np.ndarray] = None
    # Nonnegative excess heat integral in the 1 mm² mirror probe (per foil).
    # This overlaps the foil integral and is populated for the finite-sheet model.
    mirror_excess_ohm: Optional[np.ndarray] = None


def _mirror_radial_fractions(edges_mm):
    """Fraction of each annular conductance inside x=[5,6], y=[3,4] mm.

    Conductance within an annular cell is proportional to dθ dr/r. The
    acceptance angle changes formula only at the four corner radii. The
    reflected negative-y patch has the same weights in an axisymmetric field.
    """
    from math import acos, asin, hypot, log, tau
    from scipy.integrate import quad

    corners = sorted(hypot(x, y) for x in (5., 6.) for y in (3., 4.))
    def density(r):
        low = max(asin(3./r), acos(min(1., 6./r)))
        high = min(asin(4./r), acos(5./r))
        return max(0., high - low) / (tau * r)

    fractions = np.zeros(len(edges_mm) - 1)
    for i, (r0, r1) in enumerate(zip(edges_mm, edges_mm[1:])):
        lo, hi = max(r0, corners[0]), min(r1, corners[-1])
        if hi > lo:
            breaks = [v for v in corners if lo < v < hi]
            integral, _ = quad(density, lo, hi, points=breaks)
            fractions[i] = integral / log(r1 / r0)
    return fractions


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


def _face_reluctances(r_edges, z_edges, mu):
    """Half-cell integrals of mu*r along the flux paths between centers."""
    dr, dz = np.diff(r_edges), np.diff(z_edges)
    r = .5 * (r_edges[:-1] + r_edges[1:])
    nu = 1 / (mu * r[:, None])
    face = r_edges[1:-1]
    radial_left = 0.5 * mu[:-1] * (face**2 - r[:-1]**2)[:, None] / dz
    radial_right = 0.5 * mu[1:] * (r[1:]**2 - face**2)[:, None] / dz
    axial_bottom = dz[:-1] / (2 * nu[:, :-1] * dr[:, None])
    axial_top = dz[1:] / (2 * nu[:, 1:] * dr[:, None])
    return radial_left, radial_right, axial_bottom, axial_top


def _field_matrix(r_edges, z_edges, mu_relative, copper_mass, omega, *, window=False):
    """FV for u=r*A_phi, with u=0 on the axis and remote exterior boundaries."""
    from scipy.sparse import diags

    dr, dz = np.diff(r_edges), np.diff(z_edges)
    r = .5 * (r_edges[:-1] + r_edges[1:])
    mu = _MU0 * mu_relative
    nu = 1 / (mu * r[:, None])
    left, right, bottom, top = _face_reluctances(r_edges, z_edges, mu)
    radial, axial = 1 / (left + right), 1 / (bottom + top)
    diag = np.zeros_like(mu)
    diag[:-1] += radial
    diag[1:] += radial
    diag[:, :-1] += axial
    diag[:, 1:] += axial
    if not window:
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


@contextmanager
def _factor_context():
    """Avoid BLAS oversubscription and serialize process-wide thread changes."""
    try:
        from threadpoolctl import threadpool_limits
    except ImportError:
        threadpool_limits = None
    with _factor_lock:
        limit = threadpool_limits(limits=1, user_api="blas") if threadpool_limits else nullcontext()
        with limit:
            yield


def _voltage_response(matrix, cells, conductances, observed):
    from scipy.sparse.linalg import splu

    fields = np.empty((len(observed), len(cells)), dtype=complex)
    rhs = np.zeros(matrix.shape[0], dtype=complex)
    with _factor_context():
        factor = splu(matrix, permc_spec="MMD_AT_PLUS_A")
        # Keep the winding window and one neighboring cell on each side.
        for k, (idx, g) in enumerate(zip(cells, conductances)):
            rhs[idx] = g
            fields[:, k] = factor.solve(rhs)[observed]
            rhs[idx] = 0.
    return fields


def _weighted_gram(gradient, weights):
    samples = gradient.reshape(-1, gradient.shape[-1])
    weighted = samples * np.sqrt(weights.ravel())[:, None]
    return np.einsum("ni,nj->ij", weighted.conj(), weighted)


def _spacer_inductances(r_edges, z_edges, mu, spans_m, field, voltage):
    """Integrate |B|²/mu in each annular spacer, in the foil-current basis.

    The first/last radial cells are halo cells. FV flux is continuous at a
    face, so the energy in either half-cell is its reluctance times the
    squared face flux. This partitions boundary faces even on graded meshes.
    With u=r*A_phi the full angular integral contributes the factor 2*pi.
    """
    n = voltage.shape[0]
    grams = np.zeros((len(spans_m), n, n), dtype=complex)
    if not len(spans_m):
        return grams
    left, right, bottom, top = _face_reluctances(r_edges, z_edges, mu)
    radial_total = left + right
    radial_weight = 1 / radial_total
    radial_weight[0] *= right[0] / radial_total[0]
    radial_weight[-1] *= left[-1] / radial_total[-1]
    axial_total = bottom[1:-1] + top[1:-1]
    # Differentiate before changing basis: common flux at neighboring cells
    # can greatly exceed the flux change across a thin dielectric interval.
    radial_diff = np.einsum("rzi,ij->rzj", np.diff(field, axis=0), voltage)
    axial_diff = np.einsum("rzi,ij->rzj", np.diff(field[1:-1], axis=1), voltage)
    z = 0.5 * (z_edges[:-1] + z_edges[1:])
    for k, (lo, hi) in enumerate(spans_m):
        lower, upper = np.searchsorted(z, (lo, hi))
        if lower == upper:
            continue
        inside = slice(lower, upper)
        faces = slice(lower - 1, upper)
        axial_weight = 1 / axial_total[:, faces]
        axial_weight[:, 0] *= top[1:-1, lower - 1] / axial_total[:, lower - 1]
        axial_weight[:, -1] *= bottom[1:-1, upper - 1] / axial_total[:, upper - 1]
        gram = (_weighted_gram(radial_diff[:, inside], radial_weight[:, inside])
                + _weighted_gram(axial_diff[:, faces], axial_weight))
        grams[k] = pi * (gram + gram.conj().T)
    return grams


@lru_cache(maxsize=8)
def solve_foils(geometry, f_hz, resistivity_ohm_m, *, refinement=1.0, resolve_mirror=False,
                core_mesh=None, angular_return=True):
    """Solve for all foil ports. Higher refinement increases interface resolution.

    region_resistance[k] is Hermitian and positive semidefinite. Its quadratic
    form gives the RMS Joule loss in foil k for arbitrary complex foil currents.
    In a reciprocal lossless-magnetic medium the summed matrix is real.
    Returned arrays are read-only so a repeated request can reuse the solution.

    With a 3D core, angular_return=False reproduces the pre-7.29 ring
    diagnostic (prescribed mean boundary, no angular eddy currents). The
    ordinary axisymmetric solve with core_mesh=None never uses angular modes.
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
    mirror = np.zeros((n, n, n), dtype=complex) if resolve_mirror else None

    if f_hz == 0:
        impedance = np.diag(dc).astype(complex)
        regions = np.zeros((n, n, n), dtype=complex)
        ids = np.arange(n)
        regions[ids, ids, ids] = dc
        mesh_shape = (0, 0)
        spacers = None
    else:
        r_edges, z_edges = _mesh(geometry, rho, f_hz, refinement)
        if core_mesh:
            from planar_magnetics_return import window_edges, return_source
            r_edges, z_edges = window_edges(geometry, r_edges, z_edges)
        r = .5 * (r_edges[1:] + r_edges[:-1])
        z = .5 * (z_edges[1:] + z_edges[:-1])
        mesh_shape = (len(r), len(z))
        relative = np.asarray(geometry.permeability(1000*r[:, None], 1000*z[None, :]), dtype=float)
        mu = np.ones(mesh_shape) if core_mesh else np.broadcast_to(relative, mesh_shape)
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
        matrix = _field_matrix(r_edges, z_edges, mu, mass, omega, window=bool(core_mesh))
        # The physical winding region is interior to the domain. Retain one
        # halo for flux across its faces and preserve the original foil order.
        active = np.concatenate(cells)
        copper_z = active % len(z)
        r_start, r_stop = ir[0] - 1, ir[-1] + 2
        # A board flush with a yoke has no exterior axial halo there.
        z_start = max(0, copper_z.min() - 1)
        z_stop = min(len(z), copper_z.max() + 2)
        observed = (np.arange(r_start, r_stop)[:, None] * len(z)
                    + np.arange(z_start, z_stop)).ravel()
        saved_current = None
        if core_mesh:
            source, permeance = return_source(geometry, core_mesh, r_edges, z_edges)
            with _factor_context():
                if angular_return:
                    from planar_magnetics_ring_modes import ring_response
                    fields, voltage, saved_current, modal_regions, modal_spaces = ring_response(
                        geometry, core_mesh, r_edges, z_edges, rho, matrix, cells, conductances,
                        observed, source, omega)
                else:
                    from planar_magnetics_return import window_response
                    fields, voltage, saved_current = window_response(
                        matrix, cells, conductances, observed, source, omega)
            voltage += 1j*omega*permeance
            offsets = np.r_[0, np.cumsum([len(idx) for idx in cells])]
        else:
            fields = _voltage_response(matrix, cells, conductances, observed)
            electromotive = -1j * 2*pi*omega * fields[np.searchsorted(observed, active)]
            offsets = np.r_[0, np.cumsum([len(idx) for idx in cells])]
            admittance = np.empty((n, n), dtype=complex)
            for k, g in enumerate(conductances):
                e = electromotive[offsets[k]:offsets[k+1]]
                e[:, k] += 1.
                admittance[k] = np.einsum("i,ij->j", g, e)
            voltage = np.linalg.solve(admittance, np.eye(n))
        spacers = _spacer_inductances(
            r_edges[r_start:r_stop+1], z_edges[z_start:z_stop+1],
            _MU0 * mu[r_start:r_stop, z_start:z_stop], np.asarray(dielectric_spans_mm(bounds))*.001,
            fields.reshape(r_stop-r_start, z_stop-z_start, n), np.eye(n) if core_mesh else voltage,
        )
        if core_mesh and angular_return:
            spacers += modal_spaces
        spacers.setflags(write=False)
        regions = np.empty((n, n, n), dtype=complex)
        if resolve_mirror:
            fractions = _mirror_radial_fractions(1000 * r_edges[ir[0]:ir[-1]+2])
        for k, g in enumerate(conductances):
            segment = slice(offsets[k], offsets[k+1])
            e = (saved_current[segment] if core_mesh else
                 np.einsum("ij,jk->ik", electromotive[segment], voltage))
            weighted = np.sqrt(g[:, None]) * e
            gram = np.einsum("ij,ik->jk", weighted.conj(), weighted)
            regions[k] = .5 * (gram + gram.conj().T)
            if resolve_mirror:
                # Orthogonal projection away from the annular DC transport
                # current. The finite-sheet solution already carries transport.
                weighted[:, k] -= np.sqrt(g) * dc[k]
                sample = weighted.reshape(len(ir), -1, n)
                mirror[k] = np.einsum("r,rzi,rzj->ij", fractions, sample.conj(), sample)
        if core_mesh and angular_return:
            regions += modal_regions
            if not np.allclose(regions.sum(axis=0), .5*(voltage + voltage.conj().T), atol=1.e-10, rtol=1.e-7):
                raise ArithmeticError("Angular and mean foil powers do not balance at the ports.")
        # Reciprocity makes Im(sum of regional loss matrices) vanish. Form
        # loss from the Joule integrals to avoid subtracting large reactive
        # voltages at a high-Q port. Use only the field solve for reactance.
        impedance = regions.sum(axis=0).real + 0.5j*(voltage.imag + voltage.imag.T)

    for a in (impedance, regions, dc):
        a.setflags(write=False)
    if mirror is not None:
        mirror.setflags(write=False)
    return FoilSolution(impedance, regions, dc, mesh_shape, spacers, mirror)
