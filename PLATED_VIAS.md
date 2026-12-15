# Coupled foil + plated vias

Use this experimental option to study current crowding at drilled vias. See the [v7.25.0 Maxwell 2026 R1.4 results](MAXWELL_2026.md) for all three drives on PM_FWX_01. Both meshes are within 5% for the available matrix entries and total losses. P1 loss with only S1 driven remains outside 5%.

## Run it

1. Load [PM_FWX_01_settings.json](PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json) and open **Design review → AC resistance**.
2. Select **Coupled foil + plated vias**, **Standard**, **500 kHz** and **100 °C**. Choose **Recompute**. The new option appears for drilled vias. **Coupled foil** remains the default.
3. Open **Maxwell comparison** and select **Boundary terminals** or **Top-fed PCB**. Select **2026 R1.4** under **Maxwell data**. The boundary includes straight lead heat. The PCB comparison isolates board heat from the same coupled solve. Try **Primary only**, **Secondary only** and **Balanced** to check the individual winding losses.
4. For a harmonic analysis choose the same model in **Harmonics & RLC**. That window uses device terminals. Only the interturn connections use the wall model there. The top-fed reference adds the terminal barrels.

Run the current benchmark from the Studio directory with NumPy, SciPy and the Studio dependencies installed.

```sh
python benchmark_boundary_2026.py
python benchmark_boundary_2026.py --mesh fine
```

For the separate open-secondary A-Phi comparison and the original eddy-current dataset use the following commands.

```sh
python benchmark_wall_heat.py --mesh both
python benchmark_wall_heat.py --solver coupled
python benchmark_boundary.py --solver plated
python benchmark_boundary.py --solver plated --mesh fine
```

The scripts run Studio locally against saved observations. They do not launch AEDT. In Python use `ac_resistance_matrix(..., solver="plated", terminal_feed="maxwell_top")` or request both reductions with `include_top_feed=True`. The extra wall currents increase runtime and memory consumption.

## Physics

Version 7.25.0 extends the magnetic field calculation over the tab and pad copper beyond the nominal foil radius. The sheet basis includes closed currents driven by flux through that copper. The angular average retains the circulation at the rim. For matched ungapped cores the nonuniform field sees the finite footprint of the two yokes. The calculation solves for the even and odd parts of the induced surface currents to account for repeated reflections.

The straight boundary pins, via walls and foils share a reciprocal impedance solve. Each round pin uses a cylindrical skin impedance, axial and circumferential current modes, and the first spatial moments of the contact currents. A pin can dissipate energy even at zero net terminal current. The board and lead loss matrices come from this same solution. The standalone top-fed port remains available separately in Python.

Each foil carries a transport current, independent transfers between parallel barrels, independent dipoles at the rims and closed eddy currents. The dipoles permit different currents on opposite sides of the same hole. The integral of each additional dipole over the rim is zero. In-plane bond lengths stop at the outer plating radius for magnetic and resistive integrals. This avoids counting the same copper twice.

The wall is a thin cylindrical shell. The axial area is exactly π times the difference of the squared outer and inner radii. Each cylinder is divided at the foil faces and through the intervening gaps. For each panel the circumferential basis is 1, √2 cos θ and √2 sin θ. The solver retains the full through-thickness polynomial of the current entering the foil. For normalized height u increasing upwards, downward axial current q, outward injection j and circumferential current c integrated over the panel height, continuity gives

```math
\frac{d q_0}{du}=j_0,\qquad
\frac{d q_x}{du}=j_x+2\pi c_y,\qquad
\frac{d q_y}{du}=j_y-2\pi c_x.
```

A uniform transfer from zero to one ampere therefore has a mean squared axial current of 1/3 A² in that intersection. The radial component is integrated assuming uniform transfer across the annular area. Closed currents can flow in the extensions above and below the contacted layers even when their net axial transport is zero.

The magnetic operator couples the axial and circumferential modes of neighboring cylinders. A straight vertical filament has zero free-space Neumann dot product with a horizontal bond. The horizontal part of the current turning around a barrel couples to the sheets through its Fourier transform. The same mutual term acts in both directions. The angular component of the available 3D core return also acts on these currents. The foil, wall and parallel paths are solved together before reduction to the winding ports.

Heat follows from the current distribution and the copper resistivity. No Maxwell data, fitted loss scale or legacy via entry factor enters the new solve. The matrix `branch["between_levels_ohm"]` contains the portion of barrel heat strictly between successive foil levels of the same winding. It is already included in the winding heat matrix.

**Limits.** Higher angular harmonics, skin variation across the plating thickness and the detailed shape of the copper fillet are unresolved. The radial turn contributes resistive heat. The magnetic kernel uses panel averages of the axial and circumferential currents. The simple thin-wall approximation is most useful when the plating is thin relative to the radius and skin depth. Gapped or unmatched cores retain the existing axisymmetric return approximation. The distributed circuit still uses angular overlap to estimate local losses with capacitance.

## Historical PM_FWX_01 results for v7.24.0

All cases use 500 kHz and 100 °C. Errors are relative to the corresponding Maxwell result. Absolute maxima below cover the three independent matrix entries. Each comparison uses the corresponding fixture from [the winding benchmark](WINDING_FIELD_BENCHMARK.md).

| Historical eddy-current comparison | Standard | Fine |
| --- | ---: | ---: |
| Top-fed PCB R, largest absolute error | 4.90% | 4.10% |
| Boundary R, largest absolute error | 1.00% | 0.93% |
| Boundary L, largest absolute error | 0.88% | 0.78% |
| Jumper R, largest absolute error | 4.82% | 3.91% |
| Balanced PCB P1 loss | −0.76% | −1.17% |
| Balanced PCB S1 loss | −0.34% | −0.40% |
| Boundary short-circuit inductance | +8.49% | +8.22% |
| Balanced jumper S1 loss | −5.91% | −5.96% |

The standard mesh predicts 10.0333 mW in P1 and 10.6461 mW in S1 under balanced drive. The original Coupled foil values were 9.6393 and 10.0391 mW. Single-drive comparisons are less accurate. With S1 alone driven, the new model predicts 0.5421 mW in P1 against 0.9780 mW in Maxwell, even though total PCB heat agrees within 0.04%. Matrix agreement alone cannot establish accuracy of the heat split. There is no matched PCB-only inductance observation. The jumper extension estimates resistance only.

### Separate A-Phi experiment with S1 open

The saved wall experiment drives P1 at 1 A peak through two leads with a 0 V return. S1 has no external fixture. The Studio calculation uses a floating differential top feed and omits the leads. Studio joins the top faces of the barrels at each S1 terminal separately, allowing local exchange even at zero net S1 terminal current. Lead heat is excluded from both board totals. The Maxwell run was stopped early. The region sums check integration, while mesh convergence remains unverified.

| Standard mesh, mW | Maxwell OFF | Plated OFF | Maxwell ON | Plated ON |
| --- | ---: | ---: | ---: | ---: |
| P1 board | 12.9591 | 13.9527 | 15.7015 | 17.0056 |
| S1 back | 5.2155 | 5.2886 | 6.4615 | 6.7102 |
| S1 front | 6.5963 | 5.7668 | 8.1331 | 7.3265 |
| S1 tabs at foil heights, including intersections | 1.7640 | 0.5838 | 2.1619 | 0.7472 |
| S1 barrels between levels | 0.3831 | 0.3016 | 0.4771 | 0.3813 |
| **S1 total** | **13.9590** | **11.9408** | **17.2335** | **15.1652** |
| **Board total** | **26.9181** | **25.8935** | **32.9350** | **32.1708** |

With displacement current enabled, S1 heat increases by 3.2244 mW in Studio and 3.2745 mW in Maxwell. Opposite errors on the front, back and tabs partly cancel. The main remaining deficit is in the copper at the foil heights near the terminals. The measurements localize the difference but do not establish its cause.

On Standard, the original Coupled foil model gave P1 errors of +3.72% OFF and +4.35% ON. The plated model raises them to +7.67% and +8.31%. S1 errors improve slightly from −14.86% and −12.41% to −14.46% and −12.00%. The closer agreement in total board loss therefore overstates the improvement in the winding predictions.
