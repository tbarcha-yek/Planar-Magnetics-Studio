# Studio 7.30.0 engineering checks

20 December 2026 · Analysis and export changes following the independent 7.29.0 review

The field equations and Maxwell reference values are unchanged. This release adds waveform-aware core loss, optional field calculations for design decisions and checks for known limitations. The existing 1D copper preview, static ramp and static LTspice model remain the defaults. Core loss can change when the operating point supplies a usable reset interval.

## Checks performed

| Check | Result |
|---|---|
| Studio | 870 tests, including 40 desktop cases on an isolated Tk display |
| Offline Maxwell support | 50 foil-circuit tests, 85 Extreme tests and 52 tests for experiments 11–15 |
| Reference preservation | Regenerated all 11–15 values. Only the generator version differed from the 7.29.0 archive. No kit, input geometry or scoring file was replaced. |
| Five desktop round trips | Forward, flyback, inductor, bonded ER23 and PM_FWX_01 loaded, stepped through the wizard, saved and reloaded with the same settings. |
| KiCad 10.0.8 | Refilled zones and exported drills on five boards. No DRC violations or unconnected items. Studio's own clearance notices still apply. |
| DXF, Maxwell and Q3D | Five DXF files passed geometry audit. Thirty generated AEDT scripts parsed as Python. |
| LTspice | Checked schematic and netlist values, DC resistances, passivity and matrix readback. The field option was also checked on a single winding and two-, three- and four-port examples. |

Numerical tests used Python 3.12 on Linux. Desktop tests used Python 3.13 and Tk 8.6. The default Tk 9 runtime here could not load a usable font. The desktop checks therefore used the system Tk installation. Windows, live AEDT, LTspice simulations and physical hardware were outside this run. The board comparisons below use previously saved Maxwell data.

## Where mesh sensitivity matters

The bonded ER23 5T:2T example uses 350 kHz, 25 °C, a 0.05 mm post cut and 10 µm adhesive. With ordinary Coupled foil and ideal device ports, Standard to Fine produced the following results.

| Quantity | Standard | Fine | Change |
|---|---:|---:|---:|
| Open-secondary R11 | 119.944 mΩ | 178.167 mΩ | +48.54% |
| Open-primary R22 | 20.165 mΩ | 29.269 mΩ | +45.15% |
| P1 heat for S1 only, 1 A RMS | 9.932 mW | 15.492 mW | +55.98% |
| Opposing 1 and −2.5 A RMS, total | 36.367 mW | 36.127 mW | −0.66% |

The largest relative change in total copper heat over all drive ratios is 50.82%. The benchmark solves the generalized eigenproblem for the Fine and Standard matrices. The extremal eigenvalues bound the ratio of quadratic forms. The largest absolute deviation from unity identifies the most sensitive drive. A separate check covers individual winding heat for specified drives.

Use 2% as a review threshold for numerical change. The 5% target concerns comparisons to a matching external reference. The shipped bonded case is expected to return **REVIEW**. Changing the exterior field at the foil rim improved bonded convergence in exploratory work but lost previously passing dry-board comparisons. The correction remains excluded. Ideal plated device contacts also need an independent terminal-closure check. Selecting a top feed changes the physical current path.

## Saved PM_FWX_01 board comparison

Standard mesh at 500 kHz and 100 °C. The full board boundary includes leads. Each count includes correlated resistance, inductance and heat quantities from one design.

| Solver | Within 5% | Previously passing metrics lost | P1 heat error with S1 alone, boundary |
|---|---:|---:|---:|
| Coupled foil | 15/27 | 0 | −49.91% |
| Coupled foil + plated vias | 23/27 | 0 | −5.57% |

A small total-power error can mask a large error in one winding. Keep the paired heat comparisons and the single-drive checks. The plated misses are all associated with dividing secondary-only loss between windings at the PCB and boundary planes.

## Model checks and limits

- **Operating point.** The optional field path reuses the harmonic matrix calculation on the actual signed drive and retains the DC network. The included AC orders use complex RMS phasors. The residual measures omitted current, which does not bound omitted heat. Disable the 1D AC factor when using the field route. Current-density and via limits still use the equal-sharing estimate.
- **Core loss.** For one linear rise of fractional duration D and one linear reset of duration Dr, the ratio to the sine reference at the same swing is (D^(1−α) + Dr^(1−α)) / (π^α mean(|cos θ|^α)). A forward pulse assumes equal reset voltage magnitude if there is enough off-time. A specified reset duration instead sets the reverse voltage by volt-second balance. Consistent flyback and ripple waveforms supply their own reset interval. An unresolved interval leaves the labeled sine reference. The method excludes minor loops, dwell relaxation and bias-dependent loss. See Venkatachalam et al., COMPEL 2002, on the improved generalized Steinmetz equation.
- **Normalization check.** At 350 kHz, 100 °C, the 3C95 two-switch forward example with constant flux swing gives 138.606, 168.004 and 197.673 mW for 25, 30 and 35 V. Its sine reference is 111.900 mW. These are model comparisons. See the [separate 3F36 worksheet](examples/RUN_GUIDE.md) for the shipped designs.
- **Fringing.** For the three-turn inductor with a 0.30 mm gap, the static magnetizing estimate is 1.7955 µH. The 100 Hz 2D open-circuit self-inductance is 2.1846 µH and includes leakage. Both windows give 8.789 A ripple with 24 V applied for 0.8 µs using that optional ramp. The 100 Hz solve agreed with the 10 Hz control within 0.1%. A catalog mating limit and a nominal physical joint represent different assumptions.
- **Device leakage.** At 500 kHz and 100 °C, primary-referred PM_FWX_01 short-circuit inductance from the full complex impedance is 4.065 nH in 2D, 21.130 nH for the horseshoe and 27.848 nH for Coupled foil. The roughly 75 nH boundary value includes test leads. The optional LTspice export freezes the entire device L matrix at a specified frequency, retains DC copper resistances and omits core and AC loss. This circuit will not exactly reproduce a short evaluated with the full AC resistance matrix.
- **Harmonics.** The implied port voltages use retained harmonics. The linear common-flux estimate projects inductance onto the turns vector. Leakage can affect the estimate, and the current waveform does not establish DC bias. See [the voltage and flux checks](HARMONICS_RLC.md#read-the-voltage-and-flux-checks).

## Repeat the checks

Run from the repository root with the Studio dependencies installed. The board and coupled mesh benchmarks can take several minutes. The sweep repeats both meshes across the bondline and gap combinations.

```text
python -m unittest discover -v
python benchmark_mesh_sensitivity.py
python benchmark_mesh_sensitivity.py --case sweep --solver coupled
python benchmark_mesh_sensitivity.py --case board --strict
python maxwell_tests/validation_11_15/studio_targets.py --check
```

For the kit tests, put the repository root on PYTHONPATH and run unittest discovery separately from each kit directory. The 06–10 campaign in progress can continue with its existing inputs. The archived 11–15 driver and its supplied predictions keep their release identifier so a new application version cannot relabel earlier runs.
