# Studio 7.32.0 · Elmer 3D release audit

20 December 2026

The [3D study](ELMER_3D.md) reproduced the earlier Phase 2B split-core Elmer benchmark for both designs. **Studio angular Fine was within 5% on total heat, each winding's opposing-drive heat and each L entry. Mutual resistance and several individual foil losses exceeded 5%.** These results apply to continuous rings. The benchmark provides no new Maxwell or hardware measurements.

## ER23/3.6/13 at 500 kHz and 100 °C

The gapless paired core uses linear relative permeability 3000, a 4 mm post radius and separate return legs. Both designs have eight 70 µm copper annuli spanning 4.475 to 9.525 mm. X02 preserves the three unoccupied positions between L04 and L08. The four primary turns carry 1 A peak. Each of the two secondary turns carries −2 A peak with equal voltage and free current sharing across its two parallel foils. The signs use one common azimuthal direction.

The links below open exported mesh D comparisons. Each difference uses 100 × (Studio − Elmer) / |Elmer|. The 5% screen uses unrounded values.

| Design | Elmer (mW) | Studio (mW) | Total Δ | P1 Δ | S1 Δ | Outside yoke¹ |
|---|---:|---:|---:|---:|---:|---:|
| [X01](docs/elmer3d/X01_OPP.csv) | 24.229664 | 24.601298 | +1.534% | -0.428% | +2.357% | 21.11% |
| [X02](docs/elmer3d/X02_OPP.csv) | 24.429901 | 24.921933 | +2.014% | -2.284% | +3.980% | 22.46% |

¹ Outside the yoke is the share of field-integrated heat outside the plate footprint. Both parts of that ratio come from the exported current density. The Losses tab uses native body integrals.

### Matrix comparison

| Design | R11 Δ | R12 Δ | R21 Δ | R22 Δ | Largest absolute L entry Δ | Opposing L, Elmer / Studio (nH) |
|---|---:|---:|---:|---:|---:|---:|
| X01 | -1.258% | -8.881% | -8.881% | -2.159% | 3.076% | 57.4411 / 58.8031 |
| X02 | -1.238% | -10.608% | -10.608% | -2.513% | 3.074% | 136.2265 / 141.7568 |

Opposing L is uᵀLu for u = [1, −2] normalized to one primary ampere. Large self and mutual terms cancel, so this combination is verified separately. Both triangles of each matrix are retained.

### Individual foil losses

| Case and layer | Elmer (mW) | Studio (mW) | Δ (mW) | Δ (%) | Within 5% |
|---|---:|---:|---:|---:|---|
| X01 L01 | 1.60637 | 1.56324 | -0.04313 | -2.68% | Yes |
| X01 L02 | 1.64976 | 1.63501 | -0.01476 | -0.89% | Yes |
| X01 L03 | 1.78831 | 1.79423 | +0.00593 | +0.33% | Yes |
| X01 L04 | 2.11493 | 2.13625 | +0.02132 | +1.01% | Yes |
| X01 L05 | 11.28424 | 11.56879 | +0.28455 | +2.52% | Yes |
| X01 L06 | 3.67472 | 3.79519 | +0.12047 | +3.28% | Yes |
| X01 L07 | 1.76655 | 1.82872 | +0.06217 | +3.52% | Yes |
| X01 L08 | 0.34477 | 0.27986 | -0.06492 | -18.83% | **No** |
| X02 L01 | 1.79052 | 1.66588 | -0.12464 | -6.96% | **No** |
| X02 L02 | 1.79971 | 1.74316 | -0.05655 | -3.14% | Yes |
| X02 L03 | 1.92626 | 1.91152 | -0.01473 | -0.76% | Yes |
| X02 L04 | 2.15089 | 2.17172 | +0.02083 | +0.97% | Yes |
| X02 L08 | 10.91855 | 11.45189 | +0.53334 | +4.88% | Yes |
| X02 L09 | 3.68516 | 3.88308 | +0.19792 | +5.37% | **No** |
| X02 L10 | 1.65691 | 1.76115 | +0.10424 | +6.29% | **No** |
| X02 L11 | 0.50191 | 0.33352 | -0.16838 | -33.55% | **No** |

The largest percentage misses occur on the last secondary foils. For X02 the largest absolute foil difference is on L08, about +0.533 mW. That layer is just inside the percentage target. Opposing errors within a winding can mask local differences. No empirical corrections enter the comparison.

## Numerical verification

The new integrated code generated and solved meshes C and D from the released X01 and X02 designs. Each mesh used four harmonic drives in Linux ElmerSolver 26.2 with complex MUMPS, for 16 source steps across the two cases. Each mesh has four cells through the copper, 20 across its width, about 28.2 µm at each rim and a 120 mm far boundary. C uses 12 angular divisions per quadrant and D uses 15. The changes below include both unit drives and the opposed drive. Current change uses the largest applied amplitude as the denominator.

| Design | Cells C → D | Max R change | Max L change | Max branch change | Max foil change | Max total change |
|---|---:|---:|---:|---:|---:|---:|
| X01 | 35,352 → 43,416 | 0.1050% | 0.0298% | 0.0463% | 0.1577% | 0.0398% |
| X02 | 36,334 → 44,622 | 0.0142% | 0.0298% | 0.0559% | 0.2852% | 0.0254% |

Both cases met the 1% angular refinement target. This comparison leaves thickness, edge and far-boundary sensitivity open. Use C → Custom to examine them one at a time.

| Design, mesh D | Max terminal power residual | Magnetic energy residual | Maximum map vs native foil heat | Max projected current error | Max cut current error |
|---|---:|---:|---:|---:|---:|
| X01 | 0.000587359% | 1.628e-08% | 0.2372% | 1.013 mA | 5.316 mA |
| X02 | 0.0257208% | 1.297e-06% | 0.3998% | 1.751 mA | 5.171 mA |

- The [benchmark verifier](benchmark_elmer3d.py) checked both sets of mesh D matrices, opposing inductance, complex branch currents and every foil under primary-only, secondary-only and opposing drives against the [prior Phase 2B native results](examples/elmer/phase2b_expected.json). The relative tolerance was 0.1% with 1 µA absolute allowance for current. The comparison data are read after the solves.
- The largest matrix difference from the archived Elmer run was 0.0802% or less on X02 mutual resistance. The observed terminal-to-volume power residual on X02 reached 0.0258% or less. Last digits of the resistance matrix are sensitive to the numerical solve. Use the native foil integrals for the loss comparison.
- Both example designs also ran from the Studio wizard on mesh A. The desktop checks exercised the field viewer, phase changes and clipboard export. The finer C and D runs used the same solver API. Their output was loaded into the desktop for inspection.
- An additional X01 mesh A check used a fifth direct solve at [1, 0.9 − 0.5j] A peak. Reconstructing that drive from the other four steps reproduced every foil within 0.000034%. This checks the imaginary cross term independently.
- All 939 distinct top-level tests passed across Python 3.12 headless and Python 3.13 Tk desktop runs. These include 29 new tests covering the mesh, native deck, result parsing, phase reconstruction, display, cancellation and exports. Geometry checks cover all 21 catalog entries. Magnetic benchmarks here cover the two ER23 designs.
- Peak solver memory in the C and D runs was about 6.5 GiB on this Linux host. Allow additional memory for Studio and the operating system. One initial D run was killed under concurrent regression load. Staggering the heavy jobs allowed both C → D studies to finish. Windows and macOS execution remain unverified for this release.

## Scope

The core and winding model excludes vias, pads, leads, ferrite loss, thermal feedback and displacement current. The [2D benchmark](AUDIT_7_31.md) and circular-return Maxwell experiments 07 and 08 have different magnetic returns. Experiments 09 and 10 use routed boards. None can directly validate this split-core ring geometry. A comparable Maxwell check requires the same split ER core, ideal turn links and free branch sharing. The default Studio board calculations are unchanged.
