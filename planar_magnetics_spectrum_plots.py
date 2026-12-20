"""Harmonic and small-signal impedance plots for the winding analysis window."""

import numpy as np
from matplotlib.ticker import MaxNLocator, NullFormatter

from planar_magnetics_visuals import LIGHT, _follow_size, _no_room, _prep, _text_in, eng


def _panels(fig, render, what):
    """Keep each pair of axes aligned as the canvas changes size or DPI."""
    def draw():
        # Matplotlib clears shared axes one at a time, propagating the default
        # [0, 1] x range to the still-logarithmic sibling unless reset first.
        for ax in fig.axes:
            if ax.get_xscale() == "log":
                ax.set_xscale("linear")
        _prep(fig, LIGHT)
        w, h = fig.get_size_inches()
        scale = min(w / 6.7, h / 3.4, 1.18)
        if scale * fig.dpi < 56:
            _no_room(fig, LIGHT, what)
            return
        left, right, bottom = .69 * scale / w, .51 * scale / w, .50 * scale / h
        width = 1 - left - right
        gap = .43 * scale / h
        height = (1 - bottom - gap - .35 * scale / h) / 2
        top = fig.add_axes((left, bottom + height + gap, width, height))
        base = fig.add_axes((left, bottom, width, height), sharex=top)
        for ax in (top, base):
            ax.spines[["right", "top"]].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color(LIGHT["rule"])
            ax.set_axisbelow(True)
            ax.tick_params(colors=LIGHT["muted"], labelsize=9 * scale,
                           length=3 * scale, pad=4 * scale)
            ax.grid(axis="y", color=LIGHT["rule"], linewidth=.65)
        top.tick_params(axis="x", which="both", bottom=False, labelbottom=False)
        render(top, base, scale, w * width / scale)
    draw()
    _follow_size(fig, draw)


def _heading(ax, scale, title, detail=None):
    ax.set_title(title, loc="left", pad=8 * scale, fontsize=10.5 * scale,
                 color=LIGHT["navy"], fontweight="bold")
    if detail:
        ax.set_title(detail, loc="right", pad=8 * scale, fontsize=9 * scale,
                     color=LIGHT["muted"], fontweight="normal", parse_math=False)


def _short_name(name, room, scale, dpi):
    """Keep the legend usable even for long names from external settings."""
    n = len(name)
    while n and _text_in(name[:n], 9, scale=scale, dpi=dpi) > room:
        n -= 1
    return name if n == len(name) else name[:max(n - 1, 1)] + "…"


def _positive(ax, values):
    peak = max(values, default=0.)
    ax.set_ylim(0, 1.1 * peak if peak else 1.)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=2))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.3g}")


def _legend(ax, names, width, scale):
    room = (width - 1.85) / len(names) - .34
    labels = [_short_name(name, room, scale, ax.figure.dpi) for name in names]
    legend = ax.legend(labels=labels, loc="lower right", bbox_to_anchor=(1., 1.04),
                       ncol=len(names), frameon=False, fontsize=9 * scale, borderpad=0,
                       borderaxespad=0, handlelength=1., columnspacing=.9, handletextpad=.4)
    for text in legend.get_texts():
        text.set_parse_math(False)


def _traces(segments, turns):
    """Two values at each edge retain jumps, including a handoff between coils."""
    data = {name: np.asarray(segments.get(name, []), float).reshape(-1, 4) for name in turns}
    times = np.unique(np.concatenate([[0., 1.], *(a[:, :2].ravel() for a in data.values())]))
    x = np.column_stack([times[:-1], times[1:]])
    traces = {}
    for name, pieces in data.items():
        y = np.zeros_like(x)
        parts = pieces[pieces[:, 0] < pieces[:, 1]]
        if len(parts):
            parts = parts[parts[:, 0].argsort()]
            i = np.searchsorted(parts[:, 0], times[:-1], side="right") - 1
            occupied = (i >= 0) & (times[:-1] < parts[i, 1])
            a, b, u, v = parts[i[occupied]].T[:, :, None]
            y[occupied] = u + (x[occupied] - a) / (b - a) * (v - u)
        traces[name] = y.ravel()
    return x.ravel(), traces


def draw_waveform(fig, segments, f_hz, turns, colors):
    """One input period, before any redistribution by the capacitive network."""
    x, traces = _traces(segments, turns)
    net = sum(y * turns[name] for name, y in traces.items())
    # Use one scale for the period. At a sine zero crossing the local
    # magnitudes can themselves consist entirely of phase roundoff.
    carried = sum(abs(y) * turns[name] for name, y in traces.items())
    net[abs(net) <= 32 * np.finfo(float).eps * np.max(carried, initial=0.)] = 0.
    unit, rate = (("ns", 1e9) if f_hz > 1e6 else ("µs", 1e6) if f_hz > 1e3 else ("ms", 1e3))
    t = x * (rate / f_hz)

    def render(top, base, scale, width):
        _heading(top, scale, "Winding current (A)")
        _heading(base, scale, "Net MMF (A·turn)", "One period   ·   " + eng(f_hz, "Hz"))
        for name, trace in traces.items():
            top.plot(t, trace, color=colors[name], linewidth=1.8 * scale)
        _legend(top, tuple(turns), width, scale)
        base.plot(t, net, color=LIGHT["navy"], linewidth=1.8 * scale)
        base.fill_between(t, 0., net, color=LIGHT["sky"])
        for ax in (top, base):
            ax.axhline(0., color=LIGHT["muted"], linewidth=.8 * scale, zorder=1)
            ax.margins(y=.10)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.3g}")
            ax.grid(axis="x", color=LIGHT["track"], linewidth=.65)
        base.set_xlim(0, t[-1])
        base.xaxis.set_major_locator(MaxNLocator(nbins=min(12, int(width / .55))))
        base.set_xlabel(f"Time ({unit})", fontsize=9.5 * scale,
                        color=LIGHT["ink"], labelpad=5 * scale)
    _panels(fig, render, "one switching period")


def draw_harmonics(fig, result, colors):
    """Stack copper watts only. Net MMF is the magnitude of each RMS phasor."""
    rows = result["rows"]
    order = np.array([row["k"] for row in rows])
    mmf = np.abs([row["net_At"] for row in rows])
    names = tuple(rows[0]["windings"]) if rows else tuple(result["windings"])
    mw = {name: np.array([row["windings"][name] * 1000 for row in rows]) for name in names}

    def render(top, base, scale, width):
        _heading(top, scale, "AC copper loss (mW)")
        detail = f"DC bias  {result['net_dc_At']:.4g} A·turn" if "net_dc_At" in result else None
        _heading(base, scale, "Net MMF (A·turn RMS)", detail)
        bottom = np.zeros(len(rows))
        for name in names:
            top.bar(order, mw[name], width=.62, color=colors[name], bottom=bottom)
            bottom += mw[name]
        _legend(top, names, width, scale)
        _positive(top, bottom)
        base.vlines(order, 0, mmf, color=LIGHT["navy"], linewidth=2 * scale)
        base.plot(order, mmf, "o", color=LIGHT["navy"],
                  markersize=(5 if len(order) <= 60 else 2.5) * scale, clip_on=False)
        _positive(base, mmf)
        count = max(order, default=1)
        limit = int(width / .38)
        if count <= limit:
            ticks = np.arange(1, count + 1)
        else:
            locator = MaxNLocator(nbins=limit, integer=True)
            step = int(locator.tick_values(0, count)[1])
            ticks = np.r_[1, np.arange(step, count + 1, step)]
        base.set_xticks(ticks)
        pad = 1.4 if count == 1 else .7
        base.set_xlim(1 - pad, count + pad)
        base.set_xlabel("Harmonic order   ·   Fundamental " + eng(result["f0_hz"], "Hz"),
                        fontsize=9.5 * scale, color=LIGHT["ink"], labelpad=5 * scale)
    _panels(fig, render, "the harmonic spectrum")


def _log_ticks(low, high, count):
    """Prefer 1, 2, 5 frequency ticks, even on sweeps spanning part of a decade."""
    decades = np.arange(np.floor(np.log10(low)), np.ceil(np.log10(high)) + 1)
    for multiples in ([1, 2, 5], [1]):
        candidates = (10. ** decades[:, None] * multiples).ravel()
        ticks = candidates[(low <= candidates) & (candidates <= high)]
        if len(ticks) < 2:
            return np.geomspace(low, high, count)
        if len(ticks) <= count:
            return ticks
    return ticks[::int(np.ceil(len(ticks) / count))]


def draw_sweep(fig, sweep, driven):
    """Input impedance with the solver's sampled or refined peaks."""
    frequencies = np.asarray(sweep["f_hz"])
    z = np.asarray(sweep["Z_ohm"])
    peaks = np.asarray(sweep["peaks_hz"])
    fixed = sweep.get("fixed", True)
    if len(peaks) and sweep.get("peak_Z_ohm") is not None:
        # A narrow resonance can sit far above its neighbors on the log grid.
        frequencies, first = np.unique(np.r_[peaks, frequencies], return_index=True)
        z = np.r_[sweep["peak_Z_ohm"], z][first]
    magnitude, phase = np.abs(z), np.angle(z, deg=True)
    indices = [int(np.argmin(abs(frequencies - p))) for p in peaks]

    def render(top, base, scale, width):
        name = _short_name(driven, width - 4.35, scale, fig.dpi)
        model = "R and L held fixed" if fixed else "R and L by frequency"
        _heading(top, scale, "Input impedance |Z| (Ω)", f"{name} driven   ·   {model}")
        note = "First peak" if fixed and "peak_Z_ohm" in sweep else "First sampled peak"
        note = note + "  " + eng(frequencies[indices[0]], "Hz") if indices else "No peak detected"
        _heading(base, scale, "Phase (°)", note)
        base.set_xscale("log")
        for ax, values, color in ((top, magnitude, LIGHT["navy"]), (base, phase, "#287C9C")):
            ax.plot(frequencies, values, color=color, linewidth=1.8 * scale)
            ax.grid(axis="x", color=LIGHT["track"], linewidth=.65)
            ax.tick_params(which="minor", colors=LIGHT["rule"])
            for f in frequencies[indices]:
                ax.axvline(f, color=LIGHT["warn"], linestyle="--", linewidth=scale, zorder=1)
        top.plot(frequencies[indices], magnitude[indices], "o", markersize=6 * scale,
                 color=LIGHT["warn"], markeredgecolor=LIGHT["bg"])
        low, high = magnitude.min(), magnitude.max()
        if low > 0 and high > 12 * low:
            top.set_yscale("log")
            top.set_yticks(_log_ticks(low, high, 4))
            top.yaxis.set_major_formatter(lambda v, _: eng(v, "", digits=2).strip().replace(" ", ""))
            top.yaxis.set_minor_formatter(NullFormatter())
        else:
            _positive(top, magnitude)
        span = 90 if np.max(abs(phase)) <= 90.01 else 180
        base.set_ylim(-1.12 * span, 1.12 * span)
        base.set_yticks(np.linspace(-span, span, 5))
        base.axhline(0, color=LIGHT["muted"], linewidth=.8 * scale, zorder=1)
        fmin, fmax = frequencies[0], frequencies[-1]
        ticks = _log_ticks(fmin, fmax, int(width / 1.05))
        labels = [eng(x, "Hz") for x in ticks]
        caption = "Frequency"
        # Near a sharp peak, engineering notation can round distinct sample
        # frequencies to identical labels. Keep the log scale in physical Hz.
        if len(set(labels)) != len(labels):
            caption = f"Frequency offset from {fmin:.12g} Hz"
            labels = [eng(x - fmin, "Hz") for x in ticks]
        base.set_xticks(ticks, labels)
        base.xaxis.set_minor_formatter(NullFormatter())
        base.set_xlim(fmin, fmax)
        base.set_xlabel(caption, fontsize=9.5 * scale, color=LIGHT["ink"], labelpad=5 * scale)
    _panels(fig, render, "the impedance sweep")
