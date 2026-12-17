# PM_FWX_01 saved-field layer export

Use this standalone script to measure heating in each winding layer, the plated barrels between layers and the leads. It also measures how current divides among the parallel secondary foils.

## Run once on the saved project

1. In AEDT 2026 R1.4 open the original project built by `15_build_native_pair.py`, with the matching results folder. Both `PM_Wall_TOmega` and `PM_Wall_APhi` must have saved `Setup1` last-adaptive fields. Use **Global** and **mm** in both designs. Confirm the same geometry and materials, 500 kHz, copper at 100 °C, displacement current off, P1 at 0 A and S1 at 1 A peak, 0°.
2. Finish any Fields Calculator work. Place [17_export_native_layers.py](17_export_native_layers.py) in a writable folder. Select it via **Tools → Run Script**. It runs by itself, reads both designs and restores the original active design. No Studio installation or second analysis is needed.
3. Follow the Message Manager path to a new `PM_FWX_01_layers_*` folder beside the script. Check `status.csv` and `run_log.txt` first. Retain the entire output folder, including the convergence exports when available.

The script clears the calculator stack. It creates and removes temporary non-model measurement masks and calculator expressions in memory. These operations can mark a project modified in AEDT. It issues no project save, mesh, analysis, source or boundary changes. It uses the same saved-field calculation as script 16. If the session stops unexpectedly, reopen the saved project to clear any remaining temporary objects.

## Interpret the results

Each power is a direct integral on the **united winding solid** for the 1 A peak secondary drive. The conversion to mW is 500 times the integral of real J·J* divided by the conductivity, 44,130,128.1 S/m. Setup, wall terminal faces, foil heights, drive currents and field frequency are checked. A blank numerical property readback is flagged in the log. The field data must still contain a single nominal 500 kHz sample.

| File | Quantity |
| --- | --- |
| `layers.csv` | Five P1 and six S1 copper levels per design. Each 70 µm slab is split into three disjoint Y regions. |
| `gaps.csv` | All intervening heights of the same winding and both P1 stubs. Only via copper is present there for that winding. |
| `totals.csv` | Independent PCB, leads and whole-winding integrals, plus sums of slabs and gaps. |
| `currents.csv` | Complex downward lead currents averaged over z = 6 to 7 mm. S1_IN should be +1 A, S1_OUT −1 A, and both P1 currents 0 A. Errors above 0.02 A stop that design. |
| `sharing.csv` | Signed complex peak transport current across each foil on the +x side in amperes. |
| `sharing_checks.csv` | Complex current balance for each P1 layer and each group of three parallel S1 layers. |
| `radial.csv` | Copper power inside the 9.525 mm radius disk, by layer. |
| `checks.csv` | Independent integration checks. Error is 100 × (actual/reference − 1). |
| `status.csv` | COMPLETE means available fields and passing numerical checks. CHECK indicates failed accounting, unavailable SolidLoss, or a radial or current-sharing warning. INCOMPLETE means partial data. Review the log for manual setup checks in all cases. |

**Accounting.** Add slab and gap powers once per winding for PCB power. Add the leads once to obtain whole-winding power. Each slab includes its own winding's foil and any plated walls crossing that height, including unconnected through barrels. The same physical z range can occur in one winding's gap and the other winding's occupied layer. Each integral is restricted to its own solid, so no copper is counted twice. The 2% closure threshold is an accounting check. Whole-winding rereads use 0.0001% to detect drift. Inspect mesh convergence separately.

**Foil locations.** Layers count from the lead side. Layer n spans z = (11 − n) × 0.197 mm to that height plus 0.070 mm. P1 L02 is 1.773–1.843 mm and L10 is 0.197–0.267 mm. The lead plane at z = 2.040 mm belongs to a common boundary of zero volume. S1_IN touches the L01 foil around the four bores. S1_OUT and the two primary pins touch four via annuli each. The extensions to z = 11.820 mm are measured separately.

**Matching zones.** Let u = −y for P1 and u = y for S1 in global mm. Opposite uses u < 0, facing uses 0 ≤ u ≤ 9.525 and tips uses u > 9.525. These are the straight cuts used by Studio 7.27.0. No via copper enters the opposite half. This makes `opposite_mW` directly comparable with Studio's opposite foil loss. Match `slab_mW`, `facing_mW` and `tips_mW` only with predictions that include the appropriate plated-wall shares. A barrel that crosses a cut contributes only the fraction of its heat inside each region. The winding's opposite integral is also checked independently over the entire PCB height.

**Circular body.** By default `radial.csv` reports loss in the concentric disk r ≤ 9.525 mm at each winding level. No plated barrel enters this disk. Its loss overlaps the straight-cut regions. Never add it to them. If a cylindrical measurement fails, discard all radial rows for the affected design and review the independent rectangular data. Set `INCLUDE_RADIAL = False` only if you need to omit these extra disk evaluations.

## Parallel current sharing

For each 70 µm foil, the exporter integrates the real and imaginary parts of −Jy in the volume x = 0…14 mm and y = −0.5…+0.5 mm, divided by the 1 mm cut length in metres. The resulting signed phasor is the **peak net transport current** in amperes. This cut avoids all lead and via copper. A zero net current can coexist with substantial opposing eddy currents and heat.

In this native geometry the +x S1_IN pin feeds the clockwise first turn from its right pad to the central via site. The second turn continues clockwise from that site to S1_OUT. Both pass through the +x cut toward −y. Sum complex values within each turn before taking magnitudes.

| Check | Physical layers | Expected sum, peak A |
| --- | --- | --- |
| S1_t1 | L01, L05, L09 | +1 + j0 |
| S1_t2 | L03, L07, L11 | +1 + j0 |
| P1 | L02, L04, L06, L08, L10 individually | 0 + j0 each |

The tolerance is 0.02 A in complex error. An individual parallel branch may have a negative real component. A complete turn summing near −1 A is flagged REVERSED. The script retains the measured signs and never normalizes the results. A failed cut leaves the independent heat tables intact. Review `sharing_checks.csv` and `run_log.txt` before using the affected currents. To omit these cuts set `INCLUDE_SHARING = False`.

## Offline checks

From the Studio repository root, run `python -m unittest -v test_native_layers` under Python 3. These checks use synthetic fields and verify the distributed script against its source. They do not require AEDT.
