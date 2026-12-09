#!/usr/bin/env python3
"""
================================================================================
 PLANAR MAGNETICS STUDIO - presentation layer (palette, KPI summaries, figures)
================================================================================
Everything in this module DRAWS. Every number it shows is read from a result
dictionary returned by planar_magnetics_toolkit; no engineering quantity is
calculated here, so a figure cannot disagree with the Results tables beside it.

Contents
  LIGHT / DARK        colour palettes (navy #1F3864 / light blue #DEEBF7)
  summarize_*()       KPI tiles and the verdict badge of each analysis window
  figure_op()         operating point: margin-to-limit bars and the loss split
  figure_dcr()        DC resistance: current density or potential on the copper,
                      per-winding split
  figure_acr()        AC resistance: MMF through the stack, aligned per-layer strip
  figure_cap()        capacitances: interface bars and winding-pair totals
  figure_coupling()   inductance / coupling matrices and gap sensitivity
  figure_assembly()   exploded 3D view of the populated stack between the core halves
  polish_legacy()     applies the palette to a figure drawn by the toolkit

VERSION HISTORY
  v7.6.0 figure_dcr(view="potential"): the potential over one turn with
         equipotential lines, in its own colour ramp. figure_assembly draws
         the core halves from the real outline (leg-tip flats, corner radii)
         and views the stack from the primary side (ASSEMBLY_VIEW).
  v7.5.0 First release (GUI presentation visuals).
================================================================================
"""
import math

import numpy as np
import matplotlib
from matplotlib import font_manager
from matplotlib import patheffects
from matplotlib.artist import Artist
from matplotlib.colors import LinearSegmentedColormap, PowerNorm, to_rgb
from matplotlib.figure import FigureBase
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle

from planar_magnetics_toolkit import (BLANK_LAYER, CU_WEIGHTS_UM,
                                        assemble_stack3d, build_outline,
                                        core_leg_frame, _slot_outline)

# ------------------------------------------------------------------------------
# 1. PALETTE AND TYPE
# ------------------------------------------------------------------------------
LIGHT = dict(name="light", bg="#FFFFFF", stage="#F3F6FA", panel="#F3F6FA",
             rule="#D5DCE6", track="#E9EEF5", navy="#1F3864", sky="#DEEBF7",
             title="#1F3864", ink="#18202B", muted="#5F6B7B",
             ok="#1E8E3E", warn="#B26A00", bad="#C62828",
             core="#8A93A0", ferrite="#5B626D", halo="#FFFFFF")
DARK = dict(name="dark", bg="#0D1524", stage="#0D1524", panel="#16213A",
            rule="#2B3A57", track="#1B2742", navy="#9DC3E6", sky="#1F3864",
            title="#EAF0F8", ink="#EAF0F8", muted="#8FA0B8",
            ok="#3CCB6A", warn="#F2A541", bad="#FF6B5E",
            core="#7C8798", ferrite="#4A515C", halo="#0D1524")


def _font_stack():
    """UI family first; matplotlib keeps its bundled DejaVu Sans as last resort."""
    have = set(font_manager.get_font_names())
    stack = [f for f in ("Segoe UI", "Selawik", "Inter", "Noto Sans") if f in have]
    return stack + ["DejaVu Sans"]


FONT = _font_stack()


def apply_style():
    """Shared look for every figure in the desktop app, including the drawings
    the toolkit makes (coil, slot detail, stack preview, layer map)."""
    matplotlib.rcParams.update({
        "font.family": FONT, "font.size": 10,
        "axes.edgecolor": LIGHT["rule"], "axes.labelcolor": LIGHT["ink"],
        "axes.titlecolor": LIGHT["title"], "axes.titleweight": "bold",
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": LIGHT["muted"], "ytick.color": LIGHT["muted"],
        "text.color": LIGHT["ink"], "grid.color": LIGHT["rule"],
        "figure.facecolor": LIGHT["bg"], "axes.facecolor": LIGHT["bg"],
        "savefig.facecolor": LIGHT["bg"], "legend.frameon": False,
    })


def eng(value, unit, digits=3):
    """1.234e-5 H -> '12.3 µH'. None or non-finite -> an em dash."""
    if value is None or not math.isfinite(value):
        return "—"
    if value == 0:
        return "0 " + unit
    for scale, prefix in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"),
                          (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= scale * 0.9995:
            break
    scaled = value / scale
    magnitude = int(math.floor(math.log10(abs(scaled))))
    decimals = max(0, digits - 1 - magnitude)
    if abs(round(scaled, decimals)) >= 10 ** (magnitude + 1):   # 0.9996 rounds up a decade
        decimals = max(0, decimals - 1)
    return "%.*f %s%s" % (decimals, scaled, prefix, unit)


def _fig_of(owner):
    return owner if isinstance(owner, FigureBase) else owner.figure


def _prep(fig, pal):
    fig.clear()
    fig.set_facecolor(pal["bg"])
    fig._pm_text, fig._pm_ticks = [], []
    return fig


def _txt(owner, x, y, s, size=11, color=None, weight="normal", **kw):
    """Text registered for size scaling when the window is resized."""
    art = owner.text(x, y, s, fontsize=size, color=color, fontweight=weight, **kw)
    _fig_of(owner)._pm_text.append((art, size))
    return art


def _note(owner, art, size):
    _fig_of(owner)._pm_text.append((art, size))
    return art


def _ticks(ax, size=10, pal=LIGHT):
    ax.tick_params(labelsize=size, colors=pal["muted"], length=3)
    ax.figure._pm_ticks.append((ax, size))


def _responsive(fig, ref=(10.9, 3.8), lo=0.70, hi=1.55):
    """Scale type with the window so a maximised window on a projector reads
    from the back of the room and a small window does not collide. `ref` is
    the figure size in inches that the point sizes in this module were set
    for; inches keep the result independent of display scaling."""
    def apply(_event=None):
        width, height = fig.get_size_inches()
        s = min(max(min(width / ref[0], height / ref[1]), lo), hi)
        for art, size in fig._pm_text:
            art.set_fontsize(size * s)
        for ax, size in fig._pm_ticks:
            ax.tick_params(labelsize=size * s)

    apply()
    previous = getattr(fig, "_pm_resize_cid", None)
    if previous is not None:                 # figure redrawn in place
        fig.canvas.mpl_disconnect(previous)
    fig._pm_resize_cid = fig.canvas.mpl_connect("resize_event", apply)


def _section(fig, x, y, s, pal, extra=None):
    _txt(fig, x, y, s, 9.5, pal["muted"], "bold", va="center")
    if extra:
        _txt(fig, x, y - 0.062, extra, 9.5, pal["muted"], va="center")


def _mix(color, other, t):
    a, b = np.array(to_rgb(color)), np.array(to_rgb(other))
    return tuple(a + (b - a) * t)


# ------------------------------------------------------------------------------
# 2. KPI SUMMARIES  (tiles + verdict badge, plain data for the Tk window)
# ------------------------------------------------------------------------------
def _kpi(label, value, sub="", tone="ink", badge=None, accent=None):
    return {"label": label, "value": value, "sub": sub, "tone": tone,
            "badge": badge, "accent": accent}


def _turns_label(w):
    text = "%s  ·  %d turn%s" % (w.name, w.turns, "" if w.turns == 1 else "s")
    return text + (" × %d parallel" % w.parallel if w.parallel > 1 else "")


def summarize_op(res, plan, colors):
    util, ok = res["B_utilization"], res["B_ok"]
    if util is not None:
        peak = ("" if abs(res["B_peak_mT"] - res["dB_mT"]) < 0.05
                else "peak %.1f mT  ·  " % res["B_peak_mT"])
        sub = "%s%.0f %% of %.0f mT reference" % (peak, 100 * util, res["B_limit_mT"])
        badge = ("PASS", "ok") if ok else ("FAIL", "bad")
    elif res["flux_basis"] == "unknown":
        sub, badge = "peak not checked: enter a start flux", None
    else:
        sub, badge = "no material reference at this temperature", None
    core = res["core_loss"]
    tiles = [
        _kpi("Flux swing ΔB", "%.1f mT" % res["dB_mT"], sub, badge=badge),
        _kpi("Magnetizing L", eng(res["L_m_H"], "H", 4),
             "ΔI %s on-pulse  ·  A_L %.0f nH" % (eng(res["dI_mag_A"], "A"), res["A_L_nH"])),
        _kpi("Core loss", eng(core["P_W"], "W"),
             ("%.1f kW/m³ at ΔB/2 = %.1f mT" % (core["Pv_kW_m3"], res["dB_mT"] / 2))
             if core["P_W"] is not None else "no loss data for this model"),
        _kpi("Copper + core", eng(res["P_total_W"], "W") if res["P_total_W"] is not None
             else eng(res["P_cu_W"], "W"),
             ("copper %s  +  core %s" % (eng(res["P_cu_W"], "W"), eng(core["P_W"], "W")))
             if res["P_total_W"] is not None else "copper only", tone="navy"),
    ]
    fails = int(ok is False) + sum(not w["J_ok"] for w in res["windings"].values())
    if fails:
        badge = ("%d CHECK%s OVER LIMIT" % (fails, "" if fails == 1 else "S"), "bad")
    elif ok is None:
        badge = ("FLUX PEAK NOT CHECKED", "warn")
    else:
        badge = ("ALL CHECKS PASS", "ok")
    return {"tiles": tiles, "badge": badge}


def summarize_dcr(res, plan, colors, analytic=None):
    sub = "exact-shape field solve at %g °C" % res["temp_C"]
    if analytic and analytic.get("classic"):
        sub = "classic ring formula reads %+.0f %%" % (
            100 * (analytic["classic"] / res["R_turn"] - 1))
    tiles = [_kpi("One turn", eng(res["R_turn"], "Ω", 4), sub)]
    for w in plan.windings:
        r = res["windings"][w.name]
        n = r["n_link_vias"]
        tiles.append(_kpi(_turns_label(w), eng(r["R_total"], "Ω", 4),
                          "incl. %d link via%s, %s" % (n, "" if n == 1 else "s",
                                                       eng(r["R_link_vias"], "Ω")),
                          accent=colors[w.name]))
    return {"tiles": tiles, "badge": None}


def summarize_acr(res, plan, colors, cu_weight):
    t_um = CU_WEIGHTS_UM[cu_weight]
    tiles = [_kpi("Skin depth", "%.0f µm" % (res["delta_mm"] * 1e3),
                  "%s copper = %.2f δ  ·  porosity η %.2f"
                  % (cu_weight, t_um / (res["delta_mm"] * 1e3), res["eta"]))]
    for w in plan.windings:
        r = res["windings"][w.name]
        tiles.append(_kpi("%s  R_ac / R_dc" % w.name,
                          "—" if r["Fr_eff"] is None else "%.3f×" % r["Fr_eff"],
                          "%s at %g kHz" % (eng(r["R_ac"], "Ω", 4), res["f_hz"] / 1e3),
                          accent=colors[w.name]))
    return {"tiles": tiles, "badge": None}


def summarize_cap(res, plan, colors):
    tiles = [_kpi("P–S barrier", "%.1f pF" % res["C_iso_pF"] if res.get("has_barrier")
                  else "none", "sum of facing primary–secondary sheets"
                  if res.get("has_barrier") else "no secondary winding")]
    for w in plan.windings:
        s = res["self"][w.name]
        rp = s.get("R_p_ohm")
        tiles.append(_kpi("%s  self-capacitance" % w.name, "%.1f pF" % s["C_self_pF"],
                          "others floating" + ("  ·  R_p %s" % eng(rp, "Ω") if rp else ""),
                          accent=colors[w.name]))
    tiles.append(_kpi("Dielectric", "εr %.3g" % res["er"], "tan δ %.4g" % res["tan_d"]))
    return {"tiles": tiles, "badge": None}


def _difference(a, b, space=" "):
    """a against b in percent, signed, with a plain zero."""
    change = round(100 * (a / b - 1), 1)
    return ("0.0" if change == 0 else "%+.1f" % change) + space + "%"


def summarize_q3d_layers(res, plan, colors):
    fea, app = res["fea"], res["app"]

    def beside(a, b):
        return "toolkit %.1f pF" % b + ("" if not b else "  ·  " + _difference(a, b))

    tiles = []
    if "barrier" in fea["seen"]:
        tiles.append(_kpi("P–S barrier, Q3D", "%.1f pF" % fea["seen"]["barrier"],
                          beside(fea["seen"]["barrier"], app["seen"]["barrier"])))
    pairs = [(f["C_pF"], a["C_pF"], f["layers"]) for f, a in
             zip(fea["interfaces"], app["interfaces"]) if a["C_pF"]]
    if pairs:
        f, a, layers = max(pairs, key=lambda item: abs(item[0] / item[1] - 1))
        tiles.append(_kpi("Largest layer difference", _difference(f, a),
                          "L%d–L%d  ·  %.1f against %.1f pF" % (*layers, f, a)))
    for w in plan.windings[:5 - len(tiles) - bool(fea["core"])]:
        tiles.append(_kpi("%s self, Q3D" % w.name, "%.1f pF" % fea["seen"][w.name],
                          beside(fea["seen"][w.name], app["seen"][w.name]),
                          accent=colors[w.name]))
    if fea["core"]:
        tiles.append(_kpi("Layers to the core", "%.1f pF" % fea["core"]["total_pF"],
                          "core left floating" if fea["core"]["treated_as"] == "floating"
                          else "core taken as grounded"))
    return {"tiles": tiles, "badge": None}


def summarize_coupling(res, plan, colors):
    names = res["names"]
    tiles = [_kpi("%s inductance" % names[0], eng(res["L_p_H"], "H", 4),
                  "A_L %s nH/turn² at the design gap" % format(res["A_L_nH"], ",.0f"),
                  accent=colors.get(names[0]))]
    pairs = res.get("leakage_pairs_H") or {}
    for (a, b), leak in list(pairs.items())[:2]:
        i, j = names.index(a), names.index(b)
        tiles.append(_kpi("Coupling  %s–%s" % (a, b), "k = %.5f" % res["k_matrix"][i][j],
                          "leakage %s referred to %s" % (eng(leak, "H"), a)))
    if res.get("catalog_A_L0_nH") is not None:
        tiles.append(_kpi("Catalog A_L, ungapped",
                          "%s nH/turn²" % format(res["catalog_A_L0_nH"], ",.0f"),
                          "vendor value for the core set"))
    return {"tiles": tiles, "badge": None}


def summarize_via(res):
    clear = res["worst_clear_mm"]
    edge_ok, fit_ok = res["pcb_edge_ok"], res["core_fit_ok"]
    name, turn = res["pcb_edge_at"]
    tiles = [
        _kpi("Foreign pad to winding", "none" if clear is None else "%.3f mm" % clear,
             "nearest via land of another winding"),
        _kpi("Copper to cut-out", "%.3f mm" % res["pcb_edge_clearance_mm"],
             "target %.3f mm  ·  %s turn %d" % (res["pcb_edge_target_mm"], name, turn),
             badge=("MEETS", "ok") if edge_ok else ("BELOW", "bad")),
        _kpi("MMC core to cut-out", "%.4f mm" % res["core_fit_clearance_mm"],
             "target %.4f mm  ·  %s" % (res["core_fit_target_mm"], res["core_fit_at"]),
             badge=("MEETS", "ok") if fit_ok else ("BELOW", "bad")),
        _kpi("Via land to cut-out", "%.3f mm" % res["via_slot_clearance_mm"],
             "%s, site %s" % tuple(res["via_slot_at"][:2])),
    ]
    low = (not edge_ok) + (not fit_ok)
    badge = (("%d CLEARANCE%s BELOW TARGET" % (low, "" if low == 1 else "S"), "bad")
             if low else ("CLEARANCES MEET TARGET", "ok"))
    return {"tiles": tiles, "badge": badge}


# ------------------------------------------------------------------------------
# 3. OPERATING POINT
# ------------------------------------------------------------------------------
def figure_op(fig, res, plan, colors, pal=LIGHT):
    _prep(fig, pal)
    rows = []
    util = res["B_utilization"]
    if util is not None:
        rows.append(("Flux  peak / reference", util,
                     "%.0f / %.0f mT" % (res["B_peak_mT"], res["B_limit_mT"]), res["B_ok"]))
    elif res["flux_basis"] == "unknown":
        rows.append(("Flux  peak / reference", None,
                     "swing only  ·  enter a start flux", None))
    else:
        rows.append(("Flux  peak / reference", None,
                     "no material reference at this temperature", None))
    j_lim = res["J_limit_A_mm2"]
    for name, w in res["windings"].items():
        rows.append(("%s  J peak / limit" % name, w["J_pk_A_mm2"] / j_lim,
                     "%.1f / %g A/mm²" % (w["J_pk_A_mm2"], j_lim), bool(w["J_ok"])))

    _section(fig, 0.035, 0.925, "MARGIN TO LIMIT", pal)
    n = len(rows)
    ax = fig.add_axes([0.215, 0.285, 0.235, 0.55])
    ax.set_xlim(0, 1.5)
    ax.set_ylim(n - 0.45, -0.75)
    ax.set_axis_off()
    blend = ax.get_yaxis_transform()
    half = 0.17
    for i, (label, value, detail, ok) in enumerate(rows):
        ax.add_patch(Rectangle((0, i - half), 1.5, 2 * half, fc=pal["track"], ec="none"))
        _txt(ax, -0.045, i, label, 11, pal["ink"], ha="right", va="center", transform=blend)
        if value is None:
            _txt(ax, 0.75, i, detail, 9.5, pal["muted"], ha="center", va="center",
                 style="italic")
            continue
        tone = pal["bad"] if not ok else (pal["warn"] if value > 0.8 else pal["navy"])
        ax.add_patch(Rectangle((0, i - half), min(value, 1.5), 2 * half, fc=tone, ec="none"))
        if value > 1.5:                       # off-scale marker
            ax.add_patch(Polygon([(1.5, i - half), (1.56, i), (1.5, i + half)],
                                 closed=True, fc=tone, ec="none", clip_on=False))
        _txt(ax, 1.075, i - 0.19, "%.0f %%" % (100 * value), 12.5,
             pal["bad"] if not ok else pal["ink"], "bold", ha="left", va="center",
             transform=blend)
        _txt(ax, 1.075, i + 0.25, detail, 9.5, pal["muted"], ha="left", va="center",
             transform=blend)
    ax.plot([1, 1], [-0.42, n - 0.58], color=pal["ink"], lw=1.4, solid_capstyle="butt")
    _txt(ax, 1, -0.58, "limit", 9, pal["muted"], ha="center", va="center")

    # ---- where the watts go -------------------------------------------------
    parts = [(name + " copper", w["P_cu_W"], colors[name])
             for name, w in res["windings"].items()]
    core = res["core_loss"]["P_W"]
    if core is not None:
        parts.append(("core", core, pal["core"]))
    total = sum(p[1] for p in parts)
    x0, wid = 0.615, 0.355
    _section(fig, x0, 0.925, "WHERE THE %s GO" % eng(total, "W")
             if core is not None else "COPPER LOSS BY WINDING", pal)
    bx = fig.add_axes([x0, 0.56, wid, 0.20])
    bx.set_xlim(0, 1)
    bx.set_ylim(0, 1)
    bx.set_axis_off()
    left = 0.0
    for name, value, color in parts:
        share = value / total if total > 0 else 0
        bx.add_patch(Rectangle((left, 0), share, 1, fc=color, ec=pal["bg"], lw=1.5))
        if share > 0.20:
            _txt(bx, left + share / 2, 0.5, eng(value, "W"), 11.5, "white", "bold",
                 ha="center", va="center")
        left += share
    columns = 1 if len(parts) <= 3 else 2
    for k, (name, value, color) in enumerate(parts):
        share = value / total if total > 0 else 0
        col, row = k % columns, k // columns
        lx = x0 + col * wid / columns
        ly = 0.475 - 0.082 * row
        fig.patches.append(Rectangle((lx, ly - 0.022), 0.011, 0.044, fc=color, ec="none",
                                     transform=fig.transFigure))
        _txt(fig, lx + 0.02, ly, name, 10.5, pal["ink"], va="center")
        _txt(fig, lx + (0.185 if columns == 1 else 0.165), ly, eng(value, "W"), 10.5,
             pal["ink"], "bold", ha="right", va="center")
        if columns == 1:
            _txt(fig, lx + 0.245, ly, "%.0f %%" % (100 * share), 10.5, pal["muted"],
                 ha="right", va="center")

    # ---- provenance and cautions --------------------------------------------
    fit = res["core_loss"].get("fit") or {}
    source = fit.get("source") or res["core_loss"].get("note") or ""
    line = "Core loss: %s, sinusoidal amplitude ΔB/2." % source if core is not None else source
    fig.add_artist(Line2D([0.035, 0.97], [0.235, 0.235], color=pal["rule"], lw=1))
    _txt(fig, 0.035, 0.180, line, 9, pal["muted"], va="center")
    _txt(fig, 0.035, 0.115, "Copper: Dowell per layer at fundamental RMS, equal sharing "
         "between parallel sheets.", 9, pal["muted"], va="center")
    cautions = []
    closs = res["core_loss"]
    if core is not None and (closs.get("out_of_range") or closs.get("B_out_of_range")
                             or closs.get("T_out_of_range")):
        what = [name for key, name in (("out_of_range", "frequency"),
                                       ("B_out_of_range", "flux amplitude"),
                                       ("T_out_of_range", "temperature")) if closs.get(key)]
        cautions.append("core-loss model is extrapolated in " + " and ".join(what))
    primary_at = sum(w.turns * res["windings"][w.name]["I_rms"]
                     for w in plan.windings if w.role == "primary")
    if (plan.kind == "transformer" and primary_at > 0
            and abs(res["net_MMF_At"]) > 0.05 * primary_at):
        cautions.append("entered currents leave %.2g A·turn unbalanced, counted as "
                        "window MMF by the 1D model" % abs(res["net_MMF_At"]))
    for name, w in res["windings"].items():
        if w.get("circulating_risk"):
            cautions.append("%s: paralleled sheets sit at different MMF positions; "
                            "check current sharing in an eddy solve" % name)
    if cautions:
        _txt(fig, 0.035, 0.050, "▲  " + "   ·   ".join(cautions[:2]), 9, pal["warn"],
             va="center")
    _responsive(fig)
    return fig


# ------------------------------------------------------------------------------
# 4. DC RESISTANCE
# ------------------------------------------------------------------------------
FLOW_CMAP = LinearSegmentedColormap.from_list(
    "pm_flow", ["#12213F", "#1F3864", "#6E4A7E", "#C7522A", "#F2A541", "#FFF1B8"])
# The potential map keeps clear of the flow ramp's purple-to-orange: deep
# blue-green at the OUT pad rising through emerald to a pale lime at IN.
POTENTIAL_CMAP = LinearSegmentedColormap.from_list(
    "pm_potential", ["#06283D", "#0B5C73", "#12908E", "#35B779", "#A5DB36", "#F4F1A0"])


def _level_points(phi, mask, xs, ys, levels, radius, band=0.18):
    """Where each equipotential crosses the middle of the ring track."""
    X, Y = np.meshgrid(xs, ys)
    ring = mask & (np.abs(np.hypot(X, Y) - radius) < band)
    out = []
    for level in levels:
        miss = np.where(ring, np.abs(phi - level), np.inf)
        iy, ix = np.unravel_index(np.argmin(miss), miss.shape)
        if np.isfinite(miss[iy, ix]) and miss[iy, ix] < 0.02:
            out.append((level, xs[ix], ys[iy]))
    return out


def figure_dcr(fig, fields, res, d, plan, colors, cu_weight, analytic=None, pal=LIGHT,
               view="current"):
    """One turn's field solution on the copper, and where each winding's
    resistance comes from. `fields` is turn_dcr_fdm(return_fields=True).

    view="current"   sheet-current magnitude with flow lines.
    view="potential" the potential at 1 A with an equipotential line every
                     5 % of the turn's drop. Lines crowd where the resistance
                     concentrates, so the two views read as one field map.
    """
    if view not in ("current", "potential"):
        raise ValueError("view must be 'current' or 'potential'")
    _prep(fig, pal)
    t_cu = CU_WEIGHTS_UM[cu_weight] / 1000.0
    K = fields["K"] / fields["V_total_current"]            # A/mm per ampere
    peak = float(np.nanmax(K))
    xmin, xmax, ymin, ymax = fields["extent"]
    ny, nx = K.shape
    xs, ys = np.linspace(xmin, xmax, nx), np.linspace(ymin, ymax, ny)
    mask = fields["mask"]
    phi = np.where(mask, fields["phi"], np.nan)
    gy, gx = np.gradient(phi, ys, xs)
    step = max(1, int(round(0.15 / max((xmax - xmin) / max(nx - 1, 1), 1e-9))))
    sx, sy = xs[::step], ys[::step]
    jx = -np.nan_to_num(gx)[::step, ::step]
    jy = -np.nan_to_num(gy)[::step, ::step]

    radius = d.r_out_win
    ax = fig.add_axes([0.015, 0.03, 0.50, 0.94])
    outline = build_outline(d)
    clip = Polygon(outline, closed=True, transform=ax.transData)
    cx, cy = d.half_slit + d.r_cap, d.y_tab_top - d.r_cap
    line = dict(arrowstyle="-", color=pal["ink"], lw=1.0, shrinkB=2)
    drop_uV = res["R_turn"] * 1e6                           # potential of IN at 1 A
    tabs_share = None
    if view == "current":
        image = ax.imshow(K, origin="lower", extent=fields["extent"], cmap=FLOW_CMAP,
                          norm=PowerNorm(0.55, vmin=0, vmax=peak), interpolation="bilinear")
        image.set_clip_path(clip)
        before = len(ax.patches)
        stream = ax.streamplot(sx, sy, jx, jy, density=1.5, color=(1, 1, 1, 0.62),
                               linewidth=0.85, arrowsize=0.9)
        stream.lines.set_clip_path(clip)
        for arrow in ax.patches[before:]:
            arrow.set_clip_path(clip)
    else:
        volts = phi * drop_uV
        image = ax.imshow(volts, origin="lower", extent=fields["extent"],
                          cmap=POTENTIAL_CMAP, vmin=0, vmax=drop_uV, interpolation="bilinear")
        image.set_clip_path(clip)
        before = len(ax.patches)
        stream = ax.streamplot(sx, sy, jx, jy, density=1.1, color=(0.02, 0.12, 0.20, 0.30),
                               linewidth=0.6, arrowsize=0.6)
        stream.lines.set_clip_path(clip)
        for arrow in ax.patches[before:]:
            arrow.set_clip_path(clip)
        fine = np.linspace(0.05, 0.95, 19)
        major = (0.25, 0.50, 0.75)
        for levels, width, alpha in (([v for v in fine if min(abs(v - m) for m in major) > 1e-6],
                                      0.75, 0.80), (major, 1.7, 1.0)):
            lines = ax.contour(xs, ys, np.nan_to_num(phi, nan=-1.0), levels=list(levels),
                               colors="white", linewidths=width, alpha=alpha)
            lines.set_clip_path(clip)
        halo = [patheffects.withStroke(linewidth=2.6, foreground="#06283D")]
        for level, px, py in _level_points(phi, mask, xs, ys, major,
                                           (d.r_in_win + d.r_out_win) / 2):
            _note(ax, ax.text(px, py, "%d %%" % round(100 * level), fontsize=9.5,
                              color="white", fontweight="bold", ha="center", va="center",
                              zorder=6, path_effects=halo), 9.5)
        # share of the drop taken between each pad and the ring: mean potential
        # across the root of each tab, where it joins the outer radius
        X, Y = np.meshgrid(xs, ys)
        root = (mask & (np.abs(np.hypot(X, Y) - d.r_out_win) < 0.12) & (Y > 0)
                & (np.abs(X) > d.half_slit) & (np.abs(X) < d.x_tab))
        if (root & (X > 0)).any() and (root & (X < 0)).any():
            tabs_share = float(1 - np.nanmean(phi[root & (X > 0)])
                               + np.nanmean(phi[root & (X < 0)]))
    ax.plot(np.append(outline[:, 0], outline[0, 0]), np.append(outline[:, 1], outline[0, 1]),
            color=pal["ink"], lw=1.3, zorder=4)
    for x, label in ((cx, "IN"), (-cx, "OUT")):
        ax.add_patch(matplotlib.patches.Circle((x, cy), 0.85 * d.r_cap, fc="#12213F",
                                               ec="none", zorder=5))
        _txt(ax, x, cy, label, 10, "white", "bold", ha="center", va="center", zorder=6)
    if view == "current":
        iy, ix = np.unravel_index(np.nanargmax(K), K.shape)
        _note(ax, ax.annotate("crowding at the via entry\n%.2f A/mm per amp" % peak,
                              xy=(xs[ix], ys[iy]), xytext=(0.80 * radius, d.y_tab_top - 0.2),
                              fontsize=10, color=pal["ink"], ha="left", va="center", zorder=7,
                              arrowprops=line), 10)
        _note(ax, ax.annotate("inner-radius\ncrowding", xy=(0, -d.r_in_win - 0.3),
                              xytext=(0, -0.1 * d.r_in_win), fontsize=10, color=pal["ink"],
                              ha="center", va="center", zorder=7, arrowprops=line), 10)
    else:
        _note(ax, ax.annotate("lines crowd at the via entry:\nsteepest drop",
                              xy=(d.x_tab - 0.25 * d.r_cap, d.r_out_win + 0.15),
                              xytext=(0.80 * radius, d.y_tab_top - 0.2),
                              fontsize=10, color=pal["ink"], ha="left", va="center", zorder=7,
                              arrowprops=line), 10)
        _note(ax, ax.annotate("even spacing:\nuniform drop\nper degree",
                              xy=(0, -d.r_in_win - 0.3), xytext=(0, 0.02 * d.r_in_win),
                              fontsize=10, color=pal["ink"], ha="center", va="center",
                              zorder=7, arrowprops=line), 10)
    ax.set_aspect("equal")
    ax.set_xlim(-1.10 * radius, 1.10 * radius + 0.32 * radius)
    ax.set_ylim(-1.08 * radius, d.y_tab_top + 0.9)
    ax.set_axis_off()
    cax = fig.add_axes([0.525, 0.22, 0.011, 0.50])
    bar = fig.colorbar(image, cax=cax)
    if view == "current":
        ticks = [t for t in (0, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0) if t < 0.90 * peak]
        bar.set_ticks(ticks + [peak])
        bar.set_ticklabels(["%.2f" % t for t in ticks + [peak]])
        caption = "sheet current  |K|  (A/mm at 1 A)"
    else:
        ticks = [drop_uV * k / 4 for k in range(5)]
        bar.set_ticks(ticks)
        bar.set_ticklabels(["%.0f" % t for t in ticks])
        caption = "potential  (µV at 1 A, OUT pad = 0)"
    bar.outline.set_visible(False)
    _note(fig, cax.set_ylabel(caption, fontsize=9.5, color=pal["muted"]), 9.5)
    _ticks(cax, 9, pal)

    # ---- per-winding split ---------------------------------------------------
    _section(fig, 0.645, 0.925, "WHERE EACH WINDING'S RESISTANCE COMES FROM", pal)
    names = [w.name for w in plan.windings]
    bx = fig.add_axes([0.70, 0.47, 0.265, 0.35])
    top = max(res["windings"][n]["R_total"] for n in names) * 1e3
    for i, name in enumerate(names):
        r = res["windings"][name]
        turns, links = r["R_turns"] * 1e3, r["R_link_vias"] * 1e3
        bx.barh(i, turns, height=0.52, color=colors[name])
        bx.barh(i, links, left=turns, height=0.52, color=_mix(colors[name], pal["bg"], 0.55),
                hatch="////", edgecolor=colors[name], lw=0)
        _txt(bx, turns + links + 0.02 * top, i, "%.3f mΩ" % (turns + links), 10.5,
             pal["ink"], "bold", va="center")
    bx.set_yticks(range(len(names)))
    bx.set_yticklabels(names)
    bx.set_ylim(max(len(names), 2) - 0.4, -0.6)
    bx.set_xlim(0, top * 1.42)
    bx.spines["left"].set_visible(False)
    bx.tick_params(axis="y", length=0)
    _note(fig, bx.set_xlabel("mΩ at %g °C" % res["temp_C"], fontsize=9.5,
                             color=pal["muted"]), 9.5)
    _ticks(bx, 10, pal)
    for label in bx.get_yticklabels():
        label.set_color(pal["ink"])
        label.set_fontweight("bold")
    _txt(fig, 0.645, 0.285, "solid = turn copper       hatched = link vias", 9.5,
         pal["muted"], va="center")
    if view == "current":
        lines = ["Peak sheet current %.2f A/mm per amp at the via entry" % peak,
                 "= %.1f A/mm² per amp in %s copper" % (peak / t_cu, cu_weight)]
    else:
        lines = ["One turn drops %.0f µV at 1 A; each white line is 5 %% of it" % drop_uV]
        if tabs_share is not None:
            lines.append("The two tabs and via entries take %.0f %% of the drop"
                         % (100 * tabs_share))
    if analytic:
        lines.append("Closed forms read: classic ring %+.0f %%, refined %+.0f %%"
                     % (100 * (analytic["classic"] / res["R_turn"] - 1),
                        100 * (analytic["refined"] / res["R_turn"] - 1)))
    fig.add_artist(Line2D([0.645, 0.97], [0.225, 0.225], color=pal["rule"], lw=1))
    for k, text in enumerate(lines):
        _txt(fig, 0.645, 0.170 - 0.062 * k, text, 9, pal["muted"], va="center")
    _responsive(fig)
    return fig


# ------------------------------------------------------------------------------
# 5. AC RESISTANCE
# ------------------------------------------------------------------------------
def _strip(fig, rect, n, row_labels, pal):
    ax = fig.add_axes(rect)
    ax.set_xlim(0, n)
    ax.set_ylim(0, len(row_labels))
    ax.set_axis_off()
    for r, label in enumerate(row_labels):
        _txt(fig, rect[0] - 0.008, rect[1] + rect[3] * (len(row_labels) - 0.5 - r)
             / len(row_labels), label, 9.5, pal["muted"], "bold", ha="right", va="center")
    return ax


def figure_acr(fig, res, sweep, plan, stack, colors, pal=LIGHT):
    """`sweep` = (frequencies in Hz, {winding: R_ac/R_dc array}) from the engine."""
    _prep(fig, pal)
    profile = res["profile"]
    n = len(profile)
    turns = stack.turns_map(plan)
    xs, steps = [0], [0.0]
    ax = fig.add_axes([0.085, 0.43, 0.50, 0.41])
    for i, layer in enumerate(profile):
        if layer["winding"] != BLANK_LAYER:
            ax.bar(i + 0.5, layer["I"], bottom=layer["F0"], width=0.86,
                   color=colors[layer["winding"]], alpha=0.85, zorder=2)
        xs.append(i + 1)
        steps.append(layer["Fh"])
    ax.plot(xs, steps, color=pal["ink"], lw=1.7, zorder=3, marker="o", ms=4.2,
            mfc=pal["bg"], mec=pal["ink"])
    ax.axhline(0, color=pal["ink"], lw=0.8)
    peak = max(max(abs(v) for v in steps), 1e-9)
    ax.set_xlim(0, n)
    ax.set_ylim(-1.15 * peak if min(steps) < -1e-9 else -0.08 * peak,
                1.15 * peak if max(steps) > 1e-9 else 0.08 * peak)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.grid(True, axis="y", lw=0.5, color=pal["rule"])
    _note(fig, ax.set_ylabel("MMF  (× primary current)", fontsize=10, color=pal["ink"]), 10)
    _ticks(ax, 9.5, pal)
    _section(fig, 0.035, 0.925, "MMF THROUGH THE STACK", pal)
    _txt(fig, 0.215, 0.925, "peak %.2f A·turn per ampere of primary current" % peak, 9.5,
         pal["muted"], va="center")

    strip = _strip(fig, [0.085, 0.05, 0.50, 0.33], n, ("layer", "winding", "m", "F_R"), pal)
    small = n > 9
    for i, layer in enumerate(profile):
        blank = layer["winding"] == BLANK_LAYER
        strip.add_patch(Rectangle((i + 0.07, 2.10), 0.86, 0.80, ec="none",
                                  fc=pal["track"] if blank else colors[layer["winding"]]))
        _txt(strip, i + 0.5, 3.5, "L%d" % (i + 1), 10.5, pal["ink"], "bold",
             ha="center", va="center")
        _txt(strip, i + 0.5, 2.5, "blank" if blank else "%s·T%d" % (layer["winding"], turns[i]),
             8 if small else 9, pal["muted"] if blank else "white", "bold",
             ha="center", va="center")
        m, fr = layer.get("m"), layer.get("Fr")
        _txt(strip, i + 0.5, 1.5, "–" if blank or m is None or not math.isfinite(m)
             else "%.2f" % m, 9.5 if small else 10, pal["muted"], ha="center", va="center")
        _txt(strip, i + 0.5, 0.5, "–" if blank or fr is None else "%.3f" % fr,
             9.5 if small else 10.5, pal["ink"], "bold", ha="center", va="center")

    _section(fig, 0.665, 0.925, "AC FACTOR AGAINST FREQUENCY", pal)
    ax2 = fig.add_axes([0.70, 0.17, 0.25, 0.64])
    freqs, curves = sweep
    f0 = res["f_hz"]
    top = 1.0
    for w in plan.windings:
        curve = np.asarray(curves[w.name], float)
        top = max(top, float(np.nanmax(curve)))
        ax2.semilogx(np.asarray(freqs) / 1e3, curve, color=colors[w.name], lw=2.2)
        _txt(ax2, 1.02, curve[-1], w.name, 10.5, colors[w.name], "bold", ha="left",
             va="center", transform=ax2.get_yaxis_transform())
        here = res["windings"][w.name]["Fr_eff"]
        if here is not None:
            ax2.plot([f0 / 1e3], [here], "o", ms=7, color=colors[w.name], mec=pal["bg"],
                     mew=1.4, zorder=5)
    ax2.axvline(f0 / 1e3, color=pal["muted"], lw=1, ls=(0, (4, 3)))
    _txt(ax2, f0 / 1e3 * 0.82, 1 + 0.42 * (top - 1), "%g kHz" % (f0 / 1e3), 9.5, pal["ink"],
         ha="right", va="center")
    ax2.set_ylim(1 - 0.04 * (top - 1), top + 0.06 * (top - 1))
    ax2.grid(True, which="major", lw=0.5, color=pal["rule"])
    _note(fig, ax2.set_xlabel("frequency (kHz)", fontsize=10, color=pal["ink"]), 10)
    _ticks(ax2, 9.5, pal)
    _responsive(fig)
    return fig


# ------------------------------------------------------------------------------
# 6. CAPACITANCES
# ------------------------------------------------------------------------------
def figure_cap(fig, res, plan, stack, colors, pal=LIGHT):
    _prep(fig, pal)
    faces = res["interfaces"]
    role = {w.name: w.role for w in plan.windings}

    def kind_of(a, b):
        if a == b:
            return "same", pal["muted"], pal["core"]
        if role.get(a) != role.get(b):
            return "P–S", pal["navy"], pal["navy"]
        return ("P–P" if role.get(a) == "primary" else "S–S"), pal["ink"], _mix(
            pal["navy"], pal["bg"], 0.45)

    _section(fig, 0.035, 0.925, "PLATE CAPACITANCE OF EACH ADJACENT COPPER PAIR", pal)
    _txt(fig, 0.375, 0.925, "dark = across the primary–secondary barrier", 9.5, pal["muted"],
         va="center")
    if faces:
        n = len(faces)
        ax = fig.add_axes([0.085, 0.43, 0.50, 0.41])
        top = max(f["C_pF"] for f in faces)
        for i, face in enumerate(faces):
            a, b = face["pair"]
            ax.bar(i + 0.5, face["C_pF"], width=0.80, zorder=2, color=kind_of(a, b)[2])
            _txt(ax, i + 0.5, face["C_pF"] + 0.025 * top, "%.1f" % face["C_pF"], 9.5,
                 pal["ink"], "bold", ha="center", va="bottom")
        ax.set_xlim(0, n)
        ax.set_ylim(0, top * 1.16)
        ax.set_xticks([])
        ax.grid(True, axis="y", lw=0.5, color=pal["rule"])
        _note(fig, ax.set_ylabel("pF", fontsize=10, color=pal["ink"]), 10)
        _ticks(ax, 9.5, pal)
        strip = _strip(fig, [0.085, 0.05, 0.50, 0.33], n,
                       ("layers", "windings", "gap (mm)", "type"), pal)
        small = n > 8
        for i, face in enumerate(faces):
            a, b = face["pair"]
            la, lb = face["layers"]
            _txt(strip, i + 0.5, 3.5, "L%d–L%d" % (la, lb), 9 if small else 10, pal["ink"],
                 "bold", ha="center", va="center")
            for k, name in enumerate((a, b)):
                strip.add_patch(Rectangle((i + 0.07 + 0.43 * k, 2.10), 0.43, 0.80,
                                          fc=colors.get(name, pal["track"]), ec="none"))
                _txt(strip, i + 0.285 + 0.43 * k, 2.5, name, 8 if small else 9, "white",
                     "bold", ha="center", va="center")
            _txt(strip, i + 0.5, 1.5, "%.3f" % face["s_mm"], 9 if small else 10,
                 pal["muted"], ha="center", va="center")
            label, tone, _ = kind_of(a, b)
            _txt(strip, i + 0.5, 0.5, label, 8.5 if small else 9.5, tone, "bold",
                 ha="center", va="center")
    else:
        _txt(fig, 0.31, 0.5, "A single copper layer has no facing pair.", 11, pal["muted"],
             ha="center", va="center")

    _section(fig, 0.665, 0.925, "TOTALS", pal)
    rows = [("%s–%s plates" % pair, value, pal["navy"])
            for pair, value in (res.get("C_pairs_pF") or {}).items()]
    rows += [("%s self" % name, entry["C_self_pF"], colors[name])
             for name, entry in res["self"].items()]
    bx = fig.add_axes([0.765, 0.13, 0.20, 0.70])
    top = max([value for _, value, _ in rows] + [1e-9])
    for i, (label, value, color) in enumerate(rows):
        bx.barh(i, value, height=0.52, color=color)
        _txt(bx, value + 0.03 * top, i, "%.1f pF" % value, 10, pal["ink"], "bold", va="center")
    bx.set_yticks(range(len(rows)))
    bx.set_yticklabels([r[0] for r in rows])
    bx.set_ylim(max(len(rows), 4) - 0.4, -0.6)
    bx.set_xlim(0, top * 1.5)
    bx.spines["left"].set_visible(False)
    bx.tick_params(axis="y", length=0)
    _note(fig, bx.set_xlabel("pF", fontsize=9.5, color=pal["muted"]), 9.5)
    _ticks(bx, 10, pal)
    for label in bx.get_yticklabels():
        label.set_color(pal["ink"])
    _responsive(fig)
    return fig


def figure_q3d_layers(fig, res, colors, pal=LIGHT):
    """A Q3D layer matrix beside the toolkit estimate: every adjacent copper
    pair on the left, the capacitors between the winding terminals on the
    right (dark = Q3D, light = toolkit in both)."""
    _prep(fig, pal)
    fea, app = res["fea"], res["app"]
    faces = list(zip(fea["interfaces"], app["interfaces"]))
    dark, pale = pal["navy"], _mix(pal["navy"], pal["bg"], 0.62)

    _section(fig, 0.035, 0.925, "CAPACITANCE OF EACH ADJACENT COPPER PAIR", pal)
    _txt(fig, 0.375, 0.925, "dark = Q3D     light = toolkit estimate", 9.5, pal["muted"],
         va="center")
    if faces:
        n = len(faces)
        small = n > 8
        ax = fig.add_axes([0.085, 0.43, 0.50, 0.41])
        top = max(max(f["C_pF"], a["C_pF"]) for f, a in faces)
        for i, (f, a) in enumerate(faces):
            ax.bar(i + 0.31, f["C_pF"], width=0.36, zorder=2, color=dark)
            ax.bar(i + 0.69, a["C_pF"], width=0.36, zorder=2, color=pale)
            if a["C_pF"]:
                _txt(ax, i + 0.5, max(f["C_pF"], a["C_pF"]) + 0.025 * top,
                     _difference(f["C_pF"], a["C_pF"], ""), 8.5 if small else 9.5,
                     pal["ink"], "bold", ha="center", va="bottom")
        ax.set_xlim(0, n)
        ax.set_ylim(0, top * 1.16)
        ax.set_xticks([])
        ax.grid(True, axis="y", lw=0.5, color=pal["rule"])
        _note(fig, ax.set_ylabel("pF", fontsize=10, color=pal["ink"]), 10)
        _ticks(ax, 9.5, pal)
        strip = _strip(fig, [0.085, 0.05, 0.50, 0.33], n,
                       ("layers", "windings", "Q3D (pF)", "toolkit (pF)"), pal)
        for i, (f, a) in enumerate(faces):
            _txt(strip, i + 0.5, 3.5, "L%d–L%d" % f["layers"], 9 if small else 10, pal["ink"],
                 "bold", ha="center", va="center")
            for k, name in enumerate(f["pair"]):
                strip.add_patch(Rectangle((i + 0.07 + 0.43 * k, 2.10), 0.43, 0.80,
                                          fc=colors.get(name, pal["track"]), ec="none"))
                _txt(strip, i + 0.285 + 0.43 * k, 2.5, name, 8 if small else 9, "white",
                     "bold", ha="center", va="center")
            _txt(strip, i + 0.5, 1.5, "%.1f" % f["C_pF"], 9 if small else 10, pal["ink"],
                 "bold", ha="center", va="center")
            _txt(strip, i + 0.5, 0.5, "%.1f" % a["C_pF"], 9 if small else 10, pal["muted"],
                 ha="center", va="center")
    else:
        _txt(fig, 0.31, 0.5, "A single copper layer has no facing pair.", 11, pal["muted"],
             ha="center", va="center")

    # the terminal capacitors: the network the LTspice export draws
    caps = list(zip(fea["capacitors"], app["capacitors"]))
    shown = sorted(range(len(caps)), key=lambda k: -abs(caps[k][0]["pF"]))[:8]
    rows = [caps[k] for k in sorted(shown)]
    _section(fig, 0.665, 0.925, "CAPACITORS BETWEEN THE WINDING TERMINALS", pal,
             "voltage rising around each turn" + (
                 "" if len(rows) == len(caps) else
                 "  ·  the %d largest of %d" % (len(rows), len(caps))))
    bx = fig.add_axes([0.775, 0.10, 0.195, 0.70])
    values = [v for f, a in rows for v in (f["pF"], a["pF"])] + [0.0]
    low, high = min(values), max(values)
    span = max(high - low, 1e-9)
    for i, (f, a) in enumerate(rows):
        for value, offset, color, size, weight, ink in (
                (f["pF"], -0.19, dark, 9.5, "bold", pal["ink"]),
                (a["pF"], 0.19, pale, 9, "normal", pal["muted"])):
            bx.barh(i + offset, value, height=0.34, color=color, zorder=2)
            away = 0.025 * span * (1 if value >= 0 else -1)
            _txt(bx, value + away, i + offset, "%.1f" % value, size, ink, weight,
                 va="center", ha="left" if value >= 0 else "right")
    bx.axvline(0.0, lw=0.8, color=pal["muted"], zorder=3)
    bx.set_yticks(range(len(rows)))
    bx.set_yticklabels([f["name"] for f, _ in rows])
    bx.set_ylim(max(len(rows), 4) - 0.4, -0.6)
    bx.set_xlim(low - (0.30 * span if low < 0 else 0.0), high + 0.30 * span)
    bx.spines["left"].set_visible(False)
    bx.tick_params(axis="y", length=0)
    _note(fig, bx.set_xlabel("pF", fontsize=9.5, color=pal["muted"]), 9.5)
    _ticks(bx, 9.5, pal)
    for label in bx.get_yticklabels():
        label.set_color(pal["ink"])
    _responsive(fig)
    return fig


# ------------------------------------------------------------------------------
# 7. INDUCTANCE AND COUPLING
# ------------------------------------------------------------------------------
def _matrix(fig, rect, names, values, fmt, colors, pal, caption):
    n = len(names)
    ax = fig.add_axes(rect)
    ax.set_xlim(-0.9, n)
    ax.set_ylim(n, -0.9)
    ax.set_axis_off()
    top = max(abs(v) for row in values for v in row) or 1.0
    for i, name in enumerate(names):
        for where in ((i + 0.5, -0.45), (-0.45, i + 0.5)):
            _txt(ax, *where, name, 10.5, colors.get(name, pal["ink"]), "bold",
                 ha="center", va="center")
        for j in range(n):
            share = abs(values[i][j]) / top
            ax.add_patch(Rectangle((j + 0.04, i + 0.04), 0.92, 0.92, ec="none",
                                   fc=_mix(pal["panel"], pal["navy"], 0.82 * share)))
            _txt(ax, j + 0.5, i + 0.5, fmt % values[i][j], 10.5 if n <= 3 else 9,
                 "white" if share > 0.5 else pal["ink"], "bold" if i == j else "normal",
                 ha="center", va="center")
    _txt(fig, rect[0] + rect[2] / 2, rect[1] - 0.055, caption, 9.5, pal["muted"],
         ha="center", va="center")


def figure_coupling(fig, res, gap_curve, k_curve, gap_mm, colors, pal=LIGHT):
    """gap_curve / k_curve = (gap in mm, value) arrays from the engine sweep."""
    _prep(fig, pal)
    names = res["names"]
    L = np.asarray(res["L_H"], float) * 1e6
    many = len(names) > 1
    _section(fig, 0.035, 0.925, "TERMINAL MATRICES", pal)
    if many:
        _matrix(fig, [0.035, 0.16, 0.235, 0.66], names, L,
                "%.3f" if L.max() < 100 else "%.1f", colors, pal, "inductance (µH)")
        _matrix(fig, [0.295, 0.16, 0.235, 0.66], names, np.asarray(res["k_matrix"], float),
                "%.5f", colors, pal, "coupling coefficient k")
    else:
        _txt(fig, 0.27, 0.56, eng(res["L_p_H"], "H", 4), 26, pal["navy"], "bold",
             ha="center", va="center")
        _txt(fig, 0.27, 0.40, "%s terminal inductance  ·  single winding" % names[0], 10.5,
             pal["muted"], ha="center", va="center")

    _section(fig, 0.60, 0.925, "SENSITIVITY TO THE CENTRE-POST GAP", pal)
    ax = fig.add_axes([0.655, 0.17, 0.265, 0.64])
    if gap_curve is not None and len(gap_curve[0]) > 1:
        g, y = np.asarray(gap_curve[0], float), np.asarray(gap_curve[1], float)
        ax.plot(g, y, color=pal["navy"], lw=2.2)
        if y.min() > 0 and y.max() / y.min() > 12:
            ax.set_yscale("log")
        here = float(np.interp(gap_mm, g, y))
        ax.axvline(gap_mm, color=pal["muted"], lw=1, ls=(0, (4, 3)))
        ax.plot([gap_mm], [here], "o", ms=7.5, color=pal["navy"], mec=pal["bg"], mew=1.4,
                zorder=5)
        right = gap_mm < g[0] + 0.6 * (g[-1] - g[0])
        high = here > (math.sqrt(y.max() * y.min()) if ax.get_yscale() == "log"
                       else (y.max() + y.min()) / 2)
        _note(ax, ax.annotate("design gap %.3g mm\n%.3f µH" % (gap_mm, here),
                              xy=(gap_mm, here),
                              xytext=(14 if right else -14, -12 if high else 12),
                              textcoords="offset points", fontsize=10, color=pal["ink"],
                              ha="left" if right else "right",
                              va="top" if high else "bottom", zorder=6,
                              path_effects=[patheffects.withStroke(
                                  linewidth=3.5, foreground=pal["bg"])]), 10)
        ax.grid(True, which="major", lw=0.5, color=pal["rule"])
        _note(fig, ax.set_xlabel("centre-post gap (mm)", fontsize=10, color=pal["ink"]), 10)
        _note(fig, ax.set_ylabel("%s inductance (µH)" % names[0], fontsize=10,
                                 color=pal["ink"]), 10)
        _ticks(ax, 9.5, pal)
        if k_curve is not None and len(k_curve[0]) > 1:
            twin = ax.twinx()
            twin.plot(k_curve[0], k_curve[1], color=pal["core"], lw=1.4, ls=(0, (5, 2)))
            twin.spines["right"].set_visible(True)
            twin.spines["right"].set_color(pal["rule"])
            _note(fig, twin.set_ylabel("coupling k  (dashed)", fontsize=9.5,
                                       color=pal["muted"]), 9.5)
            twin.ticklabel_format(useOffset=False, axis="y")
            _ticks(twin, 9, pal)
    else:
        ax.set_axis_off()
    _responsive(fig)
    return fig


# ------------------------------------------------------------------------------
# 8. EXPLODED ASSEMBLY (review page)
# ------------------------------------------------------------------------------
class _Callouts(Artist):
    """Leader lines from each layer's rim to the label column. The rim point
    is re-projected on every draw, so the leaders follow a mouse rotation."""

    def __init__(self, ax, anchors, targets, color):
        super().__init__()
        self._ax, self._anchors, self._targets, self._color = ax, anchors, targets, color
        self.set_zorder(5)

    def draw(self, renderer):
        from mpl_toolkits.mplot3d import proj3d
        ax, fig = self._ax, self.get_figure()
        az = np.radians(ax.azim)
        rx, ry = -np.sin(az), np.cos(az)                     # screen-right in plan
        to_fig = fig.transFigure.inverted()
        for (radius, z), (tx, ty) in zip(self._anchors, self._targets):
            px, py, _ = proj3d.proj_transform(radius * rx, radius * ry, z, ax.get_proj())
            fx, fy = to_fig.transform(ax.transData.transform((px, py)))
            line = Line2D([fx, tx - 0.012, tx - 0.004], [fy, ty, ty], color=self._color,
                          lw=0.7, alpha=0.85, transform=fig.transFigure)
            line.set_figure(fig)
            line.draw(renderer)


# Camera azimuth and elevation of the exploded view. The primary side (the
# 270 deg half of the via ring) faces the viewer and the secondary side sits
# behind it; v7.5 looked from the opposite side (azimuth 122).
ASSEMBLY_VIEW = (-58.0, 25.0)


def _rot(points, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return points @ np.array([[c, s], [-s, c]])


def figure_assembly(fig, d, plan, stack, core, colors, pal=LIGHT, title=None,
                    subtitle=None, view=ASSEMBLY_VIEW):
    """Exploded view: the true placements and via chains from assemble_stack3d,
    lit copper, the lower core half solid and the upper half ghosted.

    Geometry is bucketed per z-slab with side walls (pure quads) and caps kept
    in separate collections. Mixing N-gon caps with quads makes mplot3d pad
    every face to the longest one; matplotlib 3.11 then autoscales on the
    uninitialised padding and raises "Axis limits cannot be NaN or Inf".
    Collections are therefore added with autolim=False and explicit limits.
    """
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    _prep(fig, pal)
    fig.set_facecolor(pal["stage"])
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    n_layers = len(stack.layer_windings)
    true_h = stack.total_thickness_mm()
    exag = float(min(14.0, max(4.0, round(11.0 / max(true_h, 1e-6)))))
    gap = 3.4
    t_cu = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0 * exag
    pitch = meta["layer_pitch"] * exag
    z_top = meta["stack_top_z"] * exag + t_cu
    az0 = np.radians(view[0])
    cam, right = np.array([np.cos(az0), np.sin(az0)]), np.array([-np.sin(az0), np.cos(az0)])
    light = np.array([*(0.50 * cam - 0.45 * right), 0.72])
    light /= np.linalg.norm(light)
    slabs = {}

    def shade(rgb, normal, ambient=0.50):
        k = ambient + (1 - ambient) * max(0.0, float(np.dot(normal, light)))
        return tuple(min(1.0, c * k * 1.12) for c in rgb)

    def prism(xy, z0, z1, color, top=True, edge=None, alpha=1.0):
        rgb = to_rgb(color)
        bucket = slabs.setdefault((round(z0, 6), round(z1, 6), alpha),
                                  {"walls": ([], []), "caps": ([], [], [])})
        if top:
            bucket["caps"][0].append([(x, y, z1) for x, y in xy])
            bucket["caps"][1].append(shade(rgb, (0, 0, 1)))
            bucket["caps"][2].append(edge or bucket["caps"][1][-1])
        area2 = float(np.sum(xy[:, 0] * np.roll(xy[:, 1], -1)
                             - np.roll(xy[:, 0], -1) * xy[:, 1]))
        sign = 1.0 if area2 > 0 else -1.0
        for i in range(len(xy)):
            p, q = xy[i], xy[(i + 1) % len(xy)]
            e = q - p
            length = float(np.hypot(*e))
            if length < 1e-9:
                continue
            normal = np.array([e[1] / length * sign, -e[0] / length * sign, 0.0])
            bucket["walls"][0].append([(p[0], p[1], z0), (q[0], q[1], z0),
                                       (q[0], q[1], z1), (p[0], p[1], z1)])
            bucket["walls"][1].append(shade(rgb, normal))

    # copper sheets
    full = build_outline(d)
    outline = full[::max(1, len(full) // 180)]
    for pl in placements:
        base = to_rgb(colors[pl.winding])
        prism(_rot(outline, pl.rot_deg), pl.z_mm * exag, pl.z_mm * exag + t_cu,
              colors[pl.winding], edge=tuple(c * 0.55 for c in base))

    # via chains: one column per landing site, cut at every copper plane so each
    # piece depth-sorts against the sheets it passes
    ring_r, col_r = meta["via_ring_r"], meta["via_cyl_r"] * 0.80
    theta = np.linspace(0, 2 * np.pi, 13)[:-1]
    cuts = sorted({pl.z_mm * exag for pl in placements}
                  | {pl.z_mm * exag + t_cu for pl in placements})
    cuts = [-0.35 * pitch] + cuts + [z_top + 0.35 * pitch]
    for via in vias:
        a = np.radians(via.angle_deg)
        cx, cy = ring_r * np.cos(a), ring_r * np.sin(a)
        ring = np.column_stack([cx + col_r * np.cos(theta), cy + col_r * np.sin(theta)])
        tone = tuple(c * 0.80 for c in to_rgb(colors[via.winding]))
        for za, zb in zip(cuts[:-1], cuts[1:]):
            prism(ring, za, zb, tone, top=(zb == cuts[-1]))

    # core halves at nominal size, pulled apart, drawn from the datasheet
    # outline: window arc, leg-tip flats at half the leg opening, corner radii
    ca, cb = core.a_nom / 2, core.bd_nom / 2
    rp = core.din_nom / 2
    recess, back = core.window_h_nom, core.plate_nom
    leg_frame = core_leg_frame(core, mmc=False)

    def leg(sign):
        return _slot_outline(leg_frame, sign, 26, max_sagitta_mm=0.02)

    r_out = min(core.r_outer, ca, cb)
    if r_out > 0:
        quarter = np.linspace(0, np.pi / 2, 7)
        plate = np.array([(sx * (ca - r_out) + r_out * math.cos(t0 + t),
                           sy * (cb - r_out) + r_out * math.sin(t0 + t))
                          for sx, sy, t0 in ((1, 1, 0.0), (-1, 1, np.pi / 2),
                                             (-1, -1, np.pi), (1, -1, 1.5 * np.pi))
                          for t in quarter])
    else:
        plate = np.array([(-ca, -cb), (ca, -cb), (ca, cb), (-ca, cb)])
    t_pole = np.linspace(0, 2 * np.pi, 41)[:-1]
    pole = np.column_stack([rp * np.cos(t_pole), rp * np.sin(t_pole)])
    z_low = -gap
    prism(plate, z_low - recess - back, z_low - recess, pal["ferrite"])
    for sign in (1, -1):
        prism(leg(sign), z_low - recess, z_low, pal["ferrite"])
    prism(pole, z_low - recess, z_low, pal["ferrite"])
    z_up, ghost = z_top + gap, 0.16
    flat_lid = core.wound_halves == 1                         # E + I assembly
    if flat_lid:
        lid = core.plate_h_nom or back
        prism(plate, z_up, z_up + lid, pal["ferrite"], alpha=ghost)
        z_roof = z_up + lid
    else:
        for sign in (1, -1):
            prism(leg(sign), z_up, z_up + recess, pal["ferrite"], top=False, alpha=ghost)
        prism(pole, z_up, z_up + recess, pal["ferrite"], top=False, alpha=ghost)
        prism(plate, z_up + recess, z_up + recess + back, pal["ferrite"], alpha=ghost)
        z_roof = z_up + recess + back

    ax = fig.add_axes([0.17, -0.19, 0.66, 1.26], projection="3d", facecolor="none")

    def add(collection, zkey):
        collection.set_sort_zpos(zkey)      # camera above: higher = nearer = later
        try:
            ax.add_collection3d(collection, autolim=False)
        except TypeError:                   # matplotlib < 3.9 has no autolim
            ax.add_collection3d(collection)

    faces = 0
    for (z0, z1, alpha), bucket in sorted(slabs.items()):
        wall_faces, wall_colors = bucket["walls"]
        if wall_faces:
            solid = alpha == 1.0
            add(Poly3DCollection(np.array(wall_faces), facecolors=wall_colors,
                                 edgecolors=wall_colors if solid else "none",
                                 linewidths=0.3 if solid else 0, alpha=alpha), (z0 + z1) / 2)
            faces += len(wall_faces)
        cap_faces, cap_colors, cap_edges = bucket["caps"]
        if cap_faces:
            add(Poly3DCollection(cap_faces, facecolors=cap_colors, edgecolors=cap_edges,
                                 linewidths=0.5, alpha=alpha), z1)
            faces += len(cap_faces)
    lim = 1.23 * max(ca, d.y_tab_top * 0.94)
    z_floor = z_low - recess - back - 0.5
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_zlim(z_floor, z_roof + 0.5)
    ax.set_box_aspect((2 * lim, 2 * lim, z_roof + 0.5 - z_floor), zoom=1.0)
    ax.view_init(elev=view[1], azim=view[0])
    ax.set_axis_off()

    halo = [patheffects.withStroke(linewidth=3.0, foreground=pal["halo"])]
    for via in vias:
        if via.kind == "link":
            continue
        a = np.radians(via.angle_deg)
        _note(fig, ax.text(1.18 * ring_r * np.cos(a), 1.18 * ring_r * np.sin(a),
                           cuts[-1] + 1.0, "%s %s" % (via.winding, via.kind.upper()),
                           fontsize=11, fontweight="bold",
                           color=colors[via.winding] if pal["name"] == "light"
                           else _mix(colors[via.winding], "#FFFFFF", 0.40),
                           ha="center", zorder=1e6, path_effects=halo), 11)

    # layer call-outs, top to bottom
    by_layer = {pl.layer: pl for pl in placements}
    x_label, y_hi = 0.80, 0.735
    y_lo = max(0.30, y_hi - 0.049 * max(n_layers - 1, 1))
    anchors, targets = [], []
    _txt(fig, x_label + 0.020, y_hi + 0.058, "TOP → BOTTOM", 9, pal["muted"], "bold",
         va="center")
    for i in range(n_layers):
        y = y_hi - (y_hi - y_lo) * i / max(n_layers - 1, 1)
        pl = by_layer.get(i)
        z = (n_layers - 1 - i) * pitch + t_cu / 2
        anchors.append((d.r_out_win * 0.985, z))
        targets.append((x_label, y))
        fig.patches.append(Rectangle((x_label, y - 0.014), 0.012, 0.028,
                                     transform=fig.transFigure, ec="none",
                                     fc=colors[pl.winding] if pl else pal["rule"]))
        _txt(fig, x_label + 0.020, y, "L%d" % (i + 1), 10.5, pal["ink"], "bold", va="center")
        _txt(fig, x_label + 0.062, y, "%s  turn %d" % (pl.winding, pl.turn) if pl
             else "blank", 10.5, pal["muted"], va="center")
    fig.add_artist(_Callouts(ax, anchors, targets, pal["muted"]))

    if title:
        _txt(fig, 0.03, 0.925, title, 18, pal["title"], "bold", va="center")
    if subtitle:
        _txt(fig, 0.03, 0.868, subtitle, 11, pal["muted"], va="center")
    diel = stack.dielectric_mm
    mil = diel / 0.0254
    diel_text = ("%g mil" % round(mil, 2)) if abs(mil - round(mil)) < 1e-6 else "%.3f mm" % diel
    name = getattr(stack, "diel_name", None)
    budget = d.max_stack_mm
    for i, (label, value) in enumerate((
            ("STACK", "%.2f mm" % true_h),
            ("WINDOW BUDGET", "%.2f mm" % budget),
            ("COPPER", stack.cu_weight),
            ("DIELECTRIC", diel_text + (" " + name.lower() if name else "")))):
        y = 0.70 - i * 0.115
        _txt(fig, 0.03, y, label, 9, pal["muted"], "bold", va="center")
        _txt(fig, 0.03, y - 0.043, value, 15, pal["ink"], "bold", va="center")
    _txt(fig, 0.03, 0.055, "exploded view, drag to rotate  ·  layer spacing × %g  ·  core "
         "halves at true size  ·  one column per via site" % exag, 9, pal["muted"],
         va="center")
    fig._pm_assembly = {"faces": faces, "exag": exag, "axes": ax,
                        "leg_tip_x": float(np.abs(leg(1)[:, 0]).min())}
    _responsive(fig, ref=(10.0, 6.4))
    return fig


# ------------------------------------------------------------------------------
# 9. TOOLKIT-DRAWN FIGURES
# ------------------------------------------------------------------------------
def polish_legacy(fig, pal=LIGHT):
    """Palette pass over a figure drawn by the toolkit (layer map, coil drawing)."""
    fig.set_facecolor(pal["bg"])
    for ax in fig.axes:
        ax.title.set_color(pal["title"])
        ax.xaxis.label.set_color(pal["muted"])
        ax.yaxis.label.set_color(pal["muted"])
        ax.tick_params(colors=pal["muted"])
        for spine in ax.spines.values():
            spine.set_color(pal["rule"])
    return fig


apply_style()
