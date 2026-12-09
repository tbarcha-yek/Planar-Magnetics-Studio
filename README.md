# Planar Magnetics Studio 7.9.0

7.9.0 adds a way to check the winding capacitances against Ansys Q3D. The Q3D export can now build the model with one net per copper layer, and the app reads the capacitance matrix Q3D exports from that solve and reduces it to the capacitors between the winding terminals, the same network the LTspice export draws. The result is shown beside the app's own estimate. No value shown elsewhere in the app, no other export and no settings file changes from 7.8.0.

## Q3D layer matrix

A field solver holds each net at one potential. With one net per winding, its capacitance matrix gives the capacitance between windings and nothing about the voltage along a winding, so it cannot confirm the capacitor across a winding or how the capacitance between two windings splits over their four terminals. With one net per copper layer it gives the capacitance between every two layers, to the core and to ground, and those do reduce to the terminal capacitors.

1. **Design review → Export → Q3D Extractor**, with **Nets** set to **one per layer**. The script builds every copper layer as its own conductor, named like its turn (`P1_t1_L02`). Each via barrel is cut between the layers it joins and each piece is joined to its layer. The core halves are a conductor. There are no sources or sinks and the setup solves capacitance only. Beside the script it writes `<name>_expected_layer_matrix.txt`: the app's estimate of the matrix, in the layout of a Q3D matrix export.
2. Run the script in AEDT. After **AutoIdentifyNets** the net list must show one net per copper layer plus the core: 13 nets for an eleven-layer board whose core halves are separated by a bondline, 12 when they touch. Fewer copper nets means two layers still touch, and more means a piece of barrel or a pin did not join its layer. Leave the core a signal net. Add a chassis plate as a ground net if the winding-to-chassis terms matter.
3. Solve, then export the capacitance matrix: **Results → Solution Data → Matrix → Export Matrix**.
4. **Design review → Export → Read Q3D layer matrix**. Choose how to treat the core nets (left floating, or grounded) and the file.

The window shows every adjacent copper pair from Q3D beside the app's estimate, the capacitors between the winding terminals, the barrier, pair and self capacitance, and the terms the app's estimate leaves out: coupling between layers that are not neighbours, to the core and to the reference.

The terminal capacitors are given twice.

| Reduction | What it assumes | Use |
| --- | --- | --- |
| Voltage rising around each turn | Each layer's capacitances are spread evenly around the turn and the voltage rises evenly from the slit | Compares value for value with the LTspice network, and can stand in for it |
| Every layer at its mean voltage | Nothing beyond the matrix | The part of the result that is Q3D's alone |

The two agree on every charge that passes between windings. They differ in the energy held inside a winding. For the ER23 part used below (5 turns against 2 turns × 3 sheets, eleven layers) the app's own layer matrix gives 134.0 and 138.3 pF between the winding terminals with the voltage rising around the turn, and 136.1 pF for all four with layer means. The self capacitance of the primary is 45.4 and 43.6 pF.

A core net is removed by requiring that it carries no net charge, which is what a floating core does. Choosing **grounded** makes it part of the reference instead. A net named `CHASSIS` or `GND` is the reference.

The reader takes the full Q3D export or just its table under any title line, with cells separated by tabs, commas or spaces, in the Maxwell form or the SPICE form. It takes the unit from the `C Units:` line. When the file states none it assumes pF, or farads when the numbers are plainly farads. If that puts the layers more than ten times off the app's own estimate, it takes the unit that fits instead. Either way the window says in red that the unit was not stated.

Two limits. The reduction still assumes an even voltage rise around each turn, so what a slit, a tab or a via does to that profile is not in it, and a predicted cancellation between two windings is not confirmed by this check alone. And nothing here was run in Q3D: the script was replayed against a stand-in for the AEDT scripting interface, and the reader was checked on files laid out like Q3D exports. A file without a square table that has the net names across the top and down the side is refused, with a message that says what was not found.

## LTspice export

7.8.0 gave the LTspice export an energy-based capacitor network. The capacitors hold the field energy of the stack for any set of winding voltages, so the charge that passes from one winding to another is right whichever winding ends are held quiet. The 7.7.0 capacitors stay available as an option. The exported test bench lets the other windings float, and reads that charge directly once they are grounded.

**Design review → Export → LTspice schematic** writes a folder with the equivalent circuit of the design drawn as a native LTspice schematic, a schematic symbol for the part, a test bench and a netlist. It was added in 7.7.0.

The export asks for a part name, the copper temperature, how to carry the leakage inductance and which capacitor form to use, then for the place to create the folder. For a part named `PM_FWX_01` it writes

| File | Contents |
| --- | --- |
| `PM_FWX_01.asc` | The equivalent circuit, drawn out and labelled |
| `PM_FWX_01.asy` | The part as a schematic symbol: coils, phase dots, core, winding names and turns. LTspice uses the `.asc` beside it as the circuit inside |
| `PM_FWX_01_tb.asc` | Test bench: small-signal impedance of the first winding with the other windings open, then shorted. The other windings float, and one parameter grounds them |
| `PM_FWX_01.cir` | The same network as a `.subckt` netlist |
| `README.txt` | Element table, the readings to expect on the bench, and conventions |

Open the test bench in LTspice and run it. The resistance, inductance and first resonance it should show are written on the bench and in `README.txt`. To use the part in a converter schematic, copy the `.asy` and the `.asc` next to that schematic, press F2 and pick the schematic's own folder in the directory list of the component dialog.

With three or more windings the shorted reading has two inductance values. Just above the resistance plateau the shorted windings still share the current by their resistances. At the high end their leakage inductances set the sharing and the inductance is lower. The bench notes give both when they differ by more than 1 %; 7.7.0 gave the high-end value alone.

Each winding is drawn as IN, series resistor, leakage inductor, winding inductor, OUT.

| Element | Value | Same number as |
| --- | --- | --- |
| `R_<winding>` | DC resistance at the chosen temperature, link vias included | **DC resistance** |
| `L_<winding>` | turns² × A_L. All winding inductors are coupled at K = 1, so `L_P1` is the magnetizing inductance seen from P1 | **Inductance and coupling** |
| `Llk_<winding>` | Leakage inductance of that winding | **Inductance and coupling** |
| `C_<winding>` | Capacitor across the winding's terminals, one element of the capacitor network | see below |
| `C_<a>i_<b>i`, `C_<a>i_<b>o`, `C_<a>o_<b>i`, `C_<a>o_<b>o` | Capacitors between the IN (i) and OUT (o) terminals of two windings that face each other | see below |

The phase dot is the IN terminal of each winding. This form holds any number of windings, because the inductance matrix the app computes is one shared magnetizing path plus one leakage inductance per winding. When one winding sits between two others, its leakage value can come out negative. The export then writes each winding's self inductance and one coupling factor per pair, and says so in the schematic, in `README.txt` and in the closing message. **Leakage inductance as → coupling factors** selects that form for any design.

### The capacitor network

The potential of every winding is taken to rise linearly from its IN terminal to its OUT terminal: one turn's share per turn, and linearly around each turn starting at that layer's slit. That is the profile **Winding capacitance** already uses for the one winding it drives. With all windings carrying their voltages at once, the field energy between neighbouring layers is a quadratic form in the terminal voltages, and a quadratic form of that kind is exactly a network with one capacitor between every two terminals. For two windings it is the six-capacitor model: one capacitor across each winding and four between them.

What this buys is the charge that passes between windings. It depends on both winding voltages and on which ends face each other, and a pair capacitance tied between two terminals cannot follow that. For an ER23 transformer of 5 turns against 2 turns × 3 sheets on eleven interleaved layers (2 oz copper, 5 mil polyimide, ungapped 3C95), the charge pushed into the secondary per volt across the primary is

| Quiet ends | Network | 7.7.0 lumped form |
| --- | ---: | ---: |
| P1 OUT and S1 OUT, or both IN | 163 pC | 327 pC, or 0 pC |
| P1 OUT and S1 IN, or the reverse | 381 pC | 545 pC, or 218 pC |

The test bench shows the same thing. Its other windings float, each tied to ground through `RGND` = 1 GΩ, and `.param RGND=1u` grounds their OUT terminals instead. Grounded, the bench reads the first row of the table directly: `I(Rgnd_S1)/(2*pi*freq)` on the open-secondary trace is the charge pushed into S1 per volt across P1, 163 pC for the network and 327 pC for the lumped form. The bench notes give the figure and the frequency band where it reads true. A winding whose charge is only a small remainder of larger terms is left out of that note.

The first resonance moves with it. With the secondary floating it is near 1.6 MHz in both forms (1.62 MHz for the network, 1.64 MHz lumped). With the secondary grounded it is 1.17 MHz for the network and 757 kHz for the lumped form, which puts 249 pF at the primary where the field energy gives 103 pF.

Single values can be negative. In an interleaved stack the capacitor across each winding usually is, because most of the energy sits between the windings and depends on the difference of their voltages. The network as a whole always stores positive energy.

Measured the way **Winding capacitance** defines its numbers, the network returns them: the self capacitance of a winding with the others floating, the pair capacitance with each winding shorted on itself, and the barrier capacitance. `README.txt` lists them beside the elements.

**Capacitance as → lumped at the terminals** writes the 7.7.0 circuit instead: the self capacitance across each winding and each pair capacitance between the two IN terminals.

### Limits

The circuit has no core loss, no AC resistance, no dielectric loss and no saturation: the inductors are linear and the resistance is the DC value at every frequency. The parasitic resonances are therefore almost undamped, and a transient run rings longer at them than the hardware does.

The capacitor network comes from the plates of neighbouring layers only, with a uniform capacitance around the turn and a voltage that follows the turn count. Capacitance to the core is not modelled, so a common-mode path through the core does not appear. The first resonance depends on what the other windings are tied to, so the bench gives it twice: with them floating, and with their OUT terminals grounded.

LTspice adds a hidden 1 mΩ in series with any inductor that is not named in a K statement, and a parallel damping resistance unless that is switched off under **Tools → Settings → Hacks** (**Control Panel → Hacks!** in LTspice XVII). The inductors that would get the 1 mΩ carry `Rser=0`. Every winding needs a DC path to ground in the host schematic. For an isolated winding a large resistor from one terminal to ground is enough.

The files were checked by reading the drawn schematics back with an independent reader and solving the resulting network. Resistance, inductance matrix and leakage agree with the analysis windows to the six digits written. The drawn capacitors reproduce the interface energy and the charge on each winding for arbitrary terminal voltages, and reduce to the reported self, pair and barrier values. The 7.7.0 export was opened and run in LTspice. The capacitor network of 7.8.0, with its negative values, has not been run in LTspice.

## Earlier in 7.6

7.6.1 corrected one picture. The coil drawing in 7.6.0 painted the ferrite legs with sharp corners, so a zoomed view showed the core crossing the radiused board cut-out. Nothing touched: the fit check, the cut-out, the via check, the exploded view and the solver scripts already used the real corner radii. The drawing now paints the same outline they use, and the dotted plate envelope carries the outside corner radius.

7.6.0 was the real core outline release. The ferrite and the board cut-out are drawn from every plan-view dimension the core datasheets list, including the leg opening and the corner radii. A routed cut-out corner therefore no longer needs extra slot height, and the Slots tab is gone.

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

With **Nets: one per layer** the Q3D script cuts every via barrel between the layers it joins, by one dielectric thickness centred between the two copper faces, so no two layers touch. The default Q3D script is the same as in 7.8.0.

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
- New in 7.7.0: `export_ltspice()` writes the LTspice folder and `ltspice_model()` returns its element values without writing anything.
- New in 7.9.0: `export_q3d_script(layers_as_nets=True)` writes the one-net-per-layer build and the expected layer matrix. `read_capacitance_matrix()` reads a Q3D matrix export, `reduce_layer_capacitance()` reduces a layer matrix to the winding terminals, and `reduce_q3d_layer_matrix()` does both and sets the result beside the toolkit's estimate (`layer_capacitance_matrix()`). `layer_capacitance_report()` and `render_q3d_layer_fig()` present it. `via_barrel_spans()` and `layer_net_name()` describe the build.
- New in 7.8.0: `winding_capacitance_network()` returns the capacitance matrix between the winding terminals. `export_ltspice()` and `ltspice_model()` take `capacitance="network"` (the default) or `"lumped"`. A script that relied on the 7.7.0 capacitors must pass `capacitance="lumped"`.
