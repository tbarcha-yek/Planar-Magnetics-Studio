# PM_FWX_01 · AC Magnetic A-Phi · AEDT 2026 R1.4

**If you already ran C1, go straight to 09 for C2.** Each builder creates a new project and a fresh layout database. You start the solve. Keep the previous projects and their layout databases intact.

## C2R · Check unequal terminal footprints before solving

If C2 shows unequal terminal patches, run **`10_build_C2R_swap.py`** with **Tools → Run Script**. This standalone script creates `PM_C2R_Swap_OpenP1` in a separate project. It keeps the C2 copper, pin names and positions fixed and swaps the S1 source and reference. P1 stays open.

1. Open **Maxwell 3D → Boundary Display (Solver View)**. Maxwell generates the initial mesh if needed. Skip Analyze and the exporter for this check.
2. Show the two individual terminals on `PM_S1_Caps`. Compare the same top view in both projects with +X to the right. Use pin names and positions to identify the terminals, since colors can change.

| Physical site | C2 | C2R |
| --- | --- | --- |
| Left, V009 | `OUT_01_ref` | `OUT_01` |
| Right, V007 | `IN_01` | `IN_01_ref` |

If the small patch moves from V007 to V009, it follows the source role. If it stays on V007, investigate local geometry and meshing. The highlights show initial assignments. Current density and loss require a field solution.

## C2P · Compare individual pins with the single-pin groups in C2

Run **`11_build_C2P_pins.py`** from a writable folder using **Tools → Run Script**. This standalone script creates a new `PM_C2P_Pins_OpenP1` project. Each S1 circuit-port terminal connects directly to a cap pin. The build log in `runs\C2P_*\run_log.txt` records the pin and layer checks.

Use **09 (C2)** as the baseline. Both cases keep P1 open, all 36 vias, both copper caps, a 1 A peak source at 0° on V007 and an Ideal Ground reference on V009. Leave the direction unchanged.

Open **Maxwell 3D → Boundary Display (Solver View)** and show the two individual S1 terminals. Compare both footprints with C2 from +Z with +X to the right. Record whether the small patch on V007 or the larger patch on V009 changes when the pin groups are removed. This check needs only the initial mesh. Keep a side view as well to distinguish a contact on the curved rim from a contact on the top face.

### Export a saved C2P solution

For a loss diagnostic, use the original C2P drive and save the completed **Setup1** solution. If C2P is already solving, let it finish. You can download [12_export_C2P.py](12_export_C2P.py) on its own and use the existing solution.

1. Activate `PM_C2P_Pins_OpenP1`. Use Global coordinates and mm. Clear the Fields Calculator stack.
2. Use **Tools → Run Script** to run **`12_export_C2P.py`** from a writable folder. It reads the saved 500 kHz fields and checks the individual `T1` and `T1_Ref` reports. It creates and removes temporary non-model boxes and calculator expressions without starting a solve or saving the project.
3. Open `runs\export_C2P_*\summary.txt` beside the script. The PCB row excludes the caps. Compare PCB plus both caps with native Solid Loss and terminal power. Review any CHECK entries in the summary and `run_log.txt`. Keep `board_boxes.csv` and the convergence table for comparison.

Script 03 handles the earlier designs. Use script 12 for C2P only. If the contacts cover the rims, interpret the results as a test of that feed geometry.

### Check S1 current continuity in a saved C2P solution

Run [13_check_C2P_currents.py](13_check_C2P_currents.py) by itself from a writable folder with **Tools → Run Script**. Use the saved, unmodified `PM_C2P_Pins_OpenP1` design with Setup1 at 500 kHz, displacement current off and the original 1 A peak S1 drive. Select Global coordinates and mm. Finish any Fields Calculator work first because the script clears the stack. It creates and removes temporary non-model sections, volumes and expressions. It does not solve or save the design. No via CSV or script 12 output is needed.

Read `runs\check_C2P_*\currents.txt` beside the script. Compare complex currents using the same direction for every barrel.

- **Via cuts.** The sheet samples the midpoint of each of the first two gaps. The slab averages over the central 80 µm. With downward current positive, V009 should sum to approximately −1 A on both cuts. Its first foil connection is L03. All 12 S1 vias together should sum to approximately zero on each cut.
- **Foil cuts.** At Y = 0, the three foils in each turn should carry about +1 A in total using the reported directions. Compare left and right separately.
- **Loss.** The four spatial windows partition the `L01_S1_2` strip from script 12. The two caps are reported separately.

Review `measurements.csv` for signed components and bounds and `run_log.txt` for unavailable readings. The 0.02 A and 2% flags are screening thresholds. All measurements use the same saved field, so agreement alone cannot establish mesh convergence.

### Compare the C2P voltage drive with the 1 A run

Run [14_check_C2P_voltage.py](14_check_C2P_voltage.py) on the saved `PM_C2P_Pins_OpenP1` solution with S1 at **1 V, 0°**, P1 open, displacement current off and Setup1 at 500 kHz. Keep the original geometry and direction. The 1 A run used Ideal Ground. The checker records the negative terminal setting and flags Floating as a second change.

Select Global coordinates and mm. Finish any Fields Calculator work first because this script clears the stack. Use **Tools → Run Script** from a writable folder. It creates and removes temporary integration objects and expressions without solving or saving the design.

Open `runs\check_C2P_1V_*\voltage.txt` beside the script. It reports the measured terminal phasors, input impedance and raw Solid Loss. To compare with the 1 A peak case, it divides the field currents by the complex T1 current and the losses by its squared magnitude in amperes. The earlier 1 A readings are fixed references for this fixture. Check the convergence table separately. The loss equivalent includes the board and both caps.

Use `measurements.csv` for raw and normalized samples and `run_log.txt` for missing data. Scripts 12 and 13 require the original current drive. Script 14 runs on its own.

## C2 · Two short copper caps on the secondary

Use **Tools → Run Script** in AEDT 2026 R1.4 with Maxwell 3D and HFSS 3D Layout available. Extract the whole ZIP into a new short writable folder such as `C:\FWX\caps`. Keep the helpers together, including `_layout.inc`.

1. Run **`09_build_C2_caps.py`**. Look for `PM_C2_Caps_OpenP1` and the new `runs\C2_*\run_log.txt`. P1 retains its copper, with no caps, excitation or reference. S1 has one `PM_W02` proxy, **1 A peak total at 0°** with an ideal ground return. Verify global displacement current off, PM_OuterFlux, insulating ferrite and **Setup1** at 500 kHz. Use Solve Fields Only with 4–7 passes, 20% refinement and a 1% energy target. Skip Matrix1.
2. Use **Show Layout** to inspect L01 and `PM_S1_Caps`. The two solid copper discs should sit directly on the four lands at each end. The middle cluster V008 remains uncovered. All 36 holes stop at the PCB surfaces. The caps cover the openings from above and leave the bores inside the PCB hollow.
3. Right-click **Setup1 → Generate Mesh**. Check for errors and skipped pads. In **Maxwell 3D → [Boundary Display (Solver View)](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Modeler/VisualizationforLayoutComponentsinHFSS3D.htm)**, show the two individual terminal assignments. Look at both the top and side views. The intended assignment is one broad circular area on each cap top. **Stop before Analyze** if a terminal is tiny, offset, on a sidewall or at the PCB surface, if a bore passes through a cap, or if either cap is disconnected. Save the two views and the build log in that case.
4. Once the checks pass, analyze **Setup1**, save the project, clear the Fields Calculator stack and run **`03_export_active.py` from this same kit**. Open `runs\export_*\summary.txt`. Keep the convergence table, `board_boxes.csv` and `run_log.txt`. Keep `PM_Windings.aedb` with the project.

| S1 terminal suffix | Via cluster | Global center (X, Y) in mm | Top Z in mm |
| --- | --- | --- | --- |
| `PM_W02_IN_01` | V007 | (+2.581950, 10.745890) | 2.140 |
| `PM_W02_OUT_01_ref` | V009 | (−2.581950, 10.745890) | 2.140 |

In C2, `01` labels one centered pad covering the cluster. Each hole-free pad on the extra signal layer forms a **1.955 mm diameter × 0.100 mm high** cap and serves as the layout pin. The cap uses the same 100 °C copper conductivity as the board (44.1301281 MS/m). This is a copper contact experiment. A real solder joint may have a different shape and conductivity. The EDB pad size alone cannot confirm the meshed terminal area.

**Compare C2 with C1 using the PCB row.** The 70 PCB boxes end at z = 2.040 mm. Separate integrations from z = 2.040 to 2.140 mm give IN and OUT cap losses. The exporter checks their sum against the full cap layer and compares **PCB + caps** to native Solid Loss and terminal power. Review any CHECK entries and the last few loss values by pass. Good power balance and energy convergence alone do not establish loss convergence.

C2 changes both the contact area and the physical connection between the four lands at each end. The OUT cap in particular ties the four V009 lands together on top. Changes in measured PCB heat can reflect that new path as well as redistribution at the feed. Use **Export Via Current** on V007, V008 and V009 to investigate any remaining imbalance.

## Quick test of the terminal connections

Use **Tools → Run Script** in AEDT 2026 R1.4. Extract the whole ZIP into a new short writable folder such as `C:\FWX\screen`. Leave all helpers together, including `_layout.inc`. Run one case at a time.

| Order | Script | Design | Primary | Secondary contacts at each end |
| --- | --- | --- | --- | --- |
| 1 | `05_build_C4_open.py` | `PM_C4_OpenP1` | No port, reference or pin groups | Original four, 01–04 |
| 2 | `06_build_C1_single.py` | `PM_C1_OpenP1` | Same open primary as C4 | Only 01 on IN and 01 on OUT |
| 3 | `09_build_C2_caps.py` | `PM_C2_Caps_OpenP1` | Same open primary as C4 | One solid centered copper cap per end |
| Optional control | `07_build_C0_control.py` | `PM_C0_Grouped` | Original two four-pin groups, 0 A and ideal ground | Original four, 01–04 |

All four setups use **Solve Fields Only**, 4–7 adaptive passes, 20% refinement per pass, a 1% energy target and one converged pass. They skip Matrix1. These limits reduce expected work and do not guarantee completion time or loss convergence. The original 01 and 02 launchers retain the full settings.

1. Run the builder. Check the new project's `run_log.txt`. In C4 and C1, **Excitations** should show one proxy for `PM_W02`. The P1 net and its 24 plated barrels must still be present. S1 uses 1 A peak at 0° and an ideal ground return. All cases use 500 kHz and copper conductivity 44.1301281 MS/m for 100 °C.
2. Check global displacement current OFF, the insulating ferrite threshold, `PM_OuterFlux` and **Setup1** settings above. Use [the layout checks below](#case-c-layout-and-mesh) for placement and **Generate Mesh**. Skip extra local refinement for these tests. Stop if any pad is skipped or placement or meshing fails.
3. Analyze **Setup1** and save. Keep its `PM_Windings.aedb` with the project. Record the last completed pass, tetrahedra and **Solutions → Loss → Solid Loss**. An interrupted run or a pass limit can leave usable diagnostic data without a converged solution.
4. With that design active and the Fields Calculator stack clear, run **`03_export_active.py`** from this kit. Open `runs\export_*\summary.txt` for P1, S1 and total PCB loss in mW, native loss and available terminal checks. Keep `board_boxes.csv`, `Setup1.conv` if available, and `run_log.txt` for details. Check the solution and any warnings before comparing. The standalone 04 reader is for the original C only.
5. For a barrel check, use **Maxwell 3D → Export Layout Field Data → [Export Via Current](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Maxwell/ExportViaCurrent.htm)** on Setup1 LastAdaptive, 500 kHz, A, threshold 0, mm. Save a separate JSON per case. Compare the four complex currents in V001 between L01 and L02, and V006 between L09 and L10. Local eddy currents can remain after removing the P1 port.

**Interpretation.** All 11 foil patterns, 36 plated barrels, 0.85 mm lands and the core stay fixed. C4 removes both P1 pin groups while preserving the S1 feed. C1 then removes only the extra S1 contact assignments. The remaining S1 copper can still share current. Compare C4 with C1 to isolate the secondary feed. Use C0 versus C4 to isolate primary grouping under the same adaptive settings. Different excitations can produce different meshes. The old Case C result used finer settings, so a comparison to that result alone is preliminary. Single-contact feeding changes local crowding. These tests diagnose the fixture and do not establish 5% agreement or a winding matrix.

## Locating loss around the two C1 contacts

With the saved `PM_C1_OpenP1` design active, select Global coordinates and mm, clear the Fields Calculator stack, and run [08_check_C1_contacts.py](08_check_C1_contacts.py) through **Tools → Run Script**. Keep it beside `03_export_active.py` in the extracted kit. It reads the saved 500 kHz fields without starting another solve or saving changes to the project.

Open `runs\contact_*\contacts.txt` in the folder shown in Message Manager. The report compares each active S1 contact with the corresponding unexcited 02 land. The 0.15, 0.30 and 0.60 mm squares overlap, so read each column separately. The error column checks whether the 0.30 mm square plus the independently integrated remainder reproduces the original strip loss. These windows include winding copper. Subtracting them would discard real losses. See `windows.csv` for all bounds and `run_log.txt` for setup checks.

## Original B and C matrix tests

For the original matrix comparison, run **B first**, then C. No screening run requires a prior B or C solve.

**Recovering from the D01/D02 or PM_Through message?** Extract this ZIP into a fresh folder and run **02_build_C_pads.py** there. This creates a new project and a new `PM_Windings.aedb`. Editing Matrix1 or running 03 cannot repair the old EDB. Look for **one continuous PM_Laminate** and **0.85 mm lands** in the new run log. Verify the [16 matrix contacts](#case-c-matrix-setup), then use **Setup1 → Generate Mesh** before Analyze. Preserve earlier projects. If B used the default outer condition, rerun 01 before using B for a quantitative comparison with this C.

| Step | Tools → Run Script | Design and purpose |
| --- | --- | --- |
| 1 | `01_build_B_boundary.py` | `PM_B_Wall_R2` uses four 9.78 mm copper leads ending on the vacuum wall. Compare A-Phi with T-Omega R2. |
| 2 | `02_build_C_pads.py` | `PM_C_Pads` uses a layout component with contacts directly on the PCB. Compare with B to investigate the fixture. |
| After **each** solve | `03_export_active.py` | Read the active saved solution, check matrix power against integrated loss and write a compact `summary.txt`. |
| Optional, saved C | [04_check_C_saved.py](04_check_C_saved.py) | Inspect native reports after an interrupted solve or unexpected loss. Runs standalone. |

## Checking a saved Case C solution

1. Keep the saved `PM_C_Pads` design active and leave Setup1 unchanged. To compare with the field export, copy **only** `04_check_C_saved.py` into the matching `runs\export_*` folder beside `summary.txt` and `board_boxes.csv`. The diagnostic can also run by itself in any writable folder.
2. Choose **Tools → Run Script** and run that copy. The script reads existing reports without starting a solve, changing the project or using the Fields Calculator.
3. Open `native_check.txt` in the new `C_check_*` folder beside the script. Look for native Solid Loss, available pass history, the four-pin current sums and terminal power. `details.txt` records report values, units and unavailable quantities.

For this secondary-only drive, the four complex input currents should sum to approximately 0 A on P1 and 1 A peak on S1. Each return group should balance its input. Confirm the pass and frequency in **Solutions → Loss** before comparing with 03. Matching total losses check the export scale. Winding allocation, mesh convergence and the complete RL matrix still need separate checks. The sampled contact diagonals cannot replace a missing matrix.

## Original B and C run sequence

1. Extract the **whole ZIP** to a short writable directory, for example `C:\FWX\APhi`. Keep the helpers together, including `_layout.inc`. Use AEDT's embedded IronPython for the numbered launchers. No external Python packages are needed.
2. Run 01. The message window gives the path under `runs\B_*`. If AEDT cannot create the solution type, make a new, empty Maxwell 3D design, select **AC Magnetic → A-Phi**, leave it active and rerun 01. The script copies a blank A-Phi design into a fresh project when available. It never converts the original R2 project.
3. Check **Message Manager** and `run_log.txt`. Resolve any CHECK messages. Verify the terminals and Matrix1 below. In B confirm **P1_L02_L10_R2**, 0.16 mm on four broad P1 faces, both sides of L02 and L10. Validate, analyze **Setup1**, then save.
4. Leave the solved design active with **Global** coordinates and **mm** units. Finish any Fields Calculator work first, as the exporter clears its stack. Run 03. The output is under `runs\export_*\`. The exporter uses temporary non-model boxes and named expressions, removes them after use and does not save or re-solve the design.
5. Run 02, check C's layout as described below, validate and **generate the initial mesh**. After mesh checks pass, analyze **Setup1**, save and repeat step 4. Keep `PM_Windings.aedb` in its original `runs\C_*` project folder.

For each case, capture the **summary.txt** and **Convergence** table. If automatic matrix reporting is unavailable, also capture the two tables in **Setup1 → Solutions → Matrix → Matrix1** with row names and units. For a build or export error, capture the first AEDT error and the last lines of the corresponding `run_log.txt`. A partial export retains available results and flags missing checks.

## Before solving B or C

Both designs use 500 kHz and copper conductivity 44.1301281 MS/m at nominal 100 °C. The geometry already contains the 5 primary turns and 2 secondary turns with three parallel foils per secondary turn. Leave the current sources at **0°**, with **P1 at 0 A** and **S1 at 1 A peak**. The 0 A port constrains net primary current while allowing induced currents in copper. No jumper is used.

| Fixture | P1 signal (+X) | S1 signal (+X) | Returns (−X) |
| --- | --- | --- | --- |
| B | `pri`, P1 OUT | `sec`, S1 IN | `pri_ref`, `sec_ref` at 0 V |
| C | Proxy for `PM_W01`, positive terminal | Proxy for `PM_W02`, positive terminal | Both negative terminals set to Ideal Ground |

- Verify **AC Magnetic A-Phi**, global **displacement current off**, and Design Settings → Material Thresholds at 1e30 and 1 S/m. The builders preserve those settings because AEDT 2026.1.4 rejected the threshold write. With those values, the 0.2 S/m ferrite is treated as insulating. The T-Omega R2 setup used per-object flags with dielectric displacement off and copper flags on. The A-Phi option is global.
- Look for **PM_OuterFlux** on all six vacuum Region faces in both cases. This sets [A-Phi Flux Tangential](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/Maxwell/ACMagnetic_APhi_Boundaries.htm) to match the [T-Omega outer flux condition](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/Maxwell/ACMagneticBoundaries.htm). In B use Boundary Display → Solver View to verify that the four current and voltage excitations remain active on their individual lead caps on the +Z wall. Stop if any cap has lost its excitation.
- Check **Parameters → Matrix1 → RL** before solving. In B select `pri` and `sec` as Signal and their two references as Ground. In C use the individual pins below. An overall design validation can succeed even when Matrix1 is missing.
- Both setups request 5 to 15 passes, 30% refinement, 0.5% energy targets and two converged passes. Keep the saved **Setup1 : LastAdaptive** fields and original source values.

### Case C matrix setup

Edit the existing **Matrix1** or create it under **Parameters → Assign → Matrix**. The 2026.1.4 RL tab for this layout lists 16 contacts. Match the endings even if AEDT reorders the table. Check one box per row.

| Pin name ending | Signal | Ground |
| --- | --- | --- |
| `PM_W01_IN_01` through `PM_W01_IN_04` | Yes | No |
| `PM_W02_IN_01` through `PM_W02_IN_04` | Yes | No |
| `PM_W01_OUT_01_ref` through `PM_W01_OUT_04_ref` | No | Yes |
| `PM_W02_OUT_01_ref` through `PM_W02_OUT_04_ref` | No | Yes |

Count **eight signals and eight grounds**. The full first signal is typically `PM_PCB1_PM_W01_PM_Lands_PM_W01_IN_01`. The builder uses the actual proxy prefix. These EDB IN pins already match the +X polarity of B, including P1 OUT. Keep the two nominal proxy currents unchanged. Leave GC unused if allowed. Click OK, reopen Matrix1 to verify the selections, check placement and validate again. If AEDT rejects this selection or the terminal list differs, stop before solving and capture the Matrix window and message. Do not pick one pin per winding to force a smaller matrix.

### Case C layout and mesh

**If Maxwell reports a box from −1 to +1 mm on every axis**, the build treats it as an unavailable placement measurement. Verify the expected proxy ports (one in C4, C1 and C2, two in C and C0) and the EDB layer checks. The script never moves or rescales the layout from that reading.

1. In the layout component's **General** properties verify Global as the handle and target coordinate system, with zero position offset.
2. Right-click the component → **Show Layout**. Use **Object Attributes → Layer** to display L11 and L01. Snap to the lower face of L11 and the upper face of L01 in Global mm. Verify z = 0 and 2.04 mm respectively. Check that the apertures line up with the core.
3. If the copper is missing, misplaced or cannot be verified, **stop before Analyze**. Keep a screenshot of the component properties, excitation tree and the end of `run_log.txt`. The Maxwell validation message alone does not verify placement.
4. Right-click **Setup1 → [Generate Mesh](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Mesh/GenerateMeshwithoutSolving.htm)**. Check the new project in Message Manager. Stop if the dielectric is discontinuous, a pad is skipped, the layout fails validation or the mesh fails. Capture the first layout error and any warning immediately above it. Design validation alone can miss errors found by the layout mesher.

See the Ansys instructions for [layout visibility](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Modeler/VisualizationforLayoutComponentsinHFSS3D.htm) and [placement and snapping](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Modeler/EditingPlacementofLayoutComponent.htm).

C uses Maxwell 3D and **HFSS 3D Layout**. Maxwell performs the AC solve. The [overlapping stackup](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/HFSS3DLayout/Content/3DLayout/ElevationInOverlappingStackups.htm) requires continuous dielectric coverage even at copper elevations. One routed 2.040 mm laminate contains all 11 original 70 µm copper layers with 127 µm clear spacing. This removes nine 70 µm gaps in the old dielectric definition. The apertures, lossless dielectric with relative permittivity 3.4 and displacement setting are unchanged.

**C uses the Studio PCB artwork.** Each of the 36 plated barrels retains 0.50 mm OD, 0.43 mm ID and 35 µm walls. Its 0.85 mm regular pads on every copper level leave a 175 µm radial land outside the drill. Each of the four electrodes uses four 140 µm top contacts centered 0.3375 mm from their via axes. B and R2 have bare barrels outside their foil contours. Account for the extra lands in C when interpreting differences in losses and impedance.

The B face IDs do not exist on virtual layout copper. **C starts with adaptive meshing only.** For a refined C comparison, right-click the component → Edit Layout, add an HFSS setup for mesh controls, assign a length operation to P1 on L02 and L10 targeting 0.16 mm, save the layout and check the updated component and proxy drives in Maxwell. No separate HFSS solve is needed. Record mesh settings and check the change in P1 PCB loss after refinement. A B-to-C difference can include the lands, contact representation and mesh effects as well as removal of lead fields.

## Reading the original B and C matrix export

Case C expects an 8×8 RL result for the eight signal contacts. The exporter saves all 64 R and L pairs in `matrix_contacts.csv` before reducing them to a 2×2 winding matrix. It forms complex impedance at 500 kHz. For each unit winding drive it enforces equal voltage on the four input contacts of each winding and constrains their current sum to the commanded winding current. The returns are already grounded. This allows unequal complex pin currents. Missing, ambiguous or singular contact data trigger a diagnostic. Keep the full-precision tables with labels if automated readback fails.

- Signed R in mΩ and L in µH are reported in 11, 12, 21, 22 order. B includes the leads in its matrix. Compare board copper separately. Subtracting lead heat from a matrix entry cannot reproduce C.
- Copper power is the volume integral of the squared magnitude of peak J divided by twice the copper conductivity. B uses the named P1 and S1 solids and splits them at z = 2.04 mm. Both cases also integrate 70 disjoint board boxes to separate foil levels and through barrels. See `board_boxes.csv` for the bounds and powers. Use only the unchanged supplied geometry. Confirm the box method reproduces B's named solids before trusting C's split.
- At 1 A peak on S1, the expected total copper loss in mW is R22 in mΩ divided by two, assuming copper is the only real loss in the RL extraction. Compare with **whole** B and **PCB** C. The 2% accounting checks are independent of the 5% model target. Energy convergence alone does not demonstrate local loss convergence.
- Reported reference values below are transcribed from saved Maxwell results. They are never used to alter the geometry, excitation or computed loss.

| T-Omega | 11 | 12 | 21 | 22 |
| --- | ---: | ---: | ---: | ---: |
| R1 R (mΩ) | 53.850949 | −11.864530 | −11.864530 | 8.390056 |
| R2 R (mΩ) | 54.077804 | −11.952519 | −11.952519 | 8.434356 |
| R2 L (µH) | 193.777204 | −77.502723 | −77.502723 | 31.009816 |

| R2 copper (mW) | P1 | S1 | Total |
| --- | ---: | ---: | ---: |
| PCB | 1.036790 | 2.788085 | 3.824875 |
| External leads | 0.057192 | 0.335111 | 0.392303 |
| Whole | 1.093982 | 3.123195 | 4.217178 |

## Rebuilding and checks

From the repository root, use Python 3 to run `python maxwell_tests/aphi_2026/build_kit.py` and `python -m unittest discover -p "test_aphi*.py"`. The archive bundles the EDB helper subset of the adjacent pad-port export. The tests check the geometry, scripted calls and arithmetic offline. The first native AEDT build and solve remain to be verified.

Ansys 2026 R1 references include the [Maxwell Scripting Guide](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/PDFs/MaxwellScriptingGuide.pdf), [A-Phi RL matrix extraction](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/maxwell/3DACMagnetic_APhi_ParameterExtraction.htm) and [layout components and mesh operations](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/maxwell/TransientAPhi_3DLayout.htm).
