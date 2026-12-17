# Transverse foil currents in Studio 7.27.0

A foil can carry induced currents even when its terminal current is zero. An in-plane magnetic field can drive current one way on the upper surface and the opposite way on the lower surface. These currents turn through the thickness near free edges. Studio now includes this path in **Coupled foil** and **Coupled foil + plated vias**.

## What to look at

In **Design review → AC resistance**, select a Coupled foil solver, choose a mesh and recompute. Open **Drive and model**. **Foil Jz loss** is the heat dissipated by the through-thickness component of current in the foils, in µW. The table reports its total and winding breakdown. **Foil Jz loss by layer** lists the whole foil and included Jz subtotal in the same units for each active layer. Barrel and lead currents remain separate. Changing the available paths also changes current in the plane, which can account for a larger change in total heating than the Jz subtotal itself.

For PM_FWX_01 at 500 kHz and 100 °C, enter P1 at zero and S1 at 0.70710678 A RMS to reproduce a 1 A peak sine. The main report uses device terminals. Use the board benchmark below for the straight-lead fixture, which has a different current distribution.

The calculation uses no fitted Maxwell corrections. The 1D network, axisymmetric 2D solver, closed rings, and older horseshoe solver keep their previous current spaces. Harmonics & RLC uses the new foil model whenever either Coupled foil option is selected. The terminal convention for each analysis is unchanged.

## What changed in the field equations

Let $u$ measure fractional depth from the lower face of a foil of thickness $t$. The normalized polynomials are $p_n(u)=\sqrt{2n+1} P_n(2u-1)$. For each new planar bond pattern $G=(G_x,G_y)$ and each nonconstant depth function the solver adds one coefficient shared by two current components.

$$
F_n(u) = \int_0^u p_n(s)\,ds,\qquad
J_{xy}=G\,p_n(u)/t,\qquad J_z=-\operatorname{div}_{xy}(G) F_n(u).
$$

This is the curl of $T=(G_y,-G_x,0)F_n(u)$. Since $n\ge 1$, both face values of $F_n$ vanish. No current passes through a free foil face and the new modes carry zero net transport. At each node, the horizontal bond flux integrated through any slice of the foil cancels the change in vertical flux through the slice. The gradient patterns have no bond across the slit or into an electrode. The existing via contact modes continue to carry the actual injection at plated rims.

The spatial patterns use gradients of potentials on the occupied sheet graph. They include two uniform directions, radial and angular variation, an angle unwrapped at the slit, and localized functions at the inner and outer rims and terminal pads. The Standard mesh has up to 25 independent spatial patterns per foil. Fine has up to 37. A rank check removes dependent patterns. Standard uses two nonconstant depth functions per pattern and Fine uses three. Constant-depth coefficients are excluded from the extra modes in both AC and DC calculations.

For two patterns $G_i,G_j$ with the same resistivity $\rho$, the additional vertical resistance term is

$$
R^{z}_{in,jm}=\rho\,t\int_0^1 F_n F_m\,du
\int_{\mathrm{foil}}(\operatorname{div}G_i)(\operatorname{div}G_j)\,dA.
$$

The in-plane term retains all cross terms with the original sheet currents. Both contributions are integrated over each of the three disjoint foil zones. The solver uses the resulting real resistance matrix and reciprocal magnetic inductance matrix in a single complex system before reducing sheets in series and parallel. For RMS port phasors $I$, the sum of winding losses agrees with $I^\mathrm{H} R I$. Heat from an open winding is therefore possible without a net port current.

The field calculation includes the following contributions.

- The planar moments enter the existing annular window, angular harmonics, ferrite return and via coupling. A transverse mode can have nonzero circulation at an individual height. Its depth integral is zero. Only the transport term supplies net ampere-turns.
- The vertical moments use the free-space magnetic kernel in the same Fourier coordinates. The longitudinal Fourier current obeys $i k G_\parallel=\widehat{\operatorname{div}G}$. Only the transverse Fourier component of the new modes excites the reflected field from an infinite horizontal magnetic plane. The finite-yoke solver already uses that component.
- The magnetic energy includes vertical coupling between foils and reciprocal linkage to downward currents in vias and straight pins. The simple axial wire model samples each contact at the layer midplane. The plated model uses the panel heights, angular moments and actual tap intervals. In the magnetic return calculation the axial gauge has $A_z=0$, so its linkage is represented by the planar part of each closed mode.

## Limits and checks

- The model approximates the foil outline and current gradients on a finite grid. The number of gradient functions and thickness orders is limited. Edge peaks, the exact copper fillet where a foil meets a via, and fine-scale currents around each rim require more resolution. Jz heat is a sensitivity diagnostic. It cannot establish a peak temperature or a safe local current density.
- The model is linear and magnetoquasistatic. It does not resolve displacement current through the dielectric in this solve. The separate distributed RLC calculation still treats capacitances as circuit elements. The assumptions of the [magnetic return](MAGNETIC_RETURN.md) and [plated via model](PLATED_VIAS.md) still apply.
- The tests check local charge conservation, no flux through free faces, the analytical strip, magnetic self and mutual integrals, cylinder polarity, cancellation of the exterior field for a purely longitudinal mode, reciprocity, passivity, DC transport, complex-drive power balance and the normal share of regional heat. These checks establish implementation consistency. Each new device still needs validation against independent field results or measurements.

## Reproduce

Use the dependencies in [README.md](README.md). Run the large benchmarks one at a time. The Fine plated model needs several gigabytes of memory.

~~~sh
python -m unittest test_transverse_strip test_transverse_field test_transverse_ports
python benchmark_transverse.py
python benchmark_foil_edges.py
python benchmark_foil_edges.py --mesh fine
python benchmark_open_primary.py fine
python benchmark_magnetic_return.py --solver plated --mesh fine --archived
python benchmark_magnetic_return.py --solver coupled --mesh fine --archived
~~~

The [open-primary diagnostic](benchmark_open_primary.py) uses a disk of radius 9.525 mm to separate the foil body from its tabs. It integrates partial planar bonds and samples vertical current at nodes. Each level includes the barrel walls within its copper thickness. The other wall segments appear in the intervening gaps or end stubs. The straight cuts in the Studio field profile separate opposite, facing and tip regions. The tip region can cover a different share of the tab on each rotated foil. Use identical masks for comparisons.

The toolkit exposes `P_z_W` in `matrix_copper_loss`, its winding entries and the active foils in `stackup_field_profile`. It is already included in `P_W`. The arrays `transverse_ohm` and `transverse_imag_ohm` store the real and imaginary parts of a Hermitian port matrix per active foil, with owners in `transverse_owners`. No vertical subtotal is reported for a solver that omits these paths.
