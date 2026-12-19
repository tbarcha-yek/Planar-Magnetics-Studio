# PM_FWX_01 · Maxwell experiments 11–15

[PM_FWX_01_11_15.zip](PM_FWX_01_11_15.zip) contains the complete AEDT kit. **Start with experiment 11 and the supplied settings.** Use AEDT 2026 R1 with Maxwell 2D, Maxwell 3D and, for the free ring circuits, Maxwell Circuit. The launchers run in AEDT's embedded IronPython. No pip install, Studio checkout, prior project or 10d results are needed.

## Updating an existing series

Revision r2 uses Studio 7.29.0. To continue a solved r1 series, back up the original kit, close any running scripts and extract the updated kit separately. Copy the new scripts, libraries, README and prediction tables into the original kit folder. Keep your own `settings.json`, the entire `runs` directory and the original project locations. Do not replace a case manifest. Open each saved project, activate its solved design and run the updated `16_read_active.py`. A comparison refresh requires no new field solve.

The reader checks r1 case identities against the archived predictions. New summaries, per-foil comparisons and the Studio matrix use current predictions for all drives. Existing read folders keep their original content. For a consistent series, use the same solver, mesh, material and adaptive settings for every drive.

In Q, use P1 = 1 A and S1 = +2.5j A peak. PCB heat and lead heat each include the imaginary off-diagonal of that region’s loss matrix. The terms cancel in the combined loss. Correcting that split alone leaves the terminal power and drive phases unchanged.

## First run

1. Extract the whole ZIP to a short writable path such as `C:\PM`. Keep the helper folders, JSON files and scripts together. Open AEDT. An empty session is fine.
2. Choose **Tools → Run Script → 11_build_air_RZ.py**. This creates a new project and validates the design. Check Message Manager for the path. A small stack near the axis is expected because the outer domain spans 240 mm in height. Zoom in on the eleven foils. Confirm **Maxwell 2D, AC Magnetic, Cylindrical about Z**, 500 kHz and 11 solid current windings. In this first case L02/04/06/08/10 each have 0 A net. The six odd layers have individual complex currents.
3. Inspect the initial mesh if desired. Right-click **Setup1 → Analyze** and save the project after the solve. No script starts a solve. A build with a validation error has no case.json and should be investigated before analysis.
4. With the saved Maxwell field design active in Global coordinates and mm, run **16_read_active.py**. Save Fields Calculator work first. Message Manager gives the path to **summary.txt**. Review **foils.csv**, **run.log**, the convergence table and the optional **six_slices.csv**. The initial target is **3.211329 mW total**, including **0.666352 mW in P1**. These are numerical predictions. Use the final native copper loss for comparison.
5. If currents and loss accounting check out, repeat steps 2–4 with **12_build_closed_RZ.py**. Its independent target is **3.100989 mW**, including **0.505917 mW in P1**. Review the two 2D cases before starting a costly 3D solve.

Keep the existing project and results in their generated folders. To repeat a run, launch the builder again. It creates a new project with a unique name. Script 16 always reads the active project's saved case manifest, even after you change settings.json. It writes a fresh read folder and never saves the project. Scripts 02, 03 and 09 in the ZIP are helper libraries from the earlier fixture. Running their old entry points directly selects the wrong design.

## What to run next

| Launcher | Question | Circuit |
|---|---|---|
| 11_build_air_RZ.py | Does the foil model agree in free space? | Fixed or free |
| 12_build_closed_RZ.py | Does a rotationally symmetric ferrite return change agreement? | Fixed or free |
| 13_build_closed_3D.py | Can 3D reproduce the closed control? | Free |
| 14_build_ER_3D.py | What changes with discrete ER legs and yokes? | Free |
| 15_build_PCB_3D.py | How much do the actual PCB, plated barrels, exits and wall leads contribute? | Native winding ports |
| 16_read_active.py | What did the saved solution produce? | Any of 11–15 |
| 17_probe_rings_3D.py | What do the angular orders and depth checks show? | Optional after 13 or 14 only |

Change only **settings.json** for new runs. Leave the reference files unchanged. Save as UTF-8.

```json
{
  "drive": "S",
  "mesh": "standard",
  "rz_split": "fixed",
  "series": "A"
}
```

- Start in **fixed** mode. The 11 individual complex currents come from the independent finite-element solution for that geometry and drive. This isolates field and heat calculations. Change **rz_split** to **free** and rerun 11 and 12 to test current sharing. Maxwell Circuit then connects eleven one-turn solid windings. A missing or incorrectly wired exported netlist stops the build. The 3D launchers choose their own circuit regardless of rz_split.
- Compare **standard** and **fine** at the same drive before claiming convergence. Save separate results for each. Run 13 after 12 free. Use 17 only if the extra field detail is needed, allowing roughly 150 MB per run. Then run 14 and 15. A 15 minus 14 difference also includes changed boundary conditions, terminal reference planes and current redistribution.
- For a matrix, run **S**, **P**, **OPP** and **Q** separately for the same geometry, mesh, mode and series. Analyze and run 16 on each. The last read lists the four source folders and writes **matrix.json** if the required currents and losses are available. Re-reading an earlier project makes its new output the most recent for that drive. Use a new **series** label for an independent set, especially after any manual change. Use 1–16 letters, digits, hyphens or underscores. The reader checks project identity and critical inputs. It cannot detect every manual edit.

## Excitations and reference values

All values use peak amperes, a common positive azimuthal sense and exp(+jωt). Operating frequency is 500 kHz. The 100 °C copper conductivity is fixed at 44,130,128.1 S/m. The five even foils form five series primary turns. The secondary is two series turns, with parallel groups L01/05/09 and L03/07/11. With S1 open, the parallel foils can still carry circulating currents.

| Drive | P1 | S1 | Independent air, mW | Independent closed, mW | Studio ER rings, mW | Studio PCB with leads, mW |
|---|---:|---:|---:|---:|---:|---:|
| S | 0 | 1 | 3.211329 | 3.100989 | 3.221973 | 4.211063 |
| P | 1 | 0 | 24.025464 | 23.543630 | 24.401952 | 27.161749 |
| OPP | 1 | −2.5 | 12.772170 | 12.784712 | 12.781608 | 24.012708 |
| Q | 1 | +2.5j | 44.096272 | 42.924808 | 44.539285 | 53.480895 |

These are predictions, with no measured Maxwell outcomes embedded in the targets. The independent RZ control applies only to 11, 12 and approximately 13. Studio uses the same simplified geometry for these controls. The Studio columns above refer to experiments 14 and 15. The standard Studio predictions stay fixed when refining Maxwell. The experimental 07 return model is separate.

The external SIN source uses phase delay. Q requests −90° delay on S1. Direct winding phasors use +90°. Both 3D ring windings use +Y section sheets, where positive azimuthal current is −Jx. Both PCB currents enter at OUT and exit at IN. This reverses S1 relative to the older native pair's raw matrix. Verify polarity, especially before interpreting mutual terms. Script 16 retains raw currents and removes only one common phase offset for alignment. A global offset cannot fix a relative sign error.

## Mesh and boundaries

| Case | Standard | Fine |
|---|---|---|
| 11–12 | Foil length 23 µm, 3–8 passes, 0.1% | Foil length 11.5 µm, 3–8 passes, 0.1% |
| 13–14 | Foil length 0.8 mm, 4–8 passes, 0.5% | Foil length 0.5 mm, 6–12 passes, 0.2% |
| 15 | Native PCB, 4–8 passes, 0.5% | Native PCB, 6–12 passes, 0.2% |

All use 15% adaptive refinement and two converged passes. These are starting limits. Inspect native loss and current stability as well as energy error. Length settings do not guarantee a number of thickness layers. None of these designs uses the 10d skin-depth seed. 3D T–Ω requests energy weighting (LossAdaptiveCtrl = 0) for continuity. The log reports the exposed weight or marks it unknown. Check Setup1 solver settings when the control is visible. No desktop options are changed. Keep displacement current off. In 2D the per-object 3D displacement checkbox is absent.

The RZ cross-section spans r = 0–120 mm, z = ±120 mm. The three non-axis outer edges have zero vector potential. Copper occupies r = 4.475–9.525 mm on 197 µm pitch with 70 µm thickness. L01 is highest. The closed lossless core has relative permeability 3000, post radius 4 mm, return radii 10.1–11.6 mm, window faces at ±1.6 mm and two 2 mm plates. The 3D rings are shifted +1.02 mm in z. Their outer vacuum region is a cube of half-width 120 mm. The domain shape and 3D formulation differ from RZ. The 14 board is insulating with the ER cutouts. The native 15 fixture retains the earlier wall geometry, including 9.78 mm straight lead sections.

## Reading the results

Each build writes to `runs/series_A/PM11_fixed_standard/PM11_S_…/` or the corresponding experiment folder. The build log and case.json sit beside the project. Each read creates a new `read_…` directory. Keep the full project folder for later replay.

For a script 16 message, open the **run.log beside summary.txt** inside the newest `read_…` folder. The log beside the .aedt file describes the build. For 11 and 12, the RZ readback section identifies the source of the currents and losses and the availability of the six-slice and magnetic field checks. The two foil comparisons use different references. To repeat the read with an updated kit, keep the original solved project active and run the new `16_read_active.py` from the extracted kit. No new solve is needed.

- **summary.txt** and **result.json** include total and regional heat, current checks, estimates and comparison status. Review CHECK or REVIEW lines in both run logs. Missing values remain unavailable. The RZ delta is 100 × (Maxwell / RZ − 1). The Studio delta is 100 × (Studio / Maxwell − 1).
- **foils.csv** compares all 11 foil losses and peak currents for 11–14. Native foil heat must sum to SolidLoss within 0.1%. The reader flags an imposed current or turn error over 0.02 A. Treat these as consistency checks. A missing current channel prevents matrix assembly. Use absolute errors on near-zero quantities.
- For 11–12, **rz_fields_…/six_slices.csv** estimates thickness loss by removing the complex thickness average at each radius. Compare the 48 × 6 samples with **reference_sample_depth_uW**. The independent full integral uses finer quadrature. For example, L01 of 12 S gives 9.54953 µW sampled and 9.92216 µW integrated. If the field export is unavailable or inconsistent the reader logs the reason. Native loss remains separate.
- For 13–14, script 17 uses the 03/09 algorithms on L01, L11, L02 and L06. Look for **diffusion_check.csv**, **angular_orders.csv**, **mean_fields.csv** and **mean_Jphi.csv** under the probe folder. Compare angular mean and nonzero-order loss separately. Sampling never alters the reported heat.
- In 15, total includes the wall leads. The reader attempts a PCB/lead partition using temporary non-model boxes, plus **native_matrix.csv** and **solid_loss_by_pass.csv**. It removes temporary geometry. Review warnings before saving any subsequent edits. The total copper matrix includes lead effects even when a regional integral is unavailable.

With mW and peak amperes, the estimate in mΩ uses R11 = 2P, R22 = 2S and R12 = (P + 6.25S − OPP)/2.5, where the letters denote total loss. Q independently checks P + 6.25S. A residual above 2%, a nonpositive mutual term or a nonpositive definite matrix triggers review. For accepted free or board sets, generalized eigenvalues give the relative loss range implied by the two real symmetric matrices at identical imposed current pairs. Separately adapted meshes introduce uncertainty. Fixed-mode runs test an imposed mapping of currents, so they omit all-drive bounds. A single run cannot establish a 5% all-load match.

## Reproducibility and support

Studio 7.29.0 generates the included predictions offline. The file `studio_7_28_1.json` is an immutable compatibility snapshot for r1 projects. AEDT needs only the extracted ZIP. The developer sources, tests and packaging script live under `maxwell_tests/validation_11_15` in the repository. From that directory in a Studio Python environment, run `python -B -m unittest discover` and `python build_kit.py`. To regenerate the prediction tables, run `python reference_fem.py` and `python studio_targets.py` separately outside AEDT. Each prints JSON to stdout. Compare against reference.json and studio.json before replacing anything.

If a build fails, keep its run.log and request.json. For a solved case, share summary.txt, foils.csv if available, and the read log. These scripts have offline geometry, schematic and result-reader tests. They still require confirmation in a licensed AEDT session.

[Maxwell 2D AC Magnetic windings](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/Maxwell/AssigningaWindingSetupfora2DEddyCurrentSolver.htm) · [External circuit phase](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Maxwell/ExternalCircuitSetupfor3DEddyCurrent.htm) · [RZ field integration, page 19](https://innovationspace.ansys.com/courses/wp-content/uploads/2021/07/MAXW_GS_2020R2_EN_LE04.pdf) · [3D solver controls](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/Maxwell/ACMagneticSolverSettings.htm)
