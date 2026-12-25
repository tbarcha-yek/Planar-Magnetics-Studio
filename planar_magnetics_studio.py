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
  v7.35.0 Compare routed ER23 operators and refine selected copper layers.
  v7.34.1 Recover verified per-body losses from serial Elmer 3D field output.
  v7.34.0 Add adaptive Elmer 3D conductor-edge refinement and convergence checks.
  v7.33.0 Add Elmer 3D PCB analysis with physical connections and terminal routing.
  v7.32.0 Add Elmer 3D split-core ring analysis and individual foil maps.
  v7.31.0 Add optional Elmer 2D ring analysis and interactive field maps.
  v7.30.0 Add field-based design checks, waveform-aware losses and model warnings.
  v7.29.0 Refine the magnetic return model and quadrature loss reporting.
  v7.28.1 View editable Maxwell Circuit schematics and an offline preview.
  v7.28.0 Export a Maxwell foil circuit and compare individual currents and heat.
  v7.27.0 Winding analysis with transverse copper currents and foil-edge effects.
  v7.26.0 Report the 3D magnetic return for matched gapped and bonded cores.
  v7.25.0 Plated foil field upgrades and Maxwell 2026 R1.4 comparisons.
  v7.24.0 Harmonic field loss, waveform import and distributed RLC studies.
  v7.23.0 Default to Coupled foil. Compare four terminal choices with Maxwell.
  v7.22.0 Context help, adaptive analysis and export forms, stale result warnings.
  v7.21.0 AC resistance adds Coupled foil and shows winding inductance matrices in Results.
  v7.20.0 Couple horseshoe sheet currents to individual pad and via paths.
  v7.19.0 Maxwell Eddy Current exports a matched set with jumpers, boundary leads and closed rings.
  v7.18.5 Transient cases open their saved project before querying Maxwell messages.
  v7.18.4 The transient pad-port precheck generates the first mesh and checks net assignments.
  v7.18.3 Fixed the ferrite readback in the AEDT 2024 R2 transient precheck.
  v7.18.2 The transient pad-port export places the ferrite in the device layout.
  v7.18.1 Maxwell transient tests build independent case projects in AEDT 2024 R2.
  v7.18.0 Maxwell pad terminals support transient A-Phi in AEDT 2024 R2.
  v7.17.0 Maxwell Eddy Current export adds a jumper-free pad-port model.
  v7.16.0 AC resistance adds a horseshoe sheet model and foil-region loss results.
  v7.15.0 The short-circuit view compares device ports with the Maxwell
          top-fed board and closure, and reports the heat in each current path.
  v7.14.0 AC analysis adds shorted-secondary impedance, coupled analytical
          layers and a stackup view of foil heat and spacer magnetic energy.
  v7.13.0 The AC resistance window solves radial and axial winding fields
          and parallel foil currents. A 1D comparison and an optional field
          frequency sweep are available in the same window.
  v7.12.0 The KiCad board export optionally opens the solder mask on both
        faces of the winding terminals.
  v7.11.1 The KiCad test board continues each winding terminal straight
        to its external plated hole.
  v7.11.0 Winding artwork uses circular arcs and straight lines. The
        KiCad test board uses one external terminal hole per winding end.
  v7.10.1 Corrections from the independent audit of v7.10.0 (toolkit
        header). Read Q3D layer matrix asks whether the core is left
        floating or is part of the reference, and whether the reference
        floats or is grounded; a file that states no unit needs one, and
        the toolkit's own expected file is shown as such. Operating
        point puts currents that do not fit the volt-seconds ahead of
        any pass. The KiCad exports write the copper-to-edge rule of the
        artwork to a project file when there is none and say so. The
        clearance screen and the via check show the core fit as routed
        beside the fit as drawn. The LTspice message says when three
        windings went out in the matrix form.
  v7.10.0 AC resistance: the drive beside every number, and the copper
        resistance matrix (toolkit header). A current field per winding
        sets the drive: blank is the normalized balanced set (1 A in an
        inductor's only winding), a signed RMS current for every winding
        is any other drive, and 0 leaves a winding open. Plots has two
        views. Winding losses lists signed current, DC resistance, watts
        and effective resistance of every winding with the total, above
        the MMF and frequency charts; an open winding shows its induced
        loss and no effective resistance. R matrix shows the matrix in
        milliohms with its sign convention and the limits of the model,
        and the terms that add up to the loss of the drive. The tiles
        follow the view. Results, Report text and Copy results carry the
        drive, the watts and the matrix with more digits. Nothing else
        changed.
  v7.9.1 Corrections from the independent engineering audit (toolkit
        header). Operating point: a "Winding currents" choice (by design
        type, forward pulses, flyback, DC plus ripple, sine); copper loss
        as its DC and AC parts, with a LOWER BOUND badge on a gapped part
        whose 3D AC factor is 1; a via-barrel row in the margin chart; a
        badge that names the checks made; the on-voltage field names the
        driven winding. Via check: the smallest gap from a via land to
        another winding and to its own winding as two tiles, each against
        the copper spacing; a same-winding gap below the spacing shows
        amber. Winding capacitance: "Capacitance from" - plates, far
        layers and core (the default) or adjacent plates only. AC
        resistance: the MMF chart shows where the core takes a net MMF.
        Inductance: an ungapped set uses the catalog A_L, with the
        ideal-mating value beside it; four windings show the leakage
        matrix. The coating note quotes IPC-2221's 0.13 mm beside the
        0.3 mm design value. Analysis windows accept a choice field.
  v7.9.0 Q3D layer matrix. Design review, Export tab: the Q3D Extractor
        dialog has a "Nets" choice - one per winding (as before) or one
        per layer, which writes the capacitance-only build with every
        copper layer as its own net and the toolkit's estimate of that
        matrix beside the script. A new button, "Read Q3D layer matrix",
        reads the matrix Q3D exports from that solve and opens a window
        that sets it beside the toolkit's estimate: every adjacent copper
        pair, the capacitors between the winding terminals (the LTspice
        network) and the values seen from outside. Nothing else changed.
        See the toolkit header.
  v7.8.0 LTspice export dialog: "Capacitance as" - energy network (the
        default: one capacitor across each winding and four between every
        two windings that face each other, from the field energy) or
        lumped at the terminals (the v7.7 circuit). Shown for two or more
        windings. The exported test bench lets the other windings float.
        See the toolkit header.
  v7.7.0 LTspice export. Design review, Export tab: a new "Circuit
        simulation" group with "LTspice schematic". It asks for a part
        name, the copper temperature and how to carry the leakage
        inductance, then for a location, and writes a folder with the
        equivalent circuit as an LTspice schematic, its symbol, a test
        bench and a netlist (toolkit header). The export parameter dialog
        accepts a text field and a caption for its accept button. Nothing
        else changed.
  v7.6.1 The coil drawing paints the ferrite legs with their real corner
        radii. v7.6.0 painted them sharp, so a zoomed view showed the core
        crossing the radiused cut-out; the fit check and every other view
        were already right (toolkit header).
  v7.6.0 Real core outline. The core and the board cut-out are drawn from
        every dimension the datasheets list (leg opening, corner radii),
        so a routed cut-out corner no longer needs extra slot height: the
        Slots tab and the via-check Slot detail tab are gone, and the
        cut-out corner radius is one optional field (blank = automatic).
        Core tab: a Manufacturer list filters the core list. Margins tab:
        one Global margin (default, 0.15 mm) drives every board cut-out
        margin, the new leg-opening margin included; untick it to set them
        one by one. A Conformal coating tick (default on) sits with the
        slit / copper spacing: 0.3 mm coated, 0.6 mm uncoated.
        DC resistance: a Current density / Potential switch on the Plots
        tab. Design review: the exploded view shows the primary side in
        front and the secondary side behind. Settings files are version
        3; files from every earlier version still load.
  v7.5.0 Presentation visuals. No engine calculation changed.
        Design review shows the stack as an exploded assembly between the
        core halves (lit copper, layer call-outs, light or dark stage); the
        scene is built from the same placements and via chains as before.
        Each analysis window opens with a verdict badge and KPI tiles;
        Operating point shows margin-to-limit bars and the loss split, DC
        resistance the current flow on the copper, AC resistance the MMF
        with an aligned per-layer strip, Capacitance and Inductance their
        own charts. Results tables, report text and Copy results are
        unchanged. Workspace palette moved to navy #1F3864 / #DEEBF7.
        Fixes: Design review no longer fails on matplotlib 3.11 ("Axis
        limits cannot be NaN or Inf"); plots no longer keep a stale row
        of pixels along one edge at some window sizes.
  v7.4.2 Dropdown values remain readable during focus changes, including
        the initial board placement. Notebook tabs use a solid focus cue.
  v7.4.1 Circular coil mark for the workspace and window icons. Operating-point
        analysis accepts signed start flux and reports volt-second swing separately.
  v7.4.0 Finished PCB slot corners, fit-preserving slot height, and separate
        winding and ferrite clearance results.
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
        the GUI. Coil-drawing callouts uncrossed (see toolkit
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
          matplotlib, numpy, scipy, tkinter (python3-tk).

Run:  python planar_magnetics_studio.py
================================================================================
"""

from functools import lru_cache
import json
import math
import tempfile
import os

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

import planar_magnetics_visuals as visuals
import planar_magnetics_help as guide
from planar_magnetics_foil_ui import FoilExport, compare_file
from planar_magnetics_dialogs import AnalysisWindow, StudioFigureCanvas, ask_export

from planar_magnetics_toolkit import (__version__, CoreDims, Margins, Winding, validate_center_gap,
                                        WindingPlan, Stackup, CU_WEIGHTS_UM,
                                        winding_colors, derive, build_outline,
                                        render_axes, render_stack_axes,
                                        assemble_stack3d,
                                        render_layer_check_fig, via_pitch_deg,
                                        max_layers_fit, stack_height_mm,
                                        render_dcr_fig, render_acr_fig,
                                        render_cap_fig, DIELECTRICS,
                                        CORE_MATERIALS, gapped_A_L_nH,
                                        render_coupling_fig, render_op_fig,
                                        export_dxf, export_kicad, kicad_design_rules,
                                        kicad_stack_note,
                                        export_maxwell_script,
                                        export_q3d_script,
                                        export_maxwell_eddy_comparison, export_maxwell_eddy_script,
                                        export_ltspice, ltspice_name,
                                        reduce_q3d_layer_matrix,
                                        render_q3d_layer_fig,
                                        MAX_PRIMARIES, MAX_SECONDARIES,
                                        load_core_library,
                                        load_material_library,
                                        material_models_for, mat_adapter,
                                        core_from_json, resolve_A_L_nH,
                                        BLANK_LAYER, turn_dcr_fdm,
                                        turn_dcr_analytic,
                                        ROUTED_CORNER_MIN_MM)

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

def _core_maker(name):
    """Manufacturer a core is listed under: catalog 'manufacturer', else 'vendor'."""
    entry = CORE_JSON_LIBRARY.get(name) or {}
    return (entry.get("manufacturer") or entry.get("vendor")
            or CORE_LIBRARY[name].manufacturer or "Other")


def _core_makers():
    makers = []
    for name in CORE_LIBRARY:
        if _core_maker(name) not in makers:
            makers.append(_core_maker(name))
    return makers


def _cores_of(maker):
    return [name for name in CORE_LIBRARY if _core_maker(name) == maker]


def _core_outline_note(name):
    """One line on where the plan-view leg detail of a core comes from."""
    core = CORE_LIBRARY[name]
    footprint = (CORE_JSON_LIBRARY.get(name) or {}).get("footprint", {})
    opening = (footprint.get("c") or {}).get("basis") or "built in"
    radii = (footprint.get("corner_radius") or {}).get("basis") or "built in"
    if core.geometry_basis == "not in the catalog":
        return "Outline: no leg detail in the catalog, sharp legs.", True
    parts = ["no leg opening listed" if core.c is None
             else f"leg opening {core.c:g} mm ({opening})",
             (f"corners R{core.r_outer:g}" if core.r_outer == core.r_tip
              else f"corners R{core.r_outer:g} / R{core.r_tip:g}") + f" ({radii})"]
    check = core.geometry_basis == "assumed"
    return ("Outline: " + ", ".join(parts) + "."
            + (" Check assumed values on the supplier drawing." if check else "")), check


Q3D_NETS = ("one per winding", "one per layer")     # v7.9: the Q3D export's net choice
EDDY_TERMINALS = ("Copper jumpers", "Jumper-free pad ports", "Transient A-Phi pad ports (2024 R2+)")
EDDY_PAD_CONTACTS = ("PCB annular lands", "Match jumper-model barrels")
GLOBAL_CUTOUT_MARGIN = 0.15      # mm, diametral; the default for every pcb2core_* value
# v7.9.1 wording. IPC-2221 Table 6-1, 31-50 V: column A5 (external conductors
# with conformal coating) asks for 0.13 mm and column B2 (uncoated external)
# for 0.6 mm. The coated default of 0.3 mm is this app's design value, above
# the A5 minimum; it is not the table entry.
COATED_SPACING = 0.3             # mm: design value for coated boards (A5 minimum 0.13)
UNCOATED_SPACING = 0.6           # mm: IPC-2221 column B2 (uncoated external), 31-50 V
IPC_A5_31_50V = 0.13             # mm: IPC-2221 Table 6-1 column A5, 31-50 V
CUTOUT_FIELDS = ("pcb2core_din", "pcb2core_dout", "pcb2core_a", "pcb2core_bd",
                 "pcb2core_c")
# Smallest inside-corner radius a board router normally leaves (a 0.5 mm
# cutter). The automatic cut-out radius only drops below it for a core whose
# own corners are sharper; the Margins tab flags that case.
MIN_ROUTED_RADIUS = ROUTED_CORNER_MIN_MM   # mm

MARGIN_FIELDS = [
    ("pcb2core_din",  "pcb2core_din [dia]  (pole hole)",       GLOBAL_CUTOUT_MARGIN),
    ("pcb2core_dout", "pcb2core_dout [dia] (window)",          GLOBAL_CUTOUT_MARGIN),
    ("pcb2core_a",    "pcb2core_a   [dia]  (overall cutout)",  GLOBAL_CUTOUT_MARGIN),
    ("pcb2core_bd",   "pcb2core_bd  [dia]  (leg-slot height)", GLOBAL_CUTOUT_MARGIN),
    ("pcb2core_c",    "pcb2core_c   [dia]  (leg opening)",     GLOBAL_CUTOUT_MARGIN),
    ("cu2pcb_in",     "cu2pcb_in    [rad]",                    0.3),
    ("cu2pcb_out",    "cu2pcb_out   [rad]",                    0.3),
    ("cu2cu",         "cu2cu (slit width)",                    COATED_SPACING),
    ("via_area_dia",  "via_area_dia",                          2.3),
    ("via_drill_mm",  "via drill (mm, per barrel)",            0.5),
    ("via_plating_um","via plating wall (um)",                 35.0),
    ("vias_per_site", "vias per site (1-3 line, 4 = \"+\")",  4),
    ("cu2core_z",     "cu2core_z [top/bot vertical]",          0.2),
]
OPTIONAL_FIELDS = [
    ("r_fillet_outer", "r_fillet_outer (blank = via/2)"),
    ("r_round_inner",  "r_round_inner  (blank = via/2)"),
    ("slot_radius_mm", "cut-out corner radius (blank = automatic)"),
]

# One-line explanation per margin, shown beside each entry on Screen 1.
# Convention reminder: pcb2core_* size the BOARD CUTOUT against the core
# at MMC ([dia] = diametral/total values); cu2pcb_* set the COPPER back
# from the finished board edges ([rad] = radial, per side).
MARGIN_HELP = {
    "pcb2core_din":
        "Center hole: grows the core pole diameter din by this much, "
        "so the board clears the pole.",
    "pcb2core_dout":
        "Board tongue: STOPS SHORT of the winding-window wall dout by "
        "this much (subtracted).",
    "pcb2core_a":
        "Overall cutout: grows the core's total width a by this much.",
    "pcb2core_bd":
        "Outer-leg slot height: grows the core depth by this much.",
    "pcb2core_c":
        "Leg opening: the board neck beside each leg tip STOPS SHORT of "
        "the core's leg opening (dim C) by this much.",
    "slot_radius_mm":
        "Radius of the eight cut-out corners. Blank = automatic: the "
        "datasheet's cut-out radius, or the core corner radius less 0.2 mm "
        "(not below 0.25 mm where the core allows).",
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


SETTINGS_VERSION = 3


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


# Keys a design file may carry beside the Margins fields. The two
# pcb2core_* keys record the Global-margin control; slot_height_mode is the
# v7.4-v7.5 fit mode, accepted from old files and no longer used.
_MARGIN_UI_KEYS = {"pcb2core_global", "pcb2core_use_global", "conformal_coated"}
_LEGACY_MARGIN_KEYS = {"slot_height_mode"}


def _margin_fields_upgraded(fields, settings_version=None):
    """Margin fields of any settings version in the current (version 3) form.

    Versions 0-2 predate the leg-opening margin, the coating tick and the
    Global margin: the leg opening takes the window margin, coated means the
    spacing is below the uncoated 0.6 mm, and Global is on when the saved
    cut-out margins were all equal. A version 2 corner radius is kept as the
    entered radius; versions 0-1 had sharp cut-out corners on a sharp core
    model, which is now the automatic radius on the real core outline.
    """
    out = dict(fields)
    if settings_version in (0, 1, 2):
        for name in _LEGACY_MARGIN_KEYS:
            out.pop(name, None)
        if settings_version in (0, 1):
            if {"slot_radius_mm", "slot_height_mode"}.intersection(fields):
                raise ValueError("Finished-slot settings require settings_version 2.")
            out["slot_radius_mm"] = None
        else:
            radius = fields.get("slot_radius_mm")
            if type(radius) not in (int, float):
                raise ValueError("slot_radius_mm must be a JSON number in millimeters.")
            if fields.get("slot_height_mode") not in ("as_entered", "maintain_fit"):
                raise ValueError("slot_height_mode must be as_entered or maintain_fit.")
        if _MARGIN_UI_KEYS.intersection(fields) or "pcb2core_c" in fields:
            raise ValueError("Global-margin, coating and leg-opening settings "
                             "require settings_version 3.")
        out["pcb2core_c"] = fields.get("pcb2core_dout")
        legacy = [fields.get(k) for k in CUTOUT_FIELDS if k != "pcb2core_c"]
        try:
            same = len({float(v) for v in legacy}) == 1
            spacing = float(fields.get("cu2cu"))
        except (TypeError, ValueError):
            same, spacing = False, UNCOATED_SPACING
        out["pcb2core_use_global"] = same
        out["pcb2core_global"] = legacy[0] if same else GLOBAL_CUTOUT_MARGIN
        out["conformal_coated"] = spacing < UNCOATED_SPACING - 1e-9
    return out


def _margins_from_fields(fields, settings_version=None):
    """Parse GUI entries or a saved design of any settings version."""
    fields = _margin_fields_upgraded(fields, settings_version)
    optional = {name for name, _ in OPTIONAL_FIELDS}
    required = {name for name, _, _ in MARGIN_FIELDS}
    unknown = set(fields) - required - optional - _MARGIN_UI_KEYS
    if unknown:
        raise ValueError(f"Unknown margin field: {', '.join(sorted(unknown))}")
    use_global = fields.get("pcb2core_use_global", False)
    if type(use_global) is not bool:
        raise ValueError("pcb2core_use_global must be true or false")
    coated = fields.get("conformal_coated", True)
    if type(coated) is not bool:
        raise ValueError("conformal_coated must be true or false")
    if use_global:
        shared = _number(fields.get("pcb2core_global"), "Global cut-out margin (mm)", 0)
        fields = dict(fields, **{name: shared for name in CUTOUT_FIELDS})
    elif fields.get("pcb2core_global") not in (None, ""):
        _number(fields["pcb2core_global"], "Global cut-out margin (mm)", 0)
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
    return Margins(conformal_coated=coated, **values)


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


def _layer_turn_number(text):
    """Return an editable layer's decimal turn number, or None while invalid."""
    digits = text.strip()
    if not digits.isdecimal():
        return None
    try:
        return int(digits)
    except ValueError:  # Text pasted into the spinbox can exceed the integer conversion limit.
        return None


def _default_layer_assignment(plan):
    return [w.name for w in plan.windings for _ in range(w.turns * w.parallel)]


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
        validate_center_gap(CORE_LIBRARY[name], _number(coil.get("gap_mm", 0), "Center-post gap (mm)", 0))
        _number(coil.get("adhesive_um", 0), "Adhesive bondline (µm)", 0, 200)
        for key in ("show_core", "show_pcb", "annotate"):
            if key in coil and type(coil[key]) is not bool:
                raise ValueError(f"{key} must be true or false")
        if not isinstance(coil.get("margins"), dict):
            raise ValueError("margins must be a JSON object")
        margins = _margins_from_fields(coil["margins"], settings_version=version)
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
        # The winding editor restores entries by name into the P1/P2, S1/S2
        # rows. Validate the same ordering if a JSON file lists them differently.
        candidate.windings.sort(key=lambda w: (w.role == "secondary", w.name))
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
                if layers is None:
                    layers = _default_layer_assignment(plan)
            if layers is not None:
                stk = Stackup(layers, cu, diel, er=er, tan_d=td, layer_turns=turns)
                stk.validate(plan)
                if derived is not None:
                    assemble_stack3d(derived, plan, stk)
    except (ValueError, TypeError, ArithmeticError, AssertionError) as exc:
        errors.append(f"Stack: {exc}")
    return errors


def _coil_logo(size):
    """Draw a circular, plated single-turn winding with two exposed via pads."""
    from PIL import Image, ImageDraw

    # Work in fractional diagram coordinates, oversampling for smooth edges
    # at the small sizes requested by desktop window managers.
    scale = max(4, math.ceil(size / 64))
    edge = 128 * scale
    def box(*xy):
        return tuple(round(v * scale) for v in xy)
    image = Image.new("RGBA", (edge, edge))
    for offset, color in ((9, "#2E5597"), (5, "#9DC3E6"), (0, "#D98B53")):
        layer = Image.new("RGBA", (edge, edge))
        pen = ImageDraw.Draw(layer)
        pen.ellipse(box(10, 10 + offset, 118, 118 + offset), fill=color)
        pen.ellipse(box(31, 31 + offset, 97, 97 + offset), fill=(0, 0, 0, 0))
        pen.rectangle(box(60, 0, 68, 67 + offset), fill=(0, 0, 0, 0))
        for x in (51, 77):
            pen.ellipse(box(x - 8, 2 + offset, x + 8, 18 + offset), fill=color)
            pen.rectangle(box(x - 8, 10 + offset, x + 8, 26 + offset), fill=color)
            pen.ellipse(box(x - 8, 18 + offset, x + 8, 34 + offset), fill=color)
        image.alpha_composite(layer)
    # Both pads are through-drilled, so their centers remain transparent.
    pen = ImageDraw.Draw(image)
    for x in (51, 77):
        pen.ellipse(box(x - 3.5, 7, x + 3.5, 14), fill=(0, 0, 0, 0))
    return image.resize((size, size), getattr(Image, "Resampling", Image).LANCZOS)


def _coil_photo(master, size):
    from base64 import b64encode
    from io import BytesIO

    buffer = BytesIO()
    _coil_logo(size).save(buffer, format="PNG")
    return tk.PhotoImage(master=master, data=b64encode(buffer.getvalue()))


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
        guide.bind_help(self, self._stage_topic)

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
        self.expose_winding_terminals = tk.BooleanVar(master=self, value=False)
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
        self._stage_guides = {}
        header = tk.Frame(self, bg="#1F3864", padx=16, pady=10)
        header.pack(side="top", fill="x")
        logo_size = max(24, round(31 * self._ui_scale))
        self._header_logo = _coil_photo(self, logo_size)
        mark = tk.Label(header, image=self._header_logo, background="#1F3864",
                        borderwidth=0, highlightthickness=0)
        mark.pack(side="left", padx=(0, 9))
        self._window_icons = [_coil_photo(self, size) for size in (64, 32, 16)]
        self.iconphoto(True, *self._window_icons)
        tk.Label(header, text="Planar Magnetics Studio", bg="#1F3864",
                 fg="#FFFFFF", font=(self._ui_family, 14, "bold")).pack(side="left")
        stages = tk.Frame(header, bg="#1F3864")
        stages.pack(side="right")
        for i, name in enumerate(("Coil", "Windings", "Stackup", "Review")):
            if i:
                tk.Label(stages, text="›", bg="#1F3864", fg="#8FA8D0",
                         padx=4).pack(side="left")
            label = tk.Label(stages, text=name, padx=7, pady=3,
                             font=(self._ui_family, 10))
            label.pack(side="left")
            self._stage_labels.append(label)

    def _stage_topic(self):
        """Match Help to the visible sidebar tab, including tabs rebuilt on entry."""
        if self._active_stage == 1:
            return "windings"
        tabs, topics = self._stage_guides[self._active_stage]
        return topics[tabs.index("current")]

    def _show_stage(self, active):
        self._active_stage = active
        for i, label in enumerate(self._stage_labels):
            label.configure(bg="#DEEBF7" if active == i else "#1F3864",
                            fg="#1F3864" if active == i else "#D3DEEF")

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
        ink, mute, teal, line = "#18202B", "#5F6B7B", "#1F3864", "#C9D3E0"
        style.configure(".", background="white", foreground=ink,
                        font="TkDefaultFont", bordercolor=line,
                        lightcolor=line, darkcolor=line, troughcolor="#EEF2F7",
                        selectbackground=teal, selectforeground="white")
        style.configure("TButton", padding=(10, 5), background="#F1F4F9")
        style.map("TButton", background=[("pressed", "#D2DEEF"),
                                         ("active", "#E3EBF6")])
        style.configure("Accent.TButton", foreground="white", background=teal,
                        bordercolor=teal, lightcolor=teal, darkcolor=teal)
        style.map("Accent.TButton", background=[("disabled", "#8A9BBB"),
                                                ("pressed", "#14264A"),
                                                ("active", "#2A4A82")])
        style.configure("Title.TLabel", font=(self._ui_family, 16, "bold"))
        style.configure("Section.TLabel", font=(self._ui_family, 11, "bold"))
        style.configure("Muted.TLabel", foreground=mute)
        style.configure("Note.TLabel", foreground=mute, font=(self._ui_family, 9))
        style.configure("TLabelframe", bordercolor=line)
        style.configure("TLabelframe.Label", font=(self._ui_family, 10, "bold"))
        for name in ("TEntry", "TSpinbox"):
            style.configure(name, padding=3, fieldbackground="white")
            # A locked entry (a cut-out margin under Global margin) keeps a
            # readable value: clam's default disabled text is too faint.
            style.map(name, fieldbackground=[("disabled", "#EDF0F4"),
                                              ("readonly", "#F7F9FC")],
                      foreground=[("disabled", "#525E6E")])
        # Clam pairs readonly focus with white text on a dark field. Set both
        # colors together so closing the list never hides the retained value.
        style.configure("TCombobox", padding=3, foreground=ink, fieldbackground="white",
                        arrowcolor=ink, background="#F1F4F9", bordercolor=line,
                        selectforeground="white", selectbackground=teal)
        style.map("TCombobox",
                  foreground=[("disabled", "#525E6E"), ("!disabled", ink)],
                  fieldbackground=[("disabled", "#EDF0F4"), ("readonly", "focus", "#EEF4FB"),
                                   ("readonly", "#F7F9FC"), ("!disabled", "white")],
                  selectforeground=[("disabled", "#525E6E"), ("readonly", ink),
                                    ("!disabled", "white")],
                  selectbackground=[("disabled", "#EDF0F4"), ("readonly", "#DEEBF7"),
                                    ("!disabled", teal)],
                  background=[("disabled", "#EDF0F4"), ("pressed", "#CFDCEE"),
                              ("active", "#E0E9F5")],
                  arrowcolor=[("disabled", "#525E6E"), ("!disabled", ink)],
                  bordercolor=[("disabled", line), ("focus", teal), ("active", "#7388A8")])
        style.configure("TNotebook", borderwidth=0, tabmargins=(0, 0, 0, 0))
        # Color the selected tab when the notebook has focus, leaving the
        # native tab traversal and arrow-key bindings in place.
        tab_label = ("Notebook.label", {"sticky": ""})
        tab_padding = ("Notebook.padding", {"sticky": "nswe", "children": [tab_label]})
        style.layout("TNotebook.Tab", [
            ("Notebook.tab", {"sticky": "nswe", "children": [tab_padding]})])
        style.configure("TNotebook.Tab", padding=(10, 5))
        style.map("TNotebook.Tab",
                  background=[("selected", "focus", "#C6DAF0"),
                              ("selected", "#DEEBF7")],
                  bordercolor=[("selected", "focus", teal)],
                  foreground=[("selected", "#1F3864")])
        style.configure("Vertical.TScrollbar", arrowsize=12, width=12)
        style.configure("TCheckbutton", background="white")
        style.map("TCheckbutton", background=[("active", "#E8EEF6")])
        style.configure("TRadiobutton", background="white")
        style.map("TRadiobutton", background=[("active", "#E8EEF6")])
        style.configure("Treeview.Heading", font=(self._ui_family, 9, "bold"))
        for option, value in (("font", "TkTextFont"), ("foreground", ink),
                              ("background", "white"), ("selectForeground", "white"),
                              ("selectBackground", teal)):
            self.option_add(f"*TCombobox*Listbox.{option}", value)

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
        guide.button(side, self._stage_topic, full=True).grid(
            row=0, column=0, padx=12, pady=(12, 8), sticky="e")
        if clearance is not None:
            self._slot_summary(side, clearance)
        tabs = ttk.Notebook(side)
        topics = {0: ("coil", "margins", "fit"), 2: ("stack", "placement"),
                  3: ("review", "export")}
        self._stage_guides[page._index] = tabs, topics[page._index]
        tabs.grid(row=2, column=0, padx=(12, 8), sticky="nsew")
        figfrm = ttk.Frame(page, padding=(9, 8, 8, 2))
        figfrm.grid(row=0, column=1, sticky="nsew")
        edge = ttk.Separator(page, orient="vertical")
        edge.grid(row=0, column=0, sticky="nse")
        return tabs, figfrm

    def _slot_summary(self, side, meta):
        """Keep fit, copper spacing, and their independent targets visible in review."""
        copper = meta["pcb_edge_clearance_mm"]
        copper_target = meta["pcb_edge_target_mm"]
        copper_low = not meta["pcb_edge_ok"]
        core_low = not meta["core_fit_ok"]
        panel = ttk.Frame(side, padding=(4, 0))
        panel.grid(row=1, column=0, padx=(10, 8), pady=(0, 7), sticky="ew")
        panel.columnconfigure(0, weight=1)
        title = (f"Leg cut-out  {meta['slot_height_mm']:.3f} mm"
                 f"   ·   R{meta['slot_radius_mm']:.2f}")
        ttk.Label(panel, text=title, style="Section.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 5))
        for col, h in enumerate(("Clearance (mm)", "Minimum", "Target")):
            ttk.Label(panel, text=h, style="Note.TLabel").grid(
                row=1, column=col, sticky="w" if col == 0 else "e", padx=(0, 4))
        rows = (("Copper to cut-out", copper, copper_target, copper_low),
                ("Core to cut-out", meta["core_fit_clearance_mm"],
                 meta["core_fit_target_mm"], core_low))
        for row, (label, achieved, target, low) in enumerate(rows, 2):
            for col, value in enumerate((label, f"{achieved:.4f}", f"{target:.4f}")):
                ttk.Label(panel, text=value, foreground="#C62828" if low else "#18202B").grid(
                    row=row, column=col, sticky="w" if col == 0 else "e", padx=(0, 4))
        winding, turn = meta["pcb_edge_at"]
        loc = (f"Copper minimum at {winding}, turn {turn}. "
               f"MMC core minimum at the {meta['core_fit_at']}.")
        ttk.Label(panel, text=loc, style="Note.TLabel", wraplength=round(263 * self._ui_scale),
                  justify="left").grid(row=4, column=0, columnspan=3, sticky="w", pady=(3, 0))
        low_results = [label for label, _, _, low in rows if low]
        if low_results:
            tk.Label(panel, text="Below target: " + ", ".join(low_results),
                     foreground="#C62828", background="#FDECEA",
                     padx=5, pady=2, anchor="w", justify="left",
                     wraplength=round(245 * self._ui_scale)).grid(
                         row=5, column=0, columnspan=3, sticky="ew", pady=(4, 0))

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
        return bar

    def _plot_widget(self, figure, frame):
        canvas = StudioFigureCanvas(figure, master=frame)
        toolbar = NavigationToolbar2Tk(canvas, frame, pack_toolbar=False)
        # Reserve the toolbar before the canvas, including at laptop heights.
        toolbar.pack(side="bottom", fill="x")
        toolbar.configure(background="#F3F6FA")
        for item in toolbar.winfo_children():
            if isinstance(item, (tk.Label, tk.Button, tk.Checkbutton)):
                item.configure(background="#F3F6FA")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        return canvas

    def _build_coil_page(self, page):
        tabs, figfrm = self._side_layout(page, "Coil geometry")
        self._coil_tabs = tabs
        core = self._tab_content(tabs, "Core")
        margins = self._tab_content(tabs, "Margins")
        result = self._tab_content(tabs, "Dimensions")
        note_width = round(293 * self._ui_scale)
        first = next(iter(CORE_LIBRARY))
        self.maker_var = tk.StringVar(value=_core_maker(first))
        self.core_var = tk.StringVar(value=first)
        self.mat_var = tk.StringVar()
        ttk.Label(core, text="Manufacturer", style="Section.TLabel").pack(anchor="w")
        self.maker_cb = ttk.Combobox(core, textvariable=self.maker_var, state="readonly",
                                     values=_core_makers())
        self.maker_cb.pack(fill="x", pady=(4, 10))
        self.maker_cb.bind("<<ComboboxSelected>>", self._on_maker_change)
        ttk.Label(core, text="Core set", style="Section.TLabel").pack(anchor="w")
        cb = ttk.Combobox(core, textvariable=self.core_var, state="readonly",
                          values=_cores_of(self.maker_var.get()))
        cb.pack(fill="x", pady=(4, 4))
        cb.bind("<<ComboboxSelected>>", self._on_core_change)
        self.core_cb = cb
        self.core_note = ttk.Label(core, style="Note.TLabel", wraplength=note_width,
                                   justify="left")
        self.core_note.pack(anchor="w", pady=(0, 10))
        material_row = ttk.Frame(core)
        material_row.pack(fill="x")
        ttk.Label(material_row, text="Material model").pack(side="left")
        guide.button(material_row, "gap").pack(side="right")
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
            e.help_topic = "gap"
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
            "pcb2core_din": "Center hole", "pcb2core_dout": "Winding window",
            "pcb2core_a": "Overall cutout", "pcb2core_bd": "Outer-leg slot height",
            "pcb2core_c": "Leg opening", "slot_radius_mm": "Corner radius (blank = auto)",
            "cu2pcb_in": "Inner board edge", "cu2pcb_out": "Outer board edge",
            "cu2cu": "Slit / copper spacing", "via_area_dia": "Landing diameter (mm)",
            "via_drill_mm": "Drill tool diameter (mm)", "via_plating_um": "Barrel plating (µm)",
            "vias_per_site": "Barrels per site", "cu2core_z": "Top / bottom core clearance",
            "r_fillet_outer": "Outer fillet radius", "r_round_inner": "Inner corner radius"}
        defaults = {name: value for name, _, value in MARGIN_FIELDS}
        layout = (("Board cutout · diametral mm", "@global", *CUTOUT_FIELDS,
                   "slot_radius_mm", "@fit"),
                  ("Copper setbacks · radial mm", "cu2pcb_in", "cu2pcb_out"),
                  ("Copper spacing · mm", "cu2cu", "@coating"),
                  ("Vias", "via_area_dia", "via_drill_mm", "via_plating_um", "vias_per_site"),
                  ("Clearance and radii · mm", "cu2core_z", "r_fillet_outer", "r_round_inner"))
        margins.columnconfigure(0, weight=1)
        note_wrap = round(288 * self._ui_scale)   # follows display scaling
        self.entries = {}
        self._cutout_notes = []
        self.global_on = tk.BooleanVar(value=True)
        self.global_var = tk.StringVar(value=str(GLOBAL_CUTOUT_MARGIN))
        self.coated = tk.BooleanVar(value=True)
        row = 0
        for group, *items in layout:
            ttk.Label(margins, text=group, style="Section.TLabel").grid(
                row=row, column=0, columnspan=2, sticky="w", pady=(8, 5))
            topic = ("vias" if group == "Vias" else
                     "placement" if group.startswith("Clearance") else "margins")
            guide.button(margins, topic).grid(row=row, column=1, sticky="e", pady=(5, 2))
            row += 1
            for attr in items:
                if attr == "@global":
                    ttk.Checkbutton(margins, text="Global margin", variable=self.global_on,
                                    command=self._sync_global).grid(row=row, column=0, sticky="w")
                    self.global_entry = ttk.Entry(margins, width=8, textvariable=self.global_var)
                    self.global_entry.grid(row=row, column=1, sticky="e", pady=2)
                    row += 1
                    ttk.Label(margins, style="Note.TLabel", wraplength=note_wrap, justify="left",
                              text="One margin for every board cut-out dimension below. "
                                   "Untick to set them one by one.").grid(
                                       row=row, column=0, columnspan=2, sticky="w", pady=(0, 5))
                    row += 1
                    continue
                if attr == "@fit":
                    self.fit_status = ttk.Label(margins, justify="left", wraplength=note_wrap)
                    self.fit_status.grid(row=row, column=0, columnspan=2, sticky="w",
                                         pady=(1, 3))
                    row += 1
                    continue
                if attr == "@coating":
                    ttk.Checkbutton(margins, text="Conformal coating", variable=self.coated,
                                    command=self._on_coating_toggle).grid(
                                        row=row, column=0, columnspan=2, sticky="w")
                    row += 1
                    ttk.Label(margins, style="Note.TLabel", wraplength=note_wrap, justify="left",
                              text="Coated boards: %g mm design value. IPC-2221 Table 6-1 "
                                   "column A5 allows %g mm at 31-50 V. Without coating "
                                   "the spacing is %g mm (column B2); unticking raises a "
                                   "smaller value to it."
                                   % (COATED_SPACING, IPC_A5_31_50V, UNCOATED_SPACING)).grid(
                                       row=row, column=0, columnspan=2, sticky="w", pady=(0, 4))
                    row += 1
                    continue
                ttk.Label(margins, text=labels[attr]).grid(row=row, column=0, sticky="w")
                e = ttk.Entry(margins, width=8)
                if defaults.get(attr) is not None:
                    e.insert(0, str(defaults[attr]))
                e.grid(row=row, column=1, sticky="e", pady=2)
                self.entries[attr] = e
                e.help_topic = topic
                row += 1
                note = ttk.Label(margins, text=MARGIN_HELP[attr], style="Note.TLabel",
                                 wraplength=note_wrap, justify="left")
                note.grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, 4))
                if attr in CUTOUT_FIELDS:
                    self._cutout_notes.append(note)
                if attr == "slot_radius_mm":
                    self.radius_note = note
                row += 1
        result.columnconfigure(0, weight=1)
        self.dimension_labels = {}
        row = 0
        for title, fields in (
            ("Board cutout (mm)", (("Center-hole diameter", "din_pcb"),
                                   ("Window diameter", "dout_pcb"),
                                   ("Overall width", "a_pcb"),
                                   ("Leg-slot height", "bd_pcb"),
                                   ("Leg opening", "c_pcb"),
                                   ("Corner radius", "slot_radius_mm"))),
            ("Core fit at MMC (mm)", (("Minimum core to cut-out", "core_fit_clearance_mm"),
                                      ("Target", "core_fit_target_mm"),
                                      # v7.10.1: the flat-to-arc junction as a cutter leaves it
                                      ("As routed, corner-radius cutter", "core_fit_routed_mm"))),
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
        self.canvas.mpl_connect("resize_event", self._fit_callouts)
        tabs.bind("<<NotebookTabChanged>>", self._refresh_coil_figure)
        self.maker_cb.bind("<<ComboboxSelected>>", self._flag_edit, add="+")
        cb.bind("<<ComboboxSelected>>", self._flag_edit, add="+")
        self.mat_cb.bind("<<ComboboxSelected>>", self._flag_edit, add="+")
        for field in (*self.entries.values(), self.gap_entry, self.adh_entry):
            var = tk.StringVar(master=self, value=field.get())
            field.configure(textvariable=var)
            field._edit_var = var
            var.trace_add("write", self._flag_edit)
        self.global_var.trace_add("write", self._sync_global)
        self._sync_global()
        actions = self._action_bar(page, [("Load settings…", self.load_settings_file)],
                         [("Draw coil", self.on_draw), ("Continue →", self.on_continue)])

        self.coil_status = ttk.Label(actions, text="", style="Note.TLabel")
        self.coil_status.pack(side="left", padx=5)

    def _fit_callouts(self, event=None):
        # Label positions are in model coordinates. On a short plot, retain
        # the dimension table and hide the overlapping arrow annotations.
        if self.coil_state is None or not self.annotate.get():
            return
        width, height = self.canvas.get_width_height()
        visible = min(width, height) >= 525*self.fig.dpi/100
        for label in self.ax.texts:
            label.set_visible(visible)
        self._callout_note = "" if visible else "See Dimensions for values. Enlarge for labels."
        if hasattr(self, "coil_status") and not self._coil_dirty:
            self.coil_status.configure(text=self._callout_note)

    def _flag_edit(self, *_):
        self._coil_dirty = True
        if hasattr(self, "coil_status"):
            self.coil_status.configure(text="Inputs changed. Draw coil to update.")
        self.fit_status.configure(text="Inputs changed. Draw coil to update.",
                                  foreground="#B26A00")

    @staticmethod
    def _set_entry(entry, text):
        """Replace an entry's text, including while it is disabled."""
        state = str(entry.cget("state"))
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, text)
        entry.configure(state=state)

    def _sync_global(self, *_):
        """Global margin on: the five cut-out margins show the global value and
        are locked. Off: they keep their values and become editable."""
        shared = self.global_on.get()
        for name in CUTOUT_FIELDS:
            entry = self.entries[name]
            if shared:
                entry.configure(state="normal")
                self._set_entry(entry, self.global_var.get().strip())
            entry.configure(state="disabled" if shared else "normal")
        self.global_entry.configure(state="normal" if shared else "disabled")
        for note in self._cutout_notes:      # per-dimension help only when editable
            if shared:
                note.grid_remove()
            else:
                note.grid()
        if hasattr(self, "fit_status"):
            self._flag_edit()

    def _on_coating_toggle(self):
        """Uncoated boards need the larger spacing; re-coating returns to the
        coated value only if the field still holds the uncoated one."""
        entry = self.entries["cu2cu"]
        try:
            value = float(entry.get())
        except ValueError:
            return
        if not self.coated.get() and value < UNCOATED_SPACING - 1e-9:
            self._set_entry(entry, "%g" % UNCOATED_SPACING)
        elif self.coated.get() and abs(value - UNCOATED_SPACING) < 1e-9:
            self._set_entry(entry, "%g" % COATED_SPACING)

    def _read_margins(self) -> Margins:
        fields = {name: entry.get().strip() for name, entry in self.entries.items()}
        fields["pcb2core_use_global"] = bool(self.global_on.get())
        fields["pcb2core_global"] = self.global_var.get().strip()
        fields["conformal_coated"] = bool(self.coated.get())
        return _margins_from_fields(fields)

    def _on_maker_change(self, _event=None):
        """Offer only the selected manufacturer's cores (v7.6)."""
        names = _cores_of(self.maker_var.get())
        self.core_cb.configure(values=names)
        if self.core_var.get() not in names:
            self.core_var.set(names[0])
        self._on_core_change()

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
        text, check = _core_outline_note(cname)
        self.core_note.configure(text=text, foreground="#B26A00" if check else "#5F6B7B")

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
        validate_center_gap(core, gap)
        derived = derive(core, margins)
        outline = build_outline(derived)
        self._current_mat()
        self.gap_mm, self.t_adh_um = gap, adhesive
        self.core_material = self.mat_var.get()
        return core, margins, derived, outline

    def _refresh_coil_figure(self, _event=None):
        if self.coil_state is None:
            return
        core, _, d, outline = self.coil_state
        self.ax.clear()
        render_axes(self.ax, d, outline,
                    core=core if self.show_core.get() else None,
                    annotate=self.annotate.get(), show_pcb=self.show_pcb.get())
        visuals.polish_legacy(self.fig)
        self._fit_callouts()
        self.canvas.draw()

    def on_draw(self):
        try:
            core, m, d, outline = self._compute()
        except (ValueError, ArithmeticError, AssertionError) as exc:
            self.fit_status.configure(text="Input rejected. The drawing shows the last valid geometry.",
                                      foreground="#C62828")
            self._coil_dirty = True
            self.coil_status.configure(text="Check inputs. Showing the last valid coil.")
            messagebox.showerror("Invalid parameters", str(exc)); return
        self.coil_state = (core, m, d, outline)
        self._coil_dirty = False
        self.coil_status.configure(text="")
        self._refresh_coil_figure()
        routed = ("" if d.core_fit_routed_mm is None else
                  f" As routed with an R{d.slot_radius_mm:.2f} cutter: {d.core_fit_routed_mm:.3f} mm "
                  f"at the {d.core_fit_routed_at}.")
        self.fit_status.configure(
            text=(f"Core fits: {d.core_fit_clearance_mm:.3f} mm minimum at the {d.core_fit_at}."
                  if d.core_fit_ok else
                  f"Core-to-cut-out clearance {d.core_fit_clearance_mm:.3f} mm is below the "
                  f"{d.core_fit_target_mm:.3f} mm target (at the {d.core_fit_at}).") + routed,
            foreground="#1E8E3E" if d.core_fit_ok else "#C62828")
        auto = m.slot_radius_mm is None
        small = auto and d.slot_radius_mm < MIN_ROUTED_RADIUS
        self.radius_note.configure(
            text=(f"Automatic: {d.slot_radius_mm:.2f} mm ({d.slot_radius_basis}). "
                  if auto else "")
                 + (f"That is tighter than a routed inside corner (about "
                    f"{MIN_ROUTED_RADIUS:g} mm or more). Enter the radius your "
                    "fabricator holds and read the core fit below. "
                    if small else "")
                 + MARGIN_HELP["slot_radius_mm"],
            foreground="#B26A00" if small else "#5F6B7B")
        for name, label in self.dimension_labels.items():
            value = d.r_out_win - d.r_in_win if name == "track" else getattr(d, name)
            decimals = 4 if name.startswith("core_fit_") else 3
            label.configure(text="—" if value is None else f"{value:.{decimals}f}")
        material = self._current_mat()
        modeled = resolve_A_L_nH(material, core, self.gap_mm, self.t_adh_um)
        ideal = resolve_A_L_nH(material, core, self.gap_mm, self.t_adh_um, mating="ideal")
        catalog = material.get("A_L0_nH")
        if modeled < ideal * (1 - 1e-12):
            # v7.9.1: no gap or bondline large enough to matter, so the mated
            # set is taken at the vendor's value, not at ideal mating.
            detail = (f"Assembly model    {modeled:,.0f} nH/turn² (catalog)"
                      f"\nIdeal mating    {ideal:,.0f} nH/turn²")
        else:
            detail = f"Assembly model    {modeled:,.0f} nH/turn²"
            if catalog and material.get("A_L0_source") != "estimated":
                detail += f"\nCatalog ungapped    {catalog:,.0f} nH/turn²"
        self.assembly_readout.configure(text=detail)
        return True

    def on_continue(self):
        if not self.on_draw():
            return
        self._update_winding_header()
        self._update_total()
        self.page_wind.tkraise()

    # ==================================================================
    # SETTINGS SAVE / LOAD
    # ==================================================================
    def _settings_to_dict(self) -> dict:
        """Snapshot the entered margins, the Global-margin state and the coating tick."""
        parsed = self._read_margins()
        margins = {name: getattr(parsed, name) for name in self.entries}
        try:
            shared = _number(self.global_var.get().strip(), "Global cut-out margin (mm)", 0)
        except ValueError:
            shared = GLOBAL_CUTOUT_MARGIN
        margins.update(pcb2core_use_global=bool(self.global_on.get()),
                       pcb2core_global=shared,
                       conformal_coated=parsed.conformal_coated)
        ws = []
        for prefix in ("P", "S"):
            for lbl, ent, par in self.turn_entries[prefix]:
                ws.append({"name": lbl.cget("text"),
                           "turns": int(ent.get()),
                           "parallel": int(par.get())})
        layers = layer_turns = None
        if self._pending_layers is not None:
            layers = list(self._pending_layers)
            if self._pending_layer_turns is not None:
                layer_turns = list(self._pending_layer_turns)
        elif self._built_plan_sig is not None and getattr(self, "layer_rows", None):
            layers = [wcb.get() for wcb, _, _, _ in self.layer_rows]
            layer_turns = []
            for wcb, tsb, _, _ in self.layer_rows:
                layer_turns.append(_layer_turn_number(tsb.get()))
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
        self.maker_var.set(_core_maker(coil["core"]))
        self.core_cb.configure(values=_cores_of(self.maker_var.get()))
        self.core_var.set(coil["core"])
        self._on_core_change()
        self.mat_var.set(coil["material"])
        self.gap_entry.delete(0, "end")
        self.gap_entry.insert(0, str(coil.get("gap_mm", "0")))
        self.adh_entry.delete(0, "end")
        self.adh_entry.insert(0, str(coil.get("adhesive_um", "0")))
        # Files from versions 0-2 are brought to the current margin set first.
        saved = _margin_fields_upgraded(coil["margins"], data.get("settings_version", 0))
        self.global_on.set(False)            # unlock the cut-out entries while filling
        self._sync_global()
        for a in self.entries:
            value = saved.get(a)
            self._set_entry(self.entries[a], "" if value in (None, "") else str(value))
        self.coated.set(bool(saved.get("conformal_coated", True)))
        self.global_var.set(str(saved.get("pcb2core_global", GLOBAL_CUTOUT_MARGIN)))
        self.global_on.set(bool(saved.get("pcb2core_use_global", False)))
        self._sync_global()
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
        title_row = ttk.Frame(form)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="Winding structure", style="Title.TLabel").pack(side="left")
        guide.button(title_row, "windings", full=True).pack(side="right")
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
        guide.button(right, "dielectric").grid(row=0, column=2, padx=(6, 0), sticky="e")
        for widget in (self.cu_cb2, diel, self.dielmat_cb, self.er_entry, self.tand_entry):
            widget.help_topic = "dielectric"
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
        text = (f"{self.core_var.get()}    ·    Inner radius {d.r_in_win:.3f} mm    ·    "
                f"Outer radius {d.r_out_win:.3f} mm    ·    Track {d.r_out_win - d.r_in_win:.3f} mm")
        if not d.core_fit_ok:
            text += (f"\nCore-to-cut-out clearance {d.core_fit_clearance_mm:.4f} mm "
                     f"is below the {d.core_fit_target_mm:.4f} mm target.")
        self.wind_header.configure(text=text, foreground="" if d.core_fit_ok else "#C62828")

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
        ttk.Label(self.turns_frame, text="Parallel layers/turn"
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
                text="Total copper layers = ?", foreground="#18202B")
            return
        _, _, d, _ = self.coil_state
        ok = total <= mx
        self.total_label.configure(
            text=f"Total copper layers = {total}   |   max that fit = {mx}"
                 f"   (stack {h:.3f} / budget {d.max_stack_mm:.3f} mm)",
            foreground="#1E8E3E" if ok else "#C62828")

    def _on_kind_change(self, _event=None):
        sec_on = self.kind_var.get() == "Transformer"
        self.sb_n_sec.configure(state="normal" if sec_on else "disabled")
        self.lbl_n_sec.configure(foreground="#18202B" if sec_on else "#9AA4B2")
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
        guide.button(utl, "stack").pack(side="right")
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

        placement = ttk.Frame(settings)
        placement.pack(fill="x")
        ttk.Label(placement, text="PCB placement", style="Section.TLabel").pack(side="left")
        guide.button(placement, "placement").pack(side="right")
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
        default_seq = _default_layer_assignment(plan)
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
                cur = _layer_turn_number(_tsb.get())
                if cur is None or not 1 <= cur <= turns_of[nm]:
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
                lt.append(_layer_turn_number(tsb.get()) or 0)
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
            t = _layer_turn_number(tsb.get())
            if t is None or not 1 <= t <= turns_of[nm]:
                gl.configure(text="turn ?", foreground="#C62828")
                continue
            b = seen_wt.get((nm, t), 0) + 1
            seen_wt[(nm, t)] = b
            p = par[nm]
            over = b > p
            gl.configure(
                text=(f"turn {t}, par {b}/{p}" if p > 1 else f"turn {t}"),
                foreground="#C62828" if over else "")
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
                foreground="#1E8E3E" if ok else "#C62828")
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
        visuals.polish_legacy(self.stack_fig)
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
        tabs, figfrm = self._side_layout(page, "Design review", width=315,
                                         clearance=meta)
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
                         ("AC resistance", self.show_acr),
                         ("Elmer 2D · ring analysis", self.show_elmer),
                         ("Elmer 3D · core & rings", self.show_elmer3d),
                         ("Elmer 3D · routed PCB", self.show_elmer_pcb),
                         ("V3z · ER23 comparison", self.show_v3z),
                         ("Capacitances", self.show_caps),
                         ("Coupling / inductance matrix", self.show_coupling),
                         ("Operating point", self.show_op),
                         ("Harmonics & RLC", self.show_frequency)):
            ttk.Button(analysis, text=txt, command=cmd).pack(fill="x", pady=2)
        ttk.Separator(analysis).pack(fill="x", pady=10)
        via_header = ttk.Frame(analysis)
        via_header.pack(fill="x")
        ttk.Label(via_header, text="Via geometry", style="Section.TLabel").pack(side="left")
        guide.button(via_header, "via").pack(side="right")
        angles = ", ".join(f"{n}  {a:.1f}°" for n, a in meta["axes_deg"].items())
        lo, hi = meta["slot_free_arc_deg"]
        note = meta["axis_info"].get("secondary", {}).get("reason")
        details = f"Axes   {angles}\nChain pitch   {2 * via_pitch_deg(d):.2f}°\nBoard arc   {lo:.1f}° to {hi:.1f}°"
        if note:
            details += f"\nAxis fit   {note}"
        ttk.Label(analysis, text=details, style="Note.TLabel", justify="left",
                  wraplength=244).pack(anchor="w", pady=(4, 0))

        ttk.Label(exports, text="PCB artwork", style="Section.TLabel").pack(anchor="w", pady=(4, 6))
        ttk.Checkbutton(exports, text="Expose winding terminals for soldering",
                        variable=self.expose_winding_terminals).pack(anchor="w", pady=(0, 2))
        ttk.Button(exports, text="KiCad board", command=self.export_kicad_file).pack(fill="x", pady=2)
        ttk.Button(exports, text="DXF drawing", command=self.export_dxf_file).pack(fill="x", pady=2)
        for label, actions in (("Ansys scripts", (("Maxwell magnetostatic", self.export_maxwell_file),
                                        ("Q3D Extractor", self.export_q3d_file),
                                        ("Read Q3D layer matrix", self.show_q3d_layers),
                                        ("Maxwell Eddy Current (3 scripts)", self.export_eddy_comparison),
                                        ("Maxwell foil circuit…", lambda: FoilExport(self).choose(self)),
                                        ("Compare foil currents…", lambda: compare_file(self)),
                                        ("Maxwell winding model (single script)", self.export_eddy_file))),
                               ("Circuit simulation", (("LTspice schematic",
                                                        self.export_ltspice_folder),))):
            ttk.Label(exports, text=label, style="Section.TLabel").pack(anchor="w", pady=(4, 6))
            for txt, cmd in actions:
                ttk.Button(exports, text=txt, command=cmd).pack(fill="x", pady=2)
        if not hasattr(self, "dark_stage"):
            self.dark_stage = tk.BooleanVar(value=False)
        self.fig3d = Figure(figsize=(9, 6.4), dpi=100)
        self.canvas3d = self._plot_widget(self.fig3d, figfrm)
        self._draw_assembly()
        bar = self._action_bar(page, [("← Back", self.page_stack.tkraise)],
                               [("Save settings…", self.save_settings_file)])
        ttk.Checkbutton(bar, text="Dark stage", variable=self.dark_stage,
                        command=self._draw_assembly).pack(side="left", padx=(10, 0))

    def _draw_assembly(self):
        """Exploded assembly of the confirmed design, on the light or dark stage."""
        core, _, d, _ = self.coil_state
        plan, stk = self.winding_plan, self.stackup
        shown = getattr(self.fig3d, "_pm_assembly", None)
        view = (shown["axes"].azim, shown["axes"].elev) if shown else visuals.ASSEMBLY_VIEW
        spec = "  ·  ".join(f"{w.name} {w.turns} T" +
                             (f" × {w.parallel} parallel" if w.parallel > 1 else "")
                             for w in plan.windings)
        count = len(stk.layer_windings)
        palette = visuals.DARK if self.dark_stage.get() else visuals.LIGHT
        visuals.figure_assembly(
            self.fig3d, d, plan, stk, core, winding_colors(plan), palette,
            title=f"{plan.kind.title()}  ·  {self.core_var.get()}",
            subtitle=f"{spec}  ·  {count} layer{'' if count == 1 else 's'}", view=view)
        self.ax3d = self.fig3d._pm_assembly["axes"]
        self.canvas3d.get_tk_widget().configure(background=palette["stage"])
        self.canvas3d.draw()

    def _param_dialog(self, title: str, fields: list, note=None,
                      accept_label: str = None):
        if accept_label:
            return ask_export(self, title, fields, note, accept_label=accept_label)
        return ask_export(self, title, fields, note)

    def export_ltspice_folder(self):
        """v7.7: the lumped equivalent circuit as an LTspice folder."""
        from functools import partial
        from planar_magnetics_inductance import field_choices
        from planar_magnetics_inductance_ui import STATIC, field_fields, run_field

        plan = self.winding_plan
        sources = {STATIC: None, **field_choices(self.t_adh_um)}
        suggested = ltspice_name("%s_%s" % (self.core_var.get().split("/")[0],
                                           "_".join("%dT" % w.turns for w in plan.windings)))
        forms = {"separate inductors": "inductors", "coupling factors": "coupling"}
        cap_forms = {"energy network": "network", "lumped at the terminals": "lumped"}
        fields = [("name", "Part name", suggested, "text"),
                  ("temp", "Copper temperature (°C)", "%g" % self.default_temp_C, None)]
        fields.extend(field_fields(sources, self.default_f_khz))
        if len(plan.windings) > 1:
            fields.append(("leak", "Static leakage as", "separate inductors", list(forms)))
            fields.append(("cap", "Capacitance as", "energy network", list(cap_forms)))
        prm = self._param_dialog(
            "LTspice export - parameters", fields,
            note="Static window energy omits gap fringing and tab inductance. Field models "
                 "use L and coupling factors at one frequency and ideal device terminals. "
                 "Frequency and mesh apply only to field models. DC resistance only. "
                 "No external leads, core loss or dielectric loss. Gap %.3f mm, bondline %g µm."
                 % (self.gap_mm, self.t_adh_um) +
                 (" Bonded Coupled foil is unavailable pending validation." if self.t_adh_um else ""),
            accept_label="Choose location…")
        if not prm:
            return
        name = ltspice_name(prm["name"])
        where = filedialog.askdirectory(
            title="Choose where to create the %s folder" % name, mustexist=True, parent=self)
        if not where:
            return
        folder = os.path.normpath(os.path.join(where, name))
        if os.path.isdir(folder) and os.listdir(folder) and not messagebox.askyesno(
                "LTspice export", "%s already exists.\n\nReplace the LTspice files in it?"
                % folder, parent=self):
            return
        core, _, d, _ = self.coil_state
        try:
            solver = sources[prm.get("inductance", STATIC)]
            write = partial(
                export_ltspice, folder, d, plan, self.stackup, core=core, mat=self._current_mat(),
                field_solver=solver, field_mesh=prm.get("field_mesh", "Standard").lower(),
                field_f_hz=float(prm["field_f"])*1e3 if solver else None,
                material_grade=self.core_material, gap_mm=self.gap_mm,
                t_adh_um=self.t_adh_um, temp_C=float(prm["temp"]), name=name,
                leakage=forms.get(prm.get("leak"), "inductors"),
                capacitance=cap_forms.get(prm.get("cap"), "network"),
                core_name=self.core_var.get(),
                pcb_bottom_clearance_mm=self.pcb_c_bot_mm)
            result = run_field(self, write) if solver else write()
        except (ValueError, OSError, ArithmeticError, RuntimeError, ImportError, MemoryError) as exc:
            messagebox.showerror("LTspice export failed", str(exc) or "Insufficient memory.", parent=self)
            return
        model = result["model"]
        switched = ""
        if model.get("field"):
            switched = ("\n\nDevice inductance frozen at %g kHz. See README.txt for the "
                        "AC short-circuit comparison. The circuit retains DC resistance."
                        % (model["field"]["f_hz"] / 1e3))
        elif model["requested_form"] == "inductors" and model["form"] == "coupling":
            if model.get("leakage_fallback"):
                # v7.10.1: three windings whose leakage star is not passive here
                switched = ("\n\nThe leakage star of this stack is not passive at this inductance, "
                            "so the window-field energy matrix is used and the leakage is carried "
                            "by coupling factors instead of separate inductors.")
            elif model.get("leakage_form") == "matrix":
                # v7.9.1: four windings have six pair leakages, more than four inductors hold
                switched = ("\n\n%d windings have more pair leakages than one inductor per "
                            "winding can hold, so the leakage is carried by coupling factors "
                            "instead of separate inductors." % len(model["names"]))
            else:
                switched = ("\n\nThe leakage star of this stack has a negative leg (%s), so the "
                            "leakage is carried by coupling factors instead of separate inductors."
                            % ", ".join(model["negative_star"]))
        messagebox.showinfo(
            "LTspice folder exported",
            "Wrote %d files to\n%s\n\nOpen %s_tb.asc in LTspice and run it. %s.asc is the "
            "equivalent circuit and %s.asy is its symbol for your own schematics.%s"
            % (len(result["files"]), folder, name, name, name, switched), parent=self)

    def export_eddy_comparison(self):
        plan = self.winding_plan
        note = ("These settings apply to all three models. The first two use the PCB windings "
                "with jumpers or boundary leads. The third uses closed foil rings.")
        if plan.of_role("secondary"):
            note += " Secondary currents for the loss comparison balance the primary ampere-turns."
        prm = self._param_dialog(
            "Maxwell Eddy Current comparison",
            [("f", "Solve frequency (kHz)", "%g" % self.default_f_khz, None),
             ("temp", "Copper temperature (°C)", "%g" % self.default_temp_C, None),
             ("I_pri", "Current per primary (A peak)", "1.0", None)],
            note=note, accept_label="Choose folder…")
        if not prm:
            return
        folder = filedialog.askdirectory(title="Choose a folder for the three Eddy Current scripts",
                                        parent=self, mustexist=True)
        if not folder:
            return
        core, _, d, _ = self.coil_state
        options = dict(core=core, mat=self._current_mat(), material_grade=self.core_material,
                       gap_mm=self.gap_mm, t_adh_um=self.t_adh_um,
                       pcb_bottom_clearance_mm=self.pcb_c_bot_mm, temp_C=float(prm["temp"]),
                       f_hz=float(prm["f"]) * 1e3, I_primary_A=float(prm["I_pri"]))
        try:
            try:
                paths = export_maxwell_eddy_comparison(folder, d, plan, self.stackup, **options)
            except FileExistsError as exc:
                replace = messagebox.askyesno("Replace Eddy Current scripts?",
                                              f"{exc}\n\nReplace the existing comparison scripts in this folder?",
                                              parent=self)
                if not replace:
                    return
                paths = export_maxwell_eddy_comparison(folder, d, plan, self.stackup,
                                                       overwrite=True, **options)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Eddy Current export failed", str(exc), parent=self)
            return
        scripts = "\n".join(os.path.basename(paths[mode]) for mode in ("jumper", "boundary", "rings"))
        messagebox.showinfo("Eddy Current scripts exported",
                            f"Saved in {folder}\n\n{scripts}\n\n"
                            "In AEDT, use Tools → Run Script for each model, then Analyze.",
                            parent=self)

    def export_eddy_file(self):
        primaries = self.winding_plan.of_role("primary")
        secondaries = self.winding_plan.of_role("secondary")
        drives = ["current"] if len(primaries) > 1 else ["voltage", "current"]
        names = [w.name for w in self.winding_plan.windings]
        pairs = {f"{a} → {b}": (a, b) for a in names for b in names if a != b}
        fields = [("terminals", "Winding terminals", EDDY_TERMINALS[0], EDDY_TERMINALS),
                  ("pad_contacts", "Contact geometry", EDDY_PAD_CONTACTS[0], EDDY_PAD_CONTACTS),
                  ("f", "Solve frequency (kHz)", "%g" % self.default_f_khz, None),
                  ("temp", "Solution temperature (°C)", "%g" % self.default_temp_C, None),
                  ("drive", "Excitation", drives[0], drives)]
        if "voltage" in drives:
            fields.append(("V_in", "Primary voltage (V peak)", "20.0", None))
            if secondaries:
                fields.append(("I_load", "Load current per secondary (A peak)", "5.0", None))
        fields.extend([("I_pri", "Current per primary (A peak)", "1.0", None),
                       ("s0", "Sweep start (kHz)", "50", None),
                       ("s1", "Sweep stop (kHz)", "950", None),
                       ("ds", "Sweep step (kHz)", "100", None)])
        if pairs:
            default_pair = (f"{primaries[0].name} → {secondaries[0].name}" if secondaries
                            else next(iter(pairs)))
            fields.extend([("short_pair", "Direct short: driven → shorted", default_pair, tuple(pairs)),
                           ("I_short", "Direct-short drive (A peak)", "1.0", None)])
        note = ("Voltage drive solves current with a resistive load on each secondary. "
                "Current drive imposes balanced ampere-turns."
                if secondaries and "voltage" in drives else
                "Current drive applies the same peak current to each primary."
                if len(primaries) > 1 else
                "Choose the sinusoidal voltage or current applied to this winding.")
        result_note = ("Extracts the winding matrix, then drives one winding while shorting another at its pads."
                       if pairs else "Extracts the single-winding matrix at the selected frequency.")
        where = f" Gap {self.gap_mm:.3f} mm, bondline {self.t_adh_um:g} µm."
        prm = self._param_dialog("Maxwell Eddy Current export - parameters", fields,
                                 note={EDDY_TERMINALS[0]: note + where,
                                       EDDY_TERMINALS[1]: result_note + " Requires Maxwell and HFSS 3D Layout "
                                       "in AEDT 2025 R2 or later." + where,
                                       EDDY_TERMINALS[2]: result_note + " Uses settled sinusoidal cycles in Maxwell "
                                       "Transient A-Phi with HFSS 3D Layout, AEDT 2024 R2 or later." + where})
        if not prm:
            return
        try:
            f_khz = float(prm["f"])
            tC = float(prm["temp"])
            if not -75 <= tC <= 250:
                raise ValueError("solution temperature out of range")
            terminals = prm.get("terminals", EDDY_TERMINALS[0])
            pad_ports = terminals in EDDY_TERMINALS[1:]
            transient = terminals == EDDY_TERMINALS[2]
            if pad_ports:
                options = dict(terminal_mode="transient_pad_port" if transient else "pad_port",
                               short_pair=pairs.get(prm.get("short_pair")),
                               match_jumper_barrels=prm["pad_contacts"] == EDDY_PAD_CONTACTS[1],
                               I_primary_A=float(prm.get("I_short", 1.0)))
            else:
                s0, s1 = float(prm["s0"]), float(prm["s1"])
                if s1 < s0:
                    raise ValueError("Sweep stop must equal or exceed the start frequency")
                options = dict(drive=prm["drive"], I_primary_A=float(prm["I_pri"]),
                               V_in_V=float(prm.get("V_in", 20.0)), I_load_A=float(prm.get("I_load", 5.0)),
                               sweep_start_hz=s0 * 1e3, sweep_stop_hz=s1 * 1e3,
                               sweep_step_hz=float(prm["ds"]) * 1e3)
        except ValueError as exc:
            messagebox.showerror("Eddy export", str(exc)); return
        path = filedialog.asksaveasfilename(
            title="Export jumper-free pad-port script" if pad_ports else "Export Maxwell Eddy Current script",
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
                temp_C=tC, pcb_bottom_clearance_mm=self.pcb_c_bot_mm, **options)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Eddy export failed", str(exc)); return
        if transient:
            instructions = ("Run the script in AEDT 2024 R2 or later using Tools → Run Script. "
                            "It builds a Maxwell Transient A-Phi design and measures the winding "
                            "response at the selected frequency.")
        elif pad_ports:
            instructions = ("Run the script in AEDT 2025 R2 or later using Tools → Run Script. "
                            "The device contacts are at the winding terminal pads.")
        else:
            instructions = ("Run the script in AEDT using Tools → Run Script, then Analyze. "
                            "The design uses %s drive. Per-winding copper loss and the R/L matrix "
                            "are available after the solve." % prm["drive"])
        messagebox.showinfo("Maxwell script exported", f"Wrote {path}\n\n{instructions}", parent=self)

    def export_q3d_file(self):
        prm = self._param_dialog(
            "Q3D export - parameters",
            [("f", "Adaptive frequency (kHz)",
              "%g" % self.default_f_khz, None),
             ("temp", "Solution temperature (C)",
              "%g" % self.default_temp_C, None),
             ("margin", "PCB margin beyond cutout (mm)", "1.5", None),
             ("inc", "Include core", "yes", ["yes", "no"]),
             ("sigma", "Core conductivity (S/m, 0 = insulating)", "0",
              None),
             ("nets", "Nets", Q3D_NETS[0], list(Q3D_NETS))],
            note="gap %.3f mm, adhesive %g um and PCB placement come "
                 "from the earlier screens. One net per layer writes the "
                 "capacitance-only build: every copper layer is its own net, "
                 "the via barrels are cut between layers and the core is a "
                 "conductor. Its matrix is read back with Read Q3D layer matrix."
                 % (self.gap_mm, self.t_adh_um))
        if not prm:
            return
        by_layer = prm["nets"] == Q3D_NETS[1]
        try:
            f_khz = float(prm["f"]); margin = float(prm["margin"])
            sigma = float(prm["sigma"])
            tC = float(prm["temp"])
            if f_khz <= 0 or margin < 0 or sigma < 0:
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
                              pcb_margin=margin,
                              core=core, gap_mm=self.gap_mm,
                              adaptive_freq_hz=f_khz * 1e3,
                              include_core=(prm["inc"] == "yes"),
                              mat=self._current_mat(),
                              t_adh_um=self.t_adh_um,
                              material_grade=self.core_material,
                              core_conductivity_S_m=sigma,
                              temp_C=tC,
                              pcb_bottom_clearance_mm=self.pcb_c_bot_mm,
                              **({"layers_as_nets": True} if by_layer else {}))
        except (ValueError, OSError) as exc:
            messagebox.showerror("Q3D export failed", str(exc)); return
        if by_layer:
            layers = sum(name != BLANK_LAYER for name in self.stackup.layer_windings)
            # the halves meet at the outer legs unless a bondline holds them apart
            halves = 0 if prm["inc"] != "yes" else 2 if self.t_adh_um > 0 else 1
            core_note = {0: "", 1: ", plus one for the core (its halves touch)",
                         2: ", plus CORE_TOP and CORE_BOT (the bondline separates them)"}[halves]
            messagebox.showinfo(
                "Q3D script exported",
                f"Wrote {path}\nToolkit estimate of the same matrix: "
                + os.path.splitext(path)[0] + "_expected_layer_matrix.txt\n\n"
                "Run the script in AEDT using Tools → Run Script. The net list should show "
                f"{layers + halves} nets: one for each of the {layers} copper layers"
                + core_note + ". Fewer copper nets means two layers still touch. Solve, "
                "then export the capacitance matrix from Results → Solution Data → Matrix → "
                "Export Matrix and open it with Read Q3D layer matrix on this tab.",
                parent=self)
            return
        report = "\nThis export has no companion matrix reference."
        if len(self.winding_plan.windings) >= 2 and self._current_mat() is not None:
            report = "\nAnalytic reference: " + os.path.splitext(path)[0] + "_expected_matrices.txt"
        messagebox.showinfo(
            "Q3D script exported",
            f"Wrote {path}{report}\n\nRun the script in AEDT using Tools → Run Script. "
            "Review the identified nets and terminals, then solve the RL and capacitance setup. "
            + ("The generated ferrite material uses relative permittivity 1. Enter measured "
               "dielectric properties in AEDT for a winding-to-core capacitance study."
               if prm["inc"] == "yes" else "The model excludes the ferrite core."),
            parent=self)

    def export_kicad_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".kicad_pcb",
            filetypes=[("KiCad board", "*.kicad_pcb")], parent=self)
        if not path:
            return
        _, _, d, _ = self.coil_state
        try:
            had_project = os.path.exists(os.path.splitext(path)[0] + ".kicad_pro")
            expose = self.expose_winding_terminals.get()
            export_kicad(path, d, self.winding_plan, self.stackup, expose_winding_terminals=expose)
            mask_note = ("The solder mask exposes the IN and OUT terminal pads on both faces."
                         if expose else "The solder mask covers the winding terminal pads.")
            messagebox.showinfo(
                "KiCad export",
                "Board written in KiCad v8 format. Each winding has numbered "
                f"IN and OUT terminal pads. {mask_note}\n\n"
                "Refill the zones and review DRC before plotting.\n\n"
                + self._kicad_rule_note(d, had_project)
                + kicad_stack_note(len(self.stackup.layer_windings)),
                parent=self)
        except Exception as e:
            messagebox.showerror("KiCad export", str(e), parent=self)

    def _kicad_rule_note(self, d, had_project):
        """v7.10.1: what a zone refill needs, and whether the project file carries it."""
        rules = kicad_design_rules(d, self.winding_plan, self.stackup)
        value = rules["min_copper_edge_clearance_mm"]
        if had_project:
            return ("A project file of this name was already there and was left as it is. Before "
                    "a zone refill set Board Setup > Constraints > copper to edge clearance to "
                    "%.3f mm: the copper is drawn %.3f mm from its cut-outs, and KiCad's default "
                    "of 0.5 mm takes copper off every winding.\n\n" % (value, rules["as_drawn_mm"]))
        return ("A project file of the same name was written beside it with the copper to edge "
                "clearance of this artwork, %.3f mm (as drawn %.3f mm). Keep the two files "
                "together: under KiCad's default of 0.5 mm a zone refill takes copper off every "
                "winding.\n\n" % (value, rules["as_drawn_mm"]))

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
            [("margin", "PCB margin beyond cutout (mm)", "1.5", None)],
            note="gap %.3f mm, adhesive %g um and PCB placement come "
                 "from the earlier screens."
                 % (self.gap_mm, self.t_adh_um))
        if not prm:
            return
        try:
            margin = float(prm["margin"])
            if margin < 0:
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
                                  pcb_margin=margin,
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

    def _analysis_window(self, kind, title, fields, render, present=None,
                         summarize=None, views=None, background=None):
        spec = " / ".join(f"{w.name} {w.turns}T × {w.parallel}p"
                          for w in self.winding_plan.windings)
        context = (f"{self.core_var.get()}   ·   {self.core_material}"
                   f"   ·   {self.stackup.cu_weight}   ·   {spec}")
        window = AnalysisWindow(self, kind, title, context, fields, render,
                                present=present, summarize=summarize, views=views, background=background)
        if kind == "acr":
            window.maxwell_page.add_foil_actions(FoilExport(self), compare_file)
        return window

    @staticmethod
    def _report_curves(report, axis_index):
        """Sweep curves already computed for the toolkit's report figure."""
        axes = report.axes
        if axis_index >= len(axes):
            return []
        return [(line.get_xdata(), line.get_ydata()) for line in axes[axis_index].lines
                if len(line.get_xdata()) > 5]

    def show_dcr(self):
        _, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)

        def present(fig, result, p, _report, view="current"):
            # the unit sheet solution is cached by the toolkit: no second solve
            _, fields = turn_dcr_fdm(d, stack.cu_weight, p["t"], return_fields=True)
            visuals.figure_dcr(fig, fields, result, d, plan, colors, stack.cu_weight,
                               turn_dcr_analytic(d, stack.cu_weight, p["t"]), view=view)

        return self._analysis_window(
            "dcr", "DC resistance",
            [("t", "Copper temp (°C)", f"{self.default_temp_C:g}")],
            lambda fig, p: render_dcr_fig(fig, d, plan, stack, temp_C=p["t"]),
            present, lambda result, p: visuals.summarize_dcr(
                result, plan, colors, turn_dcr_analytic(d, stack.cu_weight, p["t"])),
            views=(("current", "Current density"), ("potential", "Potential")))

    def show_elmer(self):
        from planar_magnetics_elmer_ui import ElmerWindow
        return self._open_elmer(ElmerWindow)

    def show_elmer3d(self):
        from planar_magnetics_elmer3d_ui import Elmer3DWindow
        return self._open_elmer(Elmer3DWindow)

    def show_elmer_pcb(self):
        from planar_magnetics_elmer_pcb_ui import ElmerPCBWindow
        return self._open_elmer(ElmerPCBWindow)

    def show_v3z(self):
        from planar_magnetics_v3z_ui import V3zWindow
        try:
            return self._open_elmer(V3zWindow)
        except (OSError, ValueError, ArithmeticError) as exc:
            messagebox.showwarning("V3z comparison unavailable", str(exc), parent=self)

    def _open_elmer(self, window):
        from copy import deepcopy
        core, _, geometry, _ = self.coil_state
        inputs = deepcopy(dict(d=geometry, plan=self.winding_plan, stack=self.stackup,
                               core=core, mat=self._current_mat(), gap_mm=self.gap_mm,
                               t_adh_um=self.t_adh_um, pcb_bottom_clearance_mm=self.pcb_c_bot_mm))
        context = f"{self.core_var.get()}   ·   {self.core_material}   ·   {self.stackup.cu_weight}"
        return window(self, inputs, context, self.default_f_khz, self.default_temp_C)

    def show_acr(self):
        from planar_magnetics_fixture import closure_resistances, shorted_copper_comparison
        from planar_magnetics_toolkit import (ac_resistance_matrix, acr_field_result, assemble_stack3d,
                                             shorted_winding_impedance, stackup_field_profile)

        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)
        # The coupled thickness solve is offered at the selected frequency only.
        choices = {}
        for key in ("coupled", "plated", "2d", "horseshoe", "layers"):
            if key == "plated" and d.via_drill_mm is None:
                continue
            label = visuals.AC_FIELD_MODELS[key]
            choices[label] = key
            if key not in ("coupled", "plated"):
                choices[label + " + sweep"] = key
        models = (*choices, "1D layers")
        fields = [("solver", "Winding-loss model", models[0], models),
                  ("f", "Frequency (kHz)", f"{self.default_f_khz:g}"),
                  ("t", "Copper temp (°C)", f"{self.default_temp_C:g}")]
        fields += [("I " + w.name, f"{w.name} current (A)", None) for w in plan.windings]
        fields.append(("mesh", "Field mesh", "Standard", ("Standard", "Fine")))
        names = [w.name for w in plan.windings]
        port_pairs = {f"{a} → {b}": (a, b) for a in names for b in names if a != b}
        views = [("losses", "Winding losses"), ("matrix", "R matrix"), ("stack", "Stackup"),
                 ("regions", "Foil regions")]
        if port_pairs:
            default_pair = next(iter(port_pairs))
            if plan.kind == "transformer":
                default_pair = f"{plan.of_role('primary')[0].name} → {plan.of_role('secondary')[0].name}"
            fields.append(("ports", "Driven → shorted", default_pair, tuple(port_pairs)))
            views.append(("short", "Short circuit"))
        where = dict(gap_mm=self.gap_mm, t_adh_um=self.t_adh_um, mat=self._current_mat(),
                     pcb_bottom_clearance_mm=self.pcb_c_bot_mm)

        # Reference selection happens after solving. It never supplies a coefficient
        # or a drive to the field calculation.
        from planar_magnetics_references import saved_reference
        from planar_magnetics_terminals import build_terminals
        geometry = {key: where[key] for key in ("gap_mm", "t_adh_um", "pcb_bottom_clearance_mm")}
        sample = saved_reference(d, plan, stack, core, where["mat"], **geometry,
                                 f_hz=500e3, temp_C=100.)

        def attach_comparison(result, p, terminals):
            result["terminals"] = terminals
            result["benchmark_design"] = bool(sample)
            result["maxwell"] = sample if p["f"] == 500 and p["t"] == 100 else {}
            return result

        def currents(p):
            if p["f"] <= 0:
                raise ValueError("Frequency must be positive.")
            entered = {w.name: p["I " + w.name] for w in plan.windings}
            given = [value is not None for value in entered.values()]
            if any(given) and not all(given):
                raise ValueError("Enter a signed RMS current for every winding, or leave them "
                                 "all blank for the balanced set.")
            if all(given) and not any(entered.values()):
                raise ValueError("At least one winding needs a current. Leave the current "
                                 "fields blank for the %s." % (
                                     "balanced set" if len(plan.windings) > 1 else "1 A reference"))
            return entered if all(given) else None

        def render(fig, p):
            result = render_acr_fig(fig, d, plan, stack, f_hz=p["f"] * 1e3, temp_C=p["t"],
                                    core=core, winding_currents=currents(p), solver="1d", **where)
            return attach_comparison(result, p, build_terminals(result["matrix"], d, plan, stack,
                                                                  core, **geometry))

        # Geometry, port directions and material belong to this one design window.
        # A different drive uses the same unit-current bases at each frequency.
        @lru_cache(maxsize=1)
        def fixture_geometry():
            try:
                return assemble_stack3d(d, plan, stack)[2], ""
            except ValueError as exc:
                return None, str(exc)

        @lru_cache(maxsize=32)
        def field_matrix(f_hz, temp, solver, mesh):
            try:
                return ac_resistance_matrix(d, plan, stack, f_hz, temp, core=core, solver=solver, mesh=mesh,
                                            include_top_feed=fixture_geometry()[0] is not None, **where)
            except ModuleNotFoundError as exc:
                if (exc.name or "").split(".")[0] == "scipy":
                    raise ImportError("The selected field solver requires SciPy. Install scipy in the "
                                      "Studio Python environment or select 1D foil network.") from exc
                raise

        @lru_cache(maxsize=4)
        def terminal_matrices(freq, temp, solver, mesh):
            return build_terminals(field_matrix(freq, temp, solver, mesh), d, plan, stack,
                                   core, **geometry)

        def background(p):
            if p["solver"] == "1D layers":
                return None
            drive = currents(p)
            freq, temp = p["f"] * 1e3, p["t"]
            solver = choices[p["solver"]]
            mesh = "standard" if solver == "layers" else p.get("mesh", "Standard").lower()
            pair = port_pairs.get(p.get("ports"))

            def solve(stopped):
                matrix = field_matrix(freq, temp, solver, mesh)
                if stopped.is_set():
                    return
                res = acr_field_result(d, plan, stack, freq, temp, core=core,
                                       winding_currents=drive, matrix=matrix,
                                       **where)
                res["stack_profile"] = stackup_field_profile(matrix, res["drive"]["currents"])
                if pair:
                    res["short_ports"] = pair
                    res["short"] = shorted_winding_impedance(matrix, *pair)
                    meta, problem = fixture_geometry()
                    if meta is not None:
                        closures = closure_resistances(d, plan, meta, freq, temp,
                                                       resolve_edges=solver in ("coupled", "plated"))
                        top = matrix["maxwell_top_board"]
                        comparison = shorted_copper_comparison(top, *pair, closures)
                        res["fixture_short"] = comparison
                        profile = stackup_field_profile(top, comparison["short"]["currents"])
                        per_winding = comparison["loss"]["windings"]
                        for name in per_winding:
                            per_winding[name]["P_foil_W"] = 0.0
                        for foil in profile["foils"]:
                            name = stack.layer_windings[foil["layer"] - 1]
                            per_winding[name]["P_foil_W"] += foil["P_W"]
                        res["fixture_profile"] = profile
                    else:
                        res["fixture_unavailable"] = problem
                if p["solver"].endswith("+ sweep"):
                    steps = 24 if solver == "layers" else 8
                    freqs = sorted({freq, *(10 ** (4 + 3 * i / steps) for i in range(steps + 1))})
                    curves = {w.name: [] if res["windings"][w.name]["Fr_eff"] is not None
                              else None for w in plan.windings}
                    shorts = []
                    fixture_curve = []
                    for f in freqs:
                        if stopped.is_set():
                            return
                        point_matrix = matrix if f == freq else field_matrix(f, temp, solver, mesh)
                        point = res if f == freq else acr_field_result(
                            d, plan, stack, f, temp, core=core, winding_currents=drive,
                            matrix=point_matrix, **where)
                        for name, curve in curves.items():
                            if curve is not None:
                                curve.append(point["windings"][name]["Fr_eff"])
                        if pair:
                            shorts.append(res["short"] if f == freq
                                          else shorted_winding_impedance(point_matrix, *pair))
                            if "fixture_short" in res:
                                if f == freq:
                                    fixture = res["fixture_short"]
                                else:
                                    fixture = shorted_copper_comparison(
                                        point_matrix["maxwell_top_board"], *pair,
                                        closure_resistances(d, plan, meta, f, temp))
                                fixture_curve.append(fixture["short"]["R_ohm"])
                    res["sweep"] = {"f_hz": freqs, "Fr_eff": curves}
                    if pair:
                        res["short_sweep"] = list(zip(freqs, shorts))
                        if fixture_curve:
                            res["fixture_R_sweep"] = fixture_curve
                if stopped.is_set():
                    return
                return attach_comparison(res, p, terminal_matrices(freq, temp, solver, mesh))
            return solve

        def present(fig, result, p, _report, view="losses"):
            sweep = result.get("sweep")
            curves = (sweep["f_hz"], sweep["Fr_eff"]) if sweep else None
            visuals.figure_acr(fig, result, curves, plan, stack, colors, view=view)

        return self._analysis_window(
            "acr", "AC resistance", fields, render, present,
            lambda result, p: visuals.summarize_acr(result, plan, colors, stack.cu_weight),
            views=views, background=background)

    def show_caps(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)
        # v7.9.1: the layers with one layer between them and the path through
        # the floating core are part of the estimate; the plates alone remain
        # available for comparison with earlier versions.
        models = ("plates, far layers and core", "adjacent plates only")
        bottom, bond = self.pcb_c_bot_mm, self.t_adh_um

        def render(fig, p):
            if p["f"] <= 0:
                raise ValueError("Frequency must be positive.")
            result = render_cap_fig(fig, d, plan, stack, f_hz=p["f"] * 1e3,
                                    core=core if p["model"] == models[0] else None,
                                    pcb_bottom_clearance_mm=bottom, t_adh_um=bond)
            result["has_barrier"] = bool(plan.of_role("secondary"))
            return result

        return self._analysis_window(
            "cap", "Winding capacitance",
            [("f", "Loss analysis (kHz)", f"{self.default_f_khz:g}"),
             ("model", "Capacitance from", models[0], models)], render,
            lambda fig, result, p, _report: visuals.figure_cap(fig, result, plan, stack, colors),
            lambda result, p: visuals.summarize_cap(result, plan, colors))

    def show_coupling(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)
        grade, mat = self.core_material, self._current_mat()
        gap, bond = self.gap_mm, self.t_adh_um

        def render(fig, _):
            result = render_coupling_fig(fig, d, plan, stack, grade, mat,
                                         gap, core=core, t_adh_um=bond)
            result["catalog_A_L0_nH"] = mat.get("A_L0_nH")
            result["primary_name"] = next(w.name for w in plan.windings if w.role == "primary")
            return result

        def present(fig, result, _p, report):
            inductance = self._report_curves(report, 0)
            coupling = self._report_curves(report, 1)
            visuals.figure_coupling(fig, result, inductance[0] if inductance else None,
                                    coupling[0] if coupling else None, gap, colors)

        from functools import partial
        from planar_magnetics_inductance_ui import show_field
        window = self._analysis_window(
            "coupling", "Inductance and coupling", [], render, present,
            lambda result, _p: visuals.summarize_coupling(result, plan, colors))
        # Bind the comparison to the design that opened this modeless viewer.
        compare = partial(show_field, window, d, plan, stack, core, mat, gap_mm=gap,
                          t_adh_um=bond, pcb_bottom_clearance_mm=self.pcb_c_bot_mm,
                          f_khz=self.default_f_khz, temp_C=self.default_temp_C)
        window.field_button = ttk.Button(window.copy_button.master, text="Field model…", command=compare)
        window.field_button.pack(side="right", before=window.status_label, padx=5)
        return window

    def show_frequency(self):
        from planar_magnetics_frequency import FrequencyStudy
        from planar_magnetics_frequency_ui import FrequencyWindow
        core, _, d, _ = self.coil_state
        study = FrequencyStudy(d, self.winding_plan, self.stackup, core, self._current_mat(),
                               gap_mm=self.gap_mm, t_adh_um=self.t_adh_um,
                               pcb_bottom_clearance_mm=self.pcb_c_bot_mm)
        turns = " / ".join(f"{w.name} {w.turns}T × {w.parallel}p" for w in study.plan.windings)
        context = (f"{core.name}   ·   {self.core_material}   ·   {self.stackup.cu_weight}"
                   f"   ·   {turns}   ·   gap {self.gap_mm:g} mm")
        return FrequencyWindow(self, study, context, study.defaults(self.default_f_khz, self.default_temp_C))

    def show_op(self):
        core, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)
        grade, mat = self.core_material, self._current_mat()
        gap, bond = self.gap_mm, self.t_adh_um
        from planar_magnetics_frequency import FrequencyStudy, MODELS, SHAPES
        from planar_magnetics_op_field import PREVIEW, RAMP_FIELD, solve_operating_point
        bottom = self.pcb_c_bot_mm
        study = FrequencyStudy(d, plan, stack, core, mat, gap_mm=gap, t_adh_um=bond,
                               pcb_bottom_clearance_mm=bottom)
        initial = study.defaults(self.default_f_khz, self.default_temp_C)
        models = [PREVIEW] + [label for label in study.models if MODELS[label] != "layers"]
        shapes = ({"by design type": "auto", "DC plus ripple": "ripple", "sine": "sine"}
                  if plan.kind == "inductor" else
                  {"by design type": "auto", "forward pulses": "pulse", "flyback": "flyback",
                   "sine": "sine"})
        fields = [("v", f"On voltage at {study.primary} (V)", initial["v"]),
                  ("on", "On time (µs)", initial["on"]),
                  ("f", "Switching (kHz)", initial["f"]),
                  ("t", "Temperature (°C)", initial["t"]),
                  ("j", "J limit (A/mm²)", "30"),
                  ("b_start", "Start flux (mT)", None),
                  ("reset", "Core reset (% of cycle)", None),
                  ("shape", "Winding currents", "by design type", list(shapes))]
        fields += [(w.name, f"{w.name} RMS (A)", initial["amp_"+w.name]) for w in plan.windings]
        if study.has_joint:
            fields += [("ramp", "Ramp inductance", "Static", ("Static", RAMP_FIELD))]
        fields += [("solver", "Copper loss", PREVIEW, models),
                   ("factor", "1D AC factor", "1.0"),
                   ("mesh", "Field mesh", "Standard", ("Standard", "Fine")),
                   ("h", "Highest harmonic", "9")]

        def parameters(p):
            return dict(V_on=p["v"], t_on_s=p["on"]*1e-6, f_sw_hz=p["f"]*1e3,
                        I_rms={n: p[n] for n in study.names}, temp_C=p["t"],
                        J_limit_A_mm2=p["j"], B_start_mT=p["b_start"],
                        waveform=shapes[p["shape"]],
                        reset_duty=None if p["reset"] is None else p["reset"]/100.,
                        acr_3d_factor=p["factor"] if p["solver"] == PREVIEW else 1.)

        def render(fig, p):
            return render_op_fig(fig, d, plan, stack, core, grade, mat,
                                 **study.geometry, **parameters(p))

        def background(p):
            # Reject invalid drives before allocating a worker or solving the 100 Hz ramp.
            if min(p[k] for k in ("v", "on", "f", "j", "factor")) <= 0:
                raise ValueError("On voltage, on time, frequency, J limit and AC factor must be positive.")
            if p["on"] * p["f"] >= 1000:
                raise ValueError("On time must leave a positive off interval.")
            if any(p[n] < 0 for n in study.names):
                raise ValueError("Each RMS current must be zero or positive.")
            ramp = p.get("ramp") == RAMP_FIELD
            if p["solver"] == PREVIEW and not ramp:
                return None
            return lambda stopped: solve_operating_point(
                study, **parameters(p), model=p["solver"], mesh=p["mesh"].lower(),
                harmonics=p["h"], field_ramp=ramp, stopped=stopped)

        win = self._analysis_window(
            "op", "Operating point", fields, render,
            lambda fig, result, p, _report: visuals.figure_op(fig, result, plan, colors),
            lambda result, p: visuals.summarize_op(result, plan, colors), background=background)

        def harmonics():
            from planar_magnetics_frequency_ui import FrequencyWindow
            # Preserve this window's original design and its current inputs.
            values = initial.copy()
            for key in ("v", "on", "f", "t"):
                values[key] = win.entries[key].get()
            for name in study.names:
                values["amp_"+name] = win.entries[name].get()
            shape = shapes[win.entries["shape"].get()]
            values["shape"] = next((s for s, k in SHAPES.items() if k == shape), study.default_shape)
            if study.has_joint:
                values["fringe"] = win.entries["ramp"].get() == RAMP_FIELD
                if values["fringe"]:
                    values["mesh"] = win.entries["mesh"].get()
            solver = win.entries["solver"].get()
            if solver != PREVIEW:
                values.update(model=solver, mesh=win.entries["mesh"].get(),
                              h=win.entries["h"].get(), rlc=False)
            return FrequencyWindow(win, study, win.context + f"   ·   gap {gap:g} mm", values)

        win.harmonics_button = ttk.Button(win.copy_button.master, text="Harmonics & RLC…", command=harmonics)
        win.harmonics_button.pack(side="right", before=win.status_label, padx=5)
        return win

    def show_q3d_layers(self):
        """v7.9: a Q3D one-net-per-layer capacitance matrix, reduced to the
        winding terminals and set beside the toolkit's own estimate."""
        units = ["as the file says", "pF", "fF", "nF", "F"]
        # v7.10.1: a core is floating or part of the reference, and the reference itself
        # (ground nets, the solver's far boundary) floats or is grounded
        cores = {"left floating": "floating", "part of the reference": "grounded"}
        references = {"left floating": "floating", "grounded": "grounded"}
        prm = self._param_dialog(
            "Read Q3D layer matrix - parameters",
            [("core", "Core nets", "left floating", list(cores)),
             ("reference", "Reference", "left floating", list(references)),
             ("unit", "Values in", units[0], units)],
            note="Reads the capacitance matrix of a Q3D solve with one net per copper "
                 "layer (Q3D Extractor export, Nets: one per layer) and reduces it to the "
                 "capacitors between the winding terminals, beside the toolkit's own "
                 "estimate. In Q3D: Results → Solution Data → Matrix → Export Matrix. "
                 "The matrix must come from this design. The reference is the ground nets "
                 "and the solver's far boundary: left floating it carries no net charge, "
                 "as around a part on a bench; grounded it is held at zero. A grounded "
                 "core is a core that is part of a grounded reference.",
            accept_label="Choose matrix file…")
        if not prm:
            return
        path = filedialog.askopenfilename(
            title="Choose the capacitance matrix exported from Q3D",
            filetypes=[("Matrix export", "*.txt *.csv *.tab *.dat"), ("All files", "*.*")],
            parent=self)
        if not path:
            return
        core_dims, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        colors = winding_colors(plan)
        try:
            result = reduce_q3d_layer_matrix(
                path, d, plan, stack, core=cores[prm["core"]],
                unit=None if prm["unit"] == units[0] else prm["unit"],
                core_dims=core_dims, pcb_bottom_clearance_mm=self.pcb_c_bot_mm,
                reference=references[prm["reference"]], unit_required=True,
                t_adh_um=self.t_adh_um)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Q3D layer matrix", str(exc), parent=self); return
        return self._analysis_window(
            "q3d", "Q3D layer matrix", [],
            lambda fig, _p: render_q3d_layer_fig(fig, result),
            lambda fig, shown, _p, _report: visuals.figure_q3d_layers(fig, shown, colors),
            lambda shown, _p: visuals.summarize_q3d_layers(shown, plan, colors))

    def show_via_check(self):
        _, _, d, _ = self.coil_state
        plan, stack = self.winding_plan, self.stackup
        return self._analysis_window(
            "via", "Layer-by-layer via check", [],
            lambda fig, _: render_layer_check_fig(fig, d, plan, stack),
            summarize=lambda result, _p: visuals.summarize_via(result))


if __name__ == "__main__":
    CoilApp().mainloop()
