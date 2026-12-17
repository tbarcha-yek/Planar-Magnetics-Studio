# Magnetic return in Studio 7.26.0

The Coupled foil, Coupled foil + plated vias and closed-ring solvers now keep the same 3D ferrite path for matching ER and EQ halves as the post gap closes. An insulating bond separates the outer return legs too. In earlier releases even a nanometre of separation changed the entire magnetic domain.

In **Design review → AC resistance**, choose a Coupled foil model and open **Drive and model**. Check **Magnetic return**, **Post separation** and **Return leg separation**. The gap input is the *total* material removed from the post. For a 0.30 mm cut and 25 µm adhesive, the two separations should read 325 and 25 µm. The PCB and lower half keep their original coordinates.

This release also guards reuse of a solved AC matrix after a change to the winding layout, core, gap, adhesive, material or placement. For a drive-only change, pass the same design arguments to `acr_field_result`. If the physical design changes, recompute the matrix. The 1D operating-point warning now covers a bondline even with no post cut.

## What the field model solves

For each quadrant of the upper half, the solver finds the ferrite potential from the static, linear equation $\nabla\cdot(\mu\nabla V)=0$. The reference magnetizing excitation is one ampere-turn. Let $g$ be the post cut and $a$ the adhesive thickness. Symmetry puts the potential reference halfway through the adhesive. The two lengths of nonmagnetic material in the upper half are

$$
s_{p} = (g+a)/2, \qquad s_{l}=a/2 .
$$

For a face cell with physical area $A$ and remaining ferrite cell height $\Delta z$, the conductance in a magnetic scalar-potential network, in henries with SI dimensions, is

$$
G = \frac{\mu_0\mu_r A}{\Delta z/2 + \mu_r s}.
$$

The post and leg boundary fluxes use this conductance with the corresponding potential differences to ½ and 0 A·turn. Each return leg retains its actual footprint. The axial post mesh follows the remaining post height after grinding. The yoke and leg lengths are unchanged. With $s=0$ the same equations give the touching-face boundary. No thin air cells or fitted multipliers are required. Near complete post removal, the iterative solver preconditions the strongly coupled axial columns together.

The 3D air problem uses those potentials on the return surfaces. Across a thin joint it reconstructs the potential using the series division of magnetomotive force. The circular post's mean potential develops a steep ramp. To avoid smearing this ramp, the solver subtracts its discretized trace on the post and inserts the analytical ramp there. Differences at consecutive window faces integrate the overlap with the actual joint. The outer legs and non-axisymmetric harmonics retain the Cartesian field resolution.

The four window walls together carry one normalized ampere-turn. The same distribution drives the window field and measures flux linkage, preserving reciprocity. The direct permeance term represents the series path through ferrite and joint columns. The separate window solution supplies fringing and leakage. The angular correction removes the mean already represented in the window. The straight-pin field, wall images and return integrals all use the same symmetry plane.

## Scope

- This is a high-permeability, linear magnetic approximation. The ferrite graph neglects flux escaping through its side surfaces when finding the return potentials. The air solve uses those potentials without feeding the leakage back into the ferrite graph. The model assumes a nonmagnetic bond of uniform thickness.
- Asymmetric assemblies including ER + I keep the full axisymmetric return. Air with relative permeability one uses the air-domain model. The 3D approximation for ferrites is unreliable for custom materials near unity permeability. Use the 2D field solver to study that limit.
- Large cuts, dominant adhesive gaps, laterally misaligned halves, saturation, DC bias and local loss at foil edges need separate investigation. The code does not infer a manufacturing joint from catalog inductance for the coupled solve.
- This change applies to the winding-field calculations. The ordinary 1D loss calculations still omit the spatial fringing field. The catalog magnetizing-inductance model, harmonic truncation and circuit export are separate calculations.

## Reproduce

Run from the project directory with the Python dependencies in [README.md](README.md). The first command checks the zero-gap limit, bondline, reflection, power balance, matrix reuse and passivity.

```sh
python -m unittest test_core_flux test_gap_continuity
python benchmark_magnetic_return.py --solver plated
python benchmark_magnetic_return.py --solver plated --mesh fine --archived
python benchmark_magnetic_return.py --solver coupled --mesh fine --archived
python benchmark_magnetic_return.py --grid-check
python benchmark_magnetic_return.py --grid-check --mesh fine
python benchmark_boundary_2026.py
python benchmark_boundary_2026.py --mesh fine
```

The Fine plated solve can use several gigabytes. Run the large benchmarks sequentially. The benchmark reads stored observations only for reporting. No Maxwell measurement is used to set a solver parameter.

### Source files

- [Ferrite and joint columns](planar_magnetics_core_flux.py)
- [Air field and post trace](planar_magnetics_air_return.py)
- [Window return source](planar_magnetics_return.py)
- [Coupled copper solver](planar_magnetics_coupled.py)
- [Winding reduction and model selection](planar_magnetics_field_network.py)
