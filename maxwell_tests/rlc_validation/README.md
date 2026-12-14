# PM_FWX_01 | Open-secondary validation in AEDT

**Run 01 and 02 first.** These scripts target the native IronPython engine in AEDT 2024 R2. They create a new project from the PM_FWX_01 geometry included here. You do not need Studio, PyAEDT, or your previous Maxwell projects to run them. Keep every file in this folder together. Run only the numbered scripts. The scripts have undergone offline checks with simulated AEDT responses. A real Ansys run is still required.

## First experiment · 500 kHz

1. Extract the entire ZIP to a short writable local path such as `C:\PMtest`. In AEDT 2024 R2 go to **Tools → Options → General Options → Desktop Configuration → Beta Options** and enable **Maxwell Eddy Current A-Phi Solution**. Restart AEDT if prompted.
2. Select **Tools → Run Script → 01_build_Maxwell_pair.py**. It creates a separate project under `runs/pair_…`. The project has two designs. The script creates and validates their setups without launching any solves.
3. In **each design**, right-click **Excitations → Set Eddy Effects**. Confirm the single global **Displacement Current** checkbox is **cleared for PM_AP_OFF** and **checked for PM_AP_ON**. Set it manually if needed. The 2024 R2 beta can lack a reliable per-object readback for the global setting. If you see a table of separate objects, stop and check the solution type. Verify that **pri** uses **Double Potentials**, 1 A peak at 0°, on the P1 bridge. S1 has no source, jumper, lead, ground, load or port.
4. Save. Right-click the **new project → Analyze All** or analyze **Setup1** under each design. Wait for both to finish. Check adaptive convergence for both, then save. Retain the matching `.aedtresults` folder.
5. With either design active, run **02_export_Maxwell.py**. It reads both saved solutions. The section integrals can take time. Keep the design in Global coordinates and millimetres. The script creates temporary non-model integration boxes and calculator expressions and removes them afterward. It never starts a solve.
6. Send the new **runs/export_….zip** named in Message Manager. It includes the comparison, raw fields, current samples, convergence exports when supported and the log. If either convergence file is absent, include the Setup1 convergence screenshot. No project or field database is needed initially.

If A-Phi is missing, use **11** and **12** with HFSS if available. If the build fails, send the corresponding `runs/…/run_log.txt`, the first red Message Manager entry and your exact AEDT version. If the export reports incomplete data, send the partial ZIP. Keep any completed solves.

## Hypothesis and reference values

The two Maxwell designs use the same 5:2 ungapped ER23/3.6/13 core, 11 copper foils, 70 µm copper, 127 µm polyimide between layers, four plated barrels per via site and 100 °C copper conductivity of 44.1301281 MS/m. The 1 A peak P1 source corresponds to 0.70710678 A RMS. Both S1 ends terminate at their PCB vias. An open secondary can still dissipate heat through eddy currents and circulating currents among parallel foils. Its signed mean transport current should approach zero with displacement disabled.

**Studio predictions only.** These numbers are the four-section Coupled foil model on the standard mesh. All copper columns exclude the above-board fixture. The top-fed rows use Studio’s via network with the primary feed on the top surface. The original window uses ideal device terminals. Compare the Maxwell pair against the top-fed rows.

| Studio reference at 500 kHz | P1 mW | S1 mW | Board copper mW | Mean S1 mA RMS | Input magnitude Ω |
|---|---:|---:|---:|---:|---:|
| Top-fed, displacement off | 13.441 | 11.885 | 25.326 | 0 | 605.97 |
| Top-fed, displacement on, lossless PCB | 16.385 | 15.094 | 31.479 | 31.826 | 676.92 |
| Device, displacement off | 13.400 | 11.772 | 25.172 | 0 | 605.97 |
| Device, displacement on, tan δ 0.002 | 16.353 | 14.953 | 31.306 | 31.826 | 676.92 |

The main predicted change is **+6.153 mW of board copper**. Record both absolute values and the paired change. In the 2024 R2 A-Phi run the PCB has εr = 3.4 and zero loss tangent because the solver lacks complex permittivity support in this release. The comparison also uses zero loss tangent. For the original lossy case, use the independent HFSS test. The top-fed lossy model predicts 78.883 mW of separate dielectric dissipation. The fixed ferrite has μr = 3000, εr = 1 and conductivity 0.2 S/m in AEDT. Its conduction loss is separate. Studio models the core as an equipotential floating node for capacitance. Real ferrite has dispersion and finite conductivity. This is a normalized linear simulation. It can require voltages and flux densities beyond those of a practical converter.

## Interpreting the export

- **comparison.csv** uses 100 × (Studio − AEDT) / AEDT. Relative errors are omitted for a zero target or zero measurement. The current metric is an estimate from four cross-sections per foil. Review the logs before using percentages. Terminal impedance includes the primary fixture. Only the board heat is partitioned.
- **…_cuts.csv** includes one P1 polarity check, 24 S1 foil currents, eight signed turn sums, and one mean. Each measurement integrates the complex y component of current density inside copper over a 0.20 mm slab, divides by its width, and applies the clockwise sign and peak-to-RMS conversion. The probes span the two x half-planes at y = ±3.5 mm, clear of vias. Turn 1 combines layers 1, 5 and 9. Turn 2 combines 3, 7 and 11. Sum complex parallel currents before averaging over turns and angular sections. A global sign reversal from source orientation affects phasor signs. Check the P1 control before comparing phase.
- **…_fields.csv** separates P1 on the PCB, the bridge including the two contacts, and the entire S1. The code integrates peak |J|²/(2σ) in copper, with cycle-average OhmicLoss as fallback. Copper displacement is negligible at these frequencies. The exporter withholds board totals if the P1 partition misses closure by more than 2%. The ON case requires positive PCB electric energy for comparison. Missing quantities remain blank.
- **Impedance** uses terminal voltage divided by terminal current if available, with the specified 1 A peak used when a current report is absent. A separate estimate uses the closed-domain complex power. With peak current 1 A, Z = 2P + j4ω(Wm − We), where Wm and We are cycle-average energies and P includes all dissipative volumes. The primary bridge remains in Z. Avoid equating Re(Z) with winding copper resistance.
- **Resolution checks.** The OFF P1 cut should be near 0.7071 A RMS. Opposing currents of several hundred milliamperes can leave a small difference. To assess a 5% current target, the OFF turn-sum residual and the change with refinement should be well below 1.59 mA. Check stability of both per-winding heat values and the ON−OFF change as well. A converged energy residual alone is insufficient. No automatic accuracy claim is made.

## Further runs

| Script | When to use it |
|---|---|
| **04_build_finer_pair.py** | Repeat the same pair with a 0.1% adaptive target and nine minimum passes, compared with 0.35% and five. Solve both, then rerun **02**. |
| **11_build_HFSS.py** → **12_export_HFSS.py** | Independent Driven Modal check with PCB dielectric loss and a single P1 port. Covers 0.5–2.5 MHz. Run **13_refine_HFSS.py** after the wide sweep for a 500 Hz grid around the first admittance crossing. Solve Fine, then rerun **12**. Send the **hfss_export_….zip**. See [HFSS instructions](HFSS.md). |
| **03_build_Maxwell_sweep.py** | Alternative if HFSS is unavailable. Inspect displacement ON, solve Setup1, then use **02**. Saves fields at 23 samples from 1.0 to 2.1 MHz. This can use considerable disk space. If a crossing is bracketed, edit SWEEP_HZ to narrow the interval in a new project. |
| **05_build_TOmega_diagnostic.py** | Optional standard Eddy Current diagnostic. Solve both and run **02**. The two T-Omega designs differ only in PCB displacement. Air and ferrite displacement are off. The standard formulation has limitations along driven conductors. This check alone cannot establish the full distributed response. |
| **studio_reference.py** | Optional CPython 3 utility for regenerating the prediction files from the v7.24.0 repository. Put the Studio root on PYTHONPATH or run it from maxwell_tests/rlc_validation in the repository. Never run it inside AEDT. |

Studio predicts a first open-S1 impedance peak near **1.544 MHz**. Compare the sampled magnitude peak and the frequency bracket where Im(1/Z) crosses from negative to positive. A coarse sweep can miss a narrow peak. The two frequencies may differ under damping. A peak at a scan endpoint requires a wider scan. Use a finer mesh and repeat the finite-domain test with a larger box if the answer is sensitive. Maxwell uses an 80 mm half-width vacuum region. Change HALF_WIDTH_MM in the builder for a 120 or 160 mm repeat. Both Maxwell and HFSS have finite boundaries. Neither is an open-space radiation test.

## Ansys references

- [2024 R2 frequency-domain A-Phi solver and beta options](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/FrequencyDomain%28EddyCurrent%29APhiSolver.htm)
- [Displacement current switching](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/SettingEddyEffectsandDisplacementCurrent.htm) and [2024 R2 A-Phi permittivity limitation](https://ansyshelp.ansys.com/public/views/secured/electronics/v242/en/subsystems/maxwell/content/3DEddyCurrent_APhi_ParameterExtraction.htm)
- [Maxwell scripting guide for 2024 R2](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/PDFs/MaxwellScriptingGuide.pdf) and [global displacement scripting form in the later guide](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v252/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/SetEddyEffect.htm)
- [Eddy Current modeling limitations](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Maxwell/Content/Maxwell/IntroductiontoMaxwell.htm?TocPath=Maxwell+Help%7CMaxwell+3D+Technical+Notes%7CMaxwell+3D+Solutions%7C_____0)
