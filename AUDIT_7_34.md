# Studio 7.34.0 · Adaptive Elmer 3D release audit

**All software checks passed. Both X01 and X02 still need mesh refinement.** The routed PCB and ring studies each reached their pass caps with a **Review** result. Both designs meet the 5% Studio-to-Elmer comparison goal for opposing-drive PCB heat on the last tested mesh. Individual foils and the full terminal matrices remain outside that goal. Treat the following numbers as mesh sensitivity data.

[PCB instructions](ELMER_PCB.md#adaptive-edge-refinement) · [X01 PCB CSV](docs/elmer734/X01_OPP.csv) · [X02 PCB CSV](docs/elmer734/X02_OPP.csv) · [Ring instructions](ELMER_3D.md#adaptive-edge-refinement) · [X01 rings CSV](docs/elmer734/X01_rings_OPP.csv) · [X02 rings CSV](docs/elmer734/X02_rings_OPP.csv)

## Test conditions

- [X01](examples/elmer/X01.json) and [X02](examples/elmer/X02.json) use the same eight 70 µm copper foils. X02 has three blank positions between windings. Both use an ungapped ER23/3.6/13 pair, relative permeability 3,000, copper conductivity 44.1301 MS/m, 500 kHz and 100 °C. The harmonic model is linear with displacement current off. No empirical loss adjustments were used.
- Each mesh has four peak-current source steps in P1, S1 order. P = [1, 0], S = [0, 1], Q = [1, 2j] and OPP = [1, −2] A. All heat values are cycle means. Studio reconstructs complex loss matrices from these steps. OPP is the displayed drive for this audit.
- The **1% mesh target** requires all monitored changes below 1% for two consecutive refinements with passing field checks. A pass limit can end the study before then. The **5% comparison goal** measures the difference between two models. Neither number is an estimate of absolute physical accuracy.
- The routed models include all pads, 32 plated shells and four wall leads. The ring models have ideal connections and a different domain. Their heat values cannot be subtracted from the wall results to isolate connection loss. No matched Maxwell 09 or 10 data were used.

## Routed PCB

The D seed uses two elements through each foil, six radial bands, 28 nominal divisions per circle, eight sides per barrel and the original surroundings. Adaptive refinement only changes the local planar mesh. It preserves the terminal fixture, faceting, layer heights and foil thickness discretization. Each pass solves all four sources again.

| Board | Pass | Prisms | Marked sides | PCB mW | Wall mW | Δ wall | Largest change across drives | Solver s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| X01 | D.0 | 70,412 | — | 29.77896 | 31.77278 | — | Baseline | 97 |
| X01 | D.1 | 73,892 | 32 | 29.99790 | 31.98900 | +0.681% | S1, P1 · R · Matrix 12.674% | 102 |
| X01 | D.2 | 77,546 | 32 | 29.98180 | 31.97046 | −0.058% | V003 · Via · OPP 4.459% | 110 |
| X01 | D.3 | 81,374 | 34 | 30.00403 | 31.97822 | +0.024% | V018 · Via · S 3.727% | 132 |
| X02 | D.0 | 70,412 | — | 29.79299 | 31.74512 | — | Baseline | 98 |
| X02 | D.1 | 73,892 | 33 | 30.26095 | 32.21038 | +1.466% | S1, P1 · R · Matrix 15.748% | 116 |
| X02 | D.2 | 77,546 | 32 | 30.27154 | 32.21794 | +0.023% | S1_IN · Forms · Unit norm 2.922% | 112 |
| X02 | D.3 | 81,374 | 35 | 30.35437 | 32.28648 | +0.213% | V003 · Via · P 3.430% | 133 |

D.0 is the fixed D mesh from [7.33](AUDIT_7_33.md). Each subsequent pass adds at most 5% more prisms. The PCB column includes pads and entire plated barrels. The wall adds the four external leads. The signed change compares OPP wall loss to the previous mesh. The largest change is an absolute percentage across the full basis, grouped losses, matrices and regional forms. Mark counts refer to selected planar sides. Conforming splits also affect adjacent cells.

![X01 conductor edge detail](docs/elmer734/X01_edge.png)

*X01, layer L08. The added vertices in green subdivide the existing mesh near the outer rim. No winding dimensions were edited.*

### What still moves on the last step

For each check, the table gives the maximum absolute percentage change from D.2 to D.3. **Forms** checks every region’s loss matrix over unit-norm complex drives, scaled to its prior peak heat. **Drive L** tests flux cancellation as well as single-port inductances. The [mesh guide](ELMER_PCB.md#how-the-checks-work) describes the normalization.

| Check | X01 location and excitation | X01 change | X02 location and excitation | X02 change |
| --- | --- | ---: | ---: | ---: |
| R | S1, P1 · Matrix | 1.03943% | S1, P1 · Matrix | 1.95630% |
| L | S1, S1 · Matrix | 0.00245% | P1, P1 · Matrix | 0.00390% |
| Drive L | Projected L · OPP | 0.21505% | Projected L · OPP | 0.18900% |
| Foil | L06 · Q | 1.42268% | L09 · Q | 1.84207% |
| Via | V018 · S | 3.72670% | V003 · P | 3.43032% |
| Lead | S1_OUT · OPP | 1.93209% | S1_OUT · OPP | 1.94215% |
| PCB | P1 PCB · S | 0.80881% | P1 PCB · P | 1.13513% |
| Total | P1 Total · S | 0.72169% | P1 Total · P | 1.07091% |
| Forms | V019 · Unit norm | 2.25432% | V003 · Unit norm | 3.36440% |

On X01, V018 in the open primary fell from 9.365 to 9.016 µW under S drive, a 0.349 µW decrease. On X02, V003 rose from 8.2894 to 8.5737 µW under P drive, a 0.284 µW increase. Their absolute impact on total loss is small. Even excluding both barrels, mutual resistance, the worst foil and the secondary output lead each changed by more than 1% on both boards.

### Studio and Elmer on D.3

Signed differences use 100 × (Studio − Elmer) / |Elmer|. Studio uses its standard plated winding-field calculation at the same wall ports. A small difference for OPP can result from cancellation between diagonal and mutual terms. Compare the other drives before applying that result to a different load.

| Wall heat (mW) | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P | 23.62663 | 20.66426 | −12.538% | 23.39535 | 20.42441 | −12.699% |
| S | 5.52350 | 4.89688 | −11.345% | 5.68805 | 5.17750 | −8.976% |
| OPP | 31.97822 | 32.43169 | +1.418% | 32.28648 | 32.97023 | +2.118% |
| Q | 45.72061 | 40.25178 | −11.961% | 46.14756 | 41.13442 | −10.863% |

| OPP heat (mW) | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Total | 31.97822 | 32.43169 | +1.418% | 32.28648 | 32.97023 | +2.118% |
| PCB | 30.00403 | 30.48304 | +1.596% | 30.35437 | 31.08586 | +2.410% |
| Foils + pads | 28.93040 | 29.31909 | +1.344% | 28.89094 | 29.58761 | +2.411% |
| Vias | 1.07363 | 1.16394 | +8.412% | 1.46344 | 1.49824 | +2.378% |
| Wall leads | 1.97419 | 1.94865 | −1.294% | 1.93210 | 1.88437 | −2.470% |
| P1 · PCB | 10.22356 | 10.06542 | −1.547% | 10.48404 | 10.20945 | −2.619% |
| S1 · PCB | 19.78047 | 20.41762 | +3.221% | 19.87034 | 20.87640 | +5.063% |

The next table counts pad copper with its foil. It excludes the complete barrel. The paired rows line up the same turns. The three blank positions in X02 shift its secondary down the stack.

| X01 / X02 foil (mW) | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| L01 / L01 | 2.32800 | 2.12683 | −8.641% | 2.47682 | 2.21922 | −10.400% |
| L02 / L02 | 2.36197 | 2.32563 | −1.538% | 2.44196 | 2.41714 | −1.016% |
| L03 / L03 | 2.45967 | 2.51318 | +2.176% | 2.53704 | 2.60060 | +2.505% |
| L04 / L04 | 2.86532 | 2.89749 | +1.123% | 2.74547 | 2.76952 | +0.876% |
| L05 / L08 | 11.00132 | 11.49458 | +4.484% | 10.57442 | 11.19694 | +5.887% |
| L06 / L09 | 5.28016 | 5.50740 | +4.304% | 5.40464 | 5.76101 | +6.594% |
| L07 / L10 | 1.89019 | 1.81058 | −4.212% | 1.82310 | 1.85707 | +1.864% |
| L08 / L11 | 0.74376 | 0.64339 | −13.495% | 0.88749 | 0.76610 | −13.678% |

**10 of 16 Studio foil losses** fall within 5% of the corresponding D.3 values. The following terminal matrices use 1 = P1 and 2 = S1. The final row is the opposing-drive inductance L₁₁ − 2(L₁₂ + L₂₁) + 4L₂₂, referred to P1.

| At the wall | X01 Elmer | X01 Studio | Δ | X02 Elmer | X02 Studio | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R P1, P1 (mΩ) | 47.25317 | 41.32852 | −12.538% | 46.79026 | 40.84882 | −12.698% |
| R P1, S1 (mΩ) | 6.87115 | 3.91005 | −43.095% | 6.93032 | 4.08210 | −41.098% |
| R S1, P1 (mΩ) | 6.87115 | 3.91005 | −43.095% | 6.93032 | 4.08210 | −41.098% |
| R S1, S1 (mΩ) | 11.04697 | 9.79376 | −11.344% | 11.37599 | 10.35500 | −8.975% |
| L P1, P1 (µH) | 114.63819 | 123.47714 | +7.710% | 114.67066 | 123.48107 | +7.683% |
| L P1, S1 (µH) | 57.30202 | 61.71845 | +7.707% | 57.29991 | 61.69912 | +7.678% |
| L S1, P1 (µH) | 57.30202 | 61.71845 | +7.707% | 57.29991 | 61.69912 | +7.678% |
| L S1, S1 (µH) | 28.66578 | 30.87767 | +7.716% | 28.67356 | 30.87841 | +7.689% |
| L drive/P1² (nH) | 93.21727 | 114.00697 | +22.302% | 165.26051 | 198.23541 | +19.953% |

Studio underestimates mutual resistance by 43.1% on X01 and 41.1% on X02 relative to the latest Elmer meshes. Over the last step the individual L entries moved less than 0.004% on each board, yet the two models still differ by about 7.7% on those entries. The projected L difference is larger because the opposing ampere-turns cancel much of the flux. Further in-plane refinement alone cannot resolve the cause of this disagreement.

## Core and rings

Each study started from A with 12 radial bands. Both added one cut at each rim per pass, keeping the two thickness layers, angular discretization, core and air domain fixed. The leading change on the final comparison was mutual resistance. The CSV gives the full sequence of radii.

| Case | Cells A → R14 → R16 | OPP mW on A | R14 | R16 | Last Δ OPP | Last max Δ R | Last max Δ foil | L(OPP) nH |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| X01 | 11,008 → 11,825 → 12,642 | 24.46368 | 24.37135 | 24.34575 | −0.105% | 1.641% | 1.352% | 57.2026 |
| X02 | 11,520 → 12,375 → 13,230 | 24.80665 | 24.61307 | 24.56205 | −0.207% | 1.543% | 1.195% | 135.8289 |

## Reproduce the studies

Use serial ElmerSolver and a fresh output folder for each command. These commands run both fixtures and export each drive separately. For an installation check, use a single A mesh first. On Linux, substitute `python3` for `py`.

```powershell
py benchmark_elmer_pcb.py --levels D --adaptive --max-passes 4 --max-cells 83000 --growth-pct 5 --target-pct 1 --output pcb_734 --raw
py benchmark_elmer3d.py --levels A --adaptive --max-passes 3 --max-cells 18000 --growth-pct 10 --target-pct 1 --no-studio --output rings_734 --raw
```

## Verification and limits

- Passed all 1,009 distinct discovered tests, including desktop checks on Linux. Tested stop conditions, cancellation, invalid limits, field-check failures, a single passing comparison, two successive passes, regrading after drive or target edits and CSV output. The Windows application was not run here.
- Used serial ElmerSolver 26.2 on Linux. The 14 meshes account for 56 source steps. The six refined PCB meshes and all six ring meshes were newly solved. Both D seeds reused the earlier native results after checking the regenerated input files byte for byte. Reassembled the staged PCB studies with verified prior passes, then solved the final step live. Used the saved standard Studio references and separately reran their regression for both fixtures. The released commands solve every mesh from scratch.
- The ring audit independently checked heat, both terminal matrices, branch currents and mesh changes against the native results. The maximum field-to-foil loss difference was below 0.000039%. The worst cut-current discrepancy was 0.01433 A against a 0.02 A limit. A separate mesh test exercised 126 radial refinements across 21 cores.
- All eight PCB meshes passed winding connectivity checks. For every refinement, independently checked the starting vertices, z planes, per-material areas in every slab and 919 interface lengths per board. The largest relative area difference was below 3 × 10⁻¹⁵. The seed includes some slender triangles with a minimum planar angle of about 0.225°. That minimum stayed unchanged. Local resolution and triangle quality remain separate concerns.
- Rebuilt all nine PCB mesh checks independently for the benchmark and three additional complex drive vectors. Checked the eight final drive reports against native body integrals, terminal matrices and regional forms. Reintegration of direct field data on the two last meshes matched the reported barrel-slice heat within 1.2 × 10⁻¹⁰ mW and via phasors within 4 × 10⁻⁸ A.
- Across the eight PCB meshes, maximum terminal-to-volume power difference was 0.01545%, maximum magnetic energy difference was below 0.0000015%, and the largest field-to-region heat difference was below 0.000046%. A separate reconstruction of complex impedance from unit-drive current density and magnetic flux density agreed with terminal R entries within 0.05135% and L entries within 0.0000015%. These are checks on the same discrete fields.
- The largest measured solver footprint on the last passes was approximately 6 GiB. Run one large solve at a time and allow additional space for Studio, field processing and the OS. The PCB table uses solver-only seconds from the Elmer logs for the four steps. Desktop timings also include setup and field processing. Timing and triangulation can differ with machine and software build.

## Next numerical check

Extend the D sequence with a higher pass and cell limit, keeping growth at 5% so the first four meshes can be compared directly. Watch mutual resistance, L06 on X01, L09 on X02, the secondary output lead and individual barrels. Then test foil thickness, barrel faceting and the magnetic domain separately. Compare to Maxwell only under matched terminal, drive and barrel conventions. The 1% test concerns the sampled mesh changes and cannot establish independent physical accuracy.
