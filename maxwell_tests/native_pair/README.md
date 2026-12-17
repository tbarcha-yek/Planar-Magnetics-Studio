# PM_FWX_01 · Native Maxwell 3D comparison

Use AEDT 2026 R1.4 for both designs. The builder makes one project, draws the vacuum-boundary model once, copies the bare design, switches the copy to AC Magnetic A-Phi and then assigns the excitations. Both designs use ordinary Maxwell solids. There are no layout components, pad ports, jumpers or circuit models.

## Export layers from an existing solution

With both native designs solved and saved, run [17_export_native_layers.py](17_export_native_layers.py) once using **Tools → Run Script**. This standalone step needs only that file and the saved project with its results. Use Global coordinates and mm in both designs. Finish any Fields Calculator work first because the script clears its stack. It reads both designs without solving or saving.

Open the new `PM_FWX_01_layers_*` folder beside the script. Review `status.csv` and `run_log.txt` before using the loss tables and parallel current measurements. See [layer export instructions and checks](LAYERS.md).

## Run the pair

1. Extract the **entire ZIP** to a short writable folder such as `C:\FWX\native`. In AEDT choose **Tools → Run Script → 15_build_native_pair.py**. The new project and `run_log.txt` are under `runs\build_native_*` beside the script. The builder validates both designs and stops before solving. The existing projects are untouched.
2. Review the checks below and any **CHECK** lines in the build log. If AEDT reports a validation error, keep the log and Message Manager details. Resolve any missing Matrix1 or unexpected source assignment before solving.
3. Analyze **Setup1** in `PM_Wall_TOmega` and then **Setup1** in `PM_Wall_APhi`. Analyze generates the mesh. Save the project after both finish. Keep the results directory.
4. With that project active, use Global coordinates and mm in both designs. Finish any Fields Calculator work because the reader clears the stack. Run **16_compare_native_pair.py** once. It temporarily adds and removes non-model measurement boxes and calculator expressions. It reads both saved solutions without solving or saving.
5. Open **comparison.txt** in `runs\compare_native_*`. Keep the two convergence tables. The same folder includes `comparison.csv`, a log and each design's convergence export and pass losses when available.

If an earlier build stopped with `Unexpected pri Type` and `Winding Group`, extract the updated ZIP into a fresh folder and rerun script 15. Scripts 15 and 16 use the updated `_pair.py`. The winding category alone cannot confirm the drive mode. If the log asks for a winding drive check, open **PM_Wall_TOmega → Excitations** and verify that **pri** and **sec** both use **Current**, solid conductors, one parallel branch and 0° phase. Check **pri = 0 A** and **sec = 1 A peak** before solving.

## What should match

Both designs have the same 5-turn P1, 2-turn S1 with three parallel foils per turn, 36 plated barrels, 11 copper layers, ungapped ferrite halves and polyimide board. The four 1.955 mm diameter solid copper leads rise from z = 2.04 to 11.82 mm. The full circular ends lie on the upper face of the vacuum region. Each winding is one united copper solid. Check the four end faces and the directions in Solver View.

| Winding | +X end, inward | −X end, return | Net current at 0° |
| --- | --- | --- | --- |
| P1, pri | P1_OUT | P1_IN | 0 A |
| S1, sec | S1_IN | S1_OUT | 1 A peak |

P1 follows the historical wall polarity. Its 0 A condition permits induced voltage and local eddy currents. Its copper and both leads remain present. The 0 V reference on one end of an A-Phi path leaves the opposite end free to develop voltage.

| Check | T-Ω | A-Phi |
| --- | --- | --- |
| Electrical source | Solid current winding, one external branch, opposite coil terminals, one conductor per terminal | Single Potential current on +X and Single Potential 0 V reference on −X |
| Outer magnetic boundary | Default tangential flux | Explicit PM_OuterFlux on the six Region faces |
| Eddy currents in P1 and S1 | Enabled | Automatic |
| Displacement current | Off on every object | Off globally |
| Parameters → Matrix1 | Include pri and sec | RL signals pri and sec, grounds pri_ref and sec_ref, no GC signals |

- Use 500 kHz and 44.1301281 MS/m copper, the 100 °C value. Retain the linear ferrite with relative permeability 3000. Check **Design Settings → Material Thresholds** in both designs. The 0.2 S/m ferrite should be insulating with the 1 S/m cutoff. Keep core loss disabled. Both matrix and heat comparisons use the original wall reference planes.
- Both setups request 5–15 adaptive passes, at least 2 converged passes, 30% refinement per pass and a 0.5% energy error target. Both extract the matrix at the final pass and start without local mesh operations. The T-Ω setup requests zero weight for its optional loss-based refinement. The two solvers adapt independently. Record the final tetrahedra and errors for both.
- The two current representations match the physical drive and return. The difference in formulation includes how Maxwell represents the terminals. The 0 A P1 condition differs from removing both P1 leads and the port in the earlier PCB layout tests.

## Read the result

The two-by-two AC resistance (mΩ) and inductance (µH) matrices include both leads of each winding. Off-diagonal entries retain their signs. Percent differences use 100 × (A-Phi / T-Ω − 1). Missing readings remain blank in the CSV. The nominal field solution gives S1-only heating. A matrix column and the nominal heat table describe different measurements.

- **PCB** integrates P1 and S1 inside the 2.04 mm board. **Leads** integrates the extensions above it. **Whole** integrates each complete winding independently. PCB plus leads should agree with Whole for each winding. At 1 A peak, Whole total in mW should equal half of R22 in mΩ.
- **Signed currents** use the downward component of current density averaged over z = 6 to 7 mm in each straight lead. Expect S1_IN near +1 A, S1_OUT near −1 A and both P1 leads near 0 A. The current flag uses 0.02 A complex error.
- **LastPassChange** is the percentage change in native Solid Loss between the final two consecutive saved passes, when available. The 2% accounting and loss-change checks are diagnostic. Review both convergence tables even when no warnings appear. If Matrix1 is missing from a report, capture the R and L tables under **Solutions → Matrix** at 500 kHz.
- A difference between the two solvers can include mesh sensitivity. Establish stable losses under refinement before drawing conclusions about either formulation.

[Ansys T-Ω boundaries](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Maxwell/ACMagneticBoundaries.htm) · [A-Phi boundaries](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/maxwell/content/Maxwell/ACMagnetic_APhi_Boundaries.htm) · [A-Phi RL extraction](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Maxwell/Content/Maxwell/3DACMagnetic_APhi_ParameterExtraction.htm)
