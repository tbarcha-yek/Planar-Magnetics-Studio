# Three rehearsal designs for Planar Magnetics Studio 7.13.0

These are provisional teaching examples. All three use the same ER23/3.6/13 core set so a change in center-post gap or winding turns has a visible effect on inductance. Voltages, currents, gaps and targets are illustrative assumptions for the presentation.

## Open an example

1. Start the Studio. On **Coil**, choose **Load settings…** and select one of the three JSON files below. Use **Core** to see the manufacturer, core set, material, magnetic gap, and adhesive bondline. **Margins** shows the Global cut-out margin, the cut-out corner radius and the copper spacing. **Dimensions** lists the resulting board cut-out and the core fit.
2. Select **Continue →** to review **Windings**, then **Continue →** to inspect the layer assignments in **Stackup**. Another **Continue →** opens **Design review**. **Coupling / inductance matrix** shows terminal inductance. Close that window and open **Operating point**.
3. Enter the temporary fields from the second table, select **Recompute**, and read **Results**. A copied report includes the input values. **Save settings…** records the physical design and default frequency and temperature. The pulse voltage and width, load currents, starting flux, current-density limit, 3D AC factor and the **Winding currents** choice must be reentered each time the Operating point window opens.
4. To change examples, close any open analysis window. Select **← Back** three times to reach **Coil**, then select **Load settings…**.

For a board you can solder bench leads to, open **Design review → Export**, select **Expose winding terminals for soldering**, and choose **KiCad board**. The original terminal clusters are exposed on both faces.

## What the files contain

| Settings file | Winding configuration | Center-post gap | Layer order, top to bottom | Nominal build |
|---|---|---:|---|---:|
| `01_forward_ungapped.json` | Transformer, P1 5 turns × 1 sheet per turn, S1 2 turns × 2 sheets per turn | 0 mm | P1:T1, S1:T1, P1:T2, S1:T1, P1:T3, S1:T2, P1:T4, S1:T2, P1:T5, blank | 1.843 mm |
| `02_flyback_gapped.json` | Transformer, P1 4 turns × 1 sheet, S1 2 turns × 1 sheet | 0.20 mm | P1:T1, P1:T2, S1:T1, S1:T2, P1:T3, P1:T4 | 1.055 mm |
| `03_inductor_gapped.json` | Inductor, P1 3 turns × 2 sheets per turn | 0.30 mm | P1:T1, P1:T1, P1:T2, P1:T2, P1:T3, P1:T3 | 1.055 mm |

All use model `3F36_simple`, a 0 µm adhesive bondline, clockwise windings, centered PCB placement, 2 oz copper and 5 mil (0.127 mm) polyimide between adjacent sheets. The saved defaults are 350 kHz and 25 °C. All three keep the 0.6 mm uncoated copper spacing they were built with, so **Conformal coating** opens unticked. The board cut-outs use the 0.15 mm **Global margin** and the automatic 0.60 mm corner radius, which is the cut-out radius recommended on the ER23/3.6/13 datasheet. Each outer-leg cut-out is 12.900 mm high with a 17.350 mm leg opening, leaving 0.0750 mm minimum modeled ferrite clearance and 0.3000 mm minimum modeled copper clearance. These clearances apply to the finished analytical profile before routing-process variation. **Dimensions** also lists the ferrite clearance as routed: a cutter of the 0.60 mm corner radius leaves a fillet where the leg-tip flat meets the window arc, and the core clears that fillet by 0.0595 mm.

The **Layer-by-layer via check** opens with an amber badge on all three. A via land sits 0.575 mm from the next turn of its own winding, 0.025 mm inside the 0.6 mm copper spacing. The smallest gap from a via land to the other winding is 0.711 mm, which meets it. A gap inside one winding carries only the voltage of a turn or two; decide for your fabricator whether to keep it.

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
| Winding currents | by design type (flat pulses) | by design type (flyback) | by design type (DC plus ripple) |
| J limit (A/mm²) | 30 | 30 | 30 |
| 3D AC factor | 1.0 | 1.0 | 1.0 |

**A useful live comparison.** In the flyback or inductor window, clear **Start flux (mT)** and select **Recompute**. The volt-second swing stays the same. The absolute on-pulse peak becomes unavailable until a starting flux is supplied. Restore the table value to reproduce the results below.

**A second one, new in 7.10.1.** In the inductor window enter 1.0 for **P1 RMS current (A)** and select **Recompute**. The badge turns amber and reads **CURRENTS DO NOT FIT THE VOLT-SECONDS**: 7 V for 1.190476 µs ramps the current by 4.641 A, and a ramp of that size is 1.730 A RMS even when it starts from zero. The numbers are still shown, for a waveform scaled to the 1.0 A entered. Restore 3.2856.

## AC resistance and the winding matrix

Open **Design review → AC resistance**. To reproduce this table, change **Winding-loss model** from **Coupled foil** to **2D field**, leave the mesh on **Standard** and select **Recompute**. The three examples open at 350 kHz and 25 °C. Blank current fields use 1 A RMS into P1 and a secondary current that balances the primary ampere-turns. The single-winding inductor uses 1 A RMS as its reference. This flyback reference is a sinusoidal matrix test. The switching-waveform demonstration is in **Operating point**.

| Quantity | Forward | Flyback | Inductor |
|---|---:|---:|---:|
| Reference drive (A RMS) | P1 +1, S1 −2.5 | P1 +1, S1 −2 | P1 +1 |
| P1 copper loss (mW) | 12.9860 | 10.8243 | 40.2144 |
| S1 copper loss (mW) | 16.9706 | 20.8164 | — |
| Total copper loss (mW) | 29.9566 | 31.6407 | 40.2144 |
| P1 effective resistance (mΩ), ratio to DC | 12.9860, 1.0058 | 10.8243, 1.0525 | 40.2144, 10.3308 |
| S1 effective resistance (mΩ), ratio to DC | 2.7153, 1.0336 | 5.2041, 1.0216 | — |
| R matrix, P1 row (mΩ) | 32.594727, 8.457256 | 72.343259, 31.488990 | 40.214369 |
| R matrix, S1 row (mΩ) | 8.457256, 6.343706 | 31.488990, 21.313343 | — |

In the forward example, enter **1** for **P1 current (A)** and **0** for **S1 current (A)**, then select **Recompute**. The winding loses **32.5947 mW** in total. Of this, **23.8304 mW** heats P1 and **8.7643 mW** heats S1. The open secondary has zero net current, so its effective resistance shows a dash. Its copper can still carry eddy currents and its parallel sheets can exchange current. Open **R matrix** to see the same R11 of **32.5947 mΩ**. Clear both fields and recompute to restore the balanced drive. Its total loss is `32.594727 + 6.343706 × 2.5² − 2 × 8.457256 × 2.5 = 29.9566 mW`.

Select **2D field + sweep** to see how the driven windings’ effective AC-to-DC resistance ratios change with frequency. Select **1D layers** to compare the through-thickness estimate. In the 2D model the local field can concentrate currents across the foil width, including near the center gap, and the electrical connections determine current division among parallel sheets. Each matrix describes a single frequency and temperature. Changing just the winding currents changes loss and heat distribution while preserving that matrix.

## Engineering worksheet

| Quantity | Forward | Flyback | Inductor |
|---|---:|---:|---:|
| A_L used (nH/turn²) | 2,500.000, the catalog value | 291.584 | 199.499 |
| Magnetizing inductance L_m (µH) | 62.5000 | 4.66534 | 1.79550 |
| L_m over the ±25 % tolerance of the set (µH) | 46.875 to 78.125 | 4.549 to 4.738 | 1.765 to 1.815 |
| Terminal primary inductance L_PP in the matrix (µH) | 62.5033 | 4.67536 | 1.79550 |
| Pairwise leakage, primary-referred (nH) | 6.6488 | 20.0285 | Single winding |
| On-pulse flux swing ΔB (mT) | 111.554 | 95.618 | 55.334 |
| On-pulse current change ΔI (A) | 0.44800 | 4.11545 | 4.64124 |
| Maximum on-pulse absolute flux on A_e (mT) | 111.554 | 95.618 | 63.434 |
| The same at the smallest section, A_min = 50.0 mm² (mT) | 112.000 | 96.000 | 63.688 |
| Peak at A_min relative to 520 mT material reference | 21.5% | 18.5% | 12.2% |
| P1 / S1 DC resistance at 25 °C (mΩ) | 12.9116 / 2.6274 | 10.2842 / 5.0939 | 3.8928 / — |
| Copper loss, DC part (mW) | 3.70 | 10.18 | 35.04 |
| AC current squared inside the 57 harmonics | 99.22% | 98.81% | 100.00% |
| Copper loss, AC part, one-dimensional (mW) | 7.21 | 53.05, a lower bound | 7.68, a lower bound |
| of which billed for the current beyond the harmonics (mW) | 0.14 | 3.22 | 0.00 |
| Copper loss (mW) | 10.90 | 63.23 | 42.71 |
| Core loss (mW) | 70.91 | 42.85 | 7.18 |
| Copper + core (mW) | **81.81** | **106.08** | **49.89** |
| Via barrel current against the 10 °C chart value | 12% | 20% | 26% |

For a hand calculation, use the app catalog’s effective core area of 50.2 mm², center-post area of 50.27 mm², effective path length of 26.6 mm, and relative initial permeability of 1,600. With zero adhesive thickness, the reluctance is `R = le/(µ0·µi·Ae) + g/(µ0·Apost)` in SI units. The gap term uses the **total center-post gap in the assembled magnetic path**. The outer legs touch in these exercises. A real bondline would add separation at the post and at the outer legs.

Compute `AL = 1/R`, `Lm = Np²·AL`, `ΔB = Von·ton/(Np·Ae)` and `ΔI = Von·ton/Lm`. The terminal inductance in the matrix also includes the model’s allocated leakage for each transformer winding. For the forward case the formula gives 3,794.5 nH/turn², which is two halves mated with no interface at all. The core catalog lists 2,500 nH/turn² for the ungapped set, and from 7.9.1 the app uses that value and shows the ideal one beside it in **Inductance and coupling**. The gapped cases are below the catalog value, so the formula stands for them. Use measured assembly inductance when reconciling a real build.

### Forward transformer

The ideal two-switch forward converter applies +28 V for 1.0 µs every 2.857 µs. With an equal-magnitude negative reset voltage for a further 1.0 µs, 0.857 µs remains before the next on-pulse. The illustration assumes negligible remanence and a zero starting flux. For continuous output-inductor current, the ideal output is `28 × (2/5) × 0.35 = 3.92 V`. The 0.60 A primary and 1.50 A secondary inputs are the RMS values of flat pulses that last for the on-time, 1.014 A and 2.535 A high. Their ampere-turns balance, 3.0 A·turn RMS on each winding. They are independent of the 0.448 A magnetizing-current rise.

### Flyback transformer

Assume an ideal 24 V input, a 12 V output, a 4:2 turns ratio, and discontinuous conduction (DCM). The primary ramps from zero to **4.115 A** in 0.8 µs. At switch turnoff the ideal secondary starts at **8.231 A**. Its 12 V output reflects 24 V to the primary, giving another 0.8 µs to demagnetize and 1.257 µs of idle time. The magnetizing energy is `½Lm·Ipk² = 39.51 µJ`, equivalent to 13.83 W at 350 kHz before losses. Each triangular current pulse occupies 28% of the cycle, giving `Irms = Ipk·√(0.28/3)`. Enter the resulting winding RMS currents from the table. The zero start assumes negligible remanence.

### Buck inductor

Assume an ideal 12 V to 5 V continuous-conduction buck with 3.0 A DC output. During the on-pulse the inductor sees **7 V**. The duty is 5/12, so its on-time is **1.190476 µs**. The calculated 4.641 A peak-to-peak ripple gives a 0.67938 A valley, 5.32062 A peak and `√(3² + ΔI²/12) = 3.2856 A` full-waveform RMS current. Using constant modeled L and negligible remanence, `Bvalley = L·Ivalley/(N·Ae) = 8.09973 mT`. Entering that start gives **63.434 mT** at the end of the pulse.

## Reading the estimates

The material reference is a catalog-model value at 25 °C. Each percentage compares that reference with the pulse endpoints under the stated initial condition. The comparison covers one on-pulse. Startup, flux walking, bias-dependent permeability and the assembled part’s hot behavior require separate inputs or measurements.

The **Operating point** copper calculation gives each winding a textbook waveform with the RMS current entered, chosen by **Winding currents**. **by design type** takes flat on-time pulses for the forward transformer, the two ramps of a discontinuous flyback for the flyback, and DC with a triangular ripple for the inductor. The DC part of each current meets the DC resistance. The harmonics, 57 of them up to 20 MHz here, meet the one-dimensional layer model each at its own frequency and with its own phase, so the flyback’s primary and secondary, which never conduct together, do not cancel each other. The 57 harmonics hold 99.2 %, 98.8 % and all but a millionth of the AC current squared. From 7.10.1 what they do not hold is billed at the resistance of the top harmonics, which adds 0.14, 3.22 and 0.0001 mW; 7.10.0 left it out. Parallel sheets are taken to share current equally. Choosing **sine** treats the whole RMS as one sine at 350 kHz, as earlier versions did: 10.59, 49.44 and 45.48 mW. The inductor’s figure was 58.53 mW in 7.9.0, where its ampere-turns were returned below the stack and not at the gap.

The flyback and the inductor are gapped, and their copper-loss tile carries a **LOWER BOUND** badge. The field a gap throws sideways through the copper is outside the layer model and can multiply the AC part several times. Enter a **3D AC factor** from a field solve to include it; the factor multiplies the AC part only. Real converter currents also differ from these shapes in their edges and ringing. Core loss uses an ordinary Steinmetz estimate with AC amplitude ΔB/2.

## References

- Ferroxcube’s ER23/3.6/13 core datasheet gives the effective dimensions and ungapped inductance factors. [Product specifications, ER23/3.6/13](https://ferrite.ru/upload/iblock/c58/ujkumd5w10j5j7ywvrviuhd27h1mkozk/ER23_3.6_13.pdf)
- Texas Instruments describes the two-switch forward reset path in section 13. [Power Topologies Handbook](https://www.ti.com/lit/eb/slyu036a/slyu036a.pdf)
- Texas Instruments describes flyback energy storage and transfer, and discontinuous operation. [Flyback Converters](https://www.ti.com/document-viewer/lit/html/SLVAFK6) · [Designing a DCM flyback converter](https://www.ti.com/document-viewer/lit/html/SSZTCW6)
- Texas Instruments relates continuous-conduction buck ripple, valley and peak to DC load current. [AN-1197, Selecting Inductors for Buck Converters](https://www.ti.com/lit/an/snva038b/snva038b.pdf)
