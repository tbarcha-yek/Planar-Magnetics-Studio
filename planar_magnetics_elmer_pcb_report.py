"""Routed PCB tables for the desktop and the reproducible CSV report."""
import csv
from io import StringIO

import numpy as np

from planar_magnetics_elmer_pcb import _LIMITS, _MAP_LIMITS, _mesh_name
from planar_magnetics_elmer_report import _percent
from planar_magnetics_toolkit import __version__


def _masks(grid):
    foil = np.array([s.kind == "foil" for s in grid.regions])
    via = np.array([s.kind == "via" for s in grid.regions])
    owner = np.array([s.port for s in grid.regions])
    return foil, via, owner


def _heat(grams, u):
    return 500*np.einsum('i,kij,j->k', u.conj(), grams, u).real


def _changes(study, before, after, u):
    """Compare entries and individual bodies, with a small floor only at zero."""
    foil, via, owner = _masks(study.grid)
    pcb = foil | via
    z, w = before.impedance, after.impedance

    def worst(a, b):
        scale = max(np.max(abs(a)), np.max(abs(b)), 1.e-30)
        return 100*float(np.max(abs(b-a)/np.maximum(abs(a), 1.e-9*scale)))

    def values(s, x):
        h = s.heat_mw(x)
        board = np.bincount(owner[pcb], h[pcb], minlength=len(z))
        return h[foil], h[via], h[~pcb], np.r_[board, board.sum()], h.sum()

    changes = []
    for drive in (*np.eye(len(z)), u):
        changes.append([worst(a, b) for a, b in zip(values(before, drive), values(after, drive))])
    # Leakage may be sensitive even when the self and mutual terms barely change.
    return (worst(z.real, w.real), worst(z.imag, w.imag),
            worst(np.vdot(u, z.imag @ u).real, np.vdot(u, w.imag @ u).real),
            *np.max(changes, axis=0))


def mesh_rows(study, drive):
    u = np.asarray(drive, complex)
    rows, last = [], None
    for level in study.levels:
        s = level.solution
        total = s.heat_mw(u).sum()
        if last is None:
            shifts = (None,)*8
            status = "Single mesh" if len(study.levels) == 1 else "Baseline"
        else:
            shifts = _changes(study, last, s, u)
            status = "Within target" if max(shifts) < study.tolerance_pct else "Review"
        rows.append((_mesh_name(level.mesh), level.cells, total, *shifts, level.seconds, status))
        last = s
    return rows


def _layers(study, u, heat, compare):
    """Whole foil with pads, plus the matched same-port barrel slice separately."""
    g, fields, m = study.grid, study.fields, study.model
    foil, via, owner = _masks(g)
    slab = fields.cells//len(g.triangles)
    body = g.ids.ravel()[fields.cells]-1
    mid = (g.z_mm[1:]+g.z_mm[:-1])/2
    mapped = _heat(fields.cell_grams, u)
    refs = [_heat(r.layer_grams, u) for r in study.references.values()]
    rows = []
    for j, k in enumerate(np.flatnonzero(foil)):
        r = g.regions[k]
        if (r.label, r.port) != (m.labels[j], m.ports[j]):
            raise ValueError("Copper region and physical layer orders differ.")
        mask = via[body] & (owner[body] == r.port) & (mid[slab] > r.low) & (mid[slab] < r.high)
        add = mapped[mask].sum()
        label = f"{r.label}  {m.names[r.port]} · T{m.turns[j]}"
        rows.append((*compare(label, heat[k], [x[j] for x in refs]), add, heat[k]+add))
    return rows


def _vias(study, u, heat):
    g = study.grid
    mid = (g.z_mm[1:]+g.z_mm[:-1])/2
    currents = study.fields.axial @ u
    for k, r in enumerate(g.regions):
        if r.kind == 'via':
            valid = np.flatnonzero((mid > r.low) & (mid < r.high))
            idx = valid[np.argmax(abs(currents[k, valid]))]
            amp = currents[k, idx]
            yield (r.label, study.model.names[r.port], heat[k], mid[idx],
                   amp.real, amp.imag, abs(amp), np.angle(amp, deg=True) if abs(amp) > 1.e-10 else None)


def tables(study, drive):
    u = np.asarray(drive, complex)
    m, g = study.model, study.grid
    heat = study.final.heat_mw(u)
    refs = list(study.references.values())
    columns = ("Elmer", *(c for name in study.references for c in (name, "Δ %")))

    def compare(label, value, others):
        return (label, value, *(c for x in others for c in (x, _percent(x, value))))

    foil, via, owner = _masks(g)
    pcb = foil | via
    groups = [("Total", np.ones_like(pcb), "grams"), ("PCB", pcb, "pcb_grams"),
              ("Foils + pads", foil, "layer_grams"), ("Vias", via, "via_grams"),
              ("Wall leads", ~pcb, "lead_grams")]
    losses = []
    for p, name in enumerate((None, *m.names), -1):
        for label, mask, attr in groups:
            per_foil = attr == "layer_grams"
            if name:
                label = name + " · " + label
                mask = mask & (owner == p)
            values = []
            for r in refs:
                part = _heat(getattr(r, attr), u)
                if name:
                    part = part[np.array(m.ports) == p] if per_foil else part[p]
                values.append(part.sum())
            losses.append(compare(label, heat[mask].sum(), values))
    yield "Losses", ("Copper (mW)", *columns), losses

    matrices = []
    zs = [s.impedance for s in (study.final, *refs)]
    ls = np.imag(zs)/(2*np.pi*m.frequency_hz)
    for kind, unit, values in (("R", "mΩ", np.real(zs)*1.e3), ("L", "µH", ls*1.e6)):
        for i, a in enumerate(m.names):
            for j, b in enumerate(m.names):
                matrices.append(compare(f"{kind} {a}, {b} ({unit})", values[0, i, j], values[1:, i, j]))
    active = np.flatnonzero(abs(u) > 1.e-12)
    if len(active):
        i = active[0]
        partial = np.einsum('i,kij,j->k', u.conj(), ls, u).real*1.e9/abs(u[i])**2
        matrices.append(compare(f"L drive/{m.names[i]}² (nH)", partial[0], partial[1:]))
    yield "RAC & L", ("Wall ports", *columns), matrices
    yield "Layers", ("Foil (mW)", *columns, "+ Via (mW)", "Slice (mW)"), _layers(study, u, heat, compare)
    yield "Vias", ("Via", "Port", "mW", "z (mm)", "Re (A)", "Im (A)", "|I| (A)", "Angle (°)"), list(
        _vias(study, u, heat))
    yield "Convergence", ("Mesh", "Cells", "mW", "R %", "L %", "Drive L %", "Foil %", "Via %",
                          "Lead %", "PCB %", "Total %", "Time (s)", "Change"), mesh_rows(study, u)
    limits = {**_LIMITS, **_MAP_LIMITS}
    checks = [(_mesh_name(lv.mesh), key, val, limits[key], "OK" if val <= limits[key] else "Review")
              for lv in study.levels for key, val in lv.checks.items()]
    yield "Checks", ("Mesh", "Residual", "Maximum", "Limit", "Status"), checks


def export(study, drive, delimiter=","):
    """Record mesh controls and complex regional loss matrices in SI units."""
    u = np.asarray(drive, complex)
    m, g, d = study.model, study.grid, study.design
    out = StringIO()
    row = csv.writer(out, delimiter=delimiter, lineterminator="\n").writerow
    row(["Planar Magnetics Studio", __version__, "Elmer 3D routed PCB", "Wall terminals"])
    row(["Peak phasors, exp(+jωt)", "IN positive", "Cycle-mean copper loss", "z = 0 at board bottom"])
    row(["Frequency (Hz)", m.frequency_hz, "Temperature (°C)", m.temperature_c])
    row(["Conductivity (S/m)", m.sigma, "Relative permeability", m.mu_r])
    row(["Core", d.core.name, "Gap (mm)", d.gap_mm, "Adhesive (µm)", d.t_adh_um])
    row(["Foil radii (mm)", m.inner_mm, m.outer_mm, "Board thickness (mm)", d.stack.total_thickness_mm()])
    row(["Via drill (mm)", d.d.via_drill_mm, "Plating (µm)", d.d.via_plating_um if d.d.via_drill_mm else None])
    row(["Domain min xyz (mm)", *g.xy_mm.min(axis=0), g.z_mm[0]])
    row(["Domain max xyz (mm)", *g.xy_mm.max(axis=0), g.z_mm[-1]])
    row(["Comparison", study.comparison_note or ("100 × (Studio − Elmer) / |Elmer|" if study.references
                                                else "Elmer only")])
    row(["Mesh threshold (%)", study.tolerance_pct, "Relative to prior mesh, unit drives and selected drive"])
    row(["Mesh", "Through", "Angular", "Via sides", "Radial", "Air"])
    for lv in study.levels:
        v = lv.mesh
        row([_mesh_name(v), v.through, v.angular, v.via_sides, v.radial, v.air])
    row(["Port", "Re (A peak)", "Im (A peak)"])
    for name, amp in zip(m.names, u):
        row([name, amp.real, amp.imag])
    for title, header, rows in tables(study, u):
        row([])
        row([title])
        row(header)
        for values in rows:
            row(values)
    row([])
    row(["Native copper regions", "One count per physical volume"])
    row(["Region", "Winding", "Kind", "Centroid x (mm)", "Centroid y (mm)", "Bottom z (mm)",
         "Top z (mm)", "Area (mm²)", "Loss (mW)"])
    for r, loss in zip(g.regions, study.final.heat_mw(u)):
        row([r.label, m.names[r.port], r.kind, r.shape.centroid.x, r.shape.centroid.y,
             r.low, r.high, r.shape.area, loss])
    row([])
    row(["Elmer regional heat", "mW = 500 Re(Iᴴ G I)"])
    row(["Region", "Row", "Column", "Re G (Ω)", "Im G (Ω)"])
    for r, form in zip(g.regions, study.final.grams):
        for (i, j), x in np.ndenumerate(form):
            row([r.label, m.names[i], m.names[j], x.real, x.imag])
    row([])
    row(["Selected drive by mesh (mW)", "PCB change includes each winding and the board total"])
    row(["Region", *(_mesh_name(lv.mesh) for lv in study.levels)])
    loss = np.stack([lv.solution.heat_mw(u) for lv in study.levels])
    for r, values in zip(g.regions, loss.T):
        row([r.label, *values])
    row([])
    row(["Via current by depth", "Positive toward +z at each slab midpoint"])
    row(["Via", "Winding", "Bottom (mm)", "Top (mm)", "Re (A peak)", "Im (A peak)"])
    for r, amps in zip(g.regions, study.fields.axial @ u):
        if r.kind == "via":
            for a, b, current in zip(g.z_mm, g.z_mm[1:], amps):
                if r.low < (a+b)/2 < r.high:
                    row([r.label, m.names[r.port], a, b, current.real, current.imag])
    return out.getvalue()
