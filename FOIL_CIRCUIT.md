# Maxwell external circuit and individual foil validation

Studio 7.28.0 connects an external circuit to separate, solid copper rings in Maxwell 3D AC Magnetic T-Ω. Every occupied layer has a terminal, a measured complex current and its own volume integral of ohmic loss. This experiment isolates current sharing and field redistribution in an ideal annular winding. It leaves out slits, pad extensions, vias, leads and jumper copper.

## Run PM_FWX_01

1. Extract [the prepared S1 case](maxwell_tests/foil_circuit/PM_FWX_01_Foil_Circuit_v7.28.0.zip) to a short writable path. Keep all six files together. To generate another case use **Design review → Export → Maxwell foil circuit** or **AC resistance → Maxwell comparison → Export foil circuit**. Select the driven winding, **1 A peak**, **500 kHz** and **100 °C**. The sample settings file alone opens at a different frequency.
2. In AEDT choose **Tools → Run Script** and run `01_build_foil_circuit.py`. It creates a new project beside the scripts and attaches `foil_circuit.sph`. No prior design is edited or solved. The project has one external winding per foil. Inspect the circuit connectivity and excitation before solving.
3. Analyze **Setup1** in the new project. Confirm the T-Ω formulation, 500 kHz, solid copper, eddy effects on in the foils, and core loss and displacement current off. Check the change in loss across adaptive passes as well as energy convergence. Save the solved project.
4. Leave this design active and run `02_read_foil_results.py`. It reads **Setup1 → LastAdaptive**, clears the calculator stack, creates and removes temporary expressions and leaves the saved solution unchanged. Inspect `foil_readback.log` for settings AEDT could not report. The reader refuses to overwrite an earlier measurement.
5. In Studio choose **Compare foil currents** in either location and open `foil_measurements.csv` with the original `case.json` beside it. The comparison uses the exported prediction even if another Studio design is now open. Review **Foil currents**, **Copper loss** and **Winding totals**. The per-layer data and error columns are saved to `foil_comparison.csv`. A changed comparison gets a numbered filename.

The external circuit uses a Maxwell SPH netlist. The target is native AEDT 2026 R1, with the legacy EddyCurrent identifier for earlier releases. The generated scripts run in AEDT's Python environment. PyAEDT and PyETK are unnecessary. Generation in Studio uses its standard mesh and requires SciPy. The first live Maxwell import, solve and saved-field readback for this fixture are pending.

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

The electrical regression parses the SPH cards and solves the nodal equations using Studio's unreduced complex foil impedance matrix. It checks the wiring independently of Studio's loop reduction. Both use the same magnetic solution. Mock AEDT tests check the emitted automation and CSV handling. Neither check measures solver agreement.

For custom automation use `planar_magnetics_foil_validation.export_foil_kit` and `compare_measurements`. The first accepts the design geometry, winding plan, stack and physical core settings. The second accepts the measured CSV path. One winding is excited at 0° while the others are nominally open. Arbitrary load impedances and multi-source excitations are outside this fixture.

## Implementation references

- [Ansys Maxwell AC Magnetic external circuit setup](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/maxwell/ExternalCircuitSetupfor3DEddyCurrent.htm)
- [Maxwell EditExternalCircuit scripting interface](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/EditExternalCircuit.htm)
- [Ansys PyETK circuit workflow](https://github.com/ansys/ansys-pyetk/blob/7333e8cee10bab62e3596844fb209c78454a3eba/src/ansys/aedt/toolkits/electronic_transformer/backend/workflows/circuit.py) and [ACT netlist format example](https://github.com/beliaev-maksim/ansys-electronic-transformer-act/blob/564c61d2c71405329bbf356e354b9ca5ffb28e10/unittests/reference_circuit.sph). Studio generates the circuit directly from its own winding plan.
