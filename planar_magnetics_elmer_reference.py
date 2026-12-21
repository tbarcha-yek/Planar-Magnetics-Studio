"""Analytical companion to the 2D Elmer ring model.

Use Studio's coupled 1D foil diffusion on the same annuli with ideal links.
The return follows the circular shell, without radial fringing, azimuthal
structure or any fit to a field calculation. L includes magnetizing energy.
"""
import numpy as np

from planar_magnetics_elmer_design import reduce_foils
from planar_magnetics_layer_energy import annular_strip_dimensions, solve_layer_foils


def _return_path(model, centers):
    """Core permeance [H] and fraction of core MMF above each foil mid-plane.

    Flux is uniform in the post and cylindrical shell. In each yoke their
    axial B falls linearly to zero at the outside face, giving an effective
    energy length of t/3. Flux conservation gives the radial flux fraction
    F(r) = (r/a)^2, 1, (c^2-r^2)/(c^2-b^2) in the three radial intervals
    bounded by 0, a, b and c. The radial term integrates F(r)^2 dr/r.
    Reluctances below omit a common 1000/mu0 for dimensions in mm.
    """
    a, b, c = model.pole_mm, model.return_mm, model.shell_mm
    floor, ceiling = model.window_mm
    bottom, top = model.extent_mm
    mu = model.mu_r
    if not (0 < a < b < c and bottom < floor < ceiling < top and mu > 0):
        raise ValueError("Invalid core dimensions or permeability for the 1D return path")
    post_area = np.pi * a**2
    shell_area = np.pi * (c - b) * (c + b)
    q = shell_area / (np.pi * c**2)
    # Integrate over the return shell. Use the log series for a thin wall.
    if q < .001:
        shell_term = q * (1/3 + q/4 + q**2/5 + q**3/6) / 2
    else:
        shell_term = (-2*np.log(b/c) - q - q**2/2) / (2*q**2)
    radial = .25 + np.log(b/a) + shell_term

    def yoke(t):
        return (radial/(2*np.pi*t) + (1/post_area + 1/shell_area)*t/3) / mu

    def axial(z, area, gap):
        lo, hi = gap
        if not floor - 1e-9 <= lo <= hi <= ceiling + 1e-9:
            raise ValueError("Core gap must lie within the winding window")
        air = np.clip(hi - z, 0., hi - lo)
        return (air + (ceiling - z - air)/mu) / area

    def above(z):
        return (yoke(top-ceiling) + axial(z, post_area, model.pole_gap_mm)
                + axial(z, shell_area, model.leg_gap_mm))

    total = above(floor) + yoke(floor-bottom)
    return 4e-7*np.pi*1e-3 / total, above(centers) / total


def layers(model):
    """Return 1D ring impedance, foil current transfer and heat matrices.

    The matrices act on either RMS or peak phasors. Peak phasors require
    the factor 1/2 in the time-averaged power, just as in the Elmer result.
    """
    bounds = np.asarray(model.foil_z_mm, dtype=float)
    thickness = bounds[:, 1] - bounds[:, 0]
    if not np.allclose(thickness, thickness[0], rtol=1e-10, atol=1e-12):
        raise ValueError("Studio 1D foil diffusion requires a common copper thickness")
    inductance, shares = _return_path(model, bounds.mean(axis=1))
    length, width = annular_strip_dimensions(model.inner_mm*1e-3, model.outer_mm*1e-3)
    spacers = bounds[:-1, 0] - bounds[1:, 1]
    exterior = np.array([model.window_mm[1] - bounds[0, 1],
                         bounds[-1, 0] - model.window_mm[0]])
    if np.any(exterior < -1e-9):
        raise ValueError("Copper lies outside the winding window")
    field = solve_layer_foils(
        length, width, thickness[0]*1e-3, spacers*1e-3, 1/model.sigma,
        model.frequency_hz, inductance, return_above=shares,
        exterior_m=np.maximum(0., exterior)*1e-3)
    return reduce_foils(model, field)
