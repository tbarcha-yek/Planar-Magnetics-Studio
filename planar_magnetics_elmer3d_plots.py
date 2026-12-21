"""Plan views of a quarter-symmetry Elmer ring mesh and its copper fields."""
import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.path import Path
from matplotlib.ticker import MaxNLocator

from planar_magnetics_dialogs import (
    LINE, MUTED, NAVY, PALE, PAPER, StudioFigureCanvas, _label, _toolbar,
)
from planar_magnetics_elmer_plots import PHASES

QUANTITIES = ("Loss density", "Current density J", "Flux density B",
              "Jx", "Jy", "Jz", "Bx", "By", "Bz")
_UNITS = ("mW/mm³", "A/mm²", "mT") + ("A/mm²",) * 3 + ("mT",) * 3
# Sector order is also the order of the flattened polygon and value arrays.
_SIGNS = np.array(((1, 1), (-1, 1), (-1, -1), (1, -1)))
_COPPER, _FERRITE = "#C46A28", "#526780"


def _values(fields, drive, quantity, phase):
    """Return [foil, sector, patch] and a phase-independent limit per foil."""
    if quantity == 0:
        loss = fields.density(drive)
        return np.repeat(loss[:, None], 4, axis=1), loss.max(axis=1)
    current = quantity in (1, 3, 4, 5)
    basis = fields.j if current else fields.b
    v = np.einsum("p,fcpd->fcd", drive, basis) * (1.e-6 if current else 1.e3)
    # Reflection reverses the circulation of a polar vector. Preserve the
    # drive sense by reversing J, while axial B picks up a second minus sign.
    sx, sy = _SIGNS.T
    signs = np.column_stack((sx, sy, np.ones_like(sx)))
    if current:
        signs *= (sx * sy)[:, None]
    components = v[:, None] * signs[None, :, None, :]
    if quantity >= 3:
        k = (quantity - 3) % 3
        components = components[..., k:k+1]
    norm = np.linalg.norm(components, axis=-1)
    limit = norm.max(axis=(1, 2))
    if phase is None:
        return norm, limit
    sample = (components * np.exp(1j * np.deg2rad(phase))).real
    return (sample[..., 0] if quantity >= 3 else np.linalg.norm(sample, axis=-1)), limit


def _polygons(grid, indices):
    return [grid.xy_mm[list(grid.patches[i])] for i in indices]


def _mirror(polygons):
    return [poly * sign for sign in _SIGNS for poly in polygons]


def _footprint(ax, grid, preview=False):
    """Use the mesh yoke contour, omitting both internal symmetry cuts."""
    edges = set()
    for index in np.flatnonzero(grid.yoke):
        patch = grid.patches[index]
        for a, b in zip(patch, patch[1:] + patch[:1]):
            edge = (min(a, b), max(a, b))
            if edge in edges:
                edges.remove(edge)
            else:
                edges.add(edge)
    outline = [grid.xy_mm[[a, b]] for a, b in sorted(edges)
               if not np.any((grid.xy_mm[a] == 0) & (grid.xy_mm[b] == 0))]
    ax.set_facecolor(PALE)
    for mask, color in ((grid.yoke, "#E0E7EF"), (grid.zones >= 2, _FERRITE if preview else "#B9C7D8")):
        shapes = _mirror(_polygons(grid, np.flatnonzero(mask)))
        ax.add_collection(PolyCollection(shapes, facecolors=color, edgecolors="none",
                                         antialiased=False, zorder=0))
    if outline:
        lines = _mirror(outline)
        ax.add_collection(LineCollection(lines, colors=PAPER, linewidths=1.5, zorder=3))
        ax.add_collection(LineCollection(lines, colors=NAVY, linewidths=.75,
                                         linestyles="dashed", zorder=4))
    visible = np.vstack(_polygons(grid, np.flatnonzero(grid.yoke | (grid.zones > 0))))
    x, y = visible.max(axis=0) * 1.06
    ax.set(xlim=(-x, x), ylim=(-y, y), aspect="equal", xlabel="x (mm)", ylabel="y (mm)")


def _style(ax, title):
    ax.tick_params(labelsize=8, colors=MUTED)
    ax.set_title(title, fontsize=9, color=NAVY, fontweight="bold")
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(MaxNLocator(nbins=5))
        axis.label.set(size=9, color=MUTED)
    for spine in ax.spines.values():
        spine.set_color(LINE)


def _section(grid):
    """Extract the exact x–z cross section at y = 0, including split patches."""
    cuts = []
    for i, patch in enumerate(grid.patches):
        for a, b in zip(patch, patch[1:] + patch[:1]):
            if grid.xy_mm[a, 1] == grid.xy_mm[b, 1] == 0:
                x0, x1 = sorted(grid.xy_mm[[a, b], 0])
                cuts.append((x0, x1, i))
    cuts.sort()
    x = np.array([a for a, _, _ in cuts] + [cuts[-1][1]])
    return x, grid.ids[:, [i for _, _, i in cuts]]


def mesh_preview(figure, model, grid):
    """Show the meshed quarter and two sections through real element faces."""
    figure.clear()
    gs = figure.add_gridspec(2, 2, width_ratios=(1.25, 1), height_ratios=(1.4, 1))
    plan = figure.add_subplot(gs[:, 0])
    section, rim = (figure.add_subplot(gs[row, 1]) for row in (0, 1))
    _footprint(plan, grid, preview=True)
    copper = _polygons(grid, np.flatnonzero(grid.zones == 1))
    plan.add_collection(PolyCollection(_mirror(copper), facecolors=_COPPER,
                                       edgecolors="none", antialiased=False))
    plan.add_collection(PolyCollection(_polygons(grid, range(len(grid.patches))),
                                       facecolors="none", edgecolors=NAVY,
                                       linewidths=.36, alpha=.62))
    _style(plan, "Quarter mesh · yoke outline")
    x, ids = _section(grid)
    n = len(model.labels)
    colors = ListedColormap([_COPPER] * n + [PALE, _FERRITE])
    for ax in (section, rim):
        ax.pcolormesh(x, grid.z_mm, ids, shading="flat", cmap=colors,
                      vmin=.5, vmax=n+2.5, rasterized=True)
        ax.set(ylabel="z (mm)")
    pad = .03 * model.shell_mm
    section.set(xlim=(0, model.shell_mm+pad),
                ylim=(model.extent_mm[0]-pad, model.extent_mm[1]+pad))
    _style(section, "Section at y = 0 mm")
    rows, cols = np.nonzero(ids == 1)
    start = cols.min()
    span = x[min(cols.max()+1, start+6)] - x[start]
    low, high = model.foil_z_mm[0]
    margin = .2 * (high-low)
    rim.vlines(x, grid.z_mm[0], grid.z_mm[-1], color=NAVY, linewidth=.6)
    rim.hlines(grid.z_mm, x[0], x[-1], color=NAVY, linewidth=.6)
    rim.set(xlim=(x[start]-.12*span, x[start]+span), ylim=(low-margin, high+margin),
            xlabel="x (mm) · Independent scales")
    rim.ticklabel_format(useOffset=False)
    edge = 1000 * (x[start+1] - x[start])
    _style(rim, f"{model.labels[0]} · {len(np.unique(rows))} cells · {edge:.3g} µm rim")
    for ax in (section, rim):
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3))


def _readout(polygons, values, label, unit):
    """Find the containing polygon without interpolating across a rim."""
    low = np.array([p.min(axis=0) for p in polygons])
    high = np.array([p.max(axis=0) for p in polygons])
    paths = [Path(p) for p in polygons]

    def describe(x, y):
        point = np.abs([x, y])
        sector = int(x < 0) if y >= 0 else 3-int(x < 0)
        match = ((low <= point) & (point <= high)).all(axis=1)
        for k in np.flatnonzero(match):
            if paths[k].contains_point(point, radius=1.e-10):
                return (f"{label}   {values[sector, k]:.5g} {unit}\n"
                        f"x {x:.4g} mm   y {y:.4g} mm")
        return ""

    return describe


def _foil_loss(grid, fields, drive):
    power = fields.density(drive) * fields.volumes_mm3
    covered = grid.yoke[fields.patch_ids]
    return power[:, covered].sum(axis=1), power[:, ~covered].sum(axis=1)


def _draw(fig, model, grid, fields, drive, foil, quantity, phase, mesh, common):
    """Draw a symmetric full ring and the foil loss split by yoke coverage."""
    fig.clear()
    ax, bars = fig.subplots(1, 2, gridspec_kw={"width_ratios": (2.15, 1)})
    _footprint(ax, grid)
    polygons = _polygons(grid, fields.patch_ids)
    values, limits = _values(fields, drive, quantity, phase)
    limit = float(limits.max() if common else limits[foil]) or 1.
    signed = phase is not None and quantity >= 3
    colors = PolyCollection(_mirror(polygons), array=values[foil].ravel(), antialiased=False,
                            edgecolors=(0, 0, 0, .42) if mesh else "none", linewidths=.38,
                            cmap="RdBu_r" if signed else "viridis", rasterized=True)
    colors.set_clim(-limit if signed else 0., limit)
    colors.set_mouseover(False)
    ax.add_collection(colors)
    unit = _UNITS[quantity]
    tag = f"{model.labels[foil]} · {model.names[model.ports[foil]]}"
    ax.format_coord = _readout(polygons, values[foil], tag, unit)
    _style(ax, f"{model.labels[foil]} · {QUANTITIES[quantity]} ({unit})")
    cb = fig.colorbar(colors, ax=ax, shrink=.85, pad=.025)
    cb.locator = MaxNLocator(nbins=5)
    cb.update_ticks()
    cb.ax.tick_params(labelsize=8, colors=MUTED)
    cb.ax.set_navigate(False)

    under, outside = _foil_loss(grid, fields, drive)
    row = np.arange(len(model.labels))
    bars.barh(row, under, color=_FERRITE, height=.68, label="Under yoke")
    bars.barh(row, outside, left=under, color=_COPPER, height=.68, label="Exposed")
    bars.axhspan(foil-.5, foil+.5, color="#E4EDFC", zorder=0)
    bars.set(ylim=(len(row)-.5, -.5), xlim=(0., float((under+outside).max())*1.06 or 1.),
             xlabel="Loss from J (mW)")
    _style(bars, "")
    bars.xaxis.set_major_locator(MaxNLocator(nbins=3))
    # Keep all bars and their readouts even in a tightly stacked design.
    step = (len(row)+9)//10
    shown = row[foil % step::step]
    bars.set_yticks(shown, labels=[model.labels[i] for i in shown])
    bars.get_yticklabels()[foil//step].set(color=NAVY, fontweight="bold")
    bars.legend(loc="lower left", bbox_to_anchor=(0., 1.), ncol=2, fontsize=7,
                frameon=False, handlelength=1, columnspacing=.8, borderaxespad=0.)
    bars.set_navigate(False)

    def describe(x, y):
        i = int(np.floor(y+.5))
        if 0 <= i < len(row):
            return f"{model.labels[i]}   {under[i]+outside[i]:.5g} mW\nExposed   {outside[i]:.5g} mW"
        return ""

    bars.format_coord = describe
    total = under[foil] + outside[foil]
    note = f"{tag}   ·   {total:.5g} mW from J"
    if total > 0:
        note += f"   ·   {100*outside[foil]/total:.2f}% outside yoke"
    note += "   ·   Dashed yoke edge"
    return ax, bars, note


class FieldView(tk.Frame):
    """Select a foil by label or chart row. Phase and drive edits keep the zoom."""

    def __init__(self, parent):
        super().__init__(parent, bg=PAPER)
        controls = tk.Frame(self, bg=PAPER)
        controls.pack(fill="x", padx=4, pady=4)

        def select(options, width):
            box = ttk.Combobox(controls, state="readonly", values=options, width=width)
            box.current(0)
            box.pack(side="left", fill="x", expand=True, padx=3)
            box.bind("<<ComboboxSelected>>", lambda _: self._refresh())
            return box

        self.mesh = tk.BooleanVar(self)
        self.common = tk.BooleanVar(self)
        for var, text in ((self.mesh, "Mesh"), (self.common, "Common scale")):
            ttk.Checkbutton(controls, text=text, variable=var, command=self._refresh).pack(
                side="right", padx=3)
        self.foil = select(("Foil",), 8)
        self.quantity = select(QUANTITIES, 14)
        self.phase = select(PHASES, 10)
        self.figure = Figure(figsize=(7.5, 3.4), dpi=100, facecolor=PAPER, constrained_layout=True)
        self.canvas = StudioFigureCanvas(self.figure, self)
        self.canvas.mpl_connect("button_press_event", self._pick)
        self.toolbar = _toolbar(self.canvas, self)
        self.toolbar.pack(side="bottom", fill="x")
        self.note = _label(self, "", 9, MUTED, PAPER, padx=7)
        self.note.pack(side="bottom", fill="x")
        chart = self.canvas.get_tk_widget()
        chart.configure(width=1, height=1)
        chart.pack(fill="both", expand=True)
        self.clear()

    def clear(self):
        self._data = self._ax = self._bars = None
        self.figure.clear()
        self.figure.text(.5, .5, "Run Elmer to explore individual foil fields.",
                         color=MUTED, ha="center", va="center")
        self.note.configure(text="")
        self.toolbar.set_message("")
        self.canvas.draw_idle()

    def show(self, model, grid, fields, drive):
        reset = self._data is None or self._data[1] is not grid
        self._data = (model, grid, fields, np.array(drive, dtype=complex))
        labels = tuple(f"{label} · {model.names[p]}" for label, p in zip(model.labels, model.ports))
        self.foil.configure(values=labels)
        if reset or self.foil.current() < 0:
            self.foil.current(0)
        self._refresh(reset)

    def _pick(self, event):
        if (self._data is None or event.inaxes is not self._bars or event.button != 1
                or event.ydata is None or self.toolbar.mode):
            return
        i = int(np.floor(event.ydata+.5))
        if 0 <= i < len(self._data[0].labels):
            self.foil.current(i)
            self._refresh()

    def _refresh(self, reset=False):
        if self._data is None:
            return
        previous = None if reset or self._ax is None else (self._ax.get_xlim(), self._ax.get_ylim())
        q, index = self.quantity.current(), self.phase.current()
        self.phase.configure(state="readonly" if q else "disabled")
        angle = (index-1)*15 if q and index else None
        self._ax, self._bars, note = _draw(self.figure, *self._data, self.foil.current(), q,
                                          angle, self.mesh.get(), self.common.get())
        self.note.configure(text=note)
        self.toolbar.set_message("")
        if previous is not None and previous != (self._ax.get_xlim(), self._ax.get_ylim()):
            self.toolbar.push_current()
            self._ax.set(xlim=previous[0], ylim=previous[1])
            self.toolbar.push_current()
        self.canvas.draw_idle()
