"""Routed PCB mesh and field views in the board coordinate system, in mm.

The plots use the actual swept elements, including bore and contact edges.
No interpolation or reflection can carry a value across an insulating gap.
"""
from tkinter import ttk

import numpy as np
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import ListedColormap
from matplotlib.path import Path
from matplotlib.ticker import MaxNLocator

from planar_magnetics_dialogs import MUTED, NAVY, PALE
from planar_magnetics_elmer3d_plots import (
    FieldView as RingView, QUANTITIES, _UNITS, _style,
)

_FOIL, _VIA, _PIN = "#C46A28", "#0C8179", "#355DA3"
_FERRITE, _OTHER = "#879AB1", "#D1DAE6"
PREVIEW_COLORS = (("Foil + pad", _FOIL), ("Via", _VIA), ("Lead", _PIN), ("Ferrite", _FERRITE))


def _color(region):
    return {"foil": _FOIL, "via": _VIA}.get(region.kind, _PIN)


def _outline(grid, mask):
    """Return exterior and bore edges of the selected set of triangles."""
    cells = grid.triangles[mask]
    edges = np.concatenate([cells[:, (0, 1)], cells[:, (1, 2)], cells[:, (2, 0)]])
    pairs, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    return grid.xy_mm[pairs[counts == 1]]


def _bounds(grid, mask):
    p = grid.xy_mm[grid.triangles[mask]].reshape(-1, 2)
    lo, hi = p.min(axis=0), p.max(axis=0)
    return (lo + hi)/2, (hi - lo).max()/2


def _focus(ax, center, radius):
    x, y = center
    ax.set(xlim=(x-radius, x+radius), ylim=(y-radius, y+radius), aspect="equal",
           xlabel="x (mm)", ylabel="y (mm)", facecolor=PALE)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(MaxNLocator(nbins=4))
        axis.get_major_formatter().set_useOffset(False)


def _section(grid, center, direction):
    """Cut each triangle at signed distance along a line through center.

    The half-open convention keeps a cut on a shared edge only once.
    Return the 1D stations of the cut and the prism IDs over all z intervals.
    """
    xy = grid.xy_mm - center
    t = xy @ direction
    dist = xy @ np.array([-direction[1], direction[0]])
    dist[abs(dist) < 1.e-10] = 0.
    d = dist[grid.triangles]
    a = t[grid.triangles]
    b, e = np.roll(a, -1, axis=1), np.roll(d, -1, axis=1)
    row, edge = np.nonzero((d > 0) != (e > 0))
    k = (row, edge)
    hits = a[k] + (b[k]-a[k])*d[k]/(d[k]-e[k])
    lo, hi = np.sort(hits.reshape(-1, 2), axis=1).T
    order = np.argsort(lo)
    order = order[hi[order]-lo[order] > 1.e-10]
    return np.r_[lo[order], hi[order[-1]]], grid.ids[:, row[::2][order]]


def _contact(grid, region_id, slab):
    """Choose a barrel of this turn and the nearest corresponding wall pin."""
    region = grid.regions[region_id-1]
    vertices = np.unique(grid.triangles[grid.ids[slab] == region_id])
    connected = np.isin(grid.triangles, vertices).any(axis=1)
    adjacent = set(grid.ids[slab, connected])
    vias, leads = [], []
    for i, part in enumerate(grid.regions, 1):
        if part.port != region.port:
            continue
        if part.kind == "via":
            vias.append((i, *_bounds(grid, grid.ids[slab] == i)))
        elif part.kind in ("lead_in", "lead_out"):
            leads.append((i, *_bounds(grid, (grid.ids == i).any(axis=0))))
    if not vias or not leads:
        return None
    pairs = [(v, p) for v in vias for p in leads]
    return min(pairs, key=lambda pair: (pair[0][0] not in adjacent,
                                        np.linalg.norm(pair[0][1]-pair[1][1])))


def mesh_preview(figure, model, grid, foil=0):
    """Draw the physical foil, a plated contact and a vertical cut toward its pin."""
    figure.clear()
    n = len(grid.regions)
    idx = next(i for i, part in enumerate(grid.regions, 1)
               if part.kind == "foil" and part.label == model.labels[foil])
    region = grid.regions[idx-1]
    slab = np.flatnonzero((grid.ids == idx).any(axis=1))[0]
    plane = grid.ids[slab]
    pts = grid.xy_mm[grid.triangles]
    gs = figure.add_gridspec(2, 2, width_ratios=(1.45, 1.))
    plan = figure.add_subplot(gs[:, 0])
    detail, section = (figure.add_subplot(gs[i, 1]) for i in (0, 1))
    colors = [(_color(r) if r.port == region.port else _OTHER) for r in grid.regions]
    colors.extend((PALE, _FERRITE))
    rgba = np.asarray(colors)[plane-1]
    for ax in (plan, detail):
        ax.add_collection(PolyCollection(pts, facecolors=rgba, edgecolors="none",
                                         antialiased=False, rasterized=True))
        ax.add_collection(PolyCollection(pts[plane <= n], facecolors="none", edgecolors=NAVY,
                                         linewidths=.38, alpha=.58))
        for i, part in enumerate(grid.regions, 1):
            if part.port == region.port and part.kind.startswith("lead"):
                mask = (grid.ids == i).any(axis=0)
                ax.add_collection(LineCollection(_outline(grid, mask), colors=_PIN,
                                                 linestyles="dashed", linewidths=1.2))
    _style(plan, f"{region.label} · {model.names[region.port]} · dashed lead outlines")
    center, span = _bounds(grid, (grid.ids != n+1).any(axis=0))
    _focus(plan, center, 1.06*span)
    contact = _contact(grid, idx, slab)
    if contact:
        (via, origin, vr), (pin, endpoint, pr) = contact
        via_label, pin_label = grid.regions[via-1].label, grid.regions[pin-1].label
        mid = (origin+endpoint)/2
        width = max(1.45*pr, 2*vr)
        detail_width = width + np.linalg.norm(origin-endpoint)/2
        direction = endpoint-origin
        if np.linalg.norm(direction) < 1.e-8:
            direction = np.array([1., 0.])
        direction /= np.linalg.norm(direction)
        detail_title = f"{via_label} toward {pin_label}"
        plan.plot(*origin, marker="o", markersize=15, markerfacecolor="none",
                  markeredgecolor=NAVY, markeredgewidth=1.3)
    else:
        origin = mid = pts[plane == idx][0].mean(axis=0)
        direction = np.array([1., 0.])
        detail_title, detail_width = region.label, span*.25
    _style(detail, detail_title)
    _focus(detail, mid, detail_width)
    detail.plot(*np.stack((mid-2*detail_width*direction, mid+2*detail_width*direction)).T,
                color=NAVY, linewidth=.85, linestyle="-.")
    stations, ids = _section(grid, origin, direction)
    low = min(r.low for r in grid.regions if not r.kind.startswith("lead"))
    high = max(r.high for r in grid.regions if not r.kind.startswith("lead"))
    x = (mid-origin) @ direction
    section.pcolormesh(stations, grid.z_mm, ids, cmap=ListedColormap(colors),
                       vmin=.5, vmax=n+2.5, shading="flat", rasterized=True)
    section.set(xlim=(x-detail_width, x+detail_width), ylim=(low-.18*(high-low), high+.18*(high-low)),
                ylabel="z (mm)", xlabel="Distance along cut (mm)")
    _style(section, "Section · z expanded")
    for ax in (detail, section):
        ax.xaxis.set_major_locator(MaxNLocator(nbins=3))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3))


def _group(grid, part):
    """Rows compare foils, barrels of one winding, or all lead segments."""
    region = grid.regions[part]
    if region.kind == "via":
        return [i for i, r in enumerate(grid.regions) if r.kind == "via" and r.port == region.port]
    kind = region.kind.split("_")[0]
    return [i for i, r in enumerate(grid.regions) if r.kind.startswith(kind)]


def _values(grid, data, part, slab, quantity, phase, common):
    """Mean over the selected z interval. Average vectors before taking norms."""
    density, j, b = data
    current = quantity in (1, 3, 4, 5)
    basis = (j if current else b) if quantity else density[..., None]
    if quantity >= 3:
        axis = (quantity-3) % 3
        basis = basis[..., axis:axis+1]
    scale = (1.e-6 if current else 1.e3) if quantity else 1.
    inside = grid.ids == part + 1
    steps = np.flatnonzero(inside.any(axis=1)) if slab is None else [slab]
    mask = inside[steps[0]]
    # Each region is the same set of triangles extruded through all its slabs.
    weights = np.diff(grid.z_mm)[steps]
    mean = np.average(basis[np.ix_(steps, mask)], axis=0, weights=weights) * scale
    peak = np.linalg.norm(mean, axis=-1)
    limit = peak.max()
    if common:
        # Stable across every part, depth and phase for this drive.
        copper = grid.ids <= len(grid.regions)
        limit = np.linalg.norm(basis[copper], axis=-1).max() * scale
    if quantity and phase is not None:
        instant = (mean * np.exp(1j * np.deg2rad(phase))).real
        peak = instant[:, 0] if quantity >= 3 else np.linalg.norm(instant, axis=-1)
    return mask, peak, float(limit) or 1.


def _readout(polygons, values, label, unit):
    low, high = polygons.min(axis=1), polygons.max(axis=1)

    def describe(x, y):
        match = ((low <= (x, y)) & ((x, y) <= high)).all(axis=1)
        for k in np.flatnonzero(match):
            if Path(polygons[k]).contains_point((x, y), radius=1.e-10):
                return (f"{label}   {values[k]:.5g} {unit}\n"
                        f"x {x:.4g} mm   y {y:.4g} mm")
        return ""

    return describe


def _draw(fig, model, grid, data, power, part, slab, quantity, phase, mesh, common):
    fig.clear()
    ax, bars = fig.subplots(1, 2, gridspec_kw={"width_ratios": (2.15, 1)})
    region = grid.regions[part]
    mask, values, limit = _values(grid, data, part, slab, quantity, phase, common)
    polygons = grid.xy_mm[grid.triangles[mask]]
    center, radius = _bounds(grid, mask)
    _focus(ax, center, radius * (1.08 if region.kind == "foil" else 1.25))
    unit = _UNITS[quantity]
    signed = quantity >= 3 and phase is not None
    colors = PolyCollection(polygons, array=values, antialiased=False, rasterized=True,
                            edgecolors=(0, 0, 0, .42) if mesh else "none", linewidths=.38,
                            cmap="RdBu_r" if signed else "viridis")
    colors.set_clim(-limit if signed else 0., limit)
    colors.set_mouseover(False)
    ax.add_collection(colors)
    ax.format_coord = _readout(polygons, values, region.label, unit)
    _style(ax, f"{region.label} · {QUANTITIES[quantity]} ({unit})")
    cb = fig.colorbar(colors, ax=ax, shrink=.85, pad=.025)
    cb.locator = MaxNLocator(nbins=5)
    cb.update_ticks()
    cb.ax.tick_params(labelsize=8, colors=MUTED)
    cb.ax.set_navigate(False)

    group = _group(grid, part)
    selected = group.index(part)
    row = np.arange(len(group))
    labels = [grid.regions[i].label for i in group]
    bars.barh(row, power[group], color=_color(region), height=.68)
    bars.axhspan(selected-.5, selected+.5, color="#E4EDFC", zorder=0)
    bars.set(ylim=(len(row)-.5, -.5), xlim=(0., float(power[group].max())*1.06 or 1.),
             xlabel="Loss from J (mW)")
    name = model.names[region.port]
    title = {"foil": "Foils and pads", "via": f"{name} barrels"}.get(region.kind, "Lead segments")
    _style(bars, title)
    bars.xaxis.set_major_locator(MaxNLocator(nbins=3))
    step = (len(row)+9)//10
    shown = row[selected % step::step]
    bars.set_yticks(shown, labels=[labels[i] for i in shown])
    bars.get_yticklabels()[selected//step].set(color=NAVY, fontweight="bold")
    bars.set_navigate(False)

    def describe(x, y):
        i = int(np.floor(y+.5))
        if 0 <= i < len(row):
            return f"{labels[i]}   {power[group[i]]:.5g} mW"
        return ""

    bars.format_coord = describe
    note = f"{region.label} · {name}   ·   {power[part]:.5g} mW whole part"
    return ax, bars, note


class FieldView(RingView):
    """Browse actual foils, barrels and feed segments, including individual z cells."""

    def __init__(self, parent):
        super().__init__(parent)
        self.foil.configure(width=9)
        self.quantity.configure(width=12)
        self.phase.configure(width=9)
        self.note.pack_forget()
        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", before=self.canvas.get_tk_widget())
        self.depth = ttk.Combobox(footer, state="readonly", width=19, values=("Full depth",))
        self.depth.current(0)
        self.depth.pack(side="right", padx=3)
        self.depth.bind("<<ComboboxSelected>>", lambda _: self._refresh())
        self.note.pack(in_=footer, side="left", fill="x", expand=True)
        self.note.lift(footer)

    def show(self, model, grid, fields, drive):
        reset = self._data is None or self._data[1] is not grid
        data = fields.average(drive)
        heat = data[0] * fields.volumes_mm3
        power = np.bincount(grid.ids.ravel(), weights=heat.ravel())[1:len(grid.regions)+1]
        self._data = (model, grid, data, power)
        labels = tuple(f"{r.label} · {model.names[r.port]}" for r in grid.regions)
        self.foil.configure(values=labels)
        if reset or self.foil.current() < 0:
            self.foil.current(0)
        self._refresh(reset)

    def _pick(self, event):
        if (self._data is None or event.inaxes is not self._bars or event.button != 1
                or event.ydata is None or self.toolbar.mode):
            return
        i = int(np.floor(event.ydata+.5))
        group = _group(self._data[1], self.foil.current())
        if 0 <= i < len(group):
            self.foil.current(group[i])
            self._refresh()

    def _refresh(self, reset=False):
        if self._data is None:
            return
        part = self.foil.current()
        grid = self._data[1]
        if reset or self._part != part:
            reset = True
            self._part = part
            self._steps = np.flatnonzero((grid.ids == part+1).any(axis=1))
            middle = .5 * (grid.z_mm[1:] + grid.z_mm[:-1])
            labels = tuple(f"z = {middle[i]:.5g} mm" for i in self._steps)
            self.depth.configure(values=("Full depth",) + labels)
            self.depth.current(0)
        depth = self.depth.current()
        slab = self._steps[depth-1] if depth else None
        previous = None if reset or self._ax is None else (self._ax.get_xlim(), self._ax.get_ylim())
        q, index = self.quantity.current(), self.phase.current()
        self.phase.configure(state="readonly" if q else "disabled")
        angle = (index-1)*15 if q and index else None
        self._ax, self._bars, note = _draw(self.figure, *self._data, part, slab, q, angle,
                                          self.mesh.get(), self.common.get())
        self.note.configure(text=note)
        self.toolbar.set_message("")
        if previous is not None and previous != (self._ax.get_xlim(), self._ax.get_ylim()):
            self.toolbar.push_current()
            self._ax.set(xlim=previous[0], ylim=previous[1])
            self.toolbar.push_current()
        self.canvas.draw_idle()
