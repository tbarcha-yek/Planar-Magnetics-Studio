#!/usr/bin/env python3
"""
================================================================================
 PLANAR MAGNETICS STUDIO - GUI front-end for the planar magnetics toolkit
================================================================================
Four-stage wizard for the single-turn-per-layer winding standard.

1. Set the core, material, and clearances; preview the coil and board.
2. Choose the winding structure, copper, and dielectric.
3. Assign each layer, inspect the cross-section, and check the stack budget.
4. Inspect the populated assembly, analyze the design, save settings, or export.

VERSION HISTORY (GUI side; the engine's history is in the toolkit
header, which is the authoritative record):
  v7.3.0 Revised workspace and analysis windows; see the accompanying audit.
  v7.2.0 "Winding sense" (chirality) selector on the winding screen:
        CW - clockwise, the platform standard and the behavior of every
        earlier version - or CCW, the in-plane y-mirror twin for
        paralleled mirror pairs (anti-aligned moments; see the toolkit
        v7.2.0 header for the geometry rules). Persisted in settings as
        winding.chirality; files from older versions load as CW.
  v6.12 Screen-size fixes: the control panel on the coil-designer
        screen and the layer-stackup screen now scroll vertically when
        the window is too short, so Load Settings / Continue / Back stay
        reachable on small monitors without maximising. Default window
        1150x760 with a 900x560 minimum. Maxwell Eddy export now emits
        core-loss coefficients for JSON materials (see toolkit header)
        and its dialog gains a Solution temperature field.
  v6.11 "Solution temperature (C)" added directly under the default
        analysis frequency on the layer-stackup screen (default 25 C,
        range -75..250, saved as stack.default_temp_C). Pre-fills the
        DCR / ACR / operating-point windows and the Q3D export dialog.
        Read the toolkit header note: the operating-point window's
        pre-fill moves from 100 C to 25 C, which changes which
        saturation limit that window applies.
  v6.10 Engine-only release (Ferroxcube piecewise core-loss model, see
        toolkit header); the operating-point window now reports core
        loss from the vendor band covering the chosen frequency and at
        the chosen temperature.
  v6.9  Layer-stackup screen gains "PCB placement in core window"
        (Centered / Bottom = min cu2core_z margin away from the gap /
        Specify bottom clearance, validated against cu2core_z at the
        MMC window on both sides) and "Default analysis frequency"
        which pre-fills every analysis window and export while each
        keeps its own field. Maxwell / Q3D / Eddy exports each gather
        ALL parameters in a single dialog, then the file picker; Eddy
        gains sweep bounds and primary-current control in that dialog.
        E+I cores now render ER-below / I-plate-on-top everywhere.
        Settings schema: stack.pcb_placement, stack.default_f_khz.
  v6.8  JSON-driven libraries. Core and material dropdowns populate
        from planar_magnetics_cores.json / _materials.json next to the
        scripts (warning banner + built-in fallback if unreadable);
        the material list filters to the models available for the
        selected core SET. New "Adhesive bondline (um)" entry under the
        gap on Screen 1 - center separation g + t, legs t - carried
        into every figure, export and the settings file (adhesive_um,
        validated 0-200 um).
  v6.7  Engine-only release (self-capacitance exact-profile fix, see
        toolkit header); the Capacitances window numbers change, its
        footnote now says "exact along-turn potential profile".
  v6.6  Design-settings persistence. "Save Settings..." on the final
        (populated stack) screen writes EVERY setting on all screens -
        core/material/gap, all margins, winding structure with per-
        winding turns & parallels and axis mode, stack globals, and the
        full layer assignment - to a JSON file (raw entry text is
        stored, so units round-trip as typed). "Load Settings..."
        (Screen 1, bottom left) validates the file against the current
        libraries BEFORE touching any widget (validate_settings(), a
        pure function), then repopulates every screen; the layer
        assignment is restored when the stackup screen is next built.
        A rejected file changes nothing and lists every problem.
        Screen 1 margins each carry a one-line plain-language
        explanation beside the entry (MARGIN_HELP), with a header note
        on the [dia]/[rad] and pcb2core_*/cu2pcb_* conventions - the
        left panel widened into the unused gap before the drawing.
        Final-screen button bar rebuilt as a uniform 7x2 grid (all
        buttons equal width); the Allegro export button is removed from
        the GUI while export_allegro_file() and the toolkit backend
        remain callable. Coil-drawing callouts uncrossed (see toolkit
        header).
  v6.5  Two secondaries. Winding-count spinboxes now bound by the
        toolkit's MAX_PRIMARIES / MAX_SECONDARIES rather than a local
        constant, so the GUI cannot offer a structure the engine will
        reject. New "Region axes" selector on Screen 2:
          fit   - bisectors of the slot-free arc (default)
          split - literal 45/135, which RAISES on ER-class cores
        The stack screen header reports the resolved axis of every
        winding, the board-bearing arc of the via ring, and the axis-fit
        note when the requested split had to move. The coupling window
        is NxN (was gated to exactly two windings) and titles itself
        with the matrix size.
  v6.4  superseded, do not cite - see the toolkit header.
  v6.3  KiCad / Allegro export buttons, testboard build.

Requires: planar_magnetics_toolkit.py in the same directory,
          matplotlib, numpy, tkinter (python3-tk).

Run:  python planar_magnetics_studio.py
================================================================================
"""

__version__ = "7.3.0"

import json
import math
import tempfile
import os

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

from planar_magnetics_dialogs import AnalysisWindow, StudioFigureCanvas, ask_export

from planar_magnetics_toolkit import (CoreDims, Margins, Winding,
                                        WindingPlan, Stackup, CU_WEIGHTS_UM,
                                        winding_colors, derive, build_outline,
                                        render_axes, render_stack_axes,
                                        assemble_stack3d, render_stack3d_axes,
                                        render_layer_check_fig, via_pitch_deg,
                                        max_layers_fit, stack_height_mm,
                                        render_dcr_fig, render_acr_fig,
                                        render_cap_fig, DIELECTRICS,
                                        CORE_MATERIALS, gapped_A_L_nH,
                                        render_coupling_fig, render_op_fig,
                                        export_dxf, export_kicad,
                                        export_kicad_testboard, kicad_stack_note,
                                        export_allegro_skill,
                                        export_maxwell_script,
                                        export_q3d_script,
                                        export_maxwell_eddy_script,
                                        MAX_PRIMARIES, MAX_SECONDARIES,
                                        load_core_library,
                                        load_material_library,
                                        material_models_for, mat_adapter,
                                        core_from_json, resolve_A_L_nH,
                                        BLANK_LAYER)

# v6.8: the core and material libraries live in JSON files next to the
# scripts (planar_magnetics_cores.json / planar_magnetics_materials.json)
# and are loaded at startup; the dict below is only the LAST-RESORT
# fallback when the cores file is missing or unreadable, so the app
# still opens with the historical built-in core.
_FALLBACK_CORE_LIBRARY = {
    "ER23/3.6/13": CoreDims(bd_nom=12.5, bd_tol=0.25,
                            din_nom=8.0,  din_tol=0.2,
                            dout_nom=20.2, dout_tol=0.4,
                            a_nom=23.2,   a_tol=0.45),
    # "ER32/5/21":  CoreDims(...),      # future
}

_here = os.path.dirname(os.path.abspath(__file__))
CORES_JSON = os.path.join(_here, "planar_magnetics_cores.json")
MATERIALS_JSON = os.path.join(_here, "planar_magnetics_materials.json")
LIBRARY_ERRORS = []
try:
    CORE_JSON_LIBRARY = load_core_library(CORES_JSON)
except (OSError, ValueError) as exc:
    LIBRARY_ERRORS.append(f"Cores: {exc}")
    CORE_JSON_LIBRARY = {}
try:
    MATERIAL_LIBRARY_JSON = load_material_library(MATERIALS_JSON)
except (OSError, ValueError) as exc:
    LIBRARY_ERRORS.append(f"Materials: {exc}")
    MATERIAL_LIBRARY_JSON = {}

CORE_LIBRARY = {name: core_from_json(entry)
                for name, entry in CORE_JSON_LIBRARY.items()
                if material_models_for(entry, MATERIAL_LIBRARY_JSON)}
if not CORE_LIBRARY:
    if not LIBRARY_ERRORS:
        LIBRARY_ERRORS.append("No listed core has a populated material model.")
    CORE_JSON_LIBRARY = {}
    MATERIAL_LIBRARY_JSON = {}
    CORE_LIBRARY = _FALLBACK_CORE_LIBRARY

MARGIN_FIELDS = [
    ("pcb2core_bd",   "pcb2core_bd  [dia]  (leg-slot height)", 0.15),
    ("pcb2core_din",  "pcb2core_din [dia]  (pole hole)",       0.15),
    ("pcb2core_dout", "pcb2core_dout [dia] (window)",          0.15),
    ("pcb2core_a",    "pcb2core_a   [dia]  (overall cutout)",  0.15),
    ("cu2pcb_in",     "cu2pcb_in    [rad]",                    0.3),
    ("cu2pcb_out",    "cu2pcb_out   [rad]",                    0.3),
    ("cu2cu",         "cu2cu (slit width)",                    0.6),
    ("via_area_dia",  "via_area_dia",                          2.3),
    ("via_drill_mm",  "via drill (mm, per barrel)",            0.5),
    ("via_plating_um","via plating wall (um)",                 35.0),
    ("vias_per_site", "vias per site (1-3 line, 4 = \"+\")",  4),
    ("cu2core_z",     "cu2core_z [top/bot vertical]",          0.2),
]
OPTIONAL_FIELDS = [
    ("r_fillet_outer", "r_fillet_outer (blank = via/2)"),
    ("r_round_inner",  "r_round_inner  (blank = via/2)"),
]

# One-line explanation per margin, shown beside each entry on Screen 1.
# Convention reminder: pcb2core_* size the BOARD CUTOUT against the core
# at MMC ([dia] = diametral/total values); cu2pcb_* set the COPPER back
# from the finished board edges ([rad] = radial, per side).
MARGIN_HELP = {
    "pcb2core_bd":
        "Board cutout for the outer-leg slots: grows the core's slot "
        "height bd by this much, so the board never touches the legs.",
    "pcb2core_din":
        "Center hole: grows the core pole diameter din by this much, "
        "so the board clears the pole.",
    "pcb2core_dout":
        "Board tongue: STOPS SHORT of the winding-window wall dout by "
        "this much (subtracted, unlike the two above).",
    "pcb2core_a":
        "Overall cutout: grows the core's total width a by this much.",
    "cu2pcb_in":
        "Copper setback from the inner board edge; directly sets "
        "r_in_win (inner copper radius).",
    "cu2pcb_out":
        "Copper setback from the outer board edge; directly sets "
        "r_out_win (outer copper radius).",
    "cu2cu":
        "The slit width, and the minimum copper-to-copper spacing "
        "everywhere (via-pad webs, jumper gaps).",
    "via_area_dia":
        "Diameter of each round via landing area (the two 'ears'); "
        "sets the tab size, cap radius, and the via ring.",
    "via_drill_mm":
        "Diameter drilled before plating. Finished hole diameter is the drill "
        "diameter minus twice the wall thickness. Blank selects solid vias.",
    "via_plating_um":
        "Plated wall thickness of each barrel; with the drill, sets "
        "barrel resistance and the IPC current rating.",
    "vias_per_site":
        "Barrels per landing site: 1-3 in a tangential line, 4 = the '+' "
        "cluster (arm radius = pitch/sqrt(2)).",
    "cu2core_z":
        "Vertical copper-to-core clearance, top AND bottom; sets the "
        "stack height budget between the core halves.",
    "r_fillet_outer":
        "Fillet where the tab meets the outer arc. Blank = "
        "via_area_dia/2.",
    "r_round_inner":
        "Round where the slit meets the inner arc. Blank = "
        "via_area_dia/2.",
}

# v6.5: the via ring has only two 180 deg halves and the core leg slots
# eat ~87 deg of each, so a role can host at most two chains.
MAX_WINDINGS = max(MAX_PRIMARIES, MAX_SECONDARIES)
DEFAULT_CU = "2 oz"
DEFAULT_DIEL = "5"          # in DEFAULT_DIEL_UNIT
DEFAULT_DIEL_UNIT = "mil"   # 5 mil = 0.127 mm polyimide


SETTINGS_VERSION = 1


def _number(value, label, minimum=None, maximum=None):
    """Parse a finite scalar from an entry or a JSON field."""
    try:
        if isinstance(value, bool):
            raise ValueError
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{label} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{label} must be a finite number")
    if minimum is not None and result < minimum:
        raise ValueError(f"{label} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{label} must be at most {maximum}")
    return result


def _margins_from_fields(fields):
    """Use the same physical input checks for typed and saved designs."""
    optional = {name for name, _ in OPTIONAL_FIELDS}
    required = {name for name, _, _ in MARGIN_FIELDS}
    unknown = set(fields) - required - optional
    if unknown:
        raise ValueError(f"Unknown margin field: {', '.join(sorted(unknown))}")
    values = {}
    for name in sorted(required | optional):
        raw = fields.get(name)
        if name in optional | {"via_drill_mm"} and raw in (None, ""):
            values[name] = None
            continue
        values[name] = _number(raw, name, 0)
    for name in ("via_area_dia", "cu2cu", "via_drill_mm", "via_plating_um"):
        if values[name] == 0:
            raise ValueError(f"{name} must be greater than zero")
    n = values["vias_per_site"]
    if not n.is_integer() or not 1 <= n <= 4:
        raise ValueError("vias_per_site must be an integer from 1 to 4")
    values["vias_per_site"] = int(n)
    return Margins(**values)


def _stack_globals(cu, value, unit, material, er, loss_tangent):
    if cu not in CU_WEIGHTS_UM:
        raise ValueError(f"Unknown copper weight: {cu!r}")
    if unit not in ("mm", "mil"):
        raise ValueError("Dielectric unit must be mm or mil")
    if material not in DIELECTRICS:
        raise ValueError(f"Unknown dielectric material: {material!r}")
    thickness = _number(value, "Dielectric thickness", 0)
    if unit == "mil":
        thickness *= 0.0254
    if thickness <= 0:
        raise ValueError("Dielectric thickness must be greater than zero")
    return (cu, thickness, _number(er, "Relative permittivity", 1),
            _number(loss_tangent, "Loss tangent", 0))


def _pcb_placement(mode, height, n_layers, cu, diel, core, margins, derived):
    """Constrain all utilized layers, including blanks, at worst-case build height."""
    maximum = max_layers_fit(derived, cu, diel)
    if n_layers > maximum:
        raise ValueError(f"{n_layers} utilized layers exceed the {maximum}-layer "
                         "limit for this core, copper weight and dielectric.")
    if mode == "centered":
        return None
    if mode == "bottom":
        return margins.cu2core_z
    if mode != "height":
        raise ValueError("PCB placement mode must be centered, bottom or height")
    bottom = _number(height, "Bottom copper clearance (mm)", margins.cu2core_z)
    maximum_height = stack_height_mm(n_layers, cu, diel) * (1 + margins.pcb_h_tol)
    top = core.window_total_min - bottom - maximum_height
    if top + 1e-9 < margins.cu2core_z:
        raise ValueError(f"At maximum PCB thickness ({maximum_height:.3f} mm), "
                         f"top clearance is {top:.3f} mm. This design requires "
                         f"at least {margins.cu2core_z:g} mm.")
    return bottom


def validate_settings(data: dict) -> list:
    """Preflight a design against the same model and MMC limits as the wizard."""
    if not isinstance(data, dict) or data.get("app") != "planar_magnetics_studio":
        return ["This is not a Planar Magnetics Studio design file."]
    version = data.get("settings_version", 0)
    if type(version) is not int or not 0 <= version <= SETTINGS_VERSION:
        return [f"Unsupported settings_version {version!r}"]
    errors = []
    for section in ("coil", "winding", "stack"):
        if not isinstance(data.get(section), dict):
            errors.append(f"{section} must be a JSON object")
    if errors:
        return errors
    coil, wind, stack = data["coil"], data["winding"], data["stack"]
    core = margins = derived = plan = None
    try:
        name = coil.get("core")
        if not isinstance(name, str) or name not in CORE_LIBRARY:
            raise ValueError(f"Unknown core {name!r}")
        models = (material_models_for(CORE_JSON_LIBRARY[name], MATERIAL_LIBRARY_JSON)
                  if name in CORE_JSON_LIBRARY and MATERIAL_LIBRARY_JSON
                  else CORE_MATERIALS.get(name, {}))
        if not isinstance(coil.get("material"), str) or coil["material"] not in models:
            raise ValueError(f"Unknown material {coil.get('material')!r} for {name}")
        _number(coil.get("gap_mm", 0), "Center-post gap (mm)", 0)
        _number(coil.get("adhesive_um", 0), "Adhesive bondline (µm)", 0, 200)
        for key in ("show_core", "show_pcb", "annotate"):
            if key in coil and type(coil[key]) is not bool:
                raise ValueError(f"{key} must be true or false")
        if not isinstance(coil.get("margins"), dict):
            raise ValueError("margins must be a JSON object")
        margins = _margins_from_fields(coil["margins"])
        core = CORE_LIBRARY[name]
        derived = derive(core, margins)
    except (ValueError, AssertionError, ArithmeticError) as exc:
        errors.append(f"Coil: {exc}")

    try:
        ws = wind.get("windings")
        if not isinstance(ws, list) or not all(isinstance(w, dict) for w in ws):
            raise ValueError("windings must be a list of winding objects")
        if wind.get("kind") not in ("Transformer", "Inductor"):
            raise ValueError("kind must be Transformer or Inductor")
        windings = []
        for w in ws:
            name = w.get("name")
            if not isinstance(name, str) or not name.startswith(("P", "S")):
                raise ValueError("Each winding needs a P or S winding name")
            if type(w.get("turns")) is not int or type(w.get("parallel")) is not int:
                raise ValueError(f"{name}: turns and parallel must be integers")
            role = "primary" if name.startswith("P") else "secondary"
            windings.append(Winding(name, role, w["turns"], w["parallel"]))
        axis, sense = wind.get("axis_mode"), wind.get("chirality")
        candidate = WindingPlan(wind["kind"].lower(), windings,
                                axis_mode="fit" if axis is None else axis,
                                chirality="CW" if sense is None else sense)
        candidate.validate()
        for prefix, role in (("P", "primary"), ("S", "secondary")):
            names = [w.name for w in candidate.of_role(role)]
            if set(names) != {f"{prefix}{i+1}" for i in range(len(names))}:
                raise ValueError(f"{role} names must be consecutive from {prefix}1")
        plan = candidate
    except ValueError as exc:
        errors.append(f"Winding: {exc}")

    try:
        cu, diel, er, td = _stack_globals(
            stack.get("cu_weight"), stack.get("diel_value"), stack.get("diel_unit"),
            stack.get("diel_material"), stack.get("er", 3.4), stack.get("tan_d", 0.002))
        _number(stack.get("default_f_khz", 350), "Default frequency (kHz)", 1, 100000)
        _number(stack.get("default_temp_C", 25), "Solution temperature (°C)", -75, 250)
        pp = stack.get("pcb_placement")
        if pp is None:
            pp = {"mode": "centered"}
        if not isinstance(pp, dict):
            raise ValueError("pcb_placement must be a JSON object")
        layers, turns = stack.get("layers"), stack.get("layer_turns")
        if layers is not None and (not isinstance(layers, list)
                                   or any(not isinstance(n, str) for n in layers)):
            raise ValueError("layers must be a list of winding names")
        if turns is not None:
            if (layers is None or not isinstance(turns, list) or len(turns) != len(layers)
                    or any((t is not None and type(t) is not int)
                           or (n == BLANK_LAYER and t not in (None, 0))
                           for n, t in zip(layers, turns))):
                raise ValueError("layer_turns must match layers, with integer turns "
                                 "and null or zero on blank layers")
        if plan is not None:
            n = len(layers) if layers is not None else plan.total_layers
            if derived is not None:
                _pcb_placement(pp.get("mode"), pp.get("height_mm"),
                               n, cu, diel, core, margins, derived)
            if layers is not None:
                stk = Stackup(layers, cu, diel, er=er, tan_d=td, layer_turns=turns)
                stk.validate(plan)
                if derived is not None:
                    assemble_stack3d(derived, plan, stk)
    except (ValueError, TypeError, ArithmeticError, AssertionError) as exc:
        errors.append(f"Stack: {exc}")
    return errors


class _StagePage(ttk.Frame):
    """Keep the progress indicator synchronized with every navigation path."""

    def __init__(self, master, app, index):
        super().__init__(master)
        self._app = app
        self._index = index

    def tkraise(self, aboveThis=None):
        super().tkraise(aboveThis)
        self._app._show_stage(self._index)


class CoilApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Planar Magnetics Studio v%s" % __version__)
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        dpi_ratio = self.winfo_fpixels("1i") / 96
        self._ui_scale = 1.0 if dpi_ratio < 1.05 else dpi_ratio
        self.geometry(f"{min(round(1240 * self._ui_scale), screen_w - 24)}x"
                      f"{min(round(800 * self._ui_scale), screen_h - 80)}")
        self.minsize(min(round(850 * self._ui_scale), screen_w - 24),
                     min(round(500 * self._ui_scale), screen_h - 80))
        self._configure_theme()
        self._build_header()

        self.coil_state = None     # (core, margins, derived, outline)
        self.winding_plan = None   # WindingPlan (Screen 2 confirmed)
        self.stackup = None        # Stackup     (Screen 3 confirmed)
        self._built_plan_sig = None  # plan Screen 3 was last built for
        self._pending_layers = None  # layer names loaded from a settings
        self._pending_layer_turns = None   # v7.0 explicit per-layer turns
        self._pending_utilized = None      # v7.0 utilized layer count
                                     # file, applied when Screen 3 builds
        # v6.9: PCB placement + default analysis frequency (Screen 3);
        # tk variables live here so Screen 3 rebuilds keep the values
        self.pcb_place_var = tk.StringVar(value="Centered")
        self.pcb_h_var = tk.StringVar(value="")
        self.freq_var = tk.StringVar(value="350")
        self.temp_var = tk.StringVar(value="25")
        self.pcb_c_bot_mm = None     # resolved on Continue (None=centered)
        self.default_f_khz = 350.0
        self.default_temp_C = 25.0
        if LIBRARY_ERRORS:
            self.after(200, lambda: messagebox.showwarning(
                "Library files",
                "Could not load the JSON libraries - falling back to the "
                "built-in core/material tables:\n\n- "
                + "\n- ".join(LIBRARY_ERRORS)
                + "\n\nExpected files next to the scripts:\n%s\n%s"
                % (CORES_JSON, MATERIALS_JSON)))

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        self.page_coil = _StagePage(container, self, 0)
        self.page_wind = _StagePage(container, self, 1)
        self.page_stack = _StagePage(container, self, 2)
        self.page_stack3d = _StagePage(container, self, 3)
        for p in (self.page_coil, self.page_wind, self.page_stack,
                  self.page_stack3d):
            p.grid(row=0, column=0, sticky="nsew")

        self._build_coil_page(self.page_coil)
        self._build_winding_page(self.page_wind)
        # stack page is (re)built on entry, from the current WindingPlan
        self.page_coil.tkraise()
        self.on_draw()

    # ==================================================================
    # small helper: a vertically scrollable panel
    # ==================================================================
    def _build_header(self):
        self._stage_labels = []
        header = tk.Frame(self, bg="#18323A", padx=16, pady=10)
        header.pack(side="top", fill="x")
        mark = tk.Canvas(header, width=32, height=29, bg="#18323A",
                         highlightthickness=0)
        mark.pack(side="left", padx=(0, 9))
        for off, color in ((8, "#64A99B"), (4, "#A1CBBC"), (0, "#F3C48F")):
            mark.create_line(2, 11 + off, 15, 4 + off, 29, 11 + off,
                             15, 18 + off, 2, 11 + off, fill=color,
                             width=2, joinstyle="round")
        tk.Label(header, text="Planar Magnetics Studio", bg="#18323A",
                 fg="#FFFFFF", font=(self._ui_family, 14, "bold")).pack(side="left")
        stages = tk.Frame(header, bg="#18323A")
        stages.pack(side="right")
        for i, name in enumerate(("Coil", "Windings", "Stackup", "Review")):
            if i:
                tk.Label(stages, text="›", bg="#18323A", fg="#89A8AC",
                         padx=4).pack(side="left")
            label = tk.Label(stages, text=name, padx=7, pady=3,
                             font=(self._ui_family, 10))
            label.pack(side="left")
            self._stage_labels.append(label)

    def _show_stage(self, active):
        for i, label in enumerate(self._stage_labels):
            label.configure(bg="#D4ECE6" if active == i else "#18323A",
                            fg="#173E3A" if active == i else "#D0DFDF")

    def _configure_theme(self):
        from tkinter import font as tkfont
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        families = set(tkfont.families(self))
        self._ui_family = next((f for f in ("Inter", "Segoe UI", "Noto Sans",
                                            "Helvetica", "Arial")
                                if f in families),
                               tkfont.nametofont("TkDefaultFont").actual("family"))
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family=self._ui_family, size=10)
        ink, mute, teal, line = "#162D36", "#48616B", "#12675F", "#C9D6D7"
        style.configure(".", background="white", foreground=ink,
                        font="TkDefaultFont", bordercolor=line,
                        lightcolor=line, darkcolor=line, troughcolor="#EEF3F3",
                        selectbackground=teal, selectforeground="white")
        style.configure("TButton", padding=(10, 5), background="#F1F6F5")
        style.map("TButton", background=[("pressed", "#D0E6E1"),
                                         ("active", "#E0EEEB")])
        style.configure("Accent.TButton", foreground="white", background=teal,
                        bordercolor=teal, lightcolor=teal, darkcolor=teal)
        style.map("Accent.TButton", background=[("disabled", "#729991"),
                                                ("pressed", "#0A423D"),
                                                ("active", "#0E554F")])
        style.configure("Title.TLabel", font=(self._ui_family, 16, "bold"))
        style.configure("Section.TLabel", font=(self._ui_family, 11, "bold"))
        style.configure("Muted.TLabel", foreground=mute)
        style.configure("Note.TLabel", foreground=mute, font=(self._ui_family, 9))
        style.configure("TLabelframe", bordercolor=line)
        style.configure("TLabelframe.Label", font=(self._ui_family, 10, "bold"))
        for name in ("TEntry", "TCombobox", "TSpinbox"):
            style.configure(name, padding=3, fieldbackground="white")
            style.map(name, fieldbackground=[("disabled", "#EDF1F1"),
                                              ("readonly", "#F7FAFA")])
        style.configure("TNotebook", borderwidth=0, tabmargins=(0, 0, 0, 0))
        style.configure("TNotebook.Tab", padding=(10, 5))
        style.map("TNotebook.Tab", background=[("selected", "#DDEFEA")],
                  foreground=[("selected", "#124C45")])
        style.configure("Vertical.TScrollbar", arrowsize=12, width=12)
        style.configure("TCheckbutton", background="white")
        style.map("TCheckbutton", background=[("active", "#E6F1EF")])
        self.option_add("*TCombobox*Listbox.font", "TkTextFont")

    def _scroll_panel(self, parent):
        """Scroll only this panel, including when focus moves below the fold."""
        canvas = tk.Canvas(parent, highlightthickness=0, bg="white",
                           borderwidth=0, width=1, height=1)
        bar = ttk.Scrollbar(parent, command=canvas.yview)
        canvas.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        inner = ttk.Frame(canvas)
        item = canvas.create_window(0, 0, window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox(item)))

        def update_bar(lo, hi):
            bar.set(lo, hi)
            needed = float(lo) > 0 or float(hi) < 1
            if needed != bool(bar.winfo_manager()):
                if needed:
                    bar.grid()
                else:
                    bar.grid_remove()
        canvas.configure(yscrollcommand=update_bar)
        # Tk dispatches wheel and focus events on a child to its toplevel
        # bindtag. Scope the handler to this panel and remove it on rebuild.
        def is_child(widget):
            while widget is not None:
                if widget is inner:
                    return True
                widget = getattr(widget, "master", None)
            return False

        def wheel(event):
            widget = self.winfo_containing(event.x_root, event.y_root)
            if (widget is canvas or is_child(widget)) and bar.winfo_ismapped():
                up = getattr(event, "num", 0) == 4 or getattr(event, "delta", 0) > 0
                canvas.yview_scroll(-1 if up else 1, "units")
                return "break"

        def focus(event):
            w = event.widget
            if not is_child(w) or not bar.winfo_ismapped():
                return
            top = w.winfo_rooty() - inner.winfo_rooty()
            low, high = canvas.canvasy(0), canvas.canvasy(canvas.winfo_height())
            if top < low or top + w.winfo_height() > high:
                off = top if top < low else top + w.winfo_height() - canvas.winfo_height()
                canvas.yview_moveto(max(0, off) / max(1, inner.winfo_height()))

        bindings = [(s, self.bind(s, wheel, add="+")) for s in
                    ("<MouseWheel>", "<Button-4>", "<Button-5>")]
        bindings.append(("<FocusIn>", self.bind("<FocusIn>", focus, add="+")))
        def cleanup(event):
            if event.widget is inner:
                for sequence, token in bindings:
                    self.unbind(sequence, token)
        inner.bind("<Destroy>", cleanup)
        return inner

    def _side_layout(self, page, title, width=362, clearance=None):
        width = round(width * self._ui_scale)
        page.columnconfigure(0, weight=0, minsize=width)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)
        side = ttk.Frame(page, width=width)
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(2, weight=1)
        ttk.Label(side, text=title, style="Title.TLabel").grid(
            row=0, column=0, padx=14, pady=(12, 8), sticky="w")
        if clearance is not None:
            achieved, target, (winding, turn) = clearance
            below = achieved + 0.001 < target  # 1 µm polygon sampling allowance
            ink = "#833A1B" if below else "#255C53"
            bg = "#FFF1E7" if below else "#EAF4F0"
            box = tk.Frame(side, bg=bg, padx=8, pady=5)
            box.grid(row=1, column=0, padx=(12, 8), pady=(0, 7), sticky="ew")
            status = "Slot clearance below target" if below else "Slot-edge clearance"
            tk.Label(box, text=status, font=(self._ui_family, 10, "bold"),
                     fg=ink, bg=bg).pack(anchor="w")
            tk.Label(box, text=f"{achieved:.3f} mm  /  {target:.3f} mm target"
                               f"\nClosest winding: {winding}, turn {turn}",
                     justify="left", fg=ink, bg=bg).pack(anchor="w")
        tabs = ttk.Notebook(side)
        tabs.grid(row=2, column=0, padx=(12, 8), sticky="nsew")
        figfrm = ttk.Frame(page, padding=(9, 8, 8, 2))
        figfrm.grid(row=0, column=1, sticky="nsew")
        edge = ttk.Separator(page, orient="vertical")
        edge.grid(row=0, column=0, sticky="nse")
        return tabs, figfrm

    def _tab_content(self, notebook, text):
        tab = ttk.Frame(notebook)
        notebook.add(tab, text=text)
        body = ttk.Frame(self._scroll_panel(tab), padding=(6, 10))
        body.pack(fill="x")
        return body

    def _action_bar(self, page, left, right):
        ttk.Separator(page).grid(row=1, column=0, columnspan=2, sticky="ew")
        bar = ttk.Frame(page, padding=(14, 8))
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")
        for label, cmd in left:
            ttk.Button(bar, text=label, command=cmd).pack(side="left", padx=(0, 8))
        for index, (label, cmd) in enumerate(reversed(right)):
            style = "Accent.TButton" if index == 0 else "TButton"
            ttk.Button(bar, text=label, command=cmd, style=style).pack(side="right", padx=(8, 0))

    def _plot_widget(self, figure, frame):
        canvas = StudioFigureCanvas(figure, master=frame)
        toolbar = NavigationToolbar2Tk(canvas, frame, pack_toolbar=False)
        # Reserve the toolbar before the canvas, including at laptop heights.
        toolbar.pack(side="bottom", fill="x")
        toolbar.configure(background="#F0F5F4")
        for item in toolbar.winfo_children():
            if isinstance(item, (tk.Label, tk.Button, tk.Checkbutton)):
                item.configure(background="#F0F5F4")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        return canvas

    def _build_coil_page(self, page):
        tabs, figfrm = self._side_layout(page, "Coil geometry")
        core = self._tab_content(tabs, "Core")
        margins = self._tab_content(tabs, "Margins")
        result = self._tab_content(tabs, "Dimensions")
        self.core_var = tk.StringVar(value=next(iter(CORE_LIBRARY)))
        self.mat_var = tk.StringVar()
        ttk.Label(core, text="Core set", style="Section.TLabel").pack(anchor="w")
        cb = ttk.Combobox(core, textvariable=self.core_var, state="readonly",
                          values=list(CORE_LIBRARY))
        cb.pack(fill="x", pady=(4, 12))
        cb.bind("<<ComboboxSelected>>", self._on_core_change)
        ttk.Label(core, text="Material model").pack(anchor="w")
        self.mat_cb = ttk.Combobox(core, textvariable=self.mat_var, state="readonly")
        self.mat_cb.pack(fill="x", pady=(4, 12))
        self._on_core_change()
        sep = ttk.Frame(core)
        sep.pack(fill="x")
        for col, (title, name) in enumerate((("Center-post gap (mm)", "gap_entry"),
                                              ("Bondline (µm)", "adh_entry"))):
            sep.columnconfigure(col, weight=1, uniform="gap")
            ttk.Label(sep, text=title).grid(row=0, column=col, sticky="w")
            e = ttk.Entry(sep, width=8)
            e.insert(0, "0")
            e.grid(row=1, column=col, sticky="ew", padx=(0, 8), pady=(3, 0))
            setattr(self, name, e)
        ttk.Label(core, style="Note.TLabel", wraplength=293, justify="left",
                  text="The ground gap applies at the center post. The adhesive "
                       "adds separation at the post and both outer legs.").pack(
                           anchor="w", pady=(7, 12))
        ttk.Separator(core).pack(fill="x", pady=(0, 10))
        ttk.Label(core, text="Drawing layers", style="Section.TLabel").pack(anchor="w")
        self.show_core = tk.BooleanVar(value=True)
        self.show_pcb = tk.BooleanVar(value=True)
        self.annotate = tk.BooleanVar(value=True)
        for title, var in (("Core at maximum material condition", self.show_core),
                           ("PCB outline", self.show_pcb),
                           ("Dimension callouts", self.annotate)):
            ttk.Checkbutton(core, text=title, variable=var, command=self.on_draw).pack(
                anchor="w", pady=1)

        ttk.Separator(core).pack(fill="x", pady=(10, 9))
        ttk.Label(core, text="Inductance factor", style="Section.TLabel").pack(anchor="w")
        self.assembly_readout = ttk.Label(core, style="Muted.TLabel", justify="left",
                                          wraplength=300)
        self.assembly_readout.pack(anchor="w", pady=(4, 3))

        labels = {
            "pcb2core_bd": "Outer-leg slot height", "pcb2core_din": "Center hole",
            "pcb2core_dout": "Winding window", "pcb2core_a": "Overall cutout",
            "cu2pcb_in": "Inner board edge", "cu2pcb_out": "Outer board edge",
            "cu2cu": "Slit / copper spacing", "via_area_dia": "Landing diameter",
            "via_drill_mm": "Drill tool diameter", "via_plating_um": "Barrel plating (µm)",
            "vias_per_site": "Barrels per site", "cu2core_z": "Top / bottom core clearance",
            "r_fillet_outer": "Outer fillet radius", "r_round_inner": "Inner corner radius"}
        groups = {"pcb2core_bd": "Board cutout · diametral mm",
                  "cu2pcb_in": "Copper setbacks · radial mm",
                  "via_area_dia": "Vias", "cu2core_z": "Clearance and radii · mm"}
        margins.columnconfigure(0, weight=1)
        self.entries = {}
        row = 0
        for attr, default in ([(a, v) for a, _, v in MARGIN_FIELDS] +
                              [(a, None) for a, _ in OPTIONAL_FIELDS]):
            if attr in groups:
                ttk.Label(margins, text=groups[attr], style="Section.TLabel").grid(
                    row=row, column=0, columnspan=2, sticky="w", pady=(8, 5))
                row += 1
            title = labels[attr]
            if attr in ("via_area_dia", "via_drill_mm"):
                title += " (mm)"
            ttk.Label(margins, text=title).grid(row=row, column=0, sticky="w")
            e = ttk.Entry(margins, width=8)
            if default is not None:
                e.insert(0, str(default))
            e.grid(row=row, column=1, sticky="e", pady=2)
            self.entries[attr] = e
            row += 1
            ttk.Label(margins, text=MARGIN_HELP[attr], style="Note.TLabel",
                      wraplength=288, justify="left").grid(
                          row=row, column=0, columnspan=2, sticky="w", pady=(0, 4))
            row += 1
        result.columnconfigure(0, weight=1)
        self.dimension_labels = {}
        row = 0
        for title, fields in (
            ("Board cutout (mm)", (("Leg-slot height", "bd_pcb"),
                                   ("Center-hole diameter", "din_pcb"),
                                   ("Window diameter", "dout_pcb"),
                                   ("Overall width", "a_pcb"))),
            ("Winding (mm)", (("Inner radius", "r_in_win"), ("Outer radius", "r_out_win"),
                              ("Track width", "track"))),
            ("Tabs (mm)", (("Inner x  (±)", "half_slit"), ("Outer x  (±)", "x_tab"),
                           ("Top y", "y_tab_top"), ("Cap radius", "r_cap"))),
            ("Core window (mm)", (("Available stack height", "max_stack_mm"),))):
            ttk.Label(result, text=title, style="Section.TLabel").grid(
                row=row, column=0, columnspan=2, sticky="w", pady=(8, 4))
            row += 1
            for label, attr in fields:
                ttk.Label(result, text=label).grid(row=row, column=0, sticky="w", pady=2)
                value = ttk.Label(result, font="TkFixedFont")
                value.grid(row=row, column=1, sticky="e", padx=6)
                self.dimension_labels[attr] = value
                row += 1
        self.fig = Figure(figsize=(7, 7), dpi=100, tight_layout=True)
        self.ax = self.fig.add_subplot(111)
        self.canvas = self._plot_widget(self.fig, figfrm)
        self._action_bar(page, [("Load settings…", self.load_settings_file)],
                         [("Draw coil", self.on_draw), ("Continue →", self.on_continue)])

    def _read_margins(self) -> Margins:
        return _margins_from_fields({name: entry.get().strip()
                                     for name, entry in self.entries.items()})

    def _on_core_change(self, _event=None):
        """Populate the material dropdown with the MODELS available for
        the selected core set only (v6.8): models from the materials
        JSON whose base grade appears in the set's vendor materials
        object. Falls back to the legacy CORE_MATERIALS table when the
        JSON libraries are absent."""
        cname = self.core_var.get()
        if CORE_JSON_LIBRARY and MATERIAL_LIBRARY_JSON \
                and cname in CORE_JSON_LIBRARY:
            mats = material_models_for(CORE_JSON_LIBRARY[cname],
                                       MATERIAL_LIBRARY_JSON)
            if not mats:
                mats = ["- no material model for this set -"]
        else:
            mats = list(CORE_MATERIALS.get(cname, {"-": None}))
        self.mat_cb.configure(values=mats)
        if self.mat_var.get() not in mats:
            self.mat_var.set(mats[0])

    def _current_mat(self) -> dict:
        name, model = self.core_var.get(), self.mat_var.get()
        if name in CORE_JSON_LIBRARY and model in MATERIAL_LIBRARY_JSON:
            return mat_adapter(CORE_JSON_LIBRARY[name], MATERIAL_LIBRARY_JSON[model])
        if model in CORE_MATERIALS.get(name, {}):
            return CORE_MATERIALS[name][model]
        raise ValueError(f"No material model is available for {name} / {model}.")

    def _read_adh(self) -> float:
        return _number(self.adh_entry.get().strip() or 0,
                       "Adhesive bondline (µm)", 0, 200)

    def _read_gap(self) -> float:
        return _number(self.gap_entry.get().strip(), "Center-post gap (mm)", 0)

    def _compute(self):
        core = CORE_LIBRARY[self.core_var.get()]
        margins = self._read_margins()
        gap, adhesive = self._read_gap(), self._read_adh()
        derived = derive(core, margins)
        outline = build_outline(derived)
        self._current_mat()
        self.gap_mm, self.t_adh_um = gap, adhesive
        self.core_material = self.mat_var.get()
        return core, margins, derived, outline

    def on_draw(self):
        try:
            core, m, d, outline = self._compute()
        except (ValueError, ArithmeticError, AssertionError) as exc:
            messagebox.showerror("Invalid parameters", str(exc)); return
        self.coil_state = (core, m, d, outline)
        self.ax.clear()
        render_axes(self.ax, d, outline,
                    core=core if self.show_core.get() else None,
                    annotate=self.annotate.get(),
                    show_pcb=self.show_pcb.get())
        self.canvas.draw()
        for name, label in self.dimension_labels.items():
            value = d.r_out_win - d.r_in_win if name == "track" else getattr(d, name)
            label.configure(text=f"{value:.3f}")
        material = self._current_mat()
        modeled = resolve_A_L_nH(material, core, self.gap_mm, self.t_adh_um)
        detail = f"Assembly model    {modeled:,.0f} nH/turn²"
        catalog = material.get("A_L0_nH")
        if catalog and material.get("A_L0_source") != "estimated":
            detail += f"\nCatalog ungapped    {catalog:,.0f} nH/turn²"
        self.assembly_readout.configure(text=detail)

    def on_continue(self):
        try:
            self.coil_state = self._compute()
        except (ValueError, ArithmeticError, AssertionError) as exc:
            messagebox.showerror("Invalid parameters", str(exc)); return
        self._update_winding_header()
        self._update_total()
        self.page_wind.tkraise()

    # ==================================================================
    # SETTINGS SAVE / LOAD
    # ==================================================================
    def _settings_to_dict(self) -> dict:
        """Snapshot the current design in the v1 settings format."""
        parsed = self._read_margins()
        margins = {name: getattr(parsed, name) for name in self.entries}
        ws = []
        for prefix in ("P", "S"):
            for lbl, ent, par in self.turn_entries[prefix]:
                ws.append({"name": lbl.cget("text"),
                           "turns": int(ent.get()),
                           "parallel": int(par.get())})
        layers = layer_turns = None
        if getattr(self, "layer_rows", None):
            layers = [wcb.get() for wcb, _, _, _ in self.layer_rows]
            layer_turns = []
            for wcb, tsb, _, _ in self.layer_rows:
                v = tsb.get().strip()
                layer_turns.append(int(v) if v.isdecimal() else None)
        return {
            "app": "planar_magnetics_studio",
            "settings_version": SETTINGS_VERSION,
            "app_version": __version__,
            "coil": {
                "core": self.core_var.get(),
                "material": self.mat_var.get(),
                "gap_mm": self.gap_entry.get().strip() or "0",
                "adhesive_um": self.adh_entry.get().strip() or "0",
                "margins": margins,
                "show_core": bool(self.show_core.get()),
                "show_pcb": bool(self.show_pcb.get()),
                "annotate": bool(self.annotate.get()),
            },
            "winding": {
                "kind": self.kind_var.get(),
                "axis_mode": ("split"
                              if self.axis_mode_var.get().startswith("split")
                              else "fit"),
                "chirality": ("CCW"
                              if self.chirality_var.get().startswith("CCW")
                              else "CW"),
                "windings": ws,
            },
            "stack": {
                "cu_weight": self.cu_cb2.get(),
                "diel_value": self.diel_entry2.get().strip(),
                "diel_unit": self.diel_unit_cb.get(),
                "diel_material": self.dielmat_cb.get(),
                "pcb_placement": {
                    "mode": ("height"
                             if self.pcb_place_var.get().startswith(
                                 "Specify")
                             else ("bottom"
                                   if self.pcb_place_var.get(
                                   ).startswith("Bottom")
                                   else "centered")),
                    "height_mm": self.pcb_h_var.get().strip() or None},
                "default_f_khz": self.freq_var.get().strip() or "350",
                "default_temp_C": self.temp_var.get().strip() or "25",
                "er": self.er_entry.get().strip(),
                "tan_d": self.tand_entry.get().strip(),
                "layers": layers,
                "layer_turns": layer_turns,
            },
        }

    def _apply_settings(self, data: dict) -> None:
        """Populate every widget from a VALIDATED settings dict."""
        coil, wind, stk = data["coil"], data["winding"], data["stack"]
        # Screen 1
        self.core_var.set(coil["core"])
        self._on_core_change()
        self.mat_var.set(coil["material"])
        self.gap_entry.delete(0, "end")
        self.gap_entry.insert(0, str(coil.get("gap_mm", "0")))
        self.adh_entry.delete(0, "end")
        self.adh_entry.insert(0, str(coil.get("adhesive_um", "0")))
        for a, _, _ in MARGIN_FIELDS:
            self.entries[a].delete(0, "end")
            value = coil["margins"].get(a)
            if value is not None:
                self.entries[a].insert(0, str(value))
        for a, _ in OPTIONAL_FIELDS:
            self.entries[a].delete(0, "end")
            v = coil["margins"].get(a)
            if v not in (None, ""):
                self.entries[a].insert(0, str(v))
        self.show_core.set(coil.get("show_core", True))
        self.show_pcb.set(coil.get("show_pcb", True))
        self.annotate.set(coil.get("annotate", True))
        # Screen 2 - counts first, then rebuild, then per-winding values
        self.kind_var.set(wind["kind"])
        ws = wind["windings"]
        n_pri = sum(1 for w in ws if w["name"].startswith("P"))
        n_sec = len(ws) - n_pri
        self.sb_n_pri.set(n_pri)
        self.sb_n_sec.set(max(1, n_sec))
        self._on_kind_change()          # rebuilds the turns fields
        self.cb_axis.current(1 if wind.get("axis_mode") == "split" else 0)
        self.cb_chir.current(1 if wind.get("chirality") == "CCW" else 0)
        by_name = {w["name"]: w for w in ws}
        for prefix in ("P", "S"):
            for lbl, ent, par in self.turn_entries[prefix]:
                w = by_name.get(lbl.cget("text"))
                if w:
                    ent.set(str(w["turns"]))
                    par.set(str(w["parallel"]))
        # stack globals
        self.cu_cb2.set(stk["cu_weight"])
        self.diel_entry2.delete(0, "end")
        self.diel_entry2.insert(0, str(stk["diel_value"]))
        self.diel_unit_cb.set(stk["diel_unit"])
        self.dielmat_cb.set(stk["diel_material"])
        pp = stk.get("pcb_placement") or {"mode": "centered"}
        self.pcb_place_var.set(
            {"centered": "Centered",
             "bottom": "Bottom (min margin, away from gap)",
             "height": "Specify bottom clearance..."}[pp.get("mode",
                                                             "centered")])
        height = pp.get("height_mm")
        self.pcb_h_var.set("" if height is None else str(height))
        self.freq_var.set(str(stk.get("default_f_khz", "350")))
        self.temp_var.set(str(stk.get("default_temp_C", "25")))
        self.er_entry.delete(0, "end")
        self.er_entry.insert(0, str(stk.get("er", "3.4")))
        self.tand_entry.delete(0, "end")
        self.tand_entry.insert(0, str(stk.get("tan_d", "0.002")))
        self._update_total()
        # Screen 3 - applied when the page is (re)built from this plan
        self._pending_layers = stk.get("layers")
        self._pending_plan_sig = tuple(sorted((w["name"], w["turns"], w["parallel"])
                                             for w in ws))
        self._pending_layer_turns = stk.get("layer_turns")
        self._pending_utilized = (len(stk["layers"])
                                  if stk.get("layers") else None)
        self._built_plan_sig = None
        self.coil_state = self.winding_plan = self.stackup = None

    def save_settings_file(self):
        try:
            data = self._settings_to_dict()
            errors = validate_settings(data)
            if errors:
                raise ValueError("\n".join(errors))
        except (ValueError, KeyError) as exc:
            messagebox.showerror(
                "Save Settings",
                "Settings are not in a saveable state: %s" % exc)
            return
        path = filedialog.asksaveasfilename(
            title="Save design settings",
            defaultextension=".json",
            initialfile="planar_magnetics_design.json",
            filetypes=[("Design settings (JSON)", "*.json"),
                       ("All files", "*.*")])
        if not path:
            return
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", delete=False,
                    dir=os.path.dirname(os.path.abspath(path))) as f:
                temp_path = f.name
                json.dump(data, f, indent=2, allow_nan=False)
                f.write("\n")
            os.replace(temp_path, path)
            temp_path = None
        except (OSError, ValueError) as exc:
            messagebox.showerror("Save Settings", str(exc))
            return
        finally:
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
        messagebox.showinfo("Save Settings", "Design settings saved to\n%s"
                            % path)

    def load_settings_file(self):
        path = filedialog.askopenfilename(
            title="Load design settings",
            filetypes=[("Design settings (JSON)", "*.json"),
                       ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Load Settings",
                                 "Could not read settings file:\n%s" % exc)
            return
        errs = validate_settings(data)
        if errs:
            messagebox.showerror(
                "Load Settings",
                "Settings file rejected; nothing was changed:\n\n- "
                + "\n- ".join(errs))
            return
        self._apply_settings(data)
        self.on_draw()                  # recompute + redraw Screen 1
        self.page_coil.tkraise()
        note = ("\nLayer assignment will be restored when you reach the "
                "stackup screen." if self._pending_layers else "")
        messagebox.showinfo(
            "Load Settings",
            "Loaded %s\nAll screens repopulated - step through Continue "
            "to review.%s" % (path, note))

    # ==================================================================
    # SCREEN 2 - winding structure (per-winding turns)
    # ==================================================================
    def _build_winding_page(self, page):
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)
        host = ttk.Frame(page)
        host.grid(row=0, column=0, columnspan=2, sticky="nsew")
        form = ttk.Frame(self._scroll_panel(host), padding=(22, 14))
        form.pack(fill="x")
        self._wind_frm = form
        ttk.Label(form, text="Winding structure", style="Title.TLabel").pack(anchor="w")
        self.wind_header = ttk.Label(form, style="Muted.TLabel", wraplength=720)
        self.wind_header.pack(anchor="w", pady=(3, 12))
        cards = ttk.Frame(form)
        cards.pack(fill="x")
        for col in (0, 1):
            cards.columnconfigure(col, weight=1, uniform="card")
        left = ttk.LabelFrame(cards, text="Windings", padding=(12, 8))
        right = ttk.LabelFrame(cards, text="Layer construction", padding=(12, 8))
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        stacked = None
        def responsive(event):
            nonlocal stacked
            narrow = event.width < 504 * self.winfo_fpixels("1p")
            if stacked == narrow:
                return
            stacked = narrow
            if narrow:
                left.grid_configure(row=0, column=0, columnspan=2, padx=0)
                right.grid_configure(row=1, column=0, columnspan=2, padx=0, pady=(8, 0))
            else:
                left.grid_configure(row=0, column=0, columnspan=1, padx=(0, 6))
                right.grid_configure(row=0, column=1, columnspan=1, padx=(6, 0), pady=0)
        host.bind("<Configure>", responsive)
        self.kind_var = tk.StringVar(value="Transformer")
        ttk.Label(left, text="Magnetic type").grid(row=0, column=0, sticky="w", pady=4)
        kind = ttk.Combobox(left, textvariable=self.kind_var, state="readonly",
                            values=["Transformer", "Inductor"], width=15)
        kind.grid(row=0, column=1, sticky="w")
        kind.bind("<<ComboboxSelected>>", self._on_kind_change)
        ttk.Label(left, text="Primary windings").grid(row=1, column=0, sticky="w")
        self.lbl_n_sec = ttk.Label(left, text="Secondary windings")
        self.lbl_n_sec.grid(row=2, column=0, sticky="w")
        self.sb_n_pri = ttk.Spinbox(left, from_=1, to=MAX_PRIMARIES, width=5,
                                    command=self._rebuild_turn_fields)
        self.sb_n_sec = ttk.Spinbox(left, from_=1, to=MAX_SECONDARIES, width=5,
                                    command=self._rebuild_turn_fields)
        for row, widget in ((1, self.sb_n_pri), (2, self.sb_n_sec)):
            widget.set(1)
            widget.grid(row=row, column=1, sticky="w", pady=3)
            widget.bind("<KeyRelease>", lambda e: self._rebuild_turn_fields())
        ttk.Separator(left).grid(row=3, column=0, columnspan=2, sticky="ew", pady=9)
        self.turns_frame = ttk.Frame(left)
        self.turns_frame.grid(row=4, column=0, columnspan=2, sticky="w")
        self.turn_entries = {"P": [], "S": []}

        self.cu_cb2 = ttk.Combobox(right, values=list(CU_WEIGHTS_UM),
                                   state="readonly", width=8)
        self.cu_cb2.set(DEFAULT_CU)
        self.cu_cb2.bind("<<ComboboxSelected>>", lambda e: self._update_total())
        diel = ttk.Frame(right)
        self.diel_entry2 = ttk.Entry(diel, width=7)
        self.diel_entry2.insert(0, DEFAULT_DIEL)
        self.diel_entry2.pack(side="left")
        self.diel_unit_cb = ttk.Combobox(diel, values=["mil", "mm"], width=4, state="readonly")
        self.diel_unit_cb.set(DEFAULT_DIEL_UNIT)
        self.diel_unit_cb.pack(side="left", padx=4)
        self.diel_entry2.bind("<KeyRelease>", lambda e: self._update_total())
        self.diel_unit_cb.bind("<<ComboboxSelected>>", lambda e: self._update_total())
        self.dielmat_cb = ttk.Combobox(right, values=list(DIELECTRICS),
                                       state="readonly", width=17)
        self.dielmat_cb.set("Polyimide")
        self.dielmat_cb.bind("<<ComboboxSelected>>", self._on_dielmat)
        self.er_entry = ttk.Entry(right, width=8)
        self.er_entry.insert(0, "3.4")
        self.tand_entry = ttk.Entry(right, width=8)
        self.tand_entry.insert(0, "0.002")
        fields = [("Copper weight", self.cu_cb2), ("Dielectric thickness", diel),
                  ("Dielectric material", self.dielmat_cb),
                  ("Relative permittivity (εr)", self.er_entry),
                  ("Loss tangent (tan δ)", self.tand_entry)]
        for row, (name, field) in enumerate(fields):
            ttk.Label(right, text=name).grid(row=row, column=0, sticky="w", padx=(0, 12))
            field.grid(row=row, column=1, sticky="w", pady=3)
        ttk.Separator(right).grid(row=5, column=0, columnspan=2, sticky="ew", pady=9)
        self.chirality_var = tk.StringVar()
        self.axis_mode_var = tk.StringVar()
        ttk.Label(right, text="Winding sense").grid(row=6, column=0, columnspan=2, sticky="w")
        self.cb_chir = ttk.Combobox(right, textvariable=self.chirality_var,
                                    state="readonly", width=28,
                                    values=["CW - clockwise (platform std)",
                                            "CCW - y-mirror twin (pairs)"])
        self.cb_chir.current(0)
        self.cb_chir.grid(row=7, column=0, columnspan=2, sticky="w", pady=(3, 6))
        self.lbl_axis = ttk.Label(right, text="Region axes for paired windings")
        self.lbl_axis.grid(row=8, column=0, columnspan=2, sticky="w")
        self.cb_axis = ttk.Combobox(right, textvariable=self.axis_mode_var,
                                    state="readonly", width=28,
                                    values=["fit - push clear of leg slots",
                                            "split - literal 45/135 bisectors"])
        self.cb_axis.current(0)
        self.cb_axis.grid(row=9, column=0, columnspan=2, sticky="w", pady=(3, 4))
        self.total_label = ttk.Label(form, style="Section.TLabel", wraplength=720)
        self.total_label.pack(fill="x", pady=(12, 0))
        self._action_bar(page, [("← Back", self.page_coil.tkraise)],
                         [("Continue →", self.on_continue2)])
        self._rebuild_turn_fields()

    def _on_dielmat(self, _event=None):
        preset = DIELECTRICS.get(self.dielmat_cb.get())
        if preset is None:
            return                       # Custom: keep user values editable
        er, td = preset
        self.er_entry.delete(0, "end"); self.er_entry.insert(0, str(er))
        self.tand_entry.delete(0, "end"); self.tand_entry.insert(0, str(td))

    def _update_winding_header(self):
        _, _, d, _ = self.coil_state
        self.wind_header.configure(
            text=f"Core: {self.core_var.get()}   |   coil r_in={d.r_in_win:.3f}"
                 f"  r_out={d.r_out_win:.3f}  track="
                 f"{d.r_out_win - d.r_in_win:.3f} mm")

    @staticmethod
    def _count_from(spinbox) -> int:
        try:
            count = int(spinbox.get())
            if 1 <= count <= MAX_WINDINGS:
                return count
        except ValueError:
            pass
        raise ValueError(f"Winding count must be an integer from 1 to {MAX_WINDINGS}")

    def _rebuild_turn_fields(self):
        """(Re)generate one turns entry per winding, preserving values."""
        sec_on = self.kind_var.get() == "Transformer"
        try:
            specs = [("P", self._count_from(self.sb_n_pri)),
                     ("S", self._count_from(self.sb_n_sec) if sec_on else 0)]
        except ValueError:
            self._update_total()
            return
        old = {lbl.cget("text"): (ent.get(), par.get())
               for grp in self.turn_entries.values()
               for lbl, ent, par in grp}
        for child in self.turns_frame.winfo_children():
            child.destroy()
        self.turn_entries = {"P": [], "S": []}
        r = 0
        ttk.Label(self.turns_frame, text="").grid(row=r, column=0)
        ttk.Label(self.turns_frame, text="turns").grid(row=r, column=1)
        ttk.Label(self.turns_frame, text="|| layers/turn"
                  ).grid(row=r, column=2, padx=(10, 0))
        r += 1
        for prefix, count in specs:
            for i in range(1, count + 1):
                name = f"{prefix}{i}"
                lbl = ttk.Label(self.turns_frame, text=name, width=5)
                lbl.grid(row=r, column=0, sticky="w", pady=2)
                ent = ttk.Spinbox(self.turns_frame, from_=1, to=99, width=6,
                                  command=self._update_total)
                par = ttk.Spinbox(self.turns_frame, from_=1, to=6, width=6,
                                  command=self._update_total)
                o_t, o_p = old.get(name, ("1", "1"))
                ent.set(o_t); par.set(o_p)
                ent.grid(row=r, column=1, sticky="w", pady=2)
                par.grid(row=r, column=2, sticky="w", pady=2, padx=(10, 0))
                ent.bind("<KeyRelease>", lambda e: self._update_total())
                par.bind("<KeyRelease>", lambda e: self._update_total())
                self.turn_entries[prefix].append((lbl, ent, par))
                r += 1
        self._update_total()

    def _read_stack_globals(self):
        return _stack_globals(
            self.cu_cb2.get(), self.diel_entry2.get().strip(),
            self.diel_unit_cb.get(), self.dielmat_cb.get(),
            self.er_entry.get(), self.tand_entry.get())

    def _update_total(self):
        try:
            total = self._read_plan().total_layers
        except ValueError:
            total = None
        mx = h = None
        if self.coil_state is not None:
            _, _, d, _ = self.coil_state
            try:
                cu, diel, _, _ = self._read_stack_globals()
                mx = max_layers_fit(d, cu, diel)
                if total is not None:
                    h = stack_height_mm(total, cu, diel)
            except (OverflowError, ValueError):
                pass
        if total is None or mx is None or h is None:
            self.total_label.configure(
                text="Total copper layers = ?", foreground="black")
            return
        _, _, d, _ = self.coil_state
        ok = total <= mx
        self.total_label.configure(
            text=f"Total copper layers = {total}   |   max that fit = {mx}"
                 f"   (stack {h:.3f} / budget {d.max_stack_mm:.3f} mm)",
            foreground="#207520" if ok else "#c00000")

    def _on_kind_change(self, _event=None):
        sec_on = self.kind_var.get() == "Transformer"
        self.sb_n_sec.configure(state="normal" if sec_on else "disabled")
        self.lbl_n_sec.configure(foreground="black" if sec_on else "#999")
        self._rebuild_turn_fields()

    def _read_plan(self) -> WindingPlan:
        kind = self.kind_var.get().lower()
        for prefix, spin in (("P", self.sb_n_pri), ("S", self.sb_n_sec)):
            if prefix == "S" and kind == "inductor":
                continue
            if self._count_from(spin) != len(self.turn_entries[prefix]):
                raise ValueError("Enter the number of windings before entering turns.")
        windings = []
        for prefix, role in (("P", "primary"), ("S", "secondary")):
            for lbl, ent, par in self.turn_entries[prefix]:
                txt, ptxt = ent.get().strip(), par.get().strip()
                try:
                    turns = int(txt)
                    parallel = int(ptxt)
                except ValueError:
                    raise ValueError(
                        f"turns/parallel for {lbl.cget('text')} must be "
                        f"integers >= 1 (got '{txt}' / '{ptxt}')")
                windings.append(Winding(lbl.cget("text"), role, turns,
                                        parallel=parallel))
        mode = ("split" if self.axis_mode_var.get().startswith("split")
                else "fit")
        chi = ("CCW" if self.chirality_var.get().startswith("CCW")
               else "CW")
        plan = WindingPlan(kind, windings, axis_mode=mode, chirality=chi)
        plan.validate()
        return plan

    def on_continue2(self):
        try:
            plan = self._read_plan()
            cu, diel, _, _ = self._read_stack_globals()
            _, _, d, _ = self.coil_state
            n = plan.total_layers
            mx = max_layers_fit(d, cu, diel)
            if n > mx:
                raise ValueError(
                    f"{n} layers need "
                    f"{stack_height_mm(n, cu, diel):.3f} mm, but only "
                    f"{d.max_stack_mm:.3f} mm fits between the core halves "
                    f"after face clearances and PCB thickness tolerance "
                    f"(maximum {mx} layers).\nReduce turns, copper weight, or dielectric "
                    f"thickness.")
        except (ValueError, OverflowError) as exc:
            messagebox.showerror("Invalid winding structure", str(exc))
            return
        self.winding_plan = plan
        # Rebuild Screen 3 only if the winding plan actually changed, so
        # layer assignments persist when the user navigates Back and forth.
        sig = tuple(sorted((w.name, w.turns, w.parallel) for w in plan.windings))
        if self._pending_layers is not None and sig != self._pending_plan_sig:
            self._pending_layers = self._pending_layer_turns = self._pending_utilized = None
        if sig != self._built_plan_sig:
            self._build_stack_page()
            self._built_plan_sig = sig
        else:
            self.util_layers_spin.configure(to=mx)
            self.util_layers_hint.configure(
                text=f"{n} winding layers required. The core window fits {mx} layers.")
            self._on_stack_change()
        self.page_stack.tkraise()

    # ==================================================================
    # SCREEN 3 - layer stackup (rebuilt on entry from the current plan)
    # ==================================================================
    def _build_stack_page(self):
        page = self.page_stack
        for child in page.winfo_children():
            child.destroy()
        plan = self.winding_plan
        colors = winding_colors(plan)
        n = plan.total_layers
        tabs, figfrm = self._side_layout(page, "Layer stackup", width=394)
        left = self._tab_content(tabs, "Layers")
        settings = self._tab_content(tabs, "Placement & analysis")
        _, _, derived, _ = self.coil_state
        cu, diel, _, _ = self._read_stack_globals()
        mx_fit = max_layers_fit(derived, cu, diel)
        utl = ttk.Frame(left)
        utl.pack(fill="x")
        ttk.Label(utl, text="Utilized layers", style="Section.TLabel").pack(side="left")
        self.util_layers_var = tk.StringVar(value=str(self._pending_utilized or n))
        self._pending_utilized = None
        self.util_layers_spin = ttk.Spinbox(utl, from_=n, to=max(mx_fit, n), width=5,
                                            textvariable=self.util_layers_var,
                                            command=self._on_utilized_change)
        self.util_layers_spin.pack(side="left", padx=10)
        self.util_layers_spin.bind("<Return>", self._on_utilized_change)
        self.util_layers_spin.bind("<FocusOut>", self._on_utilized_change)
        self.util_layers_hint = ttk.Label(left, style="Note.TLabel", wraplength=320,
             text=f"{n} winding layers required. The core window fits {mx_fit} layers.")
        self.util_layers_hint.pack(anchor="w", pady=(4, 8))
        self.count_labels = {}
        leg = ttk.Frame(left)
        leg.pack(anchor="w", fill="x", pady=(0, 9))
        for i, winding in enumerate(plan.windings):
            row = ttk.Frame(leg)
            row.pack(fill="x", pady=2)
            tk.Frame(row, width=5, height=20, bg=colors[winding.name]).pack(side="left", padx=(0, 7))
            ttk.Label(row, text=f"{winding.name}  {winding.role.title()}", width=13).pack(
                side="left")
            cl = ttk.Label(row, style="Note.TLabel", wraplength=195)
            cl.pack(side="left")
            self.count_labels[winding.name] = cl
        ttk.Separator(left).pack(fill="x", pady=(0, 8))
        ttk.Label(left, text="Assignment · top to bottom", style="Section.TLabel").pack(anchor="w")
        ttk.Label(left, style="Note.TLabel", wraplength=324,
                  text="Choose a winding and turn on each layer. Layers sharing "
                       "a winding and turn form parallel branches. Use “–” for a blank layer.").pack(
                           anchor="w", pady=(3, 8))
        head = ttk.Frame(left)
        head.pack(anchor="w")
        for name, width in (("Layer", 5), ("Winding", 8), ("Turn", 6), ("Group", 12)):
            ttk.Label(head, text=name, width=width, style="Note.TLabel").pack(side="left")
        table = ttk.Frame(left)
        table.pack(anchor="w")

        ttk.Label(settings, text="PCB placement", style="Section.TLabel").pack(anchor="w")
        self.pcb_place_cb = ttk.Combobox(settings, textvariable=self.pcb_place_var,
            state="readonly", values=["Centered", "Bottom (min margin, away from gap)",
                                      "Specify bottom clearance..."])
        self.pcb_place_cb.pack(fill="x", pady=(4, 8))
        line = ttk.Frame(settings)
        line.pack(fill="x")
        ttk.Label(line, text="Bottom clearance (mm)").pack(side="left")
        self.pcb_h_entry = ttk.Entry(line, textvariable=self.pcb_h_var, width=8)
        self.pcb_h_entry.pack(side="right")
        ttk.Label(settings, style="Note.TLabel", wraplength=315,
                  text="Clearance is measured from the window floor to the bottom "
                       "copper. Both faces must meet cu2core_z at MMC. FEA geometry "
                       "uses nominal dimensions.").pack(anchor="w", pady=(6, 12))
        def placement_state(_event=None):
            specify = self.pcb_place_var.get().startswith("Specify")
            self.pcb_h_entry.configure(state="normal" if specify else "disabled")
        self.pcb_place_cb.bind("<<ComboboxSelected>>", placement_state)
        placement_state()
        ttk.Separator(settings).pack(fill="x", pady=(0, 10))
        ttk.Label(settings, text="Analysis defaults", style="Section.TLabel").pack(anchor="w")
        for name, var in (("Frequency (kHz)", self.freq_var),
                          ("Solution temperature (°C)", self.temp_var)):
            line = ttk.Frame(settings)
            line.pack(fill="x", pady=4)
            ttk.Label(line, text=name).pack(side="left")
            ttk.Entry(line, textvariable=var, width=8).pack(side="right")
        self.stack_globals_label = ttk.Label(settings, wraplength=315, style="Note.TLabel")
        self.stack_globals_label.pack(anchor="w", pady=(10, 0))

        names = [w.name for w in plan.windings]
        row_choices = names + [BLANK_LAYER]
        # default assignment: sequential; each winding occupies
        # turns * parallel layers (the v5 fix - w.turns alone crashed
        # with an IndexError the moment any parallel count exceeded 1)
        default_seq = [w.name for w in plan.windings
                       for _ in range(w.turns * w.parallel)]
        default_trn = None
        # a validated settings load supplies the whole assignment
        # (v7.0: may include blanks and an explicit turn list)
        if self._pending_layers is not None:
            if (len(self._pending_layers) >= len(default_seq)
                    and set(self._pending_layers)
                    <= set(names) | {BLANK_LAYER}):
                default_seq = list(self._pending_layers)
                pt = getattr(self, "_pending_layer_turns", None)
                default_trn = (list(pt)
                               if pt and len(pt) == len(default_seq)
                               else None)
            self._pending_layers = None
            self._pending_layer_turns = None
        if default_trn is None:
            default_trn = Stackup(default_seq).turns_map(plan)
        n_rows = max(len(default_seq),
                     int(self.util_layers_var.get() or n))
        self.util_layers_var.set(str(n_rows))
        default_seq += [BLANK_LAYER] * (n_rows - len(default_seq))
        default_trn += [None] * (n_rows - len(default_trn))

        self._layer_table = table
        self._row_choices = row_choices
        self.layer_rows = []     # (winding_cb, turn_sb, swatch, group_lbl)
        for i in range(n_rows):
            self._add_layer_row(i, default_seq[i], default_trn[i])

        self._action_bar(page, [("← Back", self.page_wind.tkraise)],
                         [("Continue →", self.on_continue3)])
        self.stack_fig = Figure(figsize=(4.5, 6.5), dpi=100, tight_layout=True)
        self.stack_ax = self.stack_fig.add_subplot(111)
        self.stack_canvas = StudioFigureCanvas(self.stack_fig, master=figfrm)
        self.stack_canvas.get_tk_widget().pack(fill="both", expand=True)

        self._on_stack_change()

    def _add_layer_row(self, i, winding, turn):
        """One layer-table row: L#, winding combobox, TURN spinbox,
        color swatch, live grouping label (v7.0)."""
        table = self._layer_table
        plan = self.winding_plan
        turns_of = {w.name: w.turns for w in plan.windings}
        ttk.Label(table, text=f"L{i + 1}", width=4
                  ).grid(row=i, column=0, sticky="w", pady=2)
        wcb = ttk.Combobox(table, values=self._row_choices,
                           state="readonly", width=5)
        wcb.set(winding)
        wcb.grid(row=i, column=1, pady=2)
        tsb = ttk.Spinbox(table, from_=1, to=99, width=3,
                          command=self._on_stack_change)
        blank = winding == BLANK_LAYER
        if not blank:
            tsb.configure(to=turns_of[winding])
            tsb.set(turn if turn else 1)
        else:
            tsb.set("")
            tsb.configure(state="disabled")
        tsb.grid(row=i, column=2, pady=2, padx=(4, 0))
        tsb.bind("<Return>", self._on_stack_change)
        tsb.bind("<FocusOut>", self._on_stack_change)
        sw = tk.Label(table, text="    ",
                      bg="#d9d9d9" if blank
                      else winding_colors(plan)[winding])
        sw.grid(row=i, column=3, padx=4)
        gl = ttk.Label(table, text="", width=14)
        gl.grid(row=i, column=4, sticky="w", padx=(6, 0))

        def _on_winding(_e=None, _wcb=wcb, _tsb=tsb):
            nm = _wcb.get()
            if nm == BLANK_LAYER:
                _tsb.set("")
                _tsb.configure(state="disabled")
            else:
                _tsb.configure(state="normal", to=turns_of[nm])
                cur = _tsb.get()
                if not (cur.isdigit() and 1 <= int(cur) <= turns_of[nm]):
                    _tsb.set(1)
            self._on_stack_change()
        wcb.bind("<<ComboboxSelected>>", _on_winding)
        self.layer_rows.append((wcb, tsb, sw, gl))

    def _on_utilized_change(self, _e=None):
        """Grow/shrink the layer table to the utilized count. Shrinking
        only removes trailing BLANK rows - winding rows are kept and the
        count snaps back up if they are in the way."""
        try:
            want = int(self.util_layers_var.get())
        except (TypeError, ValueError):
            self.util_layers_var.set(str(len(self.layer_rows)))
            return
        n_min = self.winding_plan.total_layers
        cu, diel, _, _ = self._read_stack_globals()
        maximum = max_layers_fit(self.coil_state[2], cu, diel)
        want = min(max(want, n_min), maximum)
        while len(self.layer_rows) > want:
            wcb, tsb, sw, gl = self.layer_rows[-1]
            if wcb.get() != BLANK_LAYER:
                break                     # never drop a winding row
            for wdg in (wcb, tsb, sw, gl):
                wdg.destroy()
            i = len(self.layer_rows) - 1
            for wdg in self._layer_table.grid_slaves(row=i, column=0):
                wdg.destroy()
            self.layer_rows.pop()
        while len(self.layer_rows) < want:
            self._add_layer_row(len(self.layer_rows), BLANK_LAYER, None)
        self.util_layers_var.set(str(len(self.layer_rows)))
        self._on_stack_change()

    def _read_stackup(self) -> Stackup:
        lw = [wcb.get() for wcb, _, _, _ in self.layer_rows]
        lt = []
        for wcb, tsb, _, _ in self.layer_rows:
            if wcb.get() == BLANK_LAYER:
                lt.append(None)
            else:
                v = tsb.get()
                lt.append(int(v) if v.strip().isdecimal() else 0)
        cu, diel, er, td = self._read_stack_globals()
        return Stackup(lw, cu, diel, er=er, tan_d=td,
                       diel_name=self.dielmat_cb.get(), layer_turns=lt)

    def _on_stack_change(self, _event=None):
        plan = self.winding_plan
        try:
            cu, diel, er, td = self._read_stack_globals()
            self.stack_globals_label.configure(
                text=f"Copper: {cu}   |   dielectric: "
                     f"{self.dielmat_cb.get()}, {diel:g} mm, er={er:g}, "
                     f"tan_d={td:g}   (set on previous screen)")
        except ValueError:
            pass
        colors = winding_colors(plan)
        par = {w.name: w.parallel for w in plan.windings}
        turns_of = {w.name: w.turns for w in plan.windings}
        counts = {w.name: 0 for w in plan.windings}
        # v7.0 live grouping from the EXPLICIT turn spinboxes: parallel
        # branch index = occurrence among layers sharing (winding, turn),
        # so the user SEES which layers are paralleled together in any
        # order (e.g. a 2Tx2p palindrome 1,2,2,1)
        seen_wt = {}
        for wcb, tsb, sw, gl in self.layer_rows:
            nm = wcb.get()
            if nm == BLANK_LAYER:
                sw.configure(bg="#d9d9d9")
                gl.configure(text="(blank)", foreground="#888888")
                continue
            counts[nm] += 1
            sw.configure(bg=colors[nm])
            v = tsb.get().strip()
            if not (v.isdecimal() and 1 <= int(v) <= turns_of[nm]):
                gl.configure(text="turn ?", foreground="#c00000")
                continue
            t = int(v)
            b = seen_wt.get((nm, t), 0) + 1
            seen_wt[(nm, t)] = b
            p = par[nm]
            over = b > p
            gl.configure(
                text=(f"turn {t}, par {b}/{p}" if p > 1 else f"turn {t}"),
                foreground="#c00000" if over else "")
        for w in plan.windings:
            need = w.turns * w.parallel
            full = all(seen_wt.get((w.name, t), 0) == w.parallel
                       for t in range(1, w.turns + 1))
            ok = counts[w.name] == need and full
            self.count_labels[w.name].configure(
                text=f"assigned {counts[w.name]}/{need}"
                     + (f"  ({w.turns}T x {w.parallel}p)"
                        if w.parallel > 1 else "")
                     + ("" if full else "  turns incomplete"),
                foreground="#207520" if ok else "#c00000")
        # redraw preview (tolerate momentarily-invalid dielectric text)
        try:
            stk = self._read_stackup()
        except ValueError:
            return
        self.stack_ax.clear()
        try:
            render_stack_axes(self.stack_ax, plan, stk)
        except (ValueError, ArithmeticError) as exc:
            self.stack_ax.clear()
            self.stack_ax.text(0.5, 0.5, f"Preview unavailable\n{exc}",
                               transform=self.stack_ax.transAxes, ha="center",
                               va="center", wrap=True)
            self.stack_ax.set_axis_off()
        self.stack_canvas.draw()

    def _resolve_pcb_placement(self, stk):
        core, margins, derived, _ = self.coil_state
        selection = self.pcb_place_var.get()
        mode = ("bottom" if selection.startswith("Bottom") else
                "height" if selection.startswith("Specify") else "centered")
        return _pcb_placement(mode, self.pcb_h_var.get().strip(),
                              len(stk.layer_windings), stk.cu_weight,
                              stk.dielectric_mm, core, margins, derived)

    def on_continue3(self):
        try:
            stk = self._read_stackup()
            stk.validate(self.winding_plan)
            clearance = self._resolve_pcb_placement(stk)
            freq = _number(self.freq_var.get(), "Default frequency (kHz)", 1, 100000)
            temp = _number(self.temp_var.get(), "Solution temperature (°C)", -75, 250)
            # dry-run the 3D assembly so span/region errors surface here
            _, _, d, _ = self.coil_state
            assemble_stack3d(d, self.winding_plan, stk)
        except ValueError as exc:
            messagebox.showerror("Invalid stackup", str(exc)); return
        self.pcb_c_bot_mm = clearance
        self.default_f_khz, self.default_temp_C = freq, temp
        self.stackup = stk
        self._build_stack3d_page()
        self.page_stack3d.tkraise()

    # ==================================================================
    # SCREEN 4 - populated 3D stack (rebuilt on entry)
    # ==================================================================
    def _build_stack3d_page(self):
        page = self.page_stack3d
        for child in page.winfo_children():
            child.destroy()
        _, _, d, _ = self.coil_state
        plan, stk = self.winding_plan, self.stackup
        _, _, meta = assemble_stack3d(d, plan, stk)
        clearance = (meta["pcb_edge_clearance_mm"], meta["pcb_edge_target_mm"],
                     meta["pcb_edge_at"])
        tabs, figfrm = self._side_layout(page, "Design review", width=303,
                                         clearance=clearance)
        analysis = self._tab_content(tabs, "Analysis")
        exports = self._tab_content(tabs, "Export")
        ttk.Label(analysis, text=self.core_var.get(), style="Section.TLabel",
                  wraplength=248).pack(anchor="w")
        winding_list = "  ·  ".join(f"{w.name}  {w.turns}T" +
                              (f" × {w.parallel}p" if w.parallel > 1 else "")
                              for w in plan.windings)
        ttk.Label(analysis, text=winding_list, style="Muted.TLabel",
                  wraplength=248).pack(anchor="w", pady=(2, 8))
        for txt, cmd in (("Layer-by-layer via check", self.show_via_check),
                         ("DC resistance", self.show_dcr),
                         ("AC resistance", self.show_acr), ("Capacitances", self.show_caps),
                         ("Coupling / inductance matrix", self.show_coupling),
                         ("Operating point", self.show_op)):
            ttk.Button(analysis, text=txt, command=cmd).pack(fill="x", pady=2)
        ttk.Separator(analysis).pack(fill="x", pady=10)
        ttk.Label(analysis, text="Via geometry", style="Section.TLabel").pack(anchor="w")
        angles = ", ".join(f"{n}  {a:.1f}°" for n, a in meta["axes_deg"].items())
        lo, hi = meta["slot_free_arc_deg"]
        note = meta["axis_info"].get("secondary", {}).get("reason")
        details = f"Axes   {angles}\nChain pitch   {2 * via_pitch_deg(d):.2f}°\nBoard arc   {lo:.1f}° to {hi:.1f}°"
        if note:
            details += f"\nAxis fit   {note}"
        ttk.Label(analysis, text=details, style="Note.TLabel", justify="left",
                  wraplength=244).pack(anchor="w", pady=(4, 0))
        for label, actions in (("PCB artwork", (("KiCad board", self.export_kicad_file),
                                       ("KiCad test board", self.export_kicad_test_file),
                                       ("DXF drawing", self.export_dxf_file))),
                               ("Ansys scripts", (("Maxwell", self.export_maxwell_file),
                                        ("Q3D Extractor", self.export_q3d_file),
                                        ("Maxwell Eddy Current", self.export_eddy_file)))):
            ttk.Label(exports, text=label, style="Section.TLabel").pack(anchor="w", pady=(4, 6))
            for txt, cmd in actions:
                ttk.Button(exports, text=txt, command=cmd).pack(fill="x", pady=2)
        self.fig3d = Figure(figsize=(8, 7), dpi=100, tight_layout={"pad": 1.9})
        self.ax3d = self.fig3d.add_subplot(111, projection="3d")
        self.canvas3d = self._plot_widget(self.fig3d, figfrm)
        render_stack3d_axes(self.ax3d, d, plan, stk, z_exag=15)
        self.canvas3d.draw()
        self._action_bar(page, [("← Back", self.page_stack.tkraise)],
                         [("Save settings…", self.save_settings_file)])

    def _param_dialog(self, title: str, fields: list, note: str = None):
        return ask_export(self, title, fields, note)

    def export_eddy_file(self):
        drives = (["current"] if len(self.winding_plan.of_role("primary")) > 1
                  else ["voltage", "current"])
        prm = self._param_dialog(
            "Maxwell Eddy Current export - parameters",
            [("f", "Solve frequency (kHz)", "%g" % self.default_f_khz,
              None),
             ("temp", "Solution temperature (C)",
              "%g" % self.default_temp_C, None),
             ("drive", "Excitation", drives[0], drives),
             ("V_in", "Primary voltage (V pk, voltage drive)", "20.0",
              None),
             ("I_load", "Secondary load current (A pk)", "5.0", None),
             ("I_pri", "Current per primary (A pk, current drive)", "1.0",
              None),
             ("s0", "Sweep start (kHz)", "50", None),
             ("s1", "Sweep stop (kHz)", "950", None),
             ("ds", "Sweep step (kHz)", "100", None)],
            note="Voltage drive: primary at fixed V with a resistive "
                 "load - both currents solved, magnetizing mismatch "
                 "appears by itself (operating-point loss). Current "
                 "drive: specified current per primary with equal secondary currents for "
                 "per-winding R_ac extraction. gap %.3f mm, adhesive "
                 "%g um and PCB placement come from the earlier "
                 "screens." % (self.gap_mm, self.t_adh_um))
        if not prm:
            return
        try:
            f_khz = float(prm["f"])
            tC = float(prm["temp"])
            if not -75 <= tC <= 250:
                raise ValueError("solution temperature out of range")
            V_in = float(prm["V_in"])
            I_load = float(prm["I_load"])
            I_pri = float(prm["I_pri"])
            s0, s1, ds = (float(prm["s0"]), float(prm["s1"]),
                          float(prm["ds"]))
            if s1 < s0:
                raise ValueError("Sweep stop must equal or exceed the start frequency")
        except ValueError as exc:
            messagebox.showerror("Eddy export", str(exc)); return
        path = filedialog.asksaveasfilename(
            title="Export Maxwell Eddy Current script",
            defaultextension=".py",
            filetypes=[("AEDT script", "*.py")], parent=self)
        if not path:
            return
        core, _, d, _ = self.coil_state
        try:
            export_maxwell_eddy_script(
                path, d, self.winding_plan, self.stackup, core=core,
                gap_mm=self.gap_mm,
                mat=self._current_mat(), t_adh_um=self.t_adh_um,
                material_grade=self.core_material, f_hz=f_khz * 1e3,
                drive=prm["drive"], I_primary_A=I_pri,
                V_in_V=V_in, I_load_A=I_load,
                sweep_start_hz=s0 * 1e3, sweep_stop_hz=s1 * 1e3,
                sweep_step_hz=ds * 1e3, temp_C=tC,
                pcb_bottom_clearance_mm=self.pcb_c_bot_mm)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Eddy export failed", str(exc)); return
        messagebox.showinfo(
            "Maxwell Eddy script exported",
            "Wrote %s\n\nRun the script in AEDT using Tools → Run Script, then Analyze. "
            "The design uses %s drive. Per-winding copper loss and the R/L matrix "
            "are available after the solve." % (path, prm["drive"]), parent=self)

    def export_q3d_file(self):
        prm = self._param_dialog(
            "Q3D export - parameters",
            [("f", "Adaptive frequency (kHz)",
              "%g" % self.default_f_khz, None),
             ("temp", "Solution temperature (C)",
              "%g" % self.default_temp_C, None),
             ("margin", "PCB margin beyond cutout (mm)", "1.5", None),
             ("dec", "Outline sampling step (1–8)", "4", None),
             ("inc", "Include core", "yes", ["yes", "no"]),
             ("sigma", "Core conductivity (S/m, 0 = insulating)", "0",
              None)],
            note="gap %.3f mm, adhesive %g um and PCB placement come "
                 "from the earlier screens."
                 % (self.gap_mm, self.t_adh_um))
        if not prm:
            return
        try:
            f_khz = float(prm["f"]); margin = float(prm["margin"])
            dec = int(prm["dec"]); sigma = float(prm["sigma"])
            tC = float(prm["temp"])
            if f_khz <= 0 or margin < 0 or not 1 <= dec <= 8 or sigma < 0:
                raise ValueError("parameter out of range")
            if not -75 <= tC <= 250:
                raise ValueError("solution temperature out of range")
        except ValueError as exc:
            messagebox.showerror("Q3D export", str(exc)); return
        path = filedialog.asksaveasfilename(
            title="Export Ansys Q3D build script",
            defaultextension=".py",
            filetypes=[("AEDT script", "*.py")], parent=self)
        if not path:
            return
        core, _, d, _ = self.coil_state
        try:
            export_q3d_script(path, d, self.winding_plan, self.stackup,
                              pcb_margin=margin, decimate=dec,
                              core=core, gap_mm=self.gap_mm,
                              adaptive_freq_hz=f_khz * 1e3,
                              include_core=(prm["inc"] == "yes"),
                              mat=self._current_mat(),
                              t_adh_um=self.t_adh_um,
                              material_grade=self.core_material,
                              core_conductivity_S_m=sigma,
                              temp_C=tC,
                              pcb_bottom_clearance_mm=self.pcb_c_bot_mm)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Q3D export failed", str(exc)); return
        messagebox.showinfo(
            "Q3D script exported",
            "Wrote %s\n\nIn AEDT: Tools -> Run Script, then Analyze.\n"
            "Q3D validates: DC R, AC R(f), the C matrix, leakage "
            "(short-circuit L from a mu_r=1 run), and - per Ansys support "
            "- the cored L matrix and k (linear mu only). The script "
            "contains a 5-minute A/B recipe to verify permeability "
            "handling on your install. No saturation or core loss in "
            "Q3D - use the Operating Point tool for those." % path)

    def export_allegro_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".il",
            filetypes=[("Allegro SKILL script", "*.il")], parent=self)
        if not path:
            return
        _, _, d, _ = self.coil_state
        try:
            export_allegro_skill(path, d, self.winding_plan, self.stackup)
            messagebox.showinfo(
                "Allegro export",
                "SKILL build script written. Allegro's .brd is binary -\n"
                "this script builds the board NATIVELY inside Allegro\n"
                "(setup steps are in the file header: cross-section,\n"
                "PMVIA padstack, then load() to build once).\n"
                "Verify boundaries and assign winding nets in Allegro.",
                parent=self)
        except Exception as e:
            messagebox.showerror("Allegro export", str(e), parent=self)

    def export_kicad_test_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".kicad_pcb",
            filetypes=[("KiCad board", "*.kicad_pcb")], parent=self)
        if not path:
            return
        _, _, d, _ = self.coil_state
        try:
            export_kicad_testboard(path, d, self.winding_plan,
                                   self.stackup)
            messagebox.showinfo(
                "KiCad test-board export",
                "Characterization board written with a labeled probe pad at each "
                "winding terminal. The 1.5 mm finished holes and 2.3 mm pads "
                "connect to the outer winding artwork.\n\n"
                + kicad_stack_note(len(self.stackup.layer_windings)),
                parent=self)
        except Exception as e:
            messagebox.showerror("KiCad test export", str(e), parent=self)

    def export_kicad_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".kicad_pcb",
            filetypes=[("KiCad board", "*.kicad_pcb")], parent=self)
        if not path:
            return
        _, _, d, _ = self.coil_state
        try:
            export_kicad(path, d, self.winding_plan, self.stackup)
            messagebox.showinfo(
                "KiCad export",
                "Board written in KiCad v8 format. Winding polygons carry their "
                "winding net, and plated barrels are through vias. "
                "Refill the zones and review DRC before plotting.\n\n"
                + kicad_stack_note(len(self.stackup.layer_windings)),
                parent=self)
        except Exception as e:
            messagebox.showerror("KiCad export", str(e), parent=self)

    def export_dxf_file(self):
        path = filedialog.asksaveasfilename(
            title="Export windings DXF", defaultextension=".dxf",
            filetypes=[("AutoCAD DXF", "*.dxf")], parent=self)
        if not path:
            return
        _, _, d, _ = self.coil_state
        try:
            export_dxf(path, d, self.winding_plan, self.stackup)
        except (ValueError, OSError) as exc:
            messagebox.showerror("DXF export failed", str(exc)); return
        messagebox.showinfo("DXF exported",
                            "Wrote %s\n\nOne DXF layer per copper layer, "
                            "plus via drills/areas per winding and the PCB "
                            "outline." % path)

    def export_maxwell_file(self):
        prm = self._param_dialog(
            "Maxwell magnetostatic export - parameters",
            [("margin", "PCB margin beyond cutout (mm)", "1.5", None),
             ("dec", "Outline sampling step (1–8)", "4", None)],
            note="gap %.3f mm, adhesive %g um and PCB placement come "
                 "from the earlier screens."
                 % (self.gap_mm, self.t_adh_um))
        if not prm:
            return
        try:
            margin = float(prm["margin"]); dec = int(prm["dec"])
            if margin < 0 or not 1 <= dec <= 8:
                raise ValueError("parameter out of range")
        except ValueError as exc:
            messagebox.showerror("Maxwell export", str(exc)); return
        path = filedialog.asksaveasfilename(
            title="Export Ansys Maxwell build script",
            defaultextension=".py",
            filetypes=[("AEDT script", "*.py")], parent=self)
        if not path:
            return
        core, _, d, _ = self.coil_state
        try:
            export_maxwell_script(path, d, self.winding_plan, self.stackup,
                                  pcb_margin=margin, decimate=dec,
                                  core=core, gap_mm=self.gap_mm,
                                  mat=self._current_mat(),
                                  t_adh_um=self.t_adh_um,
                                  material_grade=self.core_material,
                                  pcb_bottom_clearance_mm=self.pcb_c_bot_mm)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Maxwell export failed", str(exc)); return
        messagebox.showinfo(
            "Maxwell script exported",
            "Wrote %s\n\nRun the script in AEDT using Tools → Run Script. "
            "It builds the windings, vias, dielectric, core, simulation region, "
            "current sources and inductance matrix. Review the setup, then Analyze." % path)

    def _analysis_window(self, kind, title, fields, render):
        spec = " / ".join(f"{w.name} {w.turns}T × {w.parallel}p"
                          for w in self.winding_plan.windings)
        context = (f"{self.core_var.get()}   ·   {self.core_material}"
                   f"   ·   {self.stackup.cu_weight}   ·   {spec}")
        return AnalysisWindow(self, kind, title, context, fields, render)

    def show_dcr(self):
        _, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        return self._analysis_window(
            "dcr", "DC resistance",
            [("t", "Copper temp (°C)", f"{self.default_temp_C:g}")],
            lambda fig, p: render_dcr_fig(fig, d, plan, stack, temp_C=p["t"]))

    def show_acr(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        fields = [("f", "Frequency (kHz)", f"{self.default_f_khz:g}"),
                  ("t", "Copper temp (°C)", f"{self.default_temp_C:g}")]

        def render(fig, p):
            if p["f"] <= 0:
                raise ValueError("Frequency must be positive.")
            return render_acr_fig(fig, d, plan, stack, f_hz=p["f"] * 1e3,
                                  temp_C=p["t"], core=core)

        return self._analysis_window("acr", "AC resistance", fields, render)

    def show_caps(self):
        _, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup

        def render(fig, p):
            if p["f"] <= 0:
                raise ValueError("Frequency must be positive.")
            result = render_cap_fig(fig, d, plan, stack, f_hz=p["f"] * 1e3)
            result["has_barrier"] = bool(plan.of_role("secondary"))
            return result

        return self._analysis_window(
            "cap", "Winding capacitance",
            [("f", "Loss analysis (kHz)", f"{self.default_f_khz:g}")], render)

    def show_coupling(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        grade, mat = self.core_material, self._current_mat()
        gap, bond = self.gap_mm, self.t_adh_um

        def render(fig, _):
            result = render_coupling_fig(fig, d, plan, stack, grade, mat,
                                         gap, core=core, t_adh_um=bond)
            result["catalog_A_L0_nH"] = mat.get("A_L0_nH")
            return result

        return self._analysis_window("coupling", "Inductance and coupling", [], render)

    def show_op(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        grade, mat = self.core_material, self._current_mat()
        gap, bond = self.gap_mm, self.t_adh_um
        on_time = min(1.286, 500 / self.default_f_khz)
        fields = [("v", "On voltage (V)", "28"),
                  ("on", "On time (µs)", f"{on_time:.6g}"),
                  ("f", "Switching (kHz)", f"{self.default_f_khz:g}"),
                  ("t", "Temperature (°C)", f"{self.default_temp_C:g}"),
                  ("j", "J limit (A/mm²)", "30"),
                  ("factor", "3D AC factor", "1.0")]
        fields += [(w.name, f"{w.name} RMS (A)", "1.0") for w in plan.windings]

        def render(fig, p):
            if min(p[k] for k in ("v", "on", "f", "j", "factor")) <= 0:
                raise ValueError("On voltage, on time, frequency, J limit and 3D AC factor must be positive.")
            if p["on"] * p["f"] > 1000:
                raise ValueError("On time exceeds the switching period.")
            currents = {w.name: p[w.name] for w in plan.windings}
            if min(currents.values()) < 0:
                raise ValueError("Each RMS current must be zero or positive.")
            return render_op_fig(fig, d, plan, stack, core, grade, mat, p["v"],
                                 p["on"] * 1e-6, p["f"] * 1e3, currents,
                                 temp_C=p["t"], gap_mm=gap, J_limit_A_mm2=p["j"],
                                 acr_3d_factor=p["factor"], t_adh_um=bond)

        return self._analysis_window("op", "Operating point", fields, render)

    def show_via_check(self):
        _, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        return self._analysis_window(
            "via", "Layer-by-layer via check", [],
            lambda fig, _: render_layer_check_fig(fig, d, plan, stack))


if __name__ == "__main__":
    CoilApp().mainloop()
