"""13/14 native Maxwell 3D T-Omega comparison. Build only, no solution.

The two experiments use identical annuli, coil terminals, external circuits,
air regions and mesh settings. The stack is translated +1.02 mm in z relative
to RZ. The ER fixture includes its original insulating board cutouts.
The 3D region is a cube. Its far boundary approximates the cylinder in RZ.
"""
from rings_lib import er
from rings_lib.circuit import connect

FERRITE = "FERRITE_3C95_simple"
COPPER = "PM_COPPER"
DIEL = "PCB_DIEL_POLYIMIDE"
LABELS = ["L%02d" % i for i in range(1, 12)]
FOILS = ["Foil_" + label for label in LABELS]


def mm(value):
    return "%.9fmm" % value


def attributes(name, material, color="(110 110 125)"):
    region = name == "Region"
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "Wireframe#" if region else "",
            "Color:=", color, "Transparency:=", 1 if region else 0,
            "PartCoordinateSystem:=", "Global", "UDMId:=", "",
            "MaterialValue:=", '"' + material + '"', "SurfaceMaterialValue:=", '""',
            "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm",
            "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False]


def materials(project, with_board):
    dm = project.GetDefinitionManager()

    def add(name, parameters):
        dm.AddMaterial(["NAME:" + name, "CoordinateSystemType:=", "Cartesian",
                        "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]]]
                       + parameters)

    # Retain fixture material identifiers. Disable eddy and core loss in
    # ferrite, and displacement current everywhere, on both field designs.
    add(FERRITE, ["permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0.2",
                  "mass_density:=", "4800", "saturation_mag:=", "0.41Tesla"])
    if with_board:
        add(DIEL, ["permittivity:=", "3.4", "dielectric_loss_tangent:=", "0.002"])
    add(COPPER, ["conductivity:=", "44130128.1", "permeability:=", "1"])


def cylinder(ed, name, z, radius, height, material, color="(110 110 125)"):
    ed.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm",
                       "ZCenter:=", mm(z), "Radius:=", mm(radius), "Height:=", mm(height),
                       "WhichAxis:=", "Z", "NumSides:=", "0"], attributes(name, material, color))


def subtract(ed, name, tools, keep=False):
    ed.Subtract(["NAME:Selections", "Blank Parts:=", name, "Tool Parts:=", ",".join(tools)],
                ["NAME:SubtractParameters", "KeepOriginals:=", keep])


def rings(ed):
    for i, label in enumerate(LABELS):
        z = (10-i)*.197
        name = FOILS[i]
        color = "(182 80 59)" if i % 2 else "(40 124 156)"
        cylinder(ed, name, z, 9.525, .070, COPPER, color)
        cylinder(ed, name + "_Hole", z, 4.475, .070, "vacuum")
        subtract(ed, name, [name + "_Hole"])
        # Common +Y side for both ports, unlike the old single-drive fixture.
        # At this cut J_phi = -J_x. Never reverse the sign of just one port.
        ed.CreateRectangle(["NAME:RectangleParameters", "IsCovered:=", True, "XStart:=", "0mm",
                            "YStart:=", mm(4.475), "ZStart:=", mm(z), "Width:=", mm(5.050),
                            "Height:=", mm(.070), "WhichAxis:=", "X"],
                           attributes("Section_" + label, "vacuum", "(255 255 0)"))


def profile(ed, name, outline, z, height, direction=1, material=FERRITE):
    """Reconstruct the original ER arcs and tangents, with mirror symmetry."""
    points = ["NAME:PolylinePoints"]
    for x, y in outline:
        points.append(["NAME:PLPoint", "X:=", mm(direction*x), "Y:=", mm(y), "Z:=", mm(z)])
    segments = ["NAME:PolylineSegments"]
    for i in range(0, len(outline)-1, 3):
        segments.append(["NAME:PLSegment", "SegmentType:=", "Line", "StartIndex:=", i,
                         "NoOfPoints:=", 2])
        segments.append(["NAME:PLSegment", "SegmentType:=", "Arc", "StartIndex:=", i+1,
                         "NoOfPoints:=", 3, "NoOfSegments:=", "0"])
    cross = ["NAME:PolylineXSection", "XSectionType:=", "None", "XSectionOrient:=", "Auto",
             "XSectionWidth:=", "0mm", "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
             "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]
    ed.CreatePolyline(["NAME:PolylineParameters", "IsPolylineCovered:=", True,
                       "IsPolylineClosed:=", True, points, segments, cross], attributes(name, material))
    ed.SweepAlongVector(["NAME:Selections", "Selections:=", name, "NewPartsModelFlag:=", "Model"],
                        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round",
                         "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm",
                         "SweepVectorY:=", "0mm", "SweepVectorZ:=", mm(height)])


def board(ed):
    ed.CreateBox(["NAME:BoxParameters", "XPosition:=", mm(-13.701725), "YPosition:=", mm(-13.701725),
                  "ZPosition:=", "0mm", "XSize:=", mm(27.40345), "YSize:=", mm(27.40345),
                  "ZSize:=", mm(2.04)], attributes("PCB", DIEL, "(160 160 130)"))
    cylinder(ed, "CUT_POLE", -1., 4.175, 4.04, "vacuum")
    for suffix, sign in (("_R", 1), ("_L", -1)):
        profile(ed, "CUT_SLOT" + suffix, er.SLOT, -1., 4.04, sign, "vacuum")
    subtract(ed, "PCB", ["CUT_POLE", "CUT_SLOT_R", "CUT_SLOT_L"])
    subtract(ed, "PCB", FOILS, keep=True)


def cores(ed, is_er):
    for suffix, plate_z, wall_z in (("_BOT", -2.58, -.58), ("_TOP", 2.62, 1.02)):
        plate, pole = "CORE" + suffix, "POLE" + suffix
        if is_er:
            profile(ed, plate, er.YOKE, plate_z, 2.)
        else:
            cylinder(ed, plate, plate_z, 11.6, 2., FERRITE)
        cylinder(ed, pole, wall_z, 4., 1.6, FERRITE)
        parts = [plate, pole]
        if is_er:
            for tag, sign in (("_R", 1), ("_L", -1)):
                leg = "LEG" + suffix + tag
                profile(ed, leg, er.LEG, wall_z, 1.6, sign)
                parts.append(leg)
        else:
            wall = "WALL" + suffix
            cylinder(ed, wall, wall_z, 11.6, 1.6, FERRITE)
            cylinder(ed, wall + "_Hole", wall_z, 10.1, 1.6, "vacuum")
            subtract(ed, wall, [wall + "_Hole"])
            parts.append(wall)
        ed.Unite(["NAME:Selections", "Selections:=", ",".join(parts)],
                 ["NAME:UniteParameters", "KeepOriginals:=", False])


def geometry(ed, is_er):
    ed.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    rings(ed)
    if is_er:
        board(ed)
    cores(ed, is_er)
    region = ["NAME:RegionParameters"]
    for axis, center in (("X", 0.), ("Y", 0.), ("Z", 1.02)):
        for sign, shift in (("+", 120.), ("-", -120.)):
            prefix = sign + axis + "Padding"
            region.extend([prefix + "Type:=", "Absolute Position", prefix + ":=", mm(center + shift)])
    ed.CreateRegion(region, attributes("Region", "vacuum", "(255 255 255)"))
    solids = FOILS + ["CORE_BOT", "CORE_TOP", "Region"] + (["PCB"] if is_er else [])
    if (set(ed.GetObjectsInGroup("Solids") or []) != set(solids) or
            set(ed.GetObjectsInGroup("Sheets") or []) != set("Section_" + s for s in LABELS)):
        raise RuntimeError("Unexpected solids or sections after building the foil geometry.")
    return solids


def excite(design, solids):
    boundary = design.GetModule("BoundarySetup")
    for label in LABELS:
        winding, terminal = "Source_" + label, "CT_" + label
        boundary.AssignWindingGroup(["NAME:" + winding, "Type:=", "External", "IsSolid:=", True,
                                     "Current:=", "0A", "Resistance:=", "0ohm", "Inductance:=", "0nH",
                                     "Voltage:=", "0mV", "ParallelBranchesNum:=", "1", "Phase:=", "0deg"])
        boundary.AssignCoilTerminal(["NAME:" + terminal, "Objects:=", ["Section_" + label],
                                     "Conductor number:=", "1", "Point out of terminal:=", False])
        boundary.AddWindingTerminals(winding, [terminal])
    vector = ["NAME:EddyEffectVector"]
    for name in solids:
        vector.append(["NAME:Data", "Object Name:=", name, "Eddy Effect:=", name in FOILS,
                       "Displacement Current:=", False])
    boundary.SetEddyEffect(["NAME:Eddy Effect Setting", vector])
    boundary.SetCoreLoss([], False)
    raw = list(boundary.GetExcitations() or [])
    kinds = dict(zip(raw[::2], raw[1::2]))
    if any("winding" not in str(kinds.get("Source_" + s, "")).lower() for s in LABELS):
        raise RuntimeError("The 11 solid windings were not all created.")


def setup(design, solver, fine, log):
    initial = "0.50mm" if fine else "0.80mm"
    mesh = design.GetModule("MeshSetup")
    result = mesh.AssignLengthOp(["NAME:RingLength", "RefineInside:=", True,
                                  "Objects:=", list(FOILS), "RestrictElem:=", False,
                                  "RestrictLength:=", True, "MaxLength:=", initial,
                                  "ApplyToInitialMesh:=", True])
    if result is False:
        raise RuntimeError("Ring length assignment rejected.")
    low, high, error = (6, 12, .2) if fine else (4, 8, .5)
    design.GetModule("AnalysisSetup").InsertSetup(solver, [
        "NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
        "MaximumPasses:=", high, "MinimumPasses:=", low, "MinimumConvergedPasses:=", 2,
        "PercentRefinement:=", 15, "PercentError:=", error, "Frequency:=", "500000Hz",
        "HasSweepSetup:=", False, "SaveAllFields:=", True, "LossAdaptiveCtrl:=", "0"])
    log("Setup1 500 kHz, %d-%d passes, 15%% refinement, %.1f%% target, foil length %s." %
        (low, high, error, initial))
    log("Requested energy weighting (LossAdaptiveCtrl=0). Verify the live value if exposed. "
        "No skin-depth seeding or guarantee of resolved thickness.")


def build(desktop, project, design_name, spec, out_dir, log):
    """Create one field design and its circuit in the caller's fresh project."""
    if (spec["experiment"] not in (13, 14) or spec["mesh"] not in ("standard", "fine")
            or spec["drive"] not in ("S", "P", "OPP", "Q") or spec["fixed"]):
        raise ValueError("Expected a free-split 13 or 14 case with a known drive and mesh.")
    is_er = spec["experiment"] == 14
    year = str(desktop.GetVersion()).split(".")[0]
    solver = "AC Magnetic" if year.isdigit() and int(year) >= 2026 else "EddyCurrent"
    project.InsertDesign("Maxwell 3D", design_name, solver, "")
    design = project.SetActiveDesign(design_name)
    editor = design.SetActiveEditor("3D Modeler")
    materials(project, is_er)
    solids = geometry(editor, is_er)
    excite(design, solids)
    setup(design, solver, spec["mesh"] == "fine", log)
    editor.FitAll()
    log("3D %s. Core mu_r=3000, no gap. Copper sigma=44130128.1 S/m. "
        "Common +Y cuts. The air cube extends 120 mm from (0,0,1.02) mm on each axis." %
        ("ER with PCB cutouts" if is_er else "closed annular control"))
    connect(project, design, design_name, spec["drive"], out_dir, log)
    return design
