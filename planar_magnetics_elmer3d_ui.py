"""Studio desktop controls for quarter-domain Elmer ring studies."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk

import numpy as np

import planar_magnetics_elmer as fem
import planar_magnetics_elmer3d as fem3d
from planar_magnetics_dialogs import NAVY, PAPER, TONES
from planar_magnetics_elmer_adaptive import Adaptive
from planar_magnetics_elmer_design import from_design
from planar_magnetics_elmer_ui import ElmerWindow
from planar_magnetics_elmer3d_mesh import make_grid
from planar_magnetics_elmer3d_heat import elemental_heat
from planar_magnetics_elmer3d_plots import FieldView, mesh_preview


# Every comparison uses a fresh solve at each level and retains the final fields.
_PLANS = {
    "A  ·  Quick check": "A",
    "B  ·  Intermediate": "B",
    "C  ·  Fine": "C",
    "D  ·  Fine angular": "D",
    "A → B": "AB",
    "B → C": "BC",
    "C → D": "CD",
    "A → B → C → D": "ABCD",
    "C → Custom": "C*",
    "Custom": "*",
}


class Elmer3DWindow(ElmerWindow):
    """Share solver selection, peak drives, background jobs and exports with 2D."""

    heading = "Elmer 3D · Core and rings"
    topic = "elmer3d"
    view_class = FieldView
    tabs = ("Losses", "RAC & L", "Foil currents", "Fields", "Yoke exposure", "Convergence", "Checks")
    engine = report = fem3d
    folder_key = "output"
    plans = _PLANS
    custom_default = "D"
    mesh_fields = (("through", "Cells through copper"), ("radial", "Cells across foil"),
                   ("angular", "Divisions per quadrant"), ("air", "Surrounding mesh level"),
                   ("far", "Far boundary (mm)"))

    def _layout(self, context):
        super()._layout(context)
        # Keep the map and all foil labels legible above the navigation toolbar.
        self.minsize(self.minsize()[0], min(round(620*self.scale), self.winfo_screenheight()-86))
        self._short_tabs = False
        self.book.bind("<Configure>", self._fit_tabs)
        self.banner.bind("<Configure>", lambda e: self.banner.configure(wraplength=max(120, e.width-8)))

    def _fit_tabs(self, event):
        narrow = event.width < 660*self.scale
        if narrow != self._short_tabs:
            self._short_tabs = narrow
            aliases = {"Foil currents": "Currents", "Yoke exposure": "Yoke",
                       "Convergence": "Mesh", "Refinement": "Steps"}
            for title, page in self.pages.items():
                self.book.tab(page, text=aliases.get(title, title) if narrow else title)

    def _mesh_form(self, frame, row):
        group = tk.Frame(frame, bg=PAPER)
        group.pack(fill="x")
        self.mesh_plan = tk.StringVar(self, next(iter(self.plans)))
        self._active_plan = self.mesh_plan.get()
        self.mesh_choice = ttk.Combobox(group, state="readonly", values=tuple(self.plans),
                                        textvariable=self.mesh_plan)
        self.mesh_choice.pack(fill="x", pady=2)
        self.custom = tk.Frame(group, bg=PAPER)
        default = self.engine.PRESETS[self.custom_default]
        for key, label in self.mesh_fields:
            row(key, label, getattr(default, "far_mm" if key == "far" else key), self.custom)
        self.mesh_plan.trace_add("write", self._plan_changed)
        self.adaptive = tk.BooleanVar(self, False)
        self.adaptive_choice = ttk.Checkbutton(frame, text="Adaptive edge refinement", variable=self.adaptive)
        self.adaptive_choice.pack(anchor="w", pady=(4, 2))
        self.inputs.append(self.adaptive_choice)
        # The container keeps the fields immediately below the toggle even
        # when the controls are collapsed and subsequently reopened.
        holder = tk.Frame(frame, bg=PAPER)
        holder.pack(fill="x")
        self.adaptive_form = tk.Frame(holder, bg=PAPER)
        defaults = Adaptive()
        row("max_passes", "Max passes incl. seed", defaults.max_passes, self.adaptive_form)
        row("max_cells", "Cell limit", defaults.max_cells, self.adaptive_form)
        row("growth_pct", "Max growth per pass (%)", f"{defaults.growth_pct:g}", self.adaptive_form)
        self.adaptive.trace_add("write", self._adaptive_changed)

    def _adaptive_changed(self, *_):
        if self.adaptive.get():
            # An adaptive series starts at a single mesh. Retain the
            # user's final preset or custom resolution as the seed.
            seeds = {key: seq for key, seq in self.plans.items() if len(seq) == 1}
            self.mesh_choice.configure(values=tuple(seeds))
            final = self.plans[self.mesh_plan.get()][-1]
            self.mesh_plan.set(next(key for key, seq in seeds.items() if seq == final))
            self.adaptive_form.pack(fill="x")
        else:
            self.mesh_choice.configure(values=tuple(self.plans))
            self.adaptive_form.pack_forget()
        self._edited()

    def _adaptive_settings(self, meshes):
        if not self.adaptive.get():
            return None
        if len(meshes) != 1:
            raise ValueError("Select one seed mesh for adaptive refinement.")
        try:
            options = Adaptive(max_passes=int(self.entries["max_passes"].get()),
                               max_cells=int(self.entries["max_cells"].get()),
                               growth_pct=float(self.entries["growth_pct"].get()))
        except ValueError:
            raise ValueError("Use whole numbers for passes and cells and a numeric growth percentage.") from None
        options.validate()
        return options

    @staticmethod
    def _adaptive_note(adaptive, cells):
        if not adaptive:
            return ""
        if cells > adaptive.max_cells:
            raise ValueError(f"Seed mesh has {cells:,} cells. Raise the cell limit or choose a smaller seed.")
        return (f"Seed {cells:,} cells   ·   up to {adaptive.max_passes} passes   ·   "
                f"{adaptive.max_cells:,} cell limit")

    def _plan_changed(self, *_):
        if self.mesh_plan.get() == self._active_plan:
            return
        self._active_plan = self.mesh_plan.get()
        if "*" in self.plans[self._active_plan]:
            self.custom.pack(fill="x")
        else:
            self.custom.pack_forget()
        self._edited()

    def _busy(self, active):
        super()._busy(active)
        self.mesh_choice.configure(state="disabled" if active else "readonly")

    def _edited(self, variable=None, *_):
        # The change target grades an existing sequence of meshes.
        if self.result and variable == str(self.entries["target"]):
            self._hide_output()
            self._defer(self._draw)
            return
        super()._edited()

    def _target(self):
        try:
            target = float(self.entries["target"].get())
        except ValueError:
            target = 0.
        if not 0. < target <= 100.:
            raise ValueError("Use a positive mesh change target up to 100%.")
        return target

    def _settings(self):
        e = {k: v.get() for k, v in self.entries.items()}
        try:
            khz, temp = float(e["khz"]), float(e["temp"])
            steps = self.plans[self.mesh_plan.get()]
            meshes = tuple(fem3d.PRESETS[k] for k in steps if k != "*")
            if "*" in steps:
                meshes += (fem3d.Mesh3D(int(e["through"]), int(e["radial"]), int(e["angular"]),
                                        int(e["air"]), float(e["far"])),)
        except ValueError:
            raise ValueError("Enter numeric values and whole numbers for mesh counts and levels.") from None
        if not (1 <= khz <= 100000 and -75 <= temp <= 250):
            raise ValueError("Use 1–100000 kHz and −75 to 250 °C.")
        if len(meshes) > 1 and meshes[-1] == meshes[-2]:
            raise ValueError("Change at least one custom setting to compare with mesh C.")
        model = from_design(**self.design, frequency_hz=khz*1000, temperature_c=temp)
        adaptive = self._adaptive_settings(meshes)
        return dict(model=model, core=self.design["core"], meshes=meshes,
                    tolerance_pct=self._target(), executable=self.path.get().strip(),
                    adaptive=adaptive, adaptive_drive=tuple(self._drive()) if adaptive else None)

    def _preview(self):
        self._update_id = None
        self._hide_output()
        self.viewer.clear()
        self.banner.configure(text="Review the 3D mesh", fg=NAVY)
        self.plan_note.configure(text="")
        try:
            params = self._settings()
            m = params["model"]
            meshes = params["meshes"]
            for mesh in meshes:
                grid = make_grid(m, params["core"], mesh)
            adaptive = params["adaptive"]
            summary = self._adaptive_note(adaptive, grid.ids.size)
            mesh_preview(self.preview.figure, m, grid)
            self.preview.get_tk_widget().pack(fill="both", expand=True)
            self.preview.draw_idle()
            last = meshes[-1]
            tip = "Fine meshes can use several GB of RAM."
            if adaptive:
                tip += (" Allow at least three passes to confirm convergence." if adaptive.max_passes < 3
                        else " Check thickness and angular resolution separately.")
            self.plan_note.configure(text=(
                f"{last.through} through × {last.radial} across × {last.angular} angular"
                f"\nSurroundings {last.air}   ·   boundary {last.far_mm:g} mm"
                f"\n{tip}"))
            t = (m.foil_z_mm[0][1] - m.foil_z_mm[0][0])*1000
            if adaptive:
                self.banner.configure(text="Review the seed mesh for radial refinement")
            else:
                summary = (f"{grid.ids.size:,} cells on final mesh   ·   "
                           f"{len(meshes)} mesh{'es' if len(meshes) > 1 else ''}")
            self.caption.configure(text=(
                f"{len(m.labels)} rings   ·   {t:g} µm copper   ·   radii {m.inner_mm:g} to "
                f"{m.outer_mm:g} mm   ·   μr {m.mu_r:g}\n"
                f"Quarter model   ·   {summary}\n"
                "Ideal links replace vias, pads and leads. Ferrite loss is excluded."))
            fem.find_solver(params["executable"])
            self._status("Ready   ·   Ctrl+Enter to run")
            return True
        except (ValueError, OSError, ImportError) as exc:
            self._status(str(exc), True)

    def _draw(self):
        if self.result:
            try:
                target = self._target()
            except ValueError as exc:
                self._status(str(exc), True)
                return
            if target != self.result.tolerance_pct:
                self.result = replace(self.result, tolerance_pct=target)
        super()._draw()
        if self.result and self.book.winfo_manager():
            result = self.result
            notes = []
            if result.adaptive:
                notes.append(f"Run used {len(result.levels)} of {result.adaptive.max_passes} passes at "
                             f"{result.run_target_pct:g}%   ·   {result.stop_reason}")
                original = result.adaptive_drive
                changed = original and not np.allclose(original, self._drive(), rtol=1.e-13, atol=1.e-15)
                if changed or result.run_target_pct != result.tolerance_pct:
                    notes.append(f"Regraded at {result.tolerance_pct:g}% for this drive without another solve.")
            if any(elemental_heat(lv.checks) for lv in result.levels):
                notes.append("Elmer omitted body losses. Studio verified elemental Joule heat. See Checks.")
            checks = result.levels[-1].checks
            warning = any(checks.get(key, 0.) > limit for key, limit in self.engine._MAP_LIMITS.items())
            if warning:
                self.banner.configure(text=self.banner.cget("text") + "   ·   Review maps", fg=TONES["warn"])
                notes.append("See Checks for field residuals above the review limits.")
            if notes:
                if result.directory:
                    notes.append("Raw files saved in " + result.directory)
                self._status("   ·   ".join(notes), warning)

    def _heat_note(self):
        if elemental_heat(self.result.levels[-1].checks):
            return " Heat uses the verified elemental Joule output."
        return ""

    def _describe(self, event=None):
        if not self.result or not self.book.winfo_manager():
            return
        title = self.tabs[self.book.index("current")]
        comparison = "Δ is 100 × (Studio − Elmer) / |Elmer|."
        if not self.result.references:
            comparison = "Elmer results only."
        elif "Studio RZ Fine" in self.result.references:
            comparison += " Studio uses an area-weighted axisymmetric return."
        else:
            comparison += " Studio uses a reduced angular return model."
        self.caption.configure(text={
            "Losses": "Average power in full rings. " + comparison + self._heat_note(),
            "RAC & L": "Full port matrices from unit drives with separate return legs. " + comparison,
            "Foil currents": "Peak phasors in each ring. Parallel foils share turn voltage. "
                             "Circulating currents can flow in an open winding.",
            "Fields": "Maps mirror the quarter mesh. J and B average through the foil. "
                      "Loss uses volume quadrature. Select a bar to change foils.",
            "Yoke exposure": "Map integrals give the fraction of heat beyond the yoke. "
                             "See Losses for integrated body totals.",
            "Convergence": (f"Radial refinement only. Two consecutive changes below "
                            f"{self.result.tolerance_pct:g}% are required across the basis and selected drive. "
                            "Check thickness and angular resolution separately."
                            if self.result.adaptive else
                            f"Maximum change from the previous mesh. Target < {self.result.tolerance_pct:g}% "
                            "for R, L, current and power. I % uses the largest applied amplitude. "
                            "All unit drives and the selected drive are checked."),
            "Checks": "Compare currents, magnetic energy and power from independent calculations. "
                      "These checks test numerical consistency within each mesh.",
        }[title])
