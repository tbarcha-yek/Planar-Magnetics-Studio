"""Explore cell-centre fields from a linear Elmer winding basis on the Tk thread."""

import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from planar_magnetics_dialogs import (
    MUTED, NAVY, PALE, PAPER, StudioFigureCanvas, _label, _toolbar,
)

QUANTITIES = ("Current density Jφ", "Flux density B", "Radial field Br", "Axial field Bz")
PHASES = ("Magnitude",) + tuple(f"Phase {a}°" for a in range(0, 360, 15))
REGIONS = ("Copper stack", "Core section", "Full domain")


def _values(fields, drive, quantity, phase):
    """Add peak phasors before taking the magnitude or sampling Re(F exp(jωt))."""
    components = ((fields.j,), (fields.br, fields.bz), (fields.br,), (fields.bz,))[quantity]
    factor = 1e-6 if quantity == 0 else 1e3   # A/m² → A/mm², T → mT
    combined = [factor * np.einsum("p,pij->ij", drive, field) for field in components]
    norm = np.hypot(*map(np.abs, combined)) if len(combined) == 2 else np.abs(combined[0])
    if phase is None:
        return norm, norm
    rotation = np.exp(1j * np.deg2rad(phase))
    samples = [(value * rotation).real for value in combined]
    # For elliptical polarization the phasor norm can exceed the largest
    # instantaneous vector length. Keep the colour scale fixed as phase changes.
    return (np.hypot(*samples) if len(samples) == 2 else samples[0]), norm


def _bounds(model, region, r, z):
    if region == 2:
        return (r[0], r[-1]), (z[0], z[-1])
    if region == 1:
        pad = .03 * model.shell_mm
        return (0., model.shell_mm + pad), (model.extent_mm[0] - pad, model.extent_mm[1] + pad)
    foils = model.foil_z_mm if region == 0 else (model.foil_z_mm[region - 3],)
    left, right = model.inner_mm, model.outer_mm
    low, high = foils[-1][0], foils[0][1]
    xpad, ypad = .02 * (right - left), .08 * (high - low)
    return (left - xpad, right + xpad), (low - ypad, high + ypad)


def _interfaces(r, z, ids):
    """Draw true material boundaries at element edges, even with one cell per foil."""
    i, j = np.nonzero(ids[1:] != ids[:-1])
    y = z[i + 1]
    horizontal = np.column_stack((r[j], y, r[j + 1], y))
    i, j = np.nonzero(ids[:, 1:] != ids[:, :-1])
    x = r[j + 1]
    vertical = np.column_stack((x, z[i], x, z[i + 1]))
    return np.vstack((horizontal, vertical)).reshape(-1, 2, 2)


def _readout(model, ids, r, z, values, unit):
    names = [f"{label} · {model.names[p]}" for label, p in zip(model.labels, model.ports)]
    names.extend(("Air", "Ferrite"))

    def describe(x, y):
        j, i = np.searchsorted(r, x, side="right") - 1, np.searchsorted(z, y, side="right") - 1
        if not (0 <= i < ids.shape[0] and 0 <= j < ids.shape[1]):
            return ""
        tag = names[ids[i, j] - 1]
        value = values[i, j]
        if not np.ma.is_masked(value):
            tag += f"   {value:.5g} {unit}"
        return f"{tag}\nr {x:.4f} mm   z {y:.4f} mm"

    return describe


def _draw(fig, model, grid, fields, drive, quantity, phase, region, mesh):
    """Use physical cell edges on both nonuniform axes. Never interpolate across gaps."""
    fig.clear()
    ax, cax = fig.subplots(1, 2, gridspec_kw={"width_ratios": (34, 1)})
    r, z = 1e3 * grid.r[::2], 1e3 * grid.z[::2]
    ids = grid.ids
    values, norm = _values(fields, drive, quantity, phase)
    unit = "A/mm²" if quantity == 0 else "mT"
    signed = phase is not None and quantity != 1
    peak = float(norm[ids == region-2].max() if region >= 3 else norm.max())
    limit = peak or 1.
    if quantity == 0:
        values = np.ma.masked_where(ids > len(model.labels), values)
        ax.set_facecolor(PALE)
        # Only the winding carries conduction current. Draw the core in grey.
        if region in (1, 2):
            shade = ax.pcolormesh(r, z, ids == len(model.labels) + 2,
                                  cmap=ListedColormap([PALE, "#C4CFDE"]), vmin=0, vmax=1,
                                  shading="flat", rasterized=True)
            shade.set_mouseover(False)
    colors = ax.pcolormesh(r, z, values, cmap="RdBu_r" if signed else "viridis",
                           vmin=-limit if signed else 0., vmax=limit,
                           shading="flat", rasterized=True)
    colors.set_mouseover(False)  # The toolbar uses the labelled cell readout.
    line = NAVY if quantity == 0 else "white"
    ax.add_collection(LineCollection(_interfaces(r, z, ids), colors=line, linewidths=.6, alpha=.68))
    if mesh:
        ax.vlines(r, z[0], z[-1], color="black", linewidth=.42, alpha=.38)
        ax.hlines(z, r[0], r[-1], color="black", linewidth=.42, alpha=.38)
    xlim, ylim = _bounds(model, region, r, z)
    ax.set(xlim=xlim, ylim=ylim, xlabel="Radius r (mm)", ylabel="Height z (mm)")
    ax.format_coord = _readout(model, ids, r, z, values, unit)
    detail = ("Phasor norm" if quantity == 1 else "Peak") if phase is None else f"ωt = {phase}°"
    title = f"{QUANTITIES[quantity]} ({unit})   ·   {detail}"
    if not peak:
        title += "   ·   Zero field"
    ax.set_title(title, loc="left", fontsize=10, color=NAVY, fontweight="bold")
    ax.xaxis.set_major_locator(MaxNLocator(nbins=7))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    bar = fig.colorbar(colors, cax=cax, extend="both" if signed and region >= 3 else
                       "max" if region >= 3 else "neither")
    bar.locator = MaxNLocator(nbins=6)
    bar.update_ticks()
    cax.set_navigate(False)
    for axis in (ax, cax):
        axis.tick_params(labelsize=9, colors=MUTED)
    return ax


class FieldView(tk.Frame):
    """Field and phase selection reuse the solved basis, including complex drive phase."""

    def __init__(self, parent):
        super().__init__(parent, bg=PAPER)
        self._data = self._ax = None
        controls = tk.Frame(self, bg=PAPER)
        controls.pack(fill="x", padx=4, pady=4)

        def select(options, width, reset=False):
            box = ttk.Combobox(controls, state="readonly", values=options, width=width)
            box.current(0)
            box.pack(side="left", fill="x", expand=True, padx=3)
            box.bind("<<ComboboxSelected>>", lambda e: self._refresh(reset))
            return box

        self.mesh = tk.BooleanVar(self)
        ttk.Checkbutton(controls, text="Mesh", variable=self.mesh, command=self._refresh).pack(
            side="right", padx=3)
        self.quantity = select(QUANTITIES, 19)
        self.phase = select(PHASES, 11)
        self.region = select(REGIONS, 13, True)
        self.figure = Figure(figsize=(7.5, 3), dpi=100, facecolor=PAPER, constrained_layout=True)
        self.canvas = StudioFigureCanvas(self.figure, self)
        self.toolbar = _toolbar(self.canvas, self)
        self.toolbar.pack(side="bottom", fill="x")
        _label(self, "Cell centres   ·   Independent axis scales   ·   Point at a cell for its value",
               9, MUTED, PAPER, padx=7).pack(side="bottom", fill="x")
        chart = self.canvas.get_tk_widget()
        chart.configure(width=1, height=1)
        chart.pack(fill="both", expand=True)
        self.clear()

    def clear(self):
        """Drop field data and navigation history if the model changes."""
        self._data = self._ax = None
        self.figure.clear()
        self.figure.text(.5, .5, "Run Elmer to explore the fields.", color=MUTED,
                         ha="center", va="center")
        self.toolbar.set_message("")
        self.canvas.draw_idle()

    def show(self, model, grid, fields, drive):
        reset = self._data is None or self._data[1] is not grid
        self._data = (model, grid, fields, np.asarray(drive, complex).copy())
        labels = tuple(f"{label} · {model.names[p]}" for label, p in zip(model.labels, model.ports))
        self.region.configure(values=REGIONS + labels)
        if self.region.current() < 0:
            self.region.current(0)
        self._refresh(reset)

    def _refresh(self, reset=False):
        if self._data is None:
            return
        previous = None if reset or self._ax is None else (self._ax.get_xlim(), self._ax.get_ylim())
        angle_index = self.phase.current()
        phase = (angle_index - 1) * 15 if angle_index else None
        self._ax = _draw(self.figure, *self._data, self.quantity.current(), phase,
                         self.region.current(), self.mesh.get())
        self.toolbar.set_message("")
        if previous is not None and previous != (self._ax.get_xlim(), self._ax.get_ylim()):
            self.toolbar.push_current()  # Home returns to the chosen region.
            self._ax.set(xlim=previous[0], ylim=previous[1])
            self.toolbar.push_current()
        self.canvas.draw_idle()


def mesh_preview(figure, model, grid):
    """Plot generated material cells and a magnified inner rim before launch."""
    figure.clear()
    r, z = 1000*grid.r[::2], 1000*grid.z[::2]
    n = len(model.labels)
    # Use the actual cell identifiers, so blank layer positions remain visible.
    colors = ListedColormap(["#C46A28"]*n + [PALE, "#526780"])
    section, rim = figure.subplots(2, 1, gridspec_kw={"height_ratios": (1.7, 1)})
    for ax in (section, rim):
        ax.pcolormesh(r, z, grid.ids, shading="flat", cmap=colors, vmin=.5, vmax=n+2.5,
                      rasterized=True)
        ax.tick_params(labelsize=8, colors=MUTED)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
        for spine in ax.spines.values():
            spine.set_color("#CFD9E4")
    section.set_title("Annular section   ·   Copper and ferrite   ·   r, z in mm",
                      fontsize=10, color=NAVY, fontweight="bold", loc="left")
    pad = .05*model.shell_mm
    section.set(xlim=(0, model.shell_mm + pad),
                ylim=(model.extent_mm[0]-pad, model.extent_mm[1]+pad))
    rows, cols = np.nonzero(grid.ids == 1)
    start = cols.min()
    edge_um = (r[start+1] - r[start])*1000
    low, high = model.foil_z_mm[0]
    span = r[min(cols.max()+1, start+10)] - model.inner_mm
    margin = .23*(high-low)
    rim.set_title(f"{model.labels[0]}   ·   {len(np.unique(rows))} cells through copper"
                  f"   ·   {edge_um:.3g} µm at rim", fontsize=10, color=NAVY, fontweight="bold", loc="left")
    rim.vlines(r, z[0], z[-1], color=NAVY, linewidth=.6)
    rim.hlines(z, r[0], r[-1], color=NAVY, linewidth=.6)
    rim.set(xlim=(model.inner_mm-.17*span, model.inner_mm+span),
            ylim=(low-margin, high+margin))
    rim.ticklabel_format(useOffset=False)
    rim.set_xlabel("Radius (mm)   ·   Independent axis scales", fontsize=9, color=MUTED)
