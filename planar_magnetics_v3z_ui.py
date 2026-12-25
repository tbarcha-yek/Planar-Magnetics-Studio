"""Optional routed ER23 analytical comparison. Does not change design settings."""
import cmath
import math
import tkinter as tk
from tkinter import filedialog, ttk, messagebox

from planar_magnetics_elmer_pcb import from_design
from planar_magnetics_v3z import Comparison, DRIVES, MODES, PASSIVE, export_csv


def drive(primary, secondary, phase):
    try:
        p, s, a = map(float, (primary, secondary, phase))
    except ValueError as exc:
        raise ValueError("Enter both peak currents and the relative phase.") from exc
    if not all(math.isfinite(v) for v in (p, s, a)) or min(p, s) < 0:
        raise ValueError("Enter finite values with nonnegative peak amplitudes.")
    return p, cmath.rect(s, math.radians(a % 360))


def example(name):
    p, s = DRIVES[name]
    return abs(p), abs(s), round(math.degrees(cmath.phase(s)))


def drive_name(current):
    return next((name for name, v in DRIVES.items() if
                 all(abs(i-j) < 1.e-12 for i, j in zip(current, v))), "Custom")


def fmt(v):
    if v == 0:
        return "0"
    return f"{v:.3e}" if abs(v) < 1.e-5 else f"{v:.7g}"


class V3zWindow(tk.Toplevel):
    def __init__(self, parent, inputs, context, freq_khz, temp_c):
        design = from_design(**inputs, frequency_hz=freq_khz*1000., temperature_c=temp_c)
        self.study = Comparison.load(design)
        super().__init__(parent)
        self.title(f"{self.study.case} · S0 and V3z comparison")
        self.geometry(f"{min(1000, self.winfo_screenwidth()-64)}x{min(730, self.winfo_screenheight()-92)}")
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(5, weight=1)
        ttk.Label(frame, text=f"{self.study.case}   ·   {context}   ·   500 kHz   ·   100 °C",
                  style="Section.TLabel").grid(row=0, sticky="w")
        ttk.Label(frame, text="Experimental V3z    |    Same routed board and boundary leads. "
                  "Via and lead losses remain under investigation.", wraplength=785).grid(
                      row=1, sticky="w", pady=(2, 8))

        bar = ttk.Frame(frame)
        bar.grid(row=2, sticky="ew")
        ttk.Label(bar, text="Heating").pack(side="left")
        self.mode = tk.StringVar(self, PASSIVE)
        combo = ttk.Combobox(bar, textvariable=self.mode, values=MODES, width=19, state="readonly")
        combo.pack(side="left", padx=(6, 20))
        for name in DRIVES:
            ttk.Button(bar, text=name, width=6, command=lambda n=name: self.preset(n)).pack(side="left", padx=2)
        edit = ttk.Frame(frame)
        edit.grid(row=3, sticky="ew", pady=(6, 0))
        self.entries = []
        for label in ("P1 peak (A)", "S1 peak (A)", "S1 phase vs P1 (°)"):
            ttk.Label(edit, text=label).pack(side="left")
            var = tk.StringVar(self)
            self.entries.append(var)
            ttk.Entry(edit, textvariable=var, width=9).pack(side="left", padx=(5, 15))

        self.hint = ttk.Label(frame, wraplength=780, style="Muted.TLabel")
        self.hint.grid(row=4, sticky="w", pady=(7, 8))
        tabs = ttk.Notebook(frame)
        tabs.grid(row=5, sticky="nsew")
        self.trees = {}
        for name, explanation in (
                ("Loss", "Foil values include pads. PCB includes the barrels. Wall also includes both pairs of leads."),
                ("Passive ports", "RAC and L always use natural sharing. Lopp uses the vector [1, −2] referred to P1."),
                ("Branches", "Complex foil currents are peak phasors. Each secondary pair carries its specified turn current."),
                ("Re G12", "The wall sum is passive R12 only under natural sharing. Regions contribute with either sign."),
                ("Im G12", "Quadrature cross terms enter the heat as −Im(G12) × Im(P1* S1), with P1 conjugated."),
                ("Checks", "Both networks passed the internal numerical checks. These values measure consistency only.")):
            tab = ttk.Frame(tabs, padding=6)
            tabs.add(tab, text=name)
            tab.columnconfigure(0, weight=1)
            tab.rowconfigure(0, weight=1)
            columns = ("Quantity", "Unit", "S0", "V3z", "V3z − S0", "Δ / |S0|")
            table = ttk.Treeview(tab, columns=columns, show="headings", height=9)
            table.grid(row=0, column=0, sticky="nsew")
            for j, (label, width) in enumerate(zip(columns, (226, 78, 114, 114, 112, 98))):
                anchor = "w" if j < 2 else "e"
                table.heading(label, text=label, anchor=anchor)
                table.column(label, width=width, minwidth=width if j < 2 else 96, anchor=anchor)
            for orient, cmd, pos in (("vertical", table.yview, (0, 1, "ns")),
                                      ("horizontal", table.xview, (1, 0, "ew"))):
                scroll = ttk.Scrollbar(tab, command=cmd, orient=orient)
                scroll.grid(row=pos[0], column=pos[1], sticky=pos[2])
                table.configure(**{("yscrollcommand" if orient == "vertical" else "xscrollcommand"): scroll.set})
            table.tag_configure("sum", background="#e5f0f5", foreground="#132d43")
            table.tag_configure("alt", background="#f5f7fa", foreground="#132d43")
            self.trees[name] = table
            ttk.Label(tab, text=explanation, wraplength=740).grid(row=2, columnspan=2, pady=(6, 0), sticky="w")
        footer = ttk.Frame(frame)
        footer.grid(row=6, sticky="ew", pady=(8, 0))
        self.export = ttk.Button(footer, text="Save current CSV…", command=self.save)
        self.export.pack(side="right")
        ttk.Label(footer, text="Differences compare two predictions. They do not measure accuracy.",
                  wraplength=495).pack(side="left")
        self.preset("OPP")
        for var in [*self.entries, self.mode]:
            var.trace_add("write", self.refresh)

    def preset(self, name):
        self.editing = True
        for var, val in zip(self.entries, example(name)):
            var.set(str(val))
        self.editing = False
        self.refresh()

    def refresh(self, *_):
        if self.editing:
            return
        self.export.configure(state="disabled")
        for tree in self.trees.values():
            tree.delete(*tree.get_children())
        mode = self.mode.get()
        try:
            current = drive(*(v.get() for v in self.entries))
            rows = self.study.compare(current, mode)
        except (ArithmeticError, ValueError) as exc:
            self.hint.configure(text=str(exc))
            return
        self.scenario = (drive_name(current), current, mode)
        self.hint.configure(text=("Each model solves its own parallel currents at equal turn voltage."
                            if mode == PASSIVE else
                            "Both models use the same prescribed E3 branch currents for heat. Port matrices stay passive."))
        for section, name, unit, a, b, delta, pct in rows:
            tree = self.trees[section]
            total = name in ("Wall", "PCB", "P PCB", "S PCB", "R12", "Lopp")
            tag = "sum" if total else ("alt" if len(tree.get_children()) % 2 else "")
            change = "—" if pct is None or section == "Checks" else f"{pct:+.3f}%"
            tree.insert("", "end", values=(name, unit, fmt(a), fmt(b), fmt(delta), change), tags=(tag,))
        self.export.configure(state="normal")

    def save(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                            initialfile=f"{self.study.case}_V3z.csv",
                                            filetypes=[("CSV", "*.csv")])
        if path:
            try:
                export_csv(path, self.study, [self.scenario])
            except (OSError, ValueError) as exc:
                messagebox.showerror("Could not export comparison", str(exc), parent=self)
