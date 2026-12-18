# 10 · PM_FWX_01 foil thickness experiment

**Run THICKNESS first.** It tests how through-thickness resolution affects the end foils while keeping the original solver setup. The independent LOSS_CONTROL run tests how Maxwell distributes adaptive refinement at a mixed setting of 0.5. Both start from the same solved original.

## Run in Maxwell 3D 2026 R1

1. Put `10_refine_foil_thickness.py`, `02_read_foil_results_retry.py` and `09_check_foil_diffusion.py` together in a short, writable folder such as `C:\PM10`. Keep the matching `01_build_foil_circuit.py` in the original project's folder or beside 10. The legacy core check reads 01 as text. Never run 01 for this test.
2. Save your existing refined project, including the `Foil_Circuit` design. Select `Foils_188a98455a86` in the original. Confirm Global coordinates, mm, 500 kHz and the S1 drive at 1 A peak. The script checks the original LastAdaptive SolidLoss against **3.211801594 mW** within 0.00001 mW to distinguish the two pass-16 projects. Keep your earlier results.
3. Use **Tools > Run Script** and select 10. Let it finish with the copy active. Default operation includes mesh generation, a fresh solve and both exports. Allow space for a new solution and about 125 MB for 09. The existing pass limits still apply and the new initial mesh can increase memory and runtime.
4. Open `experiment.txt` in the new `PM10_*` folder next to 10. The folder contains an archive of the source without results, a fresh AEDT project, reader outputs and any available mesh exports. The original remains open. Activate the original again before launching another experiment.

To inspect the mesh before committing to a solve, set `MESH_ONLY = True` at the top of 10. Use the preview copy's volume mesh plot if LastAdaptive is unavailable. After inspection you can analyze Setup1 directly on that copy and run 02 retry and 09 there using a fresh reader directory with the matching 01. Running 10 again with its defaults starts another fresh copy.

## Verify the actual mesh

The script creates a skin-depth mesh operation on the two broad faces of each of Foil_L01 and Foil_L11. It resolves face IDs on the restored geometry and checks assignment readback. L01 spans z = 1.970 to 2.040 mm and L11 spans 0 to 0.070 mm. Both have radii of 4.475 to 9.525 mm. The rims, terminal sheets and other foils receive no new operation.

The 35 µm input is the full seeding distance **per face**. Three graded layers from each side nominally meet at the midplane. The Ansys grading example implies approximately 5, 10 and 20 µm inward from each face. The electromagnetic skin depth at 500 kHz and 44.13 MS/m is about 107 µm. Using that physical depth on both faces would overshoot this 70 µm foil.

The operation uses a 3.81 mm surface triangle limit, the documented default of 20% of the 19.05 mm face span. The existing CAD surface approximation stays in place. There is no surface element count cap that could terminate depth seeding early. Lateral triangulation and adaptive refinement can still change. Ansys excludes seeded regions and close neighbors from solution adaptation. Edges can have incomplete layers.

- Open **Field Overlays > Mesh Plots** on the copy. Prefer `PM10_XZ` on the vertical y = 0 plane. `PM10_Sections` uses the existing vertical winding sheets on +Y as a second view. When available, the PNG and AEDTPLT exports are saved beside the report. An edge-on PNG can look empty. Use the native plot for zooming.
- If your build rejects the surface plots, use `PM10_Volumes` or select both end foils and choose **Maxwell > Fields > Plot Mesh** for Setup1. Show the interior and use **View > Clipping > Clip Plane** through the origin with normal (0, 1, 0). Look along Y.
- Inspect **both foils** near r = 5, 7 and 9 mm and near both rims. Look for about six bands through the thickness. Count bands between successive depth levels, ignoring diagonal tetrahedron edges. Record where layers merge or disappear. A picture of the top surface and the total tetrahedron count cannot establish this.
- Cross-check **Modeler > Model Analysis > Show Analysis Dialog > View Mesh Feedback** on each body. Inspect the success by area for each of the three requested layers from the faces. Retain screenshots. If the layers collapsed in the area of interest, mark the comparison inconclusive.

## What LossAdaptiveCtrl does

The original [foil setup generator](../../planar_magnetics_foil_validation.py#L74) requests `"LossAdaptiveCtrl:=", "0"` in `AnalysisSetup.InsertSetup`. A saved project may have changed since generation. This Maxwell 3D AC Magnetic T-Ω setting changes how the solver prioritizes elements for refinement. The stopping tolerance, pass limits, percentage refined per pass and explicit layer count are separate settings.

| Value | Refinement criterion | Use here |
| --- | --- | --- |
| 0 | Energy error | Original builder request. Low energy error alone cannot establish copper loss convergence. |
| 0.5 | Mixed energy and eddy-current loss | Ansys 2026 R1 documented default. Use for an independent sensitivity test. |
| 1 | Power loss only | Can require more passes and reduce energy accuracy. Avoid for this comparison of losses and inductance. |

THICKNESS issues no setup edits. It logs exposed control values on the source and copy and checks them across the run. A single text record in a saved project is logged separately as a hint. An UNKNOWN entry means the live property could not be read. Never infer the active weight from the builder or from the energy convergence table.

For the optional follow-up, activate the **original** again, set `MODE = "LOSS_CONTROL"` and `MESH_ONLY = False`, then run 10. It creates another copy without the new layer seed. It writes only the exposed Loss Adaptive Control property and checks the returned value before meshing, before solving and after solving. It stops on a hidden, rejected or unchanged setting, or if the source already reads 0.5. The script never toggles desktop options or rebuilds Setup1. For a hidden control check **Tools > Options > General Options > Desktop Configuration > Beta Options > Maxwell 3D AC Magnetic Solution Refinement Control**, then inspect **Setup1 > Solver**. A visible slider may still be unavailable through the scripting interface.

## Evaluate the result

Compare `foil_measurements.csv` and `foil_readback.log` from 02 with the prior run. Inspect `foil_09_*/diffusion_check.txt` from 09. Its first REVIEW line compares the new J profiles with the old 03/08 data, so a change is expected. Investigate any other warnings, including reversed phasor signs. Plot export failures are logged separately and do not suppress either reader.

| Baseline foil | 02 native loss (µW) | 09 J depth (µW) | 09 Br depth (µW) | 09 complex depth error | abs(D) |
| --- | ---: | ---: | ---: | ---: | ---: |
| L01 | 1131.429 | 1.220 | 11.124 | 70.70% | 0.043 |
| L11 | 1131.505 | 1.470 | 11.119 | 69.47% | 0.039 |
| L02 | 166.044 | 0.313 | 1.605 | 73.68% | 0.190 |
| L06 | 49.100 | 0.100 | 0.015 | 108.20% | 0.255 |

An end-foil J depth that moves toward the **new** Br estimate, with lower profile error and weak diffusion ratio closer to 1 + 0j, supports a local resolution or field recovery issue. Examine L02 and L06 for wider changes in the solve. Also check the Bz sheet and rim residuals. The 09 values are diagnostics from sampled angular means. Never add them to native 02 losses. If the discrepancy persists after visual confirmation, investigate field recovery and sampling before changing Studio's physics.

If a reader fails, keep the solved copy. Use a fresh writable directory with the matching 01 and the affected reader and run that reader on the solved copy. The original CSV remains untouched.

## References and offline tests

- Ansys Maxwell 2026 R1 [AC Magnetic solver settings](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Maxwell/ACMagneticSolverSettings.htm) and [InsertSetup](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/InsertSetupMaxwell.htm)
- [Face seeding, adaptive exclusions and Mesh Feedback](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Mesh/AssigningSkinDepthBasedMeshRefinementonObjectFaces.htm) and [graded spacing](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/HFSS/SkinDepthBasedMeshRefinement.htm)
- [AssignSkinDepthOp](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/AssignSkinDepthOp.htm) and [mesh plots](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/ReportsandPostProc/PlottingtheMesh.htm)

Repository test command from this directory is `python -B test_refinement.py` with CPython 3. The tests mock AEDT and export results. Actual layer placement, solver behavior and rendering require a live Maxwell run.
