# PM_FWX_01 · Studio 7.25.0 vs Maxwell 2026 R1.4

At **500 kHz and 100 °C**, Standard and Fine each meet the 5% target on **25 of 27 comparisons**. Both misses are P1 heat under secondary-only excitation, once with the boundary leads and once inside the board. For this drive the Fine total including leads agrees within 0.05% because the two winding errors largely cancel.

## Reproduce the comparison

1. Open [PM_FWX_01_settings.json](PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json) in Studio. Under **Design review → AC resistance** choose **Coupled foil + plated vias** with **Standard** or **Fine**, set the frequency and temperature above, and choose **Recompute**.
2. Under **Maxwell comparison**, select **Boundary terminals** and **Maxwell data → 2026 R1.4**. Check **Primary only**, **Secondary only** and **Balanced**. Repeat on **Top-fed PCB** for copper inside the board. The original Maxwell reference is available separately.
3. For the same calculation from the command line run the commands below. The scripts use the [saved observations](planar_magnetics_references.py) and require no AEDT session.

```sh
python benchmark_boundary_2026.py
python benchmark_boundary_2026.py --mesh fine
python benchmark_open_primary.py standard
python benchmark_open_primary.py fine
```

The Maxwell data are from the supplied three Eddy Current runs. This comparison excludes core loss and dielectric displacement current. The [plated model](PLATED_VIAS.md) uses geometry, material properties and frequency. No measured loss, fitted multiplier or Maxwell matrix entry enters the field solve.

## How to read the tables

- All tables below use the Maxwell terminal convention. Peak current vectors (P1, S1) are (1, 0), (0, 1) and (1, 2.5) A. Studio reverses S1 polarity, so its mutual entries are positive and its balanced drive is (1, −2.5) A peak. Either polarity gives identical heat for single-port excitation.
- One reciprocal matrix pair describes this linear model at the specified frequency and temperature. The direct Maxwell boundary matrices come from the balanced setup. The single-drive exports provide per-winding copper heat only. Entries 21 and 12 are equal. The projections below test the three current ratios using the shared matrices.
- With peak current vector v, total copper heat is ½ vᵀR v. Winding heat comes from separate copper-region integrals. The PCB rows retain the magnetic influence of the leads and exclude their heat. PCB R is reconstructed from three PCB heat totals, so those comparisons are correlated. There is no PCB-only Maxwell L export.
- Errors are 100 × (Studio / Maxwell − 1). Bold errors exceed 5% in magnitude. Totals use the exported precision and can differ from rounded winding sums by 0.000001 mW. The 27 rows include totals and derived quantities and represent one design at one operating point.

## Boundary terminals including leads

| Quantity | Maxwell | Standard | Error | Fine | Error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rac11 (mΩ) | 52.696013 | 52.371303 | -0.616% | 52.511455 | -0.350% |
| Rac12 (mΩ) | -11.361878 | -11.023951 | -2.974% | -11.108991 | -2.226% |
| Rac22 (mΩ) | 8.212610 | 8.106685 | -1.290% | 8.140997 | -0.872% |
| L11 (µH) | 194.497126 | 192.884435 | -0.829% | 193.080209 | -0.729% |
| L12 (µH) | -77.790709 | -77.145051 | -0.830% | -77.223352 | -0.729% |
| L22 (µH) | 31.124999 | 30.866574 | -0.830% | 30.897876 | -0.730% |
| P1 only · P1 (mW) | 13.004346 | 13.119634 | +0.887% | 13.045946 | +0.320% |
| P1 only · S1 (mW) | 13.203809 | 13.066017 | -1.044% | 13.209782 | +0.045% |
| P1 only · total (mW) | 26.208155 | 26.185652 | -0.086% | 26.255727 | +0.182% |
| S1 only · P1 (mW) | 1.043153 | 0.936647 | **-10.210%** | 0.942086 | **-9.689%** |
| S1 only · S1 (mW) | 3.025664 | 3.116695 | +3.009% | 3.128412 | +3.396% |
| S1 only · total (mW) | 4.068816 | 4.053343 | -0.380% | 4.070499 | +0.041% |
| Balanced · P1 (mW) | 10.496037 | 10.612283 | +1.108% | 10.591934 | +0.914% |
| Balanced · S1 (mW) | 13.111681 | 13.346882 | +1.794% | 13.331932 | +1.680% |
| Balanced · total (mW) | 23.607717 | 23.959165 | +1.489% | 23.923866 | +1.339% |

## PCB copper only

| Quantity | Maxwell | Standard | Error | Fine | Error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rac11 (mΩ) | 50.820374 | 50.222154 | -1.177% | 50.364321 | -0.897% |
| Rac12 (mΩ) | -11.032818 | -10.629618 | -3.655% | -10.715867 | -2.873% |
| Rac22 (mΩ) | 7.390556 | 7.219957 | -2.308% | 7.254288 | -1.844% |
| P1 only · P1 (mW) | 12.489257 | 12.435187 | -0.433% | 12.362312 | -1.016% |
| P1 only · S1 (mW) | 12.920930 | 12.675890 | -1.896% | 12.819848 | -0.782% |
| P1 only · total (mW) | 25.410187 | 25.111077 | -1.177% | 25.182161 | -0.897% |
| S1 only · P1 (mW) | 0.992118 | 0.865567 | **-12.756%** | 0.870914 | **-12.217%** |
| S1 only · S1 (mW) | 2.703160 | 2.744411 | +1.526% | 2.756229 | +1.963% |
| S1 only · total (mW) | 3.695278 | 3.609978 | -2.308% | 3.627144 | -1.844% |
| Balanced · P1 (mW) | 10.154126 | 10.211944 | +0.569% | 10.190947 | +0.363% |
| Balanced · S1 (mW) | 10.769503 | 10.887451 | +1.095% | 10.871196 | +0.944% |
| Balanced · total (mW) | 20.923629 | 21.099396 | +0.840% | 21.062143 | +0.662% |

For PCB totals in mW and the peak vectors above, R₁₁ = 2P₁, R₂₂ = 2P₂ and R₁₂ = (2P_bal − R₁₁ − 6.25R₂₂)/5 in mΩ. Applying the same reconstruction to the separate Maxwell boundary heat runs differs from the direct boundary matrix by up to 1.317%. The three Maxwell runs have separate adaptive meshes.

## Effective values for the three drives

The following projections vᵀMv use the boundary matrices above, with v normalized to the driven winding or to P1 for balanced drive. These are derived checks, excluded from the 27 comparisons. Balanced inductance is especially sensitive to cancellation between the mutual and self terms.

| Drive and quantity | Maxwell | Standard | Error | Fine | Error |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 only · Rac (mΩ) | 52.696012660 | 52.371303161 | -0.616% | 52.511454837 | -0.350% |
| P1 only · L (µH) | 194.497125800 | 192.884434517 | -0.829% | 193.080208950 | -0.729% |
| S1 only · Rac (mΩ) | 8.212609608 | 8.106685200 | -1.290% | 8.140997204 | -0.872% |
| S1 only · L (µH) | 31.124999500 | 30.866573686 | -0.830% | 30.897875917 | -0.730% |
| Balanced · Rac (mΩ) | 47.215434410 | 47.918330815 | +1.489% | 47.847731909 | +1.339% |
| Balanced · L (µH) | 0.074828375 | 0.075262671 | +0.580% | 0.075175475 | +0.464% |

## Why the open primary still matters

S1 alone carries 1 A peak. P1 has zero terminal current, yet local eddy currents heat its copper. The older Studio values come from the v7.24.0 Standard reference embedded in the [saved-field diagnostic](maxwell_tests/eddy_comparison/pm_fwx_01_boundary_p1_heat.py). Version 7.25.0 includes the coupled boundary field when evaluating PCB heat.

| P1 region, mW | Maxwell | 7.24 Standard | 7.25 Standard | 7.25 Fine |
| --- | ---: | ---: | ---: | ---: |
| Foil bodies | 0.552495 | 0.480570 | 0.464723 | 0.467512 |
| Tabs and pads | 0.377210 | 0.022656 | 0.325929 | 0.331552 |
| All via walls | 0.062413 | 0.038905 | 0.074915 | 0.071850 |
| **Total P1 inside PCB** | **0.992118** | **0.542130** | **0.865567** | **0.870914** |
| Interturn walls, subset | 0.038674 | 0.001516 | 0.036896 | 0.035550 |
| Terminal walls, subset | 0.023739 | 0.037389 | 0.038019 | 0.036301 |

The largest improvement comes from tabs and pads. The Fine calculation still underpredicts the foil bodies by 0.0850 mW and the tabs by 0.0457 mW. Excess wall heat offsets 0.0094 mW of those deficits. L02 and L10 account for about 0.0560 mW of the body shortfall. They are the first regions to check in a local mesh study.

The Standard-to-Fine change in open P1 board heat is about 0.6%. The remaining 12.2% error is much larger. Agreement of the two Studio meshes, Maxwell's global energy criterion and closure of the regional integrals each check a different property. The local Maxwell losses still need an independent mesh check before attributing the full discrepancy to either solver.
