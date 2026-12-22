# Maxwell transformer tests

## ER23 lighter mesh experiments R1 through R3

[Download PM_ER23_Light.zip](er23_light/PM_ER23_Light.zip) and read [the operator guide](er23_light/GUIDE.md). These independent tests use the X01 closed rings with the original eight fixed currents at 500 kHz and 100 °C. Extract the entire folder and start with **PREVIEW_R1.py** in AEDT. The preview generates the mesh without a field solve. Inspect the element count before choosing **RUN_R1.py**. Each run launches a single experiment.

| Test | Maximum foil length | Depth mesh on both broad faces | Compare with |
| --- | --- | --- | --- |
| R1 | 0.35 mm | None | Phase 2B base X01_FIX |
| R2 | 0.50 mm | L04 | Phase 2B base X01_FIX |
| R3 | 0.50 mm | L03 and L04 | R2 |

The [original Phase 2B kit](er23_phase2b/README.md) remains separate. R1 and R2 change two settings relative to each other. Use the pairings above to isolate each change. The ZIP includes its runtime modules and frozen inputs. Rebuilding it from source uses the neighboring `er23_phase2b` folder.

## Extreme cases for Studio 7.30.0 preview

[Download the extreme-case kit](extreme/PM_Extreme_Validation_r4.zip) or [update an existing r1–r3 kit](extreme/PM_Extreme_Update_r4.zip). Open **START_HERE.html** after extraction. The [run guide](extreme/README.md) covers the nine initial solves and optional matrix checks in AEDT 2026 R1.4. Use **04_run_overnight.py** for automatic serial builds, solves and reads. For manual operation use **01_build_next.py**, analyze and save **Setup1**, then run **02_read_active.py**. Use **03_build_selected.py** to repeat a specific drive.

For developers, run `python -B -m unittest discover` in `maxwell_tests/extreme` and `python -B build_kit.py` to create the archive and guide in `dist`. The packaged AEDT scripts and offline tests use frozen 7.30.0 preview predictions and work independently of the installed Studio version. Recomputing those predictions with `python -B generate.py` requires the matching Studio 7.30.0 preview source and Python environment. Review any changes to the frozen cases before packaging.

## PM_FWX_01 experiments 11–15

[Download the complete 11–15 ZIP](validation_11_15/PM_FWX_01_11_15.zip) and follow the [run guide](validation_11_15/README.md). Start with **11_build_air_RZ.py** in AEDT 2026 R1, analyze Setup1, save, then run **16_read_active.py**. Builders create new projects and stop before analysis. The kit covers 2D air and closed-core controls, matched 3D rings, the ER return and the routed PCB with wall leads. No earlier solve is required.

## External circuit and foil currents

[PM_FWX_01 external foil circuit](foil_circuit/PM_FWX_01_Foil_Circuit_v7.28.1.zip) uses a new T-Ω project, S1 at 1 A peak and P1 open. Open **Foil_Circuit** in the new project to inspect the P1 and S1 pages without solving. See the [schematic preview](foil_circuit/PM_FWX_01_Foil_Schematic_v7.28.1.svg). The 11 independent solid rings have ideal series and parallel links. Follow the [run guide](../FOIL_CIRCUIT.md) for the build, saved-field readback and Studio comparison. Keep the native PCB results separate.

## Native PM_FWX_01 T-Ω versus A-Phi (AEDT 2026 R1.4)

[Download the native Maxwell pair](native_pair/PM_FWX_01_Native_Maxwell.zip) and extract the whole archive. Run **15_build_native_pair.py** to create two designs from one vacuum-boundary model at 500 kHz and 100 °C with S1 at 1 A peak, P1 at 0 A and displacement current off. Analyze Setup1 in each design, save and run **16_compare_native_pair.py** once. The [run guide](native_pair/README.md) covers the terminal checks, matrix comparison and separate PCB and lead losses.

## PM_FWX_01 secondary-only A-Phi comparison (AEDT 2026 R1)

**If C2 shows unequal terminal footprints**, run [10_build_C2R_swap.py](aphi_2026/10_build_C2R_swap.py) to swap the S1 source and reference with the same copper geometry. Compare both projects in Solver View before solving. [C2R instructions](aphi_2026/README.md)

**To check the effect of pin grouping**, run [11_build_C2P_pins.py](aphi_2026/11_build_C2P_pins.py). It assigns each terminal directly to its cap pin. Compare Solver View with the original C2 from script 09 using only the initial mesh. For a completed C2P solve, save the project and run [12_export_C2P.py](aphi_2026/12_export_C2P.py) to report PCB loss and both cap losses separately.

**C2 after C1.** Run `09_build_C2_caps.py` from the updated kit for one short copper cap on each S1 electrode with P1 open. Inspect both terminal footprints in Solver View after meshing. Run `03_export_active.py` after the solve for separate PCB and cap losses. [C2 setup and checks](aphi_2026/README.md)

[Download the A-Phi kit](aphi_2026/PM_FWX_01_APhi_2026.zip) and follow the [run guide](aphi_2026/README.md). For the open-primary test, start with 05 (C4), then use 06 (C1). Both keep the primary copper without any primary port and limit adaptive refinement to seven passes. Script 07 (C0) is an optional control with the original pin groups. For the full matrix comparisons, start with 01 (B, four leads) and then run 02 (C, direct PCB contacts). All builders stop before solving. Use 03 to export B, C, C0, C1, C2 and C4. For C2P at 1 A peak, use 12 to export losses and [13_check_C2P_currents.py](aphi_2026/13_check_C2P_currents.py) to check via and foil currents directly from the saved fields. For C2P at 1 V, use [14_check_C2P_voltage.py](aphi_2026/14_check_C2P_voltage.py) to compare the results at the same current. Each script reads the saved solution independently.

## Open-secondary RLC validation

[Download the PM_FWX_01 test package](rlc_validation/PM_FWX_01_AEDT_RLC_Validation.zip) and extract it to a writable folder. Follow the [500 kHz comparison guide](rlc_validation/README.md). **Maxwell 3D is sufficient for scripts 01–05.** Scripts 11–13 provide an optional HFSS cross-check.

In AEDT 2024 R2, select Eddy Current with A-Phi in a blank Maxwell 3D design. Run `00_check_Maxwell.py`. When Message Manager shows **READY**, run `01_build_Maxwell_pair.py`. Confirm that both designs have a **1 A peak current** and a **0 V reference** on opposite P1 lead ends at the vacuum boundary. S1 remains open at its PCB vias. Turn displacement off for `PM_WALL_OFF` and on for `PM_WALL_ON`. Analyze **Setup1** in each validated design and save. Run `02_export_Maxwell.py` to collect winding losses, secondary current samples and comparison tables in a results ZIP.

## Other Maxwell comparisons

For the three conventional Eddy Current comparison builds in AEDT 2024 R2, use the [PM_FWX_01 Eddy Current comparison](eddy_comparison/README.md). Each script builds one fixture at 500 kHz and 100 °C.

The PM_FWX_01 tests use the included five-turn primary and two-turn secondary with three parallel foils per secondary turn. The standalone scripts below measure at the PCB pads. The original fixture scripts reproduce the reference measurement with copper jumpers. [Original fixture scripts (ZIP)](PM_FWX_01_Maxwell_Short_Test.zip)

## Run the 2024 R2 transient pad-port comparison

1. Download the current standalone script. For the initial mesh check, use the script marked **7.18.5** or later in its header. Start **AEDT 2024 R2** with **Maxwell 3D** and **HFSS 3D Layout** available. Choose **Tools → Run Script** and select the standalone file. An empty AEDT session is sufficient. [pm_fwx_01_transient_pad_ports.py](pm_fwx_01_transient_pad_ports.py)
2. The script builds PM_FWX_01 at **500 kHz and 100 °C** using the foil and barrel dimensions of the original jumper fixture. The top-side terminal pads supply current to the board. To reproduce the setup from Studio, open **Export → Maxwell Eddy Current**, select **Transient A-Phi pad ports (2024 R2+)** and **Match jumper-model barrels**, drive P1 at **1 A peak** and short S1.
3. The matrix uses three sinusoidal excitations. It drives P1 alone, S1 alone and both in phase at 1 A peak each. An idle winding has zero net terminal current. A fourth excitation drives P1 while imposing a floating **0 V** between the S1 terminals. Maxwell solves the current in each of the three parallel foils per secondary turn. Each cycle lasts **2 µs**.
4. Open the **PM_TransientPadPort_…** folder printed in the AEDT Message Manager and start with **pad_port_summary.txt**. The default run solves the four drives at 64 time steps per cycle, then repeats them at 128. At 500 kHz these steps are **31.25 ns** and **15.625 ns**, respectively. Budget for at least eight transient solves.
5. Read **transient_convergence.csv** before comparing results. The script starts with eight cycles and can extend a drive to 16 or 32 cycles while checking that the last three periods repeat and that the DC offset has decayed. Compare the coarse and fine resistance entries in mΩ and the short-circuit inductance in nH. A time-step check measures time-discretization sensitivity. Spatial mesh accuracy requires its own check.

**Checking the first mesh.** Set `PRECHECK_ONLY = True` near the top of the downloaded script and run it. Maxwell validates the first primary-only case, generates its initial mesh and leaves the saved case open. Look for **Pad-port mesh precheck complete** in Message Manager. In the model tree, right-click the layout component, choose **Show Layout**, and enable **Show Dielectric** to inspect the ferrite layers. The PM_FWX_01 barrel specification is a 0.50 mm drilled diameter with a 35 µm copper wall and a 0.43 mm finished bore. Check the meshed barrel cross-section when comparing with the jumper fixture.

After a successful mesh check, set `PRECHECK_ONLY = False` to run the complete comparison. Maxwell also checks element quality when starting the transient solve. If the script stops, open `run_error.txt` in the latest output folder. It reports AEDT mesh or solver errors and ambiguous net assignments returned for that case. The adjacent `geometry_notes.txt` records the electrical net assignment used for the insulating geometry. [Maxwell initial mesh](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/GeneratingtheMeshWithoutSolving.htm)

The board dielectric spans the winding stack as one routed body. Each copper foil is embedded at its physical elevation, so its curved boundary defines the copper-to-dielectric interface. Foils that follow the same radius share arc endpoints along overlapping portions of the winding. [Overlapping stackup geometry](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/HFSS3DLayout/Content/3DLayout/ElevationInOverlappingStackups.htm) · [Material precedence](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/HFSS3DLayout/Content/3DLayout/PrecedencePrioritizing.htm)

The transient model includes the ferrite yokes, center post and outer legs in the same layout as the winding stack. The conventional fixture used separate Maxwell ferrite solids. With P1 driven alone, compare the extracted open-circuit primary inductance with the fixture value of approximately **194 µH** at 500 kHz. A substantial drop calls for checking the imported ferrite material, the post, both return legs and the joint before interpreting the copper results. The short-circuit value, about **29 nH** in the fixture, measures a different excitation. [Maxwell layout-component validation](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/Using3DLayoutComponent.htm) · [Finite material shapes in 3D Layout](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/HFSS3DLayout/Content/3DLayout/DielectricModeling.htm)

Each attempt builds the model directly in its own project at `cases/<case>/<case>.aedt` inside the comparison folder. If that project name is already open, the new project filename gets a suffix such as `_2`. The case folder and Maxwell design keep their original label. The projects share the winding layout in `PM_Windings.aedb`. Keep the folder together to reopen individual cases. Each script run creates a new comparison folder, so you can keep an earlier failed run for diagnosis. If a run stops, open `run_error.txt` in the folder named by Message Manager and read the last exception and the line immediately above it.

| File | What to read |
|---|---|
| `rac_matrix.csv` | Compare the two diagonals and the signed mutual copper resistance. |
| `direct_short.csv` | Compare the independently solved primary-referred resistance and inductance with the reduction of the complex terminal matrix. `Rsc_from_copper_matrix_mOhm` also predicts short-circuit heating using the copper resistance matrix and the secondary current ratio calculated from the open-port solves. |
| `pad_port_runs.csv` | Check the loss source and terminal fundamentals for each drive. When average input power supplies a loss estimate, inspect the time-step check. Reactive voltage can greatly exceed the resistive drop in an open-secondary run. |

For a single 1 A peak drive, **twice the cycle-average copper loss in watts** gives the corresponding diagonal resistance in ohms. For the in-phase drive, subtract both single-drive losses from the combined loss to obtain the signed mutual resistance in ohms. The transient solver's built-in resistance matrix reports DC conduction resistance. The script uses the sinusoidal waveforms for AC extraction. The direct short yields primary input impedance from the fundamental voltage divided by the fundamental current. Its imaginary part divided by `2πf` gives short-circuit inductance. [Ansys 2024 R2 transient formulation and port definitions](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/3DTransientSolutionAPhiFormulation.htm)

**Comparing with the original fixture.** Positive pad current enters IN. For the original raw PM_FWX_01 jumper matrix, reverse both mutual entries to put it in this pad-port convention. The two diagonals and primary-referred direct-short resistance and inductance keep their signs. Removing the jumper can change current sharing among the foils and stored field energy as well as eliminating the jumper's own heat. [Published fixture benchmark](../WINDING_FIELD_BENCHMARK.md#pm_fwx_01-transformer)

## Run the pad-port comparison

1. Download the standalone script. Open AEDT with Maxwell 3D and HFSS 3D Layout available. Use 2026 R1 or later, or 2025 R2 with **Tools → Options → General Options → Desktop Configuration → Beta Options → Maxwell AC Magnetic A-Phi Solution** enabled. You can start with an empty AEDT session. [pm_fwx_01_pad_ports.py](pm_fwx_01_pad_ports.py)
2. Choose **Tools → Run Script** and select the downloaded file. At 500 kHz and 100 °C it runs four cases on separate designs. The first three drive P1 alone, S1 alone and both together in phase at 1 A peak per active port. Each idle winding has zero net terminal current. The fourth drives P1 at 1 A peak and imposes a floating 0 V between the S1 pads, so Maxwell solves the secondary current.
3. Open the **PM_PadPort_…** folder printed in the AEDT Message Manager. Start with **pad_port_summary.txt**. The folder also holds the saved **PM_pad_ports.aedt** project and its winding layout. Keep them together when reopening the results.

| Output | What to compare |
|---|---|
| `rac_matrix.csv` | The copper resistance matrix in mΩ. Each diagonal includes heat in all PCB copper with one port driven. The mutual term comes from the change in total heat when both currents flow. |
| `direct_short.csv` | Primary-referred copper resistance in mΩ and, when available, short-circuit inductance in nH and the complex secondary current. Compare the independent short against the short predicted by reducing the matrix. |
| `pad_port_runs.csv` | Per-case peak terminal phasors, average copper power, power source and magnetic energy when available. The total power repeats on each port row for a case. |
| `*.conv` and `*_report_notes.txt` | Per-case convergence histories when available and reporting diagnostics. A blank phasor or energy field means that observable was unavailable. A stopped run writes `run_error.txt`. |

**Polarity.** Pad-port results use Studio's winding order and sign convention. Positive current enters IN. To compare an original PM_FWX_01 **raw Maxwell** matrix to the new one, reverse the sign of both mutual entries and of the old secondary current. The two diagonals and primary-referred short results keep their signs. The published Studio benchmark already applies this conversion. Its 500 kHz jumper matrix predicts about 47.32 mΩ and 29.36 nH at the fixture. The pad-port script produces the corresponding values at the PCB contacts when you run it. [Published transformer benchmark](../WINDING_FIELD_BENCHMARK.md#pm_fwx_01-transformer)

**Copper geometry.** The standalone PM_FWX_01 script ships with `MATCH_JUMPER_BARRELS = True` so you can run the comparison as downloaded. It keeps the internal foil and barrel dimensions of the original Maxwell fixture. In Studio, choose **Match jumper-model barrels** to reproduce this run. To model the fabricated board’s regular annular lands, choose **PCB annular lands** (Studio’s pad-port default), or change the script setting to `False`. Contacts lie on the top surface in both cases. Each run records the choice in `run_inputs.json`.

**Reference plane.** Each IN or OUT port groups its cluster's surface contacts into one equipotential electrode. Current reaches the foils through the board's own copper. Removing the external pins and arcs also changes the field and current distribution. Even with matched barrels, the difference between solves can include a change in device copper loss as well as the fixture's own loss. The pad-port extraction uses a real ferrite permeability and lossless dielectric so that its dissipated power represents copper heat. [Ansys layout-port model](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/maxwell/TransientAPhi_3DLayout.htm)

## If the direct short is already solved

1. Extract [PM_FWX_01_Saved_Field_Diagnostics.zip](PM_FWX_01_Saved_Field_Diagnostics.zip) into one folder. Open the saved **PM_FWX_01_short.aedt** with its original results directory present. Activate the Maxwell design containing **PM_DirectShort_500k**. Use the **Global** working coordinate system.
2. Choose **Tools → Run Script** and select **pm_fwx_01_review_short.py**. This reads the 500 kHz LastAdaptive fields. It performs field integrals on the winding bodies and on temporary non-model boxes. Keep the design open while it processes the samples.
3. Open the new **PM_Field_Diagnostics_…** folder next to that project. Start with **field_summary.txt**. It combines the energy and copper results, including messages about any unavailable measurements. The separate CSVs provide the figures for local analysis.

The copper table splits each united winding by height into foil bands, barrel sections, top pins, jumper/contact and bottom stubs. A foil band includes its copper pads and any barrel portions in that slice. Each winding's sum is checked against its own whole-body integral. For each secondary turn, compare its three complex branch currents and check how closely their signed sum matches the terminal current.

The energy table partitions stored magnetic energy among the core halves, PCB dielectric, two complete winding bodies and remaining space. Additional height bands show where the field is stored relative to the PCB. They provide an alternative partition and should be read separately from the material rows. Flux from the PCB and the jumpers shares the surrounding space, so the energy above the board alone cannot determine the fixture's series inductance.

### Locate the loss within each secondary layer

With the same solved direct-short design active, extract the current [saved-field diagnostics ZIP](PM_FWX_01_Saved_Field_Diagnostics.zip) and run **pm_fwx_01_secondary_regions.py** using **Tools → Run Script**. The script reads the saved fields on S1 layers 1, 3, 5, 7, 9 and 11. It checks that the heat on the opposite half of the winding, in the terminal-facing body and in the projecting tips adds up to the original layer integral. The tip region includes only copper beyond the annular winding's outer tangent on the secondary terminal side. Additional mirrored samples inside the foil compare heating in equal volumes at the same radius.

Start with **secondary_regions.txt** in the output folder shown in the Message Manager. Check each layer's sum before interpreting the spatial breakdown. The script also writes **secondary_regions.csv** for local analysis.

## Run the copper-jumper fixture in AEDT

1. If you have the original PM_FWX_01 **Maxwell 3D Eddy Current** project, open it and activate `planar_xfmr_eddy`. If you closed it without saving, open AEDT and choose **Tools → Run Script**. Run [pm_fwx_01_build_eddy.py](pm_fwx_01_build_eddy.py), save the project in your preferred folder, and leave `planar_xfmr_eddy` active. The builder recreates the ungapped transformer from the bundled Studio settings, including the fixture and the secondary's three parallel foils per turn. Proceed directly to step 2. The test runs its own solve.
2. In AEDT choose **Tools → Run Script** and run `pm_fwx_01_direct_short.py` from this folder. The script creates its own project, copies the active design, and names a fresh results directory `PM_FWX_01_short_*` beside the original project. The Message Manager shows its exact path.
3. The script runs **PM_DirectShort_500k** at 500 kHz with **1 A peak, 0°** in the primary. A **0 V** solid winding with zero external R and L closes the secondary at its existing excitation sheet. Maxwell solves the secondary current and its phase. Both winding groups use one external branch; the actual parallel foils are present in the geometry. The script sets the windings’ conductivity to Studio’s 100 °C copper value; the copied core material and mesh operations determine the rest of the model.
4. Return `short_circuit.csv`, `adaptive.conv` and `run_notes.txt`. The saved project is available to reopen. The setup requests 0.25% adaptive error and three converged passes, with a 20-pass cap. Check whether it reached convergence. In **Solution Data → Convergence**, inspect the last passes’ total magnetic energy and losses where the installed version lists them. At this excitation multiply total average energy in joules by `4e9` for nH; checking its last-pass change estimates sensitivity of the small leakage value. If only an energy-error percentage is offered, or the terminal value is still moving, set `FINE_MESH = True` at the top of the script and rerun it with the **original** design active. This second extraction solves an independent mesh at 0.10% error, with at least 10 and at most 30 adaptive passes. Compare `Lsc_energy_nH`, the terminal values when available and both winding losses between CSVs. A solver residual percentage alone does not establish convergence of short-circuit inductance.

## Reading the result

| CSV quantity | Meaning |
|---|---|
| `P1_W`, `S1_W` | Time-average ohmic losses of each *complete* winding body, including its closure arc and pins |
| `Rsc_copper_mOhm` | Twice the sum of those losses divided by the squared peak primary current, converted to mΩ |
| `Wmag_avg_J`, `Lsc_energy_nH` | Whole-domain time-average magnetic energy and the corresponding inductance under the short circuit, `4 Wmag / Ipeak²` |
| `Rsc_terminal_mOhm`, `Lsc_terminal_nH` | Terminal values from the primary winding’s complex input voltage divided by its imposed current, when AEDT exposes the primary terminal voltage |
| `Isec_peak_real_A`, `Isec_peak_imag_A` | Solved secondary current components in Maxwell’s terminal orientation when available |

When both methods are available, `terminal_minus_energy_L_percent` gives the signed difference relative to the energy result. Raw primary voltage and solved winding currents are exported when available.

The energy and copper integrals use the fields of the directly driven, shorted model. Copper resistance excludes ferrite losses. Terminal real power can also include losses coupled into the electromagnetic solution. The energy-based inductance assumes a linear magnetic model with negligible electric energy, as in this benchmark. The reference plane includes both fixture jumpers and their access pins. Fixture inductance is significant when comparing nanohenries.

The earlier Maxwell impedance matrix predicted approximately 47.32 mΩ and 29.36 nH at these reference planes. That inductance follows from subtracting terms near 194 µH. The new run provides an independent field-energy result and, on supported versions, a terminal-voltage cross-check. Use the observed convergence and winding current to judge agreement.

If a release exposes different report quantities, `run_notes.txt` lists the missing fields and available winding expressions. For manual recovery, select **PM_DirectShort_500k : LastAdaptive** at 500 kHz and record **PerWindingSolidLoss(pri)** and **PerWindingSolidLoss(sec)**. Obtain whole-domain **TotalEnergy** from the convergence table or integrate Maxwell’s magnetic energy density over **AllObjects**. A voltage labeled *InducedVoltage* represents induced EMF and can omit winding voltage drop.

[Ansys instructions for AC coil energy and loss](https://innovationspace.ansys.com/courses/courses/post-processing-in-aedt-maxwell-ii/lessons/calculation-of-inductance-and-resistance-of-a-coil/)
