"""Routed PCB tables for the desktop and the reproducible CSV report."""
import csv
from io import StringIO

import numpy as np

from planar_magnetics_elmer_pcb import (_LIMITS, _MAP_LIMITS, _WORK, _WORK_LIMIT,
                                        _label, _grade, _fields_ok)
from planar_magnetics_elmer_pcb_convergence import depth_values
from planar_magnetics_elmer_report import _percent
from planar_magnetics_elmer3d_heat import HEAT_LIMITS, heat_source, elemental_heat
from planar_magnetics_toolkit import __version__


def _masks(grid):
    foil = np.array([s.kind == "foil" for s in grid.regions])
    via = np.array([s.kind == "via" for s in grid.regions])
    owner = np.array([s.port for s in grid.regions])
    return foil, via, owner


def _heat(grams, u):
    return 500*np.einsum('i,kij,j->k', u.conj(), grams, u).real


def _depth_rows(study):
    """Use the previous value as the reference. A new nonzero needs review."""
    if len(study.model.names) != 2:
        yield ("Two ports required", "—", "—", "—", None, None, "—", None, "Unavailable")
        return
    previous = {}
    for i, level in enumerate(study.levels):
        label = _label(study, i)
        row = depth_values(study.grid, level.solution)
        clean = _fields_ok(level) and (i == 0 or _fields_ok(study.levels[i-1]))
        for key, value in row.items():
            old = previous.get(key)
            if old is None:
                change, status = None, "Baseline"
            else:
                change = 100.*(value/old-1.) if old else (0. if value == 0 else None)
                passed = change is not None and abs(change) < study.tolerance_pct
                status = "OK" if passed else "Review"
            yield (label, *key, old, value, "OK" if clean else "Review", change, status)
        previous = row


def depth_summary(study):
    """Count per-step passes. Never hide an undefined change behind a zero floor."""
    if len(study.model.names) != 2:
        return {}
    counts = {}
    for row in _depth_rows(study):
        if row[4] is not None:
            ok, total = counts.get(row[0], (0, 0))
            counts[row[0]] = (ok + int(row[-1] == "OK"), total+1)
    return counts


def _progress(study, drive):
    """Regrade the solved sequence without modifying the as-run stopping record."""
    streak = 0
    screened = depth_summary(study) if study.levels[0].mesh.depth_count else {}
    for i, level in enumerate(study.levels):
        label = _label(study, i)
        if i == 0:
            changes = ()
            status = "Single mesh" if len(study.levels) == 1 else "Baseline"
        else:
            changes, streak = _grade(study.grid, study.levels[i-1], level, drive,
                                     study.tolerance_pct, streak, study.adaptive_drive)
            if study.adaptive:
                status = "Converged" if streak >= 2 else ("Confirm" if streak else "Review")
            else:
                # Fixed studies display one change at a time. They may vary the
                # geometry and cannot establish adaptive convergence.
                changes = changes[:-1]
                streak = 0
                passed = max(x.percent for x in changes) < study.tolerance_pct
                if level.mesh.depth_count:
                    ok, total = screened.get(label, (0, 0))
                    passed &= ok == total and _fields_ok(study.levels[i-1]) and _fields_ok(level)
                else:
                    passed &= all(lv.checks.get(_WORK, 0.) < _WORK_LIMIT
                                  for lv in study.levels[i-1:i+1])
                status = "Within target" if passed else "Review"
        yield label, level, changes, streak, status


def mesh_rows(study, drive):
    rows = []
    for label, level, changes, _, status in _progress(study, drive):
        values = [c.percent for c in changes] or [None]*(9 if study.adaptive else 8)
        rows.append((label, level.cells, level.solution.heat_mw(drive).sum(),
                     *values, level.seconds, status))
    return rows


def _worst_rows(study, drive):
    for label, _, changes, streak, status in _progress(study, drive):
        c = max(changes, key=lambda c: c.percent, default=None)
        where = (c.metric, c.worst, c.drive, c.percent) if c else ("—", "—", "—", None)
        yield (label, *where, streak if study.adaptive else None, status)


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
    extra = ("Forms %",) if study.adaptive else ()
    yield "Convergence", ("Mesh", "Cells", "mW", "R %", "L %", "Drive L %", "Foil %", "Via %",
                          "Lead %", "PCB %", "Total %", *extra, "Time (s)", "Change"), mesh_rows(study, u)
    yield "Refinement", ("Mesh", "Worst change", "Location", "Drive", "Max %", "Streak", "Status"), list(
        _worst_rows(study, u))
    yield "Depth", ("Mesh", "Item", "Drive", "Unit", "Previous", "Value", "Fields", "Step %", "Step"), list(
        _depth_rows(study))
    limits = {**_LIMITS, **_MAP_LIMITS, **HEAT_LIMITS, _WORK: _WORK_LIMIT}
    checks = [(_label(study, i), key, val, limits[key],
               "OK" if (val < limits[key] if key == _WORK else val <= limits[key]) else "Review")
              for i, lv in enumerate(study.levels) for key, val in lv.checks.items()]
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
    row(["Mesh threshold (%)", study.tolerance_pct, "Relative to prior mesh, full basis and selected drive"])
    depth = study.levels[0].mesh.depth_count != 0
    if depth:
        row(["Copper depth", "Fixed planar mesh. Slabs split across the domain including vias and air.",
             "Through applies to unselected layers.", "Depth counts grade mesh changes independently of field checks."])
        for label, (ok, total) in depth_summary(study).items():
            row(["Depth checks passed", label, ok, "of", total])
    if len(m.names) == 2:
        row(["Depth screen", "Passive wall R12 and foil + pads, natural current sharing",
             "P=(1,0) S=(0,1) Q=(1,2j) OPP=(1,-2) CM=(2,1) peak A",
             "Step % = 100 × (value / previous − 1). Both zero gives zero."])
    row(["Complex work", "Maximum entry of integrated J and B work minus measured IᴴV",
         f"Review at or above {_WORK_LIMIT:g} µΩ"])
    if any(study.work_bounds):
        row(["Relative work bounds", "Diagnostics over all complex drives",
             "100 × (volume / terminal − 1). Requires a positive definite terminal form."])
        row(["Mesh", "Power", "Min (%)", "Max (%)", "Availability"])
        for i, bounds in enumerate(study.work_bounds):
            for name, (low, high) in zip(("Real", "Reactive"), bounds):
                row([_label(study, i), name, low, high, "Available" if low is not None else "Unavailable"])
    for i, level in enumerate(study.levels):
        row(["Copper heat source", _label(study, i), heat_source(level.checks)])
    extra = ["Selected layers", "Selected through"] if depth else []
    row(["Mesh", "Through", "Angular", "Via sides", "Radial", "Air", *extra])
    for i, lv in enumerate(study.levels):
        v = lv.mesh
        values = [" ".join(v.depth_labels), v.depth_count] if depth else []
        row([_label(study, i), v.through, v.angular, v.via_sides, v.radial, v.air, *values])
    if study.adaptive:
        a = study.adaptive
        row(["Adaptive edge refinement", "Two consecutive changes below target with passing field checks"])
        row(["Maximum passes", a.max_passes, "Cell limit", a.max_cells, "Growth limit (%)", a.growth_pct])
        row(["Original target (%)", study.run_target_pct, "Original stop", study.stop_reason])
        if study.adaptive_drive is not None:
            row(["As-run drive", "Re (A peak)", "Im (A peak)"])
            for port, x in zip(m.names, study.adaptive_drive):
                row([port, x.real, x.imag])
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
    if study.adaptive:
        row(["Largest changes by metric", "Current target and selected drive"])
        row(["Mesh", "Metric", "Region or entry", "Drive", "Change (%)"])
        for label, _, changes, _, _ in _progress(study, u):
            for change in changes:
                row([label, change.metric, change.worst, change.drive, change.percent])
        row([])
        row(["Refined conductor sides", "Midpoint and normal depth before splitting"])
        row(["Mesh", "Dominant region", "x (mm)", "y (mm)", "Depth (µm)", "Priority"])
        for i, marks in enumerate(study.marks):
            for mark in marks:
                row([_label(study, i), mark.body, mark.x_mm, mark.y_mm, mark.depth_um, mark.score])
        row([])
    if study.adaptive or depth:
        row(["Wall impedance by mesh"])
        row(["Mesh", "Row", "Column", "R (mΩ)", "L (µH)"])
        for i, level in enumerate(study.levels):
            for (j, k), z in np.ndenumerate(level.solution.impedance):
                row([_label(study, i), m.names[j], m.names[k], z.real*1.e3,
                     z.imag*1.e6/(2*np.pi*m.frequency_hz)])
        row([])
    title = "Copper regions" if elemental_heat(study.levels[-1].checks) else "Native copper regions"
    row([title, "One count per physical volume"])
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
    row(["Region", *(_label(study, i) for i in range(len(study.levels)))])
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
