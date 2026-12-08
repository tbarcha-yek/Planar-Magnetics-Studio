# Three rehearsal designs for Planar Magnetics Studio 7.6.0 and later

These are provisional teaching examples. All three use the same ER23/3.6/13 core set so a change in center-post gap or winding turns has a visible effect on inductance. Voltages, currents, gaps and targets are illustrative assumptions for the presentation.

## Open an example

1. Start the Studio. On **Coil**, choose **Load settings…** and select one of the three JSON files below. Use **Core** to see the manufacturer, core set, material, magnetic gap, and adhesive bondline. **Margins** shows the Global cut-out margin, the cut-out corner radius and the copper spacing. **Dimensions** lists the resulting board cut-out and the core fit.
2. Select **Continue →** to review **Windings**, then **Continue →** to inspect the layer assignments in **Stackup**. Another **Continue →** opens **Design review**. **Coupling / inductance matrix** shows terminal inductance. Close that window and open **Operating point**.
3. Enter the temporary fields from the second table, select **Recompute**, and read **Results**. A copied report includes the input values. **Save settings…** records the physical design and default frequency and temperature. The pulse voltage and width, load currents, starting flux, current-density limit and 3D AC factor must be reentered each time the Operating point window opens.
4. To change examples, close any open analysis window. Select **← Back** three times to reach **Coil**, then select **Load settings…**.

## What the files contain

| Settings file | Winding configuration | Center-post gap | Layer order, top to bottom | Nominal build |
|---|---|---:|---|---:|
| `01_forward_ungapped.json` | Transformer, P1 5 turns × 1 sheet per turn, S1 2 turns × 2 sheets per turn | 0 mm | P1:T1, S1:T1, P1:T2, S1:T1, P1:T3, S1:T2, P1:T4, S1:T2, P1:T5, blank | 1.843 mm |
| `02_flyback_gapped.json` | Transformer, P1 4 turns × 1 sheet, S1 2 turns × 1 sheet | 0.20 mm | P1:T1, P1:T2, S1:T1, S1:T2, P1:T3, P1:T4 | 1.055 mm |
| `03_inductor_gapped.json` | Inductor, P1 3 turns × 2 sheets per turn | 0.30 mm | P1:T1, P1:T1, P1:T2, P1:T2, P1:T3, P1:T3 | 1.055 mm |

All use model `3F36_simple`, a 0 µm adhesive bondline, clockwise windings, centered PCB placement, 2 oz copper and 5 mil (0.127 mm) polyimide between adjacent sheets. The saved defaults are 350 kHz and 25 °C. All three keep the 0.6 mm uncoated copper spacing they were built with, so **Conformal coating** opens unticked. The board cut-outs use the 0.15 mm **Global margin** and the automatic 0.60 mm corner radius, which is the cut-out radius recommended on the ER23/3.6/13 datasheet. Each outer-leg cut-out is 12.900 mm high with a 17.350 mm leg opening, leaving 0.0750 mm minimum modeled ferrite clearance and 0.3000 mm minimum modeled copper clearance. These clearances apply to the finished analytical profile before routing-process variation.

## Operating-point entries

| Temporary field | Forward | Flyback | Inductor |
|---|---:|---:|---:|
| On voltage at P1 (V) | 28 | 24 | 7 |
| On time (µs) | 1.000 | 0.800 | 1.190476 |
| Switching frequency (kHz) | 350 | 350 | 350 |
| Temperature (°C) | 25 | 25 | 25 |
| Start flux (mT) | Leave blank for the conditional zero-start forward estimate | 0, assumed ideal reset in DCM | +8.09973, calculated below |
| P1 RMS current (A) | 0.6000 | 1.2573 | 3.2856 |
| S1 RMS current (A) | 1.5000 | 2.5146 | No S1 winding |
| J limit (A/mm²) | 30 | 30 | 30 |
| 3D AC factor | 1.0 | 1.0 | 1.0 |

**A useful live comparison.** In the flyback or inductor window, clear **Start flux (mT)** and select **Recompute**. The volt-second swing stays the same. The absolute on-pulse peak becomes unavailable until a starting flux is supplied. Restore the table value to reproduce the results below.

## Engineering worksheet

| Quantity | Forward | Flyback | Inductor |
|---|---:|---:|---:|
| Modeled A_L (nH/turn²) | 3,794.477 | 291.584 | 199.499 |
| Magnetizing inductance L_m (µH) | 94.8619 | 4.66534 | 1.79550 |
| Terminal primary inductance L_PP in the matrix (µH) | 94.8652 | 4.67536 | 1.79550 |
| Pairwise leakage, primary-referred (nH) | 6.6488 | 20.0285 | Single winding |
| On-pulse flux swing ΔB (mT) | 111.554 | 95.618 | 55.334 |
| On-pulse current change ΔI (A) | 0.29517 | 4.11545 | 4.64125 |
| Maximum on-pulse absolute flux (mT) | 111.554 | 95.618 | 63.434 |
| On-pulse peak relative to 520 mT material reference | 21.5% | 18.4% | 12.2% |
| P1 / S1 DC resistance at 25 °C (mΩ) | 12.9116 / 2.6274 | 10.2842 / 5.0939 | 3.8928 / — |
| Modeled AC copper + core estimate (W) | 0.01059 + 0.07091 = **0.08151** | 0.04944 + 0.04285 = **0.09229** | 0.05853 + 0.00718 = **0.06571** |

For a hand calculation, use the app catalog’s effective core area of 50.2 mm², center-post area of 50.27 mm², effective path length of 26.6 mm, and relative initial permeability of 1,600. With zero adhesive thickness, the reluctance is `R = le/(µ0·µi·Ae) + g/(µ0·Apost)` in SI units. The gap term uses the **total center-post gap in the assembled magnetic path**. The outer legs touch in these exercises. A real bondline would add separation at the post and at the outer legs.

Compute `AL = 1/R`, `Lm = Np²·AL`, `ΔB = Von·ton/(Np·Ae)` and `ΔI = Von·ton/Lm`. The terminal inductance in the matrix also includes the model’s allocated leakage for each transformer winding. The forward case’s 3,794.5 nH/turn² is the ideal zero-gap, zero-bondline modeled value. The core catalog independently lists a nominal ungapped A_L of 2,500 nH/turn². Use measured assembly inductance when reconciling a real build.

### Forward transformer

The ideal two-switch forward converter applies +28 V for 1.0 µs every 2.857 µs. With an equal-magnitude negative reset voltage for a further 1.0 µs, 0.857 µs remains before the next on-pulse. The illustration assumes negligible remanence and a zero starting flux. For continuous output-inductor current, the ideal output is `28 × (2/5) × 0.35 = 3.92 V`. The 0.60 A primary and 1.50 A secondary inputs are a balanced fundamental-equivalent loss exercise. Their ampere-turns are 3.0 A·turn on each winding. They are independent of the 0.295 A magnetizing-current rise.

### Flyback transformer

Assume an ideal 24 V input, a 12 V output, a 4:2 turns ratio, and discontinuous conduction (DCM). The primary ramps from zero to **4.115 A** in 0.8 µs. At switch turnoff the ideal secondary starts at **8.231 A**. Its 12 V output reflects 24 V to the primary, giving another 0.8 µs to demagnetize and 1.257 µs of idle time. The magnetizing energy is `½Lm·Ipk² = 39.51 µJ`, equivalent to 13.83 W at 350 kHz before losses. Each triangular current pulse occupies 28% of the cycle, giving `Irms = Ipk·√(0.28/3)`. Enter the resulting winding RMS currents from the table. The zero start assumes negligible remanence.

### Buck inductor

Assume an ideal 12 V to 5 V continuous-conduction buck with 3.0 A DC output. During the on-pulse the inductor sees **7 V**. The duty is 5/12, so its on-time is **1.190476 µs**. The calculated 4.641 A peak-to-peak ripple gives a 0.67938 A valley, 5.32062 A peak and `√(3² + ΔI²/12) = 3.2856 A` full-waveform RMS current. Using constant modeled L and negligible remanence, `Bvalley = L·Ivalley/(N·Ae) = 8.09973 mT`. Entering that start gives **63.434 mT** at the end of the pulse.

## Reading the estimates

The material reference is a catalog-model value at 25 °C. Each percentage compares that reference with the pulse endpoints under the stated initial condition. The comparison covers one on-pulse. Startup, flux walking, bias-dependent permeability and the assembled part’s hot behavior require separate inputs or measurements.

The copper calculation uses simultaneous, fundamental-equivalent RMS currents with opposite winding senses and equal sharing among parallel sheets. The flyback’s primary and secondary conduct in separate intervals, and the buck current contains both DC and ripple. Substituting their waveform RMS currents into the AC model produces the **displayed rehearsal estimates**. For converter loss prediction, resolve DC conduction, harmonic spectra, phase/timing between windings, fringing and actual copper temperature. Core loss uses an ordinary Steinmetz estimate with AC amplitude ΔB/2.

## References

- Ferroxcube’s ER23/3.6/13 core datasheet gives the effective dimensions and ungapped inductance factors. [Product specifications, ER23/3.6/13](https://ferrite.ru/upload/iblock/c58/ujkumd5w10j5j7ywvrviuhd27h1mkozk/ER23_3.6_13.pdf)
- Texas Instruments describes the two-switch forward reset path in section 13. [Power Topologies Handbook](https://www.ti.com/lit/eb/slyu036a/slyu036a.pdf)
- Texas Instruments describes flyback energy storage and transfer, and discontinuous operation. [Flyback Converters](https://www.ti.com/document-viewer/lit/html/SLVAFK6) · [Designing a DCM flyback converter](https://www.ti.com/document-viewer/lit/html/SSZTCW6)
- Texas Instruments relates continuous-conduction buck ripple, valley and peak to DC load current. [AN-1197, Selecting Inductors for Buck Converters](https://www.ti.com/lit/an/snva038b/snva038b.pdf)
