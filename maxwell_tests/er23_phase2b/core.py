"""Native Maxwell ER23/3.6/13 pair. Global model coordinates are in mm."""
import math


def _mm(v):
    return "%.9fmm" % v


def _attrs(name):
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "", "Color:=", "(68 93 140)",
            "Transparency:=", 0., "PartCoordinateSystem:=", "Global",
            "MaterialValue:=", '"PM_FERRITE"', "SolveInside:=", True,
            "UseMaterialAppearance:=", False]


def _profile(side):
    # Exact curves of the X01/X02 ER core, with the winding plane at z=0.
    # Return the initial point and sequence of (end,) or (arc midpoint, end).
    d = .8 / math.sqrt(2.)
    tip = math.sqrt(10.1**2 - 8.75**2)
    start = (11.6, -5.45)
    path = [((11.6, 5.45),), ((10.8+d, 5.45+d), (10.8, 6.25))]
    if side == 0:
        path.extend([((-10.8, 6.25),), ((-10.8-d, 5.45+d), (-11.6, 5.45)),
                     ((-11.6, -5.45),), ((-10.8-d, -5.45-d), (-10.8, -6.25))])
    else:
        path.extend([((9.55, 6.25),), ((9.55-d, 5.45+d), (8.75, 5.45)),
                     ((8.75, tip),), ((10.1, 0.), (8.75, -tip)),
                     ((8.75, -5.45),), ((9.55-d, -5.45-d), (9.55, -6.25))])
    path.extend([((10.8, -6.25),), ((10.8+d, -5.45-d), start)])
    return start, path


def _sweep(ed, name, z, height, side):
    start, path = _profile(side)
    points = [start]
    segments = ["NAME:PolylineSegments"]
    for segment in path:
        arc = len(segment) == 2
        params = ["NAME:PLSegment", "SegmentType:=", "Arc" if arc else "Line",
                  "StartIndex:=", len(points)-1, "NoOfPoints:=", len(segment)+1]
        if arc:
            params.extend(["NoOfSegments:=", "0"])
        segments.append(params)
        points.extend(segment)
    vertices = ["NAME:PolylinePoints"]
    for x, y in points:
        vertices.append(["NAME:PLPoint", "X:=", _mm(-x if side < 0 else x),
                         "Y:=", _mm(y), "Z:=", _mm(z)])
    ed.CreatePolyline(["NAME:PolylineParameters", "IsPolylineCovered:=", True,
                       "IsPolylineClosed:=", True, vertices, segments,
                       ["NAME:PolylineXSection", "XSectionType:=", "None",
                        "XSectionOrient:=", "Auto", "XSectionWidth:=", "0mm",
                        "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
                        "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
                      _attrs(name))
    ed.SweepAlongVector(["NAME:Selections", "Selections:=", name,
                         "NewPartsModelFlag:=", "Model"],
                        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg",
                         "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False,
                         "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm",
                         "SweepVectorZ:=", _mm(height)])


def _check_faces(ed, name, sign, log):
    # Use interior points on faces, away from the two mating halves and edges.
    probes = [(0., 0., 3.6), (6., 0., 1.6), (0., 6.25, 2.6),
              (0., 4., .8), (10.1, 0., .8), (-10.1, 0., .8),
              (8.75, 5.25, .8), (-8.75, 5.25, .8)]
    try:
        members = set(int(f) for f in ed.GetFaceIDs(name))
        ids = [int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", name,
                    "XPosition:=", _mm(x), "YPosition:=", _mm(y),
                    "ZPosition:=", _mm(sign*z)]) or 0) for x, y, z in probes]
    except AttributeError as exc:
        log("CHECK geometry face queries unavailable on %s. %s" % (name, exc))
        return
    if (not set(ids).issubset(members) or min(ids) <= 0 or len(set(ids)) != len(ids)):
        raise RuntimeError("Unexpected ER core faces on %s at %s. IDs %s" %
                           (name, [(x,y,sign*z) for x,y,z in probes], ids))
    log("Verified ER yoke, post, window and return legs on %s. Faces %s" % (name, ids))


def make_core(ed, log):
    """Build gapless upper and lower halves after defining PM_FERRITE in the project."""
    before = set(ed.GetObjectsInGroup("Solids") or [])
    names = ["CORE_BOT", "CORE_TOP"]
    if before.intersection(names):
        raise RuntimeError("Core already present")
    for tag, z, inner in [("BOT", -3.6, -1.6), ("TOP", 1.6, 0.)]:
        core, pole = "CORE_" + tag, "POLE_" + tag
        right, left = "LEG_" + tag + "_R", "LEG_" + tag + "_L"
        _sweep(ed, core, z, 2., 0)
        ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm",
                           "ZCenter:=", _mm(inner), "Radius:=", "4mm", "Height:=", "1.6mm",
                           "WhichAxis:=", "Z", "NumSides:=", "0"], _attrs(pole))
        _sweep(ed, right, inner, 1.6, 1)
        _sweep(ed, left, inner, 1.6, -1)
        ed.Unite(["NAME:Selections", "Selections:=", ",".join([core, pole, right, left])],
                 ["NAME:UniteParameters", "KeepOriginals:=", False])
    if set(ed.GetObjectsInGroup("Solids") or []) != before.union(names):
        raise RuntimeError("Expected precisely two additional united ER core halves")
    _check_faces(ed, names[0], -1., log)
    _check_faces(ed, names[1], 1., log)
    return names
