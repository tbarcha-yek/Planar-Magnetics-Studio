# Winding-field benchmark

Studio 7.13.0 was compared with supplied Ansys Maxwell 3D Eddy Current reports for two independent ER23/3.6/13 windings. All calculations use 100 °C copper, centered stackups and zero adhesive. The resistance matrices represent winding copper. Maxwell's modeled closure conductor and terminal pins remain in its reported solid loss. Studio includes the horseshoe DC resistance and series link-barrel losses. The axisymmetric field model averages out angular variation around slits, terminals, via clusters and outer legs.

Run the comparisons from the release directory with `python benchmark_winding_field.py`. The tables below use the standard mesh and give the signed error relative to Maxwell. Repeat with `python benchmark_winding_field.py --mesh fine` to check mesh sensitivity. The Maxwell reference numbers are transcriptions of simulation results, and are independent of all solver inputs. The benchmark uses the same matrix and loss functions as the AC resistance window.

The inductor uses `examples/03_inductor_gapped.json` with the baseline three series turns and two parallel foils per turn, then with all six foils in series. The gapped runs used 1 A peak. The ungapped run used 0.1 A peak. This normalized resistance comparison uses a linear core. For example, the 500 kHz ungapped Maxwell loss is 252.901 µW. At 0.1 A peak this gives 50.5802 mΩ. Maxwell separately reported core losses of 77.4077, 126.333 and 188.508 mW over the sweep. Keep these separate from winding loss.

The transformer uses `PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json`, with P1 five series foils and S1 two turns of three parallel foils. The positive reference direction in Studio is current entering IN. The two raw Maxwell reports have R12 = −11.212 and −11.176828 mΩ. Reversing its secondary reference aligns the matrix and drive with Studio. The balanced drive is then (1, −2.5) A peak, and the primary-only drive is (1, 0) A peak. Copper heat is integrated over both windings for each drive.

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

## Interpretation

- **Effect of the gap.** At 500 kHz, closing the 0.30 mm gap in the six-series-turn winding reduces predicted resistance by 165.48 mΩ. Maxwell gives a reduction of 178.28 mΩ. The gapped and ungapped residuals have opposite signs. All nine inductor predictions are within 9% of the corresponding Maxwell resistances in this comparison.
- **ER return path.** The field mesh uses the angular fraction of the actual nominal plate and paired leg outlines at each radius. The original circular-yoke, annular-leg prototype predicted 209.18 µH for the ungapped six-turn inductor. Using the actual angular cross-sections in the release brings that result to 171.15 µH, 14.6% above the 149.29 µH Maxwell result. The field model averages the azimuthal magnetic-potential variation and still permits flux to enter the distributed return at every angle. The reported field inductance is a diagnostic. The separate Studio inductance analysis retains its catalog and ideal-mating estimates.
- **Parallel secondary.** Driving the primary with an open secondary still dissipates 15.73 mW in secondary copper, against 13.31 mW in Maxwell. This includes zero-net-current eddies within foils and circulating currents among the three parallel sheets of each turn. Balanced total copper loss is 35.3% low at 500 kHz. Most of the discrepancy in the quadratic loss expression follows from R12. The model's larger positive mutual term removes an extra 7.27 mW for these opposing currents. A simple series estimate of the closure conductors and terminal pins (0.84 mΩ primary and 0.44 mΩ secondary) would add about 1.80 mW at this drive. That accounts for only part of the 8.33 mW difference. The tables report winding-only predictions throughout.
- **Resolution.** At 500 kHz the fine mesh changes the three inductor resistances by less than 0.08%, transformer R11/R12/R22 by less than 0.13%, and the six-turn ungapped field inductance from 171.15 to 171.09 µH. Model differences above these amounts persist across the two meshes. Two resolutions do not establish an absolute convergence error.
