"""Independent Studio solution for the ER/EQ continuous-ring comparison.

Both calculations use the same winding connections, core and material. Studio
retains its native high-permeability approximation and exterior air domain
for paired halves. E+I uses Studio's axisymmetric angular-fill model.
No measured values or Elmer results enter this calculation.
"""
import numpy as np

from planar_magnetics_core_flux import supports_core_flux
from planar_magnetics_elmer_design import reduce_foils
from planar_magnetics_field import solve_foils
from planar_magnetics_field_geometry import AxisymmetricGeometry
from planar_magnetics_toolkit import core_outline_mmc, core_plate_outline_mmc


def _angular(model, core):
    return core.wound_halves == 2 and model.mu_r > 1.


def reference_name(model, core):
    """Identify which of Studio's two native ring solutions was used."""
    return "Studio angular Fine" if _angular(model, core) else "Studio RZ Fine"


def _geometry(model, core):
    """Restore Studio's nominal outlines in the winding-window datum of the deck."""
    outlines, pole, depth, width = core_outline_mmc(core, mmc=False, max_sagitta_mm=.0005)
    plate = core_plate_outline_mmc(core, mmc=False, max_sagitta_mm=.0005)
    floor, ceiling = model.window_mm
    paired = core.wound_halves == 2
    upper_plate = core.plate_nom if paired else core.plate_h_nom or core.plate_nom
    if not np.allclose(
            [pole, core.dout_nom / 2, width, core.plate_nom, upper_plate, core.window_nom,
             core.window_nom if paired else 0.],
            [model.pole_mm, model.return_mm, model.shell_mm, floor-model.extent_mm[0],
             model.extent_mm[1]-ceiling, model.leg_gap_mm[0]-floor, ceiling-model.leg_gap_mm[1]],
            rtol=0., atol=1e-9):
        raise ValueError("Choose the matching core assembly for the Studio comparison.")

    poles = ((floor, model.pole_gap_mm[0]),)
    legs = ((floor, model.leg_gap_mm[0]),)
    if paired:
        poles += ((model.pole_gap_mm[1], ceiling),)
        legs += ((model.leg_gap_mm[1], ceiling),)
    elif abs(model.pole_gap_mm[1]-ceiling) > 1e-9:
        raise ValueError("The center gap must reach the I plate.")
    plates = ((model.extent_mm[0], floor), (ceiling, model.extent_mm[1]))
    radial = {pole, model.inner_mm, model.outer_mm, model.return_mm, depth, width,
              float(np.hypot(*plate.T).max())}
    axial = {z for pair in (*poles, *legs, *plates, *model.foil_z_mm) for z in pair}
    geometry = AxisymmetricGeometry(
        model.inner_mm, model.outer_mm, model.foil_z_mm,
        tuple(sorted(radial)), tuple(sorted(axial)), model.mu_r, pole,
        poles, legs, plates, tuple(map(tuple, plate)), tuple(map(tuple, outlines[0])))
    if supports_core_flux(geometry) != _angular(model, core):
        raise ValueError("Studio's angular comparison requires symmetric ferrite halves.")
    return geometry


def reference(model, core):
    """Studio Fine impedance, branch currents and Hermitian foil loss forms."""
    field = solve_foils(_geometry(model, core), model.frequency_hz, 1. / model.sigma,
                        refinement=1.6, core_mesh="fine" if _angular(model, core) else None)
    return reduce_foils(model, field)
