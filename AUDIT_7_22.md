# Planar Magnetics Studio 7.22.0 review

**14 December 2026 · Baseline 7.21.0 · PM_FWX_01, 500 kHz, 100 °C**

The coupled-foil calculation still meets the 5% target for the saved boundary-terminal resistance and inductance matrices. Individual winding heat and short-circuit inductance need separate validation. The audit found a grid short across very narrow slits, a ferrite boundary used for air and several discrepancies between calculations and displayed or exported results.

## How to use Help

Select **? Help** at the top of a design stage, analysis or export. The small **?** beside a setting opens the corresponding explanation. **F1** uses the focused field where available and otherwise follows the active tab or plot. The reader has 28 offline topics, worked examples, related links and a topic list. **Alt+Left** goes back and **Escape** returns to the form. Opening Help preserves the current inputs.

| Decision | Where to look |
| --- | --- |
| Whether a 25 µm bondline belongs in the center gap | Coil → Core → Help for the material and gap |
| How to specify five primary and two secondary turns with three parallel copies | Windings → Help, then Stackup → Layer order |
| How to represent a Maxwell peak current or an open secondary | AC resistance → current field → F1 |
| Why winding heat differs from the diagonal entries | AC resistance → Plots → R matrix → ? |
| Why leakage differs from a shorted secondary | AC resistance → Plots → Short circuit → ? |
| Whether the flux peak includes DC bias | Operating point → Start flux → ? |
| Which core or fixture to include | Export → open the Maxwell or Q3D parameters → Help |

![AC resistance matrix and its Help dialog](docs/matrix-and-help.png)

The plot above uses the device terminals and signed RMS currents. The top-fed board matrix is a separate table under **Results**.

If a small window hides the input row, select **Inputs**. **Show** lists the available plots. Changing an input marks the current report as the previous result until **Recompute** succeeds. Reopen an analysis after changing the underlying design.

## Physics and analysis findings

| Finding | Reproduction and correction |
| --- | --- |
| DC sheet conduction | In an ER23 turn with a 40 µm slit, 2 oz copper and 100 °C, a 50 µm grid bridged the ends. Aligning a grid column with the slit changed 0.12659 to **3.11768 mΩ**. The 25 µm grid gives **3.10268 mΩ**. This removes the false short while leaving ordinary resolved turns unchanged. |
| Air-core field | With the same nominal PM_FWX_01 geometry and relative permeability 1, the matching ferrite return was still active. The ring and coupled solvers now use the air field. L11 changed from 0.13752 to **0.25625 µH** for rings and from 0.13900 to **0.27252 µH** for coupled foil. |
| Operating-point AC resistance | In the 350 kHz forward pulse check with the optional user multiplier set to 1.4, primary AC watts were 15.877 mW but the reported effective resistance implied 11.341 mW. Both now give **15.877 mW**. The default remains 1.0. The DC and core terms are unchanged. |
| Phasors and energy | The scalar 1D calculations now use magnitude squared and conjugate products for complex currents. Tests compare them with independent resistance and leakage matrix calculations. |
| Harmonics and placement | Centered Fourier integration resolves very narrow ramps. Overlapping waveform segments, out-of-range MMF shares, conflicting terminal selections and a board extending beyond the core window under a blank layer are rejected. |
| Consistency checks | For the three example designs at 500 kHz, the foil network, axisymmetric, ring, horseshoe and coupled models gave positive-definite R and L matrices. For the tested complex drive, summed foil and link heat agreed with terminal power within 2 × 10⁻¹⁵ W. Separate tests check capacitance charge balance, passivity, material loss units and volt-seconds. |

These are numerical consistency checks. They establish neither manufacturing tolerances nor agreement with measurements on other cores or stackups. The operating-point calculation uses a 1D waveform model. It assumes equal sharing between parallel layers and can miss localized gap losses. The current-density and via checks do not solve operating temperature.

## Recheck against the saved Maxwell results

The columns show the largest absolute entry error among 11, 12 and 22 for each reciprocal matrix. Each entry uses its own Maxwell value as the denominator. The board resistance reference was reconstructed from copper heat with external lead heat removed. The boundary comparison adds the analytical lead extension. The jumper model omits jumper flux. No coefficients were fitted to these results.

| Reference and quantity | Standard | Fine | Both meshes within 5% |
| --- | ---: | ---: | --- |
| Closed annuli R | 0.88% | 0.82% | Yes |
| Closed annuli L | 0.60% | 0.50% | Yes |
| Top-fed PCB R | 3.91% | 3.90% | Yes |
| Top-fed PCB L | — | — | No matching Maxwell reference |
| Boundary terminals R | 3.24% | 4.04% | Yes |
| Boundary terminals L | 0.88% | 0.78% | Yes |
| Copper jumpers R | 4.40% | 5.22% | No |

### Where the 5% target still fails

The open-primary heat is the largest relative discrepancy. Its absolute error is about 0.46 mW on the standard mesh. A matrix entry measures terminal response. It does not say which winding receives the heat. Likewise, short-circuit inductance depends on cancellation between large terms.

| Test | Maxwell | Standard | Fine |
| --- | ---: | ---: | ---: |
| Short-circuit inductance at the boundary | 74.713 nH | 82.108 nH (+9.90%) | 81.920 nH (+9.65%) |
| Balanced PCB heat | 20.793 mW | 19.678 mW (−5.36%) | 19.538 mW (−6.03%) |
| Open-primary heat with secondary driven | 0.978 mW | 0.519 mW (−46.92%) | 0.501 mW (−48.76%) |

The single-drive currents are 1 A peak and the balanced case is +1 A and −2.5 A peak. Divide peak amplitudes by √2 before using the Studio RMS fields. See the [full comparison](WINDING_FIELD_BENCHMARK.md) for other drive and fixture errors. The most useful independent follow-up would be a jumper-free pad measurement with the same contact geometry, including a separate winding heat integral and a direct-short impedance.

## Desktop, plotting and export checks

- Inspected the four design stages, six analysis windows and six parameter forms including all three single-script terminal choices. Checked 120 desktop layouts at 96 and 144 DPI on Linux Tk. Also exercised the Q3D results reader using the bundled analytical matrix. This replay checks the data path only.
- Tested 25 chart cases at four sizes. Fixed crowded capacitance labels, sweep labels and legends, and a coupling marker that used an interpolated value. The marker now uses the solved value and identifies the winding pair. Via land failures contribute to the clearance verdict.
- Compact windows keep the solver names, units and Short circuit view accessible. Tables use measured fonts, scrolling and wrapped headers. Dense plots can omit intermediate labels. The Results tab retains the values.
- Checked five saved designs, including the three examples, ER23 and PM_FWX_01. KiCad CLI 10.0.8 reported zero violations and zero unconnected items on all five generated boards, both before and after zone refill. Real fabrication constraints still need the fabricator's rules.
- Generated five DXF exports, five LTspice packages and 30 AEDT scripts covering magnetostatic, Q3D winding and layer nets, Eddy Current jumpers and both pad-port modes. Checked the scripts for Python syntax. The bare-board Q3D reference now reports **0.2568 µH** for PM_FWX_01 L11 in place of the **177.8688 µH** ferrite estimate. These are analytical loop estimates. Q3D partial inductances depend on the return path. Maxwell sweep warnings now stop at the requested frequency.
- AEDT, LTspice and native Windows rendering were not run. The Maxwell comparison uses saved results. The checks cover representative designs, window sizes and keyboard paths. They do not establish usability for every display, user or custom design.

## Test record

The desktop discovery run passed 464 tests with no skips. Three additional tests for the new help reader and navigation passed separately, bringing the total to **467 distinct passing tests**. The final desktop checks repeated 31 tests at 96 DPI and 11 at 144 DPI. These repetitions are excluded from the total.

## Reproduce

Use the full source folder, Python with Tk, NumPy, SciPy, Matplotlib and threadpoolctl. Start a desktop session for the Tk checks and install KiCad CLI for native board checks. Review any skipped tests on headless systems.

```sh
python -m unittest discover -v
python benchmark_boundary.py
python benchmark_boundary.py --mesh fine
```
