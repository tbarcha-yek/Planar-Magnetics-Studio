# Elmer 3D · core and rings

The 3D study resolves individual return legs and the portions of each copper ring that extend past the yoke. Use it to compare Studio's reduced core model with a three-dimensional field solution, check current sharing and locate loss concentrations. See the [fixed-mesh](AUDIT_7_32.md) and [adaptive](AUDIT_7_34.md) X01 and X02 results. To study pads, vias and terminal leads, use the [routed PCB study](ELMER_PCB.md).

## First run on Windows

1. Extract the complete Studio release and follow the [usual installation](README.md#run-the-app). If Elmer 2D already works, keep the same Python environment and serial Elmer installation. The new mesher uses the existing Studio dependencies.
2. Open [X01](examples/elmer/X01.json) through **Load settings**. Continue to **Design review → Analysis → Elmer 3D · core & rings**. Each study takes a snapshot of the board. Reopen the window after editing the design.
3. Check **500 kHz**, **100 °C** and **Opposing · P1 / S1**. For X01 or X02 this gives 1 A peak at 0° on P1 and 2 A peak at 180° on S1. Choose **A · Quick check**. Inspect the pole, separate return legs, stack and enlarged inner edge.
4. If Studio cannot find the solver, use **Browse…** to select the installed `bin\ElmerSolver.exe`. Alternatively set `ELMER_SOLVER` to its full path before opening Studio. The [2D setup instructions](ELMER_2D.md) describe discovery and installation. The mesh preview works without Elmer.
5. Select **Run Elmer**. For a first installation check, X01 mesh A should give about **24.46 mW** total. A single mesh leaves convergence untested. Repeat with **C → D** and [X02](examples/elmer/X02.json) for the benchmark. Leave adequate free memory and run one heavy study at a time.
6. Select a foil on **Fields**, then change the phase of S1 from 180° to 90°. The total, foil heat, complex branch currents and maps update immediately from the solved basis. Return to **Opposing** for the benchmark. Changing frequency, temperature or mesh requires a fresh solve. The change target can be adjusted after solving.

Use the serial [Elmer distribution](https://github.com/ElmerCSC/elmerfem) with WPotentialSolver, MagnetoDynamics (WhitneyAVHarmonicSolver and MagnetoDynamicsCalcFields), CircuitsAndDynamics, SaveData and ResultOutputSolve. The wire potential uses UMFPACK. Harmonic 3D uses complex MUMPS. Keep the executable, modules and runtime libraries together. A successful 2D test checks only some of these components. The 3D study writes its own native mesh. ElmerGUI, ElmerGrid, Gmsh, Triangle and MPI launchers are unnecessary.

**If a run stops**, repeat on A with **Keep mesh, logs and fields** selected. Choose a parent folder. Each study creates a unique subdirectory containing one folder per mesh. Inspect `solver.log` for missing modules, memory errors or failed steps. The log can include an expected vacuum permittivity warning. Large 3D factorizations can consume several GB of memory. **Stop** cancels the study and discards partial results. An in-progress Studio reference calculation can take time to return. By default temporary files are removed after the run.

## Missing copper losses

Some serial Elmer 26.1 and 26.2 builds can complete every source step but omit every copper-body row in the log and report zero total Joule heat. This was observed with Windows build 26.2-devel, revision `11c118114`. [Elmer corrected the serial summation upstream](https://github.com/ElmerCSC/elmerfem/commit/5216c95d2dd783f326cba5ccaa0f6981538de3ae).

For the message **Missing or duplicate copper body losses at Elmer step 1**, start Studio 7.34.1 or later with the usual `py planar_magnetics_studio.py` command. Choose the original design, solver path, mesh and drive. Select **Run Elmer** again. Keep **Adaptive edge refinement** off if the original run used a fixed mesh. Older fixed-mesh results may contain averaged fields, so start a fresh solve. A separate launcher is unnecessary.

- When Elmer provides body-loss rows, Studio reads them directly. The last step uses the higher-precision `loss.dat` after a consistency check.
- For the recognized serial failure, Studio integrates unsmoothed elemental Joule density over each copper body and each drive. It checks the heat against terminal and eddy-current power and validates every body on the final drive against `loss.dat`. Elmer overwrites that file after each source step. A separate integration using the vector current density checks the distribution of heat between bodies. The checks use physical solver units before scaling the sector to a full device.
- See **Checks** for the two extra residuals **VTU heat vs eddy (%)** and **VTU vs loss.dat (%)**. The CSV includes **Copper heat source** for each mesh. If any required input is inconsistent, such as a partial list of body rows, Studio rejects the recovery. Keep the mesh folder, log, scalar files and fields for investigation.
- Each fixed ring solve now exports separate vertices for each element just like the adaptive study. This increases disk space. For X02 mesh C the four field files used about 203 MiB in the release test. Files are temporary unless **Keep mesh, logs and fields** is selected. Elemental output can also change map estimates from earlier smoothed exports.

## Mesh controls

| Mesh | Through each foil | Across its width | Angles per quadrant | Surrounding resolution | Purpose |
|---|---:|---:|---:|---:|---|
| A | 2 | 12 | 9 | 1 | Check installation and setup |
| B | 3 | 20 | 12 | 1 | Initial refinement |
| C | 4 | 20 | 12 | 2 | Refine both rims, thickness, spacers, ferrite and air |
| D | 4 | 20 | 15 | 2 | Check angular sensitivity at the leg tip and exposed copper |

All presets set the outer radius and axial half-height to 120 mm. The model uses swept bricks and triangular prisms with interfaces at copper, magnetic joints, return contours and yoke edges. Arcs are represented by chords. For a fixed sequence, the preview shows the final mesh. Nominal divisions exclude extra cuts for interfaces. The mesh limits are 1–12 through, 4–64 radial, 6–48 angular and 1–5 surrounding resolution. A 250,000 element limit is an input guard. Available RAM can limit a study well before this count.

For an independent thickness check, use **C → Custom** with 6 through, 20 across, 12 angular and surrounding resolution 2. For width use 4, 28, 12 and 2. To assess domain sensitivity, keep C's counts and increase the far boundary. B → C changes several settings together. C → D alone only tests the angular change. A small change on one comparison does not bound the absolute field error.

## Adaptive edge refinement

Choose **Adaptive edge refinement** in **Mesh study** and select a single starting mesh. If a fixed sequence was selected, its last mesh becomes the starting mesh. The preview shows this seed. Start with A to test the workflow. Choose C or D if you also need the finer through-thickness and surrounding mesh of those presets.

1. Set **Max passes incl. seed** (default 4), **Cell limit** (100,000) and **Max growth per pass (%)** (10). The seed counts as pass one. A two-pass run can show sensitivity. At least three passes are needed to confirm a trend. The growth limit caps the number of additional cells relative to the preceding mesh. One complete radial band is the smallest step. If the cell or growth limit leaves too little room for that band, refinement stops.
2. Set **Change target (%)** (default 1), then select **Run Elmer**. After each solve, Studio compares neighboring radial bands using their volume-averaged squared current densities. It also checks both rims against the copper skin depth. Scores are normalized for each foil and excitation so a low-loss layer can trigger refinement. Studio bisects the highest-ranked bands, keeps the existing radial cuts and solves again on the refined grid.
3. Check **Convergence**. After the seed, a mesh label such as **R15** means 15 radial bands. The adaptive study checks R, L, inductance projected onto the drive, branch currents, foil heat and total heat. It checks the unit, opposing and quadrature excitations for every winding pair, plus the selected drive. The native and field checks must also pass. **Confirm** means one change met the target. **Converged** requires two consecutive changes strictly below it. If a limit stops refinement sooner, inspect the last change and the stop reason.
4. Change the drive or target after solving to regrade the saved meshes. The checks retain the original run drive and add the displayed drive. The stop reason still describes the original run. Start a new study to refine further. The CSV records the original drive, stopping conditions and copper radii for each pass.

The adaptive result measures **radial sensitivity only**. Angular and axial resolution, surrounding mesh and boundaries stay fixed. Test those separately with the fixed and custom controls above. A converged radial sequence can still have errors from those other choices. The ring mesher enforces its own limits of 64 radial bands and 250,000 total cells even if you choose a higher cell ceiling. A cell limit cannot guarantee that the factorization will fit in memory.

## Reading the tabs

| View | What to check |
|---|---|
| Losses | Time-average mW from body integrals. Check the heat source when Elmer omits the log rows. Compare totals, windings and each physical layer. Ports at zero applied current can still have heat. |
| RAC & L | Both triangles of Re Z in mΩ and Im Z / (2πf) in µH. Rows are voltage ports and columns are driven current ports. |
| Foil currents | Complex peak amps per layer. Series turns carry the specified port current. Within a parallel turn the solver enforces equal voltages and a current sum. |
| Fields | Choose loss density, J, B or a Cartesian component. Select a bar to change foil. Compare layers on a common color scale. The toolbar allows zoom and plot export. |
| Yoke exposure | Split the field-derived heat by the nominal plate footprint. The percentage uses the same map integral for the numerator and denominator. |
| Convergence | Compare each grid with its predecessor. R and L cover every matrix entry. I, individual foil heat and total heat include unit drives plus the displayed drive. I uses the largest applied current amplitude for normalization. The default target is strictly below 1% for every column. |
| Checks | Examine native power, magnetic energy, superposition and reciprocity. Separate diagnostics compare projected and cut currents and re-integrated foil heat. A map warning identifies a field export or resolution issue even when native power balances. |

**Save CSV…** writes geometry, mesh controls, the selected drive, comparison tables, residuals, full complex branch-current transfer and each foil's complex loss matrix. **Copy** places the same information on the clipboard with tabs between fields. Percentages use 100 × (Studio − Elmer) / |Elmer|. The display uses a dash for negligible denominators.

## How the comparison works

The solver models one quadrant with symmetry planes along both axes and zero tangential magnetic vector potential at the outer boundary. It multiplies sector voltage, energy and loss by four. A whole turn carries the same current through all four quadrants. Each occupied layer is one closed annulus. Empty layers preserve physical spacing. The native Studio stack sets conductivity, post gap, bondline, core, placement and turn assignments. Both models use ideal links and linear, lossless ferrite. Routed copper, pads, via barrels, terminals, nonlinear material response, temperature feedback and displacement current are excluded.

**Studio angular Fine** uses Studio's reduced angular return model for paired halves with relative permeability above one. **Studio RZ Fine** uses angular fill for E+I assemblies or permeability at most one. Elmer resolves the leg geometry directly. Studio retains its own air domain and permeability treatment. The [2D study](ELMER_2D.md) uses a continuous cylindrical return.

With n windings, each mesh uses n² harmonic source steps sharing one factorization. Unit drives give the columns of Z and all branch-current phasors. Each pair also uses a quadrature drive and an opposing drive. Their independent per-body losses recover both parts of the off-diagonal terms in each Hermitian foil matrix Q. For peak phasors u with exp(+jωt), time-average heat in watts is uᴴ Q u / 2. No measurement, stored comparison or fitted factor enters the solve.

The maps independently integrate |J|²/(2σ) over each exported cell and divide by column volume. Small differences from the reported body totals are expected. J and B are vector averages through the selected foil. Choose a phase to inspect the instantaneous field. The complex norm is a phasor norm and can exceed the largest instantaneous vector length. Mirroring fills the other quadrants with the proper polar and axial vector signs.

## Reproduce the benchmark

From the Studio folder, use an output directory that does not yet exist. Replace `py` with `python3` where appropriate.

```powershell
py benchmark_elmer3d.py --levels C D --output er23_results
```

Use `--case X01 --levels A` for a quick check, `--solver "C:\path to Elmer\bin\ElmerSolver.exe"` for a specific executable or `--raw` to keep solver files. The script exports primary, secondary, opposing and quadrature tables. When the final mesh is D, it also checks the earlier independent Phase 2B Elmer results. The verifier reads the stored data only after solving. Failure to reproduce those results is separate from a difference between Studio and Elmer.

For an adaptive run on both ring fixtures, use a fresh output directory. This example skips the Studio reference solve and retains the solver files for each pass.

```powershell
py benchmark_elmer3d.py --levels A --adaptive --max-passes 4 --max-cells 18000 --growth-pct 10 --target-pct 1 --no-studio --output ring_adaptive --raw
```

The command-line benchmark uses the full basis for refinement. Remove `--no-studio` to include the independent Studio comparison. The archived Phase 2B check applies only to fixed mesh D.
