# PM_FWX_01 | Open-secondary validation in AEDT

**Maxwell 3D alone is enough for the paired test.** Run the numbered scripts through **Tools → Run Script** using AEDT's native IronPython engine. Keep all files together. No Studio or external Python installation is needed.

## Re-export an existing A-Phi solution

If the original exporter calculated ferrite loss from the nominal conductivity, discard its ferrite loss and field impedance. Retain the copper results. Extract this kit into a fresh folder, open the saved pair with either wall design active and run **02_export_Maxwell.py** from the new folder. Keep the solved design settings unchanged. No rebuild or solve is needed. The new run log identifies the ferrite power calculation and the source of the input impedance.

## Locate secondary copper loss in saved fields

Activate **PM_WALL_FINE_OFF** or **PM_WALL_OFF** in the original 500 kHz wall project. Select Global coordinates and mm, clear the field calculator stack, then run [PM_FWX_01_S1_heat.py](PM_FWX_01_S1_heat.py) from **Tools → Run Script**. This standalone diagnostic reads only the active design. It creates and removes temporary non-model boxes and field expressions without solving or saving the project.

Open **summary.txt** in the new **S1_heat_…** directory beside the script. Check that whole S1 heat agrees with the same design in the 02 export. The partition check tests whether the slices sum to the whole within 2%. Mesh convergence still needs an independent check.

The six copper levels include plated intersections. The full-height **Tabs+vias** value already includes all five between-level barrel slices. The body gap uses only the back and front regions, with positive values indicating more heat in Maxwell than in Studio. You can also run the script on the corresponding ON design for raw regional measurements. Only a verified OFF case with passing integration checks shows Studio comparisons.

## First experiment · 500 kHz

1. Extract the entire ZIP into a fresh writable local folder such as `C:\PMtest`. Keep all helpers and the `reference` folder together. A **CHECK PATH** warning means there may be too little room for solver-generated filenames. Move the full script folder to a shorter path before building.
2. Activate the **original blank Maxwell 3D design**. If needed, open **Maxwell 3D → Solution Type**, select **Eddy Current**, check **A-Phi Formulation** under Eddy Current and click **OK**. Leave the template empty, without geometry, sources or analysis setups. If a previous build failed during validation, leave that populated project alone.
3. Run **00_check_Maxwell.py**. It reports the installed version and the solver returned by the active design without creating a project or starting a solve. Look for **READY** in Message Manager. If it is missing, send the lines in `runs/preflight_…/run_log.txt` and a screenshot of Solution Type.
4. Leave the blank design active and run **01_build_Maxwell_pair.py**. It copies the blank design into a separate project under `runs/pair_…` and checks both copies before building geometry. This route avoids the rejected `SetSolutionType` command. Your template is left intact. The script creates and validates the setups without launching any solves.
5. Check **Excitations → Set Eddy Effects** and inspect both **pri** and **pri_ref** in each design. Use the table below. The 2024 R2 beta can lack a reliable per-object readback for the global switch. If needed, correct it manually and repeat validation. If you see a table of separate objects, check the solution type.
6. If **CHECK before solving** appears, verify the global displacement switches in the table below even if native validation passed. Save the new project. Analyze **Setup1** in each design that passed validation and has the expected settings. Check adaptive convergence and save again. Retain the matching `.aedtresults` folder.
7. With either solved design active, run **02_export_Maxwell.py**. It reads both saved solutions. Leave the design in Global coordinates and millimetres. The script creates temporary non-model integration boxes and calculator expressions and removes them afterward. It never starts a solve.
8. Send the new **runs/export_….zip** named in Message Manager. It contains the comparison, raw fields, current samples, convergence exports when supported and the log. If a convergence file is missing, include the Setup1 convergence screenshot. No project or field database is needed initially. If ZIP creation fails, the numerical reports remain in the export folder.

### Source settings and conduction path errors

| Design | Displacement current | P1 IN (pri) | P1 OUT (pri_ref) |
|---|---|---|---|
| PM_WALL_OFF | Off | Current, 1 A peak, 0° | Voltage, 0 V, 0° |
| PM_WALL_ON | On | Current, 1 A peak, 0° | Voltage, 0 V, 0° |

The 2024 R2 Eddy Current A-Phi solver requires an explicit voltage excitation. The original `PM_AP_…` project used a single current sheet in the P1 bridge. Rebuild from the blank template. The new pair, finer pair and sweep use two separate primary leads in place of that bridge. The copper leads extend 9.78 mm above the PCB to the +Z wall. Viewed from above, the source is on the negative-X end at (−6.144233, −9.186350, 11.82) mm. The return is at (+6.144233, −9.186350, 11.82) mm. If the source dialog offers a model selector, both wall terminals use Single Potential.

**S1 ends at its PCB vias.** Keep both ends floating, without any secondary fixture or excitation. The only change between the two primary test setups is the global displacement switch.

The builder checks for **Setup1** and reads the frequency and source values in SI units when the installed release exposes them. Unknown values are logged as unavailable. Check any unavailable settings in the design tree. A **READY** message from **00** concerns the blank template. The validation results from **01** apply to the populated designs.

Look for `PATH` and `SOURCE` entries in Message Manager or the build log. They report Maxwell's own path membership, excitation names and assignment IDs when available. To inspect a previously built design, activate it and run **00_show_Maxwell_paths.py**. This optional reader does not change the design or validate or solve it. You can also click a path under **Maxwell → Excitations → Conduction Paths → Show Conduction Paths**. Path numbers can change with geometry.

If a design fails, include its native error and the `PATH` and `SOURCE` entries or send `runs/pair_…/run_log.txt`. Both designs are saved before validation. If only one passes, solve just its **Setup1** and run **02**. A partial export can report an individual case. The paired copper difference requires both results.

If a source command fails, the builder retains both setups for manual inspection. For a missing source, select the P1 lead's **top copper face** using face selection. Use **Maxwell 3D → Excitations → Assign → Current** on the negative-X lead or **Assign → Voltage** on the positive-X lead. Match the name, value and phase in the table. Verify the current arrow points into the input lead. Repeat **Validation Check** before solving.

**Only if A-Phi is unavailable in the 2024 R2 selector**, enable **Maxwell Eddy Current A-Phi Solution** under **Tools → Options → General Options → Desktop Configuration → Beta Options** and restart AEDT. If you can already select it, skip this step.

With no eligible blank template, builders 01, 03 and 04 can also attempt automatic solver selection. Use the blank-template procedure above on installations that reject the scripted name. If a build fails, share its `runs/…/run_log.txt` and the first red Message Manager entry. For incomplete exports, send the partial ZIP and keep any completed solves. The included scripts have been tested offline with simulated responses. Native AEDT execution still needs confirmation.

## Hypothesis and reference values

The two Maxwell designs use the same 5:2 ungapped ER23/3.6/13 core, 11 copper foils, 70 µm copper, 127 µm polyimide between layers, four plated barrels per via site and 100 °C copper conductivity of 44.1301281 MS/m. The 1 A peak P1 source corresponds to 0.70710678 A RMS. Both S1 ends terminate at their PCB vias. An open secondary can still dissipate heat through eddy currents and circulating currents among parallel foils. Its signed mean transport current should approach zero with displacement disabled.

**Studio predictions only.** These numbers are the four-section Coupled foil model on the standard mesh. All copper columns exclude the above-board fixture. The top-fed rows use Studio’s via network with the primary feed on the top surface. The original window uses ideal device terminals. Compare the Maxwell pair against the top-fed rows.

| Studio reference at 500 kHz | P1 mW | S1 mW | Board copper mW | Mean S1 mA RMS | Input magnitude Ω |
|---|---:|---:|---:|---:|---:|
| Top-fed, displacement off | 13.441 | 11.885 | 25.326 | 0 | 605.97 |
| Top-fed, displacement on, lossless PCB | 16.385 | 15.094 | 31.479 | 31.826 | 676.92 |
| Device, displacement off | 13.400 | 11.772 | 25.172 | 0 | 605.97 |
| Device, displacement on, tan δ 0.002 | 16.353 | 14.953 | 31.306 | 31.826 | 676.92 |

The main predicted change is **+6.153 mW of board copper**. Record both absolute values and the paired change. In the 2024 R2 A-Phi run the PCB has εr = 3.4 and zero loss tangent because the solver lacks complex permittivity support in this release. The comparison also uses zero loss tangent. For the original lossy case, use the independent HFSS test. The top-fed lossy model predicts 78.883 mW of separate dielectric dissipation. The fixed ferrite has μr = 3000, εr = 1 and conductivity 0.2 S/m in AEDT. The [Maxwell 2024 R2 material threshold](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/SetMaterialThresholdTab.htm) controls whether this conductivity is active. At an Insulator threshold of 1 S/m the ferrite is electrically insulating. Magnetic permeability and electric field energy still apply. Studio models the core as an equipotential floating node for capacitance. Real ferrite has dispersion and finite conductivity. This is a normalized linear simulation. It can require voltages and flux densities beyond those of a practical converter.

## Interpreting the export

**Fixture effects.** The `AEDT_fixture` column identifies the drive. Studio uses a floating differential source and omits the two boundary leads. The Maxwell wall fixture has one 0 V terminal. Subtracting lead heat isolates PCB copper dissipation, but the leads and the reference potential can still influence electric fields and capacitive currents. Compare the OFF and ON results with the same fixture. The percentages include these differences and cannot establish 5% intrinsic model accuracy on their own.

- **comparison.csv** uses 100 × (Studio − AEDT) / AEDT. Relative errors are omitted for a zero target or zero measurement. The `review` column flags results that require verification. If the global displacement switch cannot be confirmed or the OFF P1 control differs by more than 2%, the script retains the values and withholds the affected comparisons and paired change. If the OFF current probes are missing or their turn-sum residual exceeds 1.5 mA RMS, it withholds the ON secondary-current error. Include a screenshot of each global checkbox if the beta reports inconsistent flags. The current metric is an estimate from four cross-sections per foil. Review the logs before using percentages. Terminal impedance includes the primary fixture. Only the board heat is partitioned.
- **…_cuts.csv** includes one P1 polarity check, 24 S1 foil currents, eight signed turn sums, and one mean. Each measurement integrates the complex y component of current density inside copper over a 0.20 mm slab, divides by its width, and applies the clockwise sign and peak-to-RMS conversion. The probes span the two x half-planes at y = ±3.5 mm, clear of vias. Turn 1 combines layers 1, 5 and 9. Turn 2 combines 3, 7 and 11. Sum complex parallel currents before averaging over turns and angular sections. A global sign reversal from source orientation affects phasor signs. Check the P1 control before comparing phase.
- **…_fields.csv** separates P1 on the PCB, the two external leads (`P1_leads_W`), and the entire S1. The optional T-Omega diagnostic reports `bridge_W` instead. The code integrates peak |J|²/(2σ) in copper. A-Phi can also use σ|E|²/2 if J is unavailable. The T-Omega diagnostic can use cycle-average OhmicLoss. Copper displacement is negligible at these frequencies. The exporter withholds board totals if the P1 partition misses closure by more than 2%. The ON case requires positive PCB electric energy for comparison. Missing quantities remain blank.
- **Ferrite conduction** in A-Phi uses ½ Re ∫ E · J* dV over each core half with peak fields. For the lossless permittivity in this test the displacement term contributes zero real power. At an insulator threshold of 1 S/m expect negligible ferrite conduction. Check any discrepancy in both designs before trusting field impedance. If either integral is unavailable the field impedance at that frequency is left blank. This test does not estimate hysteresis loss.
- **Impedance** uses terminal voltage divided by terminal current if available, with the specified 1 A peak used when a current report is absent. A separate estimate uses the closed-domain complex power. With peak current 1 A, Z = 2P + j4ω(Wm − We), where Wm and We are cycle-average energies and P includes all dissipative volumes. Z includes the full P1 fixture. Avoid equating Re(Z) with winding copper resistance.
- **Resolution checks.** The OFF P1 cut should be near 0.7071 A RMS. Opposing currents of several hundred milliamperes can leave a small difference. To assess a 5% current target, the OFF turn-sum residual and the change with refinement should be well below 1.59 mA. Check stability of both per-winding heat values and the ON−OFF change as well. A converged energy residual alone is insufficient. No automatic accuracy claim is made.

## Further runs

| Script | When to use it |
|---|---|
| **04_build_finer_pair.py** | Activate the blank A-Phi template again. Repeat the pair with a 0.1% adaptive target and nine minimum passes, compared with 0.35% and five. Solve both, then rerun **02**. |
| **11_build_HFSS.py** → **12_export_HFSS.py** | Independent Driven Modal check with PCB dielectric loss and a single P1 port. Covers 0.5–2.5 MHz. Run **13_refine_HFSS.py** after the wide sweep for a 500 Hz grid around the first admittance crossing. Solve Fine, then rerun **12**. Send the **hfss_export_….zip**. See [HFSS instructions](HFSS.md). |
| **03_build_Maxwell_sweep.py** | Maxwell resonance test. Use the same blank A-Phi template. Inspect displacement ON, solve Setup1, then use **02**. Saves fields at 23 samples from 1.0 to 2.1 MHz. This can use considerable disk space. If a crossing is bracketed, edit SWEEP_HZ to narrow the interval in a new project. |
| **05_build_TOmega_diagnostic.py** | Optional standard Eddy Current diagnostic using the original P1 bridge. Solve both and run **02**. The two T-Omega designs differ only in PCB displacement. Air and ferrite displacement are off. The standard formulation has limitations along driven conductors. This check alone cannot establish the full distributed response. |
| **studio_reference.py** | Optional CPython 3 utility for regenerating the prediction files from the v7.24.0 repository. Put the Studio root on PYTHONPATH or run it from maxwell_tests/rlc_validation in the repository. Never run it inside AEDT. |

Studio predicts a first open-S1 impedance peak near **1.544 MHz**. Compare the sampled magnitude peak and the frequency bracket where Im(1/Z) crosses from negative to positive. A coarse sweep can miss a narrow peak. The two frequencies may differ under damping. A peak at a scan endpoint requires a wider scan. Use a finer mesh and repeat the finite-domain test with a larger box if the answer is sensitive. The default half-width is 80 mm. Changing HALF_WIDTH_MM moves the X, Y and lower Z boundaries. In the A-Phi runs the upper Z wall stays fixed at 11.82 mm so both lead ends remain on the boundary. Both Maxwell and HFSS have finite boundaries. Neither is an open-space radiation test.

## Ansys references

- [2024 R2 Windows project and solver path limits](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/SavingProjects.htm) and [A-Phi field quantities](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/3DEddyCurrent_APhi_FieldDefinitions.htm)
- [2024 R2 Eddy Current A-Phi voltage requirement](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/Eddy%20Current%20A-Phi%20Boundaries%20and%20Excitations.htm) and [current and voltage excitations](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/EddyCurrent_APhi_Excitations.htm)
- [AssignVoltage for Eddy Current A-Phi](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/AssignVoltageMaxwell.htm) and [showing conduction paths](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/ShowingandVerifyingConductionPaths.htm)
- [2024 R2 frequency-domain A-Phi solver and beta options](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/FrequencyDomain%28EddyCurrent%29APhiSolver.htm)
- [Displacement current switching](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/SettingEddyEffectsandDisplacementCurrent.htm) and [2024 R2 A-Phi permittivity limitation](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/3DEddyCurrent_APhi_ParameterExtraction.htm)
- [Maxwell scripting guide for 2024 R2](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/PDFs/MaxwellScriptingGuide.pdf) and [global displacement scripting form in the later guide](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v252/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/SetEddyEffect.htm)
- [Eddy Current modeling limitations](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Maxwell/Content/Maxwell/IntroductiontoMaxwell.htm?TocPath=Maxwell+Help%7CMaxwell+3D+Technical+Notes%7CMaxwell+3D+Solutions%7C_____0)
