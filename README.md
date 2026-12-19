# Planar Magnetics Studio 7.29.0

**Magnetic return and quadrature loss.** The [angular return model](MAGNETIC_RETURN_729.md) resolves nonuniform eddy currents around closed ER and EQ foils, including open-winding heat. The [Maxwell experiments 11–15 kit](maxwell_tests/validation_11_15/README.md) compares saved solves against the new predictions and preserves the phase-dependent loss split between the PCB and leads. Use the updated reader with an existing solution to refresh its comparison.

This release also checks passive reference matrices before comparison, carries the bondline through the capacitance and Q3D paths, preserves half-ounce copper thickness in KiCad and improves the 1D estimate of harmonics above the cutoff when winding waveforms differ. See the [release audit and validation limits](AUDIT_7_29.md).

**Graphical Maxwell Circuit.** The build script opens an editable **Foil_Circuit** design with one page per winding. Inspect the circuit without solving or open [the PM_FWX_01 preview](maxwell_tests/foil_circuit/PM_FWX_01_Foil_Schematic_v7.28.1.svg) outside AEDT. The script checks and attaches the drawing’s exported netlist. Use **Design review → Export → Maxwell foil circuit** to test how current divides among parallel layers. The fixture connects a solid ring per foil and drives one selected winding. Open **Compare foil currents** to see individual peak current, phase, copper loss and winding totals against the saved Studio prediction. [Run the PM_FWX_01 example and review the limits](FOIL_CIRCUIT.md).

**Transverse foil currents and edge effects.** Both Coupled foil models now allow eddy currents to turn through the copper thickness near an edge. In **Design review → AC resistance → Drive and model**, **Foil Jz loss** shows the through-thickness component already included in the winding loss. It is sensitive to edge resolution. See [the field equations, limitations and reproducible checks](TRANSVERSE_CURRENTS.md).

**Magnetic return for gapped cores.** Both Coupled foil models and the closed-ring benchmark now use the same 3D ferrite return for matching ER or EQ halves as the center gap or adhesive thickness approaches zero. See the [magnetic return model, checks and limits](MAGNETIC_RETURN.md). The saved Maxwell comparisons below describe earlier solver versions.

**Design review → Harmonics & RLC** calculates winding losses at each harmonic of a switching waveform and models current redistribution through the layer capacitances. Open it from **Operating point** to carry over the current inputs. The original 1D operating-point result stays available for comparison.

To try it, load [the gapped flyback](examples/02_flyback_gapped.json), select **Harmonic loss → Current file**, then open [05_flyback_currents.csv](examples/05_flyback_currents.csv). Set **Highest harmonic** to 21 and select **Calculate**. For a sine, set S1 to zero to investigate open-winding heat. See the [walkthrough, equations and validation limits](HARMONICS_RLC.md).

Select **? Help** in a design stage, analysis or export, or press **F1** in a field. The 32 offline topics cover winding setup, solver choice, waveforms, matrix interpretation and export conditions. At smaller sizes use the **Inputs** tab and the **Show** list. See the [audit, corrections and validation limits](AUDIT_7_22.md).

**Coupled foil** is the default in **Design review → AC resistance**. It solves AC resistance and inductance together at one frequency. Select **Standard** or **Fine** under **Field mesh** and choose **Recompute** after changing inputs. The operating-point calculation, circuit exports and toolkit API retain their existing defaults.

**Coupled foil + plated vias** is an experimental option for drilled vias in AC resistance and Harmonics & RLC. It resolves foil, pad and barrel currents. The boundary comparison also couples the straight leads to the board. See the [model and setup](PLATED_VIAS.md) and the [three-drive Maxwell 2026 R1.4 comparison](MAXWELL_2026.md). At 500 kHz and 100 °C the largest remaining discrepancy is P1 heat with only S1 driven.

In the [7.21–7.24 Coupled foil benchmarks](WINDING_FIELD_BENCHMARK.md) on PM_FWX_01 at 500 kHz and 100 °C, both mesh settings put the reconstructed PCB resistance entries and the boundary-lead R and L entries within 5% of the saved Maxwell values. The largest fine-mesh boundary error was 4.04%. The jumper secondary resistance fell 5.22% low on the fine mesh. Balanced PCB heat, short-circuit inductance and individual winding heat need separate checks.

Planar Magnetics Studio exports the physical winding to KiCad, DXF, Maxwell and Q3D from one definition of its straight sides, circular caps and tangent fillets.

## Compare Studio with Maxwell

1. Load [PM_FWX_01_settings.json](PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json) and continue to **Design review → AC resistance → Maxwell comparison**. The sample opens at 350 kHz. Select **Use 500 kHz / 100 °C** to solve at the saved Maxwell operating point.
2. Choose the same **Terminals** used in Maxwell. The tab starts on **Boundary terminals** for the sample. For other designs, it starts on **Device terminals**.
3. Select **Primary only**, **Secondary only** or **Balanced** to reproduce a saved excitation. The balanced preset drives P1 at +1 A peak and S1 at −2.5 A peak. The table shows +0.707107 and −1.767767 A RMS. Presets change the comparison only. Select **Use AC inputs** to follow the drive in the main window.
4. Read the AC resistance (mΩ), inductance (µH) and winding loss (mW) tables. **Copy comparison** puts the active tables, signed currents and setup on the clipboard for a spreadsheet.

| Terminals | Copper included | Saved PM_FWX_01 references |
|---|---|---|
| Device terminals | Studio winding ports and inter-turn links | No matching measurement. The closed-ring benchmark has different copper geometry. |
| Top-fed PCB | Board with terminal vias | R reconstructed from three heat reports and per-winding heat for each drive. No PCB-only L was recorded. |
| Jumper terminals | Top-fed PCB plus pins and closure arc | R and balanced heat. The displayed L values are diagnostic because Studio omits the jumper field. |
| Boundary terminals | Top-fed PCB plus straight leads to the boundary | R, L and winding heat including leads. The plated solver couples lead and board currents. Other solvers use fixed board currents. |

For the sample with **Coupled foil + plated vias** at 500 kHz and 100 °C, select **2026 R1.4** under **Maxwell data** for either **Boundary terminals** or **Top-fed PCB**. The latter excludes lead heat while retaining the lead field for this comparison. The original results remain available.

![PM_FWX_01 boundary comparison on the standard mesh](docs/maxwell-comparison.png)

Signed error is 100 × (Studio − Maxwell) / |Maxwell|. Green includes ±5%. A dash indicates an unavailable or unscored value, including a zero reference. Each mutual entry counts once. The total uses the sum of measured winding losses when available. Otherwise a complete Maxwell R matrix gives the total through IᵀRI. That calculation cannot recover the individual winding losses.

For your own design, match winding polarity and units, then choose **Enter Maxwell…**. Leave unavailable readings blank. The tab keeps custom values in this window for the selected terminals, frequency and temperature. Winding heat also requires the same signed RMS drive. **Reset** clears the custom set for those terminals and operating point. The saved cases only appear for matching designs and conditions. Values from Maxwell have no effect on the Studio solution.

## Compare three Maxwell Eddy Current winding models

Open **Design review → Export → Maxwell Eddy Current (3 scripts)**. Enter the solve frequency, copper temperature and peak current per primary, then choose a folder. Each script builds an independent conventional Maxwell 3D Eddy Current design. In AEDT choose **Tools → Run Script**, then analyze **Setup1**. The models share the core, foil elevations, outer vacuum boundary and adaptive frequency.

| Script suffix | Modeled copper |
| --- | --- |
| `_eddy_jumper.py` | Actual PCB windings and via clusters, with above-board jumpers. |
| `_eddy_boundary.py` | Actual PCB windings and via clusters, with separate conducting leads ending on the vacuum wall. These leads contribute to measured resistance and leakage. |
| `_eddy_rings.py` | One solid annulus per occupied foil. Internal coil terminals and series/parallel matrix connections reproduce the winding topology with ideal connections. |

Read **Winding R**, **Winding L** and **Balanced copper loss**. The ring reports use the electrically connected winding ports. Its individual-foil field plot corresponds to the applied single-foil excitation. In the PCB cases, **Loss Table 1** also shows the heat in each driven winding and its fixture. [Three standalone PM_FWX_01 scripts for 500 kHz and 100 °C](maxwell_tests/eddy_comparison/README.md)

## Maxwell measurements at the winding pads

In **Export → Maxwell winding model (single script)**, use **Winding terminals** to choose the excitation at the winding ends.

| Winding terminals | Measurement |
|---|---|
| **Copper jumpers** (default) | Conventional Eddy Current fixture, with copper pins, closure arcs and a frequency sweep. |
| **Transient A-Phi pad ports (2024 R2+)** | Jumper-free measurement at the PCB pads. Maxwell drives sinusoids at the selected frequency. Studio's generated script extracts AC resistance from average PCB copper loss over settled cycles and short-circuit impedance from terminal waveforms. |
| **Jumper-free pad ports** | Frequency-domain pad measurement for AEDT 2025 R2 with its AC Magnetic A-Phi beta feature enabled, or AEDT 2026 R1 and later. |

Both pad-port modes require Maxwell 3D and HFSS 3D Layout. They excite the IN and OUT via clusters on the top board surface. **PCB annular lands** models the fabricated board. Choose **Match jumper-model barrels** for the same internal foil and barrel copper as the original fixture. For a transformer, choose the driven and shorted windings and the peak drive current.

For PM_FWX_01 in **AEDT 2024 R2**, run the standalone transient script as downloaded. It builds the five-turn/two-turn transformer with matched barrels at **500 kHz and 100 °C** in a fresh Maxwell project for each solve. The transient script imports the ferrite and windings as one layout component. To validate the first case and generate its initial mesh before taking time steps, set `PRECHECK_ONLY = True` near the top of the file. [2024 R2 transient script](maxwell_tests/pm_fwx_01_transient_pad_ports.py) · [Run instructions](maxwell_tests/README.md#run-the-2024-r2-transient-pad-port-comparison) · [Frequency-domain script](maxwell_tests/pm_fwx_01_pad_ports.py)

## AC resistance and winding stackup

Open **Design review → AC resistance**. Set copper temperature, frequency and signed RMS winding currents, then select **Recompute**. Positive current enters the IN terminal. Each result uses the selected solver.

| View | What to read |
|---|---|
| **R matrix** | The winding-port copper resistance matrix in mΩ. A diagonal includes the heat in every winding when that port is excited with every other port open. Opposing currents can reduce the total loss through the mutual terms. |
| **Winding losses** | Copper heat in each winding for the currents entered. Set primary current to 1 A RMS and secondary current to 0 A to see heating in the open secondary. |
| **Stackup** | The net current magnitude and phase and the watts in each foil, in physical board order. Link-via loss contributes to the total copper loss. The magnetic energy stored in each interlayer space is reported in joules. A space with substantial stored energy is a candidate for a spacing or winding-order comparison. |
| **Foil regions** | Select **Coupled foil** or **Horseshoe sheet** to see how much copper loss occurs on either side of the winding and in its projecting tips for the entered winding currents. |
| **Short circuit** | Choose a driven and shorted winding. The driven port carries 1 A RMS, the shorted winding has zero terminal voltage and every other port is open. Read the input resistance, apparent input inductance and complex current ratio. Select a sweep solver to see how the short-circuit resistance and inductance vary with frequency. |

Each spacer extends from one occupied foil face to the next over their common winding width. A blank layer between these foils contributes to the same dielectric span. Its energy is the cycle average for the entered RMS currents. The total displayed spacer energy covers these regions only. The core, copper and the space outside the winding footprint can store additional energy, especially with an open winding.

### Coupled foil

The same set of currents describes redistribution in the plane, through the copper thickness and between parallel foils. The calculation includes the slit, individual contact rims, via barrel paths and their partial inductances. The coupled model needs SciPy and runs at one frequency per solve.

For matching ferrite halves, the 3D return includes the center-post cut and the adhesive joint. Adhesive separates the outer legs as well as the posts. The potential drop at the joint drives a fringing field in the winding window. Asymmetric pairs such as ER + I retain the axisymmetric approximation. See **Drive and model → Magnetic return** for the calculation used. The PCB models report the axisymmetric part of spacer energy. The angular ring model also includes the nonuniform field energy in each spacer.

For the Maxwell comparison, use the same core, material, layer stack, position, frequency and temperature. The UI accepts **RMS** currents. Divide Maxwell peak currents by √2 for comparable watts. For PM_FWX_01 the balanced case uses +0.707107 A and −1.767767 A RMS.

### Comparing horseshoe and terminal designs

Select **Horseshoe sheet** in **AC resistance**, enter the signed RMS currents at the frequency of interest, and choose **Recompute**. For a 5:2 transformer carrying balanced currents, for example, enter +1 A and −2.5 A RMS. The **Foil regions** view shows the heat on each occupied layer. Change the terminal geometry, layer order or parallel connections, then compare watts at the same frequency, temperature and drive. Use **Short circuit** for the separate case of a zero-voltage secondary.

The three foil regions use the winding's terminal direction. **Opposite** covers the half-plane away from the terminals. **Facing** covers the terminal side up to the nominal outer radius measured along that direction. **Tips** covers copper beyond this line. The three values add to the foil loss. Link and terminal barrel losses are reported separately. Two 1 mm² mirror probes sample copper inside the first two regions at local x = 5–6 mm and |y| = 3–4 mm. Their position is fixed in millimetres, so a different size or shape can place a probe partly or completely outside copper.

The horseshoe solve uses the actual slit, pads and barrel positions and solves frequency-dependent current redistribution between and within the sheets. The radial–axial field model supplies the rotationally symmetric core, gap and through-thickness response. The in-plane calculation uses a reduced set of sheet currents in free space. Regional heat is the sum of the two contributions. Local interference between those fields, angular variation of the ferrite response and magnetic coupling from an external jumper are approximations or omissions. For mesh and Maxwell comparisons see the [winding-field benchmark](WINDING_FIELD_BENCHMARK.md).

### Comparing the PCB with a Maxwell fixture

In **Short circuit**, the device result uses Studio's winding ports. The fixture comparison feeds both terminals of each winding from the top face of the PCB, as the exported Maxwell jumper does. Studio solves current division again with the resistance of each barrel segment between foil taps. Horseshoe sheet and Coupled foil also include the partial inductance of the axial paths. Coupled foil resolves skin and edge currents across the jumper arc. It then adds the series copper resistance of the external pins and closure arc and solves for the shorted winding current. The comparison reuses the axisymmetric solution for both terminal connections.

Read the winding loss breakdown to see how much heat falls in foils, inter-turn links, terminal barrels and the above-board fixture. All displayed powers use 1 A RMS at the driven port. For a Maxwell test with 1 A peak, divide those powers by two. The closure model estimates copper resistance only. The apparent inductance at the device ports excludes the magnetic field of the external pins and arc.

**2D field** resolves copper current across foil width and thickness, includes physical gap and bondline fringing, and solves the complex currents in parallel foils. The nominal angular extent of the ER/EQ yokes and return legs enters an axisymmetric model. Slits, tabs, terminal fixture loss, angular field variation and AC redistribution within via barrels limit comparison with a 3D model.

**1D foil network** is a faster comparison for stack order and parallel sharing. It accounts for through-thickness diffusion and field energy between layers, then solves the series/parallel connections for complex foil currents. It uses a cylindrical 1/r field across the annulus, geometric barrel resistance and no local gap fringing. Use **2D field + sweep** or **1D foil network + sweep** for a frequency sweep. **1D layers** retains the earlier equal-share Dowell analysis. **Operating point** continues to use its own 1D harmonic copper-loss calculation.

At 500 kHz and 100 °C, the 5:2 PM_FWX_01 transformer's 2D matrix gives 30.58 mΩ at the primary with the secondary shorted. Reducing the Maxwell matrix for the same terminal condition gives 47.32 mΩ. With 1 A peak primary current, those values correspond to 15.29 and 23.66 mW. The separately solved balanced Maxwell excitation produced 23.62 mW. Reported open-circuit self inductance and the apparent inductance seen with a short are distinct terminal conditions.

To reproduce the direct comparison in AEDT, open the solved PM_FWX_01 eddy-current design at 100 °C and run `maxwell_tests/pm_fwx_01_direct_short.py` from **Tools → Run Script**. The script creates a separate test project. The bench guide describes the required winding names, test fixture and exported results. [Maxwell test instructions](maxwell_tests/README.md) · [Studio benchmarks](WINDING_FIELD_BENCHMARK.md)

If you already have the solved direct short, open its saved project and use the [saved-field diagnostics](maxwell_tests/README.md#if-the-direct-short-is-already-solved) to inspect copper loss, branch currents, and magnetic energy. You can compare the native test CSV against both Studio terminal models locally with `python benchmark_winding_field.py --direct-short-csv path/to/short_circuit.csv`.

## KiCad terminal solder mask

Open **Design review → Export → PCB artwork**. Select **Expose winding terminals for soldering** if you want to solder leads to the device, then choose **KiCad board**. The checkbox starts off and remembers your selection during the current session.

| Checkbox | Solder-mask artwork |
| --- | --- |
| Off (default) | The winding terminal lands are covered on both faces. |
| On | The front and back masks expose the existing annular land around every plated hole in each winding’s IN and OUT terminal clusters. The intermediate turn-link vias stay covered. |

Both settings produce the device copper, plated-hole pattern, board outline and two-sided pin markings. Each terminal retains the chosen number of vias at its original location. For the supplied 5:2 forward transformer the primary terminals are pins **1** (dot) and **6**, and the secondary terminals are **7** (dot) and **9**. Pins 2–5 and 8 are intermediate connections. With the sample’s four vias per terminal, the selected option exposes 16 annular lands per face.

The standard KiCad export replaces the separate test-board export in 7.12.0. Existing design settings open directly.

## Earlier engineering revisions

7.10.1 corrects what the independent engineering audit of 7.10.0 found. It adds no analysis. Each correction started from a case the audit worked through, and each case is now a test. The copper loss of **Operating point**, the reduction of a Q3D layer matrix, the inductance bands, the capacitance of a board with blank outer layers and the EEQ 25 and EIQ 25 inductances change, and the table below lists the changes for the three examples. DC resistance, AC resistance and its matrix, the verdicts of the via check and all artwork geometry are the same as in 7.10.0. Settings files load unchanged.

## What 7.10.1 corrects

**Operating point**

- **A harmonic sum that stops short.** The copper loss summed the harmonics of each winding current up to 20 MHz, 200 of them at most, and stopped. A narrow pulse has most of its AC current beyond them, and that part cost nothing. Forward pulses 5.7 ns wide at 350 kHz, with 1 A and 2.5 A RMS, showed 12.47 mW where the same RMS dissipates 29.33 mW in the DC resistance alone. The AC current squared that the sum does not hold is now billed at the resistance of the top harmonics. **Results** shows the share inside the sum and the watts billed for the rest. Below 95 % inside the sum the badge is amber, **COPPER LOSS IS A LOWER ESTIMATE**, and the copper tile says **LOWER BOUND**.
- **Currents that the volt-seconds do not allow.** Each winding's waveform was scaled to whatever RMS was entered, so an energized inductor with 0 A entered passed every check. The window now sets the entries against the ramp that its own volt-seconds drive. An inductor or a flyback primary needs at least ripple × √(D/3) RMS. In a continuous flyback the other windings must take over at switch-off the ampere-turns the primary holds, within 10 %. A mismatch gives an amber badge, **CURRENTS DO NOT FIT THE VOLT-SECONDS**, ahead of any pass. The status line, **Results** and the report name the entry and what would fit. The numbers are still shown.
- **Start flux.** With **Start flux** blank, zero is assumed for forward pulses and for a sine on an ungapped transformer only. With the flyback or the ripple waveform on an ungapped core the window reports the swing and no peak.
- **Flux bar.** The bar printed the peak at A_e beside a percentage taken at A_min: 108 % beside 485 / 510 mT for an EEQ 30. Both are now at the smallest section, 551 / 510 mT, marked "at A_min".
- **Signed DC, and Copy.** **Results** shows the DC part of each current with its sign. After an input is refused the earlier result stays on screen, and **Copy results** now puts a line ahead of it that says whose result it is, and keeps the red status line.

**Read Q3D layer matrix**

- **The reference.** The paths from every layer to the reference, which is the ground nets and the solver's far boundary, were struck out of the values seen from outside. That holds for a grounded reference. Left floating, as around a part on a bench, the reference carries no net charge and couples the layers in series: 10 pF between two windings with 20 pF from each to one isolated conductor is 20 pF across the windings, and the window showed 10 pF. The dialog now asks for **Core nets** (left floating, or part of the reference) and for **Reference** (left floating, or grounded). Both open on floating. The report, the tiles and the tables say which was used. The reductions of 7.10.0 and earlier are the grounded choice.
- **What is read.** A table under another quantity's title, or with inductance, resistance or conductance units and no capacitance unit, is refused. So is a matrix that no set of conductors can have: a negative diagonal, or a row sum or an eigenvalue more than 2 % below zero. A file that states no unit is refused until **Values in** names one.
- **The app's own file.** `<name>_expected_layer_matrix.txt` read back is the app's estimate and not a solve. The heading, the badge, the chart and the tables now say so.

**Inductance and coupling**

- **Tolerance of the set.** The band of the magnetizing inductance used the material's µi tolerance, ±20 % for 3F36. The catalog lists the finished ER23/3.6/13 set at ±25 %: three turns are 16.875 to 28.125 µH, where 18 to 27 µH was printed. The band now takes the tolerance of the set when the catalog has one and carries it through a gap, where it narrows as the gap takes over.
- **Three windings.** With one leakage inductance per winding, three windings can come out with a negative one large enough that the inductance matrix is not passive. **Inductance and coupling** and the LTspice export stopped on such a design. They now use the window-energy matrix that four windings use, say so, and keep every pair leakage.
- **Pair leakage** is labelled with its condition: equal and opposite ampere-turns in the pair, the other windings open.

**Exports**

- **Maxwell eddy script.** Every source stood at 0°, which is right for sheets on the app's own start axes. With other start axes a primary and a secondary could circulate the same way, and the script now sets 180° where the sheets call for it. Start axes other than the app's own can only be set from a script that calls the toolkit (`Winding(axis_deg=…)`), so an eddy script written from the app keeps its phases. The voltage-drive note names the inductance its currents rest on and gives the figure on the catalog A_L beside it. A new note lists the sweep points outside the band of the one core-loss coefficient set.
- **LTspice.** The decade sweep of the test bench stepped over the first parallel resonance: 169.8 kΩ at the nearest point, 199.7 MΩ at the peak. The bench now carries a commented linear sweep around each estimated resonance, with a note on how to run it. The charge on the isolation capacitor is given as a magnitude with its sign stated. Files are written to one side and moved into place, so an export that fails leaves the earlier files whole.
- **KiCad.** Under KiCad's default copper-to-edge clearance, a zone refill took 4.09 % of the copper off each example board. The export derives the rule from the artwork, 0.29 mm for copper drawn 0.300 mm from its cut-outs. It writes the rule to a `.kicad_pro` beside the board when none is there and repeats it in the title block. A project file that already exists is left alone.

**Geometry, capacitance and catalog**

- **The cut-out as routed.** The outline has a sharp junction where the leg-tip flat meets the window arc, and a cutter of the corner radius leaves a fillet there. **Dimensions** and the via check now show the core clearance against that fillet beside the clearance as drawn: 0.0595 mm for 0.0750 mm on ER23 with an R0.60 cutter. Margins that clear on the drawing and interfere as routed are refused, with the figure. The verdict on the fit, and the exported outline, are still those of the drawing.
- **Blank outer layers.** A blank layer between the last copper and the core face was counted as air in the capacitance to the core. It is board, in series with the air. The lower face of the forward example goes from 1.963 to 2.333 pF.
- **Loss tangent.** R_p is taken from the part of each capacitance that lies in the board. The part through air to the core has none.
- **EEQ 25 and EIQ 25.** Their inductance factors now follow the TDK data sheet of October 2022 and are higher than those of the 2019 brief the catalog carried: 5,400 nH for two EQ halves in N87, where the catalog had 4,700. N95 is added. The audit read 18.1 ± 0.3 mm for the leg opening. That sheet prints 18 ± 0.3 for the depth of the core and "14.5 min." for the opening, so the 14.4 mm of the catalog stays.

**Small windows.** At 510 × 420, the smallest analysis window, labels of **Operating point**, **DC resistance** and **Winding capacitance** ran into each other and off the edge of the chart, and **Inductance and coupling** and the Q3D comparison lost an axis label. Their type now follows the window down to the largest size at which no line leaves the chart or meets another, and a chart too small even for that, or one that would be drawn with a line cut at its edge, says to make the window larger. The tick marks and the gaps of an axis follow the type, and so do the minor labels of a log axis and, in the gap chart, the halo of the design-gap label and its distance from the point. The smallest type is a size in pixels, so a chart area of the same pixels shows the same chart at any display scaling. On a display scaled to 150 % the title, tabs and toolbar of a 510 × 420 window take more of it, and the charts left with the least room, **Operating point** and **DC resistance**, can ask for a larger window there. The "pF" under the right-hand chart of the Q3D comparison no longer leaves the chart in a window under about 750 px high. A verdict too long to stand beside the title takes the line below it.

**R matrix.** The line under the matrix now reads "of signed RMS currents". For currents that are neither in phase nor opposed the product needs the real part of I(i)* · I(j), which `matrix_copper_loss()` takes.

## Results that move from 7.10.0

The three examples at the operating points of `examples/RUN_GUIDE.md`, 350 kHz and 25 °C. Where one value is given, it is new in 7.10.1.

| Quantity | Forward | Flyback | Inductor |
| --- | ---: | ---: | ---: |
| AC current squared inside the 57 harmonics | 99.22 % | 98.81 % | 100.00 % |
| Copper loss billed for the rest (mW) | 0.1429 | 3.2183 | 0.0001 |
| Copper loss (mW) | 10.7584 → 10.9013 | 60.0118 → 63.2301 | 42.7145 → 42.7147 |
| Copper + core (mW) | 81.6691 → 81.8120 | 102.8651 → 106.0834 | 49.8906 → 49.8907 |
| P1 magnetizing inductance over the ±25 % of the set (µH) | 46.875 to 78.125 | 4.549 to 4.738 | 1.765 to 1.815 |
| P–S barrier capacitance (pF) | 430.90 → 430.92 | 110.89, unchanged | none |
| R_p of the barrier at 350 kHz (kΩ) | 527.6 → 529.1 | 2,050 → 2,063 | none |
| P1 self capacitance (pF) | 28.30 → 28.36 | 10.26, unchanged | 13.53, unchanged |
| R_p of P1 and S1 at 350 kHz (MΩ) | 8.03 → 8.28, 6.27 → 6.29 | 22.16 → 23.57, 9.63 → 9.66 | 16.81 → 17.57 |
| Core clearance as routed with R0.60 (mm), 0.0750 as drawn | 0.0595 | 0.0595 | 0.0595 |
| KiCad copper-to-edge rule (mm), 0.300 as drawn | 0.29 | 0.29 | 0.29 |

The forward example is the one with a blank outer layer, so its capacitances move. The other two keep theirs, and every R_p moves with the basis of the loss tangent. In the forward example's LTspice export the first resonance goes from 4.703 to 4.695 MHz with the secondary floating and from 2.663 to 2.662 MHz with it grounded. With **sine** chosen for **Winding currents** the copper loss is unchanged, since one sine has nothing beyond its sum.

## Earlier in 7.10.0

7.10.0 added the copper resistance matrix to **AC resistance** and stated the drive beside every number in that window. The window takes a current for each winding and has two views, **Winding losses** and **R matrix**. Every other analysis, every CAD file and every solver model script was the same as in 7.9.1. In the reference file written beside a Q3D script the open-winding AC resistance matrix changed; its balanced value did not.

## What 7.10.0 added

- **The drive is stated.** Up to 7.9.1 the window gave one AC resistance per winding and did not say for which currents. They were a normalized balanced set: 1 A in each primary, with the secondaries carrying the ampere-turns that cancel it. The 12.97 mΩ shown for the primary of the forward example holds for that drive. Driven alone, with the secondary open, the same primary presents 13.21 mΩ at its terminals.
- **A current field for each winding**, in signed amperes RMS. Positive current enters a winding at IN, so two windings that oppose each other through the window carry currents of opposite sign. Leave all the fields blank for the balanced set, or for 1 A in the only winding of an inductor. Fill in every field for another drive. 0 leaves a winding open.
- **Winding losses.** The first view lists every winding above the charts: signed current, DC resistance, the watts in its copper and its effective resistance, with the total copper loss. The effective resistance is the watts in that winding's own copper over its current squared. An open winding shows the loss the other windings induce in it and a dash for its effective resistance. The MMF chart and the frequency curves below the table are for the drive shown.
- **R matrix.** The second view shows the matrix in milliohms at the frequency and temperature entered. The copper loss of any drive of signed RMS currents at that frequency is P = Σ R(i,j) · I(i) · I(j), and amperes RMS with milliohms give milliwatts. A diagonal cell is one winding driven alone with every other winding open. An off-diagonal cell says how the fields of two windings add. Beside the grid are the terms that add up to the loss of the drive in the other view, and a band under both states the model. One winding gives a matrix of one cell.
- **The tiles follow the view.** With **Winding losses** they show the total and, for each winding, the ratio to its DC resistance with its current and watts. With **R matrix** they show each winding driven alone and where a net MMF returns, since no drive changes those.
- **Results, Report text and Copy results** carry the drive, the watts, the effective resistances and the whole matrix to six decimals, with the winding names in order, the units, the frequency, the copper temperature, the sign convention and the model the numbers come from.
- **Small windows.** Both views are laid out in the size of their type, and every line is measured in the font in use. In a small window the type gets smaller before anything can overlap. Once it would be too small to read, **Winding losses** names the layers on the axis in place of the layer strip, then leaves the charts out and keeps the table. **R matrix** leaves out its notes, then gives the total of the drive without its terms, and keeps the grid and the model label. A window too small for the table says so. Winding names at the ends of frequency curves that finish together no longer overlap.

## The 7.10.0 copper resistance matrix and 1D model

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
| Outer layer to the core | A plate across the air gap between the outermost copper and the core's back plate, over the copper that lies under the plate, with the same fringe factor as the layer plates. From 7.10.1 a blank layer in between is board in series with the air |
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

From 7.10.1 the parallel resistance of each capacitance, R_p, is taken from the part that lies in the board, since the loss tangent is the board's. A winding whose only capacitance runs through air to the core has no R_p.

Still left out: layers more than one apart (0.05 to 0.2 pF each in the same solves), and any path to a chassis. A core tied to the chassis, or a board near a grounded wall, adds a common-mode path that is not in these numbers. The gap between the board and the core is taken as air; a potted part has more.

Boards with other copper weights, dielectrics or core shapes have not been compared with a field solve. On such a board, check the app against a Q3D layer solve before relying on the last few percent.

## Q3D layer matrix

7.9.0 added a way to check the winding capacitances against Ansys Q3D. The Q3D export can build the model with one net per copper layer, and the app reads the capacitance matrix Q3D exports from that solve and reduces it to the capacitors between the winding terminals, the same network the LTspice export draws. The result is shown beside the app's own estimate.

A field solver holds each net at one potential. With one net per winding, its capacitance matrix gives the capacitance between windings and nothing about the voltage along a winding, so it cannot confirm the capacitor across a winding or how the capacitance between two windings splits over their four terminals. With one net per copper layer it gives the capacitance between every two layers, to the core and to ground, and those do reduce to the terminal capacitors.

1. **Design review → Export → Q3D Extractor**, with **Nets** set to **one per layer**. The script builds every copper layer as its own conductor, named like its turn (`P1_t1_L02`). Each via barrel is cut between the layers it joins and each piece is joined to its layer. The core halves are a conductor. There are no sources or sinks and the setup solves capacitance only. Beside the script it writes `<name>_expected_layer_matrix.txt`: the app's estimate of the matrix, in the layout of a Q3D matrix export.
2. Run the script in AEDT. After **AutoIdentifyNets** the net list must show one net per copper layer plus the core: 13 nets for an eleven-layer board whose core halves are separated by a bondline, 12 when they touch. Fewer copper nets means two layers still touch, and more means a piece of barrel or a pin did not join its layer. Leave the core a signal net. Add a chassis plate as a ground net if the winding-to-chassis terms matter.
3. Solve, then export the capacitance matrix: **Results → Solution Data → Matrix → Export Matrix**.
4. **Design review → Export → Read Q3D layer matrix**. Choose how to treat the core nets (left floating, or part of the reference) and the reference (left floating, or grounded), then the file.

The window shows every adjacent copper pair from Q3D beside the app's estimate, the capacitors between the winding terminals, and the barrier, pair and self capacitance. From 7.9.1 the coupling between layers that are not neighbours and the coupling to the core are compared too, because the app's estimate now carries them. The coupling to the reference is Q3D's alone. A matrix from a model solved without its core is met with no core on the app's side.

The terminal capacitors are given twice.

| Reduction | What it assumes | Use |
| --- | --- | --- |
| Voltage rising around each turn | Each layer's capacitances are spread evenly around the turn and the voltage rises evenly from the slit | Compares value for value with the LTspice network, and can stand in for it |
| Every layer at its mean voltage | Nothing beyond the matrix | The part of the result that is Q3D's alone |

The two agree on every charge that passes between windings. They differ in the energy held inside a winding. For the ER23 part used below (5 turns against 2 turns × 3 sheets, eleven layers) the app's own layer matrix gives 134.3 and 138.7 pF between the winding terminals with the voltage rising around the turn, and 136.5 pF for all four with layer means. The self capacitance of the primary is 45.7 and 43.9 pF.

A core net is removed by requiring that it carries no net charge, which is what a floating core does. Choosing **part of the reference** adds it to the reference instead. A net named `CHASSIS` or `GND` is the reference, together with the solver's far boundary, which shows as the sum of each row of the matrix.

From 7.10.1 the reference has two treatments. **Left floating** removes it the same way, with no net charge on it, so a layer's path to the reference and on to another layer counts in series. That is a part on a bench with nothing grounded near it. **Grounded** holds the reference at zero and leaves its paths out of the values between the winding terminals, which is what 7.10.0 and earlier always did. The two differ only when the layers have a path to the reference. The Q3D figures in the table of the previous section were reduced the grounded way.

The reader takes the full Q3D export or just its capacitance table, with cells separated by tabs, commas or spaces, in the Maxwell form or the SPICE form. It takes the unit from the `C Units:` line. From 7.10.1 a file that states no unit is refused in the app until **Values in** names one; a script can still let `reduce_q3d_layer_matrix()` infer it. A table under the title of another quantity, or with inductance, resistance or conductance units and no capacitance unit, is refused. So is a matrix with a negative diagonal, or with a row sum or an eigenvalue more than 2 % below zero, because no set of conductors has one. The app's own `_expected_layer_matrix.txt` is read, and shown as the app's estimate and not as a solve.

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

The phase dot is the IN terminal of each winding. For two and three windings the inductance matrix is one shared magnetizing path plus one leakage inductance per winding. When one winding sits between two others, its leakage value can come out negative. The export then writes each winding's self inductance and one coupling factor per pair, and says so in the schematic, in `README.txt` and in the closing message. Four windings always use that form, because six pair leakages do not fit four leakage inductors. **Leakage inductance as → coupling factors** selects it for any design. From 7.10.1 three windings whose leakage inductors would make the matrix non-passive are written in that form too, from the window-energy matrix, and the closing message says so.

### The capacitor network

The potential of every winding is taken to rise linearly from its IN terminal to its OUT terminal: one turn's share per turn, and linearly around each turn starting at that layer's slit. That is the profile **Winding capacitance** already uses for the one winding it drives. With all windings carrying their voltages at once, the field energy of the stack is a quadratic form in the terminal voltages, and a quadratic form of that kind is exactly a network with one capacitor between every two terminals. For two windings it is the six-capacitor model: one capacitor across each winding and four between them. From 7.9.1 the energy includes the layers with one layer between them and the path through the floating core, as described above. `export_ltspice(strays=False)` writes the 7.9.0 network.

What this buys is the charge that passes between windings. It depends on both winding voltages and on which ends face each other, and a pair capacitance tied between two terminals cannot follow that. For an ER23 transformer of 5 turns against 2 turns × 3 sheets on eleven interleaved layers (2 oz copper, 5 mil polyimide, ungapped 3C95), the charge pushed into the secondary per volt across the primary is

| Quiet ends | Network | 7.7.0 lumped form |
| --- | ---: | ---: |
| P1 OUT and S1 OUT, or both IN | 164 pC | 328 pC, or 0 pC |
| P1 OUT and S1 IN, or the reverse | 382 pC | 546 pC, or 218 pC |

The test bench shows the same thing. Its other windings float, each tied to ground through `RGND` = 1 GΩ, and `.param RGND=1u` grounds their OUT terminals instead. Grounded, the bench reads the first row of the table directly: `I(Rgnd_S1)/(2*pi*freq)` on the open-secondary trace is the charge pushed into S1 per volt across P1, 164 pC for the network and 328 pC for the lumped form. The bench notes give the figure and the frequency band where it reads true. From 7.10.1 the figure is given as a magnitude with its sign stated beside it. A winding whose charge is only a small remainder of larger terms is left out of that note.

The first resonance moves with it. With the secondary floating it is near 2.0 MHz in both forms (2.03 MHz for the network, 2.06 MHz lumped). With the secondary grounded it is 1.48 MHz for the network and 953 kHz for the lumped form, which puts 250 pF at the primary where the field energy gives 104 pF. These are higher than the 7.9.0 figures (1.62 and 1.17 MHz) because the primary inductance is now built on the catalog A_L of 4,460 nH/turn², 111.5 µH in place of 177.9 µH.

Single values can be negative. In an interleaved stack the capacitor across each winding usually is, because most of the energy sits between the windings and depends on the difference of their voltages. The network as a whole always stores positive energy.

Measured the way **Winding capacitance** defines its numbers, the network returns them: the self capacitance of a winding with the others floating, the pair capacitance with each winding shorted on itself, and the barrier capacitance. `README.txt` lists them beside the elements.

**Capacitance as → lumped at the terminals** writes the 7.7.0 circuit instead: the self capacitance across each winding and each pair capacitance between the two IN terminals.

### Limits

The circuit has no core loss, no AC resistance, no dielectric loss and no saturation: the inductors are linear and the resistance is the DC value at every frequency. The parasitic resonances are therefore almost undamped, and a transient run rings longer at them than the hardware does.

The capacitor network comes from the plates of neighbouring layers, the layers with one layer between them and the path through a floating core, with a uniform capacitance around the turn and a voltage that follows the turn count. A core tied to a chassis adds a path to ground that does not appear. The first resonance depends on what the other windings are tied to, so the bench gives it twice: with them floating, and with their OUT terminals grounded. The bench's decade sweep steps over a resonance this sharp, so the height it shows there is a lower bound of the model's own peak. From 7.10.1 the bench carries, as a comment, a linear sweep of 4,001 points around each estimated resonance, with a note on how to make it the analysis. The part's own peak is lower again, because the DC resistances are the only loss in the model.

LTspice adds a hidden 1 mΩ in series with any inductor that is not named in a K statement, and a parallel damping resistance unless that is switched off under **Tools → Settings → Hacks** (**Control Panel → Hacks!** in LTspice XVII). The inductors that would get the 1 mΩ carry `Rser=0`. Every winding needs a DC path to ground in the host schematic. For an isolated winding a large resistor from one terminal to ground is enough.

The files were checked by reading the drawn schematics back with an independent reader and solving the resulting network. Resistance, inductance matrix and leakage agree with the analysis windows to the six digits written. The drawn capacitors reproduce the field energy and the charge on each winding for arbitrary terminal voltages, against closed forms for the plates, the far layers and the floating core, and reduce to the reported self, pair and barrier values. The stated resonances equal the natural frequencies of the drawn inductors and capacitors. The 7.7.0 export was opened and run in LTspice. The capacitor network of 7.8.0 and later, with its negative values, has not been run in LTspice. 7.9.1 changes element values and notes, not the file format. 7.10.1 adds comment lines to the bench and to `README.txt`, and moves the capacitor values of a board with blank outer layers. Its commented sweeps have not been run in LTspice.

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

The inductance factors of EEQ 25 and EIQ 25 are those of the TDK data sheet "EQ 25/5.6/18 with I 25/2.3/18", series B66481G and B66481K, edition 10/22, from 7.10.1. Their leg opening is still taken from the same shape by another maker, 14.4 mm at the least; the TDK sheet prints "14.5 min." without a label.

EIQ 20 pairs a 20.00 mm EQ half with a 20.35 mm plate. The catalog footprint, the drawings and the solver scripts take the wider plate for the leg's outer face, as before. The mating area used for A_L is the EQ half's own.

## The cut-out corner radius

Blank means automatic: the datasheet's cut-out radius when the sheet has a cut-out drawing (R0.6 for the two Ferroxcube cores), otherwise the smaller core corner radius less 0.2 mm, held at 0.25 mm where the ferrite radius allows it. A radius up to the ferrite radius plus the per-side clearance keeps the corner at least as open as the faces. Above that, the corner becomes the closest point and **Margins** reports the shortfall. A radius that would cut into the ferrite at maximum material is rejected with the face named.

The junction where the leg-tip flat meets the window arc is drawn sharp. A router leaves about 3.5 % of its radius there. From 7.10.1 the app also works out the core clearance against the fillet that a cutter of the corner radius leaves at that junction, with the core at maximum material: 0.0595 mm on ER23 with R0.60, where the drawing gives 0.0750 mm. **Dimensions** and the fit line of the Coil screen, the via check and the command line show it beside the drawn figure. A design that clears as drawn and interferes as routed is refused. A sharp cut-out, and a core whose window arc runs to the leg edge, have no such junction and show one figure. The exported outline is unchanged, so tell the fabricator the cutter radius the figure assumes.

Cut-out margins are diametral. At 0.15 mm the core clears the board by 0.075 mm per side. A 0.20 mm Global margin reproduces Ferroxcube's recommended ER23 cut-out (23.85 × 12.95 mm, window 19.6 mm, leg opening 17.3 mm, R0.6).

## Run the app

Extract the full release folder. Keep all planar_magnetics Python modules and both JSON catalogs together. On Windows, open a terminal in the extracted folder and run

```powershell
py -m pip install numpy matplotlib scipy threadpoolctl
py planar_magnetics_studio.py
```

On Linux or macOS, replace `py` with `python3`. On Linux, install your distribution's Tk package if `python3 -m tkinter` cannot open a window. SciPy is required for the 2D sparse field solve. The recommended threadpoolctl package avoids excess BLAS threads during sparse factorization. The 1D layer calculation can also use the bundled NumPy DC solver.

## Examples

Open **Load settings…** on the Coil screen. Select a JSON file from the `examples` folder and advance through the four wizard screens.

| Example | Design file |
| --- | --- |
| Ungapped forward transformer, 5:2 | `examples/01_forward_ungapped.json` |
| Gapped flyback coupled inductor, 4:2 | `examples/02_flyback_gapped.json` |
| Gapped inductor, 3 turns | `examples/03_inductor_gapped.json` |
| ER23, 5 turns and 2 turns × 2 sheets, nine layers | `ER23_5T_2T_example.json` |

The example files are saved in the 7.6 format and are unchanged. They keep the 0.6 mm uncoated spacing and the zero bondline they were built with. The worksheet in `examples/RUN_GUIDE.md` carries the 7.10.1 numbers: the copper losses of the three operating points now include the part of the AC current beyond the harmonic sum.

In **Operating point**, a known, signed starting flux density can be supplied in mT. A gapped transformer or an inductor with no starting field supplied reports flux swing only. For an ungapped transformer with that field blank, the displayed absolute result assumes a zero starting flux density when the winding currents are forward pulses or a sine. Verify that assumption against the reset waveform. With the flyback or the ripple waveform chosen it reports the swing only.

The copper loss uses a textbook waveform for each winding, scaled to the RMS current entered: flat pulses, a flyback's two ramps, or DC with a triangular ripple. A real converter's currents differ from these in their edges, their ringing and the magnetizing current of a forward transformer, so for a loss budget enter RMS values from a circuit simulation and treat the result as an estimate. From 7.10.1 the window checks the entries against the volt-seconds entered and says when a current is too small for its own ramp, or when a continuous flyback's windings do not hand over the same ampere-turns. The layer model is one-dimensional. It leaves out the crowding at slits and tabs, which the **3D AC factor** stands for, and the field of a gap, which makes the AC loss of a gapped part a lower bound. **AC resistance** works at one frequency, with the balanced set of currents unless a drive is entered.

## Older settings files

Files from every earlier version load. 7.6.0 saves settings version 3, which 7.5.0 and earlier cannot open, so keep a copy of a design you still need in an older release.

| Saved by | What 7.6.0 does on load |
| --- | --- |
| 7.4 and 7.5 (version 2) | Keeps the saved corner radius as an entered value. Drops **Maintain core fit**, so the cut-out height returns to the entered margin. Sets the leg-opening margin equal to the window margin. Ticks **Global margin** when the four saved cut-out margins were equal. Ticks **Conformal coating** when the saved spacing is below 0.6 mm. |
| 7.3 and earlier | The same, with the corner radius automatic. |

A version 2 design with an R0.50 corner reopens with a 12.900 mm cut-out instead of 14.297 mm. Review the via check before exporting it again.

## Exports

KiCad stores the editable winding boundary as lines and circular arcs. Its filled copper and Gerber output can contain short straight segments generated by the zone filler. DXF stores curved segments in a closed R12 polyline. Maxwell and Q3D build each copper sheet from lines and three-point arcs before sweeping it to its physical thickness. Preview and numerical routines can sample the same geometry.

For a scripted KiCad export, pass `expose_winding_terminals=True` to `export_kicad()` to generate front and back solder-mask openings at winding terminals. The default is `False`. The exporter writes a companion KiCad project with the device's copper-to-edge clearance as described above.

With **Nets: one per layer** the Q3D script cuts every via barrel between the layers it joins, by one dielectric thickness centred between the two copper faces, so no two layers touch.

Against 7.10.0, the DXF, the Maxwell magnetostatic script, the Q3D scripts and the expected matrices beside them are byte for byte the same in 7.10.1, apart from the version line. A KiCad board gains one comment in its title block and a `.kicad_pro` beside it. A Maxwell eddy script gains comment lines: the note on the core-loss band and, for a voltage drive on an ungapped set, the inductance its currents rest on. With windings on start axes other than the app's own, a source of that script can move to 180°. The LTspice test bench and `README.txt` gain the commented sweeps and their notes. For a board with blank outer layers, the capacitors in the LTspice files and the expected layer matrix beside a one-net-per-layer Q3D script move with the corrected core-face term.

Every CAD file and every solver model script of 7.10.0 was byte for byte what 7.9.1 and 7.9.0 write, apart from the version line. In the reference file beside a Q3D script, 7.10.0 changed the open-winding AC resistance matrix as described above. 7.9.1 changed the other reference values: the expected layer matrix carries the far-layer and core terms, and the expected matrices of an ungapped design name the catalog A_L beside the ideal-mating value the model has. If a reference cannot be calculated for a design, the script is still written and the reference file says what is missing.

The AEDT export checks replay the generated scripts against a recording stand-in for the scripting interface. A native field solve is needed to validate the model in the target AEDT installation.

## Command line and regression checks

```powershell
py planar_magnetics_toolkit.py --show-pcb --out er23.png
py planar_magnetics_toolkit.py --pcb2core 0.20 --uncoated --show-pcb --out er23_020.png
py planar_magnetics_toolkit.py --c -1 --core-radius 0 0 --slot-radius-mm 0 --cu2cu 0.6 --show-pcb --out sharp.png
py -m unittest discover -v
```

`--pcb2core` is the global cut-out margin. `--c`, `--core-radius` and `--cutout-radius-rec` describe a core that is not in the catalog. The third command reproduces the sharp-leg model of 7.3 and earlier.

For scripts that import the toolkit:

- `ac_resistance_matrix(..., solver="2d", mesh="standard")` returns the default 2D matrix. Supply the design’s core, material, gap, adhesive and PCB position. Calls that omit a material use the bundled 3F36 nominal permeability and mark that assumption in the result. Use `mesh="fine"` for a mesh comparison. `solver="1d"` uses the earlier layer model. Explicit legacy face-return or MMF-share arguments select that model when the solver is omitted.
- Use `solver="coupled"` with `terminal_feed="maxwell_top"` for a top-fed board or `include_top_feed=True` for both reference planes. The keys `R_ohm` and `L_field_H` give matrices in winding order. The second result is under `maxwell_top_board`. Use `solver="rings"` with ideal connections to compare closed annuli.
- Use `solver="horseshoe"` for the contacted sheet model. Pass the result and signed or complex RMS currents to `stackup_field_profile(matrix, currents)`. Every active foil has a `zone_loss_W` entry with the three main regions and the two overlapping probes. The field solver derives the DC resistance of each sheet from its own solved contacts. Choose `mesh="fine"` to refine the spatial grid and add more sheet-current modes.
- Pass signed or complex RMS currents to `matrix_copper_loss(matrix, currents)` for total and regional heating. A 2D region's Hermitian loss matrix is encoded in `regions_ohm` and `regions_imag_ohm`. The full device matrix is real and symmetric. Sheet-current transfer matrices and zero-based active layer indices are returned for independent checks.

- `Margins()` now means a coated board with a 0.3 mm slit and an automatic cut-out radius. It was 0.6 mm and a sharp cut-out. Pass `cu2cu=0.6, conformal_coated=False` for the earlier spacing.
- `Margins(slot_height_mode=…)`, `Derived.slot_height_mode`, `Derived.slot_height_requested_mm` and `render_slot_axes()` are removed. `render_layer_check_fig()` no longer returns `slot_detail`.
- `CoreDims` gains `c_nom`, `c_mmc`, `r_outer`, `r_tip`, `cutout_radius_rec`, `geometry_basis` and `manufacturer`. Its defaults are the real ER23 values. `Margins` gains `pcb2core_c` and `conformal_coated`. `Derived` gains `c_pcb` and `slot_radius_basis`, and `core_leg_mmc_mm` is a six-value tuple.
- New helpers: `core_leg_frame()`, `core_outline_mmc()`, `cutout_corner_radius()`.
- New in 7.7.0: `export_ltspice()` writes the LTspice folder and `ltspice_model()` returns its element values without writing anything.
- New in 7.9.0: `export_q3d_script(layers_as_nets=True)` writes the one-net-per-layer build and the expected layer matrix. `read_capacitance_matrix()` reads a Q3D matrix export, `reduce_layer_capacitance()` reduces a layer matrix to the winding terminals, and `reduce_q3d_layer_matrix()` does both and sets the result beside the toolkit's estimate (`layer_capacitance_matrix()`). `layer_capacitance_report()` and `render_q3d_layer_fig()` present it. `via_barrel_spans()` and `layer_net_name()` describe the build.
- New in 7.10.1: `copper_loss_waveforms()` returns `ac_resolved` and `P_ac_rest_W` and bills the rest of the harmonic sum; `operating_point()` returns `currents_ok` and `copper_lower_estimate`, and `ideal_winding_waveforms()` returns `mismatch`. `read_capacitance_matrix()` refuses other quantities and matrices no conductors can have, and returns `origin`. `reduce_layer_capacitance()` and `reduce_q3d_layer_matrix()` take `reference="floating"` (the default) or `"grounded"`; a script that relied on the 7.10.0 reduction must pass `reference="grounded"`. `reduce_q3d_layer_matrix(unit_required=True)` refuses a file that states no unit. `inductance_tolerance()` gives the band of N²·A_L over the tolerance of the set. `coupling()` returns `leakage_fallback` and takes `leakage_model="matrix"`. `maxwell_drive_phases()` gives the sense and phase of each winding of an eddy script. `kicad_design_rules()` and `write_kicad_project()` carry the copper-to-edge rule, and `export_kicad(project_rules=False)` writes the board alone. `Derived` gains `core_fit_routed_mm` and `core_fit_routed_at`. `stray_capacitances()` returns `buried_top_mm`, `buried_bottom_mm` and `core_air_pF`; `winding_capacitances()` returns `C_iso_lossy_pF` and a `C_lossy_pF` for each winding. `test_audit_7101.py` holds the checks for these changes.
- New in 7.10.0: `ac_resistance_matrix()` returns the matrix (`R_ohm`), one matrix per winding for the heat in its own copper (`regions_ohm`) and the model label. `matrix_copper_loss()` applies them to a drive, signed or as complex phasors, and returns the watts and effective resistance of each winding, the total and its diagonal and pair terms. `acr_drive()` resolves the drive of a report and `ac_resistance_report()` writes it as text. `render_acr_fig(winding_currents=…)` returns `drive`, `matrix`, `sweep` and `report` beside the 7.9.1 result. `ac_open_r_matrix()` is now a wrapper on `ac_resistance_matrix()`: it accepts one winding, takes `gap_mm`, `t_adh_um`, `mat`, `pcb_bottom_clearance_mm`, `mmf_return` and `mating`, and returns the 7.9.1 values with `mmf_return="face"`. `decompose_q3d_acr()` takes the same placement arguments. `mmf_return_above(mating="ideal")` places the return for a set whose faces touch. `figure_acr(view=…)` draws either view. `test_ac_matrix.py` holds the checks for these changes.
- New in 7.9.1: `operating_point(waveform=…)` takes `"auto"` (the default), `"pulse"`, `"flyback"`, `"ripple"` or `"sine"`; a script that relied on the 7.9.0 copper loss must pass `waveform="sine", mmf_return="face"`. `ac_resistance(mmf_return="face")` is the 7.9.0 rule for a net MMF. `resolve_A_L_nH(mating="ideal")` is the 7.9.0 value for an ungapped set. `winding_capacitances()`, `winding_capacitance_network()` and `layer_capacitance_matrix()` return the 7.9.0 values unless `core=` is given; `export_ltspice()` and `ltspice_model()` take `strays=False` for the 7.9.0 capacitors. `coupling()` returns `leakage_form` and `leakage_H`. New functions: `leakage_matrix()`, `mmf_return_above()`, `waveform_spectrum()`, `ideal_winding_waveforms()`, `copper_loss_waveforms()`, `stray_capacitances()`, `catalog_A_L_nH()`. `CoreDims` gains `A_min_mm2`. `test_audit_fixes.py` holds the checks for these changes.
- New in 7.8.0: `winding_capacitance_network()` returns the capacitance matrix between the winding terminals. `export_ltspice()` and `ltspice_model()` take `capacitance="network"` (the default) or `"lumped"`. A script that relied on the 7.7.0 capacitors must pass `capacitance="lumped"`.
