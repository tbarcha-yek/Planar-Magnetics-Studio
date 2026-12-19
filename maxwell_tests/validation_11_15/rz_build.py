"""Build the air (11) or closed-return (12) RZ control in AEDT 2026 R1.

IronPython 2.7. The launcher owns the new project and all file handling.
All distances in this module are millimeters. Positive phi is +Y at X > 0.
"""
import math


FOILS = ["Foil_L%02d" % n for n in range(1, 12)]
LIMITS = {"standard": "0.023mm", "fine": "0.0115mm"}
DRIVES = {"S": (0, 1), "P": (1, 0), "OPP": (1, -2.5), "Q": (1, 2.5j)}


def _fixed_currents(spec):
    """Validate the requested peak phasors before creating any geometry."""
    if spec["experiment"] not in (11, 12) or spec["mesh"] not in LIMITS:
        raise ValueError("Expected experiment 11 or 12 and standard or fine mesh")
    primary, secondary = DRIVES[spec["drive"]]
    if spec["fixed"] is False:
        return None
    if spec["fixed"] is not True or len(spec["currents"]) != 11:
        raise ValueError("Fixed mode requires 11 peak phasors in layer order")
    currents = []
    for real, imag in spec["currents"]:
        phasor = complex(float(real), float(imag))
        if math.isnan(abs(phasor)) or math.isinf(abs(phasor)):
            raise ValueError("Non-finite foil current")
        currents.append(phasor)
    if any(abs(i - primary) > 1.e-7 for i in currents[1::2]):
        raise ValueError("Each even layer must carry the P1 phasor")
    # Impose exact series currents. Roundoff on the open primary must not
    # become a nonzero excitation or introduce a spurious phase.
    currents[1::2] = [complex(primary)] * 5
    for start in (0, 2):
        if abs(sum(currents[start::4]) - secondary) > 1.e-7:
            raise ValueError("Each parallel triplet must sum to the S1 phasor")
    return currents


def _mm(value):
    return "%.6fmm" % value


def _material(manager, name, sigma, mu):
    manager.AddMaterial(["NAME:" + name, "CoordinateSystemType:=", "Cartesian",
                         "BulkOrSurfaceType:=", 1,
                         ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
                         "conductivity:=", sigma, "permeability:=", mu])


def _attrs(name, material, color, region=False):
    return ["NAME:Attributes", "Name:=", name,
            "Flags:=", "Wireframe#" if region else "", "Color:=", color,
            "Transparency:=", 0.8 if region else 0.0,
            "PartCoordinateSystem:=", "Global",
            "MaterialValue:=", '"' + material + '"', "SolveInside:=", True,
            "UseMaterialAppearance:=", False]


def _rectangle(editor, name, r0, r1, z0, z1, material, color):
    # Explicit XZ vertices avoid the Y-normal rectangle width/height convention.
    points = ["NAME:PolylinePoints"]
    for r, z in [(r0, z0), (r0, z1), (r1, z1), (r1, z0), (r0, z0)]:
        points.append(["NAME:PLPoint", "X:=", _mm(r), "Y:=", "0mm", "Z:=", _mm(z)])
    segments = ["NAME:PolylineSegments"]
    for i in range(4):
        segments.append(["NAME:PLSegment", "SegmentType:=", "Line",
                         "StartIndex:=", i, "NoOfPoints:=", 2])
    actual = editor.CreatePolyline(
        ["NAME:PolylineParameters", "IsPolylineCovered:=", True,
         "IsPolylineClosed:=", True, points, segments,
         ["NAME:PolylineXSection", "XSectionType:=", "None",
          "XSectionOrient:=", "Auto", "XSectionWidth:=", "0mm",
          "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
          "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
        _attrs(name, material, color))
    if actual and str(actual) != name:
        raise RuntimeError("Unexpected object %s for %s" % (actual, name))


def _outer_boundary(editor, boundary):
    # Maxwell imposes regularity at r = 0. Prescribe A_phi = 0 only on
    # the remaining three edges. Match the finite 120 mm reference domain.
    region = ["NAME:RegionParameters"]
    for key, v in [("+X", 120), ("-X", 0), ("+Y", 0), ("-Y", 0),
                   ("+Z", 120), ("-Z", -120)]:
        region.extend([key + "PaddingType:=", "Absolute Position",
                       key + "Padding:=", _mm(v)])
    editor.CreateRegion(region, _attrs("Region", "vacuum", "(184 204 220)", True))
    edges = []
    for r, z in [(60, -120), (120, 0), (60, 120)]:
        value = editor.GetEdgeByPosition(
            ["NAME:EdgeParameters", "BodyName:=", "Region", "XPosition:=", _mm(r),
             "YPosition:=", "0mm", "ZPosition:=", _mm(z)])
        # AEDT versions may return an integer, a numeric string or an ID array.
        try:
            edge = int(value)
        except (TypeError, ValueError):
            edge, = [int(item) for item in value]
        if edge <= 0 or edge in edges:
            raise RuntimeError("Could not locate the three outer RZ edges")
        edges.append(edge)
    # Only a position-dependent potential can specify a named frame.
    # For a constant, pass the same empty string as Maxwell2d in PyAEDT.
    boundary.AssignVectorPotential(["NAME:Outer_A0", "Edges:=", edges,
                                    "Phase:=", "0deg", "Value:=", "0",
                                    "CoordinateSystem:=", ""])


def _windings(boundary, currents, log):
    # One independent solid winding per foil in *both* models. An open
    # primary is represented by an imposed zero, never a bare closed ring.
    for i, body in enumerate(FOILS):
        winding = "Source_L%02d" % (i + 1)
        coil = "Coil_L%02d" % (i + 1)
        external = currents is None
        current = 0j if external else currents[i]
        phase = math.degrees(math.atan2(current.imag, current.real)) if current else 0.
        boundary.AssignWindingGroup(
            ["NAME:" + winding, "Type:=", "External" if external else "Current",
             "IsSolid:=", True, "Current:=", "%.15gA" % abs(current),
             "Resistance:=", "0ohm", "Inductance:=", "0nH", "Voltage:=", "0mV",
             "ParallelBranchesNum:=", "1", "Phase:=", "%.15gdeg" % phase])
        boundary.AssignCoil(["NAME:" + coil, "Objects:=", [body],
                             "Conductor number:=", "1", "PolarityType:=", "positive"])
        boundary.AddWindingCoils(winding, [coil])
        log("%s %s" % (winding, "External" if external else
                         "%.12g A peak at %.12g deg" % (abs(current), phase)))
    # SetEddyEffect in 2D has no displacement-current argument. The solid
    # source type is also essential because it overrides the object's setting.
    vector = ["NAME:EddyEffectVector"]
    for name in FOILS:
        vector.append(["NAME:Data", "Object Name:=", name, "Eddy Effect:=", True])
    boundary.SetEddyEffect(["NAME:Eddy Effect Setting", vector])
    raw = list(boundary.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    if any("winding" not in str(kinds.get("Source_L%02d" % n, "")).lower()
           for n in range(1, 12)):
        raise RuntimeError("Maxwell did not register all eleven RZ winding sources")


def build(desktop, project, design_name, spec, out_dir, log):
    """Create a single unsolved RZ design in the launcher's new project."""
    currents = _fixed_currents(spec)
    project.InsertDesign("Maxwell 2D", design_name, "AC Magnetic", "")
    design = project.SetActiveDesign(design_name)
    design.SetSolutionType("AC Magnetic", "about Z")
    if str(design.GetGeometryMode()).strip().lower() != "about z":
        raise RuntimeError("Maxwell 2D must be cylindrical about Z")
    editor = design.SetActiveEditor("3D Modeler")
    editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    manager = project.GetDefinitionManager()
    _material(manager, "PM_COPPER", "44130128.1", "1")
    for i, name in enumerate(FOILS):
        center = (5 - i) * .197
        color = "(201 111 48)" if i % 2 else "(17 153 146)"
        _rectangle(editor, name, 4.475, 9.525, center - .035, center + .035,
                   "PM_COPPER", color)
    if spec["experiment"] == 12:
        _material(manager, "PM_FERRITE", "0", "3000")
        for name, r0, r1, z0, z1 in [
                ("Post", 0., 4., -1.6, 1.6), ("Return", 10.1, 11.6, -1.6, 1.6),
                ("Upper", 0., 11.6, 1.6, 3.6), ("Lower", 0., 11.6, -3.6, -1.6)]:
            _rectangle(editor, "Core_" + name, r0, r1, z0, z1, "PM_FERRITE", "(68 93 140)")
    boundary = design.GetModule("BoundarySetup")
    _outer_boundary(editor, boundary)
    _windings(boundary, currents, log)
    length = LIMITS[spec["mesh"]]
    mesh = design.GetModule("MeshSetup")
    result = mesh.AssignLengthOp(
        ["NAME:FoilLength", "RefineInside:=", True, "Enabled:=", True,
         "Objects:=", list(FOILS), "RestrictElem:=", False,
         "RestrictLength:=", True, "MaxLength:=", length,
         "ApplyToInitialMesh:=", True])
    if result is False:
        raise RuntimeError("Maxwell rejected the RZ foil length mesh")
    try:
        ids = set(mesh.GetAssignment("FoilLength") or [])
    except Exception as exc:
        log("CHECK FoilLength on all eleven foils. Mesh assignment readback unavailable: %s" % exc)
    else:
        if len(ids) != 11:
            raise RuntimeError("Expected eleven foil IDs for FoilLength, got %d" % len(ids))
    setup = design.GetModule("AnalysisSetup")
    setup.InsertSetup(
        "AC Magnetic", ["NAME:Setup1", "Enabled:=", True,
                        ["NAME:MeshLink", "ImportMesh:=", False],
                        "MaximumPasses:=", 8, "MinimumPasses:=", 3,
                        "MinimumConvergedPasses:=", 2, "PercentRefinement:=", 15,
                        "PercentError:=", 0.1, "SolveFieldOnly:=", False,
                        "Frequency:=", "500000Hz", "HasSweepSetup:=", False])
    if list(setup.GetSetups() or []) != ["Setup1"]:
        raise RuntimeError("Expected exactly one RZ analysis setup called Setup1")
    log("Maxwell 2D about Z. All copper length target %s. "
        "3 to 8 passes, 2 converged, 15 percent refinement, 0.1 percent target." % length)
    log("S1 triplets L01/05/09 and L03/07/11. R = 120 mm, Z = +/-120 mm. "
        "Solid copper sigma 44130128.1 S/m, +phi orientation.")
    editor.FitAll()
    if currents is None:
        from rings_lib.circuit import connect
        connect(project, design, design_name, spec["drive"], out_dir, log)
    return design
