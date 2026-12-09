# Planar Magnetics Studio 7.6.1

7.6.1 corrects one picture. The coil drawing in 7.6.0 painted the ferrite legs with sharp corners, so a zoomed view showed the core crossing the radiused board cut-out. Nothing touched: the fit check, the cut-out, the via check, the exploded view and the solver scripts already used the real corner radii. The drawing now paints the same outline they use, and the dotted plate envelope carries the outside corner radius. No calculated value, export or settings file changes from 7.6.0.

Real core outline release. The ferrite and the board cut-out are drawn from every plan-view dimension the core datasheets list, including the leg opening and the corner radii. A routed cut-out corner therefore no longer needs extra slot height, and the Slots tab is gone.

## What changed in 7.6.0

- **Core catalog.** `planar_magnetics_cores.json` now carries the manufacturer, the leg opening between the outer-leg tips (dimension C on ER sheets, G on EQ sheets), the corner radii, the maker's recommended PCB cut-out where one is published, and a `datasheet` block with the remaining listed dimensions for all 21 core sets. Every added value states its basis: `datasheet`, `same shape, other maker`, or `assumed`.
- **Core drawing.** The outer legs are drawn with their tips cut back to the leg opening and with radiused corners. The coil drawing, the layer-by-layer via check, the exploded view and the Maxwell, Q3D and Maxwell Eddy scripts all use this outline.
- **Board cut-out.** The cut-out follows the same shape. A fifth margin, **Leg opening**, sets the board neck beside each leg tip. One **Corner radius** applies to the eight right-angle corners. Leave it blank for the automatic value.
- **Global and local margins.** On **Coil → Margins**, **Global margin** is ticked by default at 0.15 mm and drives all five board cut-out margins. Untick it to set center hole, winding window, overall cutout, leg-slot height and leg opening one by one.
- **Conformal coating.** A tick beside **Slit / copper spacing**, on by default. Coated boards default to 0.3 mm. Unticking raises a smaller spacing to 0.6 mm, and ticking again returns 0.6 mm to 0.3 mm. A value you typed that is neither is left alone when you tick.
- **Manufacturer list.** **Coil → Core** starts with **Manufacturer** (Ferroxcube, TDK). The **Core set** list then shows that maker's cores. A line under it states where the leg opening and the radii came from.
- **Potential plot.** **DC resistance → Plots** has a **Current density / Potential** switch. The potential view uses its own teal-to-yellow colour ramp, separate from the current-density colours, with equipotential lines every 5 % of the drop.
- **Exploded view.** The primary side is in front and at the bottom, the secondary side behind and at the top, at the same isometric angle.
- **Removed.** The **Slots** tab, **Maintain core fit**, and the **Slot detail** tab of the via check.

## Results that move

For ER23/3.6/13 at the default margins:

| Quantity | 7.5.0 | 7.6.0 |
| --- | ---: | ---: |
| Outer-leg cut-out height | 14.297 mm (grown to keep the fit) | 12.900 mm (as entered) |
| Cut-out corner radius | 0.50 mm, entered | 0.60 mm, automatic |
| Board leg opening | not modeled | 17.350 mm |
| MMC core to cut-out, minimum | 0.075 mm | 0.075 mm |
| Board-bearing arc of the via ring, 0.3 mm slit | 48.0° to 132.0° | 41.3° to 138.7° |
| Outer-leg mating area | 54.70 mm² | 51.73 mm² |
| A_L, 3C95, ungapped, 10 µm bondline | 2,250.5 nH | 2,209.0 nH |
| A_L, ungapped or gapped, zero bondline | unchanged | unchanged |

The wider arc gives the via sites more room. A single winding of six turns now fits on ER23, where 7.5.0 stopped at five. A primary with two secondaries keeps the full 0.300 mm copper-to-cut-out setback at a 0.6 mm slit, where 7.5.0 reported 0.125 mm and a clearance warning.

With identical inputs and a zero bondline, inductance, DC and AC resistance, capacitance, coupling and operating-point results equal 7.5.0. The mating area only enters through the adhesive term. The 3D AC-resistance factor is unchanged because its reference geometry is fixed.

## Which catalog values are assumed

| Core sets | Leg opening | Corner radii |
| --- | --- | --- |
| Ferroxcube ER23/3.6/13, ER18/3.2/10 | datasheet | datasheet, with the recommended cut-out |
| Ferroxcube ER11/2.5/6 | datasheet | assumed R0.4 |
| Ferroxcube ER14.5/3/7, TDK EER 14.5 | none listed, arc runs to the leg edge | assumed R0.5 |
| TDK EER 18, EER 23, EIR 23, EER 25, EIR 25 | datasheet | same shape from another maker |
| TDK EER 9.5, EER 11 | same shape from another maker | assumed R0.4 |
| TDK EEQ and EIQ 13, 20, 25 | same shape from another maker | assumed |
| TDK EEQ and EIQ 30 | datasheet | assumed |
| TDK EER 32 | assumed 23.2 mm | assumed R1.0 |

Check an assumed value against the supplier drawing before releasing artwork. To correct one, edit `footprint.c` or `footprint.corner_radius` for that core in `planar_magnetics_cores.json`. The Core tab shows assumed outlines in amber.

EIQ 20 pairs a 20.00 mm EQ half with a 20.35 mm plate. The catalog footprint, the drawings and the solver scripts take the wider plate for the leg's outer face, as before. The mating area used for A_L is the EQ half's own.

## The cut-out corner radius

Blank means automatic: the datasheet's cut-out radius when the sheet has a cut-out drawing (R0.6 for the two Ferroxcube cores), otherwise the smaller core corner radius less 0.2 mm, held at 0.25 mm where the ferrite radius allows it. A radius up to the ferrite radius plus the per-side clearance keeps the corner at least as open as the faces. Above that, the corner becomes the closest point and **Margins** reports the shortfall. A radius that would cut into the ferrite at maximum material is rejected with the face named.

The junction where the leg-tip flat meets the window arc is drawn sharp. A router leaves about 3.5 % of its radius there.

Cut-out margins are diametral. At 0.15 mm the core clears the board by 0.075 mm per side. A 0.20 mm Global margin reproduces Ferroxcube's recommended ER23 cut-out (23.85 × 12.95 mm, window 19.6 mm, leg opening 17.3 mm, R0.6).

## Run the app

Extract the folder and keep the four Python modules and two JSON catalogs together. On Windows, open a terminal in the extracted folder and run

```powershell
py -m pip install numpy matplotlib scipy
py planar_magnetics_studio.py
```

On Linux or macOS, replace `py` with `python3`. On Linux, install your distribution's Tk package if `python3 -m tkinter` cannot open a window. SciPy accelerates the sheet-resistance solver. A NumPy solver is also included.

## Examples

Open **Load settings…** on the Coil screen. Select a JSON file from the `examples` folder and advance through the four wizard screens.

| Example | Design file |
| --- | --- |
| Ungapped forward transformer, 5:2 | `examples/01_forward_ungapped.json` |
| Gapped flyback coupled inductor, 4:2 | `examples/02_flyback_gapped.json` |
| Gapped inductor, 3 turns | `examples/03_inductor_gapped.json` |
| ER23, 5 turns and 2 turns × 2 sheets, nine layers | `ER23_5T_2T_example.json` |

The example files are saved in the 7.6 format. They keep the 0.6 mm uncoated spacing and the zero bondline they were built with, so the worksheet numbers in `examples/RUN_GUIDE.md` are the same as in 7.5.0. Their cut-outs now use the Global margin and the automatic corner radius.

In **Operating point**, a known, signed starting flux density can be supplied in mT. A gapped transformer or an inductor with no starting field supplied reports flux swing only. For an ungapped transformer with that field blank, the displayed absolute result assumes a zero starting flux density. Verify that assumption against the reset waveform. The operating-point copper loss is a frequency-domain estimate. Detailed converter losses require the actual winding-current waveforms.

## Older settings files

Files from every earlier version load. 7.6.0 saves settings version 3, which 7.5.0 and earlier cannot open, so keep a copy of a design you still need in an older release.

| Saved by | What 7.6.0 does on load |
| --- | --- |
| 7.4 and 7.5 (version 2) | Keeps the saved corner radius as an entered value. Drops **Maintain core fit**, so the cut-out height returns to the entered margin. Sets the leg-opening margin equal to the window margin. Ticks **Global margin** when the four saved cut-out margins were equal. Ticks **Conformal coating** when the saved spacing is below 0.6 mm. |
| 7.3 and earlier | The same, with the corner radius automatic. |

A version 2 design with an R0.50 corner reopens with a 12.900 mm cut-out instead of 14.297 mm. Review the via check before exporting it again.

## Exports

KiCad and DXF write the cut-out as lines and circular arcs. The Maxwell, Q3D and Maxwell Eddy scripts cut the board with the same contour and build each outer leg and plate as a swept profile of the nominal ferrite outline. The Allegro SKILL export approximates arcs with line segments to a maximum chord deviation of 0.0001 mm before coordinate rounding. In the solver export forms, an **Outline sampling step** of 1 retains every winding vertex.

The generated scripts were checked here by running them against a recording stand-in for the AEDT scripting interface. They have not been run in AEDT, and the KiCad and Allegro files have not been opened in those tools for this release.

## Command line and regression checks

```powershell
py planar_magnetics_toolkit.py --show-pcb --out er23.png
py planar_magnetics_toolkit.py --pcb2core 0.20 --uncoated --show-pcb --out er23_020.png
py planar_magnetics_toolkit.py --c -1 --core-radius 0 0 --slot-radius-mm 0 --cu2cu 0.6 --show-pcb --out sharp.png
py -m unittest discover -v
```

`--pcb2core` is the global cut-out margin. `--c`, `--core-radius` and `--cutout-radius-rec` describe a core that is not in the catalog. The third command reproduces the sharp-leg model of 7.3 and earlier.

For scripts that import the toolkit:

- `Margins()` now means a coated board with a 0.3 mm slit and an automatic cut-out radius. It was 0.6 mm and a sharp cut-out. Pass `cu2cu=0.6, conformal_coated=False` for the earlier spacing.
- `Margins(slot_height_mode=…)`, `Derived.slot_height_mode`, `Derived.slot_height_requested_mm` and `render_slot_axes()` are removed. `render_layer_check_fig()` no longer returns `slot_detail`.
- `CoreDims` gains `c_nom`, `c_mmc`, `r_outer`, `r_tip`, `cutout_radius_rec`, `geometry_basis` and `manufacturer`. Its defaults are the real ER23 values. `Margins` gains `pcb2core_c` and `conformal_coated`. `Derived` gains `c_pcb` and `slot_radius_basis`, and `core_leg_mmc_mm` is a six-value tuple.
- New helpers: `core_leg_frame()`, `core_outline_mmc()`, `cutout_corner_radius()`.
