# Winding-field benchmark

## PM_FWX_01 at 500 kHz and 100 °C in 7.21.0

**The closed rings, reconstructed PCB resistance and boundary-lead R and L pass the 5% entrywise test on both meshes.** Jumper R22 misses on the fine mesh. Some winding losses and short-circuit quantities miss by considerably more. These are comparisons to the saved [Maxwell cases](maxwell_tests/eddy_comparison/README.md) on one design at one operating point. No new Maxwell solve was run.

Run `python benchmark_boundary.py` and `python benchmark_boundary.py --mesh fine`. Add `--solver horseshoe` for the earlier PCB model. The script reports all entries, short-circuit results and regional losses in winding order P1, S1. It reverses Maxwell's S1 reference to match Studio. Both mutual entries change sign together. The app uses RMS currents. For these comparisons the input amplitudes are peak amperes, so the script includes the factor ½ in the loss.

### Matrix entries

The tables give the independent entries of symmetric matrices. R is in mΩ and L in µH. Errors are relative to Maxwell. The earlier version column uses the 7.20.0 standard-mesh board with the same boundary extension where applicable.

| Copper and terminals | Entry | Maxwell | 7.20 | 7.21 standard | Error | 7.21 fine | Error |
|---|---|---:|---:|---:|---:|---:|---:|
| Closed rings | R11 | 45.4969 | 50.2581 | 45.2968 | −0.44% | 45.3524 | −0.32% |
| | R12 | 11.3676 | 13.3255 | 11.2716 | −0.84% | 11.2863 | −0.72% |
| | R22 | 5.9121 | 6.7097 | 5.8604 | −0.88% | 5.8635 | −0.82% |
| | L11 | 194.0518 | 222.4028 | 192.8803 | −0.60% | 193.0747 | −0.50% |
| | L12 | 77.6192 | 88.9596 | 77.1506 | −0.60% | 77.2283 | −0.50% |
| | L22 | 31.0477 | 35.5839 | 30.8602 | −0.60% | 30.8914 | −0.50% |
| Top-fed PCB | R11 | 49.4055 | 53.9765 | 50.6523 | +2.52% | 50.2654 | +1.74% |
| | R12 | 10.7109 | 11.9271 | 11.1298 | +3.91% | 11.0278 | +2.96% |
| | R22 | 7.3175 | 8.0276 | 7.0965 | −3.02% | 7.0321 | −3.90% |
| Boundary leads included | R11 | 52.0182 | 54.6884 | 51.3642 | −1.26% | 50.9773 | −2.00% |
| | R12 | 11.1238 | 11.9271 | 11.1298 | +0.05% | 11.0278 | −0.86% |
| | R22 | 8.0701 | 8.7396 | 7.8085 | −3.24% | 7.7440 | −4.04% |
| | L11 | 194.6113 | 222.4229 | 192.8956 | −0.88% | 193.0913 | −0.78% |
| | L12 | 77.8364 | 88.9600 | 77.1479 | −0.88% | 77.2262 | −0.78% |
| | L22 | 31.1433 | 35.5924 | 30.8682 | −0.88% | 30.8995 | −0.78% |
| Jumper and pins included | R11 | 51.6174 | 54.6939 | 51.6105 | −0.01% | 51.2236 | −0.76% |
| | R12 | 10.7183 | 11.9271 | 11.1298 | +3.84% | 11.0278 | +2.89% |
| | R22 | 7.8495 | 8.3574 | 7.5042 | −4.40% | 7.4398 | **−5.22%** |

**PCB-only L has no matching saved Maxwell reference.** The standard-mesh top-fed PCB gives L11, L12 and L22 of 192.886440, 77.148114 and 30.861714 µH. Maxwell's jumper values are 194.406929, 77.758030 and 31.106036 µH including the closure. Studio adds jumper copper resistance only. The script prints those L differences as diagnostics and excludes them from the pass count.

The three PCB resistance entries come from the three separately adapted **Inside PCB** heat reports. The lead heat is removed, while the leads still influence the Maxwell fields. Repeating that reconstruction with the lead heat included differs from Maxwell's direct boundary R matrix by up to 1.99%. This is a consistency check on the references, with no adjustment to either prediction or threshold.

### Where the loss goes

| Peak drive in A | PCB copper | Maxwell mW | 7.21 standard mW | Error | 7.21 fine mW | Error |
|---|---|---:|---:|---:|---:|---:|
| (1, 0) | P1 | 12.456986 | 13.441406 | +7.90% | 13.253386 | +6.39% |
| | S1 | 12.245772 | 11.884732 | −2.95% | 11.879299 | −2.99% |
| (0, 1) | P1 | 0.978015 | 0.519104 | **−46.92%** | 0.501183 | **−48.76%** |
| | S1 | 2.680749 | 3.029167 | +13.00% | 3.014847 | +12.46% |
| (1, −2.5) | P1 | 10.110545 | 9.639336 | −4.66% | 9.594867 | −5.10% |
| | S1 | 10.682309 | 10.039112 | −6.02% | 9.943631 | −6.91% |
| | Total | 20.792854 | 19.678448 | **−5.36%** | 19.538498 | **−6.03%** |

For these balanced peak currents, PCB power in mW is **0.5 R11 − 2.5 R12 + 3.125 R22** with resistance in mΩ. The three standard-mesh errors contribute +0.623, −1.047 and −0.691 mW. Their sum is −1.114 mW. The mutual term has the largest effect. With only S1 driven, P1 heat is down from 0.661 mW in 7.20.0 to 0.519 mW. The open-primary estimate has regressed despite a better R22. Total R constrains the sum over all copper and cannot establish how much each winding dissipates.

### Leakage and fixture checks

The shorted-secondary case uses the complex input impedance Z11 − Z12 Z21 / Z22. The balanced case applies a fixed opposing 5:2 current ratio. Both emphasize small differences between large terms.

| Quantity | Maxwell | Standard | Error | Fine | Error |
|---|---:|---:|---:|---:|---:|
| Ring Lsc, nH | 4.0625 | 4.0421 | −0.50% | 4.0207 | −1.03% |
| Boundary Lsc, nH | 74.7125 | 82.1081 | +9.90% | 81.9199 | +9.65% |
| Boundary Rsc, mΩ | 46.8249 | 44.5064 | −4.95% | 44.2266 | −5.55% |
| Boundary balanced, mW | 23.4188 | 22.2593 | −4.95% | 22.1194 | −5.55% |
| Jumper balanced, mW | 23.5427 | 21.4317 | −8.97% | 21.2917 | −9.56% |

The boundary benchmark adds isolated round-lead impedance, axial mutual inductance and images in the top and bottom planes with fixed board currents. Side boundaries, ferrite coupling to the leads and redistribution caused by those leads are omitted. The jumper calculation includes pin skin effect and current crowding across a curved rectangular arc. It omits the bend, pin spreading, proximity to the board and the closure's magnetic contribution to terminal L. These omissions are plausible sources of residual error. The saved data do not isolate them. A matched pad-port impedance and regional heat export from the same discretization would separate fixture error from board error.

### What is solved

- **1D foil network** uses the cylindrical factor 2π / ln(ro/ri) in the foil diffusion and spacer equations, together with geometric via resistance. The layer tests check the phasor formulation of [Wei et al.](https://doi.org/10.19595/j.cnki.1000-6753.tces.250998) and the analytical network of [Pniak et al.](https://doi.org/10.1109/TPEL.2022.3203515). The PCB comparison above uses the more detailed Coupled foil model.
- **Closed annuli** use the annular eddy-current solution with ideal links. **Coupled foil** expands each transport, contact transfer and local circulating current through the copper depth. All modes share one impedance solve with the physical barrels. The radial–axial field handles the angular mean. A spatial Fourier integral handles the remaining planar components. The yoke image approximation applies only to closed local loops. An interrupted path needs the field of its complete return.
- **Magnetic return** uses a 3D unit ampere-turn potential in the high-permeability ferrite and surrounding air for matching ungapped halves. The same boundary distribution drives and measures the window field. Slit and leg orientation enter the angular contribution. Gapped, bonded or asymmetric cores fall back to an axisymmetric magnetic return. This hybrid analytical and numerical model assumes linear permeability.
- **Resolution** changes from three to four depth modes, 40 to 64 radial foil divisions and 64 to 96 cells along the longer core half-axis. The contacted mesh refines the base pitch by 1.4 and 1.8 respectively. A preliminary coarser board grid with fewer edge and angular modes gave about +7.9% in R12. The two reported meshes move PCB R22 by about 0.9% and open-primary heat by 3.5%. This does not establish convergence of local loss.
- **Calibration** uses no Maxwell-derived multiplier, via entry factor, adjusted permeability or fitted loss split in the new coupled or ring solvers. The measurements live in benchmark and test code. Earlier models remain separately selectable. The legacy ideal-feed 2D calculation still uses its original via entry factor.

## PM_FWX_01 PCB copper in 7.20.0

Run `python benchmark_boundary.py --solver horseshoe` and `python benchmark_boundary.py --solver horseshoe --mesh fine`. Both use **Horseshoe sheet** with top-fed PCB terminals at 500 kHz and 100 °C. The default **2D field** and the operating-point harmonic model remain separate. The script compares against the **Inside PCB** rows from the [three boundary-lead tests](maxwell_tests/eddy_comparison/README.md). The lead losses are excluded. The external leads can still influence current distribution in Maxwell. Studio does not model their field.

### Resistance matrix

Each drive uses peak amperes in Studio's IN reference. With P and S in amperes and R in mΩ, the cycle-average loss in mW is (R11 P² + 2 R12 P S + R22 S²)/2. The two single drives determine the diagonals. The (1, −2.5) drive determines R12. Reversing the S port negates R12. These are reconstructed PCB losses from three separately solved excitations, so small differences between their adaptive meshes can affect the result. The three drives cannot recover the imaginary cross terms of individual winding heat matrices.

| mΩ | Maxwell PCB | 7.19.0 | Foil changes only | 7.20.0 | Error | Fine mesh |
|---|---:|---:|---:|---:|---:|---:|
| R11 | 49.4055 | 55.7138 | 55.3707 | 53.9765 | +9.25% | 54.0111 |
| R12 = R21 | 10.7109 | 12.2557 | 12.2112 | 11.9271 | +11.35% | 11.9725 |
| R22 | 7.3175 | 8.1152 | 8.0517 | 8.0276 | +9.70% | 8.0462 |

### Winding heat

| Peak drive (P, S) | Copper | Maxwell mW | 7.19.0 mW | 7.20.0 mW | Error | Fine mW |
|---|---|---:|---:|---:|---:|---:|
| (1, 0) | P1 | 12.456986 | 14.0718 | 13.7535 | +10.41% | 13.6797 |
| | S1 | 12.245772 | 13.7851 | 13.2347 | +8.08% | 13.3258 |
| | Total | 24.702758 | 27.8569 | 26.9882 | +9.25% | 27.0055 |
| (0, 1) | P1 | 0.978015 | 0.6562 | 0.6610 | −32.41% | 0.6576 |
| | S1 | 2.680749 | 3.4014 | 3.3528 | +25.07% | 3.3655 |
| | Total | 3.658764 | 4.0576 | 4.0138 | +9.70% | 4.0231 |
| (1, −2.5) | P1 | 10.110545 | 11.0734 | 10.6107 | +4.95% | 10.4699 |
| | S1 | 10.682309 | 11.5042 | 11.6461 | +9.02% | 11.7489 |
| | Total | 20.792854 | 22.5776 | 22.2568 | +7.04% | 22.2188 |

Totals sum the displayed Maxwell winding values. The secondary-only report prints 3.658763 mW before individual rounding. The secondary-only heat split remains the largest uncertainty. Balanced S1 heat also moved farther from the reference by 0.142 mW while the total improved. Use the per-winding discrepancies when assessing thermal margin.

### What changed

The sheet basis adds angular harmonics and uses cubic interpolation on a periodic Fourier grid. The parallel-foil loop solve uses orthonormal coordinates within the turn-current constraints. Each pad now has independent barrel transfer currents. Kirchhoff's law closes each floating link at every barrel. The solver includes axial segment resistance and free-space self and mutual partial inductance before reducing to winding ports. Individual segment heat is integrated separately from the sheet heat. Ideal terminals still short the local contacts. Top-fed terminals join at the board surface.

The axial model uses the barrel radius to regularize collinear filament interactions. It omits current variation around and through the plated wall. The sheet and axisymmetric calculations still omit local interference between their eddy currents and the angular ferrite response. No Maxwell values enter the solver. The comparison measures agreement on this geometry and frequency only.

## Finite horseshoe sheets in 7.16.0

Run `python benchmark_winding_field.py --solver horseshoe` from the repository directory. The following results use the same bundled designs, copper at 100 °C, and 500 kHz. The transformer comparison with the shorted secondary includes the top-fed board and the calculated series resistance of Maxwell's closure. Its reference comes from the secondary-drive Maxwell matrix below. The other rows use device ports.

| Quantity | Axisymmetric | Horseshoe, standard | Maxwell |
|---|---:|---:|---:|
| 5:2 transformer, shorted secondary with fixture, input resistance (mΩ) | 34.29 | 47.93 | 47.32 |
| 5:2 transformer, two driven ports at +1 and −2.5 A peak, copper heat (mW) | 15.29 | 22.01 | 23.62 |
| 3T × 2P inductor, 0.30 mm gap, R11 (mΩ) | 54.45 | 56.94 | 59.06 |
| 6T × 1P inductor, 0.30 mm gap, R11 (mΩ) | 217.42 | 222.93 | 228.86 |
| 6T × 1P inductor, ungapped, R11 (mΩ) | 51.94 | 57.45 | 50.58 |

The horseshoe estimate reduces the balanced-transformer copper error and increases the error on the ungapped series inductor. A total can also conceal offsetting winding errors. With the secondary carrying 1 A peak and the primary open, the total is 3.99 mW against Maxwell's 4.10 mW, while the open primary dissipates 0.66 mW against 1.09 mW. Use the per-winding results for thermal comparisons. The short-circuit inductance excludes the closure's magnetic field.

The model integrates resistive heating on the board artwork with current entering at individual barrel rims. It solves a transport current and a set of zero-net-current modes in every sheet, including currents between contacts of the same pad. A free-space magnetic interaction couples these currents across the stack. The azimuthally invariant circulating component of that interaction is removed before combining it with the radial–axial solver, which already includes the core and gap. Its minimum annular DC heat is replaced by the contacted sheet's transport heat. The vertical network models the axial resistance of each cluster. Three-dimensional current redistribution inside each barrel and the external jumper field remain outside the model.

Repeat with `--mesh fine` to refine the grid and enrich the sheet-current basis. Use `--direct-short-csv path/to/short_circuit.csv` to compare a local Maxwell direct short against the same fixture. The output includes three nonoverlapping foil regions and two overlapping probe windows at the applied terminal currents. Foil-height integrals from a solid model can include axial barrel heat in the same thin slices. The Studio region table contains the foil contribution alone.

## Axisymmetric and layer benchmarks

Studio 7.15.0 retains the 7.14.0 intrinsic winding benchmark for two independent ER23/3.6/13 windings and adds a comparison at the Maxwell top closure. These ER23 comparisons use 100 °C copper, centered stackups and zero adhesive. The resistance matrices represent winding copper. Maxwell's modeled closure conductor and terminal pins remain in its reported solid loss. Studio's intrinsic winding model includes the horseshoe DC resistance and series link-barrel losses. The axisymmetric field model averages out angular variation around slits, terminals, via clusters and outer legs.

Run the comparisons from the release directory with `python benchmark_winding_field.py`. The tables below use the standard mesh and give the signed error relative to Maxwell. Repeat with `python benchmark_winding_field.py --mesh fine` to check mesh sensitivity. The Maxwell reference numbers are transcriptions of simulation results, and are independent of all solver inputs. The benchmark uses the same matrix and loss functions as the AC resistance window. Run `python benchmark_winding_field.py --solver layers` to compare the analytical foil-network solver with the same 3D references. The gapped cases expose the limitations of its wide-foil approximation.

The inductor uses `examples/03_inductor_gapped.json` with the baseline three series turns and two parallel foils per turn, then with all six foils in series. The gapped runs used 1 A peak. The ungapped run used 0.1 A peak. This normalized resistance comparison uses a linear core. For example, the 500 kHz ungapped Maxwell loss is 252.901 µW. At 0.1 A peak this gives 50.5802 mΩ. Maxwell separately reported core losses of 77.4077, 126.333 and 188.508 mW over the sweep. Keep these separate from winding loss.

The transformer uses `PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json`, with P1 five series foils and S1 two turns of three parallel foils. The positive reference direction in Studio is current entering IN. Maxwell and Studio use opposite secondary terminal references in these designs. Reversing S1 changes the sign of the mutual resistance, mutual inductance and secondary current together. In Studio order and polarity the balanced drive is (1, −2.5) A peak and the primary-only drive is (1, 0) A peak. For secondary-only heat, reversing a single nonzero current leaves the heat unchanged. Copper heat is integrated over both windings for each drive.

## Six-layer inductor

| Case | kHz | Quantity | Studio 2D | Maxwell | Error |
|---|---:|---|---:|---:|---:|
| 3T × 2P, 0.30 mm gap | 400 | R11 (mΩ) | 48.9276 | 53.6705 | -8.8% |
| 3T × 2P, 0.30 mm gap | 500 | R11 (mΩ) | 54.4488 | 59.0594 | -7.8% |
| 3T × 2P, 0.30 mm gap | 600 | R11 (mΩ) | 59.3746 | 63.7419 | -6.9% |
| 6T × 1P, 0.30 mm gap | 400 | R11 (mΩ) | 195.2978 | 207.7092 | -6.0% |
| 6T × 1P, 0.30 mm gap | 500 | R11 (mΩ) | 217.4155 | 228.8582 | -5.0% |
| 6T × 1P, 0.30 mm gap | 600 | R11 (mΩ) | 237.1686 | 247.2626 | -4.1% |
| 6T × 1P, no gap | 400 | R11 (mΩ) | 48.2398 | 47.6190 | +1.3% |
| 6T × 1P, no gap | 400 | L11 (µH) | 171.1466 | 149.2957 | +14.6% |
| 6T × 1P, no gap | 400 | Solid loss (µW) | 241.1990 | 238.0949 | +1.3% |
| 6T × 1P, no gap | 500 | R11 (mΩ) | 51.9392 | 50.5802 | +2.7% |
| 6T × 1P, no gap | 500 | L11 (µH) | 171.1453 | 149.2945 | +14.6% |
| 6T × 1P, no gap | 500 | Solid loss (µW) | 259.6962 | 252.9012 | +2.7% |
| 6T × 1P, no gap | 600 | R11 (mΩ) | 55.3323 | 53.1151 | +4.2% |
| 6T × 1P, no gap | 600 | L11 (µH) | 171.1444 | 149.2936 | +14.6% |
| 6T × 1P, no gap | 600 | Solid loss (µW) | 276.6616 | 265.5753 | +4.2% |

## PM_FWX_01 transformer

| Case | kHz | Quantity | Studio 2D | Maxwell | Error |
|---|---:|---|---:|---:|---:|
| Both ports driven | 400 | P1 loss (mW) | 8.1284 | 10.6834 | -23.9% |
| Both ports driven | 400 | S1 loss (mW) | 7.1207 | 12.2830 | -42.0% |
| Both ports driven | 400 | Total solid loss (mW) | 15.2492 | 22.9664 | -33.6% |
| Both ports driven | 500 | P1 loss (mW) | 8.1327 | 10.8945 | -25.4% |
| Both ports driven | 500 | S1 loss (mW) | 7.1576 | 12.7263 | -43.8% |
| Both ports driven | 500 | Total solid loss (mW) | 15.2904 | 23.6209 | -35.3% |
| Both ports driven | 500 | R11 (mΩ) | 55.3781 | 52.9640 | +4.6% |
| Both ports driven | 500 | R12 (mΩ) | 14.1189 | 11.2120 | +25.9% |
| Both ports driven | 500 | R22 (mΩ) | 7.3275 | 8.0542 | -9.0% |
| Primary only | 500 | R11 (mΩ) | 55.3781 | 52.7536 | +5.0% |
| Primary only | 500 | R12 (mΩ) | 14.1189 | 11.1768 | +26.3% |
| Primary only | 500 | R22 (mΩ) | 7.3275 | 7.9720 | -8.1% |
| Both ports driven | 500 | L11 (µH) | 222.4035 | 194.1600 | +14.5% |
| Both ports driven | 500 | L12 (µH) | 88.9598 | 77.6570 | +14.6% |
| Both ports driven | 500 | L22 (µH) | 35.5840 | 31.0660 | +14.5% |
| Primary only | 500 | P1 loss (mW) | 11.9588 | 13.0693 | -8.5% |
| Primary only | 500 | S1 loss (mW) | 15.7302 | 13.3075 | +18.2% |
| Primary only | 500 | Total solid loss (mW) | 27.6891 | 26.3768 | +5.0% |
| Both ports driven | 600 | P1 loss (mW) | 8.1378 | 11.0804 | -26.6% |
| Both ports driven | 600 | S1 loss (mW) | 7.1863 | 13.0941 | -45.1% |
| Both ports driven | 600 | Total solid loss (mW) | 15.3241 | 24.1744 | -36.6% |

### Secondary-only sweep

Maxwell imposed 0 A on the primary and 1 A peak on the secondary. Its solid loss equals half its reported R22 numerically when using mW and mΩ. The CoreLoss channel contains separately postprocessed core heat and is excluded. The tables use Studio’s positive secondary reference, including the sign reversal of the Maxwell mutual term.

| Frequency | Studio R11 / R12 / R22 (mΩ) | Maxwell R11 / R12 / R22 (mΩ) |
|---|---|---|
| 400 kHz | 51.5344 / 12.7043 / 6.7977 | 50.532982 / 10.457495 / 7.639334 |
| 500 kHz | 55.3781 / 14.1189 / 7.3275 | 53.844392 / 11.549736 / 8.196151 |
| 600 kHz | 58.5748 / 15.3058 / 7.7764 | 56.589038 / 12.459768 / 8.665560 |

| Frequency | P1 heat, Studio / Maxwell (mW) | S1 heat, Studio / Maxwell (mW) | Total copper, Studio / Maxwell (mW) |
|---|---|---|---|
| 400 kHz | 0.5373 / 0.9907 | 2.8616 / 2.8290 | 3.3988 / 3.8197 |
| 500 kHz | 0.5785 / 1.0896 | 3.0852 / 3.0085 | 3.6638 / 4.0981 |
| 600 kHz | 0.6123 / 1.1715 | 3.2759 / 3.1613 | 3.8882 / 4.3328 |

The 2D model underpredicts heating in the open primary by 46–48% and predicts heating in the driven secondary within 4%. Applying the balanced drive to the three secondary-only Maxwell resistance matrices gives 22.9957, 23.6608 and 24.2250 mW, respectively. Each is within 0.21% of its independently solved balanced case.

For the balanced 500 kHz drive, the 2D stackup view partitions its 15.2904 mW into 15.0660 mW across the eleven foils and 0.2243 mW in the series-link barrels. The ten inter-foil dielectric spaces store 0.8216 nJ in total on the standard mesh and 0.8215 nJ on the fine mesh. These figures cover the radial overlap of the winding, and the selected peak currents were divided by √2 for the RMS inputs. No regional Maxwell energy measurement is available for comparison.

### Shorted secondary at 500 kHz

For a short at S1, its voltage is zero and its terminal current is solved. In this two-winding case, form `Z = R + jωL` and compute `I_S/I_P = −Z_SP/Z_SS` and `Z_in = Z_PP + Z_PS(I_S/I_P)`. Studio uses RMS phasors. With 1 A **peak** primary drive the winding copper loss is half the short-circuit resistance in these models.

| Primary-referred quantity | Studio 2D | Maxwell matrix reduction |
|---|---:|---:|
| Short-circuit resistance | 30.5807 mΩ | 47.3176 mΩ |
| Copper loss at 1 A peak | 15.2903 mW | 23.6588 mW |
| Short-circuit inductance, Im(Z_in)/ω | 4.0646 nH | 29.3559 nH |
| Magnitude of secondary / primary current | 2.499998 | 2.499773 |

The following rows use the same Maxwell matrix with the added PCB access paths and above-board fixture estimate. The 2D model uses the short-circuit currents solved at each successive reference plane.

| 500 kHz comparison | Studio 2D | Maxwell matrix reduction |
|---|---:|---:|
| Top-fed PCB short-circuit resistance | 31.5135 mΩ | 47.3176 mΩ |
| Top-fed PCB plus closure arc and pin series resistance | 34.2919 mΩ | 47.3176 mΩ |
| Apparent inductance with that fixture resistance, PCB fields only | 4.0722 nH | 29.3559 nH |

The reference uses the secondary-only run’s R matrix above and its full-precision L11, L12 and L22 of 193.822436, 77.524272 and 31.012525 µH in Studio polarity. The open-primary case with 1 A peak driven in the secondary is the unshorted source of the matrix. For the shorted terminal condition, the input resistance from the matrix agrees with the independent balanced loss of 23.6209 mW to 0.2% after current normalization. Its apparent inductance results from cancellation of terms near 194 µH. A direct short provides a separate field-energy and mesh convergence check. Only the 500 kHz reduction is included because the available 400 and 600 kHz secondary-only reports contain R and loss, with no matching L matrices.

The fast 1D foil network gives 30.6284 mΩ and 4.2786 nH for this short. At the balanced drive it gives 15.31 mW, close to the 2D result of 15.29 mW. Differences between those solvers become large for other drives. With only the secondary excited, the 1D network predicts 0.0064 mW of open-primary heat, the 2D field solver predicts 0.5785 mW, and Maxwell reports 1.0896 mW. The paper’s wide-foil approximation was validated on a shorted transformer.

### Compare a local direct-short result

Run the [direct Maxwell test](maxwell_tests/) to impose zero voltage on the secondary at its exported terminals. From the Studio directory, give the benchmark the resulting file path. The report prints locally.

```console
python benchmark_winding_field.py --direct-short-csv "path/to/short_circuit.csv"
```

The command uses the bundled PM_FWX_01 geometry at 100 °C and the frequency and primary peak amplitude in the CSV. Add `--mesh fine` to refine the Studio 2D mesh or `--solver layers` to use the foil network. Maxwell’s primary-referred copper resistance comes from the summed P1 and S1 average heat, `2(P1 + S1)/Ipk²`. For the linear eddy-current model the inductance from cycle-average magnetic energy is `4Wmag/Ipk²`. The report keeps any available terminal-voltage inductance as a separate reading.

The short-circuit table compares three electrical models at their respective terminals.

| Model | Copper included |
|---|---|
| Intrinsic winding | Foils and internal series links |
| Top-fed PCB | Foils, internal series links, and the paths between the top terminal and the participating winding layers |
| Top-fed PCB with fixture series resistance | Top-fed PCB and the estimated series resistance of the two external pins and closure arc of each winding |

Each model solves the secondary short at its own reference plane. The last model includes the change in current sharing from the added series resistance. Its apparent inductance includes the winding magnetic response. A remaining inductance difference can include magnetic energy around the fixture and error in the PCB field model.

The heat table answers a different question. When the CSV supplies both complex winding currents, Studio uses those currents directly to compare where copper heat occurs. It flips the secondary reference to agree with the PCB model and divides each peak phasor by √2. If the secondary phasor is missing, the report uses the shorted-port current predicted with fixture resistance and labels that assumption. The final column gives the signed difference between Maxwell's complete winding heat and the PCB-plus-fixture estimate. The modeled PCB breakdown lists foils, series links, and top terminal feeds in physical winding order. Aggregate winding heat alone cannot locate the residual within those regions.

### Published analytical comparison

The fast foil network implements the wide-foil formulation of Pniak et al. Its separate, reproducible benchmark uses the paper’s ten-layer 5:1 example at 300 kHz and its shorted single-turn secondary made from five parallel foils. The calculation uses 58 MS/m copper conductivity and an assumed 100 mm mean core path. The geometry, 180 µm air gap and permeability come from Table I. The resistance ratio uses the DC copper loss under balanced ampere-turns as its reference. The leakage column uses winding-window energy under the shorted drive, excluding common core energy.

| Layer order (A primary, B secondary) | RAC / RDC, Studio | RAC / RDC, Table II | Leakage, Studio (nH) | Leakage, Table II (nH) |
|---|---:|---:|---:|---:|
| ABABABABAB | 1.163 | 1.16 | 12.07 | 12.1 |
| ABBAABBAAB | 1.444 | 1.44 | 24.54 | 24.6 |
| AABBBAAABB | 2.546 | 2.53 | 43.44 | 43.5 |
| AAAAABBBBB | 11.106 | 11.0 | 271.91 | 271 |

Run `python -m unittest test_layer_energy` from the release directory to check these stackups. The paper reports hardware measurements for the grouped transformer and 2D finite-element comparisons for the interleaved layouts. The analytical comparison tests the foil equations and constraints on that rectangular geometry. The ER23 copper and leakage results above are separate 3D comparisons. See Pniak et al., *IEEE Transactions on Power Electronics*, January 2023, Eqs. 21, 36, 48 and 55 and Tables I–II. [DOI](https://doi.org/10.1109/TPEL.2022.3203515)

## Interpretation

- **Effect of the gap.** At 500 kHz, closing the 0.30 mm gap in the six-series-turn winding reduces predicted resistance by 165.48 mΩ. Maxwell gives a reduction of 178.28 mΩ. The gapped and ungapped residuals have opposite signs. All nine inductor predictions are within 9% of the corresponding Maxwell resistances in this comparison.
- **ER return path.** The field mesh uses the angular fraction of the actual nominal plate and paired leg outlines at each radius. The original circular-yoke, annular-leg prototype predicted 209.18 µH for the ungapped six-turn inductor. Using the actual angular cross-sections in the release brings that result to 171.15 µH, 14.6% above the 149.29 µH Maxwell result. The field model averages the azimuthal magnetic-potential variation and still permits flux to enter the distributed return at every angle. The reported field inductance is a diagnostic. The separate Studio inductance analysis retains its catalog and ideal-mating estimates.
- **Parallel secondary.** Driving the primary with an open secondary dissipates 15.73 mW in Studio's secondary copper, against 13.31 mW in Maxwell. This includes eddy currents within each foil and circulating currents among the three parallel foils of each turn. Intrinsic balanced copper loss is 35.3% low at 500 kHz. Most of the discrepancy in the quadratic loss expression follows from R12. The model's larger positive mutual term removes an extra 7.27 mW for these opposing currents. Under the direct-short terminal condition the top-fed board plus closure resistance model gives a primary-referred result 27.5% below the Maxwell matrix reduction. Resistive access and closure contributions explain part of the difference. Remaining loss and leakage require spatial information from the 3D fields.
- **Resolution.** At 500 kHz the fine mesh changes the three inductor resistances by less than 0.08%, transformer R11/R12/R22 by less than 0.13%, and the six-turn ungapped field inductance from 171.15 to 171.09 µH. Model differences above these amounts persist across the two meshes. Two resolutions do not establish an absolute convergence error.
