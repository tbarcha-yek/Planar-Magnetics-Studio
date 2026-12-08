"""Native analysis windows and export forms for Planar Magnetics Studio."""

import math
import tkinter as tk
from tkinter import font as tkfont, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

INK = "#162D36"
MUTED = "#48616B"
TEAL = "#12675F"
PALE = "#EAF3F1"
LINE = "#D3E0DE"
PAPER = "#FFFFFF"
ERROR = "#983B27"


class StudioFigureCanvas(FigureCanvasTkAgg):
    """Fit the drawing to its allocated widget after Tk applies display scaling."""

    def __init__(self, figure, master):
        super().__init__(figure, master=master)
        self.get_tk_widget().bind("<Map>", self._fit_on_map, add="+")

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


def _face(widget, size, bold=False):
    family = tkfont.nametofont("TkDefaultFont", root=widget).actual("family")
    return (family, size, "bold" if bold else "normal")


def _label(parent, text, size=10, color=INK, bg=PAPER, bold=False, **options):
    return tk.Label(parent, text=text, font=_face(parent, size, bold),
                    foreground=color, background=bg, anchor="w", **options)


def _place(window, parent, width, height):
    """Size to the available desktop and center relative to the design."""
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


def ask_export(parent, title, fields, note=None):
    """Validate in place so a correction preserves the other export inputs."""
    title = title.partition(" - parameters")[0]
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.configure(bg=PAPER)
    head = tk.Frame(win, bg=INK, padx=18, pady=13)
    head.pack(fill="x")
    _label(head, title, 16, PAPER, INK, True).pack(anchor="w")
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
        if choices:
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
                entries[key].configure(state="normal" if active else "disabled")
        entries["drive"].bind("<<ComboboxSelected>>", update_drive)
        update_drive()

    answer = {}

    def accept(_event=None):
        values = {key: field.get().strip() for key, field in entries.items()}
        numbers = {}
        for key, caption, default, choices in fields:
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

    ttk.Button(actions, text="Choose file…", style="Accent.TButton",
               command=accept).pack(side="right")
    ttk.Button(actions, text="Cancel", command=win.destroy).pack(side="right", padx=7)
    win.bind("<Return>", accept)
    win.bind("<Escape>", lambda _: win.destroy())
    win.update_idletasks()
    needed = body.winfo_reqheight() + head.winfo_reqheight() + actions.winfo_reqheight() + 20
    _place(win, parent, 548, max(230, needed))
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
        edge_status = "  Below target" if edge + .001 < target else ""
        metrics = [("Copper layers", str(r["layers"])),
                   ("Foreign pad to winding", "No foreign pad" if clear is None else f"{clear:.3f} mm"),
                   (f"Leg-slot setback · target {target:.3f} mm", f"{edge:.3f} mm{edge_status}")]
        table("Via construction", ("Barrels per site", "Minimum setback winding", "Turn"),
              [(r["barrels_per_site"], *r["pcb_edge_at"])])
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
        metrics = [("Flux swing ΔB", f"{r['dB_mT']:.1f} mT"),
                   ("Flux utilization", "Unavailable" if B is None or B_ok is None
                    else f"{100 * B:.1f}%   {'Pass' if B_ok else 'Fail'}"),
                   ("Total loss", "Unavailable" if r["P_total_W"] is None
                    else f"{r['P_total_W']:.3f} W")]
        table("Copper loss and current density",
              ("Winding", "RMS (A)", "1D AC (mΩ)", "Loss (W)", "J avg (A/mm²)", "J pk (A/mm²)", "J check"),
              ((n, _number(w["I_rms"]), _number(w["R_ac_ohm"], 4, 1e3), _number(w["P_cu_W"], 4),
                _number(w["J_avg_A_mm2"], 2), _number(w["J_pk_A_mm2"], 2),
                "Pass" if w["J_ok"] else "Fail") for n, w in r["windings"].items()))
        table("Magnetic and loss quantities", ("Quantity", "Result", "Unit"), [
            ("Magnetizing inductance", _number(r["L_m_H"], 3, 1e6), "µH"),
            ("Magnetizing ripple", _number(r["dI_mag_A"], 4), "A"),
            ("Core flux limit", _number(r["B_limit_mT"], 1), "mT"),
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
    if kind in ("cap", "coupling", "op"):
        for axis in list(fig.axes):
            if not axis.axison and axis.texts:
                notes.extend(t.get_text() for t in axis.texts if t.get_text())
                axis.remove()
        slot = fig.add_gridspec(1, 1)[0]
        for axis in fig.axes:   # also update the coupling plot's twin y-axis
            axis.set_subplotspec(slot)
    if kind == "via":
        fig.subplots_adjust(left=.07, right=.96, bottom=.08, top=.92, wspace=.32, hspace=.55)
    if kind == "dcr":
        notes.extend(ax.get_title() for ax in fig.axes if ax.get_title())
    for axis in fig.axes:
        axis.title.set_color(INK)
        for edge in axis.spines.values():
            edge.set_color("#8BA0A5")
    return "\n\n".join(notes)


class AnalysisWindow(tk.Toplevel):
    """A modeless viewer whose callbacks are bound to one confirmed design."""

    def __init__(self, parent, kind, title, context, fields, render):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=PAPER)
        self.kind, self.fields, self.render = kind, fields, render
        self.context = context
        self.entries = {}
        self.result = None
        self.canvas = self.toolbar = None
        self.report_text = ""
        self._columns = 0
        self._running = False
        _place(self, parent, 1120, 756)
        self.minsize(min(510, self.winfo_screenwidth() - 24),
                     min(420, self.winfo_screenheight() - 86))
        header = tk.Frame(self, bg=INK, padx=18, pady=10)
        header.pack(fill="x")
        _label(header, title, 17, PAPER, INK, True).pack(anchor="w")
        design = _label(header, context, 10, "#C8E0DC", INK, justify="left")
        design.pack(anchor="w", pady=(1, 0))
        header.bind("<Configure>", lambda e: design.configure(wraplength=max(e.width - 40, 180)))
        self.status = tk.StringVar()
        if fields:
            controls = tk.Frame(self, bg=PAPER, padx=12, pady=7)
            controls.pack(fill="x")
            controls.columnconfigure(0, weight=1)
            self.inputs = tk.Frame(controls, bg=PAPER, width=1, height=1)
            self.inputs.grid(row=0, column=0, sticky="ew" if len(fields) > 2 else "w")
            self.field_cells = []
            for key, caption, default in fields:
                cell = tk.Frame(self.inputs, bg=PAPER)
                _label(cell, caption, 9, MUTED).pack(anchor="w")
                var = tk.StringVar(value=str(default))
                entry = ttk.Entry(cell, width=8 if len(fields) > 2 else 16, textvariable=var)
                entry.pack(fill="x")
                var.trace_add("write", lambda *_: self.status.set(
                    "Inputs changed. Select Recompute to update the displayed result."))
                self.field_cells.append(cell)
                self.entries[key] = var
            self._layout_inputs(750)
            self.inputs.bind("<Configure>", lambda e: self._layout_inputs(e.width))
            self.recompute = ttk.Button(controls, text="Recompute", style="Accent.TButton",
                                        command=self.compute)
            self.recompute.grid(row=0, column=1, padx=(10, 2), sticky="e")
            self.bind("<Return>", lambda _: self.compute())
        self.metric_bar = tk.Frame(self, bg=PALE, padx=12, pady=6)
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
        self.tabs.add(self.plot_page, text="   Plots   ")
        self.data_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.data_page, text="   Results   ")
        self.note_page = tk.Frame(self.tabs, bg=PAPER)
        self.tabs.add(self.note_page, text="   Report text   ")
        self.data = _scroll_body(self.data_page)
        notes_scroll = ttk.Scrollbar(self.note_page)
        notes_scroll.pack(side="right", fill="y")
        self.notes = tk.Text(self.note_page, wrap="word", font="TkFixedFont", bg=PAPER,
                             foreground=INK, relief="flat", padx=14, pady=12, width=1,
                             height=1, yscrollcommand=notes_scroll.set)
        self.notes.pack(fill="both", expand=True)
        self.notes.configure(state="disabled")
        notes_scroll.configure(command=self.notes.yview)
        if kind in ("coupling", "op"):
            self.tabs.select(self.data_page)
        self.status.set("Computing…")
        self.after_idle(self.compute)

    def _layout_inputs(self, width):
        cols = max(1, min(6, len(self.fields), width // 124))
        if self._columns == cols:
            return
        for i in range(max(cols, self._columns)):
            self.inputs.columnconfigure(i, weight=int(i < cols), uniform="fields" if i < cols else "")
        self._columns = cols
        for i, cell in enumerate(self.field_cells):
            cell.grid(row=i // cols, column=i % cols, sticky="ew", padx=4, pady=2)

    def compute(self):
        if self._running:
            return
        values = {}
        for key, caption, _ in self.fields:
            try:
                value = float(self.entries[key].get())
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
            self._install(fig, metrics, tables, notes, values)
            self.result = result
            if self.kind == "via":
                self.status.set("Solid rings bond to this layer. Dotted pads pass through.")
            else:
                self.status.set("Results updated." if self.fields else "")
        except (ValueError, RuntimeError, ArithmeticError, ImportError) as exc:
            self._error(str(exc))
        finally:
            self.configure(cursor="")
            self._running = False

    def _error(self, message):
        self.status_label.configure(foreground=ERROR)
        retained = " Displaying the previous result." if self.result is not None else ""
        self.status.set(message + retained)

    def _install(self, fig, metrics, tables, notes, values):
        for box in (self.plot_page, self.metric_bar, self.data):
            for child in box.winfo_children():
                child.destroy()
        for col, (caption, val) in enumerate(metrics):
            self.metric_bar.columnconfigure(col, weight=1, uniform="metrics")
            cell = tk.Frame(self.metric_bar, bg=PALE)
            cell.grid(row=0, column=col, sticky="w", padx=5)
            _label(cell, caption, 9, MUTED, PALE).pack(anchor="w")
            color = ERROR if val.endswith(("Fail", "Below target")) else TEAL
            _label(cell, val, 15, color, PALE, True).pack(anchor="w")

        text = [self.title(), self.context, "", *(f"{cap}\t{values[key]:g}" for key, cap, _ in self.fields),
                "", *(f"{label}\t{value}" for label, value in metrics)]
        for title, columns, rows in tables:
            _label(self.data, title, 11, INK, bold=True).pack(anchor="w", padx=12, pady=(12, 4))
            frame = tk.Frame(self.data, bg=PAPER)
            frame.pack(fill="x", padx=12, pady=(0, 3))
            identifiers = tuple(str(i) for i in range(len(columns)))
            tree = ttk.Treeview(frame, columns=identifiers, show="headings", selectmode="browse",
                                height=max(1, len(rows)))
            tree.tag_configure("alternate", background="#F1F6F5")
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
        self.canvas = StudioFigureCanvas(fig, master=self.plot_page)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.plot_page, pack_toolbar=False)
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.draw_idle()
        self.copy_button.configure(state="normal")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.report_text)
        self.status_label.configure(foreground=MUTED)
        self.status.set("Results copied as tab-separated text.")
