# ER23 Phase 2B benchmark

Start with **RUN_ER23.py** after the PM06 launcher exits. See START_HERE.txt for the exact procedure. This folder is independent of Studio and the 06–10 queue. No measurements from Maxwell are distributed.

## Question

How much of the last-secondary-foil discrepancy remains when Maxwell and Elmer solve the same ER core with identical ring currents? How much changes when each field solution determines the parallel currents? The path from the circular return to the real ER profile and then to an actual PCB changes different physical features. Use experiment 08 as the circular control. Experiments 09 and 10 add routing, terminals and vias.

## Model

- 3D AC Magnetic with solid conductors, sinusoidal peak phasors and time-average heat. Copper uses 44,130,128.1 S/m at 100 °C. Displacement current and core loss are disabled. The gapless 3C95_simple model uses constant relative permeability 3000. There is no thermal feedback.
- Full 360° ER23/3.6/13 assembly centered at z = 0. Each yoke is 23.2 by 12.5 mm with 0.8 mm corners and extends from 1.6 to 3.6 mm in |z|. A 4 mm radius post and two separate side legs meet at the midplane. The leg window radius is 10.1 mm. The air box is ±120 mm on each axis, as in Maxwell 08. Elmer used a quarter cylinder of radius 120 mm and half-height 120 mm. The open-region shapes and discretizations differ.
- All eight unbroken annuli extend from 4.475 to 9.525 mm radius with 70 µm copper and 197 µm pitch. Only the core geometry changes from the 08 nominal device. The positive-Y cut sheets are coil terminals, with positive azimuth along −X. There are no lands, vias, leads, jumpers or terminal extensions.

| Stack | Series primary | Secondary turn 1 | Secondary turn 2 |
| --- | --- | --- | --- |
| X01 | L01–L04 | L05 ∥ L07 | L06 ∥ L08 |
| X02 | L01–L04 | L08 ∥ L10 | L09 ∥ L11 |

The two secondary turns are in series. Each primary ring carries +1 A peak. The two paths in each secondary turn sum to −2 A peak. The eight sources use one solid branch each. Their currents are solved separately from the winding group branch-count setting.

## Four nominal solves

1. **FIX** uses excitation.json, identical to the Phase 2A and Maxwell 08 peak phasors. Every ring is driven independently. This experiment permits unequal voltages on the two paths of a parallel turn. It compares the fields at a common current distribution.
2. **FREE** computes equal-voltage sharing from the eight-source Maxwell Matrix1 measured on FIX. A new Maxwell project applies those phasors, adapts its own mesh, integrates the signed cut currents and native loss of each foil, and extracts a new Matrix1. This implements ideal links by linear network reduction and a second field solve. It does not model an external circuit or the impedance of a PCB interconnect.
3. **FREE2** runs only if the FREE matrix would shift a commanded branch by more than 5 mA peak or the differential voltage of either parallel turn exceeds 100 µV. The corrected phasors come from FREE. A second failure remains REVIEW. Keep both attempts. Never interpret the initial failed replay as a converged sharing result.

For peak current vector i, use Z = R + jωL, with R in Ω and L in H. Let B have columns e5 − e7 and e6 − e8 using one-based occupied positions. Starting with equal currents in each pair, solve (Bᵀ Z B)u = −Bᵀ Z i₀ and set i = i₀ + Bu. The two loop voltages then vanish. Reducing the matrix for unit primary and unit secondary drives gives the full two-port matrix, including both off-diagonal entries. P and S are algebraic unit drives for this reduction. The launcher only measures opposing-drive foil heat. The current split is calculated solely from Maxwell. No Studio or Elmer target loss enters the solve.

## Mesh and confidence

The default reproduces the 08 interior length request of 0.50 mm, 12 adaptive passes, 15% refinement, 0.2% energy target and zero requested loss weight. Matrix1 is requested at the final pass. An empty observed weight means AEDT did not expose it. Reported target agreement is distinct from numerical convergence.

**RUN_REFINED.py** is optional. It keeps the same passes, reduces the interior length to 0.35 mm and requests three layers in 30 µm at each of 16 broad foil faces with a 0.25 mm surface length. It verifies the face assignments. Inspect Mesh Feedback for actual layer coverage. The requested operation does not guarantee six elements through the copper. Results go to runs/refined. Run after the base case so mesh_changes.csv can find the matching data. Compare FIX first, looking for less than 1% movement of each foil and the total. In FREE the matrix and the drive can both change. Mesh settings and energy convergence alone cannot certify local loss accuracy.

READ indicates successful extraction and the listed consistency checks. It does not establish 5% agreement. REVIEW preserves measured data and suppresses grading. The checks use these engineering thresholds.

- A single common phase rotation aligns all eight cut currents to the source convention. The largest permitted residual is 20 mA peak. Each signed raw phasor is retained. Individual signs are never flipped.
- Foil sum and native SolidLoss must agree within 0.1%. The last two total-loss steps must each be within 0.5%, with the final pass within 0.01% of LastAdaptive. Matrix input power ½ Re(iᴴZi) must agree with native power within 1%.
- The raw and reduced matrices are checked for finite data, passivity and reciprocity. Transpose differences are limited to 0.1% of the geometric mean of the corresponding diagonal terms. Invalid or missing electrical data block dependent replay.
- At |y| > 6.25 mm the foil lies beyond the yoke footprint. On each uncut conductor, temporary non-model volumes independently integrate both exposed strips and the center using |J|²/(2σ). Regional closure and the independent whole-foil power comparison use 1%. North–south asymmetry uses 5% of exposed power. A regional issue alone permits a matrix replay but leaves that measurement ungraded. Missing fields are never filled from reference data.

## Reading the output

Start with X01 L08 and X02 L11. Also inspect X02 L08 for its large absolute loss. Values below are frozen predictions in mW. They are not Maxwell measurements.

| Region | Elmer FIX | Studio FIX | Elmer free | Studio free |
| --- | ---: | ---: | ---: | ---: |
| X01 L08 | 0.3053 | 0.2810 | 0.3448 | 0.2799 |
| X02 L11 | 0.4192 | 0.3360 | 0.5019 | 0.3335 |

The Phase 2B Elmer grid D and Studio v7.30.0 Fine predictions are stored in references.json. Elmer's exposed share uses re-integrated volume fields. Check the absolute mW difference as well as the percentage for small foils. The full raw data stay in per-project folders.

| File in reports.zip | Interpretation |
| --- | --- |
| overview.txt, status.csv | Summary, attempted steps and diagnostics |
| losses.csv | Foils, primary, secondary and total, with both reference errors |
| currents.csv | Command, raw and aligned cut currents, implied sharing and references |
| regions.csv | Heat on both sides of the yoke edge and exposed fraction |
| raw_matrix.csv, matrices.csv | Eight-ring and reduced R and L, including opposing inductance |
| quality.csv, convergence.csv | Checks, requested pass count, observed weight, adaptive history |
| mesh_changes.csv | Refined run compared to saved base reads when available |
| Individual job JSON files | Numeric measurement, drive and check records |

Signed comparison error is 100 × (Maxwell / reference − 1). The ±5% screens use the respective Elmer or Studio denominator. The earlier Phase 2B report used Studio / Elmer. Differences in exposed fraction are percentage points. The native 8×8 impedance is ordered by occupied foil. Under both drives, its reduced matrix refers to the ideal two-port network. Only a FREE replay passing the voltage and current checks directly tests that network's opposing-drive foil losses.

## Recovery and offline verification

- STOP.txt acts between solves. A per-folder lock prevents overlapping ER23 launchers in the same copy. It cannot coordinate with PM06 or a second copy. Keep one dedicated session and do not change the active project during a run.
- BUILD_ONLY.py creates two unsolved FIX previews under runs/preview. It leaves them open. Close the previews after inspection. The normal launcher creates fresh projects.
- The launcher rechecks stored data and skips matching completed reads, including REVIEW. An exception pauses the queue. Check the generated run.log, queue.log and AEDT Message Manager. A failed save is left open for recovery. For an extraction failure, open the original project and activate its design, then run READ_ACTIVE.py. This requires the kit's saved solve marker and never initiates Analyze. Resume the original launcher afterward. For a fresh full repeat, extract a new copy into a different directory.
- The offline tests use synthetic data, including a simulated desktop, plus geometry and circuit checks. Live AEDT validation still requires a licensed desktop. There are no solver binaries in the ZIP.
