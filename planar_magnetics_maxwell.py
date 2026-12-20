"""Maxwell comparison page of the AC resistance window.

Terminal selection, changing a loss drive and editing a measurement are all
postprocessing operations. Each page owns its references and solved inputs.
"""
import tkinter as tk
from tkinter import ttk

import planar_magnetics_help as guide
from planar_magnetics_comparison import compare, matching_heat
from planar_magnetics_dialogs import (
    INK, LINE, MUTED, NAVY, PALE, PAPER, TONES, _label, _scroll_body,
)
from planar_magnetics_reference_entry import ask_reference
from planar_magnetics_references import plated_reference_2026

TERMINALS = {
    "device": "Device terminals",
    "pcb": "Top-fed PCB",
    "jumper": "Jumper terminals",
    "boundary": "Boundary terminals",
}
DETAILS = {
    "device": "Studio ports include inter-turn connections and omit terminal feed vias. "
              "Closed rings use different geometry.",
    "pcb": "Includes terminal vias. External lead heat is excluded.",
    "jumper": "Includes pins and jumper copper. Studio L omits the jumper field, so the two L matrices are diagnostic only.",
    "boundary": "Includes the straight leads to the boundary.",
}
INPUT_DRIVE = "Use AC inputs"
PRESETS = ("Primary only · 1 A peak", "Secondary only · 1 A peak", "Balanced · 1 A peak")
NEW_DATA = "2026 R1.4"
ORIGINAL = "Original"
MISSING = "—"


def _number(value, digits=6):
    if value is None:
        return MISSING
    if value != 0 and (abs(value) < 10**(1-digits) or abs(value) >= 1e6):
        return f"{value:.5g}"
    return f"{value:.{digits}f}"


def _error(cell):
    if cell.error is None:
        return MISSING
    # Explicitly distinguish a miss just above 5% from a pass at exactly 5%.
    if not cell.passed and abs(cell.error) < 5.005:
        return (">+5.00%" if cell.error > 0 else "<−5.00%")
    return f"{cell.error:+.2f}%".replace("-", "−")


def _score(cells):
    scored = [cell.passed for cell in cells if cell.passed is not None]
    if not scored:
        return "Unscored", MUTED
    return (f"{sum(scored)}/{len(scored)} within 5%",
            TONES["ok"] if all(scored) else TONES["bad"])


def _color(cell):
    return MUTED if cell.passed is None else TONES["ok" if cell.passed else "bad"]


def _note(parent, text, color=MUTED):
    note = _label(parent, text, 9, color, justify="left", wraplength=420)
    note.pack(fill="x", pady=(1, 2))
    note.bind("<Configure>", lambda e: note.configure(wraplength=max(e.width-6, 100)))


def _section(parent, title, cells):
    panel = tk.Frame(parent, bg=PAPER, highlightbackground=LINE, highlightthickness=1)
    head = tk.Frame(panel, bg=PALE, padx=9, pady=4)
    head.pack(fill="x")
    _label(head, title, 10, NAVY, PALE, True).pack(side="left")
    score, color = _score(cells)
    _label(head, score, 9, color, PALE, True).pack(side="right")
    # A narrow monitor or many ports can make a matrix wider than the tab.
    frame = tk.Canvas(panel, bg=PAPER, height=1, width=1, highlightthickness=0)
    frame.pack(fill="x")
    grid = tk.Frame(frame, bg=PAPER)
    item = frame.create_window((0, 0), anchor="nw", window=grid)
    bar = ttk.Scrollbar(panel, orient="horizontal", command=frame.xview)
    frame.configure(xscrollcommand=bar.set)

    def fit(event):
        width, height = grid.winfo_reqwidth(), grid.winfo_reqheight()
        width = max(width, frame.winfo_width())
        if frame.winfo_height() != height:
            frame.configure(height=height)
        frame.itemconfigure(item, width=width)
        frame.configure(scrollregion=(0, 0, width, height))
        if width > frame.winfo_width():
            bar.pack(fill="x")
        else:
            bar.pack_forget()

    for widget in (frame, grid):
        widget.bind("<Configure>", fit)
    return panel, grid


def _cell(grid, row, col, text, *, bg=PAPER, fg=INK, bold=False, left=False, span=1):
    label = _label(grid, text, 9, fg, bg, bold, padx=8, pady=2)
    label.configure(anchor="w" if left else "e")
    label.grid(row=row, column=col, sticky="nsew", rowspan=span)


def _header(grid, columns, fixed=1):
    for col, title in enumerate(columns):
        _cell(grid, 0, col, title, bg=NAVY, fg="white", bold=True, left=col < fixed)
        if col >= fixed:
            grid.columnconfigure(col, weight=1, uniform="values")


def _matrix(parent, title, names, matrix):
    unique = [cell for i, row in enumerate(matrix) for cell in row[i:]]
    panel, grid = _section(parent, title, unique)
    _header(grid, ["Port", "Source", *names], fixed=2)
    for i, (name, cells) in enumerate(zip(names, matrix)):
        bg = PAPER if i % 2 == 0 else "#F4F7FB"
        start = 1 + i*3
        _cell(grid, start, 0, name, bg=bg, fg=NAVY, bold=True, left=True, span=3)
        for k, source in enumerate(("Studio", "Maxwell", "Error")):
            _cell(grid, start+k, 1, source, bg=bg, left=True, fg=MUTED)
        for col, cell in enumerate(cells, 2):
            _cell(grid, start, col, _number(cell.studio), bg=bg, bold=True)
            _cell(grid, start+1, col, _number(cell.maxwell), bg=bg)
            _cell(grid, start+2, col, _error(cell), bg=bg, bold=True, fg=_color(cell))
    return panel


def _losses(parent, names, amps, data):
    cells = [*data["loss"], data["total"]]
    panel, grid = _section(parent, "Copper loss (mW)", cells)
    _header(grid, ("Winding", "A RMS", "Studio", "Maxwell", "Error"))
    for row, (name, current, cell) in enumerate(zip((*names, "Total"), (*amps, None), cells), 1):
        total = current is None
        bg = PALE if total else PAPER
        _cell(grid, row, 0, name, left=True, bold=True, fg=NAVY, bg=bg)
        _cell(grid, row, 1, "" if total else _number(current), bg=bg)
        _cell(grid, row, 2, _number(cell.studio), bold=total, bg=bg)
        _cell(grid, row, 3, _number(cell.maxwell), bold=total, bg=bg)
        _cell(grid, row, 4, _error(cell), fg=_color(cell), bold=True, bg=bg)
    panel.pack(fill="x", pady=(7, 3))


def _tsv(context, terminal, source, notes, names, amps, data):
    lines = ["Maxwell comparison", context, terminal, source, *notes,
             "Signed error (%) = 100 × (Studio − Maxwell) / abs(Maxwell). Limit ±5%."]
    for key, title in (("R", "AC resistance (mΩ)"), ("L", "Inductance (µH)")):
        lines.extend(["", title, "Row\tColumn\tStudio\tMaxwell\tError (%)\tWithin 5%"])
        for name, row in zip(names, data[key]):
            for col, cell in zip(names, row):
                lines.append(f"{name}\t{col}\t{_values(cell)}")
    lines.extend(["", "Copper loss (mW)", "Winding\tI (A RMS)\tStudio\tMaxwell\tError (%)\tWithin 5%\tOf Studio, fixture (mW)"])
    for name, amp, cell, added in zip(names, amps, data["loss"], data["fixture_mw"]):
        lines.append(f"{name}\t{amp:.10g}\t{_values(cell)}\t{added:.10g}")
    lines.append(f"Total\t\t{_values(data['total'])}\t{sum(data['fixture_mw']):.10g}")
    return "\n".join(lines)


def _values(cell):
    values = ["" if v is None else f"{v:.12g}" for v in (cell.studio, cell.maxwell, cell.error)]
    return "\t".join(values + [{True: "Yes", False: "No", None: ""}[cell.passed]])


class MaxwellPage(tk.Frame):
    """A report for a selected terminal and drive, independent of the Plots page."""
    def __init__(self, window):
        super().__init__(window.tabs, bg=PAPER)
        self.window = window
        self.help_topic = "maxwell"
        self.result = None
        self.data = None
        self.report_text = ""
        self.custom = {}
        self.mode = None
        self._last_inputs = None
        body = _scroll_body(self)
        self.body = body
        controls = tk.Frame(body, bg=PAPER)
        controls.pack(fill="x", padx=10, pady=(5, 1))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)
        self.terminal = self._picker(controls, 0, "Terminals", tuple(TERMINALS.values()))
        self.drive = self._picker(controls, 1, "Loss drive", (INPUT_DRIVE,))
        self.actions = tk.Frame(controls, bg=PAPER)
        self.edit = ttk.Button(self.actions, text="Enter Maxwell…", command=self._edit)
        self.edit.pack(side="left")
        self.reset = ttk.Button(self.actions, text="Reset", command=self._reset)
        guide.button(self.actions, "maxwell").pack(side="right", padx=(6, 0))
        self.actions.grid(row=1, column=2, sticky="e", padx=(6, 0))
        self.preset = ttk.Button(controls, text="Use 500 kHz / 100 °C", command=self._use_preset)
        self.preset.grid(row=1, column=3, sticky="e", padx=(6, 0))
        self.dataset = tk.StringVar(self, value=NEW_DATA)
        self.sources = tk.Frame(controls, bg=PAPER)
        _label(self.sources, "Maxwell data", 9, MUTED).pack(side="left", padx=(0, 8))
        for label in (NEW_DATA, ORIGINAL):
            ttk.Radiobutton(self.sources, text=label, value=label, variable=self.dataset,
                            command=self.refresh).pack(side="left", padx=(0, 8))
        controls.bind("<Configure>", self._layout)
        self.controls = controls
        self.display = tk.Frame(body, bg=PAPER)
        self.display.pack(fill="x", padx=10, pady=2)
        _note(self.display, "Results will appear after the first solve.")
        self.edit.state(["disabled"])
        self.preset.grid_remove()
        self.terminal.set(TERMINALS["device"])
        self.drive.set(INPUT_DRIVE)

    def add_foil_actions(self, export, compare_file):
        """Closed-ring cases are separate from the selected PCB terminal and drive."""
        bar = tk.Frame(self.controls, bg=PAPER)
        bar.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(6, 2))
        self.foil_export = ttk.Button(bar, text="Export foil circuit…",
            command=lambda: export.choose(self.window, self.settings if self.result else None))
        self.foil_compare = ttk.Button(bar, text="Compare foil currents…",
            command=lambda: compare_file(self.window))
        self.foil_export.pack(side="left")
        self.foil_compare.pack(side="left", padx=(6, 0))

    def _picker(self, parent, col, title, choices):
        _label(parent, title, 9, MUTED).grid(row=0, column=col, sticky="w", padx=(0, 5))
        combo = ttk.Combobox(parent, state="disabled", width=6, values=choices)
        combo.grid(row=1, column=col, sticky="ew", padx=(0, 5))
        combo.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        return combo

    def _layout(self, _event=None):
        preset = self.result and self.result["benchmark_design"] and not self.result["maxwell"]
        wide = self.controls.winfo_width() >= (795 if preset else 640)*self.window._scale
        self.actions.grid(row=1 if wide else 2, column=2 if wide else 0,
                          sticky="e" if wide else "w", padx=(5, 0) if wide else 0, pady=(0 if wide else 4, 0))
        if preset:
            self.preset.grid(row=1 if wide else 2, column=3 if wide else 1, sticky="e", pady=(0 if wide else 4, 0))
        else:
            self.preset.grid_remove()

    def _use_preset(self):
        self.window.entries["f"].set("500")
        self.window.entries["t"].set("100")
        self.window.compute()

    def install(self, result, values):
        self.result = result
        self.refs_2026 = plated_reference_2026(result)
        self.settings = values
        self.names = tuple(result["matrix"]["names"])
        self.inputs = tuple(result["drive"]["currents"][name] for name in self.names)
        self.drives = {INPUT_DRIVE: self.inputs}
        if result["maxwell"]:
            for label, (currents, _) in zip(PRESETS, result["maxwell"]["pcb"]["drives"]):
                self.drives[label] = tuple(currents)
        was_sample = len(self.drive["values"]) > 1
        self.terminal.configure(state="readonly")
        self.drive.configure(values=tuple(self.drives), state="readonly")
        inputs = self.inputs, result["drive"]["kind"]
        if inputs != self._last_inputs or was_sample != bool(result["maxwell"]):
            use_balanced = result["maxwell"] and result["drive"]["kind"] == "balanced"
            self.drive.set(PRESETS[-1] if use_balanced else INPUT_DRIVE)
        self._last_inputs = inputs
        if self.mode is None:
            boundary = result["terminals"]["boundary"]
            default = "boundary" if result["benchmark_design"] and "unavailable" not in boundary else "device"
            self.terminal.set(TERMINALS[default])
        self._layout()
        self.refresh()

    def refresh(self):
        if not self.result:
            return
        self.mode = tuple(TERMINALS)[self.terminal.current()]
        self.amps = self.drives[self.drive.get()]
        report = self.result["terminals"][self.mode]
        saved = self.result["maxwell"].get(self.mode)
        self.key = (self.mode, self.settings["f"], self.settings["t"])
        paired = self.mode in self.refs_2026
        if paired:
            self.sources.grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))
            self.key += (self.dataset.get(),)
            if self.dataset.get() == NEW_DATA:
                saved = self.refs_2026[self.mode]
            if self.mode == "pcb":
                # Both datasets isolate PCB heating inside the boundary solve.
                report = self.result["terminals"]["boundary"]["board"]
        else:
            self.sources.grid_remove()
        self.reference = self.custom.get(self.key, saved)
        if self.key in self.custom:
            self.reset.pack(side="left", after=self.edit, padx=(4, 0))
        else:
            self.reset.pack_forget()
        self._layout()
        for widget in self.display.winfo_children():
            widget.destroy()
        self.report_text = ""
        self.data = None
        self.edit.state(["disabled"] if "unavailable" in report else ["!disabled"])
        context = f"{self.settings['solver']}  ·  {self.key[1]:g} kHz  ·  {self.key[2]:g} °C"
        if report.get("mesh") and not self.settings["solver"].startswith("1D"):
            context += f"  ·  {report['mesh']} mesh"
        if "unavailable" in report:
            _note(self.display, report["unavailable"], TONES["warn"])
            self.report_text = "\n".join((context, self.terminal.get(), report["unavailable"]))
            return
        if self.key in self.custom:
            source = "Entered Maxwell reference"
        elif self.reference:
            source = "PM_FWX_01 · saved Maxwell"
            if paired:
                source += " · " + self.dataset.get()
        else:
            source = "No matching Maxwell reference"
        _note(self.display, context + "   |   " + source, NAVY)
        notes = [DETAILS[self.mode]]
        if report.get("model_warning"):
            notes.insert(0, "Caution: " + report["model_warning"])
        if paired and self.mode == "pcb":
            notes.append("Uses PCB currents from the boundary solve. Inductance belongs to the full circuit.")
        if paired and self.dataset.get() == NEW_DATA and self.key not in self.custom:
            notes.append("Studio reverses Maxwell’s S1 polarity. The boundary matrices come from "
                         "the balanced run. Maxwell solved each loss preset separately.")
        if self.mode == "boundary" and report.get("fixture_note"):
            notes.append(report["fixture_note"])
        if self.mode == "pcb" and self.reference and self.key not in self.custom:
            notes.append("Maxwell R is reconstructed from three loss cases. No PCB-only L was recorded.")
        if self.mode == "device" and "L_field_H" not in report:
            notes.append("1D layers supplies resistance only. Select Coupled foil for L and fixture models.")
        try:
            self.data = compare(report, self.mode, self.amps, self.reference)
        except ValueError as exc:
            _note(self.display, str(exc), TONES["bad"])
            self.report_text = context + "\n" + str(exc)
            return
        _note(self.display, " ".join(notes))
        pair = tk.Frame(self.display, bg=PAPER)
        pair.pack(fill="x", pady=(4, 0))
        r = _matrix(pair, "AC resistance (mΩ)", self.names, self.data["R"])
        l = _matrix(pair, "Inductance (µH)", self.names, self.data["L"])
        pair.columnconfigure(0, weight=1, uniform="matrices")
        def layout(event):
            two = event.width >= 780 * self.window._scale
            pair.columnconfigure(1, weight=int(two), uniform="matrices" if two else "")
            r.grid(row=0, column=0, sticky="new", padx=(0, 4 if two else 0))
            l.grid(row=int(not two), column=int(two), sticky="new", padx=(4 if two else 0, 0),
                   pady=(0 if two else 6, 0))
        pair.bind("<Configure>", layout)
        _losses(self.display, self.names, self.amps, self.data)
        info = []
        if "fixture_regions_ohm" in report:
            parts = [f"{name} {_number(heat)} mW"
                     for name, heat in zip(self.names, self.data["fixture_mw"])]
            info.append("Lead heat included in winding losses is " + ", ".join(parts) + ".")
        if self.data["total_source"] == "From Maxwell R":
            info.append("Maxwell total comes from IᵀRI. Winding losses require separate heat integrals at this drive.")
        elif self.reference and self.data["total_source"]:
            info.append("Maxwell total sums the winding heat integrals for this drive.")
        if self.drive.get() != INPUT_DRIVE:
            info.append("The preset changes this tab only. Plots use the main AC inputs.")
        info.append("Each symmetric pair counts once. A dash means unavailable or unscored, including a zero reference.")
        _note(self.display, " ".join(info))
        self.report_text = _tsv(self.window.context + "\n" + context, self.terminal.get(),
                                source, [self.drive.get(), *notes, *info], self.names, self.amps, self.data)

    def _edit(self):
        if self.data is None or not self._current():
            return
        initial = None
        if self.key in self.custom:
            initial = self.reference
        context = f"{self.terminal.get()} · {self.key[1]:g} kHz · {self.key[2]:g} °C"
        if self.mode in self.refs_2026:
            context += " · " + self.dataset.get()
        answer = ask_reference(self, self.names, context, self.amps, initial)
        if answer is not None:
            # Store user data separately from bundled cases, scoped to this
            # window, temperature, frequency, terminals and signed drive.
            other = [item for item in (initial or {}).get("drives", [])
                     if matching_heat({"drives": [item]}, self.amps) is None]
            self.custom[self.key] = dict(answer, drives=other+answer["drives"])
            self.refresh()

    def _reset(self):
        if not self._current():
            return
        self.custom.pop(self.key, None)
        self.refresh()

    def _current(self):
        if self.window._running or self.window._rejected:
            return False
        if self.window._unsolved:
            self.window.status.set("Select Recompute before changing the Maxwell reference.")
            return False
        return True
