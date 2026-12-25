# Studio 7.35.0 release checks

**Release decision. Keep V3z optional.** The two routed ER23 examples can compare S0 and V3z directly. The existing production analysis and export selections remain unchanged. This release does not qualify either analytical model to 5% for every loss component. No empirical factor, regional substitution or reference averaging enters the calculations.

## Software coverage

The starting point was 7.34.1 at commit `4a947cf5fc776810150adb5f67bfc2fdc6551dd6`. New features and tests are documented in [V3Z.md](V3Z.md) and [ELMER_PCB.md](ELMER_PCB.md#isolate-copper-thickness).

On Linux with Python 3.12, the main regression log contains 982 individual passes. Three additional headless workflow tests passed separately. Of 1,040 distinct tests, 985 passed and 55 require a desktop display. The 55 include 28 tests in nine classes skipped at setup. No live Tk window or Windows session was available. Final targeted checks exercised the comparison, CSV paths and depth controls. Packaging checks verify that the X01 and X02 analytical exports from the extracted ZIP match the workspace exports.

The comparison tests cover passive network reduction, prescribed KCL, complex phasors, phase reversal and amplitude scaling, zero current, power conservation, positive heat forms, bad files, changed geometry and material, and separate layer and inductance rows for L11. Headless event tests use real Tcl variables with substitute widgets. The depth tests cover connectivity, fixed in-plane nodes, physical layer labels, failed field checks and a cross term that would escape a diagonal-only check.

## Analytical model checks

At 500 kHz and 100 °C, the existing standard plated solver was reassembled on both boards. The V3z impedance and twelve regional heat matrices were extracted from the original field-model archive. Their complex entries were checked against the source. The release uses those operators and solves the small parallel-current problems at runtime. This audit did not refactor the full V3z distributed model.

| Routed example | S0 passive R12, mΩ | V3z passive R12, mΩ | V3z Lopp, nH |
| --- | ---: | ---: | ---: |
| X01 | 3.91005 | 5.13729 | 106.85252 |
| X02 | 4.08210 | 4.94137 | 180.69436 |

The CSV replay checks 79 previously archived quantities per model per design. These are four RAC entries, four L entries, Lopp and fourteen heat quantities at five prescribed E3 drives, for 316 distinct results. The largest change from the archived S0 values was below 0.000003 mW for heat and 0.000001 mΩ for resistance. The V3z differences were below 0.000000001 in the reported units. None changed a 5% classification in this study. This is a reproduction test of calculations on two development fixtures.

## Fresh Elmer runs through the Studio PCB module

Both layouts used the B planar seed, 1,548 triangles per plane, 2 cells on other foils and 2 → 4 → 8 cells through L02, L03 and L04. These serial Elmer 26.2 runs used the desktop workflow's connected winding terminals, natural current sharing, 500 kHz and 100 °C. They include four native excitation vectors per mesh. The CM heat is additionally evaluated from the complex loss forms. The first levels reproduce the [7.33 B values](AUDIT_7_33.md) for R12 and opposing wall power to the displayed precision.

| Board | Cells | Prisms | R12, mΩ | OPP wall, mW | Largest depth change | Work error, µΩ |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| X01 | 2 | 44,892 | 3.88360 | 30.75502 | Baseline | 0.9273 |
| X01 | 4 | 54,180 | 3.88100 | 30.74891 | L03 S −0.4042% | 0.4137 |
| X01 | 8 | 72,756 | 3.88032 | 30.74723 | L03 S −0.1033% | 0.1949 |
| X02 | 2 | 44,892 | 3.39756 | 30.20088 | Baseline | 0.5955 |
| X02 | 4 | 54,180 | 3.39565 | 30.19777 | L03 S −0.4050% | 0.2537 |
| X02 | 8 | 72,756 | 3.39450 | 30.19684 | L03 S −0.1039% | 1.5332 |

Every transition passed 41 depth checks at the 1% setting. All six complex-work discrepancies were below 50 µΩ. The study does not establish planar convergence. For example, the historical X01 B and D meshes give 3.884 and 5.977 mΩ for R12. Both use two cells per foil. Changing the through-thickness count on B cannot resolve the influence of the planar grid. Examine several independent mesh controls before using a local heat prediction.

## Repeat the checks

Use the normal Studio packages plus Shapely 2.1 or later for routed mesh generation. Run these from the extracted release directory.

```powershell
py -m unittest discover -v
py benchmark_v3z.py comparison
py benchmark_elmer_pcb.py --levels B --depth 2,4,8 --layers L02,L03,L04 --preview
py benchmark_elmer_pcb.py --levels B --depth 2,4,8 --layers L02,L03,L04 --no-studio --output fresh
```

The last command launches the external solver. Use a fresh output path. Availability of the native solver, sufficient memory and a functioning graphical display are separate requirements for the applicable tests.
