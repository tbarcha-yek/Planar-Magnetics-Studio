# Elmer 2D in Planar Magnetics Studio

Studio 7.31 builds the mesh, connects the copper rings, launches a local serial ElmerSolver in the background and integrates the fields. A separate Elmer installation is optional. The preview, existing Studio solvers and exports work without it.

## Setup and first run

1. Follow the [Studio setup](README.md#run-the-app) including SciPy. Keep all Python modules and both catalogs together.
2. Install a serial build from the [Elmer project](https://github.com/ElmerCSC/elmerfem#readme). This workflow uses MagnetoDynamics2DHarmonic, CircuitsAndDynamicsHarmonic, CircuitsOutput, SaveScalars, ResultOutputSolver and complex UMFPACK. Keep the installation's modules and libraries with its executable. Studio ships no Elmer binaries.
3. Load [X01](examples/elmer/X01.json) or [X02](examples/elmer/X02.json). Continue through the wizard to **Design review → Analysis → Elmer 2D · ring analysis**. Confirm **500 kHz** and **100 °C**. Each window keeps its own copy of the design. Reopen after a board edit.
4. On Windows, **Browse…** to the installed `bin\ElmerSolver.exe` if discovery fails. On Linux or macOS use the serial `ElmerSolver` program. You can also set `ELMER_SOLVER` to the full executable path before starting Studio. The automatic search uses PATH, ELMER_HOME and standard Windows program directories.
5. Choose **Opposing · P1 / S1** for the supplied examples. This sets P1 to 1 A peak at 0° and S1 to 2 A peak at 180°. The preset balances the ampere-turns of the first winding and first opposite-role winding, falling back to the second winding. Other ports are open.
6. Review the section and magnified inner edge. Choose **3** mesh levels to reproduce the [release audit](AUDIT_7_31.md), or use the faster two-level default. Select **Run Elmer**. Four serial basis solves are required at two levels for a two-winding transformer. **Stop** cancels the study. The current numerical step may take time to exit.

If you need the input decks, mesh, field files and solver logs, select **Keep mesh, logs and fields** before running and choose a parent directory. Each study creates a new subdirectory with a folder for each mesh and excitation. Default runs clean up their temporary files. **Save CSV…** writes tables, geometry, drive, checks, branch-current transfer and complex per-foil loss matrices. **Copy** uses tab-separated columns. Use the field toolbar to save a plot.

## Read the results

| View | Interpretation |
|---|---|
| Losses | Time-average copper loss in mW, by winding and physical foil. An open winding can dissipate heat through eddy currents and circulating currents. |
| RAC & L | Every entry of Re Z in mΩ and Im Z / (2πf) in µH. Rows give voltage ports and columns give current ports. Both triangles are retained. |
| Foil currents | Peak phasors in amperes and degrees. For each winding and turn, parallel currents add to the winding current. Each parallel foil sees the same voltage. |
| Fields | Inspect azimuthal J, B, Br or Bz. Change the region, phase or mesh overlay. Zoom and point at a cell to read its value. The field samples are at cell centers. The B phasor norm can exceed the largest instantaneous vector length. |
| Convergence | The first grid provides a baseline. Subsequent rows compare to the preceding grid. The banner describes the last mesh change only. |
| Checks | Largest circuit-to-field current discrepancy, reciprocity residuals, integrated heat versus port power, and integrated magnetic energy versus port inductance. |

The differences in the model tables use 100 × (model − Elmer) / |Elmer|. A dash marks an undefined or negligible reference. Compare the **1D layers** analytical foil-diffusion model and its circular reluctance with the **Studio 2D** finite-volume model separately. The 1D model omits radial fringing. Both use the same rings, ideal connections and source phasors as Elmer. The usual board-level AC resistance window has different conductors and return geometry.

All phasors follow exp(+jωt) with **peak** amplitudes in this window. For a sinusoid, multiply RMS current by √2 before entering it. The sign of the phase matters. A change to current or phase reuses the solved basis immediately. Changing temperature, frequency or mesh inputs clears the old solution.

## Control the mesh

- **Cells through copper** sets the minimum number of biquadratic cells through each active foil. Gap planes can introduce more rows. Set physical thickness with the copper weight in the stack.
- **Cells across foil** sets the radial count. Edge grading of 0 gives uniform spacing. Increasing the fraction of cosine spacing toward 0.95 resolves the inner and outer rims more finely. The preview shows the finest grid.
- **Mesh levels** accepts one to four. From 2 × 80 the first three grids are 2 × 80, 3 × 112 and 4 × 160. The solver runs the requested sequence. One level cannot establish convergence. Each grid is capped at 250,000 quadratic elements.
- **Change target** defaults to 1%. Each R and L entry, every foil loss and the total are compared against the previous grid, with a relative floor of 10⁻⁹ times the largest amplitude of the corresponding quantity. The current metric uses the largest complex branch change divided by the largest applied peak current. Current and heat checks cover every unit drive plus the displayed drive.
- **Far boundary** places zero azimuthal potential at the specified radius and at the positive and negative axial limits. Repeat with a larger boundary to check domain sensitivity. Mesh refinement holds that boundary fixed.

## Physical scope

The model preserves winding order, blank-layer spacing, copper resistivity at the chosen temperature, nominal core dimensions, PCB placement, post gap and bondline. Each occupied layer is one full ring. The return is a complete cylindrical shell. The solver uses real, constant permeability and ideal links. Routed copper, via barrels, pads, leads, actual separated ER legs, saturation, ferrite loss, displacement current and temperature feedback are outside this study.

The quadratic field basis gives one independent complex terminal-impedance column per winding. The postprocessor integrates each foil's current and loss using 4 × 4 Gauss points per cell. It checks field energy independently using the cylindrical curl of the azimuthal potential. With complex peak currents **i**, average foil power in watts is **iᴴ Qₖ i / 2**. Off-diagonal terms retain phase-sensitive interference. The sum of the foil forms is checked against the Hermitian power part of Z. No measurements or correction factors enter the solution.

## Repeat the benchmark

In the Studio folder, choose an output directory that does not exist yet. Replace `py` with `python3` where appropriate.

```powershell
py benchmark_elmer.py --output elmer_results
```

Add `--raw` for full run files, `--case X01` for one case or `--levels 2` for a shorter check. Use `--solver "C:\path to Elmer\bin\ElmerSolver.exe"` when necessary. The verifier checks the archived Phase 1 ring matrices, branch currents and all foil losses at primary-only, secondary-only, opposing and quadrature excitation. The references are read after solving. Regressions, failed numerical checks and missing solver modules give a nonzero exit.

For solver failures inspect the failing port's `solver.log` in a retained run. Check the Elmer build, solver modules and library paths. If a field-integral check fails, refine copper and edge spacing. A small energy residual alone cannot establish convergence of individual foil heat.
