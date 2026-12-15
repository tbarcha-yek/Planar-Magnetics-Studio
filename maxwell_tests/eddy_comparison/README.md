# PM_FWX_01 Eddy Current comparison

## Secondary-only P1 mesh study for AEDT 2026 R1.4

Start with [the saved-field export](pm_fwx_01_p1_refinement.py) on the existing secondary-only project. The [run guide](P1_MESH_CHECK.txt) covers the two fresh projects, [R1](pm_fwx_01_boundary_secondary_refined.py) and [R2](pm_fwx_01_boundary_secondary_finer.py). They retain the original sources, setup and geometry and seed the four broad L02 and L10 faces. Neither starts a solve. Use the same exporter after each run.

[Download the three standalone AEDT scripts and run guide](PM_FWX_01_P1_AEDT.zip). The exporter compares Maxwell with two frozen predictions, Studio 7.25.0 plated Fine and an experimental edge-current trial. Neither prediction changes the Maxwell solve. The earlier v7.24 diagnostic is unchanged.

## Original cases

Each of the three export scripts builds one Maxwell 3D Eddy Current design in AEDT 2024 R2. All three use the same ungapped ER23/3.6/13 core, 3C95_simple material, centered eleven-layer winding stack, 500 kHz frequency and 100 °C copper conductivity.

| Script | Copper geometry |
| --- | --- |
| [Closed rings](pm_fwx_01_eddy_rings.py) | Eleven solid foil rings. The five primary rings connect in series. Each secondary turn has three foils in parallel, and the two turns connect in series through Maxwell's matrix reduction. |
| [Terminal jumpers](pm_fwx_01_eddy_jumper.py) | The PCB horseshoes, pads and via clusters with copper jumpers closing the windings above the board. |
| [Boundary leads](pm_fwx_01_eddy_boundary.py) | The same PCB windings with separate leads from the winding ends to the outer vacuum surface. The terminal results include these leads. |

## Run the comparison

1. In AEDT, choose **Tools → Run Script** and select one of the three files.
2. Save the generated project under a case-specific name, then right-click **Analysis → Setup1** and choose **Analyze**.
3. Record the 500 kHz winding values **R(pri,pri)**, **R(pri,sec)** and **R(sec,sec)** in mΩ. Open **Winding R** in each project. For the rings this is the two-port reduced result. Its original matrix describes the eleven individual foils.
4. Compare balanced copper loss at **1 A peak primary** and **2.5 A peak secondary**, with primary and secondary ampere-turns opposing. Open **Balanced copper loss** in each project, or use the formula below. For the PCB cases, **Loss Table 1** gives an independent check by summing the primary and secondary winding losses. For the rings, the displayed individual-foil field solution uses a diagnostic excitation. Record ferrite loss separately.

With the signed winding references of this sample, the two currents are in phase and their ampere-turns oppose. The same balanced power can be calculated from any of the three winding matrices. With resistance entries in mΩ, average copper loss in mW is `(R11 + 5 R12 + 6.25 R22) / 2`. The earlier jumper run reported **23.62 mW**. [Studio benchmark](../../WINDING_FIELD_BENCHMARK.md#pm_fwx_01-transformer)

The source geometry is the bundled [PM_FWX_01 settings](../../PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json). To export it again from Studio, load the settings and choose **Export → Maxwell Eddy Current (3 scripts)**. Set 500 kHz, 100 °C and 1 A peak primary.

## Separate secondary PCB and lead heat in the saved boundary solution

Open the saved boundary project with its matching `.aedtresults` folder and activate `pm_fwx_01_eddy_boundary`. In AEDT 2024 R2 choose **Tools → Run Script** and select [pm_fwx_01_boundary_secondary_loss.py](pm_fwx_01_boundary_secondary_loss.py). This standalone script post-processes the saved 500 kHz fields. It prints the two losses and the path to `secondary_loss.txt` in Message Manager. The text file is in a new `PM_Boundary_S1_*` folder beside the project.

The PCB row includes all secondary foil, pad and via copper between the board faces. The external row includes both secondary leads from the top face to the vacuum wall. The script integrates cycle-average ohmic loss on the united S1 solid using two temporary non-model boxes, then removes them. It checks the regional sum against the whole S1 integral and Maxwell's secondary winding report. The PCB row gives the heat physically dissipated on the board with the leads present.

| PM_FWX_01 at balanced peak currents | Primary copper (mW) | Secondary copper (mW) | Total copper (mW) |
| --- | ---: | ---: | ---: |
| Boundary leads, winding report | 10.444892 | 12.973887 | 23.418779 |
| Terminal jumpers, new export winding report | 10.874069 | 12.668605 | 23.542674 |
| Closed rings, reduced R matrix | — | — | 12.804935 |

## Check the PCB-only resistance matrix at 500 kHz

Download and extract [PM_FWX_01_boundary_loss_tests.zip](PM_FWX_01_boundary_loss_tests.zip), or use the files from this folder together in AEDT 2024 R2. The three measurements below use the same boundary leads, stack and 100 °C copper. Each report integrates heat inside both PCB windings, including any heat induced in a winding carrying zero net terminal current.

| Case | Primary peak | Secondary peak | Procedure |
| --- | ---: | ---: | --- |
| Saved balanced boundary design | 1 A | 2.5 A | Open the solved design. Choose **Tools → Run Script** and select [pm_fwx_01_boundary_winding_loss.py](pm_fwx_01_boundary_winding_loss.py). |
| Primary only | 1 A | 0 A | Run [pm_fwx_01_boundary_primary_only.py](pm_fwx_01_boundary_primary_only.py). In the new project, right-click **Analysis → Setup1 → Analyze**. Then run the same winding-loss script. |
| Secondary only | 0 A | 1 A | Repeat with [pm_fwx_01_boundary_secondary_only.py](pm_fwx_01_boundary_secondary_only.py). Analyze **Setup1** and run the winding-loss script. |

The primary-only and secondary-only builders each run directly as a standalone AEDT script and save a fresh project. For a completed balanced case, resume at the primary-only row. The two-winding report needs the accompanying `pm_fwx_01_boundary_secondary_loss.py` from this revision. After each extraction, open the `winding_loss.txt` path in Message Manager. The **Inside PCB** row gives primary, secondary and total copper heat for that excitation. The lead row and winding totals provide a separate integration check.

Use the **total Inside PCB** values, in mW, for all three cases. In the exported Maxwell orientation the balanced currents are in phase. Let `P10`, `P01` and `Pbal` denote primary-only, secondary-only and balanced PCB heat. The real symmetric PCB loss matrix for these current phases has entries in mΩ given by

```text
R11 = 2 × P10
R22 = 2 × P01
R12 = (2 × Pbal − R11 − 6.25 × R22) / 5
```

This matrix describes loss in the board copper with the fixture attached. The **Winding R** report still includes the boundary leads. With **Coupled foil + plated vias**, Studio v7.25.0 solves the straight pins and the PCB together. The boundary report includes the leads and its `board` entry gives the internal copper heat at the same drive. The standalone top-fed board omits the pin fields. Studio reverses the secondary current sign to match the terminal convention.

## Locate the open-primary loss in the saved secondary-only case

1. Open the original `PM_FWX_01_secondary_only_*.aedt` with its matching `.aedtresults` folder. Activate **pm_fwx_01_eddy_boundary**. Check **pri = 0 A**, **sec = 1 A peak**, **500 kHz** and the original **100 °C** copper. Use Global coordinates and millimetres.
2. Leave the field calculator stack empty. Choose **Tools → Run Script** and select [pm_fwx_01_boundary_p1_heat.py](pm_fwx_01_boundary_p1_heat.py). This file runs by itself. It reads **Setup1 → LastAdaptive**, clears the calculator stack and removes its temporary non-model masks and expressions. It leaves the sources unchanged and never starts a solve or saves the project.
3. Open **summary.txt** at the path in Message Manager. Each run gets a new `PM_P1_heat_*` folder beside the project. A photo of the full summary is enough for review. If it says **INCOMPLETE**, include the last line and any AEDT error.

For the saved AEDT 2026 R1.4 case, expect **0.992118 mW** in P1 inside the PCB, **0.051035 mW** in the P1 leads and **1.043153 mW** overall. These are checks on the original solution. The script reads the saved cycle-average OhmicLoss directly in SI units and converts W to mW. It never scales field values to match earlier reports. It checks the winding currents when exposed. If source readback fails, verify the currents manually. In that case the script also requires the original project prefix and both winding totals within 2% of the saved case.

### Reading the regions

- **Board total** is foil bodies + tabs and pads + all via walls. The lead heat is separate. The leads still affect the magnetic field.
- **Body** includes P1 copper inside a 9.525 mm radius. **Opposite** is the half with y ≥ 0. **Facing** is the remainder of the body. The five 70 µm layers are L02, L04, L06, L08 and L10. The tabs + vias column includes any plating at that height. **Tabs / pads** in the board table is the residual after subtracting all bodies and via walls from PCB heat.
- **Via walls** use 24 full-height cylinders at the original drill coordinates, restricted to P1 copper. The 0.215 mm radius bore is already absent. Sites 0 and 5 are terminal vias. Sites 1 through 4 connect turns. The same wall power also splits into the top stub, four inner gaps, bottom stub and plating at foil heights. Each split describes the same copper. Add only one split.
- **M−S** is Maxwell minus Studio in mW. Positive values identify heat that Studio underpredicts. The spreadsheet-ready `regions.csv` also reports signed error as 100 × (Studio − Maxwell) / Maxwell. Individual rows can overlap. `raw_areas.csv` contains the direct field integrals and mask dimensions. In it, all boxes extend from −14 to +14 mm in x. The optional `Setup1.conv` records the native adaptive history.

The integration checks use 2% agreement and a repeat tolerance of 0.0001%. They cannot establish local mesh convergence. Check the native pass history separately. Power comparisons are suppressed on a failed partition or a mismatch with the original winding reports. For a new fixture or different temperature, regenerate the references and masks before comparing.

The embedded AEDT predictions are the **v7.24.0** Standard mesh reference with **Coupled foil + plated vias**, a top-fed PCB, 1 A peak S1 and zero P1 terminal current. For current predictions run [benchmark_open_primary.py](../../benchmark_open_primary.py) at the repository root with `python benchmark_open_primary.py`, or append `fine` for the refined mesh. From v7.25.0 the script reports the same 77 quantities using the currents from the coupled boundary solve. The calculation clips each sheet current path to the circular body, integrates barrel currents over the same heights and checks the totals against Studio's internal winding loss. The aggregate prediction is independent of the body cut.
