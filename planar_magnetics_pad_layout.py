"""Prepare the device copper and port locations for Maxwell's EDB layout import."""
import math

import planar_magnetics_toolkit as pm


def _xy(point):
    # Round below EDB's geometric resolution. libm/NumPy last-bit differences
    # should not change a saved script for the same design.
    return tuple(round(float(v), 9) or 0. for v in point)


def _contour(segments):
    return [(kind, *(_xy(point) for point in points))
            for kind, *points in segments]


def layout_spec(d, plan, stack, pcb_margin, temp_C):
    """Serialize the native copper boundaries and full-height barrel geometry in mm."""
    placements, vias, meta = pm.assemble_stack3d(d, plan, stack)
    board = pm.pcb_geometry(d, meta, pcb_margin)
    if not math.isfinite(stack.er) or stack.er <= 0:
        raise ValueError("The pad-port layout requires a positive finite dielectric permittivity.")
    t = pm.CU_WEIGHTS_UM[stack.cu_weight] / 1000.
    pitch = t + stack.dielectric_mm
    n = len(stack.layer_windings)
    layers = []
    for i in range(n):
        z = (n - 1 - i) * pitch
        layers.append(dict(name="L%02d" % (i + 1), signal=True, z_mm=z, thickness_mm=t))
        if i < n - 1:
            layers.append(dict(name="D%02d" % (i + 1), signal=False,
                               z_mm=z-stack.dielectric_mm, thickness_mm=stack.dielectric_mm))
    if d.via_drill_mm is None:
        # Legacy geometry is a solid column. The contact fits wholly on its top face.
        drill = 2 * meta["via_cyl_r"]
        land, percent, offset, contact = drill, 100., 0., drill * .75
    else:
        drill = d.via_drill_mm
        land = drill + .35  # Same through-pad artwork as the KiCad export.
        percent = 200 * (d.via_plating_um / 1000.) / drill
        if not 0 < percent < 100:
            raise ValueError("Via plating must leave a positive finished hole for the pad-port layout.")
        # A finite contact patch, embedded within the existing annular copper.
        # Its centre lies halfway across the outer annulus (outside the original drill).
        offset = (drill + land) / 4
        contact = .8 * (land - drill) / 2
    square = [(-board["half"], -board["half"]), (board["half"], -board["half"]),
              (board["half"], board["half"]), (-board["half"], board["half"])]
    r = board["hole_r"]
    bore = [("arc", (r, 0.), (0., r), (-r, 0.)), ("arc", (-r, 0.), (0., -r), (r, 0.))]
    return {
        "windings": [(w.name, "PM_W%02d" % (i + 1)) for i, w in enumerate(plan.windings)],
        "layers": layers,
        "foils": [dict(layer="L%02d" % (p.layer+1), winding=p.winding,
                       contour=_contour(pm.winding_segments(d, p.rot_deg))) for p in placements],
        "sites": [dict(winding=v.winding, kind=v.kind,
                       barrels=[_xy((x, y)) for x, y, _ in pm._site_barrels(d, v.angle_deg)])
                  for v in vias],
        "outline": _contour([("line", p, square[(i+1) % 4]) for i, p in enumerate(square)]),
        "cutouts": [_contour(bore)] + [_contour(pm._slot_segments(board, side)) for side in (-1, 1)],
        "er": float(stack.er), "sigma_S_m": float(1000. / pm._rho_cu(temp_C)),
        "drill_mm": float(drill), "land_diameter_mm": float(land), "plating_percent": float(percent),
        "contact_offset_mm": float(offset), "contact_diameter_mm": float(contact),
    }


def jumper_barrel_contacts(spec):
    """Use the jumper model's bare barrel OD and contact its top copper wall.

    The legacy model also includes the winding-contour copper at connected foil
    elevations. Only the annular lands protruding outside the barrel are removed.
    """
    diameter = spec["drill_mm"]
    if spec["plating_percent"] == 100.:
        return dict(land_diameter_mm=diameter, contact_offset_mm=0.,
                    contact_diameter_mm=.75 * diameter)
    wall = .5 * diameter * spec["plating_percent"] / 100.
    return dict(land_diameter_mm=diameter,
                contact_offset_mm=.5 * (diameter - wall),
                contact_diameter_mm=.8 * wall)
