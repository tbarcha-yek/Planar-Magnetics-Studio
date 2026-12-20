# Extreme-case validation · revision 4

Eight independent board designs, nine initial solves and 43 available drive combinations. Studio 7.30.0 preview predictions are frozen in `catalog.json`. No Maxwell measurements are bundled. Each case folder contains the matching Studio design (`studio.json`) and native geometry code. No previous project, PM15 kit, PyAEDT installation or Studio installation is needed to run the scripts in AEDT.

## Overnight queue

1. Extract the complete kit to a short writable location with space for nine saved field solutions. For an existing r1, r2 or r3 kit, wait until the previous script exits. Copy the matching `04_run_overnight.py`, `campaign.py` and `native.py` together into that kit, or extract the r4 update ZIP directly beside `01_build_next.py`. Keep `runs` and `settings.json`. Do not swap files during a solve.
2. In AEDT 2026 R1.4 choose **Tools → Run Script → 04_run_overnight.py** once. The script immediately starts the nine cases below in order. It builds, validates, analyzes Setup1, saves the solved project, reads the fields and matrices, and requests a normal close of each generated project. No manual Analyze or read steps are needed.
3. On a fresh run, look for `8/8 pending designs verified` in Message Manager. Confirm that X01 OPP reaches SOLVE in `status.csv` or Message Manager. Leave AEDT running with a license available, enough disk space and sleep disabled. Use a dedicated session. Keep the project selection, calculator and files undisturbed. Avoid opening reports in programs that lock files until the run ends.
4. In the morning open `runs/series_A/p12/overnight/overview.txt` for the default settings. Check `status.csv` for each stage and outcome and `overnight.log` for timestamps and errors. The script refreshes `reports.zip` after each case with the current overview, comparisons and available per-case numerical reports. Fields, AEDT projects, logs and raw JSON stay outside the ZIP. If reports.zip is locked, check Message Manager for an alternate reports_*.zip at the end. Inspect the reports before sharing.

The defaults are series A and 12 passes. Script 04 reads only `series` and `passes` from settings and always uses the nine screen drives. Each case gets one attempt per invocation. A handled build, solve, save or read error is recorded as ERROR and the queue advances. A modal prompt, hung solver, crash, exhausted disk or license interruption can still block unattended progress. The script cannot dismiss dialogs or force-stop a solver.

- **Resume** by running 04 again in the same folder. It skips the latest valid PASS and MISS reads, including those obtained manually, for this series and pass count. It rebuilds ERROR, REVIEW or unread drives in fresh folders. Previous projects and read folders are preserved. If only extraction failed, you can instead open the saved solved design and run 02 to retry the read without another solve.
- **Pause** by placing an empty `STOP.txt` beside the launcher. The current drive finishes first. Remove the file and rerun 04 to resume. The empty `overnight.lock` file can stay in place. The active lock releases on exit.
- **Start a fresh series** by changing `series` to a new identifier. For one 16-pass follow-up, use script 03 as described below. Setting 16 with script 04 starts a separate nine-drive queue.
- **Interpret the results** using the target and convergence checks below. FINISHED means the queue reached its end. Check all nine statuses before treating it as successful. If an aggregate file is locked or absent, the individual project and read folders remain the primary records.

## Recover from the revision 3 BUILD error

If all nine drives failed immediately with `TypeError: expected a character buffer object`, wait for the launcher to finish. Extract **PM_Extreme_Update_r4.zip** into the folder that contains `04_run_overnight.py` and accept the replacements. Rerun 04 with the same series and pass count. Leave the existing `runs` directory in place.

Revision 4 handles Windows line endings without mixing IronPython strings and byte literals. It checks each pending board's two input files before opening any Maxwell project, then verifies them again at build and read time. If an input fails, `status.csv` shows INPUTS and the affected file. Other boards can proceed. Check `overnight.log` for the traceback and the project's `run.log` for the last build step.

The case definitions, checksums, mesh settings, drive currents and predictions are unchanged. Offline tests simulate the AEDT calls. Confirm the first native solve before leaving the queue unattended.

## Changes in revision 3

- The launcher saves through a verified project handle. Solver errors reported after analysis still prevent grading. When it cannot confirm the solve or save, the launcher leaves the generated project open for recovery.
- Temporary Message Manager or log failures no longer interrupt a successful solve. Check the logs and Message Manager for warnings. A locked or unavailable output folder can still prevent saving data.
- Paths containing square brackets resume normally. The batch screen and status tables agree on failed runs. On resume, the ZIP regenerates missing numerical tables from the saved raw results. Previous read folders remain intact.
- X07 now checks the difference between input and return current against 2 mA at 0.1 A peak. If you already read X07 with r1 or r2, use 02 in the saved X07 design to apply the stricter check without re-solving. Old completed results keep their original return-current check until re-read.
- The drive vectors, projects to build, mesh settings, geometry and frozen Studio predictions match revision 2. The r3 changes were tested offline with simulated AEDT calls. Native AEDT execution is still required to confirm compatibility.

## Manual alternative

1. Extract the whole ZIP under a short writable path such as `C:\PM`. Keep the folder together. Open `START_HERE.html` locally for the layer maps and prediction table. Its selectors only change the displayed predictions.
2. In AEDT 2026 R1.4, use **Tools → Run Script** on `01_build_next.py`. This creates and validates a fresh Maxwell 3D project. The first design is **X01 OPP**. It has four primary turns at 1 A peak and two secondary turns at 2 A peak, 180° apart. Studio predicts **32.534 mW** including leads.
3. Check the geometry, winding directions, setup and any CHECK messages in the build log. Right-click **Setup1 → Analyze**, wait for completion and save. Keep the project in its original location.
4. With the solved design active, run `02_read_active.py`. The reader uses the saved fields. Finish any work in Fields Calculator first, as it clears the stack and uses temporary integration volumes and expressions. See Message Manager for the new read folder.
5. Repeat steps 2–4. The queue advances after a read with a measured total, including one flagged REVIEW. A second build before a read creates another independent copy of the same drive. Each read has its own folder. To retry the extraction, only repeat step 4.

The first two solves are a useful checkpoint. Both use opposing ampere-turns. Adding three blank slots changes the Studio projected inductance from 113.6 to 197.8 nH while terminal heat changes by only 1.65%. Inspect both quantities.

## What each comparison tests

| Runs | Case and drive | Question |
| --- | --- | --- |
| 1–2 | X01 OPP, X02 OPP | How does spacing between non-interleaved blocks affect leakage and heat? |
| 3–4 | X01 P, X03 P | Does a 0.60 mm center gap increase heat with S1 open as predicted? |
| 5–6 | X04 OPP, X08 OPP | With one secondary foil above and three below the primary, what changes when four vias per site become one? |
| 7 | X05 MIX | Are the four-winding mutual terms and heat partition consistent for two balanced pairs in quadrature? |
| 8 | X06 P | How well does the model transfer to EQ25 and N97? Core, material, conductor dimensions and lead geometry change together. |
| 9 | X07 P | How well does the model handle a 6-turn inductor with 105 µm copper and a 0.80 mm center gap at 0.1 A peak? |

For a single extra test, choose **X03 OPP**. Compare against X01 OPP. Studio predicts almost no change in balanced loss, despite the large open-secondary effect. This is a useful check on the fringing approximation.

## Select a case or increase the pass count

Only edit `settings.json`. Choose `case` and `drive`, then run **03_build_selected.py**, analyze, save and use **02_read_active.py**. The default selection for 03 is X01 P. Script 01 ignores those two keys and follows the queue. Script 02 uses the saved project manifest. Both builders use `series` and `passes`.

- Start with 12 passes. For a questionable result set `passes` to 16 and rebuild that case with 03. Compare the two summaries. Restore 12 for the original queue. Keep separate studies in separate series such as A and B. Use 1–12 uppercase letters, digits, underscores or hyphens.
- For a two-winding case, let n be primary turns divided by secondary turns. P = (1, 0), S = (0, 1), OPP = (1, −n), Q = (1, +jn) and AID = (1, +n) in peak amperes. P, S and OPP reconstruct real terminal R from heat. Q and AID test that reconstruction independently. The total Q prediction for this reciprocal model equals the P loss plus n² times the S loss. Individual winding losses can depend on the sign of the quadrature phase.
- X05 port order is P1, P2, S1, S2 with 2, 2, 1, 1 turns. Single drives P1, P2, S1 and S2 apply 1 A to that port. D12, D13, D14, D23, D24 and D34 apply +1 A to the first indexed port and opposing ampere-turns to the second. These ten drives reconstruct the 4×4 terminal R. MIX = (1, j, −2, −2j) and LOAD = (1, 1, −2, −2) are independent checks. X07 uses only P at 0.1 A.
- All usable reads in the same series and pass count contribute to the latest summary. Additional drives are optional. Use them to investigate a specific anomaly.

## Reading the results

Look under `runs/series_A/p12/<project>/read_*/` for the default run. The newest read contains a snapshot of the series.

| File | Use |
| --- | --- |
| overview.txt, screen.csv | Summary of completed and pending runs, worst target errors, pass drift and issues |
| paired.csv | Matched comparisons of total, PCB and lead heat and projected inductance. Each change is 100 × (test/base − 1). The last difference is Studio minus Maxwell in percentage points. Rows appear once both results are usable. |
| summary.txt, comparison.csv | This drive, signed current checks, heat, matrix entries, validation flags and any available reconstruction in the summary |
| all_comparisons.csv | Detailed metrics from the latest read of each drive in this series and pass count |
| solid_loss_by_pass.csv, native_matrix.csv | Adaptive copper-loss history and available terminal R in mΩ and L in µH |
| result.json, run.log | Raw readings, reference values, provenance and extraction details. Check the project-level run.log for build diagnostics too. |

**PASS** means terminal loss, each whole winding, summed PCB loss and every R and L entry are within 5% for this drive. Signed errors use 100 × (Studio − Maxwell) / |Maxwell|. Near zero the reader uses an absolute tolerance of one part per million of the relevant scale with a numerical floor. **MISS** identifies an out-of-tolerance target. **REVIEW** takes priority when data quality is uncertain. A single passing drive cannot establish agreement for the whole design.

Check REVIEW before changing the model. The reader checks signed currents after one common phase rotation, pass completeness, either of the final two SolidLoss changes over 0.5%, a final-pass discrepancy over 0.01%, power closure within 2%, reciprocity and passivity. Energy convergence alone can miss changes in copper heat. Verify controls marked CHECK manually, especially when AEDT cannot report the live loss refinement weight. Look for a separate REVIEW in the reconstructed matrix diagnostics. Their 2% consistency check compares independent meshes and does not change the single-drive grade.

Terminal and winding totals include external wall pins. Board heat includes PCB copper and vias. Lead losses, per-winding regional splits and drive projections are diagnostics. A projection is Iᴴ M I / |Iₐ|² for the requested peak vector and first driven port a. The opposing-drive L projection is sensitive to leakage and cancellation. It differs from a short-circuit inductance measurement. Inspect it even when the large individual L terms agree.

## Scope and setup

The project uses Maxwell 3D AC Magnetic T-Ω, 500 kHz, copper conductivity fixed at 44.1301281 MS/m for 100 °C, constant relative permeability (3C95 simplified 3000 or N97 simplified 2300), solid winding currents, displacement current off and core loss off. A zero-current winding remains conducting. Each drive has a separate adaptive mesh with fixed 12 or 16 passes, 15% refinement, 0.2% energy target, two converged passes requested and zero loss refinement weight requested. Matrix1 and saved fields support extraction. The Studio reference uses its standard plated solver with top-fed wall leads. The cases test linear copper loss and inductance. They do not establish saturation, thermal limits, insulation ratings, core dissipation or behavior beyond this frequency and temperature.

The kit has been tested offline with simulated AEDT calls. The first native build, solve and read are the AEDT compatibility check. If a script fails, keep the Message Manager error and project or read log. Do not edit frozen geometry or generated manifests to bypass an error.
