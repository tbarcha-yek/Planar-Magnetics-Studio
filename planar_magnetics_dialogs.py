"""Native analysis windows and export forms for Planar Magnetics Studio.

v7.6.0  The via check has no Slot detail tab (the cut-out corner is no longer
        a fit problem with the real core outline). AnalysisWindow takes
        `views`, a switch above the chart; DC resistance uses it for
        Current density / Potential.
v7.5.0  Presentation layout: a verdict badge and KPI tiles above each result,
        charts from planar_magnetics_visuals, and a figure canvas that always
        covers its widget (no stale row of pixels after a resize).
"""

import math
import tkinter as tk
from tkinter import font as tkfont, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

import planar_magnetics_visuals as visuals

_P = visuals.LIGHT
INK = _P["ink"]
MUTED = _P["muted"]
NAVY = _P["navy"]
PALE = _P["panel"]
LINE = _P["rule"]
PAPER = _P["bg"]
ERROR = _P["bad"]
TONES = {"ok": _P["ok"], "warn": _P["warn"], "bad": _P["bad"], "navy": _P["navy"],
         "ink": _P["ink"], "muted": _P["muted"]}


class StudioFigureCanvas(FigureCanvasTkAgg):
    """Fit the drawing to its allocated widget after Tk applies display scaling."""

    def __init__(self, figure, master):
        super().__init__(figure, master=master)
        self.get_tk_widget().configure(background=_hex(figure.get_facecolor()))
        self.get_tk_widget().bind("<Map>", self._fit_on_map, add="+")

    def resize(self, event):
        # width / dpi * dpi can land one ulp below an integer (431 px ->
        # 430.99999999999994), so Agg renders one row short of the Tk image
        # and the uncovered row keeps pixels from the previous frame. Nudge
        # the size up, and start every new size from a blank image.
        widget = self.get_tk_widget()
        widget.configure(background=_hex(self.figure.get_facecolor()))
        super().resize(event)
        dpi = self.figure.dpi
        self.figure.set_size_inches((event.width + 1e-6) / dpi,
                                    (event.height + 1e-6) / dpi, forward=False)
        photo = getattr(self, "_tkphoto", None)
        if photo is not None:
            photo.blank()

    def _fit_on_map(self, event):
        # TkAgg can update the figure DPI on Map after the last Configure.
        # In a constrained frame the widget may keep its size, leaving the
        # backing figure larger than the visible canvas until the next resize.
        widget = self.get_tk_widget()
        w, h = widget.winfo_width(), widget.winfo_height()
        fw, fh = self.figure.bbox.size
        if w > 1 and h > 1 and (abs(fw - w) > 1 or abs(fh - h) > 1):
            event.width, event.height = w, h
            self.resize(event)


def _hex(color):
    from matplotlib.colors import to_hex
    return to_hex(color)


def _toolbar(canvas, parent):
    """Matplotlib navigation toolbar on the panel colour instead of system grey."""
    bar = NavigationToolbar2Tk(canvas, parent, pack_toolbar=False)
    bar.configure(background=PALE)
    for item in bar.winfo_children():
        if isinstance(item, (tk.Label, tk.Button, tk.Checkbutton, tk.Frame)):
            item.configure(background=PALE)
    return bar


def _face(widget, size, bold=False):
    family = tkfont.nametofont("TkDefaultFont", root=widget).actual("family")
    return (family, size, "bold" if bold else "normal")


def _label(parent, text, size=10, color=INK, bg=PAPER, bold=False, **options):
    return tk.Label(parent, text=text, font=_face(parent, size, bold),
                    foreground=color, background=bg, anchor="w", **options)


def _place(window, parent, width, height, measured_height=False):
    """Size to the available desktop and center relative to the design.
    The requested size is in 96-dpi pixels and grows with display scaling,
    like the main window, so tiles and charts keep their proportions. A
    height measured from the widgets is already in device pixels."""
    ratio = parent.winfo_fpixels("1i") / 96
    if ratio >= 1.05:
        width = round(width * ratio)
        height = round(height if measured_height else height * ratio)
    sw, sh = parent.winfo_screenwidth(), parent.winfo_screenheight()
    width, height = min(width, sw - 24), min(height, sh - 86)
    x = max(0, min(sw - width - 12, parent.winfo_rootx() +
                   (parent.winfo_width() - width) // 2))
    y = max(0, min(sh - height - 70, parent.winfo_rooty() +
                   (parent.winfo_height() - height) // 2))
    window.geometry(f"{width}x{height}+{x}+{y}")


def _scroll_body(parent):
    """Scrollable form/data surface, without global mouse-wheel bindings."""
    parent.columnconfigure(0, weight=1)
    parent.rowconfigure(0, weight=1)
    viewport = tk.Canvas(parent, highlightthickness=0, bg=PAPER, width=1,
                         height=1, yscrollincrement=16)
    bar = ttk.Scrollbar(parent, orient="vertical", command=viewport.yview)
    viewport.configure(yscrollcommand=bar.set)
    viewport.grid(row=0, column=0, sticky="nsew")
    bar.grid(row=0, column=1, sticky="ns")
    content = tk.Frame(viewport, bg=PAPER)
    item = viewport.create_window((0, 0), window=content, anchor="nw")
    viewport.bind("<Configure>", lambda e: viewport.itemconfigure(item, width=e.width))
    content.bind("<Configure>", lambda _: viewport.configure(scrollregion=viewport.bbox("all")))

    def scroll(event):
        if not viewport.winfo_viewable():
            return
        widget = parent.winfo_containing(event.x_root, event.y_root)
        if widget is None or not str(widget).startswith(str(parent) + "."):
            return
        num = getattr(event, "num", None)
        if num in (4, 5):
            steps = -1 if num == 4 else 1
        else:
            delta = getattr(event, "delta", 0)
            if not delta:
                return
            steps = -int(math.copysign(max(1, abs(delta) // 120), delta))
        viewport.yview_scroll(steps, "units")

    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        parent.winfo_toplevel().bind(sequence, scroll, add="+")
    return content


def ask_export(parent, title, fields, note=None, accept_label="Choose file…"):
    """Validate in place so a correction preserves the other export inputs.

    A field is (key, caption, default, choices): a list of choices gives a
    drop-down, "text" a free-text entry, and None a number."""
    title = title.partition(" - parameters")[0]
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.configure(bg=PAPER)
    head = tk.Frame(win, bg=NAVY, padx=18, pady=13)
    head.pack(fill="x")
    _label(head, title, 16, PAPER, NAVY, True).pack(anchor="w")
    actions = tk.Frame(win, bg=PAPER, padx=16, pady=10)
    actions.pack(side="bottom", fill="x")
    error = _label(actions, "", 9, ERROR, wraplength=470, justify="left")
    error.pack(anchor="w")
    panel = tk.Frame(win, bg=PAPER)
    panel.pack(fill="both", expand=True)
    body = _scroll_body(panel)
    body.columnconfigure(1, weight=1)
    if note:
        _label(body, note, 10, MUTED, justify="left", wraplength=460).grid(
            row=0, column=0, columnspan=2, sticky="we", padx=16, pady=(13, 8))
    entries = {}
    for row, (key, caption, default, choices) in enumerate(fields, 1):
        _label(body, caption, 10, wraplength=255, justify="left").grid(
            row=row, column=0, sticky="w", padx=(16, 8), pady=4)
        if choices and choices != "text":
            entry = ttk.Combobox(body, values=choices, state="readonly", width=13)
            entry.set(default)
        else:
            entry = ttk.Entry(body, width=14)
            entry.insert(0, str(default))
        entry.grid(row=row, column=1, sticky="ew", padx=(4, 18), pady=4)
        entries[key] = entry
    if "drive" in entries:
        def update_drive(_event=None):
            voltage = entries["drive"].get() == "voltage"
            for key, active in (("V_in", voltage), ("I_load", voltage), ("I_pri", not voltage)):
                if key in entries:
                    entries[key].configure(state="normal" if active else "disabled")
        entries["drive"].bind("<<ComboboxSelected>>", update_drive)
        update_drive()

    if "nets" in entries and "sigma" in entries:
        # One net per layer builds the core as a conductor: its conductivity is fixed.
        by_layer = next(choices for key, _, _, choices in fields if key == "nets")[1]

        def update_nets(_event=None):
            entries["sigma"].configure(
                state="disabled" if entries["nets"].get() == by_layer else "normal")
        entries["nets"].bind("<<ComboboxSelected>>", update_nets)
        update_nets()

    answer = {}

    def accept(_event=None):
        values = {key: field.get().strip() for key, field in entries.items()}
        numbers = {}
        for key, caption, default, choices in fields:
            if choices == "text":
                if not any(ch.isascii() and ch.isalnum() for ch in values[key]):
                    error.configure(text=f"{caption}   ·   Enter a name with letters or digits")
                    entries[key].focus_set()
                    entries[key].selection_range(0, "end")
                    return "break"
                continue
            if choices:
                continue
            if entries[key].instate(["disabled"]):
                # The export signature still accepts all excitation fields.
                values[key] = str(default)
                continue
            try:
                v = int(values[key]) if key == "dec" else float(values[key])
                if not math.isfinite(v):
                    raise ValueError("Enter a finite number")
                if key == "dec" and not 1 <= v <= 8:
                    raise ValueError("Use a whole number from 1 to 8")
                if key == "temp" and not -75 <= v <= 250:
                    raise ValueError("Use a temperature from −75 to 250 °C")
                if key in ("margin", "sigma") and v < 0:
                    raise ValueError("Use zero or a positive value")
                if key not in ("margin", "sigma", "temp") and v <= 0:
                    raise ValueError("Use a positive value")
                if key == "s1" and v < numbers["s0"]:
                    raise ValueError("Sweep stop must be at or above sweep start")
                numbers[key] = v
            except (ValueError, OverflowError) as exc:
                detail = ("Enter a whole number" if key == "dec" else "Enter a number") if (
                    "literal" in str(exc) or "convert" in str(exc)) else str(exc)
                error.configure(text=f"{caption}   ·   {detail}")
                entries[key].focus_set()
                entries[key].selection_range(0, "end")
                return "break"
        answer.update(values)
        win.destroy()
        return "break"

    ttk.Button(actions, text=accept_label, style="Accent.TButton",
               command=accept).pack(side="right")
    ttk.Button(actions, text="Cancel", command=win.destroy).pack(side="right", padx=7)
    win.bind("<Return>", accept)
    win.bind("<Escape>", lambda _: win.destroy())
    win.update_idletasks()
    needed = body.winfo_reqheight() + head.winfo_reqheight() + actions.winfo_reqheight() + 20
    _place(win, parent, 548, max(230, needed), measured_height=True)
    win.minsize(min(415, win.winfo_screenwidth() - 24),
                min(225, win.winfo_screenheight() - 86))
    win.wait_visibility()
    win.grab_set()
    if entries:
        next(iter(entries.values())).focus_set()
    win.wait_window()
    return answer or None


def _number(value, digits=3, scale=1):
    if value is None or not math.isfinite(value):
        return "—"
    return f"{value * scale:.{digits}f}"


def _report_data(kind, result):
    """Produce unit-labelled tables from the same solve used for the plots."""
    r = result
    tables = []
    def table(title, columns, rows):
        tables.append((title, columns, list(rows)))

    if kind == "via":
        clear = r["worst_clear_mm"]
        edge, target = r["pcb_edge_clearance_mm"], r["pcb_edge_target_mm"]
        fit, fit_target = r["core_fit_clearance_mm"], r["core_fit_target_mm"]
        copper_ok = r["pcb_edge_ok"]
        copper_status = "Meets target" if copper_ok else "Below target"
        fit_status = "Meets target" if r["core_fit_ok"] else "Below target"
        metrics = [("Foreign pad to winding", "No foreign pad" if clear is None else f"{clear:.3f} mm"),
                   ("Copper to cut-out", f"{edge:.3f} mm"),
                   ("MMC core to cut-out", f"{fit:.4f} mm")]
        name, turn = r["pcb_edge_at"]
        via_winding, site, barrel = r["via_slot_at"]
        via_gap = r["via_slot_clearance_mm"]
        layers = ", ".join(f"L{i}" for i in r["minimum_layers"])
        opening = r.get("leg_opening_mm")
        table("Clearance to the outer-leg cut-outs",
              ("Geometry", "Actual (mm)", "Target (mm)", "Status", "Minimum location"),
              [("Winding copper", f"{edge:.4f}", f"{target:.4f}", copper_status,
                f"{name}, turn {turn} ({layers})"),
               ("MMC core", f"{fit:.4f}", f"{fit_target:.4f}", fit_status,
                r["core_fit_at"]),
               ("Via land", f"{via_gap:.4f}", f"{target:.4f}",
                "Meets target" if via_gap + 1e-9 >= target else "Below target",
                f"{via_winding}, site {site}, barrel {barrel}")])
        table("Outer-leg cut-outs", ("Dimension", "Value"), [
            ("Height (mm)", f"{r['slot_height_mm']:.4f}"),
            ("Leg opening (mm)", "not listed for this core" if opening is None
             else f"{opening:.4f}"),
            ("Corner radius (mm)", f"{r['slot_radius_mm']:.4f}"),
            ("Corner radius from", r.get("slot_radius_basis", "entered"))])
        table("Closest points in board coordinates", ("Point", "X (mm)", "Y (mm)"),
              ((label, f"{r[key][0]:.5f}", f"{r[key][1]:.5f}") for label, key in (
                  ("Winding copper", "pcb_edge_copper_xy"),
                  ("Cut-out edge opposite copper", "pcb_edge_slot_xy"),
                  ("MMC core", "core_fit_core_xy"),
                  ("Cut-out edge opposite core", "core_fit_slot_xy"))))
        table("Via construction", ("Populated copper layers", "Barrels per site"),
              [(r["layers"], r["barrels_per_site"])])
    elif kind == "dcr":
        metrics = [("Single-turn resistance", f"{r['R_turn'] * 1000:.4f} mΩ"),
                   ("Copper temperature", f"{r['temp_C']:g} °C")]
        table("DC resistance by winding",
              ("Winding", "Turns", "Parallel", "Turns (mΩ)", "Link vias", "Links (µΩ)", "Total (mΩ)"),
              ((n, v["turns"], v["parallel"], _number(v["R_turns"], 4, 1e3),
                v["n_link_vias"], _number(v["R_link_vias"], 2, 1e6),
                _number(v["R_total"], 4, 1e3)) for n, v in r["windings"].items()))
    elif kind == "acr":
        metrics = [("Analysis frequency", f"{r['f_hz'] / 1000:g} kHz"),
                   ("Copper skin depth", f"{r['delta_mm'] * 1000:.1f} µm"),
                   ("Porosity factor η", f"{r['eta']:.3f}")]
        table("Resistance by winding", ("Winding", "DC (mΩ)", "AC (mΩ)", "AC / DC"),
              ((n, _number(v["R_dc"], 4, 1e3), _number(v["R_ac"], 4, 1e3),
                _number(v["Fr_eff"], 4)) for n, v in r["windings"].items()))
        table("Layer MMF and AC factor", ("Layer", "Winding", "F start", "F end", "m", "AC factor"),
              ((i, v["winding"], _number(v["F0"]), _number(v["Fh"]),
                _number(v.get("m")), _number(v.get("Fr"))) for i, v in enumerate(r["profile"], 1)))
    elif kind == "cap":
        metrics = [("P–S barrier capacitance", "No barrier" if not r["has_barrier"]
                    else f"{r['C_iso_pF']:.2f} pF"),
                   ("Relative permittivity", f"{r['er']:.3g}"),
                   ("Loss tangent", f"{r['tan_d']:.4g}")]
        table("Self-capacitance with other windings floating",
              ("Winding", "Self-C (pF)", "Parallel loss R (kΩ)"),
              ((n, _number(v["C_self_pF"]), _number(v.get("R_p_ohm"), 2, .001))
               for n, v in r["self"].items()))
        pairs = r["C_pairs_pF"]
        if pairs:
            table("Winding pairs", ("Winding", "Partner", "Plate C (pF)"),
                  ((a, b, _number(c)) for (a, b), c in pairs.items()))
        if r["interfaces"]:
            table("Adjacent copper interfaces", ("Layers", "Windings", "Gap (mm)", "Area (mm²)", "C (pF)"),
                  ((f"L{v['layers'][0]} – L{v['layers'][1]}", " / ".join(v["pair"]),
                    _number(v["s_mm"], 4), _number(v["area_mm2"], 2),
                    _number(v["C_pF"])) for v in r["interfaces"]))
    elif kind == "q3d":
        fea, app = r["fea"], r["app"]

        def change(a, b):
            if not b:
                return "—"
            value = round(100 * (a / b - 1), 1)
            return "0.0 %" if value == 0 else f"{value:+.1f} %"

        def both(a, b):
            return (_number(a), _number(b), change(a, b))

        total = (sum(f["C_pF"] for f in fea["interfaces"]),
                 sum(a["C_pF"] for a in app["interfaces"]))
        metrics = [("Adjacent layers, Q3D", f"{total[0]:.1f} pF"),
                   ("Adjacent layers, toolkit", f"{total[1]:.1f} pF")]
        if "barrier" in fea["seen"]:
            metrics.append(("P–S barrier, Q3D", f"{fea['seen']['barrier']:.1f} pF"))
        table("Adjacent copper layers", ("Layers", "Turns", "Q3D (pF)", "Toolkit (pF)", "Difference"),
              [(f"L{f['layers'][0]} – L{f['layers'][1]}",
                f"{f['pair'][0]} T{f['turns'][0]} / {f['pair'][1]} T{f['turns'][1]}",
                *both(f["C_pF"], a["C_pF"])) for f, a in zip(fea["interfaces"], app["interfaces"])]
              + [("Sum", "", *both(*total))])
        heads = ("Capacitor", "Between", "Q3D (pF)", "Toolkit (pF)", "Difference")
        table("Capacitors between the winding terminals, voltage rising around each turn", heads,
              ((f["name"], " – ".join(f["nodes"]), *both(f["pF"], a["pF"]))
               for f, a in zip(fea["capacitors"], app["capacitors"])))
        table("The same with every layer at its mean voltage", heads,
              ((f["name"], " – ".join(f["nodes"]), *both(f["mean_pF"], a["mean_pF"]))
               for f, a in zip(fea["capacitors"], app["capacitors"])))

        def label(key):
            if key == "barrier":
                return "Primary to secondary barrier"
            if isinstance(key, tuple):
                return f"{key[0]} to {key[1]}, both shorted"
            return f"{key} self, others shorted and floating"
        table("Seen from outside", ("Quantity", "Q3D (pF)", "Toolkit (pF)", "Difference"),
              ((label(key), *both(value, app["seen"][key])) for key, value in fea["seen"].items()))
        only = [("Layers that are not neighbours, total", _number(fea["nonadjacent"]["total_pF"]))]
        only += [(f"     L{a} – L{b}", _number(c)) for (a, b), c in fea["nonadjacent"]["largest"]
                 if abs(c) >= 0.0005]
        if fea["core"]:
            state = "floating" if fea["core"]["treated_as"] == "floating" else "grounded"
            only.append((f"Layers to the core ({state}), total", _number(fea["core"]["total_pF"])))
            only += [(f"     L{n}", _number(c)) for n, c in sorted(
                fea["core"]["layers_pF"].items(), key=lambda item: -item[1])[:2]]
        only.append(("Layers to the reference, total", _number(fea["reference"]["total_pF"])))
        reach = fea["to_reference_pF"]
        if max(abs(c) for c in reach.values()) >= 0.0005:
            # seen from the terminals this includes the path through a floating core
            only.append(("Winding terminals to the reference, total", _number(sum(reach.values()))))
            only += [(f"     {t}", _number(c)) for t, c in reach.items()]
        table("In the Q3D matrix and not in the toolkit's estimate", ("Coupling", "pF"), only)
    elif kind == "coupling":
        names = r["names"]
        metrics = [("Primary inductance", f"{r['L_p_H'] * 1e6:.3f} µH"),
                   ("Modeled A_L at design gap", f"{r['A_L_nH']:,.1f} nH/turn²")]
        if r.get("catalog_A_L0_nH") is not None:
            metrics.append(("Catalog A_L, ungapped", f"{r['catalog_A_L0_nH']:,.1f} nH/turn²"))
        for title, matrix, scale, digits in (("Inductance matrix (µH)", r["L_H"], 1e6, 4),
                                              ("Coupling coefficients", r["k_matrix"], 1, 6)):
            if title.startswith("Coupling") and len(names) == 1:
                continue
            table(title, ("Winding", *names), ((name, *(_number(x, digits, scale) for x in row))
                  for name, row in zip(names, matrix)))
        if r["leakage_pairs_H"]:
            table("Pairwise leakage, referred to the first winding", ("Reference", "Partner", "Leakage (nH)"),
                  ((a, b, _number(x, 2, 1e9)) for (a, b), x in r["leakage_pairs_H"].items()))
    else:  # operating point
        B, B_ok = r["B_utilization"], r["B_ok"]
        comparison = "Zero-start estimate" if r["flux_basis"] == "assumed_zero" else "On-pulse peak / reference"
        state = ("Start flux needed" if r["flux_basis"] == "unknown" else "Reference unavailable")
        metrics = [("Flux swing ΔB", f"{r['dB_mT']:.1f} mT"),
                   (comparison, state if B_ok is None else f"{100 * B:.1f}%   {'Pass' if B_ok else 'Fail'}"),
                   ("AC copper + core estimate", "Unavailable" if r["P_total_W"] is None
                    else f"{r['P_total_W']:.3f} W")]
        table("Fundamental copper loss and RMS transport-current density",
              ("Winding", "RMS (A)", "1D AC (mΩ)", "Loss (W)", "J avg (A/mm²)", "J pk (A/mm²)", "J check"),
              ((n, _number(w["I_rms"]), _number(w["R_ac_ohm"], 4, 1e3), _number(w["P_cu_W"], 4),
                _number(w["J_avg_A_mm2"], 2), _number(w["J_pk_A_mm2"], 2),
                "Pass" if w["J_ok"] else "Fail") for n, w in r["windings"].items()))
        table("Magnetic and loss quantities", ("Quantity", "Result", "Unit"), [
            ("Magnetizing inductance", _number(r["L_m_H"], 3, 1e6), "µH"),
            ("On-pulse magnetizing current change", _number(r["dI_mag_A"], 4), "A"),
            ("Initial flux" + (" (assumed zero)" if r["flux_basis"] == "assumed_zero" else ""),
             _number(r["B_start_mT"], 2), "mT"),
            ("End of on-pulse flux", _number(r["B_end_mT"], 2), "mT"),
            ("Maximum |B| during on-pulse", _number(r["B_peak_mT"], 2), "mT"),
            ("Material flux reference", _number(r["B_limit_mT"], 1), "mT"),
            ("Peak current-density limit", _number(r["J_limit_A_mm2"], 2), "A/mm²"),
            ("Copper loss", _number(r["P_cu_W"], 4), "W"),
            ("Core loss", _number(r["core_loss"]["P_W"], 4), "W")])
    return metrics, tables


def _chart_only(fig, kind):
    """Move the solver's prose into a selectable tab and give charts the width."""
    notes = [text.get_text() for text in fig.texts if text.get_text()]
    for artist in fig.texts:
        artist.set_visible(False)
        artist.set_in_layout(False)
    if kind in ("cap", "coupling", "op", "q3d"):
        for axis in list(fig.axes):
            if not axis.axison and axis.texts:
                notes.extend(t.get_text() for t in axis.texts if t.get_text())
                axis.remove()
        slot = fig.add_gridspec(1, 1)[0]
        for axis in fig.axes:   # also update the coupling plot's twin y-axis
            axis.set_subplotspec(slot)
    if kind == "via":
        def fit_map(compact):
            for axis, full_title in map_titles:
                axis.set_title(axis.get_label() if compact else full_title,
                               fontsize=7.5 if compact else 9, pad=2 if compact else 5)
                axis.tick_params(left=not compact, bottom=not compact,
                                 labelleft=not compact, labelbottom=not compact)
            if compact:
                fig.subplots_adjust(left=.02, right=.98, bottom=.02, top=.87,
                                    wspace=.12, hspace=.46)
            else:
                fig.subplots_adjust(left=.07, right=.96, bottom=.08, top=.92,
                                    wspace=.32, hspace=.55)
        map_titles = [(axis, axis.get_title()) for axis in fig.axes if axis.get_visible()]
        grid = map_titles[0][0].get_subplotspec().get_gridspec()
        fit_map(False)

        def resize_map(event):
            fit_map(event.width / grid.ncols < 120 or event.height / grid.nrows < 140)
        fig.canvas.mpl_connect("resize_event", resize_map)
    if kind == "dcr":
        notes.extend(ax.get_title() for ax in fig.axes if ax.get_title())
    visuals.polish_legacy(fig)
    return "\n\n".join(notes)


class Tile(tk.Canvas):
    """One KPI: small caption, large value, one line of context, optional
    PASS/FAIL badge and a winding-colour accent. Drawn on a canvas so the
    panel has rounded corners and the value shrinks to fit a narrow window."""

    def __init__(self, parent, spec, background=PAPER):
        self._owner = parent
        self._family = tkfont.nametofont("TkDefaultFont", root=parent).actual("family")
        self._fonts = {}
        height = (self._font(8, True).metrics("linespace") + self._font(17, True).metrics(
            "linespace") + self._font(9).metrics("linespace") + 30)
        super().__init__(parent, highlightthickness=0, background=background, width=1,
                         height=height)
        self.spec = spec
        self.bind("<Configure>", self._draw)

    def _font(self, size, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(root=self._owner, family=self._family, size=size,
                                           weight="bold" if bold else "normal")
        return self._fonts[key]

    def _panel(self, x1, y1, x2, y2, r, **options):
        points = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                  x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.create_polygon(points, smooth=True, **options)

    def _draw(self, _event=None):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 30 or h < 30:
            return
        spec = self.spec
        self._panel(1, 1, w - 2, h - 2, 9, fill=PALE, outline=LINE)
        left = 15
        if spec.get("accent"):
            self.create_rectangle(1, 9, 5, h - 10, fill=spec["accent"], outline="")
        caption = self._font(8, True)
        room = w - left - 12
        if spec.get("badge"):
            text, tone = spec["badge"]
            bw = caption.measure(text) + 14
            self._panel(w - 12 - bw, 9, w - 12, 9 + caption.metrics("linespace") + 5, 5,
                        fill=TONES[tone], outline="")
            self.create_text(w - 12 - bw / 2, 9 + (caption.metrics("linespace") + 5) / 2,
                             text=text, font=caption, fill="white")
            room -= bw + 8
        self.create_text(left, 11, anchor="nw", font=caption, fill=MUTED,
                         text=self._fit(spec["label"].upper(), caption, room))
        y = 11 + caption.metrics("linespace") + 5
        for size in (17, 15, 13, 11, 10):
            value = self._font(size, True)
            if value.measure(spec["value"]) <= w - left - 10:
                break
        big = self._font(17, True).metrics("linespace")
        self.create_text(left, y + big / 2, anchor="w", text=spec["value"], font=value,
                         fill=TONES.get(spec.get("tone"), INK))
        note = self._font(9)
        self.create_text(left, y + big + 4, anchor="nw", font=note, fill=MUTED,
                         text=self._fit(spec.get("sub") or "", note, w - left - 10))

    @staticmethod
    def _fit(text, font, room):
        if font.measure(text) <= room:
            return text
        while len(text) > 1 and font.measure(text + "…") > room:
            text = text[:-1]
        return text.rstrip(" ·") + "…"


def tile_row(parent, tiles, background=PAPER):
    for child in parent.winfo_children():
        child.destroy()
    for column in range(parent.grid_size()[0]):
        parent.columnconfigure(column, weight=0, uniform="")
    for column, spec in enumerate(tiles):
        parent.columnconfigure(column, weight=1, uniform="tiles")
        Tile(parent, spec, background).grid(row=0, column=column, sticky="ew",
                                            padx=(0 if column == 0 else 5,
                                                  0 if column == len(tiles) - 1 else 5))


class AnalysisWindow(tk.Toplevel):
    """A modeless viewer whose callbacks are bound to one confirmed design.

    render(fig, values) draws the toolkit's report figure and returns the
    result dictionary: it stays the single source of the Results tables and
    of the report text. present(fig, result, values, report_fig), when given,
    draws the chart that is shown; summarize(result, values) supplies the
    KPI tiles and the verdict badge. views, a sequence of (key, label), puts
    a switch above the chart; present then also receives view=key, and the
    switch redraws from the stored result without solving again.
    """

    def __init__(self, parent, kind, title, context, fields, render,
                 present=None, summarize=None, views=None):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=PAPER)
        self.kind, self.fields, self.render = kind, fields, render
        self.present, self.summarize = present, summarize
        self.views = tuple(views or ())
        self.view = tk.StringVar(value=self.views[0][0] if self.views else "")
        self._shown = None                  # (result, values, report figure)
        self.context = context
        self.entries = {}
        self.result = None
        self.canvas = self.toolbar = None
        self.report_text = ""
        self._running = False
        _place(self, parent, 1120, 790)
        self.minsize(min(510, self.winfo_screenwidth() - 24),
                     min(420, self.winfo_screenheight() - 86))
        header = tk.Frame(self, bg=PAPER, padx=18, pady=10)
        header.pack(fill="x")
        heading = tk.Frame(header, bg=PAPER)
        heading.pack(fill="x")
        _label(heading, title, 17, NAVY, PAPER, True).pack(side="left")
        self.badge = tk.Label(heading, font=_face(self, 9, True), foreground="white",
                              background=PAPER, padx=10, pady=4)
        self.badge.pack(side="right")
        design = _label(header, context, 10, MUTED, PAPER, justify="left")
        design.pack(anchor="w", pady=(1, 0))
        header.bind("<Configure>", lambda e: design.configure(wraplength=max(e.width - 40, 180)))
        tk.Frame(self, bg=LINE, height=1).pack(fill="x")
        self.status = tk.StringVar()
        if fields:
            for key, _, default in fields:
                var = tk.StringVar(value="" if default is None else str(default))
                var.trace_add("write", lambda *_: self.status.set(
                    "Inputs changed. Select Recompute to update the displayed result."))
                self.entries[key] = var
            self.controls, self.recompute = self._input_form(self)
            self.controls.pack(fill="x")
            self.bind("<Return>", lambda _: self.compute())
        self.metric_bar = tk.Frame(self, bg=PAPER, padx=12, pady=4)
        self.metric_bar.pack(fill="x")
        footer = tk.Frame(self, bg=PAPER, padx=12, pady=5)
        footer.pack(side="bottom", fill="x")
        self.copy_button = ttk.Button(footer, text="Copy results", command=self.copy, state="disabled")
        self.copy_button.pack(side="right")
        self.status_label = _label(footer, "", 9, MUTED, textvariable=self.status, wraplength=580,
                                   justify="left")
        self.status_label.pack(side="left", fill="x", expand=True)
        footer.bind("<Configure>", lambda e: self.status_label.configure(wraplength=max(120, e.width - 160)))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(7, 2))
        self.plot_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.plot_page, text={"via": "   Layer map   ", "op": "   Overview   "}.get(
            kind, "   Plots   "))
        self.plot_host = self.plot_page
        if self.views:
            # A two-state switch inside the Plots tab: no extra tab.
            bar = tk.Frame(self.plot_page, bg=PAPER, padx=10, pady=5)
            bar.pack(side="top", fill="x")
            _label(bar, "Show", 9, MUTED).pack(side="left", padx=(0, 6))
            style = ttk.Style(self)
            style.configure("View.Toolbutton", padding=(12, 4), font=_face(self, 9, True),
                            background="#F1F4F9", foreground=NAVY)
            style.map("View.Toolbutton",
                      background=[("selected", NAVY), ("active", "#E3EBF6")],
                      foreground=[("selected", "white")])
            self.view_buttons = {}
            for key, caption in self.views:
                button = ttk.Radiobutton(bar, text=caption, value=key, variable=self.view,
                                         style="View.Toolbutton", command=self.show_view)
                button.pack(side="left", padx=(0, 2))
                self.view_buttons[key] = button
            self.plot_host = tk.Frame(self.plot_page, bg=PAPER)
            self.plot_host.pack(side="top", fill="both", expand=True)
        self.data_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.data_page, text="   Results   ")
        self.note_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.note_page, text="   Report text   ")
        result_body = _scroll_body(self.data_page)
        self.compact_metrics = tk.Frame(result_body, bg=PALE, padx=12, pady=6)
        self.data = tk.Frame(result_body, bg=PAPER)
        self.data.pack(fill="x")
        if fields:
            self.input_page = tk.Frame(self.tabs, bg=PAPER)
            compact_controls, self.compact_recompute = self._input_form(_scroll_body(self.input_page))
            compact_controls.pack(fill="x")
        notes_scroll = ttk.Scrollbar(self.note_page)
        notes_scroll.pack(side="right", fill="y")
        self.notes = tk.Text(self.note_page, wrap="word", font="TkFixedFont", bg=PAPER,
                             foreground=INK, relief="flat", padx=14, pady=12, width=1,
                             height=1, yscrollcommand=notes_scroll.set)
        self.notes.pack(fill="both", expand=True)
        self.notes.configure(state="disabled")
        notes_scroll.configure(command=self.notes.yview)
        if present is None and kind in ("coupling", "op"):
            self.tabs.select(self.data_page)
        self._compact = False
        self._compact_height = max(520, min(700, self.winfo_pixels("5.5i")))
        self.bind("<Configure>", self._fit_controls, add="+")
        self.status.set("Computing…")
        initial_render = self.after_idle(self.compute)
        # A window can be closed before Tk dispatches its first idle callback.
        def cancel_initial_render(event):
            if event.widget is self:
                self.after_cancel(initial_render)
        self.bind("<Destroy>", cancel_initial_render, add="+")

    def _fit_controls(self, event):
        """Give short windows a dedicated inputs tab and scrollable result metrics."""
        if event.widget is not self or event.height <= 1:
            return
        compact = event.height < self._compact_height
        if compact == self._compact:
            return
        self._compact = compact
        self.metric_bar.pack_forget()
        if self.fields:
            self.controls.pack_forget()
        if compact:
            self.compact_metrics.pack(before=self.data, fill="x")
            if self.fields:
                self.tabs.add(self.input_page, text="   Inputs   ")
        else:
            if self.fields:
                if self.tabs.select() == str(self.input_page):
                    self.tabs.select(self.plot_page)
                self.tabs.hide(self.input_page)
                self.controls.pack(before=self.tabs, fill="x")
            self.compact_metrics.pack_forget()
            self.metric_bar.pack(before=self.tabs, fill="x")

    def _input_form(self, parent):
        controls = tk.Frame(parent, bg=PAPER, padx=12, pady=7)
        controls.columnconfigure(0, weight=1)
        inputs = tk.Frame(controls, bg=PAPER)
        inputs.grid(row=0, column=0, sticky="ew" if len(self.fields) > 2 else "w")
        cells = []
        for key, caption, _ in self.fields:
            cell = tk.Frame(inputs, bg=PAPER)
            _label(cell, caption, 9, MUTED).pack(anchor="w")
            ttk.Entry(cell, width=8 if len(self.fields) > 2 else 16,
                      textvariable=self.entries[key]).pack(fill="x")
            cells.append(cell)
        columns = 0
        def layout(width):
            nonlocal columns
            count = max(1, min(6, len(cells), width // 124))
            if columns == count:
                return
            for i in range(max(count, columns)):
                inputs.columnconfigure(i, weight=int(i < count), uniform="fields" if i < count else "")
            columns = count
            for i, cell in enumerate(cells):
                cell.grid(row=i // count, column=i % count, sticky="ew", padx=4, pady=2)
        layout(750)
        inputs.bind("<Configure>", lambda event: layout(event.width))
        recompute = ttk.Button(controls, text="Recompute", style="Accent.TButton", command=self.compute)
        recompute.grid(row=0, column=1, padx=(10, 2), sticky="e")
        return controls, recompute

    def compute(self):
        if self._running:
            return
        values = {}
        for key, caption, default in self.fields:
            raw = self.entries[key].get().strip()
            if default is None and not raw:
                values[key] = None
                continue
            try:
                value = float(raw)
                if not math.isfinite(value):
                    raise ValueError
            except ValueError:
                self._error(f"Enter a finite number for {caption}.")
                return
            values[key] = value
        self._running = True
        self.configure(cursor="watch")
        self.status_label.configure(foreground=MUTED)
        self.status.set("Computing…")
        self.update_idletasks()
        try:
            fig = Figure(figsize=(10, 5), dpi=100, facecolor=PAPER,
                         layout=None if self.kind == "via" else "constrained")
            result = self.render(fig, values)
            notes = _chart_only(fig, self.kind)
            metrics, tables = _report_data(self.kind, result)
            if self.kind == "acr":
                risks = [f"{name}: {w['circulating_risk']}" for name, w in result["windings"].items()
                         if w.get("circulating_risk")]
                if risks:
                    notes += "\n\n" + "\n".join(risks)
            summary = self.summarize(result, values) if self.summarize else None
            self._shown = (result, values, fig)
            if self.present is not None:
                fig = self._presented(result, values, fig)
            self._install(fig, metrics, tables, notes, values, summary)
            if self.kind == "via":
                for metric, ok in ((1, result["pcb_edge_ok"]),
                                   (2, result["core_fit_ok"])):
                    if not ok:
                        for labels in self.metric_values:
                            labels[metric].configure(foreground=ERROR)
            self.result = result
            if self.kind == "via":
                name, turn = result["pcb_edge_at"]
                edge = result["pcb_edge_clearance_mm"]
                target = result["pcb_edge_target_mm"]
                warnings = []
                if not result["pcb_edge_ok"]:
                    warnings.append(f"{name} turn {turn} falls below the copper setback target "
                                    f"({edge:.3f} / {target:.3f} mm).")
                if not result["core_fit_ok"]:
                    warnings.append("MMC core clearance falls below its target.")
                self.status.set(" ".join(warnings) if warnings else
                                "Solid via lands bond to the layer. Dotted lands pass through. "
                                "The diamond marks minimum copper setback.")
                self.status_label.configure(foreground=ERROR if warnings else MUTED)
            elif self.kind == "op":
                self.status.set(result["flux_note"] + " Copper loss uses simultaneous fundamental RMS currents.")
            elif self.kind == "q3d":
                source, fea = result["source"], result["fea"]
                assumed = source["unit_from"] in ("assumed", "fitted")
                self.status.set(
                    "%s  ·  %d nets, %s form, values in %s%s%s" % (
                        source["file"], source["nets"], source["form"], source["unit"],
                        {"assumed": " (assumed: the file does not state the unit)",
                         "fitted": " (not stated in the file: the unit that fits the "
                                   "toolkit's estimate)"}.get(source["unit_from"], ""),
                        "" if not fea["core"] else "  ·  core %s" % (
                            "left floating" if fea["core"]["treated_as"] == "floating"
                            else "taken as grounded")))
                self.status_label.configure(foreground=ERROR if assumed else MUTED)
            else:
                self.status.set("Results updated." if self.fields else "")
        except (ValueError, RuntimeError, ArithmeticError, ImportError) as exc:
            self._error(str(exc))
        finally:
            self.configure(cursor="")
            self._running = False

    def _presented(self, result, values, report):
        """The chart that is shown, for the selected view when there is a switch."""
        shown = Figure(figsize=(10.9, 4.0), dpi=100, facecolor=PAPER)
        if self.views:
            self.present(shown, result, values, report, view=self.view.get())
        else:
            self.present(shown, result, values, report)
        return shown

    def show_view(self):
        """Redraw the Plots tab for the selected view from the stored solve."""
        if self._shown is None or self.present is None or self._running:
            return
        try:
            fig = self._presented(*self._shown)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self._error(str(exc))
            return
        self._mount(fig)

    def _mount(self, fig):
        for child in self.plot_host.winfo_children():
            child.destroy()
        self.canvas = StudioFigureCanvas(fig, master=self.plot_host)
        self.toolbar = _toolbar(self.canvas, self.plot_host)
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.draw_idle()

    def _error(self, message):
        self.status_label.configure(foreground=ERROR)
        retained = " Displaying the previous result." if self.result is not None else ""
        self.status.set(message + retained)

    def _install(self, fig, metrics, tables, notes, values, summary=None):
        for box in (self.metric_bar, self.compact_metrics, self.data):
            for child in box.winfo_children():
                child.destroy()
        badge = summary.get("badge") if summary else None
        self.badge.configure(text=badge[0] if badge else "",
                             background=TONES[badge[1]] if badge else PAPER)
        self.metric_values = []
        if summary:
            tile_row(self.metric_bar, summary["tiles"])
        for bar in (self.compact_metrics,) if summary else (self.metric_bar, self.compact_metrics):
            labels = []
            for col, (caption, val) in enumerate(metrics):
                bar.columnconfigure(col, weight=1, uniform="metrics")
                cell = tk.Frame(bar, bg=PALE)
                cell.grid(row=0, column=col, sticky="w", padx=5)
                _label(cell, caption, 9, MUTED, PALE).pack(anchor="w")
                color = ERROR if val.endswith(("Fail", "Below target")) else NAVY
                value_label = _label(cell, val, 15, color, PALE, True)
                value_label.pack(anchor="w")
                labels.append(value_label)
            self.metric_values.append(labels)

        inputs = [f"{cap}\t{values[key]:g}" if values[key] is not None else f"{cap}\tUnspecified"
                  for key, cap, _ in self.fields]
        text = [self.title(), self.context, "", *inputs,
                "", *(f"{label}\t{value}" for label, value in metrics)]
        for title, columns, rows in tables:
            _label(self.data, title, 11, INK, bold=True).pack(anchor="w", padx=12, pady=(12, 4))
            frame = tk.Frame(self.data, bg=PAPER)
            frame.pack(fill="x", padx=12, pady=(0, 3))
            identifiers = tuple(str(i) for i in range(len(columns)))
            tree = ttk.Treeview(frame, columns=identifiers, show="headings", selectmode="browse",
                                height=max(1, len(rows)))
            tree.tag_configure("alternate", background=PALE)
            for j, (ident, caption) in enumerate(zip(identifiers, columns)):
                align = "w" if j == 0 else "center"
                width = max(65, len(caption) * 8 + 15)
                if j == 0 and len(columns) <= 3:
                    width = max(140, width)
                tree.heading(ident, text=caption, anchor=align)
                tree.column(ident, width=width, minwidth=width, anchor=align)
            for i, row in enumerate(rows):
                tree.insert("", "end", values=row, tags=("alternate",) if i % 2 else ())
            tree.pack(fill="x")
            scrollbar = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            def xscroll(first, last, bar=scrollbar):
                bar.set(first, last)
                needed = float(first) > 0 or float(last) < 1
                if needed != bool(bar.winfo_manager()):
                    if needed:
                        bar.pack(fill="x")
                    else:
                        bar.pack_forget()
            tree.configure(xscrollcommand=xscroll)
            text.extend(["", title, "\t".join(columns), *("\t".join(map(str, row)) for row in rows)])
        text.extend(["", notes])
        self.report_text = "\n".join(text)
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", notes.strip())
        self.notes.configure(state="disabled")
        self._mount(fig)
        self.copy_button.configure(state="normal")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.report_text)
        self.status_label.configure(foreground=MUTED)
        self.status.set("Results copied as tab-separated text.")
