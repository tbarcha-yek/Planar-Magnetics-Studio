"""Frequency-domain foil model following Pniak et al., IEEE TPEL 38(1), 2023.

DOI 10.1109/TPEL.2022.3203515, eqs. 17–23, 36, 48 and 55. Independent
currents on the active foils are the coordinates of this model; their
series/parallel connections are imposed by planar_magnetics_field_network.
For circular turns use the radial field of Wei et al., DOI
10.19595/j.cnki.1000-6753.tces.250998, eqs. 9–10 and 20–24.
Currents are RMS phasors. All dimensions and material inputs here are SI.
"""
from dataclasses import dataclass

import numpy as np


_MU0 = 4e-7 * np.pi


def annular_strip_dimensions(inner_m, outer_m):
    """Equivalent (length, width) for an annular turn with radial H.

    For radial MMF F the field is H(r) = F / (r log(ro/ri)). Integrating
    |H|² over 2πr dr gives |F|² 2π/log(ro/ri). This same shape factor
    multiplies spacer energy, foil diffusion impedance and the annular DC
    resistance. Use the physical width and the circumference at the
    logarithmic mean radius so that length/width equals the shape factor.

    This approximation assumes no angular variation or radial fringing.
    The winding network replaces just the DC transport resistance with
    the contacted-turn value. Core permeance is independent of this factor.
    """
    if not (np.isfinite(inner_m) and np.isfinite(outer_m) and 0 < inner_m < outer_m):
        raise ValueError("Annular foil radii must be finite with 0 < inner < outer")
    width_m = outer_m - inner_m
    return 2 * np.pi * width_m / np.log1p(width_m / inner_m), width_m


@dataclass(frozen=True)
class LayerFoilSolution:
    impedance: np.ndarray               # complex voltage/current matrix, ohm
    region_resistance: np.ndarray       # loss in each foil, ohm
    dc_resistance_ohm: np.ndarray       # DC resistance of the modeled foil
    spacer_inductance_H: np.ndarray     # L for each internal dielectric span
    foil_inductance_H: np.ndarray       # L from magnetic energy inside each foil


def solve_layer_foils(length_m, width_m, thickness_m, spacer_m, rho_ohm_m,
                      f_hz, permeance_H, *, return_above=None,
                      exterior_m=(0.0, 0.0)):
    """Compute Z for equal-width foils and the spatial terms of its energy.

    A sheet current is positive in the same winding sense for every sheet.
    `spacer_m[k]` is the distance from active foil k to k+1, top down.
    `return_above[k]` is the fraction of the common core MMF dropped above
    foil k (zero for Pniak's one-sided boundary). For finite core reluctance
    the app supplies its existing net-MMF return profile. The interpolation
    of this fraction between adjacent foils is a 1D return-path estimate.
    Exterior clearances contribute to total Z, not to internal spacer reports.
    Core loss, angular end effects, and gap fringing are outside this model.
    """
    spacers = np.asarray(spacer_m, dtype=float)
    exterior = np.asarray(exterior_m, dtype=float)
    dims = np.asarray([length_m, width_m, thickness_m, rho_ohm_m], dtype=float)
    if not np.all(np.isfinite(dims)) or np.any(dims <= 0):
        raise ValueError("Foil dimensions and copper resistivity must be finite and positive")
    if (spacers.ndim != 1 or exterior.shape != (2,) or
            not np.all(np.isfinite(spacers)) or not np.all(np.isfinite(exterior)) or
            np.any(spacers < 0) or np.any(exterior < 0)):
        raise ValueError("Supply nonnegative dielectric thicknesses and two exterior clearances")
    if not np.isfinite(f_hz) or f_hz < 0 or not np.isfinite(permeance_H) or permeance_H < 0:
        raise ValueError("Frequency and core permeance must be finite and nonnegative")
    n = len(spacers) + 1
    shares = np.zeros(n) if return_above is None else np.asarray(return_above, dtype=float)
    if (shares.shape != (n,) or not np.all(np.isfinite(shares))
            or np.any(shares < 0) or np.any(shares > 1)):
        raise ValueError("Supply one core-return fraction in [0, 1] per foil")

    # Each row maps independent foil currents to the MMF at one foil face.
    # Divide by width (flat) or r log(ro/ri) (annular) to get H.
    # The row difference is always the local sheet current, even for a
    # winding with a nonzero net core MMF.
    local = np.eye(n)
    top = np.tril(np.ones((n, n)), -1) - shares[:, None]
    bottom = top + local
    face_sum = top + bottom
    transport = local[:, :, None] * local[:, None, :]
    proximity = face_sum[:, :, None] * face_sum[:, None, :]

    dc = rho_ohm_m * length_m / (width_m * thickness_m)
    omega = 2 * np.pi * f_hz
    if f_hz == 0:
        r_foil = dc * transport
        l_foil = _MU0 * length_m * thickness_m / width_m * (transport / 12 + proximity / 4)
    else:
        # Symmetric and antisymmetric through-thickness diffusion modes.
        # Their real/imag parts give Pniak's R and internal omega*L,
        # respectively, without subtracting almost equal hyperbolic functions.
        u = (1 + 1j) * thickness_m * np.sqrt(np.pi * f_hz * _MU0 / rho_ohm_m) / 2
        if abs(u) < 0.01:
            u2 = u*u
            skin = 1 + u2/3 - u2*u2/45 + 2*u2**3/945
            prox = u2 - u2*u2/3 + 2*u2**3/15
        else:
            tanh = np.tanh(u)
            skin, prox = u / tanh, u * tanh
        r_foil = dc * (skin.real * transport + prox.real * proximity)
        l_foil = dc / omega * (skin.imag * transport + prox.imag * proximity)

    # Integral of an affine field squared: mean-field squared plus 1/12
    # of the squared endpoint difference. For a balanced drive the field
    # in each dielectric is constant, exactly as in the paper.
    mids = (bottom[:-1] + top[1:]) / 2
    steps = top[1:] - bottom[:-1]
    space_scale = _MU0 * length_m / width_m
    l_space = (space_scale * spacers[:, None, None] *
               (mids[:, :, None] * mids[:, None, :]
                + steps[:, :, None] * steps[:, None, :] / 12))
    l_exterior = space_scale * (exterior[0] * np.outer(top[0], top[0])
                                + exterior[1] * np.outer(bottom[-1], bottom[-1]))
    # All foil currents have the same sense. Their sum excites the common
    # core permeance (a rank-one matrix in these one-turn coordinates).
    inductance = l_space.sum(axis=0) + l_foil.sum(axis=0) + l_exterior + permeance_H
    impedance = r_foil.sum(axis=0) + 1j * omega * inductance
    return LayerFoilSolution(impedance, r_foil, np.full(n, dc), l_space, l_foil)
