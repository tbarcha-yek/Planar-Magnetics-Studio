# Planar Magnetics Studio 7.35.0

Design PCB windings, inspect the stack, calculate losses and export the same geometry to KiCad, DXF, Maxwell and Q3D. The [release audit](AUDIT_7_35.md) describes the checks and known limitations.

## Run the app

Extract the full release folder. Keep all planar_magnetics Python modules and both JSON catalogs together with the v3z_models directory. On Windows, open a terminal in the extracted folder and run

```powershell
py -m pip install numpy matplotlib scipy threadpoolctl pillow
py planar_magnetics_studio.py
```

On Linux or macOS, replace `py` with `python3`. On Linux, install your distribution's Tk package if `python3 -m tkinter` cannot open a window. SciPy is required for the 2D sparse field solve. The recommended threadpoolctl package avoids excess BLAS threads during sparse factorization. The 1D layer calculation can also use the bundled NumPy DC solver.

Try the [three worked examples](examples/RUN_GUIDE.md). Start with the forward transformer for a balanced drive, the flyback for reset timing or the inductor for gap fringing.

## New in 7.35.0 · ER23 comparison and copper thickness

- Open [X01](examples/elmer/X01.json) or [X02](examples/elmer/X02.json) at 500 kHz and 100 °C. Under **Design review → Analysis**, choose **V3z · ER23 comparison**. Inspect branch currents, passive RAC and L, foil heating, via and lead losses with [two current conventions](V3Z.md). This experimental comparison runs without an Elmer installation. Existing design and export calculations retain their prior defaults.
- In **Elmer 3D · routed PCB**, use [Depth](ELMER_PCB.md#isolate-copper-thickness) for two, four and eight cells through selected foils. The new report separates changes with depth from a field-to-terminal work check. The comparison window and the connected Elmer study use different drive constraints when E3 is selected.
- See the [validation results and limits](AUDIT_7_35.md) before interpreting a change between models as an accuracy improvement.

## 7.34.1 · Serial Elmer 3D on Windows

If a completed solve previously showed **Missing or duplicate copper body losses at Elmer step 1**, update the full Studio folder and run the study again with your existing serial Elmer executable. Launch Studio normally. Both 3D studies now recognize a [specific reporting issue](ELMER_3D.md#missing-copper-losses) and can verify the heat in each conductor from the elemental output. No compatibility launcher or extra package is needed.

Check **Losses** and **Checks** for the source of the heat and the verification results. The CSV records the source for each mesh. Fixed core-and-rings simulations write larger field files. [Test results and limits](AUDIT_7_34_1.md)

## 7.34.0 · Adaptive Elmer 3D

In **Design review → Analysis**, open either 3D study. Under **Mesh study**, choose a starting mesh, enable **Adaptive edge refinement** and set the change target and resource limits. Studio solves the seed, uses the computed fields to refine the conductor edges and repeats until it reaches the target or a limit. Existing fixed sequences remain available. A working 7.33 installation needs no additional packages.

- [Routed PCB](ELMER_PCB.md#adaptive-edge-refinement) follows current crowding along foil, pad, via and terminal edges. **Refinement** identifies the largest change and its location and drive. Save the CSV for every step, including marked faces and the stop reason.
- [Core and rings](ELMER_3D.md#adaptive-edge-refinement) refines radial bands across the continuous foils. **Convergence** tracks the resistance and inductance matrices, branch currents and losses.
- **Converged** requires two consecutive changes below the target with passing field checks. This tests sensitivity to the selected refinement. Use separate studies to check conductor thickness, domain size and other mesh directions.

The [X01 and X02 test results](AUDIT_7_34.md) show why a stable total loss can coexist with a larger change in an individual conductor.

## 7.33.0 · Elmer 3D routed PCB

Open **Design review → Analysis → Elmer 3D · routed PCB** to solve the actual foil outlines, pads, via clusters and terminal paths to the boundary. Inspect where each winding dissipates heat, compare terminal matrices against Studio, and check how a finer mesh changes individual foil and barrel losses. The 2D and 3D ring studies remain available.

Keep your serial Elmer installation. Add the optional PCB mesher in the same Python environment as Studio.

```powershell
py -m pip install "shapely>=2.1"
```

See the [PCB study guide](ELMER_PCB.md) for the first run, mesh controls and solver requirements. The [X01 and X02 audit](AUDIT_7_33.md) explains which checks passed and where the meshes still need refinement.

## Elmer 3D · core and rings

Open [X01](examples/elmer/X01.json) or [X02](examples/elmer/X02.json) and select **Design review → Analysis → Elmer 3D · core & rings**. Start with mesh **A** at 500 kHz and 100 °C. The [3D study guide](ELMER_3D.md) covers setup, memory use, mesh choices and interpreting the checks.

See how individual turns heat up under a split ER or EQ core. Explore changes in drive phase, current sharing and heat beyond the yoke. Compare the full impedance matrices and individual foil losses with Studio Fine. These models use continuous rings and ideal connections. The [X01 and X02 audit](AUDIT_7_32.md) distinguishes agreement on total heat from agreement on individual foils.

## Elmer 2D

Open [X01](examples/elmer/X01.json) or [X02](examples/elmer/X02.json) in Studio and continue to **Design review → Analysis → Elmer 2D · ring analysis**. You can also use your own stack. The optional [Elmer installation and study guide](ELMER_2D.md) covers setup, mesh controls, phase conventions and reproducing the results.

Inspect the mesh, then solve once per winding on each grid. Compare the analytical layer model, Studio 2D and Elmer on the same continuous copper rings. Explore field maps, parallel currents and per-foil heat at other current amplitudes and phases without another solve. The comparison excludes routing, vias and terminals. All existing analysis tools work without Elmer.

Read the [X01 and X02 results and limitations](AUDIT_7_31.md). The [7.30 audit](AUDIT_7_30.md) covers previous device-model checks.

## Other calculations

| From Design review | What to do |
|---|---|
| **Operating point** | Use **Copper loss** to compare the 1D preview with a field solve at each retained harmonic. The latter reports omitted RMS current and excludes heat above the cutoff. Increase **Highest harmonic** until each winding stabilizes. |
| **Operating point** | Check the core-loss method, the sine reference and the reset assumption. **Core reset (% of cycle)** specifies the duration of the reverse voltage. Enter 30 for a reset lasting 30% of the full period. Leave it blank to use waveform timing where supported. |
| **Harmonics & RLC** | Check the highest port voltage and estimated AC flux swing, then read **Setup and limits**. [Examples and interpretation](HARMONICS_RLC.md) |
| **Inductance and coupling → Field model…** | Compare the static estimate with a 100 Hz 2D calculation or obtain a device matrix and the full short-circuit impedance at an AC frequency. |
| **LTspice schematic** | **Inductance from** defaults to static window energy. The field option uses a single-frequency device L matrix with winding DC resistances. The selected frequency, mesh and terminal plane are recorded in the output. |

**Known limitations.** With adhesive separating the return legs, the default Coupled foil resistance matrix can change strongly with mesh. A balanced drive can obscure this problem. Check primary-only and secondary-only excitation. The plated option has a separate open question at ideal device terminals. Match terminal feeds when comparing results. Neither experimental field correction has been applied.

The [06–10 experiments](maxwell_tests/extreme/README.md) keep their frozen preview predictions. Keep using the complete kit for existing runs. The [11–15 kit](maxwell_tests/validation_11_15/README.md) also retains its original reference tables.

## Other analysis and export tools

**Graphical Maxwell Circuit.** The build script opens an editable **Foil_Circuit** design with one page per winding. Inspect the circuit without solving or open [the PM_FWX_01 preview](maxwell_tests/foil_circuit/PM_FWX_01_Foil_Schematic_v7.28.1.svg) outside AEDT. The script checks and attaches the drawing’s exported netlist. Use **Design review → Export → Maxwell foil circuit** to test how current divides among parallel layers. The fixture connects a solid ring per foil and drives one selected winding. Open **Compare foil currents** to see individual peak current, phase, copper loss and winding totals against the saved Studio prediction. [Run the PM_FWX_01 example and review the limits](FOIL_CIRCUIT.md).

**Transverse foil currents and edge effects.** Both Coupled foil models now allow eddy currents to turn through the copper thickness near an edge. In **Design review → AC resistance → Drive and model**, **Foil Jz loss** shows the through-thickness component already included in the winding loss. It is sensitive to edge resolution. See [the field equations, limitations and reproducible checks](TRANSVERSE_CURRENTS.md).

**Magnetic return for gapped cores.** Both Coupled foil models and the closed-ring benchmark now use the same 3D ferrite return for matching ER or EQ halves as the center gap or adhesive thickness approaches zero. See the [magnetic return model, checks and limits](MAGNETIC_RETURN.md). The saved Maxwell comparisons below describe earlier solver versions.

**Design review → Harmonics & RLC** calculates winding losses at each harmonic of a switching waveform and models current redistribution through the layer capacitances. Open it from **Operating point** to carry over the current inputs. The original 1D operating-point result stays available for comparison.

To try it, load [the gapped flyback](examples/02_flyback_gapped.json), select **Harmonic loss → Current file**, then open [05_flyback_currents.csv](examples/05_flyback_currents.csv). Set **Highest harmonic** to 21 and select **Calculate**. For a sine, set S1 to zero to investigate open-winding heat. See the [walkthrough, equations and validation limits](HARMONICS_RLC.md).

Select **? Help** in a design stage, analysis or export, or press **F1** in a field. The 32 offline topics cover winding setup, solver choice, waveforms, matrix interpretation and export conditions. At smaller sizes use the **Inputs** tab and the **Show** list. See the [audit, corrections and validation limits](AUDIT_7_22.md).

**Coupled foil** is the default in **Design review → AC resistance**. It solves AC resistance and inductance together at one frequency. Select **Standard** or **Fine** under **Field mesh** and choose **Recompute** after changing inputs. Operating point starts with a 1D copper preview. The toolkit resistance matrix defaults to 2D unless legacy options are selected.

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

## Examples

Open **Load settings…** on the Coil screen. Select a JSON file from the `examples` folder and advance through the four wizard screens.

| Example | Design file |
| --- | --- |
| Ungapped forward transformer, 5:2 | `examples/01_forward_ungapped.json` |
| Gapped flyback coupled inductor, 4:2 | `examples/02_flyback_gapped.json` |
| Gapped inductor, 3 turns | `examples/03_inductor_gapped.json` |
| ER23, 5 turns and 2 turns × 2 sheets, nine layers | `ER23_5T_2T_example.json` |

The three examples in the examples folder use a dry joint. The ER23 file at the repository root has 10 µm adhesive and a 0.05 mm center-post cut. This is a useful test of mesh sensitivity. The [worksheet](examples/RUN_GUIDE.md) lists the selected loss and ramp models alongside the calculated values.

In **Operating point**, enter a signed **Start flux** when the bias is known. An assumed zero start is explicitly labeled. Flux swing alone cannot establish saturation margin. The current model uses ideal pulse, flyback, ripple or sine waveforms. Use **Harmonics & RLC** to analyze a measured periodic waveform.

## Older settings files

Files from every earlier version load. Studio saves settings version 3, which 7.5.0 and earlier cannot open, so keep a copy of a design you still need in an older release.

| Saved by | How Studio loads the design |
| --- | --- |
| 7.4 and 7.5 (version 2) | Keeps the saved corner radius as an entered value. Drops **Maintain core fit**, so the cut-out height returns to the entered margin. Sets the leg-opening margin equal to the window margin. Ticks **Global margin** when the four saved cut-out margins were equal. Ticks **Conformal coating** when the saved spacing is below 0.6 mm. |
| 7.3 and earlier | The same, with the corner radius automatic. |

A version 2 design with an R0.50 corner reopens with a 12.900 mm cut-out instead of 14.297 mm. Review the via check before exporting it again.

## Exports

KiCad stores the editable winding boundary as lines and circular arcs. Its filled copper and Gerber output can contain short straight segments generated by the zone filler. DXF stores curved segments in a closed R12 polyline. Maxwell and Q3D build each copper sheet from lines and three-point arcs before sweeping it to its physical thickness. Preview and numerical routines can sample the same geometry.

For a scripted KiCad export, pass `expose_winding_terminals=True` to `export_kicad()` to generate front and back solder-mask openings at winding terminals. The default is `False`. The exporter writes a companion KiCad project with the device's copper-to-edge clearance as described above.

With **Nets: one per layer** the Q3D script cuts every via barrel between the layers it joins, by one dielectric thickness centred between the two copper faces, so no two layers touch.

The AEDT export checks replay the generated scripts against a recording stand-in for the scripting interface. A native field solve is needed to validate the model in the target AEDT installation.

## Command line and regression checks

```powershell
py planar_magnetics_toolkit.py --show-pcb --out er23.png
py planar_magnetics_toolkit.py --pcb2core 0.20 --uncoated --show-pcb --out er23_020.png
py planar_magnetics_toolkit.py --c -1 --core-radius 0 0 --slot-radius-mm 0 --cu2cu 0.6 --show-pcb --out sharp.png
py -m unittest discover -v
```

`--pcb2core` is the global cut-out margin. `--c`, `--core-radius` and `--cutout-radius-rec` describe a core that is not in the catalog. The third command reproduces the sharp-leg model of 7.3 and earlier.

## Numerical checks

Run `py benchmark_mesh_sensitivity.py` to compare Standard and Fine across winding drives. The shipped bonded ER23 example is expected to trigger review. Use `--case board --strict` to protect the passing comparisons against the saved PM_FWX_01 board data. The two checks answer different questions. See the [validation guide](AUDIT_7_30.md).

For scripts, give each winding an export identifier beginning with a letter and containing ASCII letters, digits and underscores. Avoid names differing only in case.

[Earlier engineering notes and Python interfaces](EARLIER_RELEASES.md) · [7.29 audit](AUDIT_7_29.md) · [Angular magnetic return](MAGNETIC_RETURN_729.md)
