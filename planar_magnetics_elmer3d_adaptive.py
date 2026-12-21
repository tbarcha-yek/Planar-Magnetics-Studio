"""Adaptive radial subdivision of 3D rings at fixed z and angular stations."""
from dataclasses import replace

import numpy as np

from planar_magnetics_elmer3d_mesh import MeshLimit, copper_radii, make_grid


def _scores(model, mesh, grid, fields, drives):
    """Rank radial bands by variation of the field across the copper.

    Reassemble patches split by the yoke before comparing adjacent columns.
    sqrt(heat density) is proportional to the RMS current magnitude. Neighbor
    jumps estimate its variation over each band. At a free rim, include the
    unresolved fraction of a skin depth. These are marking indicators only.
    """
    widths = np.diff(copper_radii(model, mesh))
    if not np.array_equal(fields.patch_ids, np.flatnonzero(grid.zones == 1)):
        raise ValueError("Ring fields must follow the copper patch order.")
    bins = grid.copper_bins
    shape = (len(model.labels), mesh.angular, mesh.radial)

    def combine(values):
        return np.array([np.bincount(bins, row, minlength=mesh.angular*mesh.radial)
                         for row in values]).reshape(shape)

    volume = combine(fields.volumes_mm3)
    if not np.isfinite(volume).all() or np.any(volume <= 0):
        raise ValueError("Incomplete ring columns for radial refinement.")
    skin_mm = 1.e3/np.sqrt(4.e-7*np.pi**2*model.frequency_hz*model.sigma)
    scores = np.zeros(mesh.radial)
    for drive in drives.T:
        heat = combine(fields.density(drive)*fields.volumes_mm3)
        rms = np.sqrt(np.maximum(heat, 0.)/volume)
        slope = np.diff(rms)/(widths[1:]+widths[:-1])
        variation = np.zeros_like(rms)
        variation[..., 1:] = abs(slope)*widths[1:]
        variation[..., :-1] = np.maximum(variation[..., :-1], abs(slope)*widths[:-1])
        rims = [0, -1]
        rim_variation = rms[..., rims]*(-np.expm1(-widths[rims]/skin_mm))
        variation[..., rims] = np.maximum(variation[..., rims], rim_variation)
        # Relative weight per foil and excitation keeps a lightly loaded or
        # open winding visible even when another foil dominates total heat.
        scale = np.maximum(heat.sum(axis=(1, 2)), 1.e-30)
        error = (variation**2*volume).sum(axis=1) / scale[:, None]
        scores = np.maximum(scores, error.max(axis=0))
    if not np.isfinite(scores).all():
        raise ValueError("Non-finite ring refinement indicator.")
    return scores


def refine(model, core, mesh, grid, fields, drives, adaptive):
    """Propose a conforming grid or return a reason for stopping at this one."""
    cell_limit = min(250000, adaptive.max_cells)
    growth_limit = grid.ids.size + int(grid.ids.size*adaptive.growth_pct/100)
    cap = min(cell_limit, growth_limit)
    reason = ("Cell limit reached" if cell_limit <= growth_limit else
              "Growth limit leaves no room for a complete radial band")
    if mesh.radial == 64:
        return None, None, "Radial limit reached"
    # Every new band creates at least one column in each angular sector.
    # Intersections with the yoke can require additional prisms.
    cost = mesh.angular*len(grid.ids)
    fits = (cap-grid.ids.size)//cost
    if fits < 1:
        return None, None, reason
    scores = _scores(model, mesh, grid, fields, drives)
    r = copper_radii(model, mesh)
    candidates = np.argsort(-scores, kind="stable")
    marked = [k for k in candidates if scores[k] > 0 and r[k+1]-r[k] > 2.e-8]
    if not marked:
        return None, None, "No radial band marked"
    count = min(len(marked), fits, 64-mesh.radial)
    while count:
        k = np.array(marked[:count])
        radii = np.sort(np.r_[r, (r[k]+r[k+1])/2])
        proposal = replace(mesh, radial=mesh.radial+count, radii_mm=tuple(radii),
                           seed_radial=mesh.seed_radial or mesh.radial)
        try:
            new = make_grid(model, core, proposal)
        except MeshLimit:
            pass
        else:
            if new.ids.size <= cap:
                return proposal, new, ""
        count -= 1
    return None, None, reason


def _changes(a, b, drives):
    """Maximal changes over the complete source basis and any extra drive."""
    def worst(left, right):
        floor = 1.e-9*max(np.max(abs(left)), np.max(abs(right)), 1.e-30)
        return 100*float(np.max(abs(right-left)/np.maximum(abs(left), floor)))

    z, w = a.impedance, b.impedance
    base = (worst(z.real, w.real), worst(z.imag, w.imag))
    deltas = []
    for u in drives.T:
        h, j = a.heat_mw(u), b.heat_mw(u)
        current = 100*np.max(abs((a.currents-b.currents)@u))/max(np.max(abs(u)), 1.e-30)
        opposed = worst(np.vdot(u, z.imag@u).real, np.vdot(u, w.imag@u).real)
        deltas.append((opposed, current, worst(h, j), worst(h.sum(), j.sum())))
    return (*base, *np.max(deltas, axis=0))


def grade(levels, drives, target, limits):
    """Grade two consecutive strict passes, including the field checks."""
    streak = 0
    previous_ok = False
    rows = []
    for k, level in enumerate(levels):
        healthy = all(0 <= level.checks.get(key, np.inf) <= value for key, value in limits.items())
        if not k:
            diffs = (None,)*6
            status = "Single mesh" if len(levels) == 1 else "Baseline"
        else:
            diffs = _changes(levels[k-1].solution, level.solution, drives)
            streak = streak+1 if healthy and previous_ok and np.all(np.asarray(diffs) < target) else 0
            status = "Converged" if streak >= 2 else "Confirm" if streak else "Review"
        rows.append((diffs, status))
        previous_ok = healthy
    return rows
