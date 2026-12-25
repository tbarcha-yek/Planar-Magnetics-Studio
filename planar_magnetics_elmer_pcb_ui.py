"""Interactive PCB study with wall terminals, plated vias and real layer routes."""
import tkinter as tk
from tkinter import ttk

import planar_magnetics_elmer as fem
import planar_magnetics_elmer_pcb as pcb
from planar_magnetics_dialogs import NAVY, PAPER, TONES, _label
from planar_magnetics_elmer3d_ui import Elmer3DWindow
from planar_magnetics_elmer_ui import _note
from planar_magnetics_elmer_pcb_plots import PREVIEW_COLORS, FieldView, mesh_preview


class ElmerPCBWindow(Elmer3DWindow):
    """Use the same peak-drive editor, worker and export controls as the ring studies."""

    heading = "Elmer 3D · Routed PCB"
    model_caption = "PCB copper, vias and leads to the boundary"
    save_title = "Save PCB study"
    heat_caption = "mW incl. leads"
    topic = "elmer_pcb"
    view_class = FieldView
    tabs = ("Losses", "RAC & L", "Layers", "Vias", "Fields", "Convergence", "Refinement", "Depth", "Checks")
    engine = report = pcb
    plans = {
        "A  ·  Coarse check": "A",
        "B  ·  Thickness": "B",
        "C  ·  Finer geometry": "C",
        "D  ·  Foil edges": "D",
        "A → B": "AB",
        "B → C": "BC",
        "C → D": "CD",
        "A → B → C": "ABC",
        "A → B → C → D": "ABCD",
        "A → Custom": "A*",
        "B → Custom": "B*",
        "C → Custom": "C*",
        "Custom": "*",
        "Depth  ·  2 → 4": "T24*",
        "Depth  ·  4 → 8": "T48*",
        "Depth  ·  2 → 4 → 8": "T248*",
    }
    custom_default = "B"
    mesh_fields = (("through", "Cells through copper"), ("angular", "Divisions per circle"),
                   ("via_sides", "Sides per via"), ("radial", "Bands across foil"),
                   ("air", "Surrounding mesh level"))

    def _layout(self, context):
        super()._layout(context)
        self._display_mesh = None
        self.preview_bar = tk.Frame(self.right, bg=PAPER)
        selector = tk.Frame(self.preview_bar, bg=PAPER)
        selector.grid(row=0, column=0, sticky="w")
        self.preview_bar.columnconfigure(0, weight=1)
        _label(selector, "Preview layer", 9, NAVY).pack(side="left", padx=(0, 7))
        self.preview_foil = ttk.Combobox(selector, state="readonly", width=21)
        self.preview_foil.pack(side="left")
        self.preview_foil.bind("<<ComboboxSelected>>", self._view_layer)
        legend = tk.Frame(self.preview_bar, bg=PAPER)
        for label, color in PREVIEW_COLORS:
            tk.Frame(legend, width=11, height=11, bg=color).pack(side="left", padx=(9, 2))
            _label(legend, label, 9, NAVY).pack(side="left")

        def fit_legend(event):
            narrow = event.width < selector.winfo_reqwidth()+legend.winfo_reqwidth()
            legend.grid(row=1 if narrow else 0, column=0 if narrow else 1, sticky="w")

        self.preview_bar.bind("<Configure>", fit_legend)

    def _mesh_form(self, frame, row):
        super()._mesh_form(frame, row)
        self.depth_form = tk.Frame(self.custom, bg=PAPER)
        _label(self.depth_form, "Layers to refine", 9, NAVY).pack(anchor="w", pady=(4, 1))
        var = self.entries["depth_labels"] = tk.StringVar(self, "All")
        entry = ttk.Entry(self.depth_form, textvariable=var)
        entry.pack(fill="x")
        self.inputs.append(entry)
        _note(self.depth_form, "Enter All or layer names such as L02,L03,L04. "
              "Cells through copper applies to other layers.").pack(fill="x")
        self.compare = tk.BooleanVar(self, True)
        comparison = ttk.Checkbutton(frame, text="Compare with Studio on next run", variable=self.compare)
        comparison.pack(anchor="w", pady=(4, 2))
        self.inputs.append(comparison)

    def _plan_changed(self, *_):
        super()._plan_changed()
        if self.plans[self.mesh_plan.get()].startswith("T"):
            self.depth_form.pack(fill="x")
        else:
            self.depth_form.pack_forget()

    def _settings(self):
        try:
            khz = float(self.entries["khz"].get())
            temperature = float(self.entries["temp"].get())
            steps = self.plans[self.mesh_plan.get()]
            depth = steps.startswith("T")
            meshes = () if depth else tuple(pcb.PRESETS[k] for k in steps if k != "*")
            if "*" in steps:
                values = {key: int(self.entries[key].get()) for key, _ in self.mesh_fields}
                meshes += (pcb.PCBMesh(**values),)
        except ValueError:
            raise ValueError("Use numbers for the operating point and whole numbers for mesh settings.") from None
        if not (1 <= khz <= 100000 and -75 <= temperature <= 250):
            raise ValueError("Use 1–100000 kHz and −75 to 250 °C.")
        if len(meshes) > 1 and meshes[-1] == meshes[-2]:
            raise ValueError(f"Change at least one custom setting to compare with mesh {steps[0]}.")
        design = pcb.from_design(**self.design, frequency_hz=khz*1000, temperature_c=temperature)
        if depth:
            labels = self.entries["depth_labels"].get().strip()
            if labels.lower() == "all":
                labels = design.model.labels
            meshes = pcb.depth_series(meshes[0], labels, tuple(map(int, steps[1:-1])))
        adaptive = self._adaptive_settings(meshes)
        return dict(design=design, meshes=meshes, tolerance_pct=self._target(), compare=self.compare.get(),
                    adaptive=adaptive, adaptive_drive=self._drive() if adaptive else None,
                    executable=self.path.get().strip())

    def _hide_preview(self):
        super()._hide_preview()
        self._display_mesh = None
        self.preview_bar.pack_forget()

    def _view_layer(self, event=None):
        if self._display_mesh is None:
            return
        model, grid = self._display_mesh
        mesh_preview(self.preview.figure, model, grid, self.preview_foil.current())
        self.preview.draw_idle()

    def _preview(self):
        self._update_id = None
        self._hide_output()
        self.viewer.clear()
        self.banner.configure(text="Review the routed PCB mesh", fg=NAVY)
        self.plan_note.configure(text="")
        try:
            from planar_magnetics_elmer_pcb_mesh import make_grid, depth_grids
            params = self._settings()
            design, meshes = params["design"], params["meshes"]
            model = design.model
            last = meshes[-1]
            if last.depth_count:
                grid = depth_grids(design, meshes)[-1]
            else:
                for mesh in meshes:
                    grid = make_grid(design, mesh)
            adaptive = params["adaptive"]
            plan = self._adaptive_note(adaptive, grid.ids.size)
            if adaptive:
                self.banner.configure(text="Review the starting mesh for adaptive refinement")
                tip = ("Allow at least three passes to confirm convergence." if adaptive.max_passes < 3
                       else "Check copper thickness resolution separately.")
            else:
                plan = (f"{grid.ids.size:,} cells on final mesh   ·   {len(meshes)} mesh"
                        f"{'es' if len(meshes) > 1 else ''}")
                tip = "A is a coarse first check."
            values = [f"{label}  ·  {model.names[p]}  ·  T{turn}"
                      for label, p, turn in zip(model.labels, model.ports, model.turns)]
            selected = self.preview_foil.current()
            self.preview_foil.configure(values=values)
            self.preview_foil.current(selected if 0 <= selected < len(values) else 0)
            self.preview_bar.pack(fill="x", pady=(0, 5))
            self._display_mesh = model, grid
            self._view_layer()
            self.preview.get_tk_widget().pack(fill="both", expand=True)
            through = f"{last.through} through"
            if last.depth_count:
                through = f"{last.depth_count} through on {len(last.depth_labels)} selected"
                tip = "Fixed XY. Added planes also split vias and air."
            self.plan_note.configure(text=(
                f"{through}   ·   {last.radial} radial   ·   {last.angular} per circle\n"
                f"{last.via_sides} sides per via   ·   surroundings {last.air}\n"
                f"{tip} Finer meshes can exceed available RAM. Run one study at a time."
            ), fg=TONES["warn"])
            vias = sum(region.kind == "via" for region in grid.regions)
            via_type = "solid vias" if design.d.via_drill_mm is None else "plated barrels"
            thickness = 1000 * (model.foil_z_mm[0][1] - model.foil_z_mm[0][0])
            self.caption.configure(text=(
                f"{len(model.labels)} layers with copper   ·   {thickness:g} µm   ·   {vias} {via_type}   ·   "
                f"{len(model.names)} windings   ·   μr {model.mu_r:g}\n"
                f"{plan}   ·   Positive current enters IN."
            ))
            fem.find_solver(params["executable"])
            self._status("Ready   ·   Ctrl+Enter to run")
            return True
        except (ValueError, OSError, ImportError) as exc:
            self._status(str(exc), True)

    def _draw(self):
        super()._draw()
        if (self.result and self.book.winfo_manager() and any(
                lv.checks.get(pcb._WORK, 0.) >= pcb._WORK_LIMIT for lv in self.result.levels)):
            self.banner.configure(text=self.banner.cget("text") + "   ·   Review complex work",
                                  fg=TONES["warn"])

    def _describe(self, event=None):
        if not self.result or not self.book.winfo_manager():
            return
        title = self.tabs[self.book.index("current")]
        comparison = ("Δ is 100 × (Studio − Elmer) / |Elmer|." if self.result.references
                      else self.result.comparison_note or "Elmer results only.")
        target = f"Target < {self.result.tolerance_pct:g}% change from the preceding mesh. "
        if self.result.adaptive:
            target += ("Two consecutive changes must pass across the basis and selected drive. "
                       "Forms compares each region’s loss matrix.")
            refinement = ("Streak counts consecutive passes within target. Inspect the largest change "
                          "and its location. Changing the drive or target regrades these same meshes.")
        else:
            target += "Check matrix entries, drive inductance and loss changes."
            refinement = "Check which entry, conductor or drive changed most at each mesh transition."
            if self.result.levels[0].mesh.depth_count:
                target += " Depth steps only. Check planar refinement separately. See Depth and Checks for field warnings."
        if len(self.result.model.names) == 2:
            depth = ("Wall R12 and foil heat including pads, with natural current sharing. "
                     "P (1,0), S (0,1), Q (1,2j), OPP (1,−2), CM (2,1) A peak. "
                     f"Absolute step < {self.result.tolerance_pct:g}%. Fields checks both meshes.")
            if not self.result.levels[0].mesh.depth_count:
                depth += " Select a Depth plan to isolate thickness."
            elif title == "Depth":
                from planar_magnetics_elmer_pcb_report import depth_summary
                counts = depth_summary(self.result)
                if counts:
                    summary = ", ".join(f"{label} {a}/{b}" for label, (a, b) in counts.items())
                    depth += f" Steps passed by mesh — {summary}. Check planar refinement separately."
        else:
            depth = "The five-drive screen requires two windings. See Convergence for this port count."
        self.caption.configure(text={
            "Losses": "Terminal loss includes both wall leads. PCB loss includes the vias. "
                      + comparison + self._heat_note(),
            "RAC & L": "Wall matrices include both leads per winding. Drive L is referred to the "
                       "first winding carrying current. " + comparison,
            "Layers": "Foil loss includes pads. The slice adds that winding’s via copper within "
                      "the foil thickness. The slices exclude via losses between layers.",
            "Vias": "Each row shows total via heat and the peak axial phasor at the cut with the "
                    "largest current magnitude. Positive current flows up from the bottom of the PCB.",
            "Fields": "Choose a foil, via or lead and a depth. Select a bar to switch parts. "
                      "Loss is integrated from J. Full depth averages the selected part along z.",
            "Convergence": target,
            "Refinement": refinement,
            "Depth": depth,
            "Checks": "Inspect reciprocity, terminal power, energy and field residuals. "
                      f"Complex work compares integrated J and B against IᴴV. Target < {pcb._WORK_LIMIT:g} µΩ.",
        }[title])
