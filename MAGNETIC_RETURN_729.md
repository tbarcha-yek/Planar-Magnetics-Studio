# Magnetic return and quadrature losses in Studio 7.29.0

## What changed in the ring calculation

The closed-ring comparison and the Maxwell foil-circuit export now use the nonuniform return field of a matching ER or EQ pair. The outer legs and the openings between them create different fields around the same turn. Eddy currents can close locally in a foil even when its terminal current is zero. The model solves for that heat and for the change in current sharing between parallel foils.

The [ferrite and joint model](MAGNETIC_RETURN.md) supplies the reference potential on the air boundary. The mean field still uses the full meridian mesh. For a symmetric core, departures from the mean are expanded in even angular orders. The scalar potential varies as $\cos(m\theta)$ and the tangential field as $\sin(m\theta)$. Standard includes orders 2 through 24, Fine includes 2 through 40. Each order has zero net terminal current.

In air, the field comes from a scalar potential. In copper, independent edge integrals of the magnetic field give all three components of current from the discrete curl. The solve uses the full stack height, including blank layers and off-center copper. The dissipative part of each foil impedance comes from the integrated squared current density. For every complex drive the sum over foils must agree with the power delivered at the terminals.

### How the window and exterior interact

The exterior scalar field uses an upper quadrant with reflection about the core joint. Let $A$ be the air stiffness, normalized to the full volume, and $T$ the angular mean of the potential on the exposed window boundary. The leading eigenvectors of $T A^{-1} T^T$ give energy-normalized air responses. The reduction retains up to eight on Standard and twelve on Fine.

Let $D$ contain the signed potential differences around each window cell boundary for the retained modes, $G$ be the grounded meridian inverse including $2\pi$, $J$ the cell currents, and $j_0$ the logarithmic reference distribution of a single turn. Each column of $D$ sums to zero. The static response to a redistribution at fixed total ampere-turns $N$ is

$$
q = D^T G (J - N j_0).
$$

For the ring solve, the unknowns include these amplitudes and the foil currents. The window already accounts for $D^T G D$, so the exterior contributes only the remaining part of the normalized energy. Each nonzero angular order contributes its loaded boundary impedance minus its empty-air impedance. The same trace is used for excitation and flux linkage. No measured currents, loss multipliers or fitted turns enter the solve.

**Limits.** This is a reduced, linear, high-permeability model. The ferrite surface potential comes from the reference magnetic circuit. The retained exterior perturbations are odd about the joint and even about the two transverse symmetry planes. The reduction cannot resolve every skew return path. The 2D axisymmetric solver and asymmetric-core fallback retain their original domains. Results for ideal annuli exclude pads, vias and leads.

## Quadrature reporting

For a loss region with Hermitian resistance matrix $R_k$ and peak-current vector $i$, the reported power is $\tfrac12\operatorname{Re}(i^H R_k i)$. A region can have an imaginary off-diagonal term even when these terms cancel in the combined terminal matrix. Discarding it shifts heat between PCB and leads when the drives are in quadrature.

The [Maxwell 11–15 kit](maxwell_tests/validation_11_15/README.md) uses the complex regional forms for board, pins and windings. Generation checks both spatial and winding totals. Its reader can verify an original case and compare its saved solution with current predictions. The original predictions remain available solely to check the old case identity. A new comparison does not alter a solved field.

## Plated PCB model

For **Coupled foil + plated vias**, the mean field on the exposed perimeter can now respond to current redistribution. The sheet basis provides the actual azimuthally averaged current, including eddy currents and link redistribution. This gives a real map $W$ from sheet and depth coefficients $i$ to the scalar amplitudes $q = W i$. Eliminating the amplitudes in the energy expression $q^T q - 2q^T W i$ adds the symmetric correction $-W^T W$ to the inductance before condensation. Spacer fields use the same perturbed source. The open PCB and the comparison fixture with straight leads use their own air boundaries.

The other angular fields in this model still come from the 3D unit-ampere-turn solution, the finite yoke surfaces and the copper current basis. Extending the ring harmonics directly onto open pads and tall pins is sensitive to how the vector potential is continued beyond the foil rim. The plated model restricts the new feedback to the angular mean. Lead and pad losses, especially on open windings, remain uncertain. The lighter **Coupled foil** model retains its original infinite-plane images and prescribed return.

## Reproducible checks

Run these from the repository root in the Studio Python environment.

```sh
python -B -m unittest test_return_reaction test_ring_modes test_coupled_foil test_plated_solver
python -B benchmark_boundary_2026.py --solver plated
python -B -m unittest discover -s maxwell_tests/validation_11_15
```

The scalar tests check energy normalization, zero net excitation, finite differences on all four window walls and elimination against an explicit block system. The ring tests check the curl in air, net current in every order, geometric scaling, symmetry, passivity, direct Joule integration and the individual foil losses against the independent prismatic 07 calculation. That comparison uses a centered, secondary-only case and does not establish accuracy for all drives.

The earlier [archived Maxwell matrix](planar_magnetics_references.py) remains unchanged. With the Standard mesh, the new ring model's R11, R12 and R22 are approximately 7.3%, 11.7% and 9.0% higher than that archive. All three exceed the 5% target. The balanced loss is within 0.2% and the inductance entries within 1%. The old mean-only ring calculation remains available as a regression control through `solve_foils(..., angular_return=False)`. The legacy elementwise resistance check runs on that control. The production field and its separate physical checks are exercised unconditionally on a SciPy installation.
