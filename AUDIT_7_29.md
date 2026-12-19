# Planar Magnetics Studio 7.29.0 audit

The release checks cover the desktop application, numerical solvers, design rules, exports and both Maxwell validation packages. The [magnetic return note](MAGNETIC_RETURN_729.md) explains which approximations apply to each winding model.

## Results

| Check | Result |
|---|---|
| Studio unit and integration tests | 830 distinct tests passed, including display tests run with Tk on a virtual X display |
| Maxwell foil circuit | 50 offline tests passed |
| Maxwell experiments 11–15 | 51 offline tests passed in the source tree and again with the extracted package |
| Switching waveforms and RLC | 22 harmonic studies across five designs, maximum absolute power residual below 2.2 × 10⁻¹³ W |
| Frequency sweeps | Ten 31-point sweeps, fixed and recomputed winding matrices, nonnegative sampled port resistance |
| GUI round trips | Five designs loaded, stepped through the wizard, saved and checked against their stack settings |
| Board exports | Five KiCad 10.0.8 zone refills and drill exports, zero DRC violations and zero unconnected items |
| DXF and circuit exports | Five clean DXF audits, positive resistance and inductance checks, floating capacitance matrices with one common-mode null |
| Solver scripts | 30 generated Maxwell and Q3D scripts parsed. The campaign ZIP passed its source and CRC checks and two builds were byte-identical |

The 931-test count excludes repeated runs. The primary test environment used Linux and Python 3.12. The desktop checks used Python 3.13 and Tk 8.6. The audit did not run AEDT, LTspice or Windows. Generated scripts and synthetic solver readbacks cannot establish the behavior of those applications on a licensed installation.

The PM_FWX_01 sample triggers Studio's separate clearance notice. A P1 via is 0.290 mm from another P1 turn, below the 0.300 mm design target. KiCad's connectivity and rule checks do not resolve this same-winding manufacturing preference. The sample geometry was preserved for comparison.

## Standard mesh and archived references

The following comparison uses the repository's existing Maxwell 2026 boundary reference, including pins, at 500 kHz and 100 °C. The current basis is positive circulation for both windings. These predictions were generated independently of the reference data.

| Resistance | Studio, mΩ | Archived Maxwell, mΩ | Difference |
|---|---:|---:|---:|
| R11 | 54.32350 | 52.69601 | +3.09% |
| R12 | 11.78727 | 11.36188 | +3.74% |
| R22 | 8.42213 | 8.21261 | +2.55% |

The generalized eigenvalues of this pair give a **+1.64% to +3.21%** difference in total loss across current ratios and phases for the two real symmetric terminal matrices. The bound is specific to these two matrices. It does not bound regional heat, other geometries, or the error relative to a physical transformer.

The older closed-ring resistance archive is a different comparison. The revised ring calculation is 7–12% high on those three resistance entries. The archived balanced loss and inductance checks still pass. Both the historical mean-field control and the new angular solve are exercised. The angular solve also has a per-foil check against a separate prismatic calculation. A uniform 5% agreement claim across models would be premature.

## Other fixes exercised

- The PCB and lead losses retain opposite imaginary cross terms in quadrature. At 1 A and +2.5j A peak the PCB contribution is 7.84 µW below the sum of its independent-drive contributions. Leads are 7.84 µW above. The total remains 53.480895 mW.
- The updated reader checks original case manifests before it applies the new prediction table. Mixed old and new series reads use one Studio version for the matrix.
- The 1D waveform estimate now integrates the unresolved layer fields with the joint waveform breakpoints. In a test with unequal 0.5% and 2.6% edges, the 40-harmonic result went from +23.95% to −0.29% relative to 4,000 harmonics. This remains an estimate of the tail. The separate Harmonics & RLC solver retains its explicit cutoff.
- Complete reference matrices are checked for reciprocity and passivity. A simultaneous reversal of all winding currents preserves the matching heat case.
- The bondline is carried through capacitance, Q3D and LTspice calculations. Additional tests cover the half-ounce KiCad layer thickness, design warnings and core-loss selection in new Maxwell exports.

## Running the checks

Use a display for GUI tests. Running headless skips desktop cases. The optional fine PCB solves can require significant memory. Run full-board solves one at a time on smaller machines.

```sh
python -B -m unittest discover
python -B -m unittest discover -s maxwell_tests/foil_circuit
python -B -m unittest discover -s maxwell_tests/validation_11_15
python -B benchmark_boundary_2026.py --solver plated
```

The [campaign README](maxwell_tests/validation_11_15/README.md) covers updating an existing result series without rerunning the field solver.
