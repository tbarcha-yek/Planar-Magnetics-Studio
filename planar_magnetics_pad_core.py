"""Nominal ferrite cross sections for a Maxwell pad-port layout, in board coordinates."""
import math

import planar_magnetics_toolkit as pm
from planar_magnetics_pad_layout import _contour


def _plate_contour(core):
    """Circular corner fillets on the same plate footprint as the native Maxwell core."""
    x, y = core.a_nom / 2., core.bd_nom / 2.
    radius = min(core.r_outer, x, y)
    corners = [(x, y), (-x, y), (-x, -y), (x, -y)]
    if radius <= 0:
        return _contour([("line", corners[i-1], p) for i, p in enumerate(corners)])
    inset = radius * (1 - math.sqrt(.5))
    runs = []
    for i, (cx, cy) in enumerate(corners):
        sx, sy = math.copysign(1, cx), math.copysign(1, cy)
        if i % 2 == 0:
            start, end = (cx, -cy + sy * radius), (cx, cy - sy * radius)
            after = (cx - sx * radius, cy)
        else:
            start, end = (-cx + sx * radius, cy), (cx - sx * radius, cy)
            after = (cx, cy - sy * radius)
        if start != end:
            runs.append(("line", start, end))
        runs.append(("arc", end, (cx - sx * inset, cy - sy * inset), after))
    return _contour(runs)


def core_slabs(core, stack, gap_mm=0., t_adh_um=0., pcb_bottom_clearance_mm=None):
    """Return increasing, non-overlapping ferrite slabs. Air-only intervals are omitted.

    z=0 is the bottom of the PCB. Every contour is a distinct piece of
    ferrite at that elevation. The ground gap removes only the centre pole,
    and the adhesive separates the complete mating faces.
    """
    pm.validate_center_gap(core, gap_mm)
    if not math.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("The bondline must be finite and nonnegative.")
    window = core.window_total_nom
    board = stack.total_thickness_mm()
    clearance = (window - board) / 2 if pcb_bottom_clearance_mm is None else pcb_bottom_clearance_mm
    if not math.isfinite(clearance) or clearance < 0 or clearance + board > window:
        raise ValueError("The PCB and bottom clearance must fit in the nominal core window.")

    floor = -clearance
    joint = floor + core.window_h_nom
    upper = joint + t_adh_um / 1000.
    symmetric = core.wound_halves == 2
    recess = gap_mm / core.wound_halves
    radius = core.din_nom / 2.
    pole = _contour([("arc", (radius, 0), (0, radius), (-radius, 0)),
                     ("arc", (-radius, 0), (0, -radius), (radius, 0))])
    frame = pm.core_leg_frame(core, mmc=False)
    legs = [_contour(pm._slot_segments(frame, side)) for side in (-1, 1)]
    posts = [pole] + legs
    plate = [_plate_contour(core)]
    slabs = []

    def add(name, lo, hi, contours):
        slabs.append(dict(name=name, z_mm=lo, thickness_mm=hi-lo, contours=contours))

    add("BottomYoke", floor - core.plate_nom, floor, plate)
    add("BottomPosts", floor, joint - recess, posts)
    if recess > 0:
        add("BottomLegTips", joint - recess, joint, legs)
    if symmetric:
        ceiling = upper + core.window_h_nom
        if recess > 0:
            add("TopLegTips", upper, upper + recess, legs)
        add("TopPosts", upper + recess, ceiling, posts)
        top_thickness = core.plate_nom
    else:
        ceiling = upper
        top_thickness = core.plate_h_nom or core.plate_nom
    add("TopYoke", ceiling, ceiling + top_thickness, plate)
    return slabs
