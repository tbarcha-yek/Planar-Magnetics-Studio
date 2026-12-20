# Winding harmonics and distributed RLC

In **Design review → Harmonics & RLC**, choose **Harmonic loss** for the watts in each winding or **Impedance sweep** for the frequency response of one port. **Show** switches between plots, numerical results and assumptions. **Copy results** exports all the tables as tab-separated text. Edited inputs clear the old result. **Stop** takes effect between frequency solves.

## Try a 350 kHz flyback

1. Load [02_flyback_gapped.json](examples/02_flyback_gapped.json) and continue to **Design review**. This is the four-turn primary, two-turn secondary example with a 0.20 mm gap.
2. Open **Harmonics & RLC**. Choose **Harmonic loss**, **Coupled foil**, **Standard** and **25 °C**. The generated flyback preview starts with illustrative inputs. Its plot shows the injected currents and their net ampere-turns.
3. Change **Winding currents** to **Current file** and open [05_flyback_currents.csv](examples/05_flyback_currents.csv). This constructed example uses 1.2573 A RMS primary and 2.5146 A RMS secondary. It includes a step where the secondary takes over at 0.8 µs.
4. Enable **Include distributed capacitance**, select four sections per foil, leave external shunts at zero and select **Calculate**. Increase **Highest harmonic** and compare the watts. Studio caches field matrices while the window is open.
5. Select **Show → Harmonics**. Compare **Cu mW** with **No C mW** to isolate the change in copper heat at a fixed terminal drive. **Diel. mW** is separate dielectric heat. **Winding totals** includes the DC contribution to copper.

![Harmonic losses and net ampere-turns on the generated flyback example](docs/harmonic-loss.png)

### Reproduction values

These are predicted values for the sample CSV on the standard mesh. The sums include 10.4984 mW of DC copper. The last column is separate from both copper columns.

| Highest order | Highest frequency | Copper without C | Copper with C | Dielectric |
|---:|---:|---:|---:|---:|
| 3 | 1.05 MHz | 172.753 mW | 172.899 mW | 0.0263 mW |
| 9 | 3.15 MHz | 182.489 mW | 182.665 mW | 0.0389 mW |
| 21 | 7.35 MHz | 187.944 mW | 188.132 mW | 0.0489 mW |

With 21 harmonics and capacitance enabled, the modeled copper heat splits into **95.940 mW in P1** and **92.191 mW in S1**. With capacitance disabled, P1 dissipates **95.835 mW** and S1 **92.108 mW**. Totals use unrounded values. The lowest retained fraction of AC current squared across the two windings is **96.81%**. That fraction measures current coverage. It gives no error bound on heat. In this case the change from 9 to 21 harmonics exceeds the change from including capacitance at order 21. Use finite switching edges from your circuit when possible. A discontinuity extends the spectrum indefinitely.

## Supply your own current drive

- From **Operating point**, choose **Harmonics & RLC…** to copy frequency, temperature, on voltage, on time, shape and winding RMS values. The two analyses have separate results. The new field calculation excludes the 1D AC multiplier and core heat. Use Operating point for volt-second, current-density and core checks.
- For **Flyback**, use full-cycle RMS amperes. The on-pulse volt-seconds and magnetizing inductance set the primary ramp. Check the warning if the RMS values are inconsistent with that ramp or the transfer of ampere-turns. For **Forward pulses**, the secondary current opposes the primary during the pulse.
- **Flyback** and **DC plus ripple** default to the static reluctance estimate of inductance, without gap fringing. On a gapped or bonded assembly, **Use 2D inductance for ramp** makes **Calculate** use 100 Hz open-circuit self-inductance, including fringing and leakage at the specified physical joint. The live preview retains the static estimate. Select **Show → Current waveforms** after the solve to inspect the ramp used for the loss calculation. Confirm that the entered RMS currents still fit it. The choice leaves imported currents, sine drives and the AC matrix solver unchanged.
- For **Sine**, enter each RMS magnitude and phase in degrees. Positive current enters IN. At zero phase the waveform starts at its positive peak. A zero port current allows local heat.
- For a simulator export, use CSV or TSV with time and one signed current column per winding. For example, use the header `Time (us),P1 (A),S1 (A)` or `time,I(P1),I(S1)` with time in seconds. Include the start and end of exactly one steady-state period. Nonuniform samples use linear interpolation. Repeat a timestamp to represent an instantaneous jump. The duration determines the fundamental. Use the same time origin and IN convention on all channels.
- The input is the **net current injected into each port pair**. If you export the winding terminal current after an external diode capacitance branches off, leave that external shunt at zero. Adding it would count the path twice. When driving the combined network, enter the additional small-signal shunt in pF across its port. The source is prescribed. There is no nonlinear switch or rectifier simulation.

## Inspect the open secondary

Load [PM_FWX_01_settings.json](PM_FWX_01_Q3D_layers_sample/PM_FWX_01_settings.json). Choose **Sine**, **500 kHz**, **100 °C**, P1 **0.70710678 A RMS** at 0° and S1 **0 A**. Use Coupled foil, standard mesh, the Studio layer estimate, four sections and zero external shunts.

- **Phasors** shows the S1 port at zero and an equivalent mean coil current around **31.8 mA RMS**. The coil phasor sums parallel paths and averages transport along the turns. **Cap A** is the magnitude of the difference between injected and mean coil phasors. It includes any external shunt and does not identify the current through a single capacitor.
- **Foil sections** lists the signed complex current from IN toward OUT along each physical foil. The field model also accounts for eddy-current heat with zero net transport.
- At these device terminals the model predicts **25.329 mW** copper without capacitance and **31.500 mW** with capacitance. Select **Show → Port voltages** to see the implied P1 voltage rise from **428.5 V RMS** to **478.7 V RMS** when capacitance is included. With capacitance, the estimated half-swing at the smallest section is **862 mT**, above the material reference of **410 mT** at 100 °C. This numerical example exercises a linear current source. Its predicted heat is unreliable for a real core driven this hard.
- **Power balance** compares input real power with copper and dielectric heat at each retained tone. **Field matrices** gives the R and L matrices before adding capacitive paths. At zero excitation a skipped tone needs no field solve.

### Read the voltage and flux checks

**Phasors** gives the voltage across each IN–OUT pair at each retained order. Without capacitance, Studio uses **Vₖ = (Rₖ + j2πkf₀Lₖ) Iₖ**. With capacitance it uses the distributed circuit's port solution. **Port voltages** combines the AC orders by root sum square. Its total also includes the DC drop from winding resistance. Zero injected current can coexist with a substantial induced voltage.

For a fast check of the imposed drive, Studio approximates each field inductance matrix by **Lₖ ≈ Aₖ n nᵀ**, where **n** is the vector of winding turns. The least-squares coefficient is **Aₖ = (nᵀLₖn)/(nᵀn)²**. Multiplying it by the signed mean coil ampere-turns gives an RMS estimate of common flux. This excludes current bypassing the winding through capacitive paths. Leakage can influence the projection, particularly with large gaps.

Studio reconstructs the AC waveform with harmonic phase intact. It uses exact extrema for a single sinusoid and at least 128 samples per fastest cycle otherwise. **Setup and limits** gives the peak-to-peak swing on the effective area. The warning compares half that flux swing on the smallest listed section to the material reference, using copper temperature as a proxy for core temperature. If the half-swing reaches the reference, even centering the estimated waveform cannot give positive margin. A smaller swing gives no assurance of safe operation. The check excludes DC flux, remanence, omitted orders, and nonlinear saturation. A balanced current-only drive can omit the magnetizing current entirely. Check applied volt-seconds, reset and bias separately.

On bonded designs, check Coupled foil with individual winding drives and a second mesh. In the plated model, ideal device contacts bypass terminal barrels and may exaggerate heating near the end foils. Keep the terminal plane consistent when comparing solvers.

## Find a possible resonance

Choose **Impedance sweep**. Select the input winding and leave external loads blank for open ports. A positive load resistance and the linear shunt capacitor are both parallel elements. The solver injects 1 A RMS at the selected port, with all other injected currents zero, and returns differential voltage divided by injected current. The amplitude normalizes the linear transfer function.

Start with **Hold R and L fixed**. This uses the field matrix at the reference frequency while scaling the reactances and capacitive admittances with frequency. The peak finder refines local maxima bracketed by the log sweep. Next select **Recompute R and L** and narrow the range around each candidate. This repeats the field calculation at every sample and reports sampled maxima. A coarse sweep can miss narrow peaks in either mode.

![Example of an open-port impedance sweep with R and L fixed](docs/impedance-sweep.png)

For the PM_FWX_01 setup above, P1 driven and S1 open, the 10 kHz to 30 MHz sweep with 161 points gives a first impedance maximum near **1.54 MHz**. Use **Recompute R and L** between 1.52 and 1.57 MHz to check this estimate. Peak height is especially sensitive to damping and the frequency grid.

| Sections per foil | PM_FWX_01 copper at 500 kHz | First peak with R and L fixed at 500 kHz |
|---:|---:|---:|
| 2 | 31.4981 mW | 1.544347 MHz |
| 4 | 31.5000 mW | 1.544345 MHz |
| 8 | 31.5006 mW | 1.544345 MHz |

The extra digits show numerical convergence only. The saved Maxwell Eddy Current cases exclude displacement current in the PCB dielectric. They check the [magnetic winding model](WINDING_FIELD_BENCHMARK.md) only. A measured impedance sweep or a simulation with electric-field coupling is needed to validate the distributed result.

## Calculation and limits

The harmonic engine integrates signed piecewise-linear currents over one period. If the Fourier coefficient is cₖ, the RMS current phasor is √2 cₖ for positive k. The DC component sees the DC network. Without capacitance, the AC copper heat at order k is **Iₖᴴ R(kf₀) Iₖ**. Regional Hermitian heat matrices give the split among windings, including phase-dependent proximity loss. The net AC ampere-turn trace uses the mean coil currents when distributed capacitance is enabled. The time-domain preview always shows injected currents.

The distributed calculation retains the foil-level impedance **before** eliminating parallel loops. Foil ends meet at their actual turn junctions. The capacitance model integrates piecewise-linear voltage profiles along the foil, accounting for relative slit angles, series turns, parallel sheets and blank-layer spacing. Floating winding offsets, the core and the reference satisfy zero net injected current. Thus one winding may exchange displacement current locally while carrying no terminal current.

The branch equations use RMS phasors. With incidence B, section impedance Z, section currents i, node voltages v and shunt admittance Y, Studio solves **B i + Y v = I** and **Bᵀ v = Z i**. Regional heat uses the section currents. The model distributes foil resistance by angular overlap and keeps the full inductance for mean currents. It approximates nonuniform current modes using the leakage energy after removing the net ampere-turn component. This preserves the original constant-current solution when capacitance vanishes. Local partial-arc fields at contacts and pads remain approximations.

The built-in layer estimate reuses Studio’s geometric edge and fringing assumptions. **Open Q3D layer C…** accepts a Maxwell capacitance matrix with a units header and one net for each occupied layer. Check the stack, material and geometry against the export. Imported matrices lack the air/dielectric energy split, so the board loss tangent applies to all paths. The analytical model excludes air from dielectric loss. A Studio-generated expectation file is labeled separately. Neither source includes external chassis connections.

Permeability and dielectric loss tangent are fixed at the chosen model values. Material dispersion, saturation, core loss, voltage-dependent capacitance, diode recovery, switching feedback and radiated fields are outside this linear analysis. Increasing harmonic order or section count cannot remove those limitations.

### Python entry points

- `planar_magnetics_harmonics.harmonic_loss` accepts normalized current segments or a mapping from harmonic order to complex RMS currents, plus optional DC.
- `planar_magnetics_rlc_caps.layer_network` builds the capacitance data. `planar_magnetics_rlc.solve_rlc` and `sweep_rlc` use the foil-level `branch` data in a field matrix. These in-memory arrays include complex values.
- `planar_magnetics_frequency.FrequencyStudy` runs the same combinations as the desktop window. See [test_frequency_study.py](test_frequency_study.py) for runnable examples.
