"""Closed-ring validation actions shared by Design review and Maxwell comparison."""
from concurrent.futures import Future
from copy import deepcopy
from functools import partial
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.font import Font

import planar_magnetics_help as guide
from planar_magnetics_dialogs import MUTED, NAVY, PALE, PAPER, TONES, _label, _place, ask_export


class FoilExport:
    """Keep the reviewed geometry even if the main window opens another design."""

    def __init__(self, app):
        core, _, d, _ = app.coil_state
        self.geometry = deepcopy((d, app.winding_plan, app.stackup))
        self.options = deepcopy(dict(core=core, mat=app._current_mat(),
                                     material_grade=app.core_material, gap_mm=app.gap_mm,
                                     t_adh_um=app.t_adh_um, pcb_bottom_clearance_mm=app.pcb_c_bot_mm))
        self.defaults = dict(f=app.default_f_khz, t=app.default_temp_C)

    def choose(self, parent, settings=None):
        from planar_magnetics_foil_validation import export_foil_kit

        plan = self.geometry[1]
        names = [w.name for w in plan.windings]
        drive = (plan.of_role("secondary") or plan.windings)[0].name
        values = settings or self.defaults
        prm = ask_export(parent, "Maxwell external foil circuit", [
            ("winding", "Driven winding", drive, names),
            ("amplitude", "Current (A peak, 0°)", "1", None),
            ("f", "Frequency (kHz)", f"{values['f']:g}", None),
            ("temp", "Copper temperature (°C)", f"{values['t']:g}", None)],
            note="Draw an editable Maxwell Circuit page for each winding. All undriven "
                 "ports are open. The model uses ideal rings without pads, vias or leads. "
                 "An SVG preview is included.",
            accept_label="Choose folder…")
        if not prm:
            return
        folder = filedialog.askdirectory(parent=parent, mustexist=True,
                                         title="Choose where to create the Maxwell foil case")
        if not folder:
            return
        job = partial(export_foil_kit, folder, *self.geometry, drive=prm["winding"],
                      peak_A=float(prm["amplitude"]), frequency_hz=float(prm["f"]) * 1e3,
                      temp_C=float(prm["temp"]), **self.options)
        _run_export(parent, job)


def _run_export(parent, job):
    # The field solver and file writer run without any widget references.
    future = Future()

    def run():
        try:
            future.set_result(job())
        except Exception as exc:
            future.set_exception(exc)

    busy = tk.Toplevel(parent)
    busy.title("Maxwell foil circuit")
    busy.transient(parent)
    busy.configure(bg=PAPER)
    _place(busy, parent, 408, 105)
    _label(busy, "Computing foil currents and copper loss…", 10, NAVY).pack(pady=(18, 10))
    progress = ttk.Progressbar(busy, mode="indeterminate")
    progress.pack(fill="x", padx=20)
    progress.start()
    # Keep the Studio usable while solving. Hiding the progress window lets
    # the export finish and retains the final notification.
    busy.protocol("WM_DELETE_WINDOW", busy.withdraw)

    def poll():
        nonlocal pending
        if not future.done():
            pending = busy.after(80, poll)
            return
        pending = None
        progress.stop()
        busy.destroy()
        try:
            case = future.result()
        except Exception as exc:
            messagebox.showerror("Foil circuit export failed", str(exc), parent=parent)
            return
        messagebox.showinfo("Maxwell foil circuit exported",
            f"Saved in {case['output_dir']}\n\n"
            "Open foil_schematic.svg for a preview.\n\n"
            "1. Run 01_build_foil_circuit.py in AEDT to open Foil_Circuit. "
            "Inspect the winding pages without solving.\n"
            f"2. To solve, select {case['design']} and analyze Setup1.\n"
            "3. Run 02_read_foil_results.py on the solved design.\n"
            "4. In Studio, choose Compare foil currents and open foil_measurements.csv "
            "in the case folder.", parent=parent)

    def cleanup(event):
        if event.widget is busy and pending is not None:
            busy.after_cancel(pending)

    Thread(target=run, name="Foil circuit export").start()
    pending = busy.after(80, poll)
    busy.bind("<Destroy>", cleanup, add="+")


def compare_file(parent):
    """Always use the selected kit's saved prediction, independent of open AC inputs."""
    from planar_magnetics_foil_results import compare_measurements

    path = filedialog.askopenfilename(parent=parent, title="Open foil_measurements.csv in its case folder",
                                       filetypes=[("Foil measurements", "*.csv")])
    if not path:
        return
    try:
        result = compare_measurements(path)
    except (ValueError, OSError) as exc:
        messagebox.showerror("Foil comparison failed", str(exc), parent=parent)
        return
    return FoilResults(parent, result)


def _value(number, fmt=".6g"):
    return "—" if number is None else format(number, fmt)


def _percent(number, signed=False):
    # Keep a small miss distinct from a 5% pass after rounding.
    if number is not None and 5 < abs(number) < 5.0005:
        return ">5.000" if number > 0 else "<−5.000"
    return _value(number, "+.4g" if signed else ".4g")


def _row(data, current):
    common = ((f"L{data['layer']:02d}", data["winding"], data["turn"]) if "layer" in data
              else (data["winding"], data["count"]))
    if current:
        return common + (_value(data["predicted_A"]), _value(data["measured_A"]),
                         _percent(data["current_error_pct"]),
                         _value(data["predicted_deg"], ".3f"), _value(data["measured_deg"], ".3f"),
                         _value(data["phase_error_deg"], "+.3f"), _value(data["current_error_A"]))
    return common + (_value(data["predicted_mW"]), _value(data["measured_mW"]),
                     _percent(data["loss_error_pct"], signed=True))


def _score(rows, key):
    scored = [abs(row[key]) for row in rows if row[key] is not None]
    if not scored:
        return "unscored"
    return f"{sum(error <= 5 for error in scored)}/{len(scored)} within 5%"


class FoilResults(tk.Toplevel):
    """A separate viewer, so a kit cannot overwrite the board reference or drive."""

    def __init__(self, parent, result):
        super().__init__(parent)
        self.title(f"Foil currents and copper loss   ·   Case {result['case_id']}")
        guide.bind_help(self, "foil_circuit")
        self.configure(bg=PAPER)
        _place(self, parent, 1040, 595)
        scale = max(1., self.winfo_fpixels("1i") / 96)
        self.minsize(min(round(510 * scale), self.winfo_screenwidth() - 24),
                     min(round(450 * scale), self.winfo_screenheight() - 86))
        header = tk.Frame(self, bg=PAPER, padx=14, pady=9)
        header.pack(fill="x")

        def note(text, size=9, color=MUTED, bold=False):
            line = _label(header, text, size, color, PAPER, bold, wraplength=930, justify="left")
            line.pack(fill="x", pady=2)
            line.bind("<Configure>", lambda e: line.configure(wraplength=max(1, e.width - 6)))

        rows = result["rows"]
        note(f"Closed rings   ·   {result['drive']} at {result['peak_A']:g} A peak"
             f"   ·   {result['frequency_hz']/1e3:g} kHz   ·   {result['temp_C']:g} °C", 13, NAVY, True)
        note(f"Foil currents   {_score(rows, 'current_error_pct')}      "
             f"Copper loss   {_score(rows, 'loss_error_pct')}      "
             f"Max. turn current residual   {result['max_kcl_A']:.3g} A peak", 10, NAVY)
        note(f"Total copper loss   Studio {result['predicted_total_mW']:.6g} mW    "
             f"Maxwell {result['measured_total_mW']:.6g} mW    "
             f"Error (%)   {_percent(result['total_error_pct'], signed=True)}")
        note("Current error uses the complex difference relative to Maxwell. Phase and loss "
             "differences use Studio minus Maxwell. A dash marks an undefined or unscored value.")
        footer = tk.Frame(self, bg=PAPER, padx=14, pady=10)
        footer.pack(side="bottom", fill="x")
        guide.button(footer, "foil_circuit", full=True).pack(side="right", padx=(8, 0))
        _label(footer, "Saved CSV", 9, NAVY, bold=True).pack(side="left", padx=(0, 8))
        path = ttk.Entry(footer)
        path.insert(0, result["report_path"])
        path.configure(state="readonly")
        path.pack(fill="x", expand=True)
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=14)
        self.currents = self._table(tabs, rows, True)
        self.losses = self._table(tabs, rows, False)
        self.windings = self._table(tabs, result["windings"], False, summary=True)

    @staticmethod
    def _table(tabs, rows, current, summary=False):
        page = ttk.Frame(tabs)
        tabs.add(page, text="Winding totals" if summary else "Foil currents" if current else "Copper loss")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)
        headings = ["Winding", "Foils"] if summary else ["Layer", "Winding", "Turn"]
        if current:
            headings += ["Studio A pk", "Maxwell A pk", "Phasor err. %", "Studio °", "Maxwell °", "Δ °", "|ΔI| A pk"]
        else:
            headings += ["Studio mW", "Maxwell mW", "Loss error %"]
        data = [_row(row, current) for row in rows]
        style = ttk.Style(page)
        body = Font(root=page, font=style.lookup("Treeview", "font") or "TkDefaultFont")
        title = Font(root=page, font=style.lookup("Treeview.Heading", "font") or "TkHeadingFont")
        style.configure("Foil.Treeview", rowheight=body.metrics("linespace") + 6)
        identifiers = tuple(str(i) for i in range(len(headings)))
        table = ttk.Treeview(page, columns=identifiers, show="headings", selectmode="browse",
                             style="Foil.Treeview")
        for i, (ident, heading) in enumerate(zip(identifiers, headings)):
            width = max(title.measure(heading), max(body.measure(str(r[i])) for r in data)) + 20
            anchor = "w" if i < 2 else "e"
            table.heading(ident, text=heading, anchor=anchor)
            table.column(ident, width=width, minwidth=width, anchor=anchor)
        across = ttk.Scrollbar(page, orient="horizontal", command=table.xview)
        down = ttk.Scrollbar(page, orient="vertical", command=table.yview)
        table.configure(xscrollcommand=across.set, yscrollcommand=down.set)
        table.grid(row=0, column=0, sticky="nsew")
        down.grid(row=0, column=1, sticky="ns")
        across.grid(row=1, column=0, sticky="ew")
        table.tag_configure("outside", foreground=TONES["bad"])
        table.tag_configure("alternate", background=PALE)
        for i, (row, values) in enumerate(zip(rows, data)):
            error = row["current_error_pct" if current else "loss_error_pct"]
            tags = ["alternate"] if i % 2 else []
            if error is not None and abs(error) > 5:
                tags.append("outside")
            table.insert("", "end", values=values, tags=tags)
        return table
