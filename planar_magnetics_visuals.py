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
  figure_acr()        AC resistance: the drive and the watts in each winding above the
                      MMF through the stack, or the copper resistance matrix
  figure_cap()        capacitances: interface bars and winding-pair totals
  figure_coupling()   inductance / coupling matrices and gap sensitivity
  figure_assembly()   exploded 3D view of the populated stack between the core halves
  polish_legacy()     applies the palette to a figure drawn by the toolkit

VERSION HISTORY
  v7.10.1 _responsive(what=...): a chart set out in fractions of its figure
         (operating point, DC resistance, capacitance, Q3D comparison,
         coupling) kept type at 0.70 of its size in a figure smaller than
         that, and lines ran into each other and off the edge at 510 x 420.
         Below 0.70 the type now takes the largest size, down to SMALL_TYPE,
         at which no line leaves the figure or lies on anything it does not
         lie on at the size the chart was set out for (_collisions()); the
         tick marks and the gaps of an axis follow the type, and so do the
         halo of the design-gap label and its distance from its point (at
         its full width the halo of one line took half of the line above);
         with the smallest type all of these are the same pixels at any
         display scaling, so the same canvas gets the same chart at 100 %
         and at 150 %; and a figure too small even so, or one that would be
         drawn with a line cut at its edge, says "Make the window larger to
         show ..." (_too_small()). Figures of 0.70 and above are drawn as
         before, with two exceptions: the minor tick labels of a log axis
         take the size and colour of the major ones, and the right-hand
         axis of the Q3D comparison has the room below it that the
         capacitance chart has. Operating point: the flux bar reads on the
         section its percentage is for; cautions for currents that do not
         fit and for a harmonic sum that holds too little. The R matrix
         line says it is for signed RMS currents.
  v7.10.0 figure_acr(view="losses" | "matrix"). Winding losses sets the drive
         that produced the numbers above the charts: signed RMS current, DC
         resistance, watts and effective resistance of every winding, and
         the total. R matrix shows the copper resistance matrix with its
         sign convention and its limits, and the terms that add up to the
         loss of the drive. summarize_acr() returns one set of tiles per
         view. _table() draws both grids. Both views are set in inches of
         type: _text_in() measures every line in the font in use,
         _fit_scale() takes the type down before anything overlaps, and
         _follow_size() redraws on resize. A result without a drive draws
         the charts alone, pixel for pixel as v7.9.1.
  v7.6.0 figure_dcr(view="potential"): the potential over one turn with
         equipotential lines, in its own colour ramp. figure_assembly draws
         the core halves from the real outline (leg-tip flats, corner radii)
         and views the stack from the primary side (ASSEMBLY_VIEW).
  v7.5.0 First release (GUI presentation visuals).
================================================================================
"""
import functools
import math

import numpy as np
import matplotlib
from matplotlib import font_manager
from matplotlib import patheffects
from matplotlib.artist import Artist
from matplotlib.backends.backend_agg import RendererAgg
from matplotlib.colors import LinearSegmentedColormap, PowerNorm, to_rgb
from matplotlib.figure import FigureBase
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon, Rectangle
from matplotlib.text import Annotation, Text

from planar_magnetics_toolkit import (AC_MATRIX_CONVENTION, AC_MATRIX_DIAGONAL,
                                        BLANK_LAYER, CU_WEIGHTS_UM,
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
    fig._pm_pal, fig._pm_small, fig._pm_gaps = pal, None, 1.0     # v7.10.1: _responsive()
    fig._pm_marks, fig._pm_axis, fig._pm_follow = None, (1.0, 1.0), []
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
    # v7.10.1: the minor labels of a log axis kept the default size and colour, whatever
    # the window (matplotlib 3.11 prints them on the gap chart of the coupling view)
    ax.tick_params(which="minor", labelsize=size, labelcolor=pal["muted"])
    ax.figure._pm_ticks.append((ax, size))


def _type_scale(fig, ref=(10.9, 3.8), lo=0.70, hi=1.55):
    """The factor on every point size for the figure as it is now."""
    width, height = fig.get_size_inches()
    return min(max(min(width / ref[0], height / ref[1]), lo), hi)


_AGG = {}           # one Agg renderer per resolution, for measuring only


@functools.lru_cache(maxsize=8192)
def _measure(text, points, weight, dpi, family):
    """Width in inches of one line as Agg draws it at `points` on a `dpi` canvas."""
    try:
        renderer = _AGG.get(dpi)
        if renderer is None:
            renderer = _AGG[dpi] = RendererAgg(8, 8, dpi)
        prop = font_manager.FontProperties(family=list(family), size=points, weight=weight)
        return renderer.get_text_width_height_descent(text, prop, False)[0] / dpi
    except Exception:                        # no metrics for this font: a wide guess
        return 0.0085 * points * len(text)


def _text_in(text, size, weight="normal", scale=1.0, dpi=100.0):
    """Width of one line in inches of type: its width as drawn at `scale`
    on a `dpi` canvas, over the scale. Glyphs are set on whole pixels, so
    small type is not a reduced copy of large type: the width is asked for
    at the size in use (matplotlib 3.11 draws 5 pt text up to a fifth wider
    than its outlines). No canvas is needed, so a layout can ask before it
    draws."""
    family = matplotlib.rcParams["font.family"]
    family = tuple([family] if isinstance(family, str) else family)
    return _measure(text, round(size * scale, 2), weight, round(float(dpi), 1), family) / scale


def _ruler(fig, scale):
    """_text_in at the type scale and the resolution of this figure."""
    dpi = fig.dpi

    def measure(text, size, weight="normal"):
        return _text_in(text, size, weight, scale, dpi)
    return measure


FIT = 1.05          # room asked for a line, over its measure: a resize of 2 % passes without a redraw


def _table_wide_in(columns, rows, share, first=0.17, size=10.5, gap=0.14, measure=_text_in):
    """The figure width, in inches of type, at which no two cells of a
    _table() row touch. `share` is the table's part of the figure width."""
    m = len(columns)
    pitch = (1 - first) / (m - 1)                # between the right edges of two columns
    need = 0.0
    for cells, points in [(columns, size - 1)] + [(row, size) for row in rows]:
        widths = [FIT * measure(str(cell), points, "bold") for cell in cells]
        # the first cell starts at 0.02; the second ends 0.014 short of its edge
        need = max(need, (widths[0] + widths[1] + gap) / (first + pitch - 0.034))
        for w in widths[2:]:
            need = max(need, (w + gap) / pitch)
    return need / share


def _fit_scale(fig, need_in, wide_in=None, lo=0.50):
    """Type scale for a layout set in inches of type: the usual one, taken
    down when the figure is shorter than the `need_in` inches, or narrower
    than the `wide_in(scale)` inches, that the content takes. Rows that
    overlap do not read at any size; smaller type does while it has the
    pixels. So the floor is a pixel size, `lo` at 100 dpi: the smallest
    window draws the same at any display scaling."""
    s = _type_scale(fig)
    width, height = fig.get_size_inches()
    floor = lo * min(1.0, 100.0 / fig.dpi)
    if need_in * s > height:
        s = height / need_in
    s = max(s, floor)
    if wide_in is not None:
        # Glyphs sit on whole pixels, so a line does not narrow in step with its scale:
        # walk down until the need at a scale is met at that scale.
        for _ in range(40):
            need = wide_in(s)
            if need * s <= width or s <= floor:
                break
            s = max(min(width / need, 0.97 * s), floor)
    return s


def _no_room(fig, pal, what):
    """A figure too small for the least of a view says so: half a table
    reads as a whole one. Returns the type scale of the one line."""
    line = "Make the window larger to show %s." % what
    width, height = fig.get_size_inches()
    scale = min(_type_scale(fig), 0.80 * width / _text_in(line, 9.5), height / 0.20)
    if scale >= 0.25:
        _txt(fig, 0.5, 0.5, line, 9.5, pal["muted"], ha="center", va="center")
    return scale


def _follow_size(fig, draw, step=0.02):
    """Redraw a figure whose layout is set in inches once its size has moved
    by more than `step`, so a table keeps rows of the height of its type."""
    drawn = list(fig.get_size_inches())

    def resized(_event=None):
        size = fig.get_size_inches()
        if min(size) <= 0:                       # a canvas with no area yet
            return
        if max(abs(size[0] / drawn[0] - 1), abs(size[1] / drawn[1] - 1)) > step:
            drawn[:] = size
            draw()
            fig.canvas.draw_idle()

    previous = getattr(fig, "_pm_layout_cid", None)
    if previous is not None:                 # figure redrawn in place
        fig.canvas.mpl_disconnect(previous)
    fig._pm_layout_cid = fig.canvas.mpl_connect("resize_event", resized)


# The smallest type scale of a chart set out in fractions of its figure, at 100 dpi.
# The smallest analysis window, 510 px wide, gives the chart 0.44 of the width it was
# set out for, and matplotlib 3.11 sets type of that size up to a tenth wider than
# its outlines: the floor leaves that room under 0.44. Its smallest line, 9 pt, is
# then 3.6 pt, 5 px.
SMALL_TYPE = 0.40


def _collisions(fig, slack=1.5):
    """What the figure's own lines run into at the sizes they have now
    (v7.10.1): how many of them leave the figure, and the set of pairs
    (line, what it overlaps). That is another line; an axes that is not the
    line's own, which is its frame with the tick labels and axis labels
    when it has axes, and the extent of what is drawn in it when it has
    none (a table, a strip, a map); or a patch or rule set on the figure
    itself. Measured on Agg without a draw: the axes take their final boxes
    and the axis labels their final places first, as a draw would give them."""
    dpi = round(float(fig.dpi), 1)
    renderer = _AGG.get(dpi)
    if renderer is None:
        renderer = _AGG[dpi] = RendererAgg(8, 8, dpi)
    blocks, place = [], {}                       # (name, box, the frame of the axes it is)
    for k, ax in enumerate(fig.axes):
        if not ax.get_visible():
            continue
        ax.apply_aspect()
        x0, y0, x1, y1 = ax.bbox.extents
        inner = (round(x0), round(y0), round(x1), round(y1))
        place[id(ax)] = place[id(ax.xaxis.label)] = place[id(ax.yaxis.label)] = inner
        if ax.axison:
            for axis in (ax.xaxis, ax.yaxis):
                box = axis.get_tightbbox(renderer)       # also places the axis label
                if box is not None and box.width > 0 and box.height > 0:
                    x0, y0 = min(x0, box.x0), min(y0, box.y0)
                    x1, y1 = max(x1, box.x1), max(y1, box.y1)
        else:
            # no frame: the block is what is drawn, which a table or a strip need not fill
            data = ax.dataLim
            if not (np.isfinite(data.extents).all() and data.width > 0 and data.height > 0):
                continue
            x0, y0, x1, y1 = ax.transData.transform_bbox(data).extents
        blocks.append((("axes", k), (x0, y0, x1, y1), inner))
    marks = list(fig.patches) + list(fig.lines) + [art for art in fig.artists
                                                   if isinstance(art, (Line2D, Patch))]
    for k, art in enumerate(marks):
        if art.get_visible():
            x0, y0, x1, y1 = art.get_window_extent(renderer).extents
            blocks.append((("mark", k), (x0 - 1, y0 - 1, x1 + 1, y1 + 1), None))   # a rule has no height
    lines = []
    for n, (art, _) in enumerate(fig._pm_text):
        if not art.get_visible() or not art.get_text().strip():
            continue
        if isinstance(art, Annotation):          # the label, without its leader
            art.update_positions(renderer)
            box = Text.get_window_extent(art, renderer)
        else:
            box = art.get_window_extent(renderer)
        if box.width > 0 and box.height > 0:
            lines.append((n, box.extents, place.get(id(art.axes), place.get(id(art)))))
    width, height = fig.bbox.width, fig.bbox.height
    outside, pairs = 0, set()

    def meet(a, b):
        return (min(a[2], b[2]) - max(a[0], b[0]) > slack
                and min(a[3], b[3]) - max(a[1], b[1]) > slack)

    for i, (n, box, home) in enumerate(lines):
        if box[0] < -slack or box[1] < -slack or box[2] > width + slack or box[3] > height + slack:
            outside += 1
        for m, other, _ in lines[i + 1:]:
            if meet(box, other):
                pairs.add((n, m))
        for name, other, inner in blocks:
            # a line of an axes lies on that axes, and on a twin of it
            if (inner is None or inner != home) and meet(box, other):
                pairs.add((n, name))
    return outside, pairs


def _too_small(fig, small, what):
    """One line in place of a chart too small for its type, and the chart
    back when the figure has grown (v7.10.1). Hidden, not cleared: nothing
    is computed again when the window grows."""
    held = getattr(fig, "_pm_small", None)
    if not small:
        if held is not None:
            state, note = held
            for art, visible in state:
                art.set_visible(visible)
            try:
                note.remove()
            except (ValueError, NotImplementedError):    # the figure was cleared meanwhile
                pass
            fig._pm_small = None
        return
    line = "Make the window larger to show %s." % what
    width, height = fig.get_size_inches()
    scale = min(_type_scale(fig), 0.80 * width / _text_in(line, 9.5), height / 0.20)
    if held is None:
        arts = [art for art in fig.get_children() if art is not fig.patch]
        state = [(art, art.get_visible()) for art in arts]
        for art in arts:
            art.set_visible(False)
        note = fig.text(0.5, 0.5, line, color=getattr(fig, "_pm_pal", LIGHT)["muted"],
                        ha="center", va="center")
        held = fig._pm_small = (state, note)
    held[1].set_fontsize(9.5 * max(scale, 0.05))
    held[1].set_visible(scale >= 0.25)


def _responsive(fig, ref=(10.9, 3.8), lo=0.70, hi=1.55, scale=None, what=None):
    """Scale type with the window so a maximised window on a projector reads
    from the back of the room and a small window does not collide. `ref` is
    the figure size in inches that the point sizes in this module were set
    for; inches keep the result independent of display scaling. `scale`
    fixes the factor for a figure that sets its own and redraws on resize.

    v7.10.1: `what` names the chart of a figure set out in fractions of
    itself. Type stopped following such a figure at `lo`, so in a figure
    smaller than that the lines kept a size the layout had no room for:
    they ran into each other and off the edge (510 x 420, the smallest
    analysis window). Below `lo` the type now takes the largest size, down
    to SMALL_TYPE, at which no line leaves the figure or meets another; a
    figure too small even for that says so in one line (_too_small()), and
    so does one that would be drawn with a line cut at its edge. SMALL_TYPE,
    the tick marks, the gaps of an axis and what a label has in points
    (fig._pm_follow) come to the same pixels at any display scaling: a
    canvas of the same pixels gets the same chart."""
    token = fig._pm_scale_token = object()
    fitted = {}
    rc = matplotlib.rcParams
    room, step = 1.04, 0.03      # a fit is measured 4 % large and kept until the figure moves by 3 %
    # the gaps of an axis at their least, for a figure with no room left: the same
    # pixels at any display scaling, as the smallest type is
    tight = 0.25 * min(1.0, 100.0 / fig.dpi)

    def put(s, gaps=None):
        for art, size in fig._pm_text:
            art.set_fontsize(size * s)
        for ax, size in fig._pm_ticks:
            ax.tick_params(which="both", labelsize=size * s)
        # The tick marks of an axis and the gaps between it, its tick labels and
        # its label are in points. Under type below `lo` they follow it; left
        # alone they took the room of a flat figure and pushed the axis label
        # off its edge, sooner the higher the display scaling. The marks follow
        # the type itself, the gaps `gaps`.
        if gaps is None:
            return
        marks = min(1.0, s / lo)
        if (gaps, marks) != getattr(fig, "_pm_axis", (1.0, 1.0)):
            fig._pm_gaps, fig._pm_axis = gaps, (gaps, marks)
            if getattr(fig, "_pm_marks", None) is None:        # the lengths as the chart set them
                fig._pm_marks = [tuple(ticks[0].tick1line.get_markersize()
                                       for ticks in (ax.xaxis.majorTicks, ax.xaxis.minorTicks,
                                                     ax.yaxis.majorTicks, ax.yaxis.minorTicks))
                                 for ax, _ in fig._pm_ticks]
            for (ax, _), (x_major, x_minor, y_major, y_minor) in zip(fig._pm_ticks, fig._pm_marks):
                ax.tick_params(axis="x", which="major", length=x_major * marks,
                               pad=rc["xtick.major.pad"] * gaps)
                ax.tick_params(axis="x", which="minor", length=x_minor * marks,
                               pad=rc["xtick.minor.pad"] * gaps)
                ax.tick_params(axis="y", which="major", length=y_major * marks,
                               pad=rc["ytick.major.pad"] * gaps)
                ax.tick_params(axis="y", which="minor", length=y_minor * marks,
                               pad=rc["ytick.minor.pad"] * gaps)
                ax.xaxis.labelpad = ax.yaxis.labelpad = rc["axes.labelpad"] * gaps
            for follow in getattr(fig, "_pm_follow", ()):      # what a label has in points
                follow(marks)

    def fit(natural):
        """(type scale, too small, gaps) for a figure below `lo`: the largest
        type at which no line leaves the figure and none overlaps anything
        it does not overlap in the layout as it was set, at the size `ref`.
        Sizes are tried on a grid of 0.02: a window being dragged asks for
        the same fonts again."""
        floor = min(lo, SMALL_TYPE * min(1.0, 100.0 / fig.dpi))
        if natural < 0.25 * floor:               # a canvas with next to no area
            return floor, True, floor / lo
        allowed = []

        def designed():
            """What the lines lie on by design: the figure at `ref`, with the
            type a tenth under its own size, so that two lines which only
            touch there (the headers of the capacitance chart do, as
            matplotlib 3.11 sets them) are not taken for a pair that may
            overlap."""
            size = fig.get_size_inches()
            fig.set_size_inches(ref, forward=False)
            try:
                put(0.9, 1.0)
                return _collisions(fig)[1]
            finally:
                fig.set_size_inches(size, forward=False)

        def faults(s, gaps=None):
            # measured a little large: the fit then holds while the window moves by `step`
            gaps = s / lo if gaps is None else gaps
            put(room * s, gaps)
            outside, pairs = _collisions(fig)
            if pairs and not allowed:
                allowed.append(designed())
                put(room * s, gaps)
            return outside + (len(pairs - allowed[0]) if pairs else 0)

        own = max(natural, floor)
        try:
            if faults(lo) == 0:
                return lo, False, 1.0
            if faults(floor) > 0:                # not even the smallest type that reads
                if faults(floor, tight) == 0:    # unless the axis labels move in against their ticks
                    return floor, False, tight
                # No type fits. A figure with room for type above the floor is drawn in its own
                # proportion all the same, as it always was, unless a line would then leave it:
                # that line would be cut at the edge with nothing to show for it.
                put(room * own, own / lo)
                cut = _collisions(fig)[0] > 0
                return own, cut or natural < 0.98 * floor, own / lo
            steps = [floor] + [0.02 * k for k in range(1, int(round(lo / 0.02)))
                               if floor + 1e-9 < 0.02 * k]
            good, bad = 0, len(steps)            # steps[good] fits; past the end stands `lo`, which does not
            while bad - good > 1:
                middle = (good + bad) // 2
                if faults(steps[middle]) == 0:
                    good = middle
                else:
                    bad = middle
            return steps[good], False, steps[good] / lo
        except Exception:                        # no measure: the layout's own proportion
            return own, natural < 0.98 * floor, own / lo

    def apply(_event=None):
        # A redraw inside a resize event (_follow_size) replaces this callback
        # while the event is still being delivered. The replaced one must not
        # put its old scale on the artists that were drawn after it.
        if getattr(fig, "_pm_scale_token", None) is not token:
            return
        if scale is not None:
            put(scale)
            return
        width, height = (float(v) for v in fig.get_size_inches())
        natural = min(width / ref[0], height / ref[1])
        if what is None or natural >= lo:
            if what is not None:
                _too_small(fig, False, what)
            put(min(max(natural, lo), hi), None if what is None else 1.0)
            return
        last = fitted.get("size")
        if (last is None or last[2] != fig.dpi
                or max(abs(width / last[0] - 1), abs(height / last[1] - 1)) > step):
            _too_small(fig, False, what)         # measured as drawn, not as hidden
            fitted["size"] = (width, height, fig.dpi)
            fitted["scale"], fitted["small"], fitted["gaps"] = fit(natural)
        put(fitted["scale"], fitted["gaps"])
        _too_small(fig, fitted["small"], what)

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
        shown = res["B_peak_min_mT"]
        necked = res["A_min_mm2"] < res["A_e_mm2"] * (1 - 1e-9)
        if necked:                            # the check is at the smallest section
            sub = "peak %.1f mT at A_min  ·  %.0f %%" % (shown, 100 * util)
        elif abs(shown - res["dB_mT"]) < 0.05:
            sub = "%.0f %% of %.0f mT reference" % (100 * util, res["B_limit_mT"])
        else:
            sub = "peak %.1f mT  ·  %.0f %% of %.0f mT" % (shown, 100 * util, res["B_limit_mT"])
        badge = ("PASS", "ok") if ok else ("FAIL", "bad")
    elif res["flux_basis"] == "unknown":
        sub, badge = "peak needs a start flux", None
    else:
        sub, badge = "no reference at this temperature", None
    core = res["core_loss"]
    near = core.get("near_join") if core["P_W"] is not None else None
    core_sub = (("%.1f kW/m³ at ΔB/2 = %.1f mT" % (core["Pv_kW_m3"], res["dB_mT"] / 2))
                if core["P_W"] is not None else "no loss data for this model")
    if core.get("method") == "iGSE":
        core_sub = "iGSE  ·  ×%.3g sine reference" % core["igse_factor"]
    if near:
        core_sub = "other band ×%.2f at %.0f kHz" % (near["ratio"], res["f_sw_hz"] / 1e3)
    wave = res["waveform"]
    if wave["shape"] == "sine":
        copper_sub = "whole RMS as a sine at %g kHz" % (res["f_sw_hz"] / 1e3)
    else:
        copper_sub = "DC %s  +  AC %s" % (eng(res["P_cu_dc_W"], "W"), eng(res["P_cu_ac_W"], "W"))
    field = res.get("field_copper")
    if field:
        orders = "H1" if wave["harmonics"] == 1 else "H1–%d" % wave["harmonics"]
        copper_sub = "%s  ·  %.2f %% AC I²" % (orders, 100*wave["ac_resolved"])
    # v7.9.1: on a gapped part the 1-D AC loss has no gap-fringe field in it
    # v7.10.1: nor is it more than a lower estimate when the harmonic sum misses AC current
    bound = res["gap_fringe_excluded"] or res.get("copper_lower_estimate")
    copper_badge = ("LOWER BOUND", "warn") if bound else None
    if field:
        copper_badge = (("REVIEW", "warn") if field["warnings"] else
                        ("PARTIAL", "warn") if bound else None)
    ramp = res.get("ramp_inductance_H")
    tiles = [
        _kpi("Flux swing ΔB", "%.1f mT" % res["dB_mT"], sub, badge=badge),
        _kpi("Ramp L" if ramp else "Magnetizing L", eng(ramp or res["L_m_H"], "H", 4),
             "ΔI %s  ·  2D open, 100 Hz" % eng(res["dI_mag_A"], "A") if ramp else
             "ΔI %s  ·  A_L %.0f nH" % (eng(res["dI_mag_A"], "A"), res["A_L_nH"])),
        _kpi("Core loss", eng(core["P_W"], "W"), core_sub,
             tone="warn" if near else "ink", badge=("BAND JOIN", "warn") if near else None),
        _kpi("Copper loss", eng(res["P_cu_W"], "W"), copper_sub,
             tone="warn" if copper_badge else "ink", badge=copper_badge),
        _kpi("Copper + core", eng(res["P_total_W"], "W") if res["P_total_W"] is not None
             else eng(res["P_cu_W"], "W"),
             ("%s  +  %s" % (eng(res["P_cu_W"], "W"), eng(core["P_W"], "W")))
             if res["P_total_W"] is not None else "copper only", tone="navy"),
    ]
    # v7.9.1: the badge names what was checked. Flux at the smallest core
    # section, peak foil current density, and the via barrels when plated.
    over = [name for name, passed in res["checks"] if passed is False]
    vias = any(w["via_ok"] is not None for w in res["windings"].values())
    if over:
        badge = ("%d CHECK%s OVER LIMIT" % (len(over), "" if len(over) == 1 else "S"), "bad")
    elif not res.get("currents_ok", True):
        # v7.10.1: RMS currents that the volt-seconds entered do not allow: no pass on those
        badge = ("CURRENTS DO NOT FIT THE VOLT-SECONDS", "warn")
    elif ok is None:
        badge = ("FLUX PEAK NOT CHECKED", "warn")
    elif field and field["warnings"]:
        badge = ("REVIEW COPPER MODEL", "warn")
    elif res.get("copper_lower_estimate"):
        badge = ("AC HEAT THROUGH CUTOFF ONLY" if field else "COPPER LOSS IS A LOWER ESTIMATE", "warn")
    else:
        badge = ("FLUX, FOIL AND VIA CHECKS PASS" if vias else "FLUX AND FOIL CHECKS PASS", "ok")
    return {"tiles": tiles, "badge": badge, "over": over}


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


def _signed(value, digits=3):
    """+1.000 / −2.500 with a true minus sign; a plain 0 for nothing."""
    if not value:
        return "0"
    return ("%+.*f" % (digits, value)).replace("-", "−")


def _fixed(value, digits=4):
    """A fixed-point number with a true minus sign, and no minus on a rounded zero."""
    return ("%.*f" % (digits, round(value, digits) + 0.0)).replace("-", "−")


def _amps(value):
    """+1 A / −2.5 A: as short as the number allows."""
    return "0 A" if not value else ("%+.4g A" % value).replace("-", "−")


AC_FIELD_MODELS = {"2d": "2D field", "coupled": "Coupled foil", "plated": "Coupled foil + plated vias",
                   "layers": "1D foil network", "horseshoe": "Horseshoe sheet",
                   "rings": "Closed annuli"}
SHEET_ZONES = {"opposite": "Opposite half", "facing": "Terminal-facing body", "tips": "Tips"}


def summarize_acr(res, plan, colors, cu_weight):
    """Tiles for the two views of the AC resistance window (v7.10.0). The
    first set belongs to the drive: the signed current and the watts stand
    beside every effective resistance. The second belongs to the matrix,
    which no drive changes. "views" maps a view to its tiles. A row of four
    tiles or more is narrow, so the notes under the values shorten with it."""
    t_um = CU_WEIGHTS_UM[cu_weight]
    khz = res["f_hz"] / 1e3
    drive, matrix = res["drive"], res["matrix"]
    net = drive["net_At"]
    back = res.get("mmf_return")
    gapped = bool(res.get("gapped"))
    windings = plan.windings

    def pick(count, wide, mid, narrow):
        return wide if count <= 3 else mid if count == 4 else narrow

    def skin(count):
        ratio = t_um / (res["delta_mm"] * 1e3)
        if matrix.get("solver") in AC_FIELD_MODELS:
            return _kpi("Skin depth", "%.0f µm" % (res["delta_mm"] * 1e3),
                        "%s copper = %.2f δ" % (cu_weight, ratio))
        return _kpi("Skin depth", "%.0f µm" % (res["delta_mm"] * 1e3), pick(
            count, "%s copper = %.2f δ  ·  porosity η %.2f" % (cu_weight, ratio, res["eta"]),
            "%s = %.2f δ  ·  porosity η %.2f" % (cu_weight, ratio, res["eta"]),
            "%s = %.2f δ  ·  η %.2f" % (cu_weight, ratio, res["eta"])))

    def returns(count):
        where = "mating plane" if back["joint_depth_mm"] > 0 else "plate joint"
        return _kpi("Net MMF returns", "%.0f %% at the %s" % (100 * back["joint_share"], where),
                    pick(count, "gap-fringe loss is outside this 1-D model",
                         "gap-fringe loss is left out", "gap fringing left out") if gapped
                    else pick(count, "the rest along the ferrite", "the rest along the ferrite",
                              "rest along the ferrite"),
                    tone="warn" if gapped else "ink")

    # ---- this drive. v7.9.1: currents that do not balance leave a net MMF for the core.
    unbalanced = back is not None and abs(res.get("net_MMF", 0.0)) > 1e-9
    with_skin = 1 + len(windings) + 1 + unbalanced <= 6      # it stays in Results when the row is full
    count = 1 + len(windings) + with_skin + unbalanced
    kind = {"balanced": "balanced drive", "reference": "1 A reference",
            "entered": "entered drive"}[drive["kind"]]
    turns = "net %s A·turn" % _net_turns(net)
    tiles = [_kpi("Copper loss, this drive", eng(drive["P_W"], "W", 4),
                  pick(count, "%s  ·  %s" % (kind, turns), "%s  ·  %s" % (kind, turns), turns),
                  tone="navy")]
    for w in windings:
        r = res["windings"][w.name]
        current = drive["currents"][w.name]
        if r["Fr_eff"] is None:               # open: heat without an effective resistance
            tiles.append(_kpi("%s  open" % w.name, eng(r["P_cu_W"], "W"),
                              pick(count, "induced loss  ·  no effective resistance",
                                   "induced by the other windings", "induced loss"),
                              accent=colors[w.name]))
        else:
            watts = eng(r["P_cu_W"], "W", 4)
            full = "%s  ·  %s  ·  %s" % (_amps(current), eng(r["R_ac"], "Ω", 4), watts)
            tiles.append(_kpi("%s  R_eff / R_dc" % w.name, "%.3f×" % r["Fr_eff"],
                              pick(count, full, full, "%s  ·  %s" % (_amps(current), watts)),
                              accent=colors[w.name]))
    if with_skin:
        tiles.append(skin(count))
    if unbalanced:
        tiles.append(returns(count))

    # ---- the matrix: every entry is a drive with a net MMF
    count = 1 + len(windings) + (back is not None)
    grid = [skin(count)]
    for i, w in enumerate(windings):
        value = matrix["R_ohm"][i][i]
        ratio = "%.3f × its R_dc" % matrix["Fr_alone"][w.name]
        grid.append(_kpi("%s driven alone" % w.name, eng(value, "Ω", 4),
                         "%s at %g kHz" % (ratio, khz) if len(windings) == 1 else
                         pick(count, "others open  ·  " + ratio, "others open  ·  " + ratio, ratio),
                         accent=colors[w.name]))
    if back is not None:
        grid.append(returns(count))
    views = {"losses": tiles, "matrix": grid}
    profile = res.get("stack_profile")
    if profile:
        views["stack"] = [
            _kpi("Foil heat", eng(sum(f["P_W"] for f in profile["foils"]), "W", 4),
                 drive["label"], tone="navy"),
            _kpi("Link-via heat", eng(sum(profile["link_loss_W"].values()), "W", 4),
                 "Included in winding copper loss"),
            _kpi("Interfoil energy", eng(profile["spacer_energy_J"], "J", 4),
                 "Axisymmetric reference" if matrix.get("solver") in ("coupled", "plated")
                 else "Cycle average in winding overlap")]
    if profile and "sheet_zones_ohm" in matrix:
        views["regions"] = [
            _kpi(label, eng(sum(foil["zone_loss_W"][zone] for foil in profile["foils"]), "W", 4),
                 "Across all populated foils") for zone, label in SHEET_ZONES.items()]
    short = res.get("short")
    if short:
        driven, shorted = res["short_ports"]
        views["short"] = [
            _kpi("Device resistance", eng(short["R_ohm"], "Ω", 5), f"At {driven}, {shorted} shorted", tone="navy"),
            _kpi("Device inductance", eng(short["L_H"], "H", 5), f"Im(Z) / ω at {khz:g} kHz")]
        fixture = res.get("fixture_short")
        if fixture:
            views["short"].extend([
                _kpi("Closure copper R", eng(fixture["R_fixture_referred_ohm"], "Ω", 4),
                     f"Referred to {driven} at 1 A RMS"),
                _kpi("PCB + closure R", eng(fixture["short"]["R_ohm"], "Ω", 5),
                     "Top-fed PCB + series copper")])
        else:
            views["short"].append(_kpi("Shorted current ratio", f"{abs(short['current_ratio']):.5g}",
                                       f"|I({shorted}) / I({driven})|"))
    return {"tiles": tiles, "badge": None, "views": views}


def summarize_cap(res, plan, colors):
    plates, strays = res.get("plates_only"), res.get("strays")
    barrier_sub = ("sum of facing primary–secondary sheets" if res.get("has_barrier")
                   else "no secondary winding")
    if plates and res.get("has_barrier"):
        barrier_sub = "plates alone %.1f pF" % plates["C_iso_pF"]
    tiles = [_kpi("P–S barrier", "%.1f pF" % res["C_iso_pF"] if res.get("has_barrier")
                  else "none", barrier_sub)]
    for w in plan.windings:
        s = res["self"][w.name]
        rp = s.get("R_p_ohm")
        note = ("plates alone %.1f pF" % plates["self"][w.name] if plates else "others floating")
        tiles.append(_kpi("%s  self-capacitance" % w.name, "%.1f pF" % s["C_self_pF"],
                          note + ("  ·  R_p %s" % eng(rp, "Ω") if rp else ""),
                          accent=colors[w.name]))
    if strays and len(tiles) < 5:
        tiles.append(_kpi("Layers to the core", "%.1f pF" % strays["core_total_pF"],
                          "core floating  ·  far layers %.1f pF" % strays["skip_total_pF"]))
    if len(tiles) < 5:
        tiles.append(_kpi("Dielectric", "εr %.3g" % res["er"], "tan δ %.4g" % res["tan_d"]))
    return {"tiles": tiles, "badge": None}


def _difference(a, b, space=" "):
    """a against b in percent, signed, with a plain zero."""
    change = round(100 * (a / b - 1), 1)
    return ("0.0" if change == 0 else "%+.1f" % change) + space + "%"


def summarize_q3d_layers(res, plan, colors):
    fea, app = res["fea"], res["app"]
    # v7.10.1: the toolkit's own expected file read back is not shown as a solve
    replay = res["source"].get("origin") == "expected"
    col = "expected file" if replay else "Q3D"

    def beside(a, b):
        return "toolkit %.1f pF" % b + ("" if not b else "  ·  " + _difference(a, b))

    tiles = []
    if "barrier" in fea["seen"]:
        tiles.append(_kpi("P–S barrier, %s" % col, "%.1f pF" % fea["seen"]["barrier"],
                          beside(fea["seen"]["barrier"], app["seen"]["barrier"])))
    pairs = [(f["C_pF"], a["C_pF"], f["layers"]) for f, a in
             zip(fea["interfaces"], app["interfaces"]) if a["C_pF"]]
    if pairs:
        f, a, layers = max(pairs, key=lambda item: abs(item[0] / item[1] - 1))
        tiles.append(_kpi("Largest layer difference", _difference(f, a),
                          "L%d–L%d  ·  %.1f against %.1f pF" % (*layers, f, a)))
    for w in plan.windings[:5 - len(tiles) - bool(fea["core"])]:
        tiles.append(_kpi("%s self, %s" % (w.name, col), "%.1f pF" % fea["seen"][w.name],
                          beside(fea["seen"][w.name], app["seen"][w.name]),
                          accent=colors[w.name]))
    if fea["core"]:
        tiles.append(_kpi("Layers to the core", "%.1f pF" % fea["core"]["total_pF"],
                          "core left floating" if fea["core"]["treated_as"] == "floating"
                          else "core part of the reference"))
    # a comparison is not a verdict; a replay of the toolkit's own file is said to be one
    return {"tiles": tiles,
            "badge": ("TOOLKIT'S OWN EXPECTED FILE, NOT A SOLVE", "warn") if replay else None}


def summarize_coupling(res, plan, colors):
    names = res["names"]
    primary = next(w.name for w in plan.windings if w.role == "primary")
    tiles = [_kpi("%s inductance" % primary, eng(res["L_p_H"], "H", 4),
                  "A_L %s nH/turn² at the design gap" % format(res["A_L_nH"], ",.0f"),
                  accent=colors.get(primary))]
    pairs = res.get("leakage_pairs_H") or {}
    for (a, b), leak in list(pairs.items())[:2]:
        i, j = names.index(a), names.index(b)
        tiles.append(_kpi("Coupling  %s–%s" % (a, b), "k = %.5f" % res["k_matrix"][i][j],
                          "leakage %s referred to %s" % (eng(leak, "H"), a)))
    if res.get("catalog_A_L0_nH") is not None:
        held = res.get("A_L_capped") and res.get("A_L_ideal_nH")
        tiles.append(_kpi("Catalog A_L, ungapped",
                          "%s nH/turn²" % format(res["catalog_A_L0_nH"], ",.0f"),
                          "used here  ·  ideal mating %s" % format(res["A_L_ideal_nH"], ",.0f")
                          if held else "vendor value for the core set"))
    return {"tiles": tiles, "badge": None}


def summarize_via(res):
    edge_ok, fit_ok = res["pcb_edge_ok"], res["core_fit_ok"]
    name, turn = res["pcb_edge_at"]
    spacing = res["copper_spacing_mm"]
    land_ok = res["via_slot_clearance_mm"] + 1e-9 >= res["pcb_edge_target_mm"]

    def land(kind, label):
        gap, ok = res["via_%s_clear_mm" % kind], res["via_%s_ok" % kind]
        if gap is None:
            return _kpi(label, "none", "no such land on any layer")
        sw, k, _, wn, j = res["via_%s_at" % kind]
        where = ("%s via to %s" % (sw, wn) if kind == "other"
                 else "%s via %d, turn %d" % (sw, k, j))
        return _kpi(label, "%.3f mm" % gap, "target %.3f mm  ·  %s" % (spacing, where),
                    badge=("MEETS", "ok") if ok else
                    ("BELOW", "bad" if kind == "other" else "warn"))

    # v7.9.1: a via land beside copper it is not bonded to, kept apart by what
    # it separates and held against the copper spacing entered on Margins.
    tiles = [
        land("other", "Via isolation gap"),
        land("same", "Via to own winding"),
        _kpi("Copper to cut-out", "%.3f mm" % res["pcb_edge_clearance_mm"],
             "target %.3f mm  ·  %s turn %d" % (res["pcb_edge_target_mm"], name, turn),
             badge=("MEETS", "ok") if edge_ok else ("BELOW", "bad")),
        # v7.10.1: with the value a cutter of the corner radius leaves at the junction
        # (in mm like the value above it; with the unit the line was too long for its tile)
        _kpi("MMC core to cut-out", "%.4f mm" % res["core_fit_clearance_mm"],
             "target %.4f mm  ·  %s" % (res["core_fit_target_mm"], res["core_fit_at"])
             if res.get("core_fit_routed_mm") is None else
             "target %.4f  ·  as routed %.4f" % (res["core_fit_target_mm"],
                                                 res["core_fit_routed_mm"]),
             badge=("MEETS", "ok") if fit_ok else ("BELOW", "bad")),
        _kpi("Via land to cut-out", "%.3f mm" % res["via_slot_clearance_mm"],
             "%s, site %s" % tuple(res["via_slot_at"][:2]),
             badge=("MEETS", "ok") if land_ok else ("BELOW", "bad")),
    ]
    low = sum(not ok for ok in (edge_ok, fit_ok, res["via_other_ok"], land_ok))
    if low:
        badge = ("%d CLEARANCE%s BELOW TARGET" % (low, "" if low == 1 else "S"), "bad")
    elif not res["via_same_ok"]:
        badge = ("SAME-WINDING GAP BELOW SPACING", "warn")
    else:
        badge = ("CLEARANCES MEET TARGET", "ok")
    return {"tiles": tiles, "badge": badge}


# ------------------------------------------------------------------------------
# 3. OPERATING POINT
# ------------------------------------------------------------------------------
def figure_op(fig, res, plan, colors, pal=LIGHT):
    _prep(fig, pal)
    rows = []
    util = res["B_utilization"]
    if util is not None:
        # v7.10.1: the peak beside the percentage is the one it is a percentage of, at the
        # smallest core section (the A_e value stood here: 108 % beside 485 / 510 mT)
        necked = res["A_min_mm2"] < res["A_e_mm2"] * (1 - 1e-9)
        rows.append(("Flux  peak / reference", util,
                     "%.0f / %.0f mT%s" % (res["B_peak_min_mT"], res["B_limit_mT"],
                                           " at A_min" if necked else ""), res["B_ok"]))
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
    # v7.9.1: the via barrels, hardest-worked winding (each one is in Results)
    barrels = [(w["via_A_per_barrel"] / res["via"]["I_chart_A"], name, w)
               for name, w in res["windings"].items() if w.get("via_ok") is not None]
    if barrels:
        load, name, w = max(barrels, key=lambda item: item[0])
        rows.append(("%s  via barrel / chart" % name, load,
                     "%.2f / %.2f A at %g °C rise" % (w["via_A_per_barrel"],
                                                     res["via"]["I_chart_A"],
                                                     res["via"]["dT_C"]), bool(w["via_ok"])))

    _section(fig, 0.035, 0.925, "MARGIN TO LIMIT", pal)
    n = len(rows)
    ax = fig.add_axes([0.215, 0.285, 0.235, 0.55])
    ax.set_xlim(0, 1.5)
    ax.set_ylim(n - 0.45, -0.75)
    ax.set_axis_off()
    blend = ax.get_yaxis_transform()
    half = 0.17
    tight = min(1.0, 4.6 / max(n, 1))         # five or more rows: smaller type
    for i, (label, value, detail, ok) in enumerate(rows):
        ax.add_patch(Rectangle((0, i - half), 1.5, 2 * half, fc=pal["track"], ec="none"))
        _txt(ax, -0.045, i, label, 11 * max(tight, 0.82), pal["ink"], ha="right", va="center",
             transform=blend)
        if value is None:
            _txt(ax, 0.75, i, detail, 9.5 * max(tight, 0.82), pal["muted"], ha="center",
                 va="center", style="italic")
            continue
        tone = pal["bad"] if not ok else (pal["warn"] if value > 0.8 else pal["navy"])
        ax.add_patch(Rectangle((0, i - half), min(value, 1.5), 2 * half, fc=tone, ec="none"))
        if value > 1.5:                       # off-scale marker
            ax.add_patch(Polygon([(1.5, i - half), (1.56, i), (1.5, i + half)],
                                 closed=True, fc=tone, ec="none", clip_on=False))
        _txt(ax, 1.075, i - 0.19, "%.0f %%" % (100 * value), 12.5 * max(tight, 0.78),
             pal["bad"] if not ok else pal["ink"], "bold", ha="left", va="center",
             transform=blend)
        _txt(ax, 1.075, i + 0.25, detail, 9.5 * max(tight, 0.80), pal["muted"], ha="left",
             va="center", transform=blend)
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
    if res["core_loss"].get("method") == "iGSE":
        line = ("Core loss · iGSE · %.2f %% reset. %s"
                % (100 * res["core_loss"]["reset_duty"], res["core_loss"]["method_note"]))
    wave = res["waveform"]
    field = res.get("field_copper")
    if field:
        how = ("Copper · %s · %s mesh · device terminals · DC and orders 1–%d through %.3g MHz."
               % (field["model"], field["mesh"], wave["harmonics"], wave["f_top_hz"] / 1e6))
    elif wave["shape"] == "sine":
        how = "Copper: the whole RMS as a sine at the switching frequency, 1-D layer model."
    else:
        how = ("Copper: %s. DC on the DC resistance, %d harmonics to %.0f MHz on the 1-D "
               "layer model." % (wave["text"], wave["harmonics"], wave["f_top_hz"] / 1e6))
    # v7.10.1: currents that the volt-seconds do not allow come first, then a harmonic sum
    # that holds too little of the AC current
    cautions = list(wave.get("mismatch_short") or [])
    if field and field["warnings"]:
        cautions.append(field["warnings"][0].split(". ")[0] + ". See Report text.")
    if field and res.get("copper_lower_estimate"):
        cautions.append("AC loss above the cutoff is omitted. Increase the highest harmonic to check convergence.")
    elif res.get("copper_lower_estimate"):
        cautions.append("the %d harmonics hold %.0f %% of the AC current squared: the copper loss "
                        "is a lower estimate" % (wave["harmonics"], 100 * wave["ac_resolved"]))
    closs = res["core_loss"]
    if res.get("gap_fringe_excluded"):
        cautions.append("gapped core: the AC copper loss leaves out the gap-fringe field, "
                        "a lower bound until the 3D AC factor carries a field solve")
    elif res.get("gap_fringe_in_factor"):
        cautions.append("gapped core: the 3D AC factor entered has to stand for the "
                        "gap-fringe field, which the 1-D model leaves out")
    if core is not None and closs.get("near_join"):
        near = closs["near_join"]
        cautions.append("core loss sits at a band join (%.0f kHz): the other band gives ×%.2f"
                        % (near["f_join_Hz"] / 1e3, near["ratio"]))
    if core is not None and (closs.get("out_of_range") or closs.get("B_out_of_range")
                             or closs.get("T_out_of_range")):
        what = [name for key, name in (("out_of_range", "frequency"),
                                       ("B_out_of_range", "flux amplitude"),
                                       ("T_out_of_range", "temperature")) if closs.get(key)]
        cautions.append("core-loss model is extrapolated in " + " and ".join(what))
    primary_at = sum(w.turns * res["windings"][w.name]["I_rms"]
                     for w in plan.windings if w.role == "primary")
    if (not field and plan.kind == "transformer" and primary_at > 0 and wave["shape"] in ("sine", "pulse")
            and abs(res["net_ac_rms_At"]) > 0.05 * primary_at):
        cautions.append("entered currents leave %.2g A·turn unbalanced, returned through "
                        "the core by the 1D model" % abs(res["net_ac_rms_At"]))
    for name, w in res["windings"].items():
        if w.get("circulating_risk"):
            cautions.append("%s: paralleled sheets sit at different MMF positions; "
                            "check current sharing in an eddy solve" % name)
    # two provenance lines, then one line for each of the first two cautions
    shown = cautions[:2]
    rows = ([0.180, 0.115, 0.050] if len(shown) < 2 else [0.192, 0.142, 0.092, 0.042])
    fig.add_artist(Line2D([0.035, 0.97], [0.235, 0.235], color=pal["rule"], lw=1))
    _txt(fig, 0.035, rows[0], line, 9, pal["muted"], va="center")
    _txt(fig, 0.035, rows[1], how, 9, pal["muted"], va="center")
    for y, caution in zip(rows[2:], shown):
        _txt(fig, 0.035, y, "▲  " + caution, 9, pal["warn"], va="center")
    _responsive(fig, what="the margins and the loss split")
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
    _responsive(fig, what="the copper map and the resistance split")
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


def _table(fig, rect, columns, rows, pal, accents=None, strong=(), bold_rows=(),
           first=0.17, size=10.5):
    """A ruled table in the document style: a navy header row, then the rows.
    The first column is left-aligned; the others end on evenly spaced right
    edges. accents gives a colour per row for a bar at its left end, strong
    the (row, column) cells set bold on a tinted ground, bold_rows the rows
    set bold throughout. Cells are strings."""
    n, m = len(rows), len(columns)
    ax = fig.add_axes(rect)
    ax.set_xlim(0, 1)
    ax.set_ylim(n + 1, 0)
    ax.set_axis_off()
    ax.add_patch(Rectangle((0, 0), 1, 1, fc=pal["navy"], ec="none"))
    edge = [0.0] + [first + (1 - first) * j / (m - 1) for j in range(1, m)]   # right edge of each column
    pad = 0.014
    for j, caption in enumerate(columns):
        _txt(ax, 0.02 if j == 0 else edge[j] - pad, 0.5, caption, size - 1, pal["bg"], "bold",
             ha="left" if j == 0 else "right", va="center")
    for i, row in enumerate(rows):
        if i % 2:
            ax.add_patch(Rectangle((0, i + 1), 1, 1, fc=pal["panel"], ec="none"))
        for j in range(1, m):
            if (i, j) in strong:
                ax.add_patch(Rectangle((edge[j - 1] if j > 1 else first * 0.86, i + 1.06),
                                       edge[j] - (edge[j - 1] if j > 1 else first * 0.86), 0.88,
                                       fc=_mix(pal["sky"], pal["bg"], 0.15), ec="none"))
        if accents and accents[i]:
            ax.add_patch(Rectangle((0, i + 1.12), 0.006, 0.76, fc=accents[i], ec="none"))
        ax.plot([0, 1], [i + 2, i + 2], color=pal["rule"], lw=0.8, solid_capstyle="butt")
        for j, cell in enumerate(row):
            heavy = j == 0 or (i, j) in strong or i in bold_rows
            _txt(ax, 0.02 if j == 0 else edge[j] - pad, i + 1.5, cell, size,
                 pal["navy"] if (i, j) in strong else pal["ink"], "bold" if heavy else "normal",
                 ha="left" if j == 0 else "right", va="center")
    return ax


def _net_turns(net):
    """Net ampere-turns as text: 0, +5, −0.25."""
    if not net:
        return "0"
    return ("%+.4g" % net).replace("-", "−")


def _pads(ax, scale):
    """Tick and label offsets are in points: under a table they follow the type."""
    ax.tick_params(which="major", pad=3.5 * scale, length=3 * scale)
    ax.tick_params(which="minor", length=2 * scale)
    ax.xaxis.labelpad = ax.yaxis.labelpad = 4 * scale


ACR_STRIP_ROWS = ("layer", "winding", "m", "F_R")


def _acr_charts_wide_in(res, plan, stack, measure=_text_in):
    """The figure width, in inches of type, that the charts under a table
    take: the names of the strip rows left of it, and a strip cell per layer."""
    turns = stack.turns_map(plan)
    n = len(res["profile"])
    small = n > 9
    cell = max([measure("L%d" % n, 10.5, "bold"), measure("0.000", 9.5 if small else 10.5, "bold")]
               + [measure("%s·T%d" % (layer["winding"], turns[i]), 8 if small else 9, "bold")
                  for i, layer in enumerate(res["profile"]) if layer["winding"] != BLANK_LAYER])
    names = (FIT * max(measure(label, 9.5, "bold") for label in ACR_STRIP_ROWS) + 0.03) / 0.077
    # a stack too deep for the strip at full width is no reason to shrink the rest
    return max(names, min(n * (FIT * cell + 0.04) / 0.50, 10.9))


def _acr_charts(fig, res, sweep, plan, stack, colors, pal, top=0.925, bottom=0.05, u=None,
                strip_rows=True, v=None, measure=_text_in):
    """The MMF staircase with its layer strip, and the AC factor against
    frequency, between `bottom` and the section titles at `top`. `u` and `v`
    are one inch of type as a fraction of the figure height and width when
    the charts sit under a table, and `measure` is the _ruler() of the
    figure; without them they take the proportions of the figure.
    strip_rows=False names the layers on the axis where the strip has no room."""
    profile = res["profile"]
    n = len(profile)
    turns = stack.turns_map(plan)
    # v7.10.0: beside a drive table the currents are in amperes, so the MMF is
    # in ampere-turns; on its own the chart keeps the per-unit reading.
    amperes = bool(res.get("drive"))
    room = top - bottom                              # 0.875 when the charts have the figure
    k = room / 0.875
    if u is None:
        head = 0.085 * max(k, 0.62)                  # section title to the first axis
        strip_h = max(0.33 * k, 0.185)               # four rows that stay readable
        gap = 0.05 * k
        foot = 0.12 * k                              # room for the frequency axis
    else:
        head = 0.24 * u
        strip_h = min(max(0.80 * u, 0.30 * room), 0.44 * room) if strip_rows else 0.26 * u
        gap = 0.06 * u if strip_rows else 0.0
        foot = 0.50 * u
    chart_top = top - head
    chart_bottom = bottom + strip_h + gap
    scale = None if u is None else u * fig.get_size_inches()[1]
    pen = 1.0 if scale is None else min(max(scale, 0.5), 1.0)   # small type takes a finer line
    # v7.9.1: with a net MMF the core takes its share between layers, so a
    # layer can start below where the one before it ended (the gap).
    xs, steps = [], []
    ax = fig.add_axes([0.085, chart_bottom, 0.50, max(chart_top - chart_bottom, 0.08)])
    for i, layer in enumerate(profile):
        if layer["winding"] != BLANK_LAYER:
            ax.bar(i + 0.5, layer["I"], bottom=layer["F0"], width=0.86,
                   color=colors[layer["winding"]], alpha=0.85, zorder=2)
        if not steps or abs(steps[-1] - layer["F0"]) > 1e-12:
            xs.append(i)
            steps.append(layer["F0"])
        xs.append(i + 1)
        steps.append(layer["Fh"])
    if not steps:
        xs, steps = [0], [0.0]
    ax.plot(xs, steps, color=pal["ink"], lw=1.7 * pen, zorder=3, marker="o", ms=4.2 * pen,
            mfc=pal["bg"], mec=pal["ink"], mew=pen)
    ax.axhline(0, color=pal["ink"], lw=0.8 * pen)
    peak = max(max(abs(v) for v in steps), 1e-9)
    ax.set_xlim(0, n)
    ax.set_ylim(-1.15 * peak if min(steps) < -1e-9 else -0.08 * peak,
                1.15 * peak if max(steps) > 1e-9 else 0.08 * peak)
    ax.set_xticks([] if strip_rows else [i + 0.5 for i in range(n)],
                  [] if strip_rows else ["L%d" % (i + 1) for i in range(n)])
    if u is None and k < 0.8:                        # under a table the tick count follows the type
        ax.locator_params(axis="y", nbins=4)
    ax.spines["bottom"].set_visible(False)
    ax.grid(True, axis="y", lw=0.5, color=pal["rule"])
    label = "MMF  (A·turn)" if amperes else "MMF  (× primary current)"
    peak_note = ("peak %.2f A·turn" if amperes else
                 "peak %.2f A·turn per ampere of primary current") % peak
    _ticks(ax, 9.5, pal)
    _section(fig, 0.035, top, "MMF THROUGH THE STACK", pal)
    if u is None:
        _note(fig, ax.set_ylabel(label, fontsize=10, color=pal["ink"]), 10)
        _txt(fig, 0.215, top, peak_note, 9.5, pal["muted"], va="center")
    else:
        _pads(ax, scale)
        # the axis name stands left of the tick labels: only where the margin holds both,
        # and only on an axis as tall as the name is long
        ticks = measure("−%.1f" % peak, 9.5) + 10.5 / 72 + 0.17
        if (FIT * measure(label, 10) <= (chart_top - chart_bottom) / u
                and FIT * ticks + 0.03 <= 0.085 / v):
            _note(fig, ax.set_ylabel(label, fontsize=10, color=pal["ink"]), 10)
        x = 0.035 + (FIT * measure("MMF THROUGH THE STACK", 9.5, "bold") + 0.20) * v
        if x + FIT * measure(peak_note, 9.5) * v <= 0.585:       # room beside the title
            _txt(fig, x, top, peak_note, 9.5, pal["muted"], va="center")
    ax.tick_params(axis="x", length=0)

    if strip_rows:
        strip = _strip(fig, [0.085, bottom, 0.50, strip_h], n, ACR_STRIP_ROWS, pal)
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
                 else "%.2f" % (round(m, 2) + 0.0), 9.5 if small else 10, pal["muted"],
                 ha="center", va="center")
            _txt(strip, i + 0.5, 0.5, "–" if blank or fr is None else "%.3f" % fr,
                 9.5 if small else 10.5, pal["ink"], "bold", ha="center", va="center")

    title = "AC FACTOR AGAINST FREQUENCY"
    if u is not None and 0.665 + FIT * measure(title, 9.5, "bold") * v > 0.995:
        title = "AC FACTOR"
    _section(fig, 0.665, top, title, pal)
    # on its own the figure keeps the axes it has always had: [0.70, 0.17, 0.25, 0.64]
    ceiling = chart_top - (0.03 * k if u is None else 0.0)
    ax2 = fig.add_axes([0.70, bottom + foot, 0.25, max(ceiling - bottom - foot, 0.08)])
    freqs, curves = sweep
    f0 = res["f_hz"]
    top_value = 1.0
    open_ = []
    ends = []
    for w in plan.windings:
        if curves.get(w.name) is None:               # v7.10.0: no current, no effective resistance
            open_.append(w.name)
            continue
        curve = np.asarray(curves[w.name], float)
        top_value = max(top_value, float(np.nanmax(curve)))
        ax2.semilogx(np.asarray(freqs) / 1e3, curve, color=colors[w.name], lw=2.2 * pen)
        ends.append([float(curve[-1]), w.name])
        here = res["windings"][w.name]["Fr_eff"]
        if here is not None:
            ax2.plot([f0 / 1e3], [here], "o", ms=7 * pen, color=colors[w.name], mec=pal["bg"],
                     mew=1.4 * pen, zorder=5)
    ax2.axvline(f0 / 1e3, color=pal["muted"], lw=pen, ls=(0, (4, 3)))
    _txt(ax2, f0 / 1e3 * 0.82, 1 + 0.42 * (top_value - 1), "%g kHz" % (f0 / 1e3), 9.5, pal["ink"],
         ha="right", va="center")
    if open_:
        text = "%s open: no effective resistance" % ", ".join(open_)
        if u is not None and FIT * measure(text, 9) * v > 0.23:      # wider than the axes
            text = "%s open" % ", ".join(open_)
        _txt(ax2, 0.04, 0.93, text, 9,
             pal["muted"], ha="left", va="center", transform=ax2.transAxes, zorder=6,
             path_effects=[patheffects.withStroke(linewidth=3.5 * pen, foreground=pal["bg"])])
    low, high = 1 - 0.04 * (top_value - 1), top_value + 0.06 * (top_value - 1)
    ax2.set_ylim(low, high)
    # v7.10.0: curves that end together keep their names apart, a line's height each
    apart = ((0.085 if k >= 0.8 else 0.115) if u is None
             else 0.19 * u / max(ceiling - bottom - foot, 0.08)) * (high - low)
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + apart)
    over = ends[-1][0] - (high - 0.2 * apart) if ends else 0.0
    for i in range(len(ends) - 1, -1, -1):           # pushed past the top: slide the group down
        if over <= 0:
            break
        ends[i][0] -= over
        over = ends[i - 1][0] + apart - ends[i][0] if i else 0.0
    for value, name in ends:
        _txt(ax2, 1.02, value, name, 10.5, colors[name], "bold", ha="left", va="center",
             transform=ax2.get_yaxis_transform())
    if u is None and k < 0.8:
        ax2.locator_params(axis="y", nbins=5)
    ax2.grid(True, which="major", lw=0.5, color=pal["rule"])
    _note(fig, ax2.set_xlabel("frequency (kHz)", fontsize=10, color=pal["ink"]), 10)
    _ticks(ax2, 9.5, pal)
    if u is not None:
        _pads(ax2, scale)


def _acr_field_charts(fig, res, sweep, colors, pal, top, bottom, u):
    """Actual foil losses and branch currents, or an explicitly requested field sweep."""
    layers = res["profile"]
    x = np.arange(1, len(layers) + 1)
    col = [colors.get(layer["winding"], pal["track"]) for layer in layers]
    scale = u * fig.get_size_inches()[1]
    sweeping = sweep is not None and len(sweep[0]) >= 2
    # Log labels include exponents and an axis caption. Reserve their full
    # depth and scale their physical point offsets with the table above.
    y = bottom + (.54 if sweeping else .32) * u
    h = top - .28 * u - y
    left_box, right_box = (.085, y, .39, h), (.575, y, .38, h)

    def bars(box, title, values):
        ax = fig.add_axes(box)
        ax.bar(x, values, color=col, width=.72, zorder=2)
        stride = max(1, math.ceil(len(layers) / 14))
        ticks = x[::stride]
        ax.set_xticks(ticks, [f"L{i}" for i in ticks])
        ax.set_xlim(.35, len(layers) + .65)
        ax.set_ylim(0, max(max(values, default=0), 1e-8) * 1.12)
        ax.locator_params(axis="y", nbins=4)
        _ticks(ax, 9, pal)
        _pads(ax, scale)
        ax.grid(True, axis="y", lw=.5, color=pal["rule"])
        _section(fig, box[0] - .05, top, title, pal)

    bars(left_box, "FOIL LOSS  (mW)", [layer["P_foil_W"] * 1e3 for layer in layers])
    if not sweeping:
        bars(right_box, "NET FOIL CURRENT  (A RMS)",
             [abs(complex(layer["I_real"], layer["I_imag"])) for layer in layers])
        return

    _section(fig, right_box[0] - .05, top, "EFFECTIVE AC / DC RESISTANCE", pal)
    ax = fig.add_axes(right_box)
    freqs, curves = sweep
    for name, vals in curves.items():
        if vals is not None:
            ax.semilogx(np.asarray(freqs) / 1e3, vals, "o-", color=colors[name], lw=1.4, ms=3)
    ax.axvline(res["f_hz"] / 1e3, color=pal["muted"], lw=1, ls=":")
    _note(fig, ax.set_xlabel("Frequency (kHz)", fontsize=9, color=pal["ink"]), 9)
    _ticks(ax, 9, pal)
    _pads(ax, scale)
    ax.grid(True, lw=.5, color=pal["rule"])


def _acr_losses(fig, res, sweep, plan, stack, colors, pal):
    """Winding losses: the drive that produced the numbers, the watts in each
    winding's copper and its effective resistance, above the familiar charts.
    Heights and widths are in inches of type (see _fit_scale); a figure with
    less room drops the layer strip, then the charts. Returns the type scale."""
    drive = res["drive"]
    field = res["matrix"].get("solver") in AC_FIELD_MODELS
    names = [w.name for w in plan.windings]
    columns = ("Winding", "I (A)", "R dc (mΩ)", "Cu loss (mW)", "R eff (mΩ)", "R eff / R dc")
    rows = []
    for name in names:
        w = res["windings"][name]
        driven = w["R_ac"] is not None
        rows.append((name, _signed(drive["currents"][name]), "%.4f" % (w["R_dc"] * 1e3),
                     "%.4f" % (w["P_cu_W"] * 1e3),
                     "%.4f" % (w["R_ac"] * 1e3) if driven else "—",
                     "%.4f" % w["Fr_eff"] if driven else "—"))
    risky = [name for name in names if res["windings"][name].get("circulating_risk")]
    warning = ("%s: paralleled sheets sit at different MMF. Check current sharing "
               "in an eddy-current solve." % ", ".join(risky)) if risky else ""
    title = drive["label"].upper() + ("  ·  RMS" if field else "")
    total = "Total copper loss  %s mW" % ("%.4f" % (drive["P_W"] * 1e3))
    detail = ("one sine at %g kHz  ·  signed RMS current enters IN  ·  net ampere-turns %s"
              % (res["f_hz"] / 1e3, _net_turns(drive["net_At"])))
    row_in = 0.213 if len(rows) <= 2 else 0.198
    table_in = 0.36 + row_in * (len(rows) + 1)              # to the foot of the table
    under_in = (0.152 if risky else 0.0) + 0.247            # from there to the titles of the charts

    def wide_in(scale):                                     # the width all of this takes, at a type scale
        m = _ruler(fig, scale)
        return max(_table_wide_in(columns, rows, 0.93, measure=m),
                   FIT * (m(title, 9.5, "bold") + m(total, 11.5, "bold") + 0.30) / 0.93,
                   FIT * m(warning, 9.5) / 0.93,
                   6.8 if field else _acr_charts_wide_in(res, plan, stack, m))

    scale = _fit_scale(fig, table_in + under_in + 1.75 + 0.14, wide_in)   # the smallest full charts
    measure = _ruler(fig, scale)
    width, height = fig.get_size_inches()
    u, v = scale / height, scale / width                    # one inch of type, as a part of the figure
    if 1 / u < table_in + (0.242 if risky else 0.05) or 1 / v < 0.995 * wide_in(scale):
        return _no_room(fig, pal, "the winding losses")
    head = 1 - 0.21 * u
    _section(fig, 0.035, head, title, pal)
    x = 0.035 + (FIT * measure(title, 9.5, "bold") + 0.20) * v
    if x + FIT * measure(detail, 9.5) * v <= 0.965 - (FIT * measure(total, 11.5, "bold") + 0.20) * v:
        _txt(fig, x, head, detail, 9.5, pal["muted"], va="center")
    _txt(fig, 0.965, head, total, 11.5, pal["navy"], "bold", ha="right", va="center")
    top = 1 - 0.36 * u
    table = row_in * u * (len(rows) + 1)
    _table(fig, [0.035, top - table, 0.93, table], columns, rows, pal,
           accents=[colors[name] for name in names])
    y = top - table
    if risky:
        y -= 0.152 * u
        _txt(fig, 0.035, y, warning, 9.5, pal["warn"], va="center")
    y -= 0.247 * u
    bottom = max(0.035, 0.05 * u)
    room = (y - bottom) / u                           # inches of type left under the table
    if field:
        if room >= 1.4:
            _acr_field_charts(fig, res, sweep, colors, pal, y, bottom, u)
    elif room >= 1.40:
        _acr_charts(fig, res, sweep, plan, stack, colors, pal, top=y, bottom=bottom, u=u, v=v,
                    strip_rows=room >= 1.75, measure=measure)
    elif y >= 0.10 * u:                               # a window too short for them
        _txt(fig, 0.035, y, "Make the window taller for the MMF and frequency charts.", 9.5,
             pal["muted"], va="center")
    return scale


def _wrap(parts, joint, size, room_in, measure=_text_in, lines=2):
    """`parts` joined on as few lines as `room_in` inches allow; None when
    they take more than `lines`."""
    out, line = [], ""
    for part in parts:
        longer = line + joint + part if line else part
        if line and FIT * measure(longer, size) > room_in:
            out.append(line)
            line = part
        else:
            line = longer
    out.append(line)
    if len(out) > lines or any(FIT * measure(line, size) > room_in for line in out):
        return None
    return out


def _acr_matrix(fig, res, plan, colors, pal):
    """R matrix: the grid that holds every drive, with its convention, and
    beside it the terms that add up to the loss of the drive shown; the
    limits of the model on a band under both. Heights and widths are in
    inches of type (see _fit_scale). A figure with less room first leaves
    out the two notes and the formula, then lists the total without its
    terms, then drops the convention line. Returns the type scale."""
    matrix, drive = res["matrix"], res["drive"]
    names = list(matrix["names"])
    n = len(names)
    R = np.asarray(matrix["R_ohm"], float) * 1e3
    columns = ("Winding", *names)
    grid = [(name, *(_fixed(value) for value in R[i])) for i, name in enumerate(names)]
    # the drive of the other view, term by term (matrix_copper_loss()["terms"])
    terms = [("%s diagonal" % who[0] if len(who) == 1 else "%s × %s pair" % who,
              _fixed(watts * 1e3)) for who, watts in drive["terms"]]
    total = ("Total", "%.4f" % (drive["P_matrix_W"] * 1e3))
    term_size = 10.5 if len(terms) <= 6 else 9.5
    units = "mΩ  ·  %g kHz  ·  %g °C" % (res["f_hz"] / 1e3, res["temp_C"])
    note = (AC_MATRIX_DIAGONAL if n > 1 else
            "One winding: the cell is its resistance at this frequency, driven alone.")
    # v7.10.1: the product of two currents is the whole of it for signed currents, in phase
    # or opposed, which is what this window takes. Phasors need the real part of I(i)* · I(j):
    # matrix_copper_loss() takes them, and the line no longer reads as if this form did.
    formula = (("Copper loss of any drive of signed RMS currents at this frequency: "
                "P = Σ R(i,j) · I(i) · I(j)." if n > 1
                else "Copper loss at this frequency: P = R · I².") + " Amperes and mΩ give mW.")
    row_in = {1: 0.44, 2: 0.40, 3: 0.34}.get(n, 0.29)
    low_in, term_low_in = 0.20, 1.2 * term_size / 72  # the shortest rows that still read
    foot_in = 0.14 + 0.28 + 0.06                      # the model band with the space around it

    def wide_in(scale):                               # the width all of this takes, at a type scale
        m = _ruler(fig, scale)
        return max(
            _table_wide_in(columns, grid, 0.565, first=0.20, size=11, measure=m),
            _table_wide_in(("Term", "mW"), terms + [total], 0.30, first=0.55, size=term_size, measure=m),
            FIT * (m("COPPER RESISTANCE MATRIX", 9.5, "bold") + m(units, 10.5, "bold") + 0.25) / 0.565,
            (FIT * m(AC_MATRIX_CONVENTION, 10) + 0.10) / 0.63,
            (FIT * m(matrix["model"], 10, "bold") + 0.20) / 0.93,
            FIT * m("THIS DRIVE FROM THE MATRIX", 9.5, "bold") / 0.30)

    width, height = fig.get_size_inches()
    currents = ["%s %s" % (name, _amps(drive["currents"][name])) for name in names]
    top_r = 0.63                                      # the terms start level with the grid
    for _ in range(2):                                # a drive on two lines starts them a line lower
        need_in = max(0.63 + row_in * (n + 1), top_r + term_low_in * (len(terms) + 2)) + foot_in
        scale = _fit_scale(fig, need_in, wide_in)
        measure = _ruler(fig, scale)
        tall, wide = height / scale, width / scale    # the figure in inches of type
        lines = _wrap(currents, "  ·  ", 10, 0.30 * wide, measure) or []
        if top_r >= 0.63 + 0.19 * max(len(lines) - 1, 0):
            break
        top_r = 0.63 + 0.19 * (len(lines) - 1)
    top_r = 0.63 + 0.19 * max(len(lines) - 1, 0)
    u, v = 1 / tall, 1 / wide

    # ---- what the height holds, in inches of type from the top: the grid and the model
    # band first, then the convention, the terms of the drive, the two notes, the formula
    convention = tall >= 0.63 + low_in * (n + 1) + foot_in
    top = 0.63 if convention else 0.38
    if tall < top + low_in * (n + 1) + foot_in or wide < 0.995 * wide_in(scale):
        return _no_room(fig, pal, "the R matrix")
    body = tall - foot_in - top                       # for the grid and what stands under it
    room = tall - foot_in - top_r                     # for the terms and what stands under them
    listed = terms + [total]
    if room < term_low_in * (len(listed) + 1):        # no room for the terms: the total stands alone
        listed = [total]
    with_note = (convention and body - 0.29 >= 0.85 * row_in * (n + 1)
                 and 0.035 + (FIT * measure(note, 10) + 0.10) * v <= 0.665)
    with_formula = (body - (0.29 if with_note else 0.0) - 0.26 >= row_in * (n + 1)
                    and room - 0.26 >= min(0.27, 1.25 * term_low_in) * (len(listed) + 1)
                    and FIT * measure(formula, 10) * v <= 0.93)
    if with_formula:
        body -= 0.26
        room -= 0.26
    row = min(row_in, (body - (0.29 if with_note else 0.0)) / (n + 1))
    term_row = min(0.27, room / (len(listed) + 1))
    after = "The same total as Winding losses." if len(listed) > 1 else "Term by term in the Results tab."
    with_after = (room - term_row * (len(listed) + 1) >= 0.29
                  and FIT * measure(after, 10) * v <= 0.30)

    def y_of(inches):                                 # inches of type from the top -> figure fraction
        return 1 - inches * u

    # ---- the grid
    _section(fig, 0.035, y_of(0.21), "COPPER RESISTANCE MATRIX", pal)
    _txt(fig, 0.60, y_of(0.21), units, 10.5, pal["navy"], "bold", ha="right", va="center")
    if convention:
        _txt(fig, 0.035, y_of(0.46), AC_MATRIX_CONVENTION, 10, pal["muted"], va="center")
    end = top + row * (n + 1)
    _table(fig, [0.035, y_of(end), 0.565, row * (n + 1) * u], columns, grid, pal,
           accents=[colors[name] for name in names],
           strong={(i, i + 1) for i in range(n)}, first=0.20, size=11)
    if with_note:
        _txt(fig, 0.035, y_of(end + 0.22), note, 10, pal["muted"], va="center")
        end += 0.29

    # ---- the drive of the other view from the matrix
    _section(fig, 0.665, y_of(0.21), "THIS DRIVE FROM THE MATRIX", pal)
    for i, line in enumerate(lines):
        _txt(fig, 0.665, y_of(0.46 + 0.19 * i), line, 10, pal["muted"], va="center")
    end_r = top_r + term_row * (len(listed) + 1)
    _table(fig, [0.665, y_of(end_r), 0.30, term_row * (len(listed) + 1) * u], ("Term", "mW"), listed,
           pal, bold_rows={len(listed) - 1}, first=0.55, size=term_size)
    if with_after:
        _txt(fig, 0.665, y_of(end_r + 0.22), after, 10, pal["muted"], va="center")
        end_r += 0.29

    # ---- the limits of the model, under both
    band = max(end, end_r) + 0.14
    tone = pal["navy"] if matrix.get("solver") in ("2d", "horseshoe", "coupled", "plated") else pal["warn"]
    fig.add_artist(Rectangle((0.035, y_of(band + 0.28)), 0.93, 0.28 * u, transform=fig.transFigure,
                             ec="none", fc=_mix(tone, pal["bg"], 0.88)))
    _txt(fig, 0.05, y_of(band + 0.14), matrix["model"], 10, tone, "bold", va="center")
    if with_formula:
        _txt(fig, 0.035, y_of(band + 0.28 + 0.17), formula, 10, pal["muted"], va="center")
    return scale


def _acr_stack(fig, res, colors, pal):
    """Line up foil currents and heat with the energy in each adjacent dielectric."""
    profile = res["stack_profile"]
    layers = res["profile"]
    count = len(layers)
    foils, gaps = profile["foils"], profile["spacers"]
    layer_numbers = [f["layer"] for f in foils]
    foil_colors = [colors[layers[i - 1]["winding"]] for i in layer_numbers]
    solver = AC_FIELD_MODELS[res["matrix"]["solver"]]
    _section(fig, .026, .95, f"{solver}   ·   {res['f_hz'] / 1000:g} kHz   ·   {res['drive']['label']}", pal)
    # Each column has its own units and shares the top-to-bottom PCB coordinates.
    first = max(1, int(np.ceil(count / 14)))
    ticks = np.arange(1, count + 1, first)
    for col, (left, width, heading) in enumerate([
            (.115, .16, "Current (A RMS)"), (.34, .155, "Phase (°)"),
            (.55, .155, "Foil loss (mW)"), (.78, .18, "Spacer energy (nJ)")]):
        ax = fig.add_axes([left, .19, width, .61])
        _note(fig, ax.set_title(heading, color=pal["ink"], fontsize=10, loc="left"), 10)
        ax.set_ylim(count + .55, .45)
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"L{i}  {layers[i-1]['winding']}" for i in ticks] if col == 0 else [])
        _ticks(ax, 9, pal)
        ax.tick_params(axis="y", length=0)
        ax.grid(True, axis="x", lw=.5, color=pal["rule"])
        if col == 1:
            ax.set_xlim(-195, 195)
            ax.set_xticks([-180, 0, 180])
            for f, color in zip(foils, foil_colors):
                if abs(f["I_A"]) > 1e-12:
                    ax.plot(np.angle(f["I_A"], deg=True), f["layer"], "o", ms=4, color=color)
            continue
        if col == 3:
            y = [(s["top_layer"] + s["bottom_layer"]) / 2 for s in gaps]
            ax.barh(y, [s["energy_J"] * 1e9 for s in gaps], height=.42,
                    color=pal["navy"], zorder=2)
        else:
            vals = [abs(f["I_A"]) if col == 0 else f["P_W"] * 1e3 for f in foils]
            ax.barh(layer_numbers, vals, height=.56, color=foil_colors, zorder=2)
        ax.set_xlim(left=0)
        ax.locator_params(axis="x", nbins=3)
    note = ("Spacer energy uses the axisymmetric reference field over the radial overlap."
            if res["matrix"]["solver"] in ("coupled", "plated")
            else "Magnetic energy is integrated between foils over their radial overlap.")
    _txt(fig, .026, .049, note, 9, pal["muted"])


def _acr_regions(fig, res, pal):
    """Compare the three disjoint copper regions on every active foil."""
    foils = res["stack_profile"]["foils"]
    _section(fig, .035, .95, f"Foil-region loss   ·   {res['f_hz'] / 1000:g} kHz   ·   {res['drive']['label']}", pal)
    currents = "   ·   ".join(f"{name} {_amps(current)}" for name, current in res["drive"]["currents"].items())
    _txt(fig, .035, .862, f"Signed RMS currents     {currents}", 9, pal["muted"])
    ax = fig.add_axes([.14, .23, .81, .52])
    layer_numbers = [foil["layer"] for foil in foils]
    n_layers = len(res["profile"])
    left = np.zeros(len(foils))
    fills = (pal["navy"], "#43878A", "#BC782A")
    for (zone, label), fill in zip(SHEET_ZONES.items(), fills):
        loss = np.array([foil["zone_loss_W"][zone] for foil in foils]) * 1e3
        ax.barh(layer_numbers, loss, left=left, height=.70, color=fill, label=label)
        left += loss
    step = max(1, int(np.ceil(len(layer_numbers) / 14)))
    ticks = layer_numbers[::step]
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"L{i}  {res['profile'][i-1]['winding']}" if step == 1 else f"L{i}" for i in ticks])
    ax.set_ylim(n_layers + .6, .4)
    ax.set_xlim(left=0)
    ax.set_axisbelow(True)
    ax.grid(axis="x", lw=.5, color=pal["rule"])
    _ticks(ax, 8, pal)
    _note(fig, ax.set_xlabel("Average foil loss (mW)", color=pal["ink"]), 9)
    # The native legend keeps a fixed font and fixed padding on resize,
    # covering the signed drive on shallow canvases. Use figure coordinates
    # and the same responsive text scaling as the current and layer labels.
    for x, label, fill in zip((.14, .38, .67), SHEET_ZONES.values(), fills):
        fig.patches.append(Rectangle((x, .791), .021, .024, fc=fill, ec="none",
                                     transform=fig.transFigure))
        _txt(fig, x + .029, .803, label, 9, pal["ink"], va="center")
    _txt(fig, .035, .045, "The tips project beyond the outer ring on the terminal side. Barrel heat is reported separately.",
         9, pal["muted"])


def _acr_short(fig, res, pal):
    """Terminal short test, with the current ratio computed from the same complex Z."""
    driven, shorted = res["short_ports"]
    _section(fig, .035, .95, f"{driven} driven   ·   {shorted} shorted   ·   other ports open", pal)
    solver = AC_FIELD_MODELS[res["matrix"]["solver"]]
    points = res.get("short_sweep")
    subtitle = f"{solver}   ·   1 A RMS at {driven}"
    subtitle += ("   ·   Solid = device R and L   ·   Dashed = PCB + closure R"
                 if points and "fixture_R_sweep" in res else f", zero voltage across {shorted}")
    _txt(fig, .035, .85, subtitle, 9.5, pal["muted"])
    if not points:
        fixture = res.get("fixture_short")
        if fixture:
            profile = res["fixture_profile"]
            _section(fig, .035, .71, "Top-fed PCB and Maxwell closure copper", pal)
            _txt(fig, .035, .62, "Dissipation per winding (mW) with the short applied at the fixture terminals.",
                 9.5, pal["muted"])
            rows = []
            for n, w in fixture["loss"]["windings"].items():
                copper = (w["P_foil_W"], profile["series_link_loss_W"][n], profile["terminal_feed_loss_W"][n],
                          w["P_fixture_W"], w["P_total_W"])
                rows.append((n, *(f"{p*1e3:.4g}" for p in copper)))
            height = min(.40, .095 * (len(rows) + 1))
            _table(fig, [.035, .56 - height, .925, height],
                   ("Winding", "Foils", "Link vias", "Feed vias", "Closure", "Total"), rows, pal,
                   first=.17, size=10.5)
            device_ratio = res["short"]["current_ratio"]
            fixture_ratio = fixture["short"]["current_ratio"]
            _txt(fig, .035, .092,
                 f"I({shorted}) / I({driven})   ·   device {abs(device_ratio):.5g} ∠ {np.angle(device_ratio, deg=True):+.2f}°"
                 f"   ·   PCB + closure {abs(fixture_ratio):.5g} ∠ {np.angle(fixture_ratio, deg=True):+.2f}°",
                 9, pal["muted"])
            return
        rows = [(n, "Driven" if n == driven else "Shorted" if n == shorted else "Open",
                 f"{abs(i):.5g}", f"{np.angle(i, deg=True):+.2f}" if i else "—")
                for n, i in res["short"]["currents"].items()]
        height = min(.48, .10 * (len(rows) + 1))
        _table(fig, [.045, .73 - height, .84, height],
               ("Winding", "Terminal", "|I| (A RMS)", "Phase (°)"), rows, pal,
               first=.24, size=11)
        _txt(fig, .045, .10, "Select a model with “+ sweep” and recompute for resistance and inductance versus frequency.",
             9.5, pal["muted"])
        return
    freqs = [f / 1e3 for f, _ in points]
    for left, key, factor, title in ((.085, "R_ohm", 1e3, "Input resistance (mΩ)"),
                                     (.575, "L_H", 1e9, "Input inductance (nH)")):
        ax = fig.add_axes([left, .19, .38, .50])
        ax.semilogx(freqs, [point[key] * factor for _, point in points],
                    "o-", color=pal["navy"], ms=3.3, lw=1.5, label="Device")
        if key == "R_ohm" and "fixture_R_sweep" in res:
            ax.semilogx(freqs, [r * factor for r in res["fixture_R_sweep"]],
                        "--", color=pal["warn"], lw=1.6, label="PCB + closure")
        ax.axvline(res["f_hz"] / 1e3, color=pal["muted"], ls=":", lw=1)
        _note(fig, ax.set_title(title, color=pal["ink"], fontsize=10, loc="left"), 10)
        _note(fig, ax.set_xlabel("Frequency (kHz)", fontsize=9, color=pal["ink"]), 9)
        _ticks(ax, 9, pal)
        ax.grid(True, lw=.5, color=pal["rule"])


def figure_acr(fig, res, sweep, plan, stack, colors, pal=LIGHT, view="losses"):
    """`sweep` = (frequencies in Hz, {winding: R_ac/R_dc array, or None for an
    open winding}) from the engine. v7.10.0: view "losses" puts the drive
    and the watts in each winding above the charts, view "matrix" shows the
    copper resistance matrix. A result without a drive (an ac_resistance()
    dict as it is) draws the charts alone."""
    if view in ("stack", "short", "regions") or not res.get("drive"):
        # A preceding losses/matrix table owns a resize callback that would
        # redraw its former view over a different chart on a reused Figure.
        previous = getattr(fig, "_pm_layout_cid", None)
        if previous is not None:
            fig.canvas.mpl_disconnect(previous)
            fig._pm_layout_cid = None
    if view in ("stack", "short", "regions"):
        _prep(fig, pal)
        if view == "stack":
            _acr_stack(fig, res, colors, pal)
        elif view == "regions":
            _acr_regions(fig, res, pal)
        else:
            _acr_short(fig, res, pal)
        _responsive(fig, what={"stack": "the stackup", "short": "the short-circuit results",
                               "regions": "the foil-region losses"}[view])
        return fig
    if not res.get("drive"):
        _prep(fig, pal)
        _acr_charts(fig, res, sweep, plan, stack, colors, pal)
        _responsive(fig, what="the AC charts")
        return fig

    def draw():
        _prep(fig, pal)
        if view == "matrix":
            scale = _acr_matrix(fig, res, plan, colors, pal)
        else:
            scale = _acr_losses(fig, res, sweep, plan, stack, colors, pal)
        _responsive(fig, scale=scale)

    draw()
    _follow_size(fig, draw)          # both views are tables: their rows follow the type
    return fig


# ------------------------------------------------------------------------------
# 6. CAPACITANCES
# ------------------------------------------------------------------------------
def _interface_labels(n, i, layers):
    """Keep every bar. On dense stacks avoid overlaps by omitting
    intermediate labels. The complete interface table remains in Results."""
    stride = max(1, math.ceil(n / 11))
    if i % stride:
        return ""
    return ("L%d–L%d" if n <= 10 else "%d–%d") % tuple(layers)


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

    _section(fig, 0.035, 0.925, "ADJACENT COPPER PAIRS  (pF)", pal)
    if "secondary" in role.values():
        _txt(fig, 0.315, 0.925, "Dark bars cross the P–S barrier", 9.5, pal["muted"], va="center")
    if faces:
        n = len(faces)
        ax = fig.add_axes([0.085, 0.43, 0.50, 0.41])
        top = max(f["C_pF"] for f in faces)
        for i, face in enumerate(faces):
            a, b = face["pair"]
            ax.bar(i + 0.5, face["C_pF"], width=0.80, zorder=2, color=kind_of(a, b)[2])
            if _interface_labels(n, i, face["layers"]):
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
            layers = _interface_labels(n, i, face["layers"])
            if not layers:
                continue
            _txt(strip, i + 0.5, 3.5, layers, 9 if small else 10, pal["ink"],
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
    rows = [("%s–%s %s" % (*pair, "pair" if res.get("strays") else "plates"), value, pal["navy"])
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
    _responsive(fig, what="the capacitance charts")
    return fig


def figure_q3d_layers(fig, res, colors, pal=LIGHT):
    """A Q3D layer matrix beside the toolkit estimate: every adjacent copper
    pair on the left, the capacitors between the winding terminals on the
    right (dark = Q3D, light = toolkit in both)."""
    _prep(fig, pal)
    fea, app = res["fea"], res["app"]
    faces = list(zip(fea["interfaces"], app["interfaces"]))
    dark, pale = pal["navy"], _mix(pal["navy"], pal["bg"], 0.62)
    replay = res["source"].get("origin") == "expected"       # v7.10.1
    col = "expected" if replay else "Q3D"

    _section(fig, 0.035, 0.925, "ADJACENT COPPER PAIRS  (pF)", pal)
    # the note for a replay has the room of the other one: a longer line ran into the
    # heading to its right, and the badge says whose file it is
    _txt(fig, 0.315, 0.925, ("dark = expected file     light = toolkit estimate"
                             if replay else "dark = Q3D     light = toolkit estimate"),
         9.5, pal["warn"] if replay else pal["muted"], va="center")
    if faces:
        n = len(faces)
        small = n > 8
        ax = fig.add_axes([0.085, 0.43, 0.50, 0.41])
        top = max(max(f["C_pF"], a["C_pF"]) for f, a in faces)
        for i, (f, a) in enumerate(faces):
            ax.bar(i + 0.31, f["C_pF"], width=0.36, zorder=2, color=dark)
            ax.bar(i + 0.69, a["C_pF"], width=0.36, zorder=2, color=pale)
            if a["C_pF"] and _interface_labels(n, i, f["layers"]):
                _txt(ax, i + 0.5, max(f["C_pF"], a["C_pF"]) + 0.025 * top,
                     _difference(f["C_pF"], a["C_pF"], ""), 8.5 if small else 9.5,
                     pal["ink"], "bold", ha="center", va="bottom")
        ax.set_xlim(0, n)
        ax.set_ylim(0, top * 1.16)
        ax.set_xticks([])
        ax.grid(True, axis="y", lw=0.5, color=pal["rule"])
        _note(fig, ax.set_ylabel("pF", fontsize=10, color=pal["ink"]), 10)
        _ticks(ax, 9.5, pal)
        # "expected (pF)" is wider than the margin this label has (it left the figure as
        # matplotlib 3.11 sets it): the header above says which file it is
        strip = _strip(fig, [0.085, 0.05, 0.50, 0.33], n,
                       ("layers", "windings", "%s (pF)" % ("file" if replay else col),
                        "toolkit (pF)"), pal)
        for i, (f, a) in enumerate(faces):
            layers = _interface_labels(n, i, f["layers"])
            if not layers:
                continue
            _txt(strip, i + 0.5, 3.5, layers, 9 if small else 10, pal["ink"],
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
    # v7.10.1: the room under this axis that the capacitance chart gives its own. With a
    # tenth of the height the "pF" under it left the figure in a window under about 750 px.
    bx = fig.add_axes([0.775, 0.13, 0.195, 0.67])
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
    _responsive(fig, what="the capacitance comparison")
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
    primary = res.get("primary_name") or (res.get("tolerance") or {}).get("winding", names[0])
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

    # v7.10.1: a star that stops being passive ends the sweep, and the chart says where
    ends = res.get("sweep_end_mm")
    _section(fig, 0.60, 0.925, "SENSITIVITY TO THE CENTRE-POST GAP", pal,
             None if ends is None else "to %.3f mm, where the leakage star stops being passive" % ends)
    ax = fig.add_axes([0.655, 0.17, 0.265, 0.64] if ends is None else [0.655, 0.17, 0.265, 0.60])
    if gap_curve is not None and len(gap_curve[0]) > 1:
        g, y = np.asarray(gap_curve[0], float), np.asarray(gap_curve[1], float)
        if not np.any(g == gap_mm):
            index = np.searchsorted(g, gap_mm)
            g = np.insert(g, index, gap_mm)
            y = np.insert(y, index, res["L_p_H"] * 1e6)
        ax.plot(g, y, color=pal["navy"], lw=2.2)
        if y.min() > 0 and y.max() / y.min() > 12:
            ax.set_yscale("log")
        # L changes rapidly at a small gap. Linear interpolation between
        # coarse sweep samples disagrees with the actual design calculation.
        here = float(res["L_p_H"]) * 1e6
        ax.axvline(gap_mm, color=pal["muted"], lw=1, ls=(0, (4, 3)))
        ax.plot([gap_mm], [here], "o", ms=7.5, color=pal["navy"], mec=pal["bg"], mew=1.4,
                zorder=5)
        right = gap_mm < g[0] + 0.6 * (g[-1] - g[0])
        high = here > (math.sqrt(y.max() * y.min()) if ax.get_yscale() == "log"
                       else (y.max() + y.min()) / 2)
        dx, dy = 14 if right else -14, -12 if high else 12
        label = _note(ax, ax.annotate("design gap %.3g mm\n%.3f µH" % (gap_mm, here),
                                      xy=(gap_mm, here), xytext=(dx, dy),
                                      textcoords="offset points", fontsize=10, color=pal["ink"],
                                      ha="left" if right else "right",
                                      va="top" if high else "bottom", zorder=6), 10)

        def follow(k, label=label, dx=dx, dy=dy, ground=pal["bg"]):
            # v7.10.1: the halo of this label and its distance from the point are set in
            # points. With type below 0.70 they follow it (_responsive()): at its full
            # width the halo of the second line took the lower half of the first.
            label.xyann = (dx * k, dy * k)
            label.set_path_effects([patheffects.withStroke(linewidth=3.5 * k, foreground=ground)])

        follow(1.0)
        fig._pm_follow.append(follow)
        ax.grid(True, which="major", lw=0.5, color=pal["rule"])
        _note(fig, ax.set_xlabel("centre-post gap (mm)", fontsize=10, color=pal["ink"]), 10)
        _note(fig, ax.set_ylabel("%s inductance (µH)" % primary, fontsize=10,
                                 color=pal["ink"]), 10)
        _ticks(ax, 9.5, pal)
        if k_curve is not None and len(k_curve[0]) > 1:
            twin = ax.twinx()
            # Studio passes the first matrix pair's coupling sweep.
            xk, yk = (np.asarray(data, float) for data in k_curve)
            if not np.any(xk == gap_mm):
                index = np.searchsorted(xk, gap_mm)
                xk = np.insert(xk, index, gap_mm)
                yk = np.insert(yk, index, res["k_matrix"][0][1])
            twin.plot(xk, yk, color=pal["core"], lw=1.4, ls=(0, (5, 2)))
            twin.set_zorder(ax.get_zorder() - 1)
            ax.patch.set_visible(False)
            twin.spines["right"].set_visible(True)
            twin.spines["right"].set_color(pal["rule"])
            _note(fig, twin.set_ylabel(f"{names[0]}–{names[1]} k  (dashed)", fontsize=9.5,
                                       color=pal["muted"]), 9.5)
            twin.ticklabel_format(useOffset=False, axis="y")
            _ticks(twin, 9, pal)
    else:
        ax.set_axis_off()
    _responsive(fig, what="the coupling charts")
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
