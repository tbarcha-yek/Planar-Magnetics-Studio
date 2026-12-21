# Studio 7.31.0 · Elmer 2D release audit

20 December 2026

**Scope.** This release adds an optional ring benchmark to Design review. The existing AC resistance, inductance, harmonic and export calculations retain their defaults. The [setup guide](ELMER_2D.md) covers installation and reproduction. The two CSV exports contain the full matrices, drive, complex currents, all foil powers, mesh history and numerical residuals.

## X01 and X02 at 500 kHz and 100 °C

Both models use a linear gapless core with relative permeability 3000, a 4 mm post radius, a continuous 10.1–11.6 mm return shell and 70 µm annular copper spanning 4.475–9.525 mm. X02 preserves three unoccupied positions between the primary and secondary. Excitation is P1 = +1 A peak and S1 = −2 A peak. Parallel branches share voltage and their currents are solved. Prescribed branch splits from other experiments are excluded.

| Design | Elmer (mW) | Studio 2D Fine (mW) | Difference | Analytical 1D (mW) | Difference |
|---|---:|---:|---:|---:|---:|
| [X01](docs/elmer/X01_OPP.csv) | 24.621766 | 24.591471 | −0.1230% | 26.177159 | +6.3171% |
| [X02](docs/elmer/X02_OPP.csv) | 24.928964 | 24.899232 | −0.1193% | 26.177159 | +5.0070% |

Differences are 100 × (model − Elmer) / |Elmer|. Each entry below is the maximum absolute difference over the corresponding Studio 2D Fine comparison with Elmer. All matrix entries come from independent winding excitations. Heat uses opposing ampere-turns.

| Design | RAC | L | Winding loss | Individual foil loss |
|---|---:|---:|---:|---:|
| X01 | 0.0879% | 0.0461% | 0.2010% | 0.3877% |
| X02 | 0.0873% | 0.0416% | 0.1788% | 0.3541% |

**Interpretation.** Studio's 2D ring model meets the 5% comparison goal here. The analytical 1D model exceeds 5% on both totals. Its largest foil discrepancies are 29.80% on X01 L08 and 41.20% on X02 L11. Its mutual resistance even differs in sign from Elmer. Under balanced drive, adding blank layers changes spacer energy without changing the ideal 1D foil heating. The 2D models resolve radial fields and edge effects. No empirical correction, measured heat or fitted scale factor enters the predictions.

## Refinement and verification

The released benchmark executed 12 native harmonic solves using Linux ElmerSolver 26.2 and complex UMFPACK. One primary and one secondary excitation ran on each of three grids per design. Counts through the foil and across its width were 2 × 80, 3 × 112 and 4 × 160. The outer radius and half height stayed at 120 mm, with edge grading 0.7. Values below compare the last two grids. Current change is normalized to the largest applied peak amplitude. Heat and current checks include the unit drives and opposing drive.

| Design | Final cells | Max RAC change | Max L change | Max current change | Max foil change | Max total change |
|---|---:|---:|---:|---:|---:|---:|
| X01 | 50,760 | 0.00592% | 0.00418% | 0.000211% | 0.01024% | 0.00223% |
| X02 | 51,840 | 0.00475% | 0.00262% | 0.000330% | 0.01064% | 0.00216% |

- Both final meshes passed the 1% change target. The largest final current-integral discrepancy was under 1.82 × 10⁻⁸ A. The largest normalized field-to-terminal power residual was under 0.000313%. R and L reciprocity and self-inductance from field energy also passed.
- The [benchmark](benchmark_elmer.py) reads independent Phase 1 results after solving. It checks RAC, L, complex foil currents and individual losses for primary only, secondary only, opposing and 90° quadrature drives. Both designs passed at 0.1% relative tolerance, with a 1 µA absolute allowance on current. Comparing the synthesized opposing and quadrature heat to the archived direct solves gave under 0.000003% maximum individual foil difference.
- The study rejects failed or incomplete solver output, unordered field coordinates, nonfinite data, unequal parallel voltages, bad turn-current sums, nonpassive matrices and excessive field-integral residuals. Cancelling or editing the mesh invalidates the previous display and export. A single mesh cannot claim convergence.

## Software checks

All 910 distinct top-level Studio tests passed across the headless and desktop runs, including 870 existing tests and 40 new ones. Headless checks used Python 3.12. Desktop checks used Python 3.13 and Tk 8.6 on an isolated Linux display. Both X01 and X02 were opened in the wizard and run through the desktop integration. Tests also covered missing executables, process timeout and stop, cancellation on rerun, mesh preview, field maps, phase changes and CSV output. Catalog tests checked material assignment for all 21 core entries. They do not establish magnetic accuracy for every core.

The new checks can be run with `python -m unittest discover -v -p "test_elmer*.py"`. Use a working Tk display for the desktop cases. The independent live check is `python benchmark_elmer.py --output elmer_results --raw`.

## Limits

Windows and macOS solver installations remain unverified. This audit used no new Maxwell solves or hardware measurements. A converged axisymmetric ring study cannot resolve the cause of the Maxwell 08 discrepancy or establish full PCB agreement. Return-leg asymmetry, vias, terminals, connection copper, nonlinear ferrite, ferrite loss, displacement current and thermal feedback require separate studies. See the [7.30 audit](AUDIT_7_30.md) for earlier board-model limitations.
