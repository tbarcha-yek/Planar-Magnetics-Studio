# Planar Magnetics Studio 7.10.0

7.10.0 adds the copper resistance matrix to **AC resistance** and states the drive beside every number in that window. The window takes a current for each winding and has two views, **Winding losses** and **R matrix**. Every other analysis, every CAD file and every solver model script is the same as in 7.9.1, and settings files load unchanged. In the reference file written beside a Q3D script the open-winding AC resistance matrix changes; its balanced value does not.

## What 7.10.0 adds

- **The drive is stated.** Up to 7.9.1 the window gave one AC resistance per winding and did not say for which currents. They were a normalized balanced set: 1 A in each primary, with the secondaries carrying the ampere-turns that cancel it. The 12.97 mΩ shown for the primary of the forward example holds for that drive. Driven alone, with the secondary open, the same primary presents 13.21 mΩ at its terminals.
- **A current field for each winding**, in signed amperes RMS. Positive current enters a winding at IN, so two windings that oppose each other through the window carry currents of opposite sign. Leave all the fields blank for the balanced set, or for 1 A in the only winding of an inductor. Fill in every field for another drive. 0 leaves a winding open.
- **Winding losses.** The first view lists every winding above the charts: signed current, DC resistance, the watts in its copper and its effective resistance, with the total copper loss. The effective resistance is the watts in that winding's own copper over its current squared. An open winding shows the loss the other windings induce in it and a dash for its effective resistance. The MMF chart and the frequency curves below the table are for the drive shown.
- **R matrix.** The second view shows the matrix in milliohms at the frequency and temperature entered. The copper loss of any drive at that frequency is P = Σ R(i,j) · I(i) · I(j), and amperes RMS with milliohms give milliwatts. A diagonal cell is one winding driven alone with every other winding open. An off-diagonal cell says how the fields of two windings add. Beside the grid are the terms that add up to the loss of the drive in the other view, and a band under both states the model. One winding gives a matrix of one cell.
- **The tiles follow the view.** With **Winding losses** they show the total and, for each winding, the ratio to its DC resistance with its current and watts. With **R matrix** they show each winding driven alone and where a net MMF returns, since no drive changes those.
- **Results, Report text and Copy results** carry the drive, the watts, the effective resistances and the whole matrix to six decimals, with the winding names in order, the units, the frequency, the copper temperature, the sign convention and the model the numbers come from.
- **Small windows.** Both views are laid out in the size of their type, and every line is measured in the font in use. In a small window the type gets smaller before anything can overlap. Once it would be too small to read, **Winding losses** names the layers on the axis in place of the layer strip, then leaves the charts out and keeps the table. **R matrix** leaves out its notes, then gives the total of the drive without its terms, and keeps the grid and the model label. A window too small for the table says so. Winding names at the ends of frequency curves that finish together no longer overlap.

## The copper resistance matrix

At one frequency the layer model is a quadratic form in the winding currents. The matrix is that form written out, so it is exact for the model and no drive has to be solved to fill it. The app builds a second set of matrices for the heat that lands in each winding's own copper, which is what an effective resistance needs. A matrix between the terminals alone gives the total heat of a drive and not where it is.

The three examples at 350 kHz and 25 °C, with the current fields blank:

| Quantity | Forward | Flyback | Inductor |
| --- | ---: | ---: | ---: |
| Drive (A RMS) | P1 +1, S1 −2.5 | P1 +1, S1 −2 | P1 +1 |
| Copper loss (mW) | 29.4288 | 31.2748 | 4.2128 |
| P1 effective resistance (mΩ), over its DC value | 12.9721, 1.0047 | 10.7171, 1.0421 | 4.2128, 1.0822 |
| S1 effective resistance (mΩ), over its DC value | 2.6331, 1.0022 | 5.1394, 1.0089 | none |
| Matrix, P1 row (mΩ) | 13.2105, 0.1595 | 11.2084, 0.1127 | 4.2128 |
| Matrix, S1 row (mΩ) | 0.1595, 2.7225 | 0.1127, 5.1293 | none |

For the forward example the terms are 13.2105 + 17.0157 − 0.7974 = 29.4288 mW: the primary's diagonal, the secondary's diagonal at 2.5 A, and the pair. With 1 A in the primary and the secondary open the loss is 13.2105 mW, the first diagonal cell, and 0.0706 mW of it is in the open secondary's copper.

**Where a net MMF returns.** Every cell on its own is a drive whose ampere-turns do not balance, so the core has to take them. The matrix helper behind the Q3D reference file still counted that MMF from the top face of the stack, the rule 7.9.1 replaced in **AC resistance** and **Operating point**. From 7.10.0 the matrix uses the 7.9.1 rule: the MMF returns through the core, at the gap and the mating plane and along the ferrite.

| Forward example | Counted from the top face | Returned through the core |
| --- | ---: | ---: |
| R(P1,P1) (mΩ) | 19.0049 | 13.2105 |
| R(S1,S1) (mΩ) | 3.7179 | 2.7225 |
| R(P1,S1) (mΩ) | 2.5626 | 0.1595 |
| Loss at P1 +1 A, S1 −2.5 A (mW) | 29.4288 | 29.4288 |

The two rules differ only by terms that vanish when the ampere-turns balance. Any balanced drive therefore has the same loss, and the same watts in each winding, under both. With twin core halves and a centered board the matrix is also the same whichever way up the layers are listed, which was not true of the earlier rule.

**Limits.** The matrix has the limits of the layer model: it is one-dimensional, with no gap-fringe loss, no crowding at slits and tabs, and equal sharing between paralleled sheets. For a balanced drive these are the limits **AC resistance** already had. A cell for one winding driven alone has more outside the model. The core is then magnetized, flux crosses the flat copper, and the cell depends on where the net MMF is taken to return. Read the diagonal cells as the layer model's share and expect a field solve to give more, most of all on a gapped part. No cell has been compared with a field solve. A Maxwell eddy-current run with one winding driven and the others open is the check.

**The Q3D reference file.** The open-winding AC resistance matrix in `*_expected_matrices.txt` uses the same rule, for the model as it is drawn. The drawn core has touching faces, so a net MMF returns along the ferrite and at a gap or bondline only where one is entered. For an ungapped design that differs from the window, where the catalog A_L places part of the return at the joint, and the file says so. The forward example's file now lists 13.8496, 0.4815 and 2.8779 mΩ where 7.9.1 listed 19.0049, 2.5626 and 3.7179. Its `c'Rc` line is unchanged at 29.4288 mΩ. For a model exported without its core the file says to compare `c'Rc` with the solve and not the single cells, because that model has no core to return a net MMF. `decompose_q3d_acr()` subtracts the same matrix.

## Earlier in 7.9.1

7.9.1 corrected what an independent engineering audit of 7.8.0 found, and added the capacitance the adjacent-plate estimate left out: copper layers with one layer between them, and every layer to the core. Several results changed from 7.9.0, and the table below lists them for the three examples. Geometry, DC resistance, AC resistance with balanced currents, the CAD files and the solver model scripts are the same as in 7.9.0.

## What 7.9.1 changed

- **Four windings.** The inductance matrix used one leakage inductance per winding. Three windings have three pair leakages, so that is exact. Four have six, and 7.9.0 either missed some or refused the design. From four windings on the leakage is now the energy of the window field as a matrix in the winding currents. Every pair leakage is reproduced exactly, and so is every other set of currents whose ampere-turns balance. **Inductance and coupling** shows the leakage matrix. The LTspice export draws four windings with coupling factors.
- **Copper loss follows the waveform.** **Operating point** treated the whole RMS current of every winding as one sine at the switching frequency, with the secondaries opposing the primaries. That put an inductor's DC through the AC resistance and gave a flyback a cancellation between windings that never conduct together. A **Winding currents** choice now sets the waveform: **by design type** (ripple on DC for an inductor, flat pulses for an ungapped transformer, flyback for a gapped one), **forward pulses**, **flyback**, **DC plus ripple** or **sine**. Each waveform is scaled to the RMS current entered. Its DC part meets the DC resistance and every harmonic up to 20 MHz meets the layer model at its own frequency and phase. The result shows the DC and AC parts, and the **3D AC factor** now multiplies the AC part only. **sine** treats the whole RMS as one sine, as 7.9.0 did.
- **A net MMF returns where the core's gap is.** An inductor, a flyback, or one winding driven with the others open leaves ampere-turns for the core to take. 7.9.0 counted them from the top face of the stack, so the loss depended on which way up the layers were listed. They now return through the core where its reluctance is: at the mating plane of two halves (under the plate of an E+I set) for the gap, and along the ferrite for the rest. Balanced currents are unaffected. **AC resistance** shows the step in its MMF chart.
- **Gap-fringe loss is not modelled, and the app now says so.** The field a gap throws sideways through the copper is outside a one-dimensional layer model. A field solve of a gapped ER23 inductor gave several times the AC resistance this model gives. For a gapped part with AC ampere-turns the copper-loss tile carries a **LOWER BOUND** badge until a **3D AC factor** from a field solve is entered.
- **Flux is checked at the smallest section.** The peak is taken at the core's `A_min` from the catalog, not at `A_e`. On ER23 that is 0.4 % more. On EER 11 it is 20 %.
- **Badges name what they checked.** The operating-point badge reads **FLUX, FOIL AND VIA CHECKS PASS**, and the via barrels are now among its checks. The via check reports the smallest gap from a via land to another winding and to another turn of its own winding as two results, each against the copper spacing. A same-winding gap below the spacing shows amber, an isolation gap below it red.
- **Core-loss band joins.** The Ferroxcube loss laws do not meet where their bands join. 7.9.0 gave a frequency exactly on a join to the lower band; the vendor workbook gives it to the upper one, and 7.9.1 does the same. For 3C95 at 50 mT and 100 °C that changes 150 kHz from 15.8 to 10.0 kW/m³ and 300 kHz from 38.6 to 71.3 kW/m³. Within 10 % of a join the core-loss tile carries a **BAND JOIN** badge and the report states what the other band gives.
- **Ungapped inductance.** With no gap and no bondline the reluctance model describes two halves that mate with no interface at all, 1.5 to 2.2 times the catalog A_L. The app now holds an ungapped set at the catalog value and shows the ideal-mating value beside it. Gapped designs are unchanged. The solver reference files keep the ideal value, because the exported models have touching faces.
- **First resonance.** The LTspice bench notes gave 1/(2π√(LC)) of the first winding alone. Leakage between the windings lowers the real figure, by 7.8 % in the audit's widest case. The notes now give the lowest natural frequency of the whole network.
- **Capacitance beside the adjacent plates.** **Winding capacitance** has a **Capacitance from** choice: **plates, far layers and core** (the default) or **adjacent plates only** (7.9.0). The LTspice export and the Q3D layer comparison use the same terms. See the next section.
- **Coating note.** The note under **Conformal coating** quotes the IPC-2221 table value, 0.13 mm for coated external conductors at 31 to 50 V, beside the app's 0.3 mm design value. 7.9.0 presented 0.3 mm as the table value.

## Results that move from 7.9.0

The three examples at 25 °C with the entries of `examples/RUN_GUIDE.md`:

| Quantity | Forward 7.9.0 | 7.9.1 | Flyback 7.9.0 | 7.9.1 | Inductor 7.9.0 | 7.9.1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_L, nH/turn² | 3,794.5 | 2,500.0 | 291.6 | 291.6 | 199.5 | 199.5 |
| Magnetizing inductance, µH | 94.86 | 62.50 | 4.665 | 4.665 | 1.795 | 1.795 |
| On-pulse current change, A | 0.295 | 0.448 | 4.115 | 4.115 | 4.641 | 4.641 |
| Flux peak over the 520 mT reference | 21.5 % | 21.5 % | 18.4 % | 18.5 % | 12.2 % | 12.2 % |
| Copper loss, mW | 10.59 | 10.76 | 49.44 | 60.01 | 58.53 | 42.71 |
| of which DC, mW | not split | 3.70 | not split | 10.18 | not split | 35.04 |
| Copper + core, mW | 81.51 | 81.67 | 92.29 | 102.87 | 65.71 | 49.89 |
| R_ac / R_dc at 350 kHz | 1.005, 1.002 | same | 1.042, 1.009 | same | 1.393 | 1.082 |
| P–S barrier capacitance, pF | 429.7 | 430.9 | 107.4 | 110.9 | none | none |
| Self capacitance, pF | 27.2, 35.8 | 28.3, 36.3 | 9.4, 23.3 | 10.3, 23.6 | 12.8 | 13.5 |
| First resonance, others open, MHz | 3.94 | 4.70 | 20.88 | 20.20 | 33.26 | 32.29 |

The flyback and inductor copper losses are lower bounds, because both parts are gapped. The inductor's fell because its 3.0 A of DC no longer meets the AC resistance, and the flyback's rose because its two windings no longer cancel each other. The forward transformer's inductance and resonance moved with the catalog A_L.

The three examples open with an amber badge on the via check. A via land sits 0.575 mm from the next turn of its own winding, 0.025 mm inside the 0.6 mm copper spacing they use. The smallest gap from a via land to the other winding is 0.711 mm. 7.9.0 showed these designs as meeting target.

## Capacitance beside the adjacent plates

The estimate up to 7.9.0 took the plates of neighbouring copper layers and nothing else. Q3D solves with one net per layer showed what that leaves out, and 7.9.1 adds the two largest terms.

| Term | How it is estimated |
| --- | --- |
| Outer layer to the core | A plate across the air gap between the outermost copper and the core's back plate, over the copper that lies under the plate, with the same fringe factor as the layer plates |
| Every layer to the core | Its edges facing the center post and the inner walls of the outer legs: 0.8 × ε0 × that wall length |
| Layers with one layer between | The copper they share through the slit of the layer between, plus 0.15 × ε0 × εr × the length of its two edges |

The core is one conductor that floats, so it carries no net charge. It links the windings in series: layer to core to layer. The result is still a network between the winding terminals alone, and the Winding capacitance window, the LTspice export and the Q3D layer comparison all read from it.

The two factors, 0.8 and 0.15, were set from Q3D layer solves of two ER23 boards with 2 oz copper and 0.127 mm polyimide: an eleven-layer forward transformer and a ten-layer common-mode choke. They are a fit to those solves, not a prediction of them. For the forward transformer:

| Quantity | Q3D | 7.9.1 | Adjacent plates only |
| --- | ---: | ---: | ---: |
| Each outer layer to the core, pF | 3.23 | 3.19 | not modelled |
| Each inner layer to the core, pF | 0.33 to 0.53 | 0.38 | not modelled |
| All layers to the core, pF | 9.99 | 9.80 | not modelled |
| Layers with one layer between, each, pF | 1.0 to 1.2 | 1.09 | not modelled |
| P–S barrier, pF | 543.2 | 546.1 | 544.6 |
| Primary self capacitance, pF | 45.7 | 45.7 | 45.4 |
| Secondary self capacitance, pF | 47.0 | 47.5 | 45.4 |

Still left out: layers more than one apart (0.05 to 0.2 pF each in the same solves), and any path to a chassis. A core tied to the chassis, or a board near a grounded wall, adds a common-mode path that is not in these numbers. The gap between the board and the core is taken as air; a potted part has more.

Boards with other copper weights, dielectrics or core shapes have not been compared with a field solve. On such a board, check the app against a Q3D layer solve before relying on the last few percent.

## Q3D layer matrix

7.9.0 added a way to check the winding capacitances against Ansys Q3D. The Q3D export can build the model with one net per copper layer, and the app reads the capacitance matrix Q3D exports from that solve and reduces it to the capacitors between the winding terminals, the same network the LTspice export draws. The result is shown beside the app's own estimate.

A field solver holds each net at one potential. With one net per winding, its capacitance matrix gives the capacitance between windings and nothing about the voltage along a winding, so it cannot confirm the capacitor across a winding or how the capacitance between two windings splits over their four terminals. With one net per copper layer it gives the capacitance between every two layers, to the core and to ground, and those do reduce to the terminal capacitors.

1. **Design review → Export → Q3D Extractor**, with **Nets** set to **one per layer**. The script builds every copper layer as its own conductor, named like its turn (`P1_t1_L02`). Each via barrel is cut between the layers it joins and each piece is joined to its layer. The core halves are a conductor. There are no sources or sinks and the setup solves capacitance only. Beside the script it writes `<name>_expected_layer_matrix.txt`: the app's estimate of the matrix, in the layout of a Q3D matrix export.
2. Run the script in AEDT. After **AutoIdentifyNets** the net list must show one net per copper layer plus the core: 13 nets for an eleven-layer board whose core halves are separated by a bondline, 12 when they touch. Fewer copper nets means two layers still touch, and more means a piece of barrel or a pin did not join its layer. Leave the core a signal net. Add a chassis plate as a ground net if the winding-to-chassis terms matter.
3. Solve, then export the capacitance matrix: **Results → Solution Data → Matrix → Export Matrix**.
4. **Design review → Export → Read Q3D layer matrix**. Choose how to treat the core nets (left floating, or grounded) and the file.

The window shows every adjacent copper pair from Q3D beside the app's estimate, the capacitors between the winding terminals, and the barrier, pair and self capacitance. From 7.9.1 the coupling between layers that are not neighbours and the coupling to the core are compared too, because the app's estimate now carries them. The coupling to the reference is Q3D's alone. A matrix from a model solved without its core is met with no core on the app's side.

The terminal capacitors are given twice.

| Reduction | What it assumes | Use |
| --- | --- | --- |
| Voltage rising around each turn | Each layer's capacitances are spread evenly around the turn and the voltage rises evenly from the slit | Compares value for value with the LTspice network, and can stand in for it |
| Every layer at its mean voltage | Nothing beyond the matrix | The part of the result that is Q3D's alone |

The two agree on every charge that passes between windings. They differ in the energy held inside a winding. For the ER23 part used below (5 turns against 2 turns × 3 sheets, eleven layers) the app's own layer matrix gives 134.3 and 138.7 pF between the winding terminals with the voltage rising around the turn, and 136.5 pF for all four with layer means. The self capacitance of the primary is 45.7 and 43.9 pF.

A core net is removed by requiring that it carries no net charge, which is what a floating core does. Choosing **grounded** makes it part of the reference instead. A net named `CHASSIS` or `GND` is the reference.

The reader takes the full Q3D export or just its table under any title line, with cells separated by tabs, commas or spaces, in the Maxwell form or the SPICE form. It takes the unit from the `C Units:` line. When the file states none it assumes pF, or farads when the numbers are plainly farads. If that puts the layers more than ten times off the app's own estimate, it takes the unit that fits instead. Either way the window says in red that the unit was not stated.

Two limits. The reduction still assumes an even voltage rise around each turn, so what a slit, a tab or a via does to that profile is not in it, and a predicted cancellation between two windings is not confirmed by this check alone. And the script is checked here only by replaying it against a stand-in for the AEDT scripting interface. The one-net-per-layer script is byte for byte the 7.9.0 script, which was solved in Q3D for the forward transformer above; the figures in the table of the previous section come from that solve. A file without a square table that has the net names across the top and down the side is refused, with a message that says what was not found.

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

With up to three windings, each is drawn as IN, series resistor, leakage inductor, winding inductor, OUT.

| Element | Value | Same number as |
| --- | --- | --- |
| `R_<winding>` | DC resistance at the chosen temperature, link vias included | **DC resistance** |
| `L_<winding>` | turns² × A_L. All winding inductors are coupled at K = 1, so `L_P1` is the magnetizing inductance seen from P1 | **Inductance and coupling** |
| `Llk_<winding>` | Leakage inductance of that winding | **Inductance and coupling** |
| `C_<winding>` | Capacitor across the winding's terminals, one element of the capacitor network | see below |
| `C_<a>i_<b>i`, `C_<a>i_<b>o`, `C_<a>o_<b>i`, `C_<a>o_<b>o` | Capacitors between the IN (i) and OUT (o) terminals of two windings | see below |

The phase dot is the IN terminal of each winding. For two and three windings the inductance matrix is one shared magnetizing path plus one leakage inductance per winding. When one winding sits between two others, its leakage value can come out negative. The export then writes each winding's self inductance and one coupling factor per pair, and says so in the schematic, in `README.txt` and in the closing message. Four windings always use that form, because six pair leakages do not fit four leakage inductors. **Leakage inductance as → coupling factors** selects it for any design.

### The capacitor network

The potential of every winding is taken to rise linearly from its IN terminal to its OUT terminal: one turn's share per turn, and linearly around each turn starting at that layer's slit. That is the profile **Winding capacitance** already uses for the one winding it drives. With all windings carrying their voltages at once, the field energy of the stack is a quadratic form in the terminal voltages, and a quadratic form of that kind is exactly a network with one capacitor between every two terminals. For two windings it is the six-capacitor model: one capacitor across each winding and four between them. From 7.9.1 the energy includes the layers with one layer between them and the path through the floating core, as described above. `export_ltspice(strays=False)` writes the 7.9.0 network.

What this buys is the charge that passes between windings. It depends on both winding voltages and on which ends face each other, and a pair capacitance tied between two terminals cannot follow that. For an ER23 transformer of 5 turns against 2 turns × 3 sheets on eleven interleaved layers (2 oz copper, 5 mil polyimide, ungapped 3C95), the charge pushed into the secondary per volt across the primary is

| Quiet ends | Network | 7.7.0 lumped form |
| --- | ---: | ---: |
| P1 OUT and S1 OUT, or both IN | 164 pC | 328 pC, or 0 pC |
| P1 OUT and S1 IN, or the reverse | 382 pC | 546 pC, or 218 pC |

The test bench shows the same thing. Its other windings float, each tied to ground through `RGND` = 1 GΩ, and `.param RGND=1u` grounds their OUT terminals instead. Grounded, the bench reads the first row of the table directly: `I(Rgnd_S1)/(2*pi*freq)` on the open-secondary trace is the charge pushed into S1 per volt across P1, 164 pC for the network and 328 pC for the lumped form. The bench notes give the figure and the frequency band where it reads true. A winding whose charge is only a small remainder of larger terms is left out of that note.

The first resonance moves with it. With the secondary floating it is near 2.0 MHz in both forms (2.03 MHz for the network, 2.06 MHz lumped). With the secondary grounded it is 1.48 MHz for the network and 953 kHz for the lumped form, which puts 250 pF at the primary where the field energy gives 104 pF. These are higher than the 7.9.0 figures (1.62 and 1.17 MHz) because the primary inductance is now built on the catalog A_L of 4,460 nH/turn², 111.5 µH in place of 177.9 µH.

Single values can be negative. In an interleaved stack the capacitor across each winding usually is, because most of the energy sits between the windings and depends on the difference of their voltages. The network as a whole always stores positive energy.

Measured the way **Winding capacitance** defines its numbers, the network returns them: the self capacitance of a winding with the others floating, the pair capacitance with each winding shorted on itself, and the barrier capacitance. `README.txt` lists them beside the elements.

**Capacitance as → lumped at the terminals** writes the 7.7.0 circuit instead: the self capacitance across each winding and each pair capacitance between the two IN terminals.

### Limits

The circuit has no core loss, no AC resistance, no dielectric loss and no saturation: the inductors are linear and the resistance is the DC value at every frequency. The parasitic resonances are therefore almost undamped, and a transient run rings longer at them than the hardware does.

The capacitor network comes from the plates of neighbouring layers, the layers with one layer between them and the path through a floating core, with a uniform capacitance around the turn and a voltage that follows the turn count. A core tied to a chassis adds a path to ground that does not appear. The first resonance depends on what the other windings are tied to, so the bench gives it twice: with them floating, and with their OUT terminals grounded.

LTspice adds a hidden 1 mΩ in series with any inductor that is not named in a K statement, and a parallel damping resistance unless that is switched off under **Tools → Settings → Hacks** (**Control Panel → Hacks!** in LTspice XVII). The inductors that would get the 1 mΩ carry `Rser=0`. Every winding needs a DC path to ground in the host schematic. For an isolated winding a large resistor from one terminal to ground is enough.

The files were checked by reading the drawn schematics back with an independent reader and solving the resulting network. Resistance, inductance matrix and leakage agree with the analysis windows to the six digits written. The drawn capacitors reproduce the field energy and the charge on each winding for arbitrary terminal voltages, against closed forms for the plates, the far layers and the floating core, and reduce to the reported self, pair and barrier values. The stated resonances equal the natural frequencies of the drawn inductors and capacitors. The 7.7.0 export was opened and run in LTspice. The capacitor network of 7.8.0 and later, with its negative values, has not been run in LTspice. 7.9.1 changes element values and notes, not the file format.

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

The example files are saved in the 7.6 format and are unchanged. They keep the 0.6 mm uncoated spacing and the zero bondline they were built with. The worksheet in `examples/RUN_GUIDE.md` carries the 7.10.0 numbers, which are the 7.9.1 numbers with the **AC resistance** table added.

In **Operating point**, a known, signed starting flux density can be supplied in mT. A gapped transformer or an inductor with no starting field supplied reports flux swing only. For an ungapped transformer with that field blank, the displayed absolute result assumes a zero starting flux density. Verify that assumption against the reset waveform.

The copper loss uses a textbook waveform for each winding, scaled to the RMS current entered: flat pulses, a flyback's two ramps, or DC with a triangular ripple. A real converter's currents differ from these in their edges, their ringing and the magnetizing current of a forward transformer, so for a loss budget enter RMS values from a circuit simulation and treat the result as an estimate. The layer model is one-dimensional. It leaves out the crowding at slits and tabs, which the **3D AC factor** stands for, and the field of a gap, which makes the AC loss of a gapped part a lower bound. **AC resistance** works at one frequency, with the balanced set of currents unless a drive is entered.

## Older settings files

Files from every earlier version load. 7.6.0 saves settings version 3, which 7.5.0 and earlier cannot open, so keep a copy of a design you still need in an older release.

| Saved by | What 7.6.0 does on load |
| --- | --- |
| 7.4 and 7.5 (version 2) | Keeps the saved corner radius as an entered value. Drops **Maintain core fit**, so the cut-out height returns to the entered margin. Sets the leg-opening margin equal to the window margin. Ticks **Global margin** when the four saved cut-out margins were equal. Ticks **Conformal coating** when the saved spacing is below 0.6 mm. |
| 7.3 and earlier | The same, with the corner radius automatic. |

A version 2 design with an R0.50 corner reopens with a 12.900 mm cut-out instead of 14.297 mm. Review the via check before exporting it again.

## Exports

KiCad and DXF write the cut-out as lines and circular arcs. The Maxwell, Q3D and Maxwell Eddy scripts cut the board with the same contour and build each outer leg and plate as a swept profile of the nominal ferrite outline. The Allegro SKILL export approximates arcs with line segments to a maximum chord deviation of 0.0001 mm before coordinate rounding. In the solver export forms, an **Outline sampling step** of 1 retains every winding vertex.

With **Nets: one per layer** the Q3D script cuts every via barrel between the layers it joins, by one dielectric thickness centred between the two copper faces, so no two layers touch.

Every CAD file and every solver model script of 7.10.0 is byte for byte what 7.9.1 and 7.9.0 write, apart from the version line. In the reference file beside a Q3D script, 7.10.0 changes the open-winding AC resistance matrix as described above. 7.9.1 changed the other reference values: the expected layer matrix carries the far-layer and core terms, and the expected matrices of an ungapped design name the catalog A_L beside the ideal-mating value the model has. If a reference cannot be calculated for a design, the script is still written and the reference file says what is missing.

The generated scripts were checked here by running them against a recording stand-in for the AEDT scripting interface. For this release nothing was run in AEDT, LTspice, KiCad or Allegro.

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
- New in 7.10.0: `ac_resistance_matrix()` returns the matrix (`R_ohm`), one matrix per winding for the heat in its own copper (`regions_ohm`) and the model label. `matrix_copper_loss()` applies them to a drive, signed or as complex phasors, and returns the watts and effective resistance of each winding, the total and its diagonal and pair terms. `acr_drive()` resolves the drive of a report and `ac_resistance_report()` writes it as text. `render_acr_fig(winding_currents=…)` returns `drive`, `matrix`, `sweep` and `report` beside the 7.9.1 result. `ac_open_r_matrix()` is now a wrapper on `ac_resistance_matrix()`: it accepts one winding, takes `gap_mm`, `t_adh_um`, `mat`, `pcb_bottom_clearance_mm`, `mmf_return` and `mating`, and returns the 7.9.1 values with `mmf_return="face"`. `decompose_q3d_acr()` takes the same placement arguments. `mmf_return_above(mating="ideal")` places the return for a set whose faces touch. `figure_acr(view=…)` draws either view. `test_ac_matrix.py` holds the checks for these changes.
- New in 7.9.1: `operating_point(waveform=…)` takes `"auto"` (the default), `"pulse"`, `"flyback"`, `"ripple"` or `"sine"`; a script that relied on the 7.9.0 copper loss must pass `waveform="sine", mmf_return="face"`. `ac_resistance(mmf_return="face")` is the 7.9.0 rule for a net MMF. `resolve_A_L_nH(mating="ideal")` is the 7.9.0 value for an ungapped set. `winding_capacitances()`, `winding_capacitance_network()` and `layer_capacitance_matrix()` return the 7.9.0 values unless `core=` is given; `export_ltspice()` and `ltspice_model()` take `strays=False` for the 7.9.0 capacitors. `coupling()` returns `leakage_form` and `leakage_H`. New functions: `leakage_matrix()`, `mmf_return_above()`, `waveform_spectrum()`, `ideal_winding_waveforms()`, `copper_loss_waveforms()`, `stray_capacitances()`, `catalog_A_L_nH()`. `CoreDims` gains `A_min_mm2`. `test_audit_fixes.py` holds the checks for these changes.
- New in 7.8.0: `winding_capacitance_network()` returns the capacitance matrix between the winding terminals. `export_ltspice()` and `ltspice_model()` take `capacitance="network"` (the default) or `"lumped"`. A script that relied on the 7.7.0 capacitors must pass `capacitance="lumped"`.
