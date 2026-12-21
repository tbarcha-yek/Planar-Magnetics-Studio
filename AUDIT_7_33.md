# Studio 7.33.0 · Routed PCB release audit

**The software and internal consistency checks passed. Both boards still need mesh refinement.** At 500 kHz and 100 °C, Studio's board losses agree with the finest tested Elmer mesh within 5% for opposing drive. Only eight of the 16 individual foils meet that threshold. Neither the full AC resistance matrix nor the inductance matrix meets it. These results support investigation of the routed board. They do not establish Maxwell replacement accuracy.

[Study guide and reproduction commands](ELMER_PCB.md) · [X01 detailed results](docs/elmer_pcb/X01_OPP.csv) · [X02 detailed results](docs/elmer_pcb/X02_OPP.csv)

## Test conditions

- ER23/3.6/13 pair, no intentional gap or adhesive, constant relative permeability 3,000 and copper conductivity 44.1301 MS/m. [X01](examples/elmer/X01.json) is 1.449 mm thick. [X02](examples/elmer/X02.json) is 2.040 mm thick with three unused positions between windings.
- Eight 70 µm foils on each board. P1 has four turns. S1 has two turns with two foils in parallel per turn. Each of eight connection sites has four plated through-holes. The 0.50 mm drill and 35 µm plating leave a 0.43 mm bore. All four straight wall leads are present.
- ElmerSolver 26.2 on Linux, serial, linear harmonic formulation. Four peak-current excitations per mesh, in P1 and S1 order, were [1, 0], [0, 1], [1, 2j] and [1, −2] A. The last is the opposing drive (OPP). All losses below are cycle means. No empirical correction factors were applied.
- The independent comparison uses Studio's standard plated winding-field solution at the same wall ports. Signed Δ is 100 × (Studio − Elmer) / |Elmer|. The 5% comparison goal and 1% successive-mesh target measure different things.
- The geometry check used the Series A boundary fixture. The two terminal conventions reverse both currents together, which leaves the matrices and heat unchanged. For signed field comparisons align the positive terminal first. Maxwell 09/10 solution data were unavailable. The earlier 07/08 ring cases have different copper paths and cannot validate these PCB numbers.

## Opposing drive, mesh D

| Copper loss (mW) | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
|---|---:|---:|---:|---:|---:|---:|
| **PCB** | **29.7790** | **30.4830** | **+2.36%** | **29.7930** | **31.0859** | **+4.34%** |
| P1 on board | 10.1111 | 10.0654 | −0.45% | 10.1575 | 10.2095 | +0.51% |
| S1 on board | 19.6679 | 20.4176 | +3.81% | 19.6355 | 20.8764 | +6.32% |
| Foils and pads | 28.7029 | 29.3191 | +2.15% | 28.3232 | 29.5876 | +4.46% |
| Plated barrels | 1.0761 | 1.1639 | +8.17% | 1.4697 | 1.4982 | +1.94% |
| External leads | 1.9938 | 1.9486 | −2.27% | 1.9521 | 1.8844 | −3.47% |
| **At the wall** | **31.7728** | **32.4317** | **+2.07%** | **31.7451** | **32.9702** | **+3.86%** |

The two winding rows partition the PCB by owner. The foil and barrel rows partition the same heat by material region. Add the external leads once to reach the wall total.

### Individual foils including pads

The foil definition excludes the entire plated wall. For comparison to a same-winding z slice, use the additional **Slice** column in the detailed results. That column adds barrel heat within the foil's thickness. The exported depth table lets readers compare via current phasors at common heights.

| X01 layer | Elmer mW | Studio mW | Δ | X02 layer | Elmer mW | Studio mW | Δ |
|---|---:|---:|---:|---|---:|---:|---:|
| L01 | 2.3017 | 2.1268 | −7.60% | L01 | 2.3995 | 2.2192 | −7.51% |
| L02 | 2.3287 | 2.3256 | −0.13% | L02 | 2.3481 | 2.4171 | +2.94% |
| L03 | 2.4324 | 2.5132 | +3.32% | L03 | 2.4474 | 2.6006 | +6.26% |
| L04 | 2.8398 | 2.8975 | +2.03% | L04 | 2.6798 | 2.7695 | +3.35% |
| L05 | 10.9446 | 11.4946 | +5.025% | L08 | 10.4961 | 11.1969 | +6.68% |
| L06 | 5.2583 | 5.5074 | +4.74% | L09 | 5.3434 | 5.7610 | +7.82% |
| L07 | 1.8961 | 1.8106 | −4.51% | L10 | 1.7963 | 1.8571 | +3.38% |
| L08 | 0.7014 | 0.6434 | −8.27% | L11 | 0.8126 | 0.7661 | −5.73% |

Five X01 foils and three X02 foils meet 5% using unrounded values. On each board the first secondary foil dissipates the most power. X02's S1 loss is the largest winding-level miss.

### Wall matrices and drive sensitivity

| Entry | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
|---|---:|---:|---:|---:|---:|---:|
| R₁₁ (mΩ) | 45.6327 | 41.3285 | −9.43% | 44.1372 | 40.8488 | −7.45% |
| R₁₂ (mΩ) | 5.9768 | 3.9100 | −34.58% | 5.7807 | 4.0821 | −29.38% |
| R₂₂ (mΩ) | 10.4550 | 9.7938 | −6.32% | 10.6189 | 10.3550 | −2.49% |
| L₁₁ (µH) | 114.6267 | 123.4771 | +7.72% | 114.6511 | 123.4811 | +7.70% |
| L₁₂ (µH) | 57.2964 | 61.7185 | +7.72% | 57.2904 | 61.6991 | +7.70% |
| L₂₂ (µH) | 28.6629 | 30.8777 | +7.73% | 28.6687 | 30.8784 | +7.71% |
| L(OPP) (nH) | 92.4913 | 114.0070 | +23.26% | 164.0717 | 198.2354 | +20.82% |

The CSVs give both matrix triangles. With OPP, the resistive combination is R₁₁ − 2(R₁₂ + R₂₁) + 4R₂₂. Differences in the self and mutual terms partially cancel. The same cancellation makes the small drive inductance sensitive to matrix errors. More precision is retained for computation than appears in this table.

| Wall heat (mW) | X01 Elmer | X01 Studio | X02 Elmer | X02 Studio |
|---|---:|---:|---:|---:|
| Primary only | 22.8164 | 20.6643 | 22.0689 | 20.4244 |
| Secondary only | 5.2275 | 4.8969 | 5.3095 | 5.1775 |
| Quadrature | 43.7265 | 40.2518 | 43.3071 | 41.1344 |
| Opposing | 31.7728 | 32.4317 | 31.7451 | 32.9702 |

## Refinement evidence

| Case | Mesh | PCB mW | Wall mW | Wall change | Largest OPP foil change | R₁₂ mΩ | Solver s |
|---|---|---:|---:|---:|---|---:|---:|
| X01 | A | 29.0602 | 31.0927 | — | — | 3.9070 | 39 |
| X01 | B | 28.7227 | 30.7550 | −1.09% | L07 −5.13% | 3.8836 | 70 |
| X01 | C | 29.2150 | 31.2044 | +1.46% | L08 +9.03% | 4.9541 | 93 |
| X01 | D | 29.7790 | 31.7728 | +1.82% | L08 +7.40% | 5.9768 | 97 |
| X02 | A | 28.5043 | 30.4929 | — | — | 3.4118 | 38 |
| X02 | B | 28.2122 | 30.2009 | −0.96% | L10 −4.86% | 3.3976 | 65 |
| X02 | C | 28.9358 | 30.8836 | +2.26% | L11 +10.88% | 4.5559 | 92 |
| X02 | D | 29.7930 | 31.7451 | +2.79% | L11 +10.87% | 5.7807 | 98 |

A → B doubles cells through each foil. B → C changes several controls. C → D takes the radial bands from three to six while holding the other controls fixed. The interior triangulation changes with the bands. R₁₂ changed by **20.64%** on X01 and **26.88%** on X02 from C to D. The largest individual foil changes over the unit and opposing drives were 14.25% and 17.75%. The Convergence tab includes unit drives, so its maxima can exceed the OPP-only changes above.

**Next numerical check.** Hold the other D controls fixed and increase radial bands again. Check R₁₂ and the last secondary foil under all three real drives. Then vary the through-thickness, angular, via and surrounding controls separately. A direct comparison to Maxwell should preserve the wall location, phasors and barrel accounting. Neither solver can be selected as the accuracy reference from this study alone.

## Audit trail

- Verified terminal centers and box coordinates against the boundary export. Checked foil area refinement, pad-to-barrel contacts, bore clearance, core gaps, blank layers, solid connections, reversed windings and jogged upper and lower terminal routes. Each solved mesh had two face-connected windings and no shared nodes across ports.
- Solved 32 source steps over eight meshes. Regenerated the released decks and meshes and checked byte identity against the inputs used for the reports. Independently recomputed all body and winding sums and the complex loss matrices for all four D drives. Reintegrating the direct D field files gave the exported 64 barrel-slice additions within 5 × 10⁻¹¹ mW and 256 sampled via phasors within 6 × 10⁻⁹ A.
- During development, within-material averaging biased the squared current-density integral. The release requests independent prism vertices and disables that averaging. It integrates the field products before averaging. The maximum region heat discrepancy relative to native Elmer integrals was **0.000045%** over all eight runs.
- Maximum terminal-to-volume power discrepancy was **0.00253%**. Maximum magnetic energy discrepancy was below 0.000001%. Scaled R and L reciprocity residuals were below 0.000004%. The maximum terminal cut discrepancy was below 0.12 µA. These checks use the same discrete solution and cannot establish mesh independence.
- Ran 977 distinct automated tests including 38 for routed PCB analysis, with desktop tests under Linux and a separate Studio reference run. Both fixtures also completed live desktop solves on A with the comparison disabled. Reviewed all seven views, phase reuse, CSV output, cancellation and missing-dependency guidance. The Windows build was not exercised here.
- Mesh D reached approximately 5.2 GiB peak solver memory. A trial running concurrently with another solve ended with exit −9. Both D cases completed when run separately. Reported times use the solver log for the four source steps on this host. New desktop reports also include mesh writing and field processing. A full Studio comparison adds separate compute time. Runtime depends on geometry, hardware and solver build.
