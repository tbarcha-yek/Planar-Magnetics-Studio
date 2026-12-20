# Extreme cases for Planar Magnetics Studio

On the **Coil** screen, select **Load settings…** and choose a JSON file from this folder. Select **Continue** through **Windings** and **Stackup** to reach **Design review**. Studio restores the layer assignments on the Stackup screen. All eight designs use **500 kHz** and **100 °C**.

The files match the [revision 3 validation kit](../maxwell_tests/extreme/README.md) byte for byte. They retain the 7.30.0 preview version recorded by the kit. All eight also load in Studio 7.29.0. Solver results can differ between versions.

## Reproduce an overnight drive

The nine runs use eight designs. Runs 1 and 3 share X01 and differ only in excitation. Studio saves the geometry and stackup in the JSON. Enter the drive separately under **Analysis → AC resistance**.

For the two-winding cases, the current order is **P1, S1**. Enter both values, including zero for an open secondary. The Studio column gives signed RMS amperes, rounded to six decimal places. The Maxwell column gives peak amperes.

| Run | Design | Drive | Maxwell peak (A) | Studio RMS (A) |
| ---: | --- | --- | --- | --- |
| 1 | [X01 · Grouped primary and secondary](X01_blocked_windings.json) | OPP | 1, −2 | 0.707107, -1.414214 |
| 2 | [X02 · Three blank layers between windings](X02_three_blank_layers.json) | OPP | 1, −2 | 0.707107, -1.414214 |
| 3 | [X01 · Open secondary](X01_blocked_windings.json) | P | 1, 0 | 0.707107, 0 |
| 4 | [X03 · 0.60 mm center gap](X03_center_gap_0p60mm.json) | P | 1, 0 | 0.707107, 0 |
| 5 | [X04 · Uneven parallel paths, four vias per site](X04_uneven_parallel_paths.json) | OPP | 1, −4 | 0.707107, -2.828427 |
| 6 | [X08 · Uneven parallel paths, one via per site](X08_single_via_per_site.json) | OPP | 1, −4 | 0.707107, -2.828427 |
| 7 | [X05 · Four windings in two pairs](X05_four_windings.json) | MIX | 1, +j, −2, −2j | See X05 below |
| 8 | [X06 · EQ25 core with N97](X06_EQ25_N97.json) | P | 1, 0 | 0.707107, 0 |
| 9 | [X07 · Six-turn inductor, 3 oz copper, 0.80 mm gap](X07_inductor_6T_3oz_0p80mm_gap.json) | P | 0.1 | 0.070711 |

**X05 MIX** uses winding order **P1, P2, S1, S2** with phases of 0°, +90°, 180° and −90°. You can inspect the design and its matrices in Studio 7.29.0. Its signed RMS fields cannot represent the two quadrature currents. Use the validation kit's X05 MIX drive for the full phase-sensitive comparison. The [case catalog](../maxwell_tests/extreme/catalog.json) lists all drives as real and imaginary peak current pairs.
