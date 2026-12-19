# Graphical Maxwell Circuit and individual foil validation

Studio draws an editable **Foil_Circuit** schematic in the same AEDT project as the **Foils_…** Maxwell 3D design. Each populated layer has an independent solid winding. Every series turn occupies a column, and the foils in parallel share two rails. The test isolates current sharing in an ideal annular winding. It excludes slits, pad extensions, vias, leads and jumper copper.

New exports from Studio 7.29.0 use the [angular return model](MAGNETIC_RETURN_729.md). The packaged 7.28.1 case below retains its original predictions and project identity. Keep each case with its matching prediction files.

## Inspect PM_FWX_01 without solving

1. Extract [the prepared S1 case](maxwell_tests/foil_circuit/PM_FWX_01_Foil_Circuit_v7.28.1.zip) to a fresh writable folder. Keep all seven files together. For an immediate view outside AEDT open `foil_schematic.svg`.
2. In AEDT choose **Tools → Run Script** and run `01_build_foil_circuit.py`. It creates a new project beside the scripts and leaves **Foil_Circuit** active. In Project Manager double-click **Foil_Circuit** to reopen it. This step starts no analysis and leaves earlier projects untouched.
3. Inspect the page tabs in the schematic editor. **Page1** shows P1 with five series turns and a 0 A source representing the open port. **Page2** shows S1 with two groups of three parallel foils, connected in series and driven at 1 A peak. The editor assigns the displayed current source IDs.

![PM_FWX_01 reference drawing from Studio](maxwell_tests/foil_circuit/PM_FWX_01_Foil_Schematic_v7.28.1.svg)

### How the drawing connects to Maxwell

The builder saves both designs, exports the drawn circuit to `Foil_Circuit_from_AEDT.sph` and checks it against the independent `foil_circuit.sph` reference. The check allows AEDT to rename nodes and sources. It verifies the ordered winding terminals, driver location, polarity, frequency, peak amplitudes and ground connections. Only the verified **schematic export** is attached to Maxwell 3D. No fallback silently connects the reference file.

Look for the completion message in `foil_build.log`. A drawing can exist in a saved project even if attachment failed. If the check fails, keep the log and both SPH files for diagnosis. Do not analyze an incomplete build. In the 3D design use **Excitations → External Circuit → Edit External Circuit** to inspect the attached inductors and sources. The graphical editor is a separate design.

The field solver uses a snapshot of the circuit. Editing the schematic later requires updating the netlist in Maxwell. Use a fresh Studio export for a comparable baseline. A manually altered model or refreshed circuit can invalidate the frozen prediction.

## Read a saved PM_FWX_01 solution after the CORE_BOT error

If the original 7.28.1 reader stopped at `Expected GetCoreLossEffect(CORE_BOT) = False`, copy only the revised `02_read_foil_results.py` from the matching S1 kit into the solved folder. Keep the original builder and case there. Activate the solved Maxwell 3D design and run the revised reader. Leave the project settings and solution intact.

The old builder listed both halves in [SetCoreLoss](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/SetCoreLoss.htm). The Boolean controls field feedback. [GetCoreLossEffect](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/GetCoreLossEffect.htm) reads the selection. The original linear ferrite has no core-loss definition. For an unmodified legacy project the reader checks both material assignments and looks for a reported total core loss. Any nonzero total stops the export. Absence of that report is logged separately. New builds select an empty object list.

The log includes total solid loss by pass when Maxwell exposes the adaptive history. Check whether loss stabilized separately from energy convergence. The CSV always uses LastAdaptive.

## When ready to solve

1. To generate your own case choose **Design review → Export → Maxwell foil circuit** or **AC resistance → Maxwell comparison → Export foil circuit**. For this benchmark choose S1, **1 A peak**, **500 kHz** and **100 °C**. The saved settings file alone opens at a different frequency. Use the steps above to build the new case.
2. Switch to **Foils_…** in Project Manager. Confirm T-Ω, the correct frequency, solid copper and eddy effects on in the foils. Core loss and displacement current should both be off.
3. Analyze **Setup1**. Check the change in loss across adaptive passes as well as energy convergence. Save the solved project.
4. Leave this design active and run `02_read_foil_results.py`. It reads **Setup1 → LastAdaptive**, clears the calculator stack, creates and removes temporary expressions and leaves the saved solution unchanged. Inspect `foil_readback.log` for settings AEDT could not report. The reader refuses to overwrite an earlier measurement.
5. In Studio choose **Compare foil currents** in either location and open `foil_measurements.csv` with the original `case.json` beside it. The comparison uses the exported prediction even if another Studio design is now open. Review **Foil currents**, **Copper loss** and **Winding totals**. The per-layer data and error columns are saved to `foil_comparison.csv`. A changed comparison gets a numbered filename.

The target is native AEDT 2026 R1, with the legacy EddyCurrent identifier for earlier releases. The generated scripts run in AEDT's Python environment. PyAEDT and PyETK are unnecessary. Generation in Studio uses its standard mesh and requires SciPy. The first live AEDT check of schematic creation, attachment and saved-field results is pending.

## What the first run tests

The sample is an 11-foil, 5:2 transformer with 70 µm copper. Its 3C95 model has fixed relative permeability 3000. The nominal center gap and bondline are zero. The two secondary turns are in series. Each contains three foils in parallel. P1 has five series turns and a zero-current source at the port. Each independent Maxwell winding uses one parallel branch so the external network determines the division of current. The SPH file supplies no per-foil predicted currents or compensating impedances.

| Winding or turn | Layers | Expected phasor sum |
|---|---|---|
| P1, each of five turns | L02, L04, L06, L08, L10 | 0 A per turn |
| S1, turn 1 | L01, L05, L09 | 1 + j0 A peak |
| S1, turn 2 | L03, L07, L11 | 1 + j0 A peak |

### Studio predictions for this fixture

The mirrored layer pairs below have equal predictions to the shown precision. Read each magnitude and loss as the value **per foil**. The first turn carries most of its current on L01, with the second turn mirrored on L11. This is a sensitive test of parallel sharing. The three magnitudes do not add to one because their phases differ.

| Layers | Peak magnitude (A) | Phase (°) | Copper loss (mW) |
|---|---:|---:|---:|
| L01, L11 | 0.737512 | +10.218 | 1.039286 |
| L05, L07 | 0.092647 | −17.985 | 0.061074 |
| L09, L03 | 0.212299 | −28.785 | 0.144993 |
| L02, L10 | 0 | — | 0.138078 |
| L04, L08 | 0 | — | 0.058604 |
| L06 | 0 | — | 0.046109 |

Studio predicts **0.439475 mW in P1**, **2.490706 mW in S1**, and **2.930180 mW total**. Local eddy currents dissipate power even where net current is zero. Compare these values only with the matching annular model. The boundary test and script 17 use physical PCB geometry and a different field distribution. Neither native-pair results nor legacy matrix reports are input to this comparison.

## Reading the comparison

- All currents are peak phasors. Positive current crosses the section in global +X. Each winding's section is placed on the side corresponding to its terminal circulation. Studio converts its internal RMS phasors to this convention. Maxwell's AC ohmic loss is already time averaged.
- The importer checks the case fingerprint, frequency, physical layer numbers, units in the CSV header and numerical validity. The fingerprint includes geometry and netlist digests and the reference solution. Keep the generated design unchanged. The reader cannot detect every subsequent geometry or material edit.
- On each series turn the complex sum of the parallel currents must be within 2% of the input peak amplitude of its target. This is an absolute tolerance of 20 mA at 1 A, including passive windings. Integrated heat must sum to within 2% of Maxwell's independent SolidLoss. These are import consistency gates. Check convergence separately.
- Phasor error is `100 × |I_Studio − I_Maxwell| / |I_Maxwell|`. A phase difference is wrapped to [−180°, 180°). Signed heat error is `100 × (P_Studio − P_Maxwell) / P_Maxwell`. The total comparison uses the sum of measured foil losses. Error magnitudes above 5% are highlighted.
- Phase is omitted at or below 0.1% of drive amplitude. The current percentage is omitted when the Maxwell reference is that small. Single-foil open turns always show absolute current error only. Heat percentages are omitted at or below one millionth of total measured heat. The CSV retains real and imaginary amperes.
- If a turn check fails, inspect polarity, source amplitude, membership and mesh. Do not normalize the data to force agreement. If turn sums pass but individual currents differ, examine the relative phases and magnitudes before interpreting loss. Agreement here still leaves the via, pad and lead models to test separately.

## Reproduce from Python

From the Studio folder, use a fresh output directory for each experiment. The generator makes a separate subdirectory for each kit.

```bash
python maxwell_tests/foil_circuit/build_kit.py runs --drive S1
python maxwell_tests/foil_circuit/build_kit.py runs --drive P1
python -m unittest discover -p "test_foil*.py"
```

The schematic replay reconstructs connectivity from component pins, grounds and wire endpoints and checks the resulting netlist against the winding plan. The electrical regression parses the SPH cards and solves the nodal equations using Studio's unreduced complex foil impedance matrix. It checks the wiring independently of Studio's loop reduction. Both use the same magnetic solution. Mock AEDT tests check the emitted automation and CSV handling. Neither check measures solver agreement.

For custom automation use `planar_magnetics_foil_validation.export_foil_kit` and `compare_measurements`. The first accepts the design geometry, winding plan, stack and physical core settings. The second accepts the measured CSV path. One winding is excited at 0° while the others are nominally open. Arbitrary load impedances and multi-source excitations are outside this fixture.

## Implementation references

- [Maxwell Scripting Guide, native schematic commands](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/PDFs/MaxwellScriptingGuide.pdf#page=1399)
- [Ansys Maxwell AC Magnetic external circuit setup](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/maxwell/ExternalCircuitSetupfor3DEddyCurrent.htm)
- [Maxwell EditExternalCircuit scripting interface](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/EditExternalCircuit.htm)
- [Ansys PyETK circuit workflow](https://github.com/ansys/ansys-pyetk/blob/7333e8cee10bab62e3596844fb209c78454a3eba/src/ansys/aedt/toolkits/electronic_transformer/backend/workflows/circuit.py) and [ACT netlist format example](https://github.com/beliaev-maksim/ansys-electronic-transformer-act/blob/564c61d2c71405329bbf356e354b9ca5ffb28e10/unittests/reference_circuit.sph). Studio generates the circuit directly from its own winding plan.
