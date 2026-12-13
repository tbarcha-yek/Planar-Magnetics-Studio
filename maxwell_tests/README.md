# Maxwell direct short-circuit test

Use this test to obtain the 500 kHz primary-referred resistance and inductance of the PM_FWX_01 5:2 transformer with its secondary shorted. Both scripts are available in [PM_FWX_01_Maxwell_Short_Test.zip](PM_FWX_01_Maxwell_Short_Test.zip). Extract the ZIP before running them.

## If the direct short is already solved

1. Extract [PM_FWX_01_Saved_Field_Diagnostics.zip](PM_FWX_01_Saved_Field_Diagnostics.zip) into one folder. Open the saved **PM_FWX_01_short.aedt** with its original results directory present. Activate the Maxwell design containing **PM_DirectShort_500k**. Use the **Global** working coordinate system.
2. Choose **Tools → Run Script** and select **pm_fwx_01_review_short.py**. This reads the 500 kHz LastAdaptive fields. It performs field integrals on the winding bodies and on temporary non-model boxes. Keep the design open while it processes the samples.
3. Open the new **PM_Field_Diagnostics_…** folder next to that project. Start with **field_summary.txt**. It combines the energy and copper results, including messages about any unavailable measurements. The separate CSVs provide the figures for local analysis.

The copper table splits each united winding by height into foil bands, barrel sections, top pins, jumper/contact and bottom stubs. A foil band includes its copper pads and any barrel portions in that slice. Each winding's sum is checked against its own whole-body integral. For each secondary turn, compare its three complex branch currents and check how closely their signed sum matches the terminal current.

The energy table partitions stored magnetic energy among the core halves, PCB dielectric, two complete winding bodies and remaining space. Additional height bands show where the field is stored relative to the PCB. They provide an alternative partition and should be read separately from the material rows. Flux from the PCB and the jumpers shares the surrounding space, so the energy above the board alone cannot determine the fixture's series inductance.

### Locate the loss within each secondary layer

With the same solved direct-short design active, extract the current [saved-field diagnostics ZIP](PM_FWX_01_Saved_Field_Diagnostics.zip) and run **pm_fwx_01_secondary_regions.py** using **Tools → Run Script**. The script reads the saved fields on S1 layers 1, 3, 5, 7, 9 and 11. It checks that the heat on the opposite half of the winding, in the terminal-facing body and in the projecting tips adds up to the original layer integral. The tip region includes only copper beyond the annular winding's outer tangent on the secondary terminal side. Additional mirrored samples inside the foil compare heating in equal volumes at the same radius.

Start with **secondary_regions.txt** in the output folder shown in the Message Manager. Check each layer's sum before interpreting the spatial breakdown. The script also writes **secondary_regions.csv** for local analysis.

## Run in AEDT

1. If you have the original PM_FWX_01 **Maxwell 3D Eddy Current** project, open it and activate `planar_xfmr_eddy`. If you closed it without saving, open AEDT and choose **Tools → Run Script**. Run [pm_fwx_01_build_eddy.py](pm_fwx_01_build_eddy.py), save the project in your preferred folder, and leave `planar_xfmr_eddy` active. The builder recreates the ungapped transformer from the bundled Studio settings, including the fixture and the secondary's three parallel foils per turn. Proceed directly to step 2. The test runs its own solve.
2. In AEDT choose **Tools → Run Script** and run `pm_fwx_01_direct_short.py` from this folder. The script creates its own project, copies the active design, and names a fresh results directory `PM_FWX_01_short_*` beside the original project. The Message Manager shows its exact path.
3. The script runs **PM_DirectShort_500k** at 500 kHz with **1 A peak, 0°** in the primary. A **0 V** solid winding with zero external R and L closes the secondary at its existing excitation sheet. Maxwell solves the secondary current and its phase. Both winding groups use one external branch; the actual parallel foils are present in the geometry. The script sets the windings’ conductivity to Studio’s 100 °C copper value; the copied core material and mesh operations determine the rest of the model.
4. Return `short_circuit.csv`, `adaptive.conv` and `run_notes.txt`. The saved project is available to reopen. The setup requests 0.25% adaptive error and three converged passes, with a 20-pass cap. Check whether it reached convergence. In **Solution Data → Convergence**, inspect the last passes’ total magnetic energy and losses where the installed version lists them. At this excitation multiply total average energy in joules by `4e9` for nH; checking its last-pass change estimates sensitivity of the small leakage value. If only an energy-error percentage is offered, or the terminal value is still moving, set `FINE_MESH = True` at the top of the script and rerun it with the **original** design active. This second extraction solves an independent mesh at 0.10% error, with at least 10 and at most 30 adaptive passes. Compare `Lsc_energy_nH`, the terminal values when available and both winding losses between CSVs. A solver residual percentage alone does not establish convergence of short-circuit inductance.

## Reading the result

| CSV quantity | Meaning |
|---|---|
| `P1_W`, `S1_W` | Time-average ohmic losses of each *complete* winding body, including its closure arc and pins |
| `Rsc_copper_mOhm` | Twice the sum of those losses divided by the squared peak primary current, converted to mΩ |
| `Wmag_avg_J`, `Lsc_energy_nH` | Whole-domain time-average magnetic energy and the corresponding inductance under the short circuit, `4 Wmag / Ipeak²` |
| `Rsc_terminal_mOhm`, `Lsc_terminal_nH` | Terminal values from the primary winding’s complex input voltage divided by its imposed current, when AEDT exposes the primary terminal voltage |
| `Isec_peak_real_A`, `Isec_peak_imag_A` | Solved secondary current components in Maxwell’s terminal orientation when available |

When both methods are available, `terminal_minus_energy_L_percent` gives the signed difference relative to the energy result. Raw primary voltage and solved winding currents are exported when available.

The energy and copper integrals use the fields of the directly driven, shorted model. Copper resistance excludes ferrite losses. Terminal real power can also include losses coupled into the electromagnetic solution. The energy-based inductance assumes a linear magnetic model with negligible electric energy, as in this benchmark. The reference plane includes both fixture jumpers and their access pins. Fixture inductance is significant when comparing nanohenries.

The earlier Maxwell impedance matrix predicted approximately 47.32 mΩ and 29.36 nH at these reference planes. That inductance follows from subtracting terms near 194 µH. The new run provides an independent field-energy result and, on supported versions, a terminal-voltage cross-check. Use the observed convergence and winding current to judge agreement.

If a release exposes different report quantities, `run_notes.txt` lists the missing fields and available winding expressions. For manual recovery, select **PM_DirectShort_500k : LastAdaptive** at 500 kHz and record **PerWindingSolidLoss(pri)** and **PerWindingSolidLoss(sec)**. Obtain whole-domain **TotalEnergy** from the convergence table or integrate Maxwell’s magnetic energy density over **AllObjects**. A voltage labeled *InducedVoltage* represents induced EMF and can omit winding voltage drop.

[Ansys instructions for AC coil energy and loss](https://innovationspace.ansys.com/courses/courses/post-processing-in-aedt-maxwell-ii/lessons/calculation-of-inductance-and-resistance-of-a-coil/)
