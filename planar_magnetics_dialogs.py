"""Native analysis windows and export forms for Planar Magnetics Studio.

v7.10.1 Operating point: currents that do not fit the volt-seconds stand first
        in the status line and the Results, the DC part of each current is
        shown with its sign, and the share of the AC current inside the
        harmonic sum has its own row. Copy after a refused input says that
        the values belong to the earlier inputs, in the clipboard and on the
        status line. A verdict too long to stand beside the title takes the
        line below it (the via check at 510 px).
v7.10.0 AC resistance has two views, Winding losses and R matrix. A view can
        bring its own KPI tiles (summarize() returns them under "views"),
        so what belongs to one drive is not shown beside a matrix that no
        drive changes. Results and the copied report carry the drive, the
        watts in each winding and the full matrix with more digits.
v7.6.0  The via check has no Slot detail tab (the cut-out corner is no longer
        a fit problem with the real core outline). AnalysisWindow takes
        `views`, a switch above the chart; DC resistance uses it for
        Current density / Potential.
v7.5.0  Presentation layout: a verdict badge and KPI tiles above each result,
        charts from planar_magnetics_visuals, and a figure canvas that always
        covers its widget (no stale row of pixels after a resize).
"""

from concurrent.futures import Future
import math
from threading import Event, Thread
import tkinter as tk
from tkinter import font as tkfont, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

import planar_magnetics_visuals as visuals
import planar_magnetics_help as guide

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
    drop-down, "text" a free-text entry, and None a number. The Maxwell
    export can supply notes keyed by its winding-terminal choice."""
    title = title.partition(" - parameters")[0]
    topic = {"Maxwell Eddy Current export": "eddy",
             "Maxwell external foil circuit": "foil_circuit",
             "Maxwell Eddy Current comparison": "eddy",
             "Maxwell magnetostatic export": "magnetostatic",
             "LTspice export": "ltspice",
             "Field inductance": "coupling",
             "Q3D export": "q3d_export",
             "Read Q3D layer matrix": "q3d"}.get(title, "export")
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.configure(bg=PAPER)
    head = tk.Frame(win, bg=NAVY, padx=18, pady=13)
    head.pack(fill="x")
    guide.button(head, topic, full=True).pack(side="right")
    guide.bind_help(win, topic)
    heading = _label(head, title, 16, PAPER, NAVY, True, justify="left")
    heading.pack(side="left", fill="x", expand=True, padx=(0, 8))
    heading.bind("<Configure>", lambda e: heading.configure(wraplength=max(1, e.width - 5)))
    actions = tk.Frame(win, bg=PAPER, padx=16, pady=10)
    actions.pack(side="bottom", fill="x")
    error = _label(actions, "", 9, ERROR, wraplength=470, justify="left")
    error.pack(fill="x")
    error.bind("<Configure>", lambda e: error.configure(wraplength=max(1, e.width - 5)))
    panel = tk.Frame(win, bg=PAPER)
    panel.pack(fill="both", expand=True)
    body = _scroll_body(panel)
    body.columnconfigure(1, weight=1)

    def reveal(event):
        # Tab traversal and in-place validation may focus a field below the fold.
        viewport = body.master
        field = event.widget
        top = field.winfo_y()
        if (top < viewport.canvasy(0) or
                top + field.winfo_height() > viewport.canvasy(viewport.winfo_height())):
            viewport.yview_moveto(max(0, top - 48) / max(1, body.winfo_height()))

    if note:
        note_label = _label(body, "" if isinstance(note, dict) else note, 10, MUTED,
                            justify="left", wraplength=460)
        note_label.grid(row=0, column=0, columnspan=2, sticky="we", padx=16, pady=(13, 8))
    entries = {}
    labels = {}
    # Size for the longest choice, even if the initial selection is short.
    entry_width = 130
    for key, caption, default, choices in fields:
        labels[key] = _label(body, caption, 10, wraplength=255, justify="left")
        if choices and choices != "text":
            entry = ttk.Combobox(body, values=choices, state="readonly", width=1)
            entry.set(default)
            face = tkfont.Font(root=win, font=entry.cget("font"))
            entry_width = max(entry_width, max(map(face.measure, choices)) + 30)
        else:
            entry = ttk.Entry(body, width=1)
            entry.insert(0, str(default))
        entry.bind("<FocusIn>", reveal, add="+")
        entries[key] = entry

    hidden = set()
    layout_width = 530

    def layout(width):
        nonlocal layout_width
        layout_width = width
        if note:
            note_label.configure(wraplength=max(1, width - 38))
        # Give controls a full row when even a wrapped caption would crowd them.
        stacked = width < entry_width + 205
        margin = min(16, max(4, (width - entry_width) // 2)) if stacked else 16
        caption_width = width - 38 if stacked else min(width // 2, width - entry_width - 52)
        for row, (key, entry) in enumerate(entries.items(), 1):
            if key in hidden:
                labels[key].grid_remove()
                entry.grid_remove()
                continue
            labels[key].configure(wraplength=max(1, caption_width))
            if stacked:
                labels[key].grid(row=2 * row, column=0, columnspan=2, sticky="w",
                                 padx=margin, pady=(6, 1))
                entry.grid(row=2 * row + 1, column=0, columnspan=2, sticky="ew", padx=margin, pady=2)
            else:
                labels[key].grid(row=row, column=0, columnspan=1, sticky="w", padx=(16, 8), pady=4)
                entry.grid(row=row, column=1, columnspan=1, sticky="ew", padx=(4, 18), pady=4)

    body.bind("<Configure>", lambda e: layout(e.width) if e.width != layout_width else None, add="+")
    if "drive" in entries:
        def update_drive(_event=None):
            pad = ("terminals" in entries and entries["terminals"].current() > 0)
            voltage = entries["drive"].get() == "voltage"
            for key, active in (("drive", not pad), ("s0", not pad), ("s1", not pad), ("ds", not pad),
                                ("V_in", not pad and voltage), ("I_load", not pad and voltage),
                                ("I_pri", not pad and not voltage), ("short_pair", pad), ("I_short", pad),
                                ("pad_contacts", pad)):
                if key in entries:
                    widget = entries[key]
                    state = "readonly" if isinstance(widget, ttk.Combobox) else "normal"
                    widget.configure(state=state if active else "disabled")
                    # Keep the classic drive's inactive numeric fields visible; remove
                    # whole-mode options when that option would be ignored on export.
                    visible = pad == (key in ("short_pair", "I_short", "pad_contacts"))
                    if visible:
                        hidden.discard(key)
                    else:
                        hidden.add(key)
            layout(layout_width)
            if isinstance(note, dict):
                note_label.configure(text=note[entries["terminals"].get()])
        entries["drive"].bind("<<ComboboxSelected>>", update_drive)
        if "terminals" in entries:
            entries["terminals"].bind("<<ComboboxSelected>>", update_drive)
        update_drive()
    else:
        layout(layout_width)

    if "inductance" in entries and "field_f" in entries:
        from planar_magnetics_inductance_ui import LOW, STATIC

        def update_inductance(_event=None):
            choice = entries["inductance"].get()
            entries["field_f"].configure(state="disabled" if choice in (STATIC, LOW) else "normal")
            entries["field_mesh"].configure(state="disabled" if choice == STATIC else "readonly")
            if "leak" in entries:
                entries["leak"].configure(state="readonly" if choice == STATIC else "disabled")
        entries["inductance"].bind("<<ComboboxSelected>>", update_inductance)
        update_inductance()

    if "nets" in entries and "sigma" in entries:
        # One net per layer builds the core as a conductor: its conductivity is fixed.
        by_layer = next(choices for key, _, _, choices in fields if key == "nets")[1]

        def update_nets(_event=None):
            no_core = "inc" in entries and entries["inc"].get() == "no"
            fixed = no_core or entries["nets"].get() == by_layer
            entries["sigma"].configure(state="disabled" if fixed else "normal")
        entries["nets"].bind("<<ComboboxSelected>>", update_nets)
        if "inc" in entries:
            entries["inc"].bind("<<ComboboxSelected>>", update_nets)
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
    ttk.Button(actions, text="Cancel", width=-6, command=win.destroy).pack(side="right", padx=7)
    win.bind("<Return>", accept)
    win.bind("<Escape>", lambda _: win.destroy())
    # Measure wrapping at the actual opening width, including the display scale.
    _place(win, parent, 548, 400)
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


def _coupled_core_description(model):
    """Use the actual field solve rather than guessing from the entered gap."""
    if model.get("mu_r") == 1.:
        return "Air core · axisymmetric return"
    if model["core_3d"]:
        if "current-dependent" in model.get("net_mmf", ""):
            return "3D core · current-dependent mean return · high-permeability ferrite"
        return "3D core and air · high-permeability ferrite"
    return "Axisymmetric fallback · 3D return requires matching ferrite halves"


def _report_data(kind, result):
    """Produce unit-labelled tables from the same solve used for the plots."""
    r = result
    tables = []
    def table(title, columns, rows):
        tables.append((title, columns, list(rows)))

    if kind == "via":
        edge, target = r["pcb_edge_clearance_mm"], r["pcb_edge_target_mm"]
        fit, fit_target = r["core_fit_clearance_mm"], r["core_fit_target_mm"]
        copper_ok = r["pcb_edge_ok"]
        copper_status = "Meets target" if copper_ok else "Below target"
        fit_status = "Meets target" if r["core_fit_ok"] else "Below target"
        spacing = r["copper_spacing_mm"]
        other = r["via_other_clear_mm"]
        metrics = [("Via land to another winding", "None" if other is None else f"{other:.3f} mm"),
                   ("Copper to cut-out", f"{edge:.3f} mm"),
                   ("MMC core to cut-out", f"{fit:.4f} mm")]
        name, turn = r["pcb_edge_at"]
        via_winding, site, barrel = r["via_slot_at"]
        via_gap = r["via_slot_clearance_mm"]
        layers = ", ".join(f"L{i}" for i in r["minimum_layers"])
        opening = r.get("leg_opening_mm")
        routed = r.get("core_fit_routed_mm")
        table("Clearance to the outer-leg cut-outs",
              ("Geometry", "Actual (mm)", "Target (mm)", "Status", "Minimum location"),
              [("Winding copper", f"{edge:.4f}", f"{target:.4f}", copper_status,
                f"{name}, turn {turn} ({layers})"),
               ("MMC core", f"{fit:.4f}", f"{fit_target:.4f}", fit_status,
                r["core_fit_at"])]
              # v7.10.1: the junction of leg-tip flat and window arc as a cutter leaves it
              + ([(f"MMC core, routed with an R{r['slot_radius_mm']:.2f} cutter", f"{routed:.4f}", "—",
                   "Clear" if routed > 0 else "Touches", r["core_fit_routed_at"])]
                 if routed is not None else [])
              + [("Via land", f"{via_gap:.4f}", f"{target:.4f}",
                  "Meets target" if via_gap + 1e-9 >= target else "Below target",
                  f"{via_winding}, site {site}, barrel {barrel}")])
        lands = []
        for which, label in (("other", "Another winding (isolation)"),
                             ("same", "Another turn of its own winding")):
            gap = r["via_%s_clear_mm" % which]
            if gap is None:
                lands.append((label, "—", f"{spacing:.4f}", "No such land", "—"))
                continue
            sw, k, _, wn, j = r["via_%s_at" % which]
            lands.append((label, f"{gap:.4f}", f"{spacing:.4f}",
                          "Meets target" if r["via_%s_ok" % which] else "Below target",
                          f"{sw} via {k} beside {wn} turn {j}"))
        table("Via lands beside copper they are not bonded to",
              ("Separates the land from", "Actual (mm)", "Copper spacing (mm)", "Status",
               "Minimum location"), lands)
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
        drive, matrix = r["drive"], r["matrix"]
        solver = matrix.get("solver")
        coupled = solver in visuals.AC_FIELD_MODELS
        model_name = visuals.AC_FIELD_MODELS.get(solver)
        metrics = [("Analysis frequency", f"{r['f_hz'] / 1000:g} kHz"),
                   ("Copper skin depth", f"{r['delta_mm'] * 1000:.1f} µm")]
        if coupled:
            metrics.append(("Winding-loss model", model_name))
        else:
            metrics.append(("Porosity factor η", f"{r['eta']:.3f}"))
        back = r.get("mmf_return")
        if back and abs(r.get("net_MMF", 0.0)) > 1e-9:
            metrics.append(("Net MMF returned at the joint", f"{100 * back['joint_share']:.0f} %"))
        # v7.10.0: the signed current and the watts stand beside every effective
        # resistance, and the matrix that holds every drive follows with its units.
        table(f"Winding losses: {drive['label'][0].lower()}{drive['label'][1:]}",
              ("Winding", "I (A)", "R dc (mΩ)", "Cu loss (mW)", "R eff (mΩ)", "R eff / R dc"),
              [(n, f"{drive['currents'][n]:+.6f}" if drive["currents"][n] else "0",
                _number(v["R_dc"], 4, 1e3), _number(v["P_cu_W"], 4, 1e3),
                _number(v["R_ac"], 4, 1e3), _number(v["Fr_eff"], 4))
               for n, v in r["windings"].items()]
              + [("Total", "", "", _number(drive["P_W"], 4, 1e3), "", "")])
        net = drive["net_At"]
        model = matrix["model_parts"]
        # short cells: a narrow window cuts a long one off without a sign
        facts = [("Drive", f"{drive['label']}, one sine"),
                 ("Frequency (kHz)", f"{r['f_hz'] / 1000:g}"),
                 ("Copper temperature (°C)", f"{r['temp_C']:g}"),
                 ("Sign of a current", "signed RMS, positive entering at IN"),
                 ("Net ampere-turns (A·turn)", "0" if not net else f"{net:+.6g}"),
                 ("Total copper loss (mW)", _number(drive["P_W"], 4, 1e3)),
                 ("The same from the matrix, I′RI (mW)", _number(drive["P_matrix_W"], 4, 1e3)),
                 ("Model", model["kind"]),
                 ("Model, net MMF", model["net_mmf"]),
                 ("Model, gap fringing", model["gap_fringing"])]
        if matrix.get("model_warning"):
            facts.insert(0, ("Model caution", matrix["model_warning"]))
        if matrix.get("mesh"):
            facts.extend([("Resolution", matrix["mesh"].capitalize()),
                          ("Main matrix terminals", "Device, excluding external feeds")])
        if model.get("core_3d"):
            facts.extend([("Post separation (µm)", f"{1000*model['post_gap_mm']:.6g}"),
                          ("Return leg separation (µm)", f"{1000*model['leg_gap_mm']:.6g}")])
        sheet_solver = solver in ("horseshoe", "coupled", "plated")
        if solver == "2d" or sheet_solver:
            mesh_label = "Sheet grid (x × y nodes)" if sheet_solver else "Field mesh (radial × axial cells)"
            facts.extend([(mesh_label, " × ".join(map(str, matrix["mesh_shape"]))),
                          ("Core model", "Lossless linear ferrite, µr = %g" % model["mu_r"]),
                          ("Core mating", model["mating"])])
        if coupled:
            facts.append(("Parallel foils", "Solved with individual via paths" if sheet_solver
                          else "Coupled foil currents with resistive via taps"))
            if sheet_solver:
                facts.extend([("Slits and landing pads", model["contacts"]),
                              ("Vertical current paths", model["barrels"]),
                              ("Foil region coordinates", "Local +y points toward the winding terminals"),
                              ("Opposite / facing / tips", "y < 0 / 0 to outer ring radius / beyond that radius")])
                if solver in ("coupled", "plated"):
                    facts.extend([("Magnetic return", _coupled_core_description(model)),
                                  ("Foil currents", "In-plane and thickness modes solved together"),
                                  ("Spacer energy", "Axisymmetric reference field")])
                    if "P_z_W" in drive:
                        modes = model.get("transverse_modes")
                        if modes:
                            lo, hi = min(modes), max(modes)
                            facts.append(("Transverse modes per foil", str(lo) if lo == hi else f"{lo}–{hi}"))
                        facts.extend([("Foil Jz loss (µW)", f"{drive['P_z_W'] * 1e6:.6g}"),
                                      ("Foil Jz accounting", "Included in foil heat. Excludes vias and leads."),
                                      ("Foil Jz resolution", "Mesh sensitive near edges. Check both meshes.")])
                        for name, winding in r["windings"].items():
                            facts.append((f"{name} foil Jz loss (µW)", f"{winding['P_z_W'] * 1e6:.6g}"))
                else:
                    facts.append(("Axisymmetric excess foil heat", "Half assigned to each annular half"))
            else:
                facts.append(("Slits and landing pads", "DC path correction only"))
        if back:            # every matrix entry is a drive with a net MMF, so the share belongs to it
            facts.append(("Net MMF returned at the joint (%)", f"{100 * back['joint_share']:.0f}"))
        table("Drive and model", ("Quantity", "Value"), facts)
        names = matrix["names"]
        def port_table(title, array, scale, decimals):
            table(title, ("Winding", *names),
                  ((name, *(_number(round(x * scale, decimals) + 0.0, decimals) for x in row))
                   for name, row in zip(names, array)))

        port_table("Copper resistance matrix (mΩ)", matrix["R_ohm"], 1e3, 6)
        if "L_field_H" in matrix:
            # Preserve enough digits to reconstruct small short-circuit leakage.
            port_table("Device inductance matrix (µH)", matrix["L_field_H"], 1e6, 9)
            if "maxwell_top_board" in matrix:
                pcb = matrix["maxwell_top_board"]
                port_table("Top-fed PCB resistance matrix, excluding fixture (mΩ)", pcb["R_ohm"], 1e3, 6)
                port_table("Top-fed PCB inductance matrix, excluding fixture (µH)", pcb["L_field_H"], 1e6, 9)
        table("This drive from the matrix", ("Term", "mW"),
              [(f"{who[0]} diagonal" if len(who) == 1 else f"{who[0]} × {who[1]} pair",
                _number(round(watts * 1e3, 4) + 0.0, 4)) for who, watts in drive["terms"]]
              + [("Total", _number(drive["P_matrix_W"], 4, 1e3))])
        if coupled:
            sheets = []
            for i, sheet in enumerate(r["profile"], 1):
                if sheet["turn"] is None:
                    sheets.append((i, "Blank", "—", "—", "—", "—"))
                    continue
                current = complex(sheet["I_real"], sheet["I_imag"])
                phase = math.degrees(math.atan2(current.imag, current.real)) if abs(current) > 1e-12 else None
                sheets.append((i, sheet["winding"], sheet["turn"], _number(abs(current), 5),
                               _number(phase, 2), _number(sheet["P_foil_W"], 5, 1e3)))
            table("Foil currents and copper loss, excluding link vias",
                  ("Layer", "Winding", "Turn", "|I| RMS (A)", "Phase (°)", "Foil loss (mW)"), sheets)
            profile = r.get("stack_profile")
            if profile:
                table("Copper loss reconciliation", ("Contribution", "Loss (mW)"),
                      [("All foils", _number(sum(item["P_W"] for item in profile["foils"]), 5, 1e3)),
                       *((f"{n} link vias", _number(watts, 5, 1e3))
                         for n, watts in profile["link_loss_W"].items()),
                       ("Total winding copper", _number(profile["P_W"], 5, 1e3))])
                if "sheet_zones_ohm" in matrix:
                    profiles = [(drive["label"], profile)]
                    if r.get("fixture_profile"):
                        driven, shorted = r["short_ports"]
                        profiles.append((f"fixture short, {driven} at 1 A RMS, {shorted} shorted",
                                         r["fixture_profile"]))
                    for label, evaluated in profiles:
                        foil_rows = evaluated["foils"]
                        rows = []
                        for foil in foil_rows:
                            layer = foil["layer"]
                            sheet = r["profile"][layer - 1]
                            values = [foil["zone_loss_W"][key] for key in visuals.SHEET_ZONES]
                            rows.append((f"L{layer}", sheet["winding"], *(_number(v, 5, 1e3) for v in values),
                                         _number(foil["P_W"], 5, 1e3)))
                        table(f"Foil-region loss (mW), {label}",
                              ("Layer", "Winding", *visuals.SHEET_ZONES.values(), "Whole foil"), rows)
                        if foil_rows and "P_z_W" in foil_rows[0]:
                            table(f"Foil Jz loss by layer, {label}",
                                  ("Layer", "Winding", "Whole foil (µW)", "Included Jz (µW)"),
                                  [(f"L{foil['layer']}", r["profile"][foil["layer"]-1]["winding"],
                                    _number(foil["P_W"], 5, 1e6), _number(foil["P_z_W"], 6, 1e6))
                                   for foil in foil_rows])
                        if foil_rows and "mirror_minus" in foil_rows[0]["zone_loss_W"]:
                            table(f"Overlapping foil samples (µW), {label}; local x = 5 to 6 mm",
                                  ("Layer", "Winding", "y = −4 to −3 mm", "y = +3 to +4 mm"),
                                  [(f"L{foil['layer']}", r["profile"][foil["layer"]-1]["winding"],
                                    _number(foil["zone_loss_W"]["mirror_minus"], 4, 1e6),
                                    _number(foil["zone_loss_W"]["mirror_plus"], 4, 1e6))
                                   for foil in foil_rows])
                if profile["spacers"]:
                    table("Cycle-average magnetic energy between foils in their radial overlap",
                          ("From layer", "To layer", "Spacing (mm)", "Energy (nJ)"),
                          [(f"L{s['top_layer']}", f"L{s['bottom_layer']}", _number(s["thickness_mm"], 4),
                            _number(s["energy_J"], 5, 1e9))
                           for s in profile["spacers"]]
                          + [("Total between foils", "", "", _number(profile["spacer_energy_J"], 5, 1e9))])
            sweep = r.get("sweep")
            if sweep and len(sweep["f_hz"]) > 1:
                table(f"{model_name} sweep, effective AC to DC resistance ratio",
                      ("Frequency (kHz)", *names),
                      [(_number(f, 3, .001), *(_number(sweep["Fr_eff"][name][i], 5)
                        if sweep["Fr_eff"][name] is not None else "—" for name in names))
                       for i, f in enumerate(sweep["f_hz"])])
            if r.get("short"):
                driven, shorted = r["short_ports"]
                points = r.get("short_sweep", [(r["f_hz"], r["short"])])
                table(f"{driven} input, {shorted} shorted, other windings open",
                      ("Frequency (kHz)", "Device R (mΩ)", "Device L (nH)", "|Is / Id|", "Phase (°)"),
                      [(_number(f, 3, .001), _number(v["R_ohm"], 6, 1e3),
                        _number(v["L_H"], 5, 1e9), _number(abs(v["current_ratio"]), 6),
                        _number(math.degrees(math.atan2(v["current_ratio"].imag,
                                                       v["current_ratio"].real)), 3)
                        if abs(v["current_ratio"]) > 0 else "—")
                       for f, v in points])
                fixture = r.get("fixture_short")
                if fixture:
                    profile = r["fixture_profile"]
                    rows = []
                    for n, w in fixture["loss"]["windings"].items():
                        values = (w["P_foil_W"], profile["series_link_loss_W"][n],
                                  profile["terminal_feed_loss_W"][n], w["P_arc_W"],
                                  w["P_pins_W"], w["P_total_W"])
                        rows.append((n, *(_number(v, 5, 1e3) for v in values)))
                    table(f"Top-fed PCB and closure copper loss at {r['f_hz']/1e3:g} kHz, 1 A RMS on {driven} (mW)",
                          ("Winding", "Foils", "Link vias", "Feed vias", "Closure arc", "Upper pins", "Total"),
                          rows)
                    ratio = fixture["short"]["current_ratio"]
                    table("Fixture-terminal short, 1 A RMS at the driven winding",
                          ("Quantity", "Value"),
                          [("Top-fed PCB copper loss (mW)", _number(fixture["loss"]["P_pcb_W"], 6, 1e3)),
                           ("Closure copper loss (mW)", _number(fixture["loss"]["P_fixture_W"], 6, 1e3)),
                           (f"PCB + closure R, referred to {driven} (mΩ)",
                            _number(fixture["short"]["R_ohm"], 6, 1e3)),
                           (f"Current ratio |I({shorted}) / I({driven})|", _number(abs(ratio), 6)),
                           ("Ratio phase (degrees)", _number(math.degrees(math.atan2(ratio.imag, ratio.real)), 5)
                            if abs(ratio) else "—")])
                    table("Individual foils with the short applied at the fixture terminals",
                          ("Layer", "Winding", "Turn", "|I| (A RMS)", "Phase (°)", "Foil loss (mW)"),
                          [(f"L{v['layer']}", r["profile"][v["layer"]-1]["winding"],
                            str(r["profile"][v["layer"]-1]["turn"]), _number(abs(v["I_A"]), 6),
                            _number(math.degrees(math.atan2(v["I_A"].imag, v["I_A"].real)), 3)
                            if abs(v["I_A"]) > 1e-12 else "—", _number(v["P_W"], 6, 1e3))
                           for v in profile["foils"]])
                    if "fixture_R_sweep" in r:
                        table("Top-fed PCB + closure resistance sweep, referred to " + driven,
                              ("Frequency (kHz)", "R in (mΩ)"),
                              [(_number(f, 3, .001), _number(value, 6, 1e3))
                               for (f, _), value in zip(points, r["fixture_R_sweep"])])
        else:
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
            table("Winding pairs", ("Winding", "Partner",
                                    "C (pF)" if r.get("strays") else "Plate C (pF)"),
                  ((a, b, _number(c)) for (a, b), c in pairs.items()))
        if r["interfaces"]:
            table("Adjacent copper interfaces", ("Layers", "Windings", "Gap (mm)", "Area (mm²)", "C (pF)"),
                  ((f"L{v['layers'][0]} – L{v['layers'][1]}", " / ".join(v["pair"]),
                    _number(v["s_mm"], 4), _number(v["area_mm2"], 2),
                    _number(v["C_pF"])) for v in r["interfaces"]))
        strays, plates = r.get("strays"), r.get("plates_only")
        if strays:
            beside = [(f"L{v['layers'][0]} – L{v['layers'][1]}, one layer between",
                       " / ".join(v["pair"]), _number(v["s_mm"], 4), _number(v["C_pF"]))
                      for v in strays["skip"]]
            beside += [(f"L{layer} to the core" + (" (face and edges)" if layer in strays["face_pF"]
                                                    else " (edges)"), "", "", _number(value))
                       for layer, value in strays["core_pF"].items()]
            table("Beside the adjacent plates: the core floats", ("Coupling", "Windings", "Gap (mm)", "C (pF)"),
                  beside + [("Layers with one layer between, total", "", "", _number(strays["skip_total_pF"])),
                            ("Layers to the core, total", "", "", _number(strays["core_total_pF"]))])
            rows = []
            if r["has_barrier"]:
                rows.append(("P–S barrier", _number(r["C_iso_pF"]), _number(plates["C_iso_pF"])))
            rows += [(f"{n} self", _number(v["C_self_pF"]), _number(plates["self"][n]))
                     for n, v in r["self"].items()]
            table("With and without those terms", ("Quantity", "This result (pF)", "Adjacent plates alone (pF)"),
                  rows)
    elif kind == "q3d":
        fea, app = r["fea"], r["app"]
        # v7.10.1: the read column is named for what it is, and the reference for what it does
        replay = r["source"].get("origin") == "expected"
        col = "Expected file" if replay else "Q3D"
        floats = fea["reference"].get("treated_as", "floating") == "floating"

        def change(a, b):
            if not b:
                return "—"
            value = round(100 * (a / b - 1), 1)
            return "0.0 %" if value == 0 else f"{value:+.1f} %"

        def both(a, b):
            return (_number(a), _number(b), change(a, b))

        total = (sum(f["C_pF"] for f in fea["interfaces"]),
                 sum(a["C_pF"] for a in app["interfaces"]))
        metrics = [(f"Adjacent layers, {col.lower() if replay else col}", f"{total[0]:.1f} pF"),
                   ("Adjacent layers, toolkit", f"{total[1]:.1f} pF")]
        if "barrier" in fea["seen"]:
            metrics.append((f"P–S barrier, {col.lower() if replay else col}",
                            f"{fea['seen']['barrier']:.1f} pF"))
        if replay:
            metrics.insert(0, ("Source", "Toolkit's own file, not a solve"))
        table("Adjacent copper layers", ("Layers", "Turns", f"{col} (pF)", "Toolkit (pF)", "Difference"),
              [(f"L{f['layers'][0]} – L{f['layers'][1]}",
                f"{f['pair'][0]} T{f['turns'][0]} / {f['pair'][1]} T{f['turns'][1]}",
                *both(f["C_pF"], a["C_pF"])) for f, a in zip(fea["interfaces"], app["interfaces"])]
              + [("Sum", "", *both(*total))])
        heads = ("Capacitor", "Between", f"{col} (pF)", "Toolkit (pF)", "Difference")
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
        table("Seen from outside, reference " + ("left floating" if floats else "grounded"),
              ("Quantity", f"{col} (pF)", "Toolkit (pF)", "Difference"),
              ((label(key), *both(value, app["seen"][key])) for key, value in fea["seen"].items()))
        mine = app if r.get("app_strays") else None      # v7.9.1: the toolkit's own estimate

        def pair(label, q3d, own):
            return ((label, _number(q3d), "—" if own is None else _number(own),
                     "—" if own is None else change(q3d, own)) if mine else (label, _number(q3d)))

        only = [pair("Layers that are not neighbours, total", fea["nonadjacent"]["total_pF"],
                     mine and mine["nonadjacent"]["total_pF"])]
        only += [pair(f"     L{a} – L{b}", c, mine and mine["nonadjacent"]["pairs_pF"].get((a, b)))
                 for (a, b), c in fea["nonadjacent"]["largest"] if abs(c) >= 0.0005]
        if fea["core"]:
            state = ("floating" if fea["core"]["treated_as"] == "floating"
                     else "part of the reference")
            own_core = mine["core"] if mine else None
            only.append(pair(f"Layers to the core ({state}), total", fea["core"]["total_pF"],
                             own_core and own_core["total_pF"]))
            only += [pair(f"     L{n}", c, own_core and own_core["layers_pF"].get(n))
                     for n, c in sorted(fea["core"]["layers_pF"].items(),
                                        key=lambda item: -item[1])[:2]]
        only.append(pair("Layers to the reference, total", fea["reference"]["total_pF"], None))
        reach = fea["to_reference_pF"]
        if max(abs(c) for c in reach.values()) >= 0.0005:
            # seen from the terminals this includes the path through a floating core
            only.append(pair("Winding terminals to the reference, total", sum(reach.values()), None))
            only += [pair(f"     {t}", c, None) for t, c in reach.items()]
        if mine:
            table("Beside the adjacent plates", ("Coupling", f"{col} (pF)", "Toolkit (pF)", "Difference"), only)
        else:
            table(f"In the {col if not replay else 'expected'} matrix and not in the toolkit's estimate",
                  ("Coupling", "pF"), only)
    elif kind == "coupling":
        names = r["names"]
        metrics = [("Primary inductance", f"{r['L_p_H'] * 1e6:.3f} µH"),
                   ("Modeled A_L at design gap", f"{r['A_L_nH']:,.1f} nH/turn²")]
        if r.get("catalog_A_L0_nH") is not None:
            metrics.append(("Catalog A_L, ungapped", f"{r['catalog_A_L0_nH']:,.1f} nH/turn²"))
        if r.get("A_L_capped"):
            metrics.append(("Ideal mating would give", f"{r['A_L_ideal_nH']:,.1f} nH/turn²"))
        shown = [("Inductance matrix (µH)", r["L_H"], 1e6, 4),
                 ("Coupling coefficients", r["k_matrix"], 1, 6)]
        if r.get("leakage_form") == "matrix":
            shown.append(("Leakage matrix (nH): window-field energy ½·I′GI", r["leakage_H"], 1e9, 4))
        for title, matrix, scale, digits in shown:
            if title.startswith("Coupling") and len(names) == 1:
                continue
            table(title, ("Winding", *names), ((name, *(_number(x, digits, scale) for x in row))
                  for name, row in zip(names, matrix)))
        if r["leakage_pairs_H"]:
            # v7.10.1: the termination is in the title
            table("Pairwise leakage, equal and opposite ampere-turns, referred to the first winding",
                  ("Reference", "Partner", "Leakage (nH)"),
                  ((a, b, _number(x, 2, 1e9)) for (a, b), x in r["leakage_pairs_H"].items()))
        band = r.get("tolerance")
        if band:
            # v7.10.1: the mated set's own tolerance, varied as a set through the gap
            basis = ("catalog A_L of the set" if band["basis"] == "set" else "material µ_i")
            sign = "" if isinstance(band["tol"], str) else "±"
            table(f"Magnetizing inductance N²·A_L over the tolerance, {basis} {sign}{band['tol']} %",
                  ("Winding", "Low (µH)", "Nominal (µH)", "High (µH)"),
                  [(band["winding"], _number(band["L_low_H"], 4, 1e6), _number(band["L_H"], 4, 1e6),
                    _number(band["L_high_H"], 4, 1e6))])
    else:  # operating point
        B, B_ok = r["B_utilization"], r["B_ok"]
        comparison = "Zero-start estimate" if r["flux_basis"] == "assumed_zero" else "On-pulse peak / reference"
        state = ("Start flux needed" if r["flux_basis"] == "unknown" else "Reference unavailable")
        metrics = [("Flux swing ΔB", f"{r['dB_mT']:.1f} mT"),
                   (comparison, state if B_ok is None else f"{100 * B:.1f}%   {'Pass' if B_ok else 'Fail'}"),
                   ("Copper + core estimate", "Unavailable" if r["P_total_W"] is None
                    else f"{r['P_total_W']:.3f} W")]
        wave = r["waveform"]
        if not r.get("currents_ok", True):         # v7.10.1: inputs that cannot occur together
            metrics.insert(1, ("Currents and volt-seconds", "Do not agree"))
        # v7.10.1: the DC part keeps its sign (secondaries against primaries), so the
        # ampere-turns entered can be added up from the table
        field = r.get("field_copper")
        title = (f"Copper loss · {field['model']} · {field['mesh']} mesh · device terminals"
                 if field else "Copper loss: the DC part on the DC resistance, the AC part on the 1-D layer model")
        table(title,
              ("Winding", "RMS (A)", "DC (A)", "AC RMS (A)", "R dc (mΩ)", "R ac, effective (mΩ)",
               "DC loss (W)", "AC loss (W)", "Loss (W)"),
              ((n, _number(w["I_rms"]), "0" if not w["I_dc"] else f"{w['I_dc']:+.3f}",
                _number(w["I_ac_rms"]),
                _number(w["R_dc_ohm"], 4, 1e3), _number(w["R_ac_ohm"], 4, 1e3),
                _number(w["P_dc_W"], 4), _number(w["P_ac_W"], 4), _number(w["P_cu_W"], 4))
               for n, w in r["windings"].items()))
        if field:
            table("AC coverage · effective resistance uses retained RMS current",
                  ("Winding", "Retained RMS (A)", "Omitted RMS (A)", "AC mean square retained (%)"),
                  ((n, _number(w["I_ac_solved_rms"], 6), _number(w["I_tail_rms"], 6),
                    _number(w["ac_resolved"], 3, 100.)) for n, w in r["windings"].items()))
            table("Harmonic copper heat · AC only",
                  ("Harmonic", "kHz", *(f"{n} (mW)" for n in r["windings"]), "Total (mW)"),
                  ((row["k"], f"{row['f_hz']/1e3:g}",
                    *(_number(row["windings"][n], 6, 1e3) for n in r["windings"]),
                    _number(row["P_W"], 6, 1e3)) for row in field["loss"]["rows"]))
        via = r.get("via")
        table("Checks at the RMS current entered",
              ("Winding", "J avg (A/mm²)", "J pk (A/mm²)", "J check", "Per via barrel (A)",
               "Chart value (A)", "Via check"),
              ((n, _number(w["J_avg_A_mm2"], 2), _number(w["J_pk_A_mm2"], 2),
                "Pass" if w["J_ok"] else "Fail",
                "—" if w["via_ok"] is None else _number(w["via_A_per_barrel"]),
                "—" if via is None else _number(via["I_chart_A"]),
                "—" if w["via_ok"] is None else ("Pass" if w["via_ok"] else "Fail"))
               for n, w in r["windings"].items()))
        rows = [
            ("Magnetizing inductance", _number(r["L_m_H"], 3, 1e6), "µH"),
            ("On-pulse current change", _number(r["dI_mag_A"], 4), "A"),
            ("Initial flux" + (" (assumed zero)" if r["flux_basis"] == "assumed_zero" else ""),
             _number(r["B_start_mT"], 2), "mT"),
            ("End of on-pulse flux", _number(r["B_end_mT"], 2), "mT"),
            ("Maximum |B| during on-pulse, on A_e", _number(r["B_peak_mT"], 2), "mT"),
            ("The same at the smallest core section", _number(r["B_peak_min_mT"], 2), "mT"),
            ("Effective / smallest core section", f"{r['A_e_mm2']:g} / {r['A_min_mm2']:g}", "mm²"),
            ("Material flux reference", _number(r["B_limit_mT"], 1), "mT"),
            ("Peak current-density limit", _number(r["J_limit_A_mm2"], 2), "A/mm²"),
            ("Copper loss, DC part", _number(r["P_cu_dc_W"], 4), "W"),
            ("Copper loss, AC part", _number(r["P_cu_ac_W"], 4), "W"),
            ("Copper loss", _number(r["P_cu_W"], 4), "W"),
            ("Core loss", _number(r["core_loss"]["P_W"], 4), "W"),
            ("Harmonics summed", str(wave["harmonics"]), f"to {wave['f_top_hz'] / 1e6:.3g} MHz"),
            # v7.10.1: how much of the AC current the sum holds, and what the rest was billed
            ("AC current squared inside the sum", f"{100 * wave.get('ac_resolved', 1.0):.2f}", "%"),
            (("Heat above cutoff", "Omitted", "") if field else
             ("Copper loss billed for the rest, in the AC part", _number(wave.get("P_rest_W", 0.0), 4),
              "W, a lower estimate")),
            ("Net ampere-turns, DC", _number(r["net_dc_At"]), "A·turn"),
            ("Net ampere-turns, AC RMS", _number(r["net_ac_rms_At"]), "A·turn")]
        if r.get("ramp_inductance_H"):
            rows.insert(1, ("Ramp L · 2D open self, 100 Hz", _number(r["ramp_inductance_H"], 4, 1e6), "µH"))
        core = r["core_loss"]
        rows.append(("Core loss method", core.get("method", "Steinmetz"), ""))
        if core.get("igse_factor") is not None:
            rows.extend([
                ("Core loss, sine reference", _number(core["sine_P_W"], 6), "W"),
                ("iGSE / sine", _number(core["igse_factor"], 4), "×"),
                ("Reset voltage", _number(core["reset_V"], 4), "V"),
                ("Core reset duration", _number(core["reset_duty"], 4, 100.), "% of cycle"),
                ("Zero-voltage dwell", _number(core["dwell_duty"], 4, 100.), "% of cycle")])
        near = core.get("near_join")
        if near:
            rows.append((f"Core loss by the band on the other side of {near['f_join_Hz'] / 1e3:g} kHz",
                         _number(near["Pv_other_kW_m3"], 1), "kW/m³"))
        table("Magnetic and loss quantities", ("Quantity", "Result", "Unit"), rows)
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


def _solve_numeric(solve, stopped, future):
    """Run only the numerical kernel here; Tk and all figures stay on the UI thread."""
    try:
        future.set_result(solve(stopped))
    except Exception as exc:
        future.set_exception(exc)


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
                 present=None, summarize=None, views=None, background=None):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=PAPER)
        # v7.9.1: a field is (key, caption, default) for a number, or
        # (key, caption, default, choices) for a pick list; kept as four items.
        fields = [tuple(f) + (None,) * (4 - len(f)) for f in (fields or [])]
        self.kind, self.fields, self.render = kind, fields, render
        self.present, self.summarize = present, summarize
        self.background = background
        self._stop = None
        self._poll_id = None
        self._recompute_pending = False
        self.views = tuple(views or ())
        self.view = tk.StringVar(value=self.views[0][0] if self.views else "")
        self._shown = None                  # (result, values, report figure)
        self._summary = None                # tiles and badge of the last solve
        self.context = context
        self.entries = {}
        self.result = None
        self._rejected = None               # v7.10.1: why the fields as they stand were not solved
        self.canvas = self.toolbar = None
        self.report_text = ""
        self._running = False
        _place(self, parent, 1120, 790)
        self._scale = max(1., self.winfo_fpixels("1i")/96)
        if self._scale < 1.05:
            self._scale = 1.
        self.minsize(min(round(510*self._scale), self.winfo_screenwidth() - 24),
                     min(round(420*self._scale), self.winfo_screenheight() - 86))
        self._unsolved = False
        header = tk.Frame(self, bg=PAPER, padx=18, pady=10)
        header.pack(fill="x")
        heading = tk.Frame(header, bg=PAPER)
        heading.pack(fill="x")
        heading.columnconfigure(0, weight=1)
        name = _label(heading, title, 17, NAVY, PAPER, True)
        name.grid(row=0, column=0, sticky="w")
        self.badge = tk.Label(heading, font=_face(self, 9, True), foreground="white",
                              background=PAPER, padx=10, pady=4)
        self.badge.grid(row=0, column=1, sticky="e")
        help_topic = (lambda: "maxwell" if self._comparing() else "acr") if kind == "acr" else kind
        self.help_button = guide.button(heading, help_topic, full=True)
        self.help_button.grid(row=0, column=2, sticky="e", padx=(10, 0))
        guide.bind_help(self, self._active_topic)
        self._badge_below = False

        def place_badge(_event=None):
            # v7.10.1: a long verdict beside a long title lost its margins and met the
            # title in the narrowest window (510 px, the via check). Without room for
            # both on one line the verdict takes the line below.
            width = heading.winfo_width()
            space = max(130, width - self.help_button.winfo_reqwidth() - 14)
            name.configure(wraplength=space)
            below = width > 1 and name.winfo_reqwidth() + self.badge.winfo_reqwidth() + 8 > space
            if below != self._badge_below:
                self._badge_below = below
                if below:
                    self.badge.grid(row=1, column=0, columnspan=3, sticky="w", pady=(3, 0))
                else:
                    self.badge.grid(row=0, column=1, columnspan=1, sticky="e", pady=0)
        self._place_badge = place_badge
        heading.bind("<Configure>", place_badge)
        design = _label(header, context, 10, MUTED, PAPER, justify="left")
        design.pack(anchor="w", pady=(1, 0))
        header.bind("<Configure>", lambda e: design.configure(wraplength=max(e.width - 40, 180)))
        tk.Frame(self, bg=LINE, height=1).pack(fill="x")
        self.status = tk.StringVar()
        if fields:
            for key, _, default, _choices in fields:
                var = tk.StringVar(value="" if default is None else str(default))
                var.trace_add("write", self._inputs_changed)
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

        def fit_status(event):
            # room for the button at any display scaling, so a long status line wraps before it
            reserve = max(160, self.copy_button.winfo_reqwidth() + 36)
            for key in ("harmonics_button", "field_button"):
                if hasattr(self, key):
                    reserve += getattr(self, key).winfo_reqwidth() + 10
            self.status_label.configure(wraplength=max(120, event.width - reserve))
        footer.bind("<Configure>", fit_status)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(7, 2))
        self.plot_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.plot_page, text={"via": "   Layer map   ", "op": "   Overview   "}.get(
            kind, "   Plots   "))
        self.plot_host = self.plot_page
        if self.views:
            # Switch the displayed analysis inside the Plots tab.
            bar = tk.Frame(self.plot_page, bg=PAPER, padx=10, pady=5)
            bar.pack(side="top", fill="x")
            show_label = _label(bar, "Show", 9, MUTED)
            show_label.pack(side="left", padx=(0, 6))
            view_help = guide.button(bar, self._view_topic)
            view_help.pack(side="right", padx=(6, 0))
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
            # Keep every available view reachable on narrow windows.
            self.view_picker = ttk.Combobox(bar, state="readonly", width=16)
            def choose(_event):
                key = next(k for k, title in self.views if title == self.view_picker.get())
                self.view_buttons[key].invoke()
            self.view_picker.bind("<<ComboboxSelected>>", choose)

            def fit_views(event):
                needed = (show_label.winfo_reqwidth() + view_help.winfo_reqwidth() + 38
                          + sum(b.winfo_reqwidth()+2 for b in self.view_buttons.values()))
                narrow = event.width < needed
                if narrow == bool(self.view_picker.winfo_manager()):
                    return
                if narrow:
                    for b in self.view_buttons.values():
                        b.pack_forget()
                    self.view_picker.pack(side="left", fill="x", expand=True)
                else:
                    self.view_picker.pack_forget()
                    for b in self.view_buttons.values():
                        b.pack(side="left", padx=(0, 2))
            bar.bind("<Configure>", fit_views)
            self._refresh_picker()
            self.plot_host = tk.Frame(self.plot_page, bg=PAPER)
            self.plot_host.pack(side="top", fill="both", expand=True)
        self.data_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.data_page, text="   Results   ")
        self.maxwell_page = None
        self._ac_messages = ()
        if kind == "acr":
            from planar_magnetics_maxwell import MaxwellPage
            self.maxwell_page = MaxwellPage(self)
            self.tabs.add(self.maxwell_page, text="Maxwell comparison")
            self.tabs.tab(self.plot_page, text="Plots")
            self.tabs.tab(self.data_page, text="Results")
            self.tabs.bind("<<NotebookTabChanged>>", self._sync_tab, add="+")
        self.note_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.note_page, text="Report" if kind == "acr" else "   Report text   ")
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
                if self._stop is not None:
                    self._stop.set()
                if self._poll_id is not None:
                    self.after_cancel(self._poll_id)
        self.bind("<Destroy>", cancel_initial_render, add="+")

    def _comparing(self):
        return self.maxwell_page is not None and self.tabs.select() == str(self.maxwell_page)

    def _sync_tab(self, _event=None):
        # Plot tiles describe device inputs, which can differ from the selected
        # fixture and drive on the comparison page.
        comparing = self._comparing()
        self.copy_button.configure(text="Copy comparison" if comparing else "Copy results")
        if (not self._running and not self._unsolved and not self._rejected
                and self.result is not None and self.status.get() in self._ac_messages):
            self.status.set(self._ac_messages[int(comparing)])
        if comparing:
            self.metric_bar.pack_forget()
        elif not self._compact and not self.metric_bar.winfo_manager():
            self.metric_bar.pack(before=self.tabs, fill="x")

    def _active_topic(self):
        if self._comparing():
            return "maxwell"
        if self.tabs.select() == str(self.plot_page):
            return self._view_topic()
        if self.kind == "acr" and self.tabs.select() == str(self.data_page):
            return "matrix"
        return self.kind

    def _view_topic(self):
        if self.kind == "acr":
            return {"matrix": "matrix", "short": "short", "regions": "regions",
                    "stack": "regions", "losses": "drive"}.get(self.view.get(), "acr")
        return self.kind

    def _refresh_picker(self):
        if self.views:
            self.view_picker.configure(values=[name for key, name in self.views
                                              if not self.view_buttons[key].instate(["disabled"])])
            self.view_picker.set(dict(self.views)[self.view.get()])

    def _fit_controls(self, event):
        """Give short windows a dedicated inputs tab and scrollable result metrics."""
        if event.widget is not self or event.height <= 1:
            return
        compact = (event.height < self._compact_height or event.width < 730*self._scale
                   or (bool(self.fields) and self.controls.winfo_reqheight() > event.height - 450*self._scale))
        if compact == self._compact:
            return
        self._compact = compact
        self.metric_bar.pack_forget()
        if self.fields:
            self.controls.pack_forget()
        if compact:
            self.compact_metrics.pack(before=self.data, fill="x")
            if self.fields:
                self.tabs.add(self.input_page, text="Inputs" if self.kind == "acr" else "   Inputs   ")
        else:
            if self.fields:
                if self.tabs.select() == str(self.input_page):
                    self.tabs.select(self.plot_page)
                self.tabs.hide(self.input_page)
                self.controls.pack(before=self.tabs, fill="x")
            self.compact_metrics.pack_forget()
            if not self._comparing():
                self.metric_bar.pack(before=self.tabs, fill="x")

    def _input_form(self, parent):
        controls = tk.Frame(parent, bg=PAPER, padx=12, pady=7)
        controls.columnconfigure(0, weight=1)
        inputs = tk.Frame(controls, bg=PAPER)
        inputs.grid(row=0, column=0, sticky="w" if len(self.fields) == 1 else "ew")
        field_font = tkfont.nametofont("TkTextFont", root=self)
        caption_font = tkfont.Font(root=self, font=_face(self, 9))
        widths = []
        topics = {"solver": "acr", "ports": "short", "factor": "thermal", "j": "thermal",
                  "b_start": "flux", "shape": "op", "model": "cap"}
        if self.kind == "op":
            topics.update(reset="op", solver="op", h="op", ramp="op")
        first_current = next((key for key, *_ in self.fields if key.startswith("I ")), None)
        cells = []
        for key, caption, _, choices in self.fields:
            cell = tk.Frame(inputs, bg=PAPER)
            cell.help_topic = "drive" if key.startswith("I ") else topics.get(key, self.kind)
            title = tk.Frame(cell, bg=PAPER)
            title.pack(fill="x", expand=True)
            # Use the same baseline for the controls in a row.
            label_text = caption + " RMS" if key.startswith("I ") else caption
            title_width = caption_font.measure(label_text) + 12
            if key in topics or key == first_current:
                guide.button(title, cell.help_topic).pack(side="right", padx=(4, 0))
                title_width += round(33*self._scale)
            _label(title, label_text, 9, MUTED).pack(side="left")
            if choices:
                field = ttk.Combobox(cell, width=8, state="readonly", values=list(choices),
                                     textvariable=self.entries[key])
                value_width = max(field_font.measure(str(c)) for c in choices) + round(38*self._scale)
            else:
                field = ttk.Entry(cell, width=8 if len(self.fields) > 2 else 16,
                                  textvariable=self.entries[key])
                value_width = round(112*self._scale)
            if key == "mesh" or (self.kind == "op" and key in ("h", "factor")):
                def field_state(*_, picker=field, name=key, normal="readonly" if choices else "normal"):
                    picker.configure(state=normal if self._input_used(name) else "disabled")
                self.entries["solver"].trace_add("write", field_state)
                if key == "h":
                    self.entries["shape"].trace_add("write", field_state)
                if key == "mesh" and "ramp" in self.entries:
                    self.entries["ramp"].trace_add("write", field_state)
                field_state()
            field.pack(fill="x")
            widths.append(max(title_width, value_width))
            cells.append(cell)
        columns = 0
        def layout(width):
            nonlocal columns
            for count in range(min(6, len(cells)), 0, -1):
                sizes = [max(widths[i::count])+8 for i in range(count)]
                if sum(sizes) <= width or count == 1:
                    break
            if columns == count:
                return
            for i in range(max(count, columns)):
                inputs.columnconfigure(i, weight=int(i < count),
                    minsize=sizes[i] if i < count and count > 1 else 0)
            columns = count
            for i, cell in enumerate(cells):
                cell.grid(row=i // count, column=i % count, sticky="sew", padx=4, pady=2)
        layout(750)
        inputs.bind("<Configure>", lambda event: layout(event.width))
        recompute = ttk.Button(controls, text="Recompute", style="Accent.TButton", command=self.compute)
        if parent == self:
            recompute.grid(row=0, column=1, padx=(10, 2), sticky="e")
        else:
            recompute.grid(row=1, column=0, padx=4, pady=(8, 2), sticky="e")
        return controls, recompute

    def _input_used(self, key):
        if key == "mesh":
            return (not self.entries["solver"].get().startswith("1D") or
                    ("ramp" in self.entries and self.entries["ramp"].get() != "Static"))
        if self.kind == "op" and key in ("factor", "h"):
            preview = self.entries["solver"].get().startswith("1D")
            return preview if key == "factor" else not preview and self.entries["shape"].get() != "sine"
        return True

    def _inputs_changed(self, *_):
        self._unsolved = True
        self._rejected = None
        if self._stop is not None:
            self._stop.set()
            self._recompute_pending = False
        self.status.set("Inputs changed. Select Recompute to update the displayed result.")

    def compute(self):
        if self._running:
            if self._stop is not None:
                self._stop.set()
                self._recompute_pending = True
                self.status.set("Preparing updated calculation…")
            return
        values = {}
        for key, caption, default, choices in self.fields:
            if self.kind == "op" and not self._input_used(key):
                values[key] = default if choices else float(default)
                continue
            raw = self.entries[key].get().strip()
            if choices:
                if raw not in choices:
                    self._error(f"Choose one of the listed values for {caption}.")
                    return
                values[key] = raw
                continue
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
        try:
            solve = self.background(values) if self.background is not None else None
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self._error(str(exc))
            return
        self._running = True
        self.configure(cursor="watch")
        self.status_label.configure(foreground=MUTED)
        if solve is not None:
            self.copy_button.configure(state="disabled")
            self.status.set("Computing winding-loss sweep…" if "sweep" in values.get("solver", "")
                            else "Solving winding currents and losses…")
            stopped, future = Event(), Future()
            self._stop = stopped
            Thread(target=_solve_numeric, args=(solve, stopped, future), daemon=True).start()
            self._poll_id = self.after(50, self._poll_result, future, values)
            return
        self.status.set("Computing…")
        self.update_idletasks()
        self._finish_compute(values)

    def _poll_result(self, future, values):
        if not future.done():
            self._poll_id = self.after(50, self._poll_result, future, values)
            return
        self._poll_id = None
        if self.result is not None:
            self.copy_button.configure(state="normal")
        stale = self._stop.is_set()
        self._stop = None
        if stale:
            self._running = False
            self.configure(cursor="")
            if self._recompute_pending:
                self._recompute_pending = False
                self.compute()
            return
        self._finish_compute(values, future)

    def _finish_compute(self, values, future=None):
        try:
            if future is None:
                fig = Figure(figsize=(10, 5), dpi=100, facecolor=PAPER,
                             layout=None if self.kind == "via" else "constrained")
                result = self.render(fig, values)
                notes = _chart_only(fig, self.kind)
            else:
                # The field solver returns numerical data. The chart is mounted below.
                fig = None
                result = future.result()
                notes = result.get("operating_notes", "")
            metrics, tables = _report_data(self.kind, result)
            if self.kind == "acr":
                notes += "\n\n" + result["report"]      # v7.10.0: the drive, the watts and the matrix
                if "short" in result:
                    notes += ("\n\nShort-circuit sweep validity\nDevice R and L use an ideal short at the winding "
                              "terminals. Use the sweep below the first winding self-resonance. The model excludes "
                              "interwinding capacitance.")
                    if "fixture_short" in result:
                        notes += ("\nThe fixture comparison connects each winding to the board's top face through its "
                                  "terminal vias and adds the series copper resistance of its closure jumper and two "
                                  "upper pins. Internal via segments use their geometric barrel resistance. "
                                  "Fixture current and heat use the resulting short-circuit solution and the "
                                  f"same {result['matrix']['model_parts']['mating']} core-mating assumption as the device. "
                                  "The model omits the fixture's magnetic fields and associated proximity losses. "
                                  "The short-circuit inductance applies to the device. The top-fed matrix includes "
                                  "terminal vias and excludes the external fixture. Short-circuit losses use 1 A RMS. "
                                  "For a 1 A peak sinusoidal drive, divide the reported watts by two.")
                    elif result.get("fixture_unavailable"):
                        notes += "\nFixture layout unavailable: " + result["fixture_unavailable"]
                for view, available in (("stack", "stack_profile" in result), ("short", "short" in result),
                                        ("regions", "sheet_zones_ohm" in result["matrix"])):
                    if view in getattr(self, "view_buttons", {}):
                        self.view_buttons[view].configure(state="normal" if available else "disabled")
                        if self.view.get() == view and not available:
                            self.view.set("losses")
                risks = [f"{name}: {w['circulating_risk']}" for name, w in result["windings"].items()
                         if w.get("circulating_risk")]
                if risks:
                    notes += "\n\n" + "\n".join(risks)
            summary = self.summarize(result, values) if self.summarize else None
            self._summary = summary
            self._shown = (result, values, fig)
            if self.present is not None:
                fig = self._presented(result, values, fig)
            self._install(fig, metrics, tables, notes, values, summary)
            if self.kind == "via":
                for metric, ok in ((0, result["via_other_ok"]), (1, result["pcb_edge_ok"]),
                                   (2, result["core_fit_ok"])):
                    if not ok:
                        for labels in self.metric_values:
                            labels[metric].configure(foreground=ERROR)
            self.result = result
            if self.maxwell_page is not None:
                self.maxwell_page.install(result, values)
            self._refresh_picker()
            self._unsolved = False
            self._rejected = None
            if self.fields and self.tabs.select() == str(self.input_page):
                self.tabs.select(self.plot_page)
            if self.kind == "via":
                name, turn = result["pcb_edge_at"]
                edge = result["pcb_edge_clearance_mm"]
                target = result["pcb_edge_target_mm"]
                warnings, cautions = [], []
                if not result["pcb_edge_ok"]:
                    warnings.append(f"{name} turn {turn} falls below the copper setback target "
                                    f"({edge:.3f} / {target:.3f} mm).")
                if not result["core_fit_ok"]:
                    warnings.append("MMC core clearance falls below its target.")
                spacing = result["copper_spacing_mm"]
                for which, what, said in (("other", "another winding", warnings),
                                          ("same", "its own winding", cautions)):
                    if not result["via_%s_ok" % which]:
                        sw, k, _, wn, j = result["via_%s_at" % which]
                        said.append(
                            f"{sw} via {k} sits {result['via_%s_clear_mm' % which]:.3f} mm from "
                            f"{wn} turn {j} ({what}), below the {spacing:.3f} mm copper spacing"
                            + ("." if which == "other" else
                               ": a gap inside one winding, not an isolation gap."))
                self.status.set(" ".join(warnings + cautions) if warnings or cautions else
                                "Solid via lands bond to the layer. Dotted lands pass through. "
                                "The diamond marks minimum copper setback.")
                self.status_label.configure(
                    foreground=ERROR if warnings else TONES["warn"] if cautions else MUTED)
            elif self.kind == "op":
                over = [name for name, passed in result["checks"] if passed is False]
                field = result.get("field_copper")
                warnings = field["warnings"] if field else []
                mismatch = result["waveform"].get("mismatch") or []
                if over:
                    message = "Over limit. See Results for the failed checks."
                elif warnings:
                    message = warnings[0].split(". ")[0] + ". See Report text."
                elif mismatch:
                    message = "The current and voltage timing disagree. See Report text."
                elif field and result["copper_lower_estimate"]:
                    message = "Heat above the cutoff is omitted. Check convergence in Results."
                elif result["gap_fringe_excluded"]:
                    message = "The 1D preview omits gap-fringe loss. Select a field model."
                elif result["gap_fringe_in_factor"]:
                    message = "The 1D AC factor must account for gap-fringe loss."
                else:
                    message = result["flux_note"]
                self.status.set(message)
                caution = warnings or mismatch or result["copper_lower_estimate"] or result["gap_fringe_excluded"]
                self.status_label.configure(foreground=ERROR if over else TONES["warn"] if caution else MUTED)
            elif self.kind == "acr":
                drive = result["drive"]
                said = []
                if result["matrix"].get("solver") == "2d":
                    said.append("Axisymmetric field solution at %g kHz." % (result["f_hz"] / 1e3))
                elif result["matrix"].get("solver") == "horseshoe":
                    said.append("Horseshoe sheet estimate. Open Foil regions for the loss distribution.")
                elif result["matrix"].get("solver") in ("coupled", "plated"):
                    model = result["matrix"]["model_parts"]
                    if result["matrix"]["solver"] == "plated":
                        said.append("Thin-wall via estimate. Top-fed PCB includes the terminal vias.")
                    said.append(_coupled_core_description(model) + ". See Results for R and L.")
                    if not model["core_3d"]:
                        self.status_label.configure(foreground=TONES["warn"])
                elif result["matrix"].get("solver") == "layers":
                    said.append("1D foil diffusion with solved parallel currents. Gap-fringing fields are omitted.")
                elif result.get("gapped") and abs(result.get("net_MMF", 0.0)) > 1e-9:
                    said.append("Gapped core with a net MMF: the field the gap throws through the "
                                "copper is outside this 1-D model. Expect a field solve higher.")
                elif result.get("gapped"):
                    said.append("Gapped core: every R matrix entry is a drive with a net MMF, "
                                "where gap-fringe loss is outside this 1-D model.")
                caution = result["matrix"].get("model_warning")
                if caution:
                    self.status_label.configure(foreground=TONES["warn"])
                    said = [caution]
                comparison = said + ["Signed error uses the magnitude of the Maxwell value. "
                                     "Green marks errors within ±5%."]
                if drive["kind"] == "balanced":
                    said.append("Blank current fields: the balanced set. Enter a signed RMS current "
                                "for every winding for another drive; 0 leaves a winding open.")
                elif drive["kind"] == "reference":
                    said.append("Blank current field: 1 A. The resistance does not depend on it.")
                elif drive["open"]:
                    said.append("%s open: its copper still heats, and it has no effective "
                                "resistance." % ", ".join(drive["open"]))
                self._ac_messages = (" ".join(said) or "Results updated.", " ".join(comparison))
                self.status.set(self._ac_messages[int(self._comparing())])
            elif self.kind == "q3d":
                source, fea = result["source"], result["fea"]
                assumed = source["unit_from"] in ("assumed", "fitted")
                # v7.10.1: a file the toolkit wrote itself is said to be one, first
                replay = source.get("origin") == "expected"
                self.status.set(
                    "%s%s  ·  %d nets, %s form, values in %s%s%s  ·  reference %s" % (
                        "This is the toolkit's own expected file, not a solve: the comparison "
                        "sets the estimate beside itself.  ·  " if replay else "",
                        source["file"], source["nets"], source["form"], source["unit"],
                        {"assumed": " (assumed: the file does not state the unit)",
                         "fitted": " (not stated in the file: the unit that fits the "
                                   "toolkit's estimate)"}.get(source["unit_from"], ""),
                        "" if not fea["core"] else "  ·  core %s" % (
                            "left floating" if fea["core"]["treated_as"] == "floating"
                            else "part of the reference"),
                        "left floating" if fea["reference"].get("treated_as", "floating") == "floating"
                        else "grounded"))
                self.status_label.configure(
                    foreground=ERROR if assumed else TONES["warn"] if replay else MUTED)
            elif self.kind == "coupling" and (result.get("leakage_fallback")
                                              or result.get("sweep_end_mm") is not None):
                # v7.10.1: three windings whose leakage star stops being passive
                self.status.set(
                    "The three-leg leakage star of this stack is not passive at this inductance, "
                    "so the window-field energy matrix is used. The pair leakages are the same."
                    if result.get("leakage_fallback") else
                    "The gap sweep ends at %.3f mm: beyond it the three-leg leakage star is not "
                    "passive and the window-field energy matrix takes over." % result["sweep_end_mm"])
                self.status_label.configure(foreground=MUTED)
            elif self.kind == "coupling":
                self.status.set("Static reluctance and window energy. Select Field model for "
                                "fringing and short-circuit checks at the device terminals.")
            else:
                self.status.set("Results updated." if self.fields else "")
        except MemoryError:
            self._error("Insufficient memory for this analysis.")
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
        self._refresh_picker()
        if self._shown is None or self.present is None or self._running:
            return
        try:
            fig = self._presented(*self._shown)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self._error(str(exc))
            return
        self._mount(fig)
        tiles = self._view_tiles(self._summary)
        if tiles is not None and self._summary.get("views"):
            tile_row(self.metric_bar, tiles)

    def _view_tiles(self, summary):
        """The KPI tiles of the selected view; the summary's own when it names none."""
        if not summary:
            return None
        return summary.get("views", {}).get(self.view.get(), summary["tiles"])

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
        # v7.10.1: remembered, so that copying what is shown does not pass it off as current
        self._rejected = message if self.result is not None else None
        self.status.set(message + retained)

    def _install(self, fig, metrics, tables, notes, values, summary=None):
        for box in (self.metric_bar, self.compact_metrics, self.data):
            for child in box.winfo_children():
                child.destroy()
        badge = summary.get("badge") if summary else None
        self.badge.configure(text=badge[0] if badge else "",
                             background=TONES[badge[1]] if badge else PAPER)
        self._place_badge()
        self.metric_values = []
        if summary:
            tile_row(self.metric_bar, self._view_tiles(summary))

        def metric_grid(bar):
            # Use a new host on each solve so that its resize binding is discarded too.
            host = tk.Frame(bar, bg=bar.cget("bg"))
            host.pack(fill="x")
            cells, labels = [], []
            for caption, val in metrics:
                cell = tk.Frame(host, bg=PALE)
                cells.append(cell)
                _label(cell, caption, 9, MUTED, PALE).pack(anchor="w")
                color = ERROR if val.endswith(("Fail", "Below target")) else NAVY
                value_label = _label(cell, val, 15, color, PALE, True)
                value_label.pack(anchor="w")
                labels.append(value_label)
            widest = max((label.winfo_reqwidth() for cell in cells
                          for label in cell.winfo_children()), default=1)
            columns, wrap = 0, 0

            def layout(event):
                nonlocal columns, wrap
                count = max(1, min(len(cells), event.width // (widest + 10)))
                limit = max(1, event.width - 16) if event.width < widest + 10 else 0
                if (columns, wrap) == (count, limit):
                    return
                for i in range(max(count, columns)):
                    host.columnconfigure(i, weight=int(i < count),
                                         uniform="metrics" if i < count else "")
                columns, wrap = count, limit
                for i, cell in enumerate(cells):
                    cell.grid(row=i // count, column=i % count, sticky="w", padx=5, pady=2)
                    for label in cell.winfo_children():
                        label.configure(wraplength=wrap, justify="left")
            host.bind("<Configure>", layout)
            return labels

        for bar in (self.compact_metrics,) if summary else (self.metric_bar, self.compact_metrics):
            self.metric_values.append(metric_grid(bar))

        blank = "blank" if self.kind == "acr" else "Unspecified"     # the drive table says what blank gave
        inputs = [f"{cap}\t{blank}" if values[key] is None else
                  f"{cap}\t{values[key]}" if isinstance(values[key], str) else
                  f"{cap}\t{values[key]:g}" for key, cap, _, _choices in self.fields
                  if self._input_used(key)]
        text = [self.title(), self.context, "", *inputs,
                "", *(f"{label}\t{value}" for label, value in metrics)]
        style = ttk.Style(self.data)
        body = tkfont.Font(root=self.data, font=style.lookup("Treeview", "font") or "TkDefaultFont")
        heading = tkfont.Font(root=self.data, font=style.lookup("Treeview.Heading", "font") or "TkHeadingFont")
        style.configure("Results.Treeview", rowheight=body.metrics("linespace") + 6)
        for title, columns, rows in tables:
            title_label = _label(self.data, title, 11, INK, bold=True, justify="left")
            title_label.pack(fill="x", padx=12, pady=(12, 4))
            title_label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(1, e.width - 6)))
            frame = tk.Frame(self.data, bg=PAPER)
            frame.pack(fill="x", padx=12, pady=(0, 3))
            identifiers = tuple(str(i) for i in range(len(columns)))
            tree = ttk.Treeview(frame, columns=identifiers, show="headings", selectmode="browse",
                                height=max(1, len(rows)), style="Results.Treeview")
            tree.tag_configure("alternate", background=PALE)
            for j, (ident, caption) in enumerate(zip(identifiers, columns)):
                align = "w" if j == 0 else "center"
                content = max((body.measure(str(row[j])) for row in rows if j < len(row)), default=0)
                width = max(heading.measure(caption) + 18, content + 16)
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
        report = self.maxwell_page.report_text if self._comparing() else self.report_text
        if self._rejected:
            # v7.10.1: what is shown belongs to earlier inputs. The copy says so, and the
            # warning stays on the status line (it was replaced by "Results copied").
            self.clipboard_append(
                "PREVIOUS RESULT. The inputs now in the window were not accepted (%s). The values "
                "below belong to the inputs listed below, the last ones solved.\n\n"
                % self._rejected + report)
            self.status_label.configure(foreground=ERROR)
            self.status.set("%s Displaying the previous result; it was copied with that note."
                            % self._rejected)
            return
        if self._unsolved:
            self.clipboard_append("PREVIOUS RESULT. Inputs changed after the last calculation. "
                                  "The values below use the listed inputs.\n\n" + report)
            self.status_label.configure(foreground=TONES["warn"])
            self.status.set("Copied the previous result. Select Recompute to use the edited inputs.")
            return
        self.clipboard_append(report)
        self.status_label.configure(foreground=MUTED)
        self.status.set("Results copied as tab-separated text.")
