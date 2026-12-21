# Studio 7.34.1 · Serial Elmer 3D loss reporting

A serial run can finish every drive and still omit the per-body losses that Studio needs to build the regional loss matrices. This release handles the specific zero-Joule reporting error in both [core and rings](ELMER_3D.md#missing-copper-losses) and [routed PCB](ELMER_PCB.md). Run Studio normally and generate fresh results. No additional dependencies or changes to the installed Elmer binaries are needed.

## What changed

In affected builds, including 26.2-devel revision `11c118114`, the solver summed body losses inside a parallel-only path. The serial log omitted the body rows and reported zero Joule loss even though eddy-current power was nonzero. [Upstream change 5216c95d2](https://github.com/ElmerCSC/elmerfem/commit/5216c95d2dd783f326cba5ccaa0f6981538de3ae) adds the serial summation.

Studio still uses complete native loss records when available. When the serial failure is identified, Studio integrates Elmer's unsmoothed, cycle-mean Joule heating in W/m³ over each conducting volume. It evaluates the local Jacobian for swept triangular prisms and bricks. It checks the final step against the higher-precision native file and uses that file for the final body values. It checks the full drive basis against a separate calculation from the complex current density. Each quarter-ring result receives the existing factor of four after validation. Board volumes already cover the complete fixture. No power is distributed using fitted weights.

The fixed ring study now requests independent field vertices for every element. The four X02 mesh C field files took about 203 MiB in the Linux test. This change affects storage and can affect the displayed field averages. Adaptive rings and routed boards already requested these vertices. This release leaves the mesh selection, circuit equations, 2D solver and convergence criteria unchanged.

## Conditions for accepting an alternative heat record

- A serial 26.1 or 26.2 run must finish exactly once, in order, with every Joule scalar zero, every body row absent and positive eddy power. Partial records and duplicated rows are errors.
- For each drive, the scalar eddy power must match the log and the integrated elemental total within 0.0001%. Terminal power must match within 0.1%. Each final body integral must match `loss.dat` within 0.0001%.
- VTU files must match the generated cells, body IDs and coordinates. Missing, stale, averaged or incomplete input is rejected. The per-region current-density calculation must agree within 1% across drives, even for a single fixed mesh. This additional requirement prevents a large redistribution of heat between bodies from passing on the strength of the total alone.
- Existing current constraints, reciprocity, passivity, superposition and energy checks still apply. Inspect the **Checks** tab and the **Copper heat source** rows of the CSV. A successful recovery confirms consistency on that mesh. It cannot establish mesh convergence or agreement with another field solver.

## X01 and X02 checks

Tested on Linux with the ER23 examples at 500 kHz and 100 °C. Each two-port mesh uses four peak-current vectors in P1 and S1 order, [1, 0], [0, 1], [1, 2j] and [1, −2] A. For the serial-failure replays, the retained native fields were paired with the missing-record signature. The regenerated benchmark decks and meshes matched the archived inputs. The comparison used the original, complete native loss reports. The table gives maximum absolute differences relative to the corresponding native body heat over all four drives, including low-loss regions.

| Study | Grid or sequence | X01 | X02 |
| --- | --- | ---: | ---: |
| Fixed rings | A | 0.00002951% | 0.00002388% |
| Fixed PCB | A | 0.00004027% | 0.00004486% |
| Adaptive rings | A and two refinements | 0.00003803% | 0.00003305% |
| Adaptive PCB | D and two refinements | 0.00004034% | 0.00004400% |

Also exercised X02 fixed ring mesh C using serial Windows text output and independently solved Linux elemental fields. The opposing loss was 24.42893 mW. The Linux desktop test loaded the example, displayed the heat source, exported a CSV and changed the secondary phase without another solve. A native Windows execution of the updated application remains unverified.

## Regression checks

All 1,018 distinct discovered tests passed across the Linux regression and desktop runs. The desktop set contained 58 tests. The focused command below passed all 48 tests.

The [synthetic tests](test_elmer3d_heat.py) cover distorted bricks, triangular prisms, full-board and sector scaling, missing and repeated records, corrupted or mismatched fields, air heat and power discrepancies. One test swaps intermediate losses without changing the total power or final body record. Both 3D modes reject that redistribution.

To run the focused regression from the repository folder, use the following command.

```powershell
py -m unittest test_elmer3d_heat test_elmer3d_fields test_elmer3d test_elmer_pcb test_elmer3d_deck test_elmer_pcb_deck test_elmer3d_adaptive test_elmer_pcb_adaptive
```
