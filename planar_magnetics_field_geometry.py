"""Geometry for the axisymmetric winding-loss estimate, all dimensions in mm.

Flux entering an ER/EQ yoke can spread over its whole angular width near the
pole; only the two return legs carry flux farther out. A full ferrite disk and
a solid annular shell do not have the cross-sections of that path. For each
radius use the fraction of its circumference occupied by the actual nominal
yoke or leg outlines. The azimuthal sectors act in parallel for radial and
axial H, giving mu_eff = 1 + fill * (mu_ferrite - 1). This preserves ferrite
area and plate width, but averages away azimuthal flux crowding at the legs.
"""

from dataclasses import dataclass

import numpy as np


def _angular_fraction(polygon, radii):
    """Fraction of each circle lying inside a single closed polygon.

    A radial ray crossing a polygon edge outside the circle contributes the
    signed angle swept by that edge. Subtract the portion of each edge inside
    the circle, found by intersecting its line segment with the disk. This
    avoids an angular sampling grid and handles the rounded leg-tip recess.
    """
    vertices = np.asarray(polygon)
    a = vertices
    d = np.roll(vertices, -1, axis=0) - a
    lengths2 = np.einsum("ij,ij->i", d, d)
    nonzero = lengths2 > 1e-24
    a, d, lengths2 = a[nonzero], d[nonzero], lengths2[nonzero]
    cross = a[:, 0] * d[:, 1] - a[:, 1] * d[:, 0]
    aa = np.einsum("ij,ij->i", a, a)
    ad = np.einsum("ij,ij->i", a, d)
    angle = np.arctan2(cross, aa + ad).sum()
    disc = ad**2 - lengths2 * (aa - radii[:, None]**2)
    span = np.sqrt(np.maximum(disc, 0.))
    enter = np.clip((-ad - span) / lengths2, 0., 1.)
    leave = np.clip((-ad + span) / lengths2, 0., 1.)
    dot = aa + (enter + leave) * ad + (enter * leave) * lengths2
    inside_angle = np.arctan2((leave - enter) * cross, dot)
    return np.clip(np.abs(angle - inside_angle.sum(axis=1)) / (2 * np.pi), 0., 1.)


def dielectric_spans_mm(foil_z_mm):
    """Contiguous dielectric spans between active copper faces, top down."""
    foils = sorted(foil_z_mm, key=lambda limits: limits[0], reverse=True)
    return tuple((lower[1], upper[0]) for upper, lower in zip(foils, foils[1:]))


@dataclass(frozen=True)
class AxisymmetricGeometry:
    foil_inner_mm: float
    foil_outer_mm: float
    foil_z_mm: tuple                 # (bottom, top), in top-down active-layer order
    radial_breaks_mm: tuple
    axial_breaks_mm: tuple
    mu_r: float
    pole_radius_mm: float
    pole_z_mm: tuple
    leg_z_mm: tuple
    plate_z_mm: tuple
    plate_polygon_mm: tuple
    one_leg_polygon_mm: tuple

    @property
    def spacer_z_mm(self):
        """Dielectric spans between successive active copper faces, top down.

        An unused layer contains no metal, so the surrounding dielectric
        forms one continuous span. External PCB-to-core clearance is excluded.
        """
        return dielectric_spans_mm(self.foil_z_mm)

    def permeability(self, r_mm, z_mm):
        """Relative permeability at broadcastable radial/axial coordinates."""
        r, z = np.asarray(r_mm), np.asarray(z_mm)
        radii, inverse = np.unique(r, return_inverse=True)
        plate = _angular_fraction(self.plate_polygon_mm, radii)[inverse].reshape(r.shape)
        # Both legs are mirror images. Each occupies a disjoint angular sector.
        legs = np.clip(2 * _angular_fraction(self.one_leg_polygon_mm, radii), 0., 1.)
        legs = legs[inverse].reshape(r.shape)
        fill = np.zeros(np.broadcast_shapes(r.shape, z.shape))
        for ranges, radial_fill in ((self.plate_z_mm, plate), (self.leg_z_mm, legs),
                                    (self.pole_z_mm, r < self.pole_radius_mm)):
            for bottom, top in ranges:
                fill += radial_fill * ((z >= bottom) & (z < top))
        return 1. + (self.mu_r - 1.) * np.clip(fill, 0., 1.)


def build_geometry(d, stack, core, mat, gap_mm=0., t_adh_um=0.,
                   pcb_bottom_clearance_mm=None):
    """Use the nominal solid and placement definitions of the Maxwell export.

    z=0 is the bottom of the PCB, including blank layer positions. Gap is
    the total material removed from the post. Adhesive raises the upper
    core piece relative to the lower one at both center and return joints.
    """
    from planar_magnetics_toolkit import (
        BLANK_LAYER, CU_WEIGHTS_UM, core_outline_mmc,
        core_plate_outline_mmc, validate_center_gap,
    )
    gap = float(gap_mm or 0.)
    validate_center_gap(core, gap)
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("Adhesive thickness must be finite and nonnegative")
    # The usual UI path supplies a material. Programmatic calls without one
    # use the nominal permeability of the bundled 3F36 inductor material.
    if mat is None:
        from planar_magnetics_toolkit import CORE_MATERIALS
        mu = CORE_MATERIALS["ER23/3.6/13"]["3F36"]["mu_i"]
    elif mat.get("A_L_model") == "mu_i_chain":
        mu = mat.get("mu_i")
    else:
        mu = mat.get("mu_e", mat.get("mu_i"))  # legacy AEDT material convention
    if mu is None or not np.isfinite(mu) or mu <= 0:
        raise ValueError("The 2D winding-loss solver requires positive material permeability")
    window = core.window_total_nom
    thick = CU_WEIGHTS_UM[stack.cu_weight] / 1000.
    pitch = thick + stack.dielectric_mm
    height = stack.total_thickness_mm()
    clearance = (window - height) / 2 if pcb_bottom_clearance_mm is None else pcb_bottom_clearance_mm
    if not np.isfinite(clearance) or clearance < -1e-9 or clearance + height > window + 1e-9:
        raise ValueError("Stack and bottom clearance must fit in the nominal core window")
    n = len(stack.layer_windings)
    foils = tuple(((n-i-1)*pitch, (n-i-1)*pitch+thick)
                  for i, name in enumerate(stack.layer_windings) if name != BLANK_LAYER)
    if not foils or not 0 < d.r_in_win < d.r_out_win:
        raise ValueError("The 2D winding-loss solver needs nonempty annular copper")

    floor = -clearance
    lower_joint = floor + core.window_nom
    upper_joint = lower_joint + t_adh_um * 1e-3
    two_halves = core.wound_halves == 2
    recess = gap / core.wound_halves
    poles = [(floor, lower_joint - recess)]
    legs = [(floor, lower_joint)]
    plates = [(floor-core.plate_nom, floor)]
    if two_halves:
        ceiling = upper_joint + core.window_nom
        poles.append((upper_joint + recess, ceiling))
        legs.append((upper_joint, ceiling))
        plates.append((ceiling, ceiling + core.plate_nom))
    else:
        plates.append((upper_joint, upper_joint + (core.plate_h_nom or core.plate_nom)))

    outlines, pole_r, half_depth, half_width = core_outline_mmc(core, mmc=False, max_sagitta_mm=0.0005)
    plate = core_plate_outline_mmc(core, mmc=False, max_sagitta_mm=0.0005)
    # Profile radius at the face, the window and the rounded yoke corners.
    r_bound = sorted({pole_r, d.r_in_win, d.r_out_win, core.dout_nom/2,
                      half_depth, half_width, float(np.hypot(plate[:, 0], plate[:, 1]).max())})
    z_bound = sorted({v for pair in (*poles, *legs, *plates, *foils) for v in pair})
    return AxisymmetricGeometry(
        d.r_in_win, d.r_out_win, foils, tuple(r_bound), tuple(z_bound), float(mu),
        pole_r, tuple(poles), tuple(legs), tuple(plates),
        tuple(map(tuple, plate)), tuple(map(tuple, outlines[0])),
    )
