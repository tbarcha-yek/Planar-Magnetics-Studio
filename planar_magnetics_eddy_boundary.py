"""Fixture geometry for the classic Maxwell 3D Eddy Current comparison."""
import math
import re

import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_fixture import JUMPER_HEIGHT_MM, PIN_HEIGHT_MM, PIN_OVERLAP_MM


def comparison_region(d, plan, stack, *, core=None, pcb_margin=1.5, t_adh_um=0.,
                      pcb_bottom_clearance_mm=None, **kwargs):
    """Freeze the original jumper design's 100%-padded box, in millimetres.

    The board encloses the terminal sites and jumper. Include the pin stubs
    and jumper in the reference height even for exports that omit them.
    """
    core = core or pm.CoreDims()
    _, _, meta = pm.assemble_stack3d(d, plan, stack)
    half = pm.pcb_geometry(d, meta, pcb_margin)["half"]
    thickness = stack.total_thickness_mm()
    gap_below = ((core.window_total_nom - thickness) / 2. if pcb_bottom_clearance_mm is None
                 else pcb_bottom_clearance_mm)
    hx = max(half, core.a_nom / 2)
    hy = max(half, core.bd_nom / 2)
    zmin = min(-PIN_HEIGHT_MM, -gap_below - core.plate_nom)
    upper_plate = (core.plate_h_nom or core.plate_nom) if core.wound_halves == 1 else core.plate_nom
    zmax = max(thickness + PIN_HEIGHT_MM + JUMPER_HEIGHT_MM - PIN_OVERLAP_MM,
               core.window_total_nom - gap_below + t_adh_um / 1000. + upper_plate)
    dz = zmax - zmin
    return (-3*hx, -3*hy, zmin-dz, 3*hx, 3*hy, zmax+dz)


def fixed_region_script(src, bounds):
    """AEDT CreateRegion 'Absolute Position' prevents growing the box with its leads."""
    start = src.index('oEditor.CreateRegion(["NAME:RegionParameters",')
    end = src.index('\n', start)
    axes = (("+X", 3), ("-X", 0), ("+Y", 4), ("-Y", 1), ("+Z", 5), ("-Z", 2))
    props = ['"%sPaddingType:=", "Absolute Position", "%sPadding:=", "%.6fmm"'
             % (axis, axis, bounds[index]) for axis, index in axes]
    return src[:start] + 'oEditor.CreateRegion(["NAME:RegionParameters", ' + ", ".join(props) + '],' + src[end:]


def _lead_routes(d, plan, stack, core, options):
    """Map each via contact to a vertical exit; clear all ferrite and foreign leads.

    Ordinarily the pins are outside the yoke and go straight to the upper
    wall. For a contact shadowed by the yoke, first bring it out in the
    free window above/below the PCB. This jog and both straight rods are
    conducting fixture geometry. The upper and lower walls are tried in
    that order, moving all contacts together to keep the returns nearby.
    """
    _, vias, meta = pm.assemble_stack3d(d, plan, stack)
    r = meta["via_cyl_r"]
    board = stack.total_thickness_mm()
    cbot = options.get("pcb_bottom_clearance_mm")
    if cbot is None:
        cbot = (core.window_total_nom - board) / 2.
    ctop = core.window_total_nom + options.get("t_adh_um", 0.)/1000. - board - cbot
    contacts = []
    for via in vias:
        if via.kind == "link":
            continue
        a = math.radians(via.angle_deg)
        x = meta["via_ring_r"] * math.cos(a)
        y = meta["via_ring_r"] * math.sin(a)
        # Signed distance to the nominal filleted yoke footprint.
        fillet = min(core.r_outer, core.a_nom/2, core.bd_nom/2)
        dx, dy = abs(x) - core.a_nom/2 + fillet, abs(y) - core.bd_nom/2 + fillet
        yoke_dist = math.hypot(max(dx, 0.), max(dy, 0.)) + min(max(dx, dy), 0.) - fillet
        exit_y = y if yoke_dist > r + 1.e-5 else math.copysign(core.bd_nom/2 + r + .1, y)
        contacts.append((via.winding, via.kind, x, y, exit_y))

    # Each horizontal strip is bounded by a radius-r capsule. Point/segment
    # distances to the actual curved leg outlines are Lipschitz, so half
    # the sample spacing is an upper bound on a missed clearance minimum.
    frame = pm.core_leg_frame(core, mmc=False)
    for w, kind, x, y, out_y in contacts:
        length = abs(out_y-y)
        n = max(1, math.ceil(length/.04))
        pts = np.column_stack((np.full(n+1, x), np.linspace(y, out_y, n+1)))
        leg_distance = -pm._point_slot_distance(frame, pts)[0]
        pole_distance = np.hypot(pts[:, 0], pts[:, 1]) - core.din_nom/2
        if min(leg_distance.min(), pole_distance.min()) <= r + .5*length/n + 1.e-6:
            raise ValueError("Boundary lead at %s %s would meet a core leg; move the winding axis." % (w, kind))
    for i, (w, kind, x, y, end) in enumerate(contacts):
        a, b = sorted((y, end))
        for other, side, x1, y1, end1 in contacts[:i]:
            c, e = sorted((y1, end1))
            if math.hypot(x-x1, max(a-e, c-b, 0.)) <= 2*r + 1.e-6:
                raise ValueError("Boundary leads at %s %s and %s %s would touch; move their winding axes."
                                 % (w, kind, other, side))
    has_jog = any(y != end for _, _, _, y, end in contacts)
    if not has_jog:
        return contacts, r, 1, 0., 0.
    # Only the insulating clearance is used. Raise the trace away from
    # the outer foil so it cannot short other pads or link vias.
    side = 1 if ctop > .003 or ctop >= cbot else -1
    gap = ctop if side > 0 else cbot
    h = min(JUMPER_HEIGHT_MM, gap/3.)
    if h < .001:
        raise ValueError("The boundary leads need clearance above or below the PCB to exit the yoke.")
    return contacts, r, side, h, h


def boundary_script(src, d, plan, stack, **options):
    """Keep PCB copper, bores and ferrite. Replace closure with face-excited copper leads.

    Maxwell 2024 R2 Help, Eddy Current Excitations: a source conductor
    meeting the outer boundary carries current normal to that boundary.
    Each of the two exposed faces is a one-conductor coil terminal on the
    same winding with opposite polarity. No turn-count multiplier applies.
    """
    core = options.get("core") or pm.CoreDims()
    bounds = comparison_region(d, plan, stack, **options)
    routes, radius, side, lift, strap_h = _lead_routes(d, plan, stack, core, options)
    source = stack.total_thickness_mm() if side > 0 else 0.
    wall = bounds[5 if side > 0 else 2]
    groups = pm.maxwell_group_names(plan)
    senses, _ = pm.maxwell_drive_phases(d, plan, stack)
    into_in = -plan.chi_sign  # CCW is positive in maxwell_drive_phases.
    lines, terminals = [], []
    attrs, _ = pm._maxwell_shape_writers(lines.append, options.get("temp_C", 25.))
    color = "(210 150 55)"

    def cylinder(name, x, y, z1, z2):
        # The face queried on the wall must coincide after AEDT string rounding.
        z1, z2 = float("%.6f" % z1), float("%.6f" % z2)
        lines.append('oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "%.6fmm", '
                     '"YCenter:=", "%.6fmm", "ZCenter:=", "%.6fmm", "Radius:=", "%.6fmm", '
                     '"Height:=", "%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
                     % (x, y, min(z1, z2), radius, abs(z2-z1)))
        lines.append('    %s)' % attrs(name, color, "copper", "True"))

    lines.append("# Device terminals extended to a fixed vacuum wall, lengths and positions in mm.")
    lines.append("# The two exposed copper faces per winding form a source/return pair.")
    lines.append("# Reported terminal R/L and per-winding copper heat include these AC leads.")
    terminals.append("boundary_face_ids = set()")
    for winding, kind, x, y, exit_y in routes:
        stem = "WALL_%s_%s" % (winding, kind.upper())
        pieces = [winding]
        z = source
        if y != exit_y:
            z = source + side*lift
            end = z + side*strap_h
            cylinder(stem+"_pickup", x, y, source, end)
            lines.append('oEditor.CreateBox(["NAME:BoxParameters", "XPosition:=", "%.6fmm", '
                         '"YPosition:=", "%.6fmm", "ZPosition:=", "%.6fmm", "XSize:=", "%.6fmm", '
                         '"YSize:=", "%.6fmm", "ZSize:=", "%.6fmm"],'
                         % (x-radius, min(y, exit_y), min(z, end), 2*radius, abs(exit_y-y), strap_h))
            lines.append('    %s)' % attrs(stem+"_strap", color, "copper", "True"))
            pieces.extend([stem+"_pickup", stem+"_strap"])
        cylinder(stem, x, exit_y, z, wall)
        pieces.append(stem)
        lines.append('oEditor.Unite(["NAME:Selections", "Selections:=", "%s"], '
                     '["NAME:UniteParameters", "KeepOriginals:=", False])' % ",".join(pieces))
        terminals.append('fid = int(oEditor.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", "%s", '
                         '"XPosition:=", "%.6fmm", "YPosition:=", "%.6fmm", "ZPosition:=", "%.6fmm"]))'
                         % (winding, x, exit_y, wall))
        terminals.append('if fid <= 0 or fid in boundary_face_ids:')
        terminals.append('    raise RuntimeError("Could not identify a unique wall face at %s %s.")' % (winding, kind))
        terminals.append("boundary_face_ids.add(fid)")
        current_enters_in = senses[winding] == into_in
        current_outward = (kind == "in") != current_enters_in
        terminals.append('oModule.AssignCoilTerminal(["NAME:%s_%s", "Faces:=", [fid], '
                         '"Conductor number:=", "1", "Point out of terminal:=", %s])'
                         % (groups[winding], kind.upper(), current_outward))
    for group in groups.values():
        terminals.append('oModule.AddWindingTerminals("%s", ["%s_IN", "%s_OUT"])' % (group, group, group))

    # Retain the recorded AEDT setup, material laws, matrix, report and
    # eddy controls from the same export used for the jumper comparison.
    a = src.index("# 1 mm terminal pins")
    b = src.index("# region, excitations, inductance matrix", a)
    src = src[:a] + "\n".join(lines) + "\n" + src[b:]
    a = src.index("# STRANDED sources:")
    b = src.index("# --- winding-based excitation:", a)
    src = src[:a] + src[b:]
    a = src.index("oModule.DeleteBoundaries(")
    b = re.search(r"^oModule.AddWindingTerminals\([^\n]*\)\n(?!oModule.AddWindingTerminals)", src[a:], re.M)
    if b is None:
        raise ValueError("Cannot find the winding terminal assignments in the Eddy template.")
    src = src[:a] + "\n".join(terminals) + "\n" + src[a+b.end():]
    a = src.find("# Estimated series R of the additional closure and pins")
    if a >= 0:
        b = src.index('\ntry:\n    oFields = ', a)
        src = src[:a] + "# Per-winding copper includes its leads to the vacuum boundary.\n" + src[b:]
    src = src.replace("(vias, pins, jumpers)", "(vias and boundary leads)")
    return fixed_region_script(src, bounds)
