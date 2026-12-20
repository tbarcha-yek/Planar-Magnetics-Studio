"""Desktop viewer for winding-current spectra and distributed RLC studies."""
from concurrent.futures import Future
from pathlib import Path
from queue import SimpleQueue
from threading import Thread, Event
import tkinter as tk
from tkinter import filedialog, ttk

from matplotlib.figure import Figure

import planar_magnetics_help as guide
import planar_magnetics_spectrum_plots as plots
import planar_magnetics_toolkit as pm
from planar_magnetics_dialogs import (
    INK, NAVY, PALE, PAPER, MUTED, LINE, ERROR, TONES, _label, _place, _scroll_body,
    _face, StudioFigureCanvas, tile_row, _solve_numeric,
)
from planar_magnetics_frequency import LOSS, SWEEP, FIXED, REBUILD, MODELS
from planar_magnetics_frequency_report import drive_summary, format_value, tables_for, notes_for, report_text
from planar_magnetics_waveforms import read_waveforms

DRIVE = "Current waveforms"
POWER = "Harmonic loss plot"
CURVE = "Impedance plot"
NOTES = "Setup and limits"


def _wrapped(parent, text="", color=MUTED, bg=PAPER, pad=6):
    label = _label(parent, text, 9, color, bg, justify="left", wraplength=220, padx=pad, pady=4)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(90, e.width-2*pad-4)))
    return label


def _tile(title, value, sub, tone="ink"):
    return dict(label=title, value=value, sub=sub, tone=tone)


def _tiles(data):
    sweep = data["sweep"]
    if sweep is not None:
        peaks = sweep["peaks_hz"]
        return [_tile("Driven port", data["driven"], "1 A RMS"),
                _tile("First |Z| peak", f"{peaks[0]/1e6:.5g} MHz" if len(peaks) else "None found",
                      "In selected range", "navy"),
                _tile("Field solves", "Fixed R, L" if sweep["fixed"] else "Per point",
                      f'{len(sweep["f_hz"])} samples')]
    loss = data["loss"]
    pct = loss["ac_resolved"]*100
    return [_tile("Copper", f'{loss["P_W"]*1e3:.5g} mW', f'DC {loss["P_dc_W"]*1e3:.4g} mW', "navy"),
            _tile("AC copper", f'{loss["P_ac_W"]*1e3:.5g} mW', f'Through H{loss["harmonics"]}'),
            _tile("Dielectric", f'{loss["P_dielectric_W"]*1e3:.4g} mW' if data["caps"] else "Off",
                  "Separate from Cu"),
            _tile("AC I² retained", f'{pct:.4g}%', "Lowest winding", "warn" if pct < 99 else "navy")]


class FrequencyWindow(tk.Toplevel):
    """The left form and the results share a frozen design, never the wizard variables."""
    def __init__(self, parent, study, context, values):
        super().__init__(parent, bg=PAPER)
        self.title("Harmonics & RLC")
        self.study, self.context = study, context
        self.colors = pm.winding_colors(study.plan)
        self.scale = max(1., self.winfo_fpixels("1i") / 96.)
        _place(self, parent, 1220, 818)
        self.minsize(min(int(510*self.scale), self.winfo_screenwidth()-24),
                     min(int(430*self.scale), self.winfo_screenheight()-86))
        self.entries = {k: (tk.BooleanVar(self, value=v) if k in ("rlc", "fringe") else tk.StringVar(self, value=v))
                        for k, v in {"fringe": False, **values}.items()}
        self.result = self.future = self._stop = self._poll_id = self._preview_id = None
        self.report_text = ""
        self._compact = None
        self._view_inputs = True
        self.table_data = {}
        self._build()
        self._form()
        for key, var in self.entries.items():
            var.trace_add("write", lambda *_, k=key: self._edited(k))
        self.bind("<Configure>", self._fit, add="+")
        self.bind("<Destroy>", self._closed, add="+")
        self.bind("<Control-Return>", lambda e: self.compute())
        guide.bind_help(self, self._topic)
        self._preview_id = self.after_idle(self._preview)

    def _topic(self):
        return "rlc" if self.entries["mode"].get() == SWEEP else "harmonics"

    def _build(self):
        head = tk.Frame(self, bg=PAPER, padx=15, pady=9)
        head.pack(fill="x")
        guide.button(head, self._topic, full=True).pack(side="right")
        self.toggle = ttk.Button(head, text="Results →", command=self._toggle)
        self.heading = _label(head, "Harmonics & RLC", 16, NAVY, PAPER, True)
        self.heading.pack(anchor="w")
        info = _label(head, self.context, 9, MUTED, PAPER, justify="left", wraplength=400)
        info.pack(anchor="w")
        head.bind("<Configure>", lambda e: info.configure(wraplength=max(130, e.width-235*self.scale)))
        tk.Frame(self, height=1, bg=LINE).pack(fill="x")
        foot = tk.Frame(self, bg=PALE, padx=8, pady=6)
        foot.pack(side="bottom", fill="x")
        self.run = ttk.Button(foot, text="Calculate", style="Accent.TButton", command=self.compute)
        self.run.pack(side="left", padx=3)
        self.stop = ttk.Button(foot, text="Stop", command=self.cancel, state="disabled", width=6)
        self.stop.pack(side="left", padx=2)
        self.copy_button = ttk.Button(foot, text="Copy results", command=self.copy, state="disabled")
        self.copy_button.pack(side="right", padx=3)
        self.status = _wrapped(foot, bg=PALE)
        self.status.pack(side="left", fill="x", expand=True)
        self.main = body = tk.Frame(self, bg=LINE)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        self.left = tk.Frame(body, bg=PAPER)
        self.right = right = tk.Frame(body, bg=PAPER, padx=10, pady=8)
        self.form = _scroll_body(self.left)
        self.form.columnconfigure(0, weight=1)
        bar = tk.Frame(right, bg=PAPER)
        bar.pack(fill="x", pady=(0, 6))
        _label(bar, "Show", 10, MUTED).pack(side="left", padx=(2, 8))
        self.picker = ttk.Combobox(bar, state="readonly", width=22)
        self.picker.pack(side="left", fill="x", expand=True)
        self.picker.bind("<<ComboboxSelected>>", lambda e: self._display())
        self.summary = tk.Frame(right, bg=PAPER)
        self.banner = _wrapped(right, bg=PALE)
        self.banner.pack(fill="x", pady=(0, 5))
        self.stage = stage = tk.Frame(right, bg=PAPER)
        stage.pack(fill="both", expand=True)
        self.figure = Figure(figsize=(8, 4.5), dpi=100, facecolor=PAPER)
        self.canvas = StudioFigureCanvas(self.figure, stage)
        self.chart = self.canvas.get_tk_widget()
        self.chart.configure(width=1, height=1)
        self.table = tk.Frame(stage, bg=PAPER)
        self.table.columnconfigure(0, weight=1)
        self.table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(self.table, show="headings", selectmode="browse", height=1)
        self.tree.grid(sticky="nsew", row=0, column=0)
        for orient, col, row, setter, view in (("horizontal", 0, 1, "xscrollcommand", self.tree.xview),
                                               ("vertical", 1, 0, "yscrollcommand", self.tree.yview)):
            bar = ttk.Scrollbar(self.table, orient=orient, command=view)
            bar.grid(row=row, column=col, sticky="ew" if col == 0 else "ns")
            self.tree.configure(**{setter: bar.set})
        style = ttk.Style(self.tree)
        style.configure("Study.Treeview", rowheight=int(26*self.scale), font=_face(self, 9))
        style.configure("Study.Treeview.Heading", font=_face(self, 9, True))
        self.tree.configure(style="Study.Treeview")
        self.tree.tag_configure("alt", background=PALE)
        self.notes_box = tk.Frame(stage, bg=PAPER)
        self.notes = tk.Text(self.notes_box, font=_face(self, 10), bg=PAPER, fg=INK, width=1, height=1,
                             wrap="word", relief="flat", padx=12, pady=9, spacing3=8)
        scroll = ttk.Scrollbar(self.notes_box, orient="vertical", command=self.notes.yview)
        scroll.pack(side="right", fill="y")
        self.notes.configure(yscrollcommand=scroll.set)
        self.notes.pack(fill="both", expand=True)

    def _fit(self, event):
        if event.widget != self or event.width < 2:
            return
        compact = event.width < 930*self.scale
        if compact != self._compact:
            self._compact = compact
            self._arrange()
        small = event.height < 590*self.scale
        if small:
            self.summary.pack_forget()
        elif self.result and not self.summary.winfo_manager():
            self.summary.pack(before=self.banner, fill="x", pady=(0, 5))

    def _toggle(self):
        self._view_inputs = not self._view_inputs
        self._arrange()

    def _arrange(self):
        self.left.grid_forget()
        self.right.grid_forget()
        self.main.columnconfigure(0, weight=int(bool(self._compact)),
                                  minsize=0 if self._compact else int(330*self.scale))
        self.main.columnconfigure(1, weight=0 if self._compact else 1)
        if self._compact:
            self.toggle.configure(text="Results →" if self._view_inputs else "← Inputs")
            self.toggle.pack(side="right", padx=6, before=self.heading)
            (self.left if self._view_inputs else self.right).grid(row=0, column=0, sticky="nsew")
        else:
            self.toggle.pack_forget()
            self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 1))
            self.right.grid(row=0, column=1, sticky="nsew")

    def _form(self):
        for child in self.form.winfo_children():
            child.destroy()
        v = self.values()
        sweeping = v["mode"] == SWEEP
        rlc = sweeping or v["rlc"]
        self.widgets = {}
        row = 0
        def line():
            nonlocal row
            frame = tk.Frame(self.form, bg=PAPER)
            frame.grid(row=row, column=0, sticky="ew", padx=10, pady=3)
            row += 1
            return frame

        def heading(title, topic):
            frame = line()
            guide.button(frame, topic).pack(side="right")
            _label(frame, title, 10, NAVY, PAPER, True).pack(side="left", pady=(5, 2))

        def fields(*specs):
            frame = line()
            for i, (key, text, *options) in enumerate(specs):
                frame.columnconfigure(i, weight=1, uniform="fields")
                cell = tk.Frame(frame, bg=PAPER)
                cell.grid(row=0, column=i, sticky="ew", padx=(6 if i else 0, 0))
                if text:
                    _label(cell, text, 9, MUTED).pack(anchor="w")
                var = self.entries[key]
                if options:
                    item = ttk.Combobox(cell, textvariable=var, values=tuple(options[0]), width=6, state="readonly")
                    if key in ("shape", "mode", "model", "sweep"):
                        item.bind("<<ComboboxSelected>>", lambda e: self._refresh_form())
                else:
                    item = ttk.Entry(cell, textvariable=var, width=5)
                item.bind("<FocusIn>", self._reveal, add="+")
                item.pack(fill="x")
                self.widgets[key] = item

        def pick(key, caption):
            frame = line()
            ttk.Button(frame, text=caption, command=lambda: self.browse(key)).pack(side="left")
            if v[key]:
                ttk.Button(frame, text="Clear", width=-6,
                           command=lambda: self._clear_path(key)).pack(side="right")
                _wrapped(line(), Path(v[key]).name, NAVY).pack(fill="x")

        heading("Analysis", self._topic())
        fields(("mode", "", (LOSS, SWEEP)))
        fields(("model", "Winding model", self.study.models))
        fields(("mesh", "Field mesh", ("Standard", "Fine")))
        if MODELS[v["model"]] == "plated":
            _wrapped(line(), "Thin-wall estimate for link vias. Device terminals bypass the feed vias. "
                     "Allow extra time for each field solve.").pack(fill="x")
        alert = pm.field_model_warning(MODELS[v["model"]], self.study.geometry["t_adh_um"])
        if alert:
            _wrapped(line(), alert, TONES["warn"]).pack(fill="x")
        optional_ramp = not sweeping and self.study.has_joint and v["shape"] in ("Flyback", "DC plus ripple")
        if v["model"] == "1D foil network" and not (optional_ramp and v["fringe"]):
            self.widgets["mesh"].configure(state="disabled")
        if sweeping:
            fields(("sweep", "Frequency dependence", (FIXED, REBUILD)))
            fields(("driven", "Input port", self.study.names), ("t", "Copper °C"))
            if v["sweep"] == FIXED:
                fields(("f", "R and L reference (kHz)"))
            fields(("low", "Start kHz"), ("high", "Stop kHz"), ("count", "Points"))
            if v["sweep"] == REBUILD:
                _wrapped(line(), "Each point needs a field solution. Start with a short sweep.").pack(fill="x")
        else:
            fields(("f", "Frequency (kHz)"), ("t", "Copper °C"))
            heading("Excitation", "harmonics")
            fields(("shape", "Winding currents", self.study.shapes))
            if v["shape"] == "Current file":
                pick("file", "Open CSV or TSV…")
            elif v["shape"] == "Sine":
                for n in self.study.names:
                    fields(("amp_"+n, n+" RMS (A)"), ("phase_"+n, "Phase (°)"))
            else:
                pulse = [("on", "On time (µs)")]
                if v["shape"] != "Forward pulses":
                    pulse.insert(0, ("v", "On voltage (V)"))
                fields(*pulse)
                if optional_ramp:
                    ttk.Checkbutton(line(), text="Use 2D inductance for ramp",
                                    variable=self.entries["fringe"], command=self._refresh_form).pack(anchor="w")
                    if v["fringe"]:
                        _wrapped(line(), "Calculate uses 100 Hz open self-inductance with fringing and "
                                 "leakage. The preview uses static inductance.").pack(fill="x")
                for i in range(0, len(self.study.names), 2):
                    fields(*( ("amp_"+n, n+" RMS (A)") for n in self.study.names[i:i+2]))
            if v["shape"] != "Sine":
                fields(("h", "Highest harmonic"))
        heading("Distributed network", "rlc")
        if not sweeping:
            ttk.Checkbutton(line(), text="Include distributed capacitance", variable=self.entries["rlc"],
                            command=self._refresh_form).pack(anchor="w")
        if rlc:
            fields(("sections", "Sections per foil"))
            pick("capfile", "Open Q3D layer C…")
            if not v["capfile"]:
                _label(line(), "Using Studio layer capacitance", 9, MUTED).pack(anchor="w")
            for n in self.study.names:
                shunt = [("shunt_"+n, n+" shunt (pF)")]
                if sweeping:
                    shunt.append(("load_"+n, n+" load (Ω)"))
                fields(*shunt)
            _wrapped(line(), "Each shunt is across its winding. " +
                     ("A blank load leaves the port externally open." if sweeping else
                      "Leave at 0 pF if the imported current already excludes that external path.")).pack(fill="x")
        self.form.master.yview_moveto(0)

    def _refresh_form(self):
        self.after_idle(self._form)

    def _reveal(self, event):
        viewport, widget = self.form.master, event.widget
        y = widget.winfo_rooty() - self.form.winfo_rooty()
        if y < viewport.canvasy(0) or y + widget.winfo_height() > viewport.canvasy(viewport.winfo_height()):
            viewport.yview_moveto(max(0, y-48) / max(self.form.winfo_height(), 1))

    def values(self):
        return {k: v.get() for k, v in self.entries.items()}

    def _clear_path(self, key):
        self.entries[key].set("")
        self._form()

    def browse(self, key):
        current = key == "file"
        path = filedialog.askopenfilename(parent=self, title="One current period" if current else "Layer capacitance",
                filetypes=[("Data files", "*.csv *.tsv *.txt *.dat"), ("All files", "*")])
        if not path:
            return
        if current:
            try:
                sample = read_waveforms(path, self.study.names)
            except (ValueError, OSError) as exc:
                self._status(str(exc), ERROR)
                return
            self.entries["f"].set(f'{sample["f_hz"]*1e-3:.12g}')
        self.entries[key].set(path)
        self._form()

    def _status(self, text, color=MUTED):
        self.status.configure(text=text, foreground=color)

    def _edited(self, key):
        if self.future:
            self.cancel()
        self.result = None
        self.report_text = ""
        self.table_data = {}
        self.summary.pack_forget()
        self.copy_button.configure(state="disabled")
        self.picker.configure(values=(), state="disabled")
        self.picker.set("")
        # Never present a solved plot or a clipboard table for a previous setup.
        self._clear_stage()
        self.banner.configure(text="Inputs changed. Select Calculate to update the results.", foreground=MUTED)
        if self._preview_id is not None:
            self.after_cancel(self._preview_id)
        self._preview_id = self.after(240, self._preview)

    def _clear_stage(self):
        for widget in (self.chart, self.table, self.notes_box):
            widget.pack_forget()

    def _text(self, lines):
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", "\n".join(lines))
        self.notes.configure(state="disabled")
        self.notes.yview_moveto(0)
        self.notes_box.pack(fill="both", expand=True)

    def _preview(self):
        self._preview_id = None
        self._clear_stage()
        if self.future or self.result:
            return
        self.picker.configure(values=(), state="disabled")
        self._status("Ready to calculate.")
        if self.entries["mode"].get() == SWEEP:
            self.picker.set("Sweep setup")
            self.banner.configure(text="Choose a drive port and frequency range, then select Calculate.", foreground=NAVY)
            self._text(["Impedance seen from the selected winding",
                        "The solver injects 1 A RMS at the selected port and shows the magnitude and phase of its voltage divided by that current.",
                        "Leave loads blank for open ports. Use shunt capacitance for a fixed diode or probe capacitance across a winding.",
                        "Start with R and L held at a reference frequency to locate candidate resonances. Recompute R and L over a narrower range to check them. A sparse grid may miss sharp peaks."])
            return
        self.picker.set(DRIVE)
        try:
            source = self.study.excitation(self.values())
            self._show_drive(source)
        except (ValueError, OSError, ArithmeticError) as exc:
            self.banner.configure(text=str(exc), foreground=ERROR)
            self._status("Check excitation inputs.", ERROR)

    def _show_drive(self, source):
        self.chart.pack(fill="both", expand=True)
        plots.draw_waveform(self.figure, source["segments"], source["f_hz"], self.study.turns, self.colors)
        self.canvas.draw_idle()
        self.banner.configure(text="   ".join(filter(None, [source["description"], source["note"],
                                                            *source["warnings"]])),
                              foreground=TONES["warn"] if source["warnings"] else NAVY)

    def compute(self):
        if self.future:
            return
        if self._preview_id is not None:
            self.after_cancel(self._preview_id)
            self._preview_id = None
        if self._compact and self._view_inputs:
            self._toggle()
        self.run.configure(state="disabled")
        self.stop.configure(state="normal")
        self.copy_button.configure(state="disabled")
        self.picker.configure(state="disabled")
        self.summary.pack_forget()
        self.result = None
        self.report_text = ""
        self.table_data = {}
        self._clear_stage()
        self.picker.set("Calculating…")
        self.banner.configure(text="Building the field model. The first frequency can take longer while Studio prepares the geometry.", foreground=NAVY)
        self._status("Preparing calculation…", NAVY)
        v = self.values()
        study, messages = self.study, SimpleQueue()
        self._messages = messages
        self.future, self._stop = Future(), Event()

        def job(stopped):
            return study.solve(v, stopped=stopped, progress=lambda *args: messages.put(args))
        Thread(target=_solve_numeric, args=(job, self._stop, self.future), daemon=True).start()
        self._poll_id = self.after(65, self._poll)

    def cancel(self):
        if self._stop:
            self._stop.set()
            self.stop.configure(state="disabled")
            self._status("Stopping after the current field solve…", TONES["warn"])

    def _closed(self, event):
        if event.widget is self:
            if self._stop:
                self._stop.set()
            for job in (self._poll_id, self._preview_id):
                if job is not None:
                    self.after_cancel(job)

    def _poll(self):
        self._poll_id = None
        if not self.future.done():
            while not self._messages.empty():
                k, total, freq = self._messages.get()
                if not self._stop.is_set():
                    self._status(f"Solving {k} of {total}  ·  {freq/1e3:.7g} kHz", NAVY)
            self._poll_id = self.after(85, self._poll)
            return
        done, cancelled = self.future, self._stop.is_set()
        self.future = self._stop = None
        self.run.configure(state="normal")
        self.stop.configure(state="disabled")
        if self._preview_id is not None:
            self.after_cancel(self._preview_id)
            self._preview_id = None
        if cancelled:
            self._preview()
            self._status("Stopped. No partial results saved.", TONES["warn"])
            return
        try:
            data = done.result()
            self.table_data = tables_for(data)
            self.report_text = report_text(data, self.context)
        except Exception as exc:
            self._clear_stage()
            self.banner.configure(text=str(exc) or type(exc).__name__, foreground=ERROR)
            self.picker.set("Check inputs")
            self._status("Calculation incomplete.", ERROR)
            return
        self.result = data
        tile_row(self.summary, _tiles(data))
        if self.winfo_height() >= 590*self.scale:
            self.summary.pack(before=self.banner, fill="x", pady=(0, 5))
        choices = [CURVE] if data["sweep"] is not None else [POWER, DRIVE]
        self.picker.configure(values=(*choices, *self.table_data, NOTES), state="readonly")
        self.picker.current(0)
        self.copy_button.configure(state="normal")
        self._status(f'{data["model"]} · {data["temperature"]:g} °C · device terminals')
        self._display()

    def _display(self):
        if not self.result:
            return
        self._clear_stage()
        view, data = self.picker.get(), self.result
        if view == DRIVE:
            self._show_drive(data["source"])
            return
        if view == NOTES:
            self.banner.configure(text="Solve assumptions and reporting limits", foreground=NAVY)
            self._text(notes_for(data))
            return
        sweep = data["sweep"]
        if sweep is not None:
            warning = False
            note = ("R and L fixed at %.6g kHz. Refine suspected peaks with a new field solve at each frequency." %
                    (data["f_hz"]/1e3) if sweep["fixed"] else
                    "R and L recomputed at each point. Peaks are sampled estimates. Narrow peaks may fall between samples.")
            if view == "Impedance peaks" and not len(sweep["peaks_hz"]):
                note = "No interior impedance maximum detected. Check the range and sample spacing."
        else:
            source, loss = data["source"], data["loss"]
            warning = bool(source["warnings"]) or loss["ac_resolved"] < .99
            if source["warnings"]:
                note = source["warnings"][0] + " See Setup and limits."
            else:
                note = (f'{loss["f0_hz"]/1e3:g} kHz · ' +
                        ("Distributed RLC" if data["caps"] else "Magnetic field only") + " · " +
                        ("Higher orders are excluded. Increase the cutoff to check convergence." if loss["ac_resolved"] < 1-1e-10
                         else "AC heat uses the phase of every winding."))
            if view == "Phasors":
                note = "RMS values. Cap A is the magnitude of the difference between the port and mean coil phasors."
            if view == "Port voltages":
                note = "RMS voltage required to impose these currents. Only retained frequencies contribute."
            if view == "Field matrices":
                note = "Device R and L before adding capacitance. Zero-current harmonics need no matrix."
            if view == "Foil sections":
                note = "Signed RMS phasors along each physical foil. Section 1 starts at IN. Layer numbers include blanks."
            if view == "Harmonics":
                note = "Each row is one AC order. No C gives copper loss at the same drive with all capacitances removed."
            if view in (POWER, "Port voltages"):
                screen = data["screen"]
                if screen["exceeds"]:
                    warning = True
                    note = "Saturation warning. " + drive_summary(screen) + ". See Setup and limits."
                else:
                    note = drive_summary(screen) + ". DC flux unknown. " + note
        if data["model_warning"] and view in (POWER, CURVE):
            warning = True
            note += " " + data["model_warning"]
        self.banner.configure(text=note, foreground=TONES["warn"] if warning else NAVY)
        if view in (POWER, CURVE):
            self.chart.pack(fill="both", expand=True)
            if view == POWER:
                plots.draw_harmonics(self.figure, data["loss"], self.colors)
            else:
                plots.draw_sweep(self.figure, sweep, data["driven"])
            self.canvas.draw_idle()
        else:
            titles, rows = self.table_data[view]
            self.tree.delete(*self.tree.get_children())
            keys = [str(i) for i in range(len(titles))]
            self.tree.configure(columns=keys)
            for key, text in zip(keys, titles):
                width = int(max(76 if key != "0" else 56, len(text)*8+20)*self.scale)
                self.tree.heading(key, text=text)
                self.tree.column(key, minwidth=width, width=width, anchor="center" if key=="0" else "e")
            for i, row in enumerate(rows):
                self.tree.insert("", "end", values=[format_value(x) for x in row],
                                 tags=("alt",) if i%2 else ())
            self.table.pack(fill="both", expand=True)
            self.tree.yview_moveto(0)
            self.tree.xview_moveto(0)

    def copy(self):
        if self.result and self.report_text:
            self.clipboard_clear()
            self.clipboard_append(self.report_text)
            self._status("Copied all tables and assumptions as tab-separated text.")
