"""Reduced magnetoquasistatic model for the finite, contacted horseshoe sheets.

A sheet mesh supplies a unit transport current and independent zero-net-current
modes. The free-space partial-inductance operator couples their x/y currents at
all foil heights. Its azimuthally invariant circulating component is removed
before coupling: the existing r,z field solution already supplies this flux,
including the ferrite return, physical gap and through-thickness redistribution.
The two field problems share net foil currents. Ferrite response to angular
harmonics, cross-mode interference with the r,z eddies, and vertical pin fields
are outside this approximation. No measured loss enters the operator.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy import fft, linalg

from planar_magnetics_barrels import barrel_network
from planar_magnetics_field import solve_foils
from planar_magnetics_sheet_mesh import sheet_basis, sheet_pitch_mm
from planar_magnetics_toolkit import CoilPlacement, Derived

_MU0 = 4e-7 * np.pi
_ZONES = ("opposite", "facing", "tips", "mirror_minus", "mirror_plus")


@dataclass(frozen=True)
class HorseshoeSolution:
    impedance: np.ndarray
    region_resistance: np.ndarray
    dc_resistance_ohm: np.ndarray
    mesh_shape: tuple
    spacer_inductance_H: np.ndarray
    sheet_zones: dict
    dc_network: np.ndarray
    barrel_grams: dict
    barrel_gaps: dict = None
    fixture_grams: dict = None
    fixture_dc_grams: dict = None
    transverse_grams: np.ndarray = None
    transverse_modes: tuple = None


def _polar_grid(coords, pitch):
    """Midpoint integration of the unbounded-space kernel d²k/|k| = dk dθ.

    Real sheet modes have conjugate spectra on the other half circle. Angular
    resolution grows with |k| times the support radius. The Nyquist circle and
    box form factor match the finite size of each current sample.
    """
    radius = max(abs(coords[0]), abs(coords[-1])) * .001
    kmax = np.pi / pitch
    nr = max(16, int(np.ceil(kmax * radius * 1.25 / np.pi)))
    dk = kmax / nr
    radial = (np.arange(nr) + .5) * dk
    counts = 4 * np.ceil(np.maximum(16, 1.5 * radial * radius) / 4).astype(int)
    starts = np.r_[0, np.cumsum(counts)[:-1]]
    theta = np.concatenate([np.pi * ((np.arange(n) + .5) / n - .5) for n in counts])
    k = np.repeat(radial, counts)
    return k, theta, starts, counts, dk


def _polar_transform(coords, pitch, grid):
    """Common FFT sampler and square-cell factors for sheet and through-foil fields."""
    k, theta, _, counts, dk = grid
    n = len(coords)
    nfft = fft.next_fast_len(3 * n, real=True)
    ct, st = np.cos(theta), np.sin(theta)
    kx, ky = k * ct, k * st
    fx = kx * (pitch * nfft / (2*np.pi))
    fy = ky * (pitch * nfft / (2*np.pi))
    ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)
    ax, ay = fx - ix, fy - iy
    origin = coords[n // 2] * .001
    phase = np.exp(-1j * (kx + ky) * origin)
    form = np.sinc(kx * pitch / (2*np.pi)) * np.sinc(ky * pitch / (2*np.pi))
    # Unstaggered cells. Edge currents add the half-pitch phase separately.
    weight = pitch**2 * form * np.sqrt(_MU0 * dk / (4*np.pi*np.repeat(counts, counts)))
    indices = (np.arange(n) - n // 2) % nfft

    # Cubic interpolation reduces attenuation of outer-radius currents.
    # The stencil crosses both kx=0 and the Nyquist seam, so sample the
    # periodic full spectrum rather than clamping the half-plane FFT.
    def stencil(t):
        return ((-1, -.5*t*(1-t)**2), (0, 1-2.5*t*t+1.5*t**3),
                (1, .5*t+2*t*t-1.5*t**3), (2, -.5*t*t*(1-t)))

    xs, ys = stencil(ax), stencil(ay)

    def transform(values):
        canvas = np.zeros((values.shape[-1], nfft, nfft), dtype=np.float32)
        canvas[:, indices[:, None], indices] = np.moveaxis(values, -1, 0)
        spectrum = fft.fft2(canvas)
        sample = np.zeros((len(k), len(canvas)), dtype=np.complex64)
        for i, wx in xs:
            for j, wy in ys:
                sample += (wx * wy)[:, None] * spectrum[:, (iy+j) % nfft, (ix+i) % nfft].T
        return sample

    return transform, weight * phase, kx, ky


def _spectrum(coords, jx, jy, pitch, grid, *, divergence_spectrum=None):
    """Fourier transform the staggered bond densities at polar quadrature points."""
    k, theta, starts, counts, _ = grid
    transform, scale, kx, ky = _polar_transform(coords, pitch, grid)
    ct, st = np.cos(theta), np.sin(theta)
    px = scale * np.exp(-.5j * kx * pitch)
    py = scale * np.exp(-.5j * ky * pitch)
    modes = jx.shape[-1]
    if divergence_spectrum is not None:
        # The additional face fluxes vary linearly between staggered
        # samples along the flux direction. The extra sinc integrates
        # that hat function. Differentiation then reproduces the discrete
        # flux difference over a constant-divergence cell.
        edge_start = modes - divergence_spectrum.shape[1]
        sx = np.sinc(kx*pitch/(2*np.pi))
        sy = np.sinc(ky*pitch/(2*np.pi))
    radial = np.empty((len(k), modes), dtype=np.complex64)
    azimuthal = np.empty_like(radial)
    for first in range(0, modes, 4):
        cols = slice(first, first + 4)
        x = transform(jx[:, :, cols]) * px[:, None]
        y = transform(jy[:, :, cols]) * py[:, None]
        if divergence_spectrum is not None:
            idx = max(0, edge_start-first)
            x[:, idx:] *= sx[:, None]
            y[:, idx:] *= sy[:, None]
        radial[:, cols] = ct[:, None]*x + st[:, None]*y
        circum = ct[:, None]*y - st[:, None]*x
        # e_phi reverses on the missing half-circle, so the full angular
        # average of e_phi.F is purely imaginary. Removing it orthogonally
        # suppresses the m=0 azimuthal inductance without subtracting two
        # close impedance or loss matrices and risking negative dissipation.
        mean = np.add.reduceat(circum.imag, starts, axis=0) / counts[:, None]
        azimuthal[:, cols] = circum - 1j*np.repeat(mean, counts, axis=0)
    if divergence_spectrum is not None:
        # Enforce i k G_parallel = div G on the sampled waves, avoiding
        # a separate interpolation error for the longitudinal moment.
        radial[:, edge_start:] = divergence_spectrum/(1j*k[:, None])
    return radial, azimuthal


def _below_cut(distance, a, b):
    """Area fraction below a cut through a square of projected half-widths a,b."""
    wide, narrow = max(a, b), min(a, b)
    if narrow < 1e-10 * wide:
        return np.clip(.5 + distance/(2*wide), 0., 1.)
    # Convolution of uniform coordinates of the bond cell is trapezoidal.
    x = np.abs(distance)
    tail = np.maximum(wide + narrow - x, 0.)**2 / (8*wide*narrow)
    outer = np.where(distance < 0., tail, 1.-tail)
    return np.where(x < wide-narrow, .5 + distance/(2*wide), outer)


def _probe_fraction(u, v, ca, sa, half, v_center):
    """Exact intersection area of a rotated square bond cell and a 1-mm probe."""
    du, dv = u - 5.5, v - v_center
    span = half * (abs(ca) + abs(sa))
    core = (np.abs(du) <= .5-span) & (np.abs(dv) <= .5-span)
    edge = (np.abs(du) < .5+span) & (np.abs(dv) < .5+span) & ~core
    fractions = core.astype(float)
    corners = [(half*(sa*x-ca*y), half*(ca*x+sa*y))
               for x,y in ((-1,-1), (1,-1), (1,1), (-1,1))]
    for i,j in zip(*np.nonzero(edge)):
        poly = [(du[i,j]+x, dv[i,j]+y) for x,y in corners]
        for dim, sign in ((0, 1), (0, -1), (1, 1), (1, -1)):
            if not poly:
                break
            clipped = []
            prev = poly[-1]
            for cur in poly:
                from_cut = .5 - sign*prev[dim]
                to_cut = .5 - sign*cur[dim]
                if (from_cut >= 0.) != (to_cut >= 0.):
                    t = from_cut / (from_cut-to_cut)
                    clipped.append((prev[0]+t*(cur[0]-prev[0]), prev[1]+t*(cur[1]-prev[1])))
                if to_cut >= 0.:
                    clipped.append(cur)
                prev = cur
            poly = clipped
        if poly:
            area2 = sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly, poly[1:]+poly[:1]))
            fractions[i,j] = np.clip(abs(area2)/(8*half**2), 0., 1.)
    return fractions


def _bond_grams(coords, jx, jy, pitch, axis_deg, outer_mm, *, nodal=False):
    """Dimensionless sheet resistance forms; separate integration of each bond.

    Axes are winding-relative: local +y points from the center toward the
    winding's terminal region. The two fixed 1 mm² diagnostic rectangles are
    in that frame (x = 5..6 mm, |y| = 3..4 mm). They overlap the main zones.
    """
    angle = np.deg2rad(axis_deg)
    ca, sa = np.cos(angle), np.sin(angle)
    x, y = np.meshgrid(coords, coords)
    modes = jx.shape[-1]
    grams = np.zeros((len(_ZONES), modes, modes))
    # Vertical fluxes live at nodes. Both projections use the same
    # partition, so the three disjoint zones include the edge loss once.
    samples_xy = ((jx, x, y),) if nodal else ((jx, x + pitch*500, y), (jy, x, y + pitch*500))
    for values, bx, by in samples_xy:
        u, v = sa*bx-ca*by, ca*bx+sa*by
        half = 500*pitch
        opposite = _below_cut(-v, half*abs(ca), half*abs(sa))
        inside_y = _below_cut(outer_mm-v, half*abs(ca), half*abs(sa))
        weights = (opposite, inside_y-opposite, 1.-inside_y,
                   _probe_fraction(u, v, ca, sa, half, -3.5),
                   _probe_fraction(u, v, ca, sa, half, 3.5))
        data = values.reshape(-1, modes)
        for gram, weights_zone in zip(grams, weights):
            take = weights_zone.ravel() > 0
            samples = np.asarray(data[take], dtype=float) * pitch
            gram += samples.T @ (weights_zone.ravel()[take, None] * samples)
    return grams


def _z_kernel(k, a, b, same):
    """Average exp(-k |z-z'|) over both foil thicknesses; all lengths in m."""
    ta, tb = a[1]-a[0], b[1]-b[0]
    x = k * ta
    if same:
        return 2 * (x + np.expm1(-x)) / x**2
    gap = max(a[0]-b[1], b[0]-a[1], 0.)
    return np.exp(-k * gap) * (np.expm1(-x)/x) * (np.expm1(-k*tb)/(k*tb))


@lru_cache(maxsize=2)
def _project_geometry(dimensions, layers, bounds_mm, outer_mm, pitch_mm, chirality):
    """Cache the compact geometry matrices; discard spectra and spatial fields."""
    d = Derived(**dict(dimensions))
    pitch = .001 * pitch_mm
    shapes = {}
    grid = None
    profiles, zone_grams, mode_counts = [], [], []
    for rot, axis in layers:
        if (rot, axis) not in shapes:
            # Layer, winding name, turn and z are irrelevant to the XY mesh.
            foil = CoilPlacement(0, "sheet", 1, rot, 0.)
            coords, jx, jy = sheet_basis(d, foil, pitch_mm, chirality=chirality)
            if grid is None:
                grid = _polar_grid(coords, pitch)
            grams = _bond_grams(coords, jx, jy, pitch, axis, outer_mm)
            shapes[rot, axis] = _spectrum(coords, jx, jy, pitch, grid), grams
        profile, grams = shapes[rot, axis]
        profiles.append(profile)
        zone_grams.append(grams)
        mode_counts.append(grams.shape[-1])
    offsets = np.r_[0, np.cumsum(mode_counts)]
    slices = [slice(lo, hi) for lo, hi in zip(offsets, offsets[1:])]
    inductance = np.empty((offsets[-1], offsets[-1]))
    bounds = .001 * np.asarray(bounds_mm)
    k = grid[0]
    for i, (ra, aa) in enumerate(profiles):
        for j in range(i + 1):
            rb, ab = profiles[j]
            weight = _z_kernel(k, bounds[i], bounds[j], i == j).astype(np.float32)
            value = (ra.conj().T @ (weight[:, None] * rb)
                     + aa.conj().T @ (weight[:, None] * ab)).real
            if i == j:
                value = .5 * (value + value.T)
            inductance[slices[i], slices[j]] = value
            inductance[slices[j], slices[i]] = value.T
    return inductance, tuple(zone_grams), slices, len(coords)


def _condense(z, ports, loops):
    response = np.zeros((len(z), len(ports)), dtype=complex)
    response[ports] = np.eye(len(ports))
    if len(loops):
        response[loops] = linalg.solve(z[np.ix_(loops, loops)], -z[np.ix_(loops, ports)],
                                       assume_a="sym")
    return response


def solve_horseshoe_foils(d, foils, meta, geometry, f_hz, resistivity_ohm_m, mesh="standard", *, top=False, rz=None):
    """Port impedance and per-foil Joule Grams for unit RMS foil excitations.

    Heat from the two magnetic subproblems adds at fixed net foil currents.
    The reported XY regions place half the annular excess in each half-ring.
    A mirror sample uses the r,z solver's local squared eddy-current integral;
    local interference with the horseshoe transport current is unresolved.
    Spacers contain only the axisymmetric field energy. Barrel heat is returned separately from sheet heat.
    """
    ref = {"standard": 1., "fine": 1.6}[mesh]
    if rz is None:
        rz = solve_foils(geometry, f_hz, resistivity_ohm_m, refinement=ref, resolve_mirror=True)
    dims = tuple(vars(d).items())
    layers = tuple((foil.rot_deg, meta["axes_deg"][foil.winding]) for foil in foils)
    bounds = geometry.foil_z_mm
    pitch = sheet_pitch_mm(d, mesh)
    # Limit small dense products locally, with the same process-wide lock used
    # by the r,z sparse solver when that optional BLAS controller is present.
    from contextlib import nullcontext
    from planar_magnetics_field import _factor_lock
    try:
        from threadpoolctl import threadpool_limits
    except ImportError:
        threadpool_limits = None
    with _factor_lock:
        limit = threadpool_limits(limits=1, user_api="blas") if threadpool_limits else nullcontext()
        with limit:
            inductance, zone_grams, slices, nxy = _project_geometry(
                dims, layers, bounds, geometry.foil_outer_mm, pitch,
                1 if meta["chirality"] == "CW" else -1)
            thickness = .001 * np.diff(np.asarray(bounds), axis=1).ravel()
            sheet_r = resistivity_ohm_m / thickness
            resistance = linalg.block_diag(*(r*g[:3].sum(axis=0) for r, g in zip(sheet_r, zone_grams)))
            ports = np.array([s.start for s in slices])
            loops = np.flatnonzero(~np.isin(np.arange(len(resistance)), ports))
            # Isolated sheet DC is diagnostic. Port DC uses the full network below.
            dc_response = _condense(resistance, ports, loops).real
            dc = np.diag(resistance[ports] @ dc_response)
            transform, paths, lengths, owners, axial_l = barrel_network(d, foils, meta, slices, top)
            radius = meta["via_cyl_r"]
            area = np.pi * radius**2
            if d.via_drill_mm is not None:
                wall = d.via_plating_um / 1000
                area = np.pi * wall * (d.via_drill_mm - wall)
            rates = lengths * (resistivity_ohm_m * 1000 / area)
            r = transform.T @ resistance @ transform + paths.T @ (rates[:, None] * paths)
            network = r + 2j*np.pi*f_hz * (transform.T @ inductance @ transform + axial_l)
            count = len(foils)
            ports, loops = np.arange(count), np.arange(count, len(r))
            ac = _condense(network, ports, loops)
            dc_network = r[ports] @ _condense(r, ports, loops).real
            response = transform @ ac
            z = rz.impedance - np.diag(rz.dc_resistance_ohm) + network[ports] @ ac
            axial = paths @ ac
            barrels = {}
            for owner in set(owners):
                selected = np.array([o == owner for o in owners])
                current = axial[selected]
                barrels[owner] = current.conj().T @ (rates[selected, None] * current)
            zones = {key: np.empty_like(rz.region_resistance) for key in _ZONES}
            for i, (s, forms, rate) in enumerate(zip(slices, zone_grams, sheet_r)):
                grams = response[s].conj().T @ (rate * forms) @ response[s]
                for key, gram in zip(_ZONES, grams):
                    zones[key][i] = .5 * (gram + gram.conj().T)
    excess = rz.region_resistance.copy()
    indices = np.arange(len(foils))
    excess[indices, indices, indices] -= rz.dc_resistance_ohm
    for key in ("opposite", "facing"):
        zones[key] += .5 * excess
    if f_hz > 0:
        for key in ("mirror_minus", "mirror_plus"):
            zones[key] += rz.mirror_excess_ohm
    total = zones["opposite"] + zones["facing"] + zones["tips"]
    return HorseshoeSolution(z, total, dc, (nxy,nxy), rz.spacer_inductance_H, zones, dc_network, barrels)
