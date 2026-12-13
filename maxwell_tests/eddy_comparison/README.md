# PM_FWX_01 Eddy Current comparison

Each script builds one Maxwell 3D Eddy Current design in AEDT 2024 R2. All three use the same ungapped ER23/3.6/13 core, 3C95_simple material, centered eleven-layer winding stack, 500 kHz frequency and 100 °C copper conductivity.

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
