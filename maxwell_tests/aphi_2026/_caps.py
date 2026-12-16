# -*- coding: utf-8 -*-
"""C2 copper pads. Dimensions shared by the EDB builder and field masks, in mm."""
import math


CAP_CENTERS = (("IN", 2.581950, 10.745890), ("OUT", -2.581950, 10.745890))
CAP_RADIUS = .9775
CAP_BOTTOM = 2.040
CAP_TOP = 2.140


def add_caps(spec):
    """Add only the two S1 electrodes. Keep the PCB, apertures and foil stack intact."""
    layers = spec["layers"]
    if (spec.get("port_pins") != {"S1": (1,)} or "contact_layer" in spec or
            layers[0]["name"] != "L01" or
            not abs(layers[0]["z_mm"] + layers[0]["thickness_mm"] - CAP_BOTTOM) < 1.e-9):
        raise ValueError("C2 requires the original PCB and a single open-primary S1 drive.")
    centers = {}
    for side, x, y in CAP_CENTERS:
        # These are the two R2 lead centers, rounded to a nanometre. V008
        # is the winding link and must stay clear of both contacts.
        index = 6 if side == "IN" else 8
        target = spec["sites"][index]
        if (target["winding"], target["kind"]) != ("S1", side.lower()):
            raise ValueError("Incorrect C2 terminal on V%03d." % (index + 1))
        for i, site in enumerate(spec["sites"]):
            for bx, by in site["barrels"]:
                distance = math.hypot(bx - x, by - y)
                if i == index:
                    if not distance + .5 * spec["drill_mm"] < CAP_RADIUS:
                        raise ValueError("C2 %s misses a barrel rim." % side)
                elif not distance > CAP_RADIUS + .5 * spec["land_diameter_mm"]:
                    raise ValueError("C2 %s touches another land on V%03d." % (side, i + 1))
        centers[side.lower()] = (x, y)
    spec["contact_layer"] = dict(name="PM_S1_Caps", z_mm=CAP_BOTTOM,
                                 thickness_mm=round(CAP_TOP - CAP_BOTTOM, 6),
                                 centers_mm={"S1": centers})
    spec["contact_diameter_mm"] = 2. * CAP_RADIUS
    spec["contact_offset_mm"] = 0.
