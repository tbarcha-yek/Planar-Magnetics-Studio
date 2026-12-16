# PM_FWX_01 · AC Magnetic A-Phi · AEDT 2026 R1.4

Run **B first**, then C. Each builder creates and validates a new project. You start the solve. Keep the original T-Omega R2 project as the reference.

**Retrying the AEDT 2026.1.4 Case C build** — Extract the updated ZIP into a fresh folder. Leave the incomplete C project unsolved. Run `02_build_C_pads.py` again. A previously validated B with the intended material thresholds can be kept.

| Step | Tools → Run Script | Design and purpose |
| --- | --- | --- |
| 1 | `01_build_B_boundary.py` | `PM_B_Wall_R2` uses four 9.78 mm copper leads ending on the vacuum wall. Compare A-Phi with T-Omega R2. |
| 2 | `02_build_C_pads.py` | `PM_C_Pads` uses a layout component with contacts directly on the PCB. Compare with B to investigate the fixture. |
| After **each** solve | `03_export_active.py` | Read the active saved solution, check matrix power against integrated loss and write a compact `summary.txt`. |

## Run sequence

1. Extract the **whole ZIP** to a short writable directory, for example `C:\FWX\APhi`. Keep the helpers together, including `_layout.inc`. Use AEDT's embedded IronPython for the numbered launchers. No external Python packages are needed.
2. Run 01. The message window gives the path under `runs\B_*`. If AEDT cannot create the solution type, make a new, empty Maxwell 3D design, select **AC Magnetic → A-Phi**, leave it active and rerun 01. The script copies a blank A-Phi design into a fresh project when available. It never converts the original R2 project.
3. Check **Message Manager** and `run_log.txt`. Resolve any CHECK messages. Verify the terminals and Matrix1 below. In B confirm **P1_L02_L10_R2**, 0.16 mm on four broad P1 faces, both sides of L02 and L10. Validate, analyze **Setup1**, then save.
4. Leave the solved design active with **Global** coordinates and **mm** units. Finish any Fields Calculator work first, as the exporter clears its stack. Run 03. The output is under `runs\export_*\`. The exporter uses temporary non-model boxes and named expressions, removes them after use and does not save or re-solve the design.
5. Run 02, check C's layout as described below, validate, analyze **Setup1**, save and repeat step 4. Keep `PM_Windings.aedb` in its original `runs\C_*` project folder.

For each case, capture the **summary.txt** and **Convergence** table. If automatic matrix reporting is unavailable, also capture the two tables in **Setup1 → Solutions → Matrix → Matrix1** with row names and units. For a build or export error, capture the first AEDT error and the last lines of the corresponding `run_log.txt`. A partial export retains available results and flags missing checks.

## Before solving

Both designs use 500 kHz and copper conductivity 44.1301281 MS/m at nominal 100 °C. The geometry already contains the 5 primary turns and 2 secondary turns with three parallel foils per secondary turn. Leave the current sources at **0°**, with **P1 at 0 A** and **S1 at 1 A peak**. The 0 A port constrains net primary current while allowing induced currents in copper. No jumper is used.

| Fixture | P1 signal (+X) | S1 signal (+X) | Returns (−X) |
| --- | --- | --- | --- |
| B | `pri`, P1 OUT | `sec`, S1 IN | `pri_ref`, `sec_ref` at 0 V |
| C | Proxy for `PM_W01`, positive terminal | Proxy for `PM_W02`, positive terminal | Both negative terminals set to Ideal Ground |

- Verify **AC Magnetic A-Phi**, global **displacement current off**, and Design Settings → Material Thresholds at 1e30 and 1 S/m. The builders preserve those settings because AEDT 2026.1.4 rejected the threshold write. With those values, the 0.2 S/m ferrite is treated as insulating. The T-Omega R2 setup used per-object flags with dielectric displacement off and copper flags on. The A-Phi option is global.
- Check **Parameters → Matrix1 → RL** before solving. Select the two signals in P1 then S1 order, one copy of each path. Ground the matching two returns. In C use the imported positive and negative terminal names, usually ending in `_Pos` and `_Neg`. Exact expected names appear in the log. Leave GC empty. If assignment fails, use **Parameters → Assign → Matrix** to create or correct Matrix1 and validate again.
- Both setups request 5 to 15 passes, 30% refinement, 0.5% energy targets and two converged passes. Keep the saved **Setup1 : LastAdaptive** fields and original source values.

### Case C layout and mesh

**If Maxwell reports a box from −1 to +1 mm on every axis**, the build treats it as an unavailable placement measurement. Both imported ports must still be present and the EDB layer checks must pass. The script never moves or rescales the layout from that reading.

1. In the layout component's **General** properties verify Global as the handle and target coordinate system, with zero position offset.
2. Right-click the component → **Show Layout**. Use **Object Attributes → Layer** to display L11 and L01. Snap to the lower face of L11 and the upper face of L01 in Global mm. Verify z = 0 and 2.04 mm respectively. Check that the apertures line up with the core.
3. If the copper is missing, misplaced or cannot be verified, **stop before Analyze**. Keep a screenshot of the component properties, excitation tree and the end of `run_log.txt`. The Maxwell validation message alone does not verify placement.

See the Ansys instructions for [layout visibility](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Modeler/VisualizationforLayoutComponentsinHFSS3D.htm) and [placement and snapping](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Modeler/EditingPlacementofLayoutComponent.htm).

C uses Maxwell 3D and **HFSS 3D Layout**. Maxwell performs the AC solve. Confirm the component is centered in XY, L11 starts at z = 0 and L01 ends at z = 2.04 mm. Check all four contact groups, the core apertures and imported materials. Each electrode uses four 28 µm top contacts on the plated annuli. The 36 through barrels have 0.50 mm OD and 0.43 mm ID. The layout uses a lossless dielectric with the same relative permittivity of 3.4 and displacement off.

The B face IDs do not exist on virtual layout copper. **C starts with adaptive meshing only.** For a refined C comparison, right-click the component → Edit Layout, add an HFSS setup for mesh controls, assign a length operation to P1 on L02 and L10 targeting 0.16 mm, save the layout and check the updated component and proxy drives in Maxwell. No separate HFSS solve is needed. Record mesh settings and check the change in P1 PCB loss after refinement. A B-to-C difference can include contact representation and mesh effects as well as removal of lead fields.

## Reading the export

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
