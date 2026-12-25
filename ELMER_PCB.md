# Elmer 3D · routed PCB

Use this study for copper heat in the actual stack, current sharing through plated vias and the effect of terminal connections. Use the [3D ring study](ELMER_3D.md) to isolate the magnetic return without physical connections. See the [X01 and X02 audit](AUDIT_7_34.md) before using the results as a design reference.

## First run on Windows

1. Keep the full release together. Use the Python environment that runs [Studio](README.md#run-the-app) and the serial Elmer installation used for the 3D ring study. Add the optional mesh package from a terminal in the release directory.

   ```powershell
   py -m pip install "shapely>=2.1"
   py planar_magnetics_studio.py
   ```

2. Load [X01](examples/elmer/X01.json) and select **Design review → Analysis → Elmer 3D · routed PCB**. The window takes a snapshot. Reopen it after editing the board.
3. Choose **A · Coarse check**, 500 kHz, 100 °C and **Opposing · P1 / S1**. Confirm that the display shows 1 A peak at 0° and 2 A peak at 180°. Use **Preview layer** to check the mesh at a pad, the plated shells and the board section.
4. If needed, use **Browse…** to select the serial `bin\ElmerSolver.exe`. **Run Elmer** launches a local process. For a quick installation check, clear **Compare with Studio on next run** to skip the independent winding calculation. With the release fixtures, expect about **31.09 mW** at the wall on A for X01 and **30.49 mW** for [X02](examples/elmer/X02.json). Small differences in triangulation and solver builds are possible.
5. Choose **Layers** and **Vias** to inspect the loss distribution. Select a part in **Fields**. Change S1 to 90° to see how the distribution changes. Amplitude and phase edits reuse the same linear field solutions. Changes to frequency, temperature or mesh require another run.
6. Enable the Studio comparison for the next run. Use **A → B** to isolate through-thickness refinement, then **C → D** for the winding edges. The combined sequence runs all four. **Save CSV…** exports the current drive, numerical checks and raw regional matrices. **Keep mesh, logs and fields** writes a new study folder for each run. Leave this unchecked to remove temporary solver files.

Studio imports Shapely only for PCB geometry and meshing. It needs Shapely 2.1 or newer with GEOS 3.10 or newer. The serial solver needs WPotentialSolver, CircuitsAndDynamics, MagnetoDynamics with WhitneyAVHarmonicSolver and MagnetoDynamicsCalcFields, SaveData, ResultOutputSolve, UMFPACK and complex MUMPS. The [3D guide](ELMER_3D.md#first-run-on-windows) covers discovery and troubleshooting. A working 3D ring solve exercises these modules. The PCB study writes a native Elmer mesh directly.

Studio 7.34.1 also handles the [missing body losses reported by some serial Elmer builds](ELMER_3D.md#missing-copper-losses). Launch Studio normally and repeat the solve. Studio checks the elemental Joule heat for every foil with its pads, plated barrel and external lead. **Checks** shows the extra power and final-body residuals when this path is used. The CSV records **Copper heat source** per mesh. All PCB integrals refer to the full board and its wall leads, with no quadrant multiplier.

## Isolate copper thickness

Choose **Depth · 2 → 4**, **4 → 8**, or **2 → 4 → 8** under Mesh study. Set **Layers to refine** to **All** or enter physical labels such as `L02,L03,L04`. Blank layers have no copper. X02 uses L08 through L11 below its blank layers. Set **Cells through copper** to 2 for the other foils when reproducing the selective sweep.

The first grid fixes the planar coordinates and triangle connectivity. Each successive level bisects only the selected foil intervals along z. Every material that crosses one of those planes is subdivided at the same location, including barrel segments. Material interfaces and other foil counts stay fixed. Use a separate run for adaptive edge refinement. A 70 µm foil has 35, 17.5 and 8.75 µm cells at the three levels.

The following command checks both example grids without launching Elmer.

```powershell
py benchmark_elmer_pcb.py --levels B --depth 2,4,8 --layers L02,L03,L04 --preview
```

For a serial solve on X01 with the normal routed-board connection model, run

```powershell
py benchmark_elmer_pcb.py --case X01 --levels B --depth 2,4,8 --layers L02,L03,L04 --output X01_depth --no-studio
```

With the bundled examples and B seed the selective preview gives 44,892 → 54,180 → 72,756 prisms. This desktop mesh is distinct from the high-resolution research grids. Use **Depth** and the CSV to inspect signed steps in wall R12 and each foil including pads. For two windings the check spans five peak drives P, S, Q, OPP and CM, defined in the [current table](V3Z.md#currents-and-terminal-planes). With eight active foils this yields 41 checks per transition. Studio uses natural current sharing in connected PCB studies. Replaying the E3 branch commands in the comparison window does not change the connected Elmer problem.

Read the field check separately. Studio integrates the full complex matrix of electric loss and magnetic energy from the exported current density and flux density in the swept prisms. It compares that matrix with measured IᴴV. A maximum entry discrepancy of 50 µΩ or more triggers review. The CSV also reports real and reactive relative extrema over complex current combinations when the terminal forms are positive definite. These extrema are diagnostic. Field work consistency, agreement between adjacent meshes and the 5% external accuracy goal measure three different things. The broader **Convergence** view also checks other regions and matrices.


## What the model includes

- Studio's routed arcs, straight runs, fillets, pad copper and through connections follow the selected winding sense, turn order, stack spacing and blank layers. The core uses its nominal profiles, placement, mating gap and adhesive. All coordinates in the report use the board bottom as z = 0.
- Each drilled via has a hollow conducting wall. The outer drill is removed from the pads. The shell owns that copper through the entire stack, including the foil intervals. Legacy solid connections remain solid. The mesher preserves the cross-sectional area of the ideal circular vias and round leads with equal-area polygons.
- The lead fixture follows the boundary export, including pickup and strap geometry when a terminal needs a jog. All terminals exit at the selected wall. Positive peak current enters IN and exits OUT. Ports excite entire connected windings. No branch current split is imposed at the foils or barrels.
- This is a linear magnetoquasistatic calculation. Insulation, unfilled holes, slots and surrounding air share a nonconducting domain with relative permeability one. The solve omits displacement current, dielectric loss, capacitance, saturation, ferrite heating and thermal feedback. It uses prescribed copper temperature and lossless, constant-permeability ferrite.
- The finite outer box uses the boundary fixture dimensions. The tangential vector potential vanishes at the exterior. Moving the wall can change both the magnetic solution and the lead geometry. Wall-port quantities describe this specific fixture.

![X01 L05 mesh with a drilled four-via pad, wall lead and cut through two plated shells](docs/elmer_pcb/X01_mesh.png)

*X01 on mesh D. Orange shows foil and pad copper, teal shows plated walls and blue shows the terminal. The section expands the vertical scale.*

## Mesh controls

| Preset | Through each foil | Nominal divisions per circle | Via sides | Bands across foil | Surroundings | X01/X02 prisms |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | 24 | 6 | 2 | 1 | 32,508 |
| B | 2 | 24 | 6 | 2 | 1 | 44,892 |
| C | 2 | 28 | 8 | 3 | 1 | 62,988 |
| D | 2 | 28 | 8 | 6 | 1 | 70,412 |

The mesher subdivides the shared planar contours, triangulates the resulting regions and sweeps them through the actual z interfaces. Through applies to each foil. Radial bands cluster near both rims. A and B share planar geometry. C refines several controls together and adds a band near each round lead surface. D isolates the radial count relative to C. **Custom** allows finer barrel polygons, more foil subdivisions or more surrounding planes. A higher surrounding level also changes lead resolution. Via sides set angular resolution, without specifying a number of elements through the plated wall.

Run one large solve at a time. The direct factorization needs several GB even on these examples. More windings require more right-hand sides and larger field files. Retaining all four meshes takes roughly 1 GB per example. Mesh previews give a cell count, and available memory determines which problems fit. If a solve fails, keep raw output on A and inspect `grid_01/solver.log`. Stop cancels a running solver. The Studio comparison can take time to return after cancellation.

## Adaptive edge refinement

1. Enable **Adaptive edge refinement** under **Mesh study**. Choose one preset or **Custom**. With a sequence selected, the last mesh becomes the seed. The preview shows the seed. For the [release study](AUDIT_7_34.md), use **D**, **4** passes including the seed, **83,000** cells, **5%** maximum growth per pass and **1%** change target. Enter numbers without commas or percent signs. Defaults are 4 passes, 100,000 cells, 10% growth and a 1% target.
2. Choose the drive and **Run Elmer**. Each new mesh uses the preceding field solution. The cell and growth limits both apply. A small remaining budget may be insufficient for one conforming split. Cell counts alone cannot predict memory use.
3. Open **Convergence** for each metric and **Refinement** to locate the largest change. **Confirm** means one change passed. **Converged** needs two successive comparisons strictly below the target with acceptable solver and field checks. A single mesh supplies a baseline only. **Review** identifies a change that still needs attention. Read the stop reason before increasing limits.
4. Edit the target or current phasors to regrade the saved meshes. Studio retains the original drive and adds the displayed drive to the checks. The original stop reason stays visible. Start another study for additional passes. **Save CSV…** includes the limits, original drive and target, locations of selected sides, per-pass wall matrices and the largest change in each metric.

![X01 layer L08 copper mesh near the outer edge before and after two adaptive passes](docs/elmer734/X01_edge.png)

*The orange box locates the magnified region. Green dots mark new vertices. The two views on the right use the same scale.*

### How the mesh changes

Studio scans each side of a copper prism that touches a different region. For each incident copper cell, it finds the largest fraction of total copper heat over the unit and paired source steps. It sums those fractions along the shared column and multiplies by min(1, (d/δ)²). Here d is the triangle depth normal to the side and δ is the copper skin depth at the chosen frequency and temperature. This favors loss concentrations that are still poorly resolved. The score selects mesh locations and never scales the computed heat.

The highest ranked available foil or pad, via and lead sides get a first opportunity within the budget. Remaining sides compete by score. The CSV names the dominant contributor to a side. Other layers can share that split. Inserting midpoints on both inward edges halves the normal depth. Neighboring triangles share each new vertex across the full stack. Original contours, via polygon sides, z planes and terminal locations are preserved.

This sequence measures local in-plane sensitivity. Check foil thickness with **A → B** or a custom sequence. Check the angular representation of plated shells, lead resolution and the magnetic domain separately. A stable edge series alone cannot establish their accuracy.

### How the checks work

For X01 and X02 the basis consists of P, S, Q and OPP. Other designs use every unit drive and each quadrature and opposing pair. Studio checks both triangles of R and L, the projected drive inductance, individual conductor heat, winding heat, PCB and wall totals. Each percentage uses the previous magnitude with a numerical floor of 10⁻⁹ times a scale for that metric. Small losses can still show large percentage changes. Inspect the mW values to judge their practical impact.

The adaptive **Forms** column also checks each region's complex loss matrix G. It reports the largest 100 × ‖Gnew − Gold‖₂ / ‖Gold‖₂ over regions, with a near-zero floor. This measures the largest absolute change for any unit-norm current vector relative to that region's previous peak loss. It cannot bound relative errors for a drive that nearly cancels the loss. The **Checks** tab addresses consistency within a solve. A passing solve alone cannot establish stability across meshes.

## Reading the results

| Tab | Interpretation |
|---|---|
| Losses | Terminal total includes both wall leads for each port. PCB includes only foils with pads and complete vias. Winding rows show where heat is generated, including induced loss in an open winding. |
| RAC & L | Both triangles of the terminal matrices. The additional drive value is Iᴴ L I divided by the squared magnitude of the first active port current. For the example OPP drive it is L₁₁ − 2(L₁₂ + L₂₁) + 4L₂₂. |
| Layers | Foil heat includes its pads. The additional via column integrates same-winding barrel copper in the foil's z interval. Slice adds those two values. Slices omit the barrel heat between foils and cannot be summed to obtain PCB heat. |
| Vias | Whole-barrel heat and the complex peak current at the sampled midplane having the largest current magnitude. Upward is positive. Compare parallel paths at the **same height** using the CSV depth table. Maxima from different heights cannot be added as a terminal current. |
| Fields | Integrated cycle-mean heat density and vector averages on actual copper cells. Use a single depth to see local crowding. Full depth averages through the selected part. Phase views show instantaneous vectors. |
| Convergence | Maximum absolute percentage change relative to the preceding mesh, with a small numerical floor near zero. Checks every matrix entry, the selected drive inductance, each foil, via and lead, each winding's PCB heat, board heat and total heat. Loss checks cover the full basis and selected drive. Adaptive studies add Forms. |
| Refinement | Limiting metric, region or matrix entry, excitation, maximum change, consecutive passes below target and status. |
| Checks | Power, magnetic energy, reciprocity, superposition, integrated field currents and maximum heat discrepancy over all bodies and source steps. A small residual establishes internal consistency on that mesh. |

The comparison uses Studio's standard plated model on the same top-fed assembly when available. Straight solid connections use the coupled model with a fixed-current lead extension. Jogged or lower exits can be solved in Elmer without a matching Studio reference. A signed difference is 100 × (Studio − Elmer) / |Elmer|. Near-zero denominators are left blank. The models share inputs and use independent physics calculations with no empirical scaling.

![X01 opposing drive loss density at L05 and the loss of each foil including pads](docs/elmer_pcb/X01_heat.png)

*X01 on mesh D at 500 kHz and 100 °C. L05 has the largest integrated foil loss. The map shows a concentration near the transition to the pad. The local peak remains sensitive to mesh resolution.*

## Reproduce both designs

Run in the extracted release directory. Supply a new output directory for each invocation. Use `python3` on Linux.

```powershell
py benchmark_elmer_pcb.py --case X01 --levels A --no-studio
py benchmark_elmer_pcb.py --levels A B C D --output pcb_733 --raw
py benchmark_elmer_pcb.py --levels D --adaptive --max-passes 4 --max-cells 83000 --growth-pct 5 --target-pct 1 --output pcb_734 --raw
```

The last two commands run both cases on fixed and adaptive meshes respectively. Remove `--raw` to keep just the reports. Set `--solver` to the full executable path if needed. P and S drive one port at 1 A peak. Q uses [1, 2j] A and OPP uses [1, −2] A. For n ports, n² source steps recover the complex Hermitian heat matrix G of each region from unit and paired drives. A new drive I gives cycle-mean heat in mW as 500 Re(Iᴴ G I). Each regional matrix uses ohms. Phase-dependent terms can redistribute loss between conductors.
