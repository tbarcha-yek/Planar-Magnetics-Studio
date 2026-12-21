"""Optional Elmer studies from a frozen Studio design."""
from concurrent.futures import Future
from queue import SimpleQueue
from threading import Event, Thread
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, font, ttk

import numpy as np
from matplotlib.figure import Figure

import planar_magnetics_help as guide
import planar_magnetics_elmer as fem
import planar_magnetics_elmer_report as report_2d
from planar_magnetics_dialogs import (
    ERROR, LINE, MUTED, NAVY, PALE, PAPER, TONES, StudioFigureCanvas, _face, _label, _place,
    _scroll_body, _solve_numeric,
)
from planar_magnetics_elmer_deck import make_grid
from planar_magnetics_elmer_design import check_domain, from_design
from planar_magnetics_elmer_plots import FieldView, mesh_preview


def _note(parent, text="", bg=PAPER):
    label = _label(parent, text, 9, MUTED, bg, justify="left", wraplength=180)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(80, e.width-8)))
    return label


def _table(page, tab, header, rows, scale):
    tree = ttk.Treeview(page, columns=tuple(range(len(header))), show="headings",
                        height=2, selectmode="browse", style="Elmer.Treeview")
    page.columnconfigure(0, weight=1)
    page.rowconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew")
    bar = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
    bar.grid(row=0, column=1, sticky="ns")
    hbar = ttk.Scrollbar(page, orient="horizontal", command=tree.xview)
    hbar.grid(row=1, column=0, sticky="ew")
    tree.configure(yscrollcommand=bar.set, xscrollcommand=hbar.set)
    for i, text in enumerate(header):
        width = 138 if i == 0 else 93
        if text == "Residual":
            width = 226
        elif len(text) > 14:
            width = 145
        elif tab == "Yoke exposure":
            width = 116
        tree.heading(i, text=text, anchor="w" if not i else "e")
        tree.column(i, minwidth=int(width*scale), width=int(width*scale),
                    anchor="w" if not i else "e")
    tree.tag_configure("alt", background=PALE)
    tree.tag_configure("total", background=NAVY, foreground="white")
    tree.tag_configure("review", foreground=ERROR)
    tree.tag_configure("confirm", foreground=TONES["warn"])
    tree.tag_configure("converged", foreground=TONES["ok"])

    def fmt(val):
        if val is None:
            return "—"
        if isinstance(val, (float, np.floating)):
            return f"{val:.5g}" if tab in ("Checks", "Convergence", "Refinement") else f"{val:.6g}"
        return str(val)

    for index, row in enumerate(rows):
        tag = "alt" if index % 2 else ""
        if row[0] == "Total":
            tag = "total"
        if row[-1] in ("Review", "Confirm", "Converged"):
            tag = row[-1].lower()
        tree.insert("", "end", values=tuple(map(fmt, row)), tags=(tag,))
    if tab in ("Convergence", "Refinement"):
        # Fit the verdict alongside all changes when space permits. A mesh
        # sequence only has a handful of rows, even for the widest PCB table.
        bold = font.Font(page, font=_face(page, 9, True))
        body = font.Font(page, font=_face(page, 9))
        lines = [tree.item(item, "values") for item in tree.get_children()]
        for i, label in enumerate(header):
            width = max([bold.measure(label)] + [body.measure(line[i]) for line in lines])
            width += round(14*scale)
            tree.column(i, width=width, minwidth=width)
    return tree


def _phasors(values):
    try:
        v = np.asarray(values, dtype=float)
    except ValueError:
        raise ValueError("Enter a peak amplitude and phase for every port.") from None
    if not np.isfinite(v).all() or np.any(v[:, 0] < 0) or np.any(v[:, 0] > 1e9):
        raise ValueError("Use finite phases and nonnegative peak amplitudes up to 10⁹ A.")
    return v[:, 0] * np.exp(1j*np.deg2rad(v[:, 1] % 360))


class ElmerWindow(tk.Toplevel):
    """All Tk access stays on the main thread. Each solve owns its files."""

    heading = "Elmer 2D · Ring analysis"
    model_caption = "Linear ferrite and continuous copper rings"
    save_title = "Save ring study"
    heat_caption = "mW"
    topic = "elmer"
    view_class = FieldView
    tabs = ("Losses", "RAC & L", "Foil currents", "Fields", "Convergence", "Checks")
    engine = fem
    report = report_2d
    folder_key = "directory"

    def __init__(self, parent, design, context, khz, temp):
        super().__init__(parent, bg=PAPER)
        self.title(self.heading)
        self.design = design
        self.windings = design["plan"].windings
        self.scale = max(1., self.winfo_fpixels("1i")/96.)
        self.result = self.future = self.stop_event = None
        self._update_id = self._poll_id = None
        self.entries = {}
        self.inputs = []
        self.drives = []
        self._compact = None
        self._show_form = True
        _place(self, parent, 1220, 802)
        self.minsize(min(560, self.winfo_screenwidth()-24), min(440, self.winfo_screenheight()-86))
        self._layout(context)
        self._form(khz, temp)
        self._preview()
        self.bind("<Configure>", self._fit, add="+")
        self.bind("<Destroy>", self._disposed, add="+")
        self.bind("<Control-Return>", lambda _: self.run())
        guide.bind_help(self, self.topic)

    def _layout(self, context):
        head = tk.Frame(self, bg=PAPER, padx=14, pady=8)
        head.pack(fill="x")
        guide.button(head, self.topic, full=True).pack(side="right")
        self.switch = ttk.Button(head, text="Results →", command=self._toggle)
        self.title_label = _label(head, self.heading, 15, NAVY, PAPER, True)
        self.title_label.pack(anchor="w")
        self.design_label = context
        self.context = context + "   ·   " + self.model_caption
        self.summary = _note(head, self.context)
        self.summary.pack(fill="x")
        foot = tk.Frame(self, bg=PALE, padx=8, pady=7)
        foot.pack(side="bottom", fill="x")
        self.go = ttk.Button(foot, text="Run Elmer", command=self.run, style="Accent.TButton")
        self.go.pack(side="left", padx=3)
        self.stop = ttk.Button(foot, text="Stop", width=6, command=self.cancel, state="disabled")
        self.stop.pack(side="left", padx=3)
        self.save = ttk.Button(foot, text="Save CSV…", command=self._save, state="disabled")
        self.save.pack(side="right", padx=3)
        self.copy = ttk.Button(foot, text="Copy", width=6, command=self._copy, state="disabled")
        self.copy.pack(side="right", padx=3)
        self.status = _note(self, bg=PALE)
        self.status.pack(side="bottom", fill="x", ipady=3, ipadx=10)
        self.main = tk.Frame(self, bg=LINE, pady=1)
        self.main.pack(fill="both", expand=True)
        self.main.rowconfigure(0, weight=1)
        self.left = tk.Frame(self.main, bg=PAPER)
        self.right = tk.Frame(self.main, bg=PAPER, padx=10, pady=9)
        self.form = _scroll_body(self.left)
        self.banner = _label(self.right, "", 12, NAVY, PAPER, True)
        self.banner.pack(fill="x", pady=(2, 4))
        self.caption = _note(self.right)
        self.caption.pack(fill="x", pady=(0, 8))
        self.preview = StudioFigureCanvas(Figure(figsize=(6, 3.5), dpi=100,
                                                facecolor=PAPER, constrained_layout=True), self.right)
        self.preview.get_tk_widget().configure(width=1, height=1)
        self.book = ttk.Notebook(self.right)
        self.book.pack(fill="both", expand=True)
        self.pages = {}
        for title in self.tabs:
            page = tk.Frame(self.book, bg=PAPER)
            self.pages[title] = page
            self.book.add(page, text=title)
        self.viewer = self.view_class(self.pages["Fields"])
        self.viewer.pack(fill="both", expand=True)
        self.book.bind("<<NotebookTabChanged>>", self._describe)
        style = ttk.Style(self)
        style.configure("Elmer.Treeview", rowheight=int(27*self.scale), font=_face(self, 9))
        style.configure("Elmer.Treeview.Heading", font=_face(self, 9, True))
        self._arrange()

    def _fit(self, event):
        if event.widget != self or event.width < 2:
            return
        compact = event.width < self.scale*1000
        if compact != self._compact:
            self._compact = compact
            self._arrange()

    def _toggle(self):
        self._show_form = not self._show_form
        self._arrange()

    def _arrange(self):
        self.left.grid_forget()
        self.right.grid_forget()
        self.main.columnconfigure(0, weight=1 if self._compact else 0,
                                  minsize=0 if self._compact else int(315*self.scale))
        self.main.columnconfigure(1, weight=0 if self._compact else 1)
        if self._compact:
            self.switch.configure(text="Results →" if self._show_form else "← Inputs")
            self.switch.pack(side="right", padx=3, before=self.title_label)
            (self.left if self._show_form else self.right).grid(row=0, column=0, sticky="nsew")
        else:
            self.switch.pack_forget()
            self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 1))
            self.right.grid(row=0, column=1, sticky="nsew")

    def _form(self, khz, temp):
        frame = tk.Frame(self.form, bg=PAPER, padx=11, pady=4)
        frame.pack(fill="x")

        def section(text):
            _label(frame, text, 11, NAVY, PAPER, True).pack(fill="x", pady=(9, 3))

        def row(key, label, value, parent=frame):
            line = tk.Frame(parent, bg=PAPER)
            line.pack(fill="x", pady=1)
            var = self.entries[key] = tk.StringVar(self, str(value))
            entry = ttk.Entry(line, width=9, textvariable=var, justify="right")
            self.inputs.append(entry)
            entry.pack(side="right")
            _label(line, label, 9).pack(side="left")

        section("Operating point")
        row("khz", "Frequency (kHz)", f"{khz:g}")
        row("temp", "Copper (°C)", f"{temp:g}")
        section("Peak winding currents")
        presets = [w.name + " only" for w in self.windings]
        if len(presets) > 1:
            self.opposing = next((i for i, w in enumerate(self.windings)
                                  if w.role != self.windings[0].role), 1)
            presets.append(f"Opposing · {self.windings[0].name} / {self.windings[self.opposing].name}")
        preset = ttk.Combobox(frame, state="readonly", values=presets + ["Custom"])
        preset.pack(fill="x", pady=2)
        self.preset = preset
        inputs = tk.Frame(frame, bg=PAPER)
        inputs.pack(fill="x")
        for c, text in enumerate(("Port", "A peak", "Phase (°)")):
            inputs.columnconfigure(c, weight=1)
            _label(inputs, text, 9, MUTED).grid(row=0, column=c, sticky="w")
        for index, w in enumerate(self.windings, 1):
            _label(inputs, w.name, 9, wraplength=70).grid(row=index, column=0, sticky="w")
            pair = [tk.StringVar(self), tk.StringVar(self)]
            self.drives.append(pair)
            for c, v in enumerate(pair, 1):
                ttk.Entry(inputs, textvariable=v, width=7).grid(row=index, column=c, sticky="ew", padx=2)
        preset.current(len(presets)-1 if len(self.windings) == 2 else 0)
        self._apply_preset()
        preset.bind("<<ComboboxSelected>>", self._apply_preset)
        for pair in self.drives:
            for v in pair:
                v.trace_add("write", self._drive_changed)
        _note(frame, "Current and phase edits reuse the solved fields.").pack(fill="x", pady=3)
        section("Mesh study")
        self._mesh_form(frame, row)
        row("target", "Change target (%)", 1)
        self.plan_note = _note(frame)
        self.plan_note.pack(fill="x", pady=(4, 1))
        section("ElmerSolver")
        try:
            path = fem.find_solver(getattr(self.master, "_elmer_path", ""))
        except FileNotFoundError:
            path = ""
        self.path = tk.StringVar(self, path)
        box = tk.Frame(frame, bg=PAPER)
        box.pack(fill="x")
        browse = ttk.Button(box, text="Browse…", command=self._browse, width=9)
        browse.pack(side="right")
        exe = ttk.Entry(box, textvariable=self.path, width=10)
        exe.pack(side="left", fill="x", expand=True)
        exe.xview_moveto(1.)
        self.keep = tk.BooleanVar(self, False)
        retain = ttk.Checkbutton(frame, text="Keep mesh, logs and fields", variable=self.keep)
        retain.pack(anchor="w", pady=(5, 2))
        self.inputs.extend([browse, exe, retain])
        for v in self.entries.values():
            v.trace_add("write", self._edited)
        self.path.trace_add("write", self._edited)

    def _mesh_form(self, frame, row):
        row("through", "Cells through copper", 2)
        row("radial", "Cells across foil", 80)
        row("grade", "Edge grading (0–0.95)", 0.7)
        row("far", "Far boundary (mm)", 120)
        row("levels", "Mesh levels (1–4)", 2)

    def _apply_preset(self, event=None):
        choice = self.preset.current()
        n = len(self.windings)
        if choice < 0 or self.preset.get() == "Custom":
            return
        self.setting = True
        for i, (mag, phase) in enumerate(self.drives):
            if choice == n and i == self.opposing:
                mag.set(f"{self.windings[0].turns/self.windings[i].turns:.14g}")
                phase.set("180")
            else:
                mag.set("1" if choice == i or (choice == n and i == 0) else "0")
                phase.set("0")
        self.setting = False
        if self.result:
            self._draw()

    def _drive(self):
        return _phasors([[v.get() for v in pair] for pair in self.drives])

    def _drive_changed(self, *_):
        if not self.setting:
            self.preset.set("Custom")
            if self.result:
                self._hide_output()
                self._defer(self._draw)

    def _browse(self):
        path = filedialog.askopenfilename(parent=self, title="Select the serial ElmerSolver executable")
        if path:
            self.path.set(path)

    def _defer(self, fn):
        if self._update_id:
            self.after_cancel(self._update_id)
        self._update_id = self.after(220, fn)

    def _edited(self, *_):
        self.result = None
        self._hide_output()
        self._defer(self._preview)

    def _hide_preview(self):
        self.preview.get_tk_widget().pack_forget()

    def _hide_output(self):
        self.save.configure(state="disabled")
        self.copy.configure(state="disabled")
        self.book.pack_forget()
        self._hide_preview()
        self.summary.configure(text=self.context)
        self.banner.configure(text="Inputs changed")
        self.caption.configure(text="")
        self.status.configure(text="")

    def _settings(self):
        e = {k: v.get() for k, v in self.entries.items()}
        try:
            khz, temp = float(e["khz"]), float(e["temp"])
            levels, tolerance = int(e["levels"]), float(e["target"])
            mesh = fem.Mesh(int(e["through"]), int(e["radial"]), float(e["grade"]), float(e["far"]))
        except ValueError:
            raise ValueError("Enter numeric values and whole numbers for the cell counts and levels.") from None
        if not (1 <= khz <= 100000 and -75 <= temp <= 250 and 0 < tolerance <= 100):
            raise ValueError("Use 1–100000 kHz, −75 to 250 °C and a positive change target up to 100%.")
        model = from_design(**self.design, frequency_hz=khz*1000, temperature_c=temp)
        check_domain(model, mesh.far_mm)
        return dict(model=model, mesh=mesh, levels=levels, tolerance_pct=tolerance,
                    executable=self.path.get().strip())

    def _preview(self):
        self._update_id = None
        self._hide_output()
        self.viewer.clear()
        self.banner.configure(text="Review the ring model", fg=NAVY)
        self.plan_note.configure(text="")
        try:
            params = self._settings()
            m = params["model"]
            meshes = fem.mesh_sequence(params["mesh"], params["levels"])
            for mesh in meshes:
                grid = make_grid(m, mesh)
            mesh_preview(self.preview.figure, m, grid)
            self.preview.get_tk_widget().pack(fill="both", expand=True)
            self.preview.draw_idle()
            plan = " → ".join(f"{mesh.through} × {mesh.radial}" for mesh in meshes)
            self.plan_note.configure(text=f"{plan}   ·   {len(meshes)*len(m.names)} solves")
            t = (m.foil_z_mm[0][1] - m.foil_z_mm[0][0])*1000
            self.caption.configure(text=(
                f"{len(m.labels)} copper rings   ·   {t:g} µm   ·   radii {m.inner_mm:g} to "
                f"{m.outer_mm:g} mm   ·   μr {m.mu_r:g}\n"
                f"Finest mesh   ·   {grid.ids.size:,} quadratic elements\n"
                "The return is a continuous shell. Ideal links replace vias, pads and leads. "
                "Ferrite loss is excluded."))
            fem.find_solver(params["executable"])
            self._status("Ready   ·   Ctrl+Enter to run")
            return True
        except (ValueError, OSError) as exc:
            self._status(str(exc), True)

    def _status(self, text, error=False):
        self.status.configure(text=text, fg=ERROR if error else MUTED)

    def _busy(self, active):
        for widget in [self.go, *self.inputs]:
            widget.configure(state="disabled" if active else "normal")
        self.stop.configure(state="normal" if active else "disabled")

    def run(self):
        if self.future:
            return
        try:
            self._drive()
            params = self._settings()
            params["executable"] = fem.find_solver(params["executable"])
            if self.keep.get():
                folder = filedialog.askdirectory(parent=self, title="Parent folder for a new Elmer study")
                if not folder:
                    return
                params[self.folder_key] = folder
        except (ValueError, OSError) as exc:
            self._status(str(exc), True)
            return
        self.master._elmer_path = params["executable"]
        if self._update_id:
            self.after_cancel(self._update_id)
        self.result = None
        if not self._preview():
            return
        self._busy(True)
        self._status("Preparing mesh study…")
        self.future = Future()
        self.stop_event = Event()
        self.events = SimpleQueue()
        # Capture only ordinary Python data in the worker, never Tk variables.
        notify = self.events.put
        solve = self.engine.solve
        def compute(cancel):
            return solve(**params, progress=notify, cancel=cancel)
        Thread(target=_solve_numeric, args=(compute, self.stop_event, self.future),
               name="Elmer study", daemon=False).start()
        self._poll_id = self.after(125, self._poll)

    def _poll(self):
        self._poll_id = None
        while not self.events.empty():
            self._status(self.events.get())
        if not self.future.done():
            self._poll_id = self.after(125, self._poll)
            return
        self._busy(False)
        future, self.future = self.future, None
        try:
            result = future.result()
            if self.stop_event.is_set():
                raise fem.Cancelled("Stopped.")
        except Exception as exc:
            self._hide_preview()
            self._status(str(exc)[:155].splitlines()[0] if str(exc) else type(exc).__name__,
                         not isinstance(exc, fem.Cancelled))
            self.caption.configure(text=str(exc))
            self.banner.configure(text="Study stopped" if self.stop_event.is_set() else "Check the model or installation")
            return
        self.result = result
        self._show_form = False
        self._arrange()
        self._draw()

    def cancel(self):
        if self.future:
            self.stop_event.set()
            self.stop.configure(state="disabled")
            self._status("Stopping the study…")

    def _disposed(self, event):
        if event.widget == self:
            if self.stop_event:
                self.stop_event.set()
            # A plot can still have a deferred Tk redraw if the window is
            # closed immediately after a mesh edit or phase change.
            for task in (self._poll_id, self._update_id,
                         getattr(self.viewer.canvas, "_idle_draw_id", None),
                         getattr(self.preview, "_idle_draw_id", None)):
                if task:
                    self.after_cancel(task)

    def _draw(self):
        if self._update_id:
            self.after_cancel(self._update_id)
            self._update_id = None
        result = self.result
        if result is None:
            return
        try:
            drive = self._drive()
        except ValueError as exc:
            self._status(str(exc), True)
            return
        self._hide_preview()
        self.book.pack(fill="both", expand=True)
        for tab, header, rows in self.report.tables(result, drive):
            page = self.pages[tab]
            for child in page.winfo_children():
                child.destroy()
            _table(page, tab, header, rows, self.scale)
        self.viewer.show(result.model, result.grid, result.fields, drive)
        m = result.model
        amps = "   ".join(f"{name} {abs(x):.5g}∠{np.angle(x, deg=True):.4g}°"
                          for name, x in zip(m.names, drive))
        self.summary.configure(text=f"{self.design_label}   ·   "
                                    f"{m.frequency_hz/1000:g} kHz   ·   {m.temperature_c:g} °C   ·   "
                                    f"{amps} A peak")
        total = result.final.heat_mw(drive).sum()
        change = self.report.mesh_rows(result, drive)[-1][-1]
        seed_only = change == "Single mesh" and getattr(result, "adaptive", None) is not None
        verdict = {"Within target": f"Mesh change < {result.tolerance_pct:g}%",
                   "Converged": f"Edge refinement converged at {result.tolerance_pct:g}%",
                   "Confirm": "One change within target · Confirm on another mesh",
                   "Review": "Review mesh change", "Single mesh": "Single mesh"}[change]
        if seed_only:
            verdict = "Seed only · Convergence untested"
        pending = change in ("Review", "Confirm") or seed_only
        self.banner.configure(text=f"{total:.6g} {self.heat_caption}   ·   {result.levels[-1].cells:,} cells   ·   {verdict}",
                              fg=TONES["warn"] if pending else NAVY)
        self._describe()
        self.save.configure(state="normal")
        self.copy.configure(state="normal")
        self._status("Saved raw files in " + result.directory if result.directory else
                     "Solved   ·   Change the winding currents to explore this field solution.")

    def _describe(self, event=None):
        if not self.result or not self.book.winfo_manager():
            return
        title = self.book.tab(self.book.select(), "text")
        self.caption.configure(text={
            "Losses": "Average power in closed rings. Δ is (model − Elmer) / |Elmer| in %. "
                      "1D omits radial fringing. Studio 2D uses finite volumes.",
            "RAC & L": "Full port matrices from unit drives. Δ is (model − Elmer) / |Elmer| in %. "
                       "1D uses an approximate circular return path.",
            "Foil currents": "Elmer peak phasors and Studio peak magnitudes. Foils on the same winding "
                             "and turn share voltage. An open winding can carry circulating currents.",
            "Fields": "Cell-center samples in the r–z plane. Heat uses integrated fields. "
                      "The B magnitude is the complex vector norm.",
            "Convergence": f"Maximum change from the previous mesh. Target < {self.result.tolerance_pct:g}% "
                           "for R, L, current and power. I % uses the largest applied amplitude. "
                           "All unit drives and the selected drive are checked.",
            "Checks": "Largest residuals across unit drives. Compare field integrals with circuit "
                      "currents, port power and self-inductance. Symmetry checks use both matrix triangles.",
        }[title])

    def _copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.report.export(self.result, self._drive(), "\t"))
        self._status("Copied the study tables and solver checks.")

    def _save(self):
        path = filedialog.asksaveasfilename(parent=self, title=self.save_title,
                                            defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            try:
                Path(path).write_text(self.report.export(self.result, self._drive()), encoding="utf-8-sig")
                self._status(f"Saved {path}")
            except OSError as exc:
                self._status(str(exc), True)
