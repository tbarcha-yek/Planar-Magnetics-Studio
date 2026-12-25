# ER23 model comparison

Studio 7.35 keeps the existing winding solver and its normal via calculation as the defaults. The **V3z · ER23 comparison** window is an opt-in experiment. Its choices have no effect on the design file, operating-point analysis, exports or circuit models outside this window.

## Try a board

1. Open [X01](examples/elmer/X01.json) or [X02](examples/elmer/X02.json). Keep the original centered stack, ER23/3.6/13 core, 3C95_simple linear magnetic material, 500 kHz and 100 °C.
2. Go to **Design review → Analysis → V3z · ER23 comparison**. The window captures the current design. Reopen it after editing the board.
3. Start with **OPP** and **Natural sharing**. Inspect **Branches** and the PCB and Wall totals in **Loss**. Pick **E3 common split** to hold the individual foil currents fixed. The two branch columns should now agree.
4. Switch to **S** to see proximity heating on the primary with zero primary transport current. Try **Q** and −90° to see the effect of the imaginary regional cross terms. Select **CM** and inspect the separate via and lead rows before interpreting either total.
5. **Save current CSV…** exports the displayed operating point with its current convention, complex peak commands and full precision. Differences are V3z minus S0, normalized by the magnitude of S0 where meaningful. A dash means that a relative difference is undefined or inappropriate.

Both layouts have eight active 70 µm foils and 32 barrels. X02 has three blank layers and ends at L11. The window checks physical and electrical inputs against the supplied fixtures. A design outside these bounds leaves the window unavailable. A different geometry or frequency needs new field operators. There is no nearest-board or frequency interpolation.

## Currents and terminal planes

| Preset | Primary peak | Secondary peak |
| --- | ---: | ---: |
| P | 1 A | 0 A |
| S | 0 A | 1 A |
| Q | 1 A | 2 A at +90° |
| OPP | 1 A | 2 A at 180° |
| CM | 2 A | 1 A in phase |

The free inputs accept nonnegative peak amplitudes and the secondary phase relative to the primary. Magnitude changes scale a linear solution. They do not change material state or check core saturation.

- **S0** is Studio's standard plated, top-fed coupled solution with straight leads to the wall. Its terminal plane can differ from a board-only operating-point model.
- **V3z** is the experimental distributed conductor and refined magnetic-return model. Both models use archived linear operators for these two designs. Each evaluation computes new branch phasors, cross terms and heat from those operators. It does not launch Elmer or fit a correction to reference losses.
- **Natural sharing** finds the current split of each network under equal voltages at the parallel connections. **E3 common split** prescribes the same eight complex foil commands for each model. E3 is a controlled comparison for heat and current. Its constrained sources can supply additional work.
- **Passive ports** always show each model's equal-voltage reduction, including while E3 heating is displayed. Wall includes PCB and leads. PCB includes pads and barrel copper. The P and S foil subtotals exclude the barrels and leads. Totals overlap and should never be added to their component rows.

## What the matrices mean

The 8 × 8 complex branch impedance is Z. Let A carry the nominal turn currents and N span the two zero-net-current loops. With natural sharing, the map C obeys C = A + N X and Nᵀ Z C = 0. Studio computes Zport = Aᵀ Z C, RAC = Re Zport and L = Im Zport / (2πf). The leakage quantity Lopp uses [1, −2]ᵀ L [1, −2], expressed in nH per unit primary-current normalization.

For a given current map U, the heat form of region k is G′k = Uᴴ Gk U. With peak phasors p and s the dissipated power in watts is

    0.5 G′11 |p|² + 0.5 G′22 |s|² + Re(G′12) Re(p* s) − Im(G′12) Im(p* s)

Here p* denotes the complex conjugate. The signed regional contributions in **Re G12** and **Im G12** explain the cross term. Negative contributions are allowed even though physical losses are nonnegative. In natural sharing the real contributions sum to passive R12, while the imaginary contributions sum to zero up to roundoff. E3 uses U equal to the fixed command map. The E3 sum is then a constrained cross term.

**Checks** covers file integrity on load, finite values, reciprocity, Hermitian symmetry, nonnegative loss forms, branch and port work, current conservation, loop voltage and driven power closure. The two solvers can agree on total loss and disagree on its location. These self-checks and the S0-to-V3z change are separate from a 5% accuracy comparison to independent field solutions. In particular, the experimental via and lead heat estimates remain under investigation.

## Reproduce a comparison

Use the same Python environment as Studio. Choose new output paths.

```powershell
py benchmark_v3z.py comparison
py benchmark_v3z.py fresh --case X01 --rebuild-studio
py -m unittest -v test_v3z test_v3z_workflow
```

The first command exports both boards, five drives and two sharing methods. The second reassembles the standard Studio operator and may take several minutes. Each CSV distinguishes a layer such as L11 in mW from an inductance such as L11 in µH by its section and unit.

The files in [v3z_models](v3z_models) contain 8 × 8 impedance, twelve 8 × 8 regional Joule matrices, turn and loop maps, the V3z drive basis or the S0 design description. Complex entries use real and imaginary pairs. The regional order is eight foils, P and S barrel groups, then P and S leads. Impedance and heat forms use Ω. The delivered checksums cover all four files with LF line endings.

For a developer audit, `py v3z_models/rebuild_studio.py rebuilt` writes new S0 files to a separate folder. The optional V3z extraction script takes an original Stage2V archive with its checksums and a new destination. It is not needed to run Studio. Regenerated floating-point arrays should be compared numerically. Never replace a bundled model with different geometry while retaining its identifier.
