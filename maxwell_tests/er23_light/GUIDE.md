# ER23 Light · X01 fixed-current mesh study

Start with **PREVIEW_R1.py** using Tools > Run Script in a dedicated licensed AEDT 2026 R1.4 session. Each PREVIEW script calls GenerateMesh and leaves the new project open for inspection. Each RUN script launches just one experiment and extracts its results. All files stay local. The runtime uses native IronPython and the bundled shared modules.

## What each experiment answers

| Test | Maximum length inside all eight foils | Depth operation | Selected faces | Controlled comparison |
| --- | --- | --- | ---: | --- |
| Original Phase 2B base | 0.50 mm | None | 0 | Existing X01_FIX result, optional |
| R1 | 0.35 mm | None | 0 | Base to R1 tests interior length |
| R2 | 0.50 mm | L04 | 2 | Base to R2 tests a local surface and depth operation |
| R3 | 0.50 mm | L03 and L04 | 4 | R2 to R3 adds the same operation on L03 |

The three trials are independent. R1 to R2 changes both controls, so it cannot isolate either effect. A base to R3 comparison measures the combined L03 and L04 operation. The targeted operation changes both the face triangle size and the requested layers. It cannot by itself establish that a loss change comes only from thickness discretization.

The old full refined experiment applied depth requests to all 16 broad faces with the tighter interior length. This kit includes no launcher for that job, X02 or the FREE cases. Fewer selected faces reduce the scope of the depth request. Maxwell may need to refine neighboring volumes to maintain a conforming mesh.

## Mesh preview and resource checks

1. Open a dedicated session, preserve any calculator work, and keep the solver, beta and resource settings consistent with the original base. Avoid simultaneous campaigns. Use **PREVIEW_R1.py**. Look under `runs/preview/R1` for status.csv and queue.log. The project subfolder holds case.json, setup.json, run.log and preview.json for a completed preview. If available, initial.ms contains the native mesh statistics.
2. Inspect the total tetrahedra after manual refinement, per-body distribution, elapsed meshing time and available memory. For R2 and R3, inspect Mesh Feedback on both broad faces of the selected rings and examine the stack near their inner rims, outer rims and mid-radius. If allocation or mesh size is already impractical before adaptation, stop here. A mesh-only preview cannot predict the direct solver's peak memory or wall time.
3. If GenerateMesh or mesh statistics export is unavailable, inspect the saved preview project in AEDT. Generate the initial mesh from Setup1 manually if needed. An unsuccessful preview does not start an analysis. Use the full RUN launcher to obtain comparable reports.
4. Close the preview project once inspected. **RUN_R1.py** starts a fresh project immediately. Each RUN script builds its own case to avoid carrying over a modified design or a changed mesh. Check the new profile during pass 1. The preview mesh count can differ from the solver's mesh. Native final.ms is requested after a completed solve. Each project is stored separately. Close a finished preview before the next study to free resources.
5. Review extraction and comparisons before repeating the process with **PREVIEW_R2.py** and **RUN_R2.py**, then **PREVIEW_R3.py** and **RUN_R3.py**. The scripts do not schedule each other. Keeping R1, R2 and R3 under a single extracted folder lets COMPARE.py combine them later.

For R2 and R3 the outer surfaces of each selected 70 µm ring are probed at two interior points on each side. The returned IDs must be distinct, belong to that ring and match the readback of RingDepth. The request is three layers in 30 µm per face, a nominal 10 µm interval between the two inward extents, and a maximum surface triangle length of 0.25 mm. RingDepth is a meshing request. The actual number of layers across the copper and their area coverage require inspection. RestrictElem is false. The API's NumMaxElem argument imposes no tetrahedron cap in that mode.

## Fixed physics

These are the Phase 2B ER23/3.6/13 full closed annuli, with no PCB leads, vias or pads. The eight 70 µm foils use 197 µm pitch, inner radius 4.475 mm and outer radius 9.525 mm. The air box extends to ±120 mm. The linear core has relative permeability 3000 and zero conductivity. Copper conductivity at 100 °C is 44.1301281 MS/m. Core losses and displacement current are off.

Excitation is 500 kHz. The four primary rings each carry +1 A peak. L05 and L07 form one secondary pair and L06 and L08 the other. The two complex currents of each pair sum to −2 A peak. Each ring is separately driven at the frozen X01_FIX phasor in excitation.json. The raw 8 by 8 Matrix1 is reduced to a two-port network with ideal parallel pairs. Its inferred equal-voltage currents are reported for diagnosis. The measured losses always use the original fixed currents.

Setup1 requests exactly 12 passes, 15% refinement, a 0.2% energy target, zero loss weighting and Matrix1 at the last pass. Blank weighting readback means the installed API did not expose a unique value. Keep the same AEDT configuration as the base. Inspect any CHECK messages in run.log.

## What to read

Each run writes into its own folder under `runs/R1`, `runs/R2` or `runs/R3`. Begin with overview.txt and status.csv. The compact reports.zip excludes design files and field dumps. Use the plain reports directly for review.

| File | Contents |
| --- | --- |
| quality.csv | Pass count, native power, closure, drift, current error, reciprocity, loss control and depth-face count |
| convergence.csv | Native total copper loss by adaptive pass and signed step change |
| losses.csv | Eight measured foils, P1, S1 and the sum of all eight foils, in mW |
| currents.csv | Command, signed cut current, common-phase-aligned current and ideal sharing |
| regions.csv | Independent whole-foil and split integrals for covered and exposed parts |
| raw_matrix.csv, matrices.csv | Raw 8 by 8 and reduced two-port AC resistance and inductance |
| mesh_changes.csv | Phase 2B compatible comparison with an accepted original base if present |
| comparisons.csv | Signed changes from the accepted base and, for R3, from an accepted R2 |

**READ** indicates the extraction and internal consistency checks passed. It does not certify local convergence. **REVIEW** preserves diagnostic values and suppresses comparison grading. The current check permits a single common phase rotation with at most 20 mA residual. Foil sum and native total must agree within 0.1%. The two most recent total-loss changes must each stay within 0.5%, and the last adaptive sample must match the final total within 0.01%. The matrix power check allows 1%. The reader also checks passivity, reciprocity, regional closure and north–south symmetry. Missing fields are never estimated from the references.

The Elmer and Studio columns are the archived Phase 2B grid D and Studio v7.30 Fine **closed-ring** predictions. They do not use routed PCB data. The 5% reference screen is independent of the mesh check. For mesh comparisons review the absolute mW changes as well as 100 × (new / earlier − 1). A blank percentage indicates an unavailable or zero denominator. The below_1pct flag tests each metric separately. Inspect all foils, especially L03 and L04, and the total. These controlled pairs alone cannot prove mesh independence.

## Optional base and later comparison

The full runs never require a previous project. To include original Phase 2B measurements, use a matching base reports.zip already on the same machine. The kit checks these locations in order.

1. The explicit file `runs/base/reports.zip` in this kit.
2. A unique adjacent `../er23_phase2b/runs/base/reports.zip` or `../PM2B/runs/base/reports.zip`.

If both neighbors exist, select one by placing its copy in the explicit location. Do not rename a refined or Light report to use as a base. Only the X01_FIX.json member is read in memory. The reader checks identity, settings, commands and quality again. A missing or rejected base leaves base comparisons empty, with a message in the log. No previous archive is edited.

**COMPARE.py** refreshes the local reports from saved results, including R2 to R3 if both were accepted. It writes a consolidated `runs/comparison.csv` without opening projects or invoking Maxwell. An empty table can mean the necessary pair is incomplete or ungraded. Check `runs/queue.log` and each profile's status.csv.

## Safe restart

- Place an empty STOP.txt beside the launchers before a new job or during project construction. Remove it when ready. It cannot interrupt a blocking GenerateMesh or Analyze call. Use AEDT's stop control for a job in progress and wait for the process to finish before relaunching.
- One operating system lock per kit prevents overlapping launches in that folder. It does not coordinate other folders, sessions or campaigns. A remaining ER23Light.lock file by itself does not imply an active process.
- Each run gets a unique project directory. A failed or interrupted attempt remains for inspection. A launch without a completed solve marker can create a new project. Check the old job first. The scripts never issue a second Analyze on a failed call. A hard interruption can leave a stale RUNNING status. Verify the actual state in AEDT.
- A completed READ or REVIEW is reused when running the same launcher again. Saved seconds measure the original build through the solved project save, before extraction. If readback failed after the solved marker was saved, activate that exact unchanged project and run **READ_ACTIVE.py**. This re-extracts without solving, closing or saving the project. Previews and unrelated projects are rejected. Keep each generated project, its companions and its case data in the original location.
- A separate clean copy of the kit can be used if a fresh solve of a completed trial is intentional. Close any files held in Excel before publication. For a locked report, check queue.log for a copy with a new name.
