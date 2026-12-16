# -*- coding: utf-8 -*-
"""PM_FWX_01 native geometry shared between the two A-Phi experiments.

The contour data come directly from pm_fwx_01_boundary_secondary_finer.py.
test_aphi_boundary.py compares the material and modeler commands to that
export, including all circular arcs, cuts, plated barrels and wall positions.
No imports from Studio or model creation at load time.
"""

# XY coordinates in mm. L consumes one end point and A consumes a midpoint
# and end point. Preserve the long horseshoe arcs and explicit closure.
_CONTOURS = {
    "S1_t1": ("ALAAALALAAAL", (
        ("1.439933588", "10.881163369"), ("2.717222882", "11.887906662"),
        ("3.723966175", "10.610617368"), ("3.615119397", "9.691699373"),
        ("3.745448520", "9.009627444"), ("4.244657373", "8.526928450"),
        ("-1.120413331", "-9.458874086"), ("-2.135098451", "9.282617067"),
        ("-1.536934071", "9.635331077"), ("-1.250863072", "10.268079985"),
        ("-1.142016294", "11.186997979"), ("0.135273001", "12.193741272"),
        ("1.142016294", "10.916451978"), ("0.494789850", "5.452367193"),
        ("0.164895153", "4.773417550"), ("-0.514904593", "4.445278198"),
        ("-0.526388416", "-4.443932969"), ("1.539179979", "4.201969775"),
        ("0.954853624", "4.679846160"), ("0.792707144", "5.417078584"),
        ("1.439933588", "10.881163369"),
    )),
    "P1_t1": ("ALAAALALAAAL", (
        ("-5.119767438", "-9.708815910"), ("-6.666698728", "-10.210815495"),
        ("-7.168698312", "-8.663884204"), ("-6.748298642", "-7.839552949"),
        ("-6.634306635", "-7.154561256"), ("-6.935417129", "-6.528829470"),
        ("4.327380218", "8.485246340"), ("-1.212346998", "-9.447530881"),
        ("-1.895654112", "-9.571220757"), ("-2.383185039", "-10.065711801"),
        ("-2.803584710", "-10.890043057"), ("-4.350516000", "-11.392042641"),
        ("-4.852515584", "-9.845111350"), ("-2.352728380", "-4.943459737"),
        ("-1.808083808", "-4.420807445"), ("-1.056706963", "-4.348447469"),
        ("2.033073646", "3.986506811"), ("-2.899359000", "-3.408715651"),
        ("-2.516729696", "-4.059406010"), ("-2.619980233", "-4.807164297"),
        ("-5.119767438", "-9.708815910"),
    )),
    "S1_t2": ("ALAAALALAAAL", (
        ("-1.142016294", "10.916451978"), ("-0.135273001", "12.193741272"),
        ("1.142016294", "11.186997979"), ("1.250863072", "10.268079985"),
        ("1.536934071", "9.635331077"), ("2.135098451", "9.282617067"),
        ("1.120413331", "-9.458874086"), ("-4.244657373", "8.526928450"),
        ("-3.745448520", "9.009627444"), ("-3.615119397", "9.691699373"),
        ("-3.723966175", "10.610617368"), ("-2.717222882", "11.887906662"),
        ("-1.439933588", "10.881163369"), ("-0.792707144", "5.417078584"),
        ("-0.954853624", "4.679846160"), ("-1.539179979", "4.201969775"),
        ("0.526388416", "-4.443932969"), ("0.514904593", "4.445278198"),
        ("-0.164895153", "4.773417550"), ("-0.494789850", "5.452367193"),
        ("-1.142016294", "10.916451978"),
    )),
    "P1_t2": ("ALAAALALAAAL", (
        ("-2.709874121", "-10.636244979"), ("-4.096717922", "-11.485753230"),
        ("-4.946226174", "-10.098909428"), ("-4.730043923", "-9.199174392"),
        ("-4.779237023", "-8.506507202"), ("-5.218200938", "-7.968437988"),
        ("2.225270052", "9.261414481"), ("1.028373700", "-9.469322707"),
        ("0.392872700", "-9.749226756"), ("0.034358278", "-10.343932739"),
        ("-0.181823973", "-11.243667775"), ("-1.568667775", "-12.093176027"),
        ("-2.418176027", "-10.706332225"), ("-1.132709688", "-5.356313449"),
        ("-0.725241275", "-4.720882398"), ("-0.011562335", "-4.474985063"),
        ("1.045468082", "4.351163234"), ("-2.022766674", "-3.991746483"),
        ("-1.498708895", "-4.535038828"), ("-1.424407782", "-5.286226203"),
        ("-2.709874121", "-10.636244979"),
    )),
    "P1_t3": ("ALAAALALAAAL", (
        ("-0.150000000", "-10.975000000"), ("-1.300000000", "-12.125000000"),
        ("-2.450000000", "-10.975000000"), ("-2.450000000", "-10.049657954"),
        ("-2.659655564", "-9.387651654"), ("-3.212177986", "-8.967025013"),
        ("0.000000000", "9.525000000"), ("3.212177986", "-8.967025013"),
        ("2.659655564", "-9.387651654"), ("2.450000000", "-10.049657954"),
        ("2.450000000", "-10.975000000"), ("1.300000000", "-12.125000000"),
        ("0.150000000", "-10.975000000"), ("0.150000000", "-5.472716419"),
        ("0.397740491", "-4.759675201"), ("1.034222222", "-4.353849951"),
        ("0.000000000", "4.475000000"), ("-1.034222222", "-4.353849951"),
        ("-0.397740491", "-4.759675201"), ("-0.150000000", "-5.472716419"),
        ("-0.150000000", "-10.975000000"),
    )),
    "P1_t4": ("ALAAALALAAAL", (
        ("2.418176027", "-10.706332225"), ("1.568667775", "-12.093176027"),
        ("0.181823973", "-11.243667775"), ("-0.034358278", "-10.343932739"),
        ("-0.392872700", "-9.749226756"), ("-1.028373700", "-9.469322707"),
        ("-2.225270052", "9.261414481"), ("5.218200938", "-7.968437988"),
        ("4.779237023", "-8.506507202"), ("4.730043923", "-9.199174392"),
        ("4.946226174", "-10.098909428"), ("4.096717922", "-11.485753230"),
        ("2.709874121", "-10.636244979"), ("1.424407782", "-5.286226203"),
        ("1.498708895", "-4.535038828"), ("2.022766674", "-3.991746483"),
        ("-1.045468082", "4.351163234"), ("0.011562335", "-4.474985063"),
        ("0.725241275", "-4.720882398"), ("1.132709688", "-5.356313449"),
        ("2.418176027", "-10.706332225"),
    )),
    "P1_t5": ("ALAAALALAAAL", (
        ("4.852515584", "-9.845111350"), ("4.350516000", "-11.392042641"),
        ("2.803584710", "-10.890043057"), ("2.383185039", "-10.065711801"),
        ("1.895654112", "-9.571220757"), ("1.212346998", "-9.447530881"),
        ("-4.327380218", "8.485246340"), ("6.935417129", "-6.528829470"),
        ("6.634306635", "-7.154561256"), ("6.748298642", "-7.839552949"),
        ("7.168698312", "-8.663884204"), ("6.666698728", "-10.210815495"),
        ("5.119767438", "-9.708815910"), ("2.619980233", "-4.807164297"),
        ("2.516729696", "-4.059406010"), ("2.899359000", "-3.408715651"),
        ("-2.033073646", "3.986506811"), ("1.056706963", "-4.348447469"),
        ("1.808083808", "-4.420807445"), ("2.352728380", "-4.943459737"),
        ("4.852515584", "-9.845111350"),
    )),
    "CUT_SLOT_R": ("LALALALALA", (
        ("11.900000000", "-5.950000000"), ("11.900000000", "5.950000000"),
        ("11.753553391", "6.303553391"), ("11.400000000", "6.450000000"),
        ("9.175000000", "6.450000000"), ("8.821446609", "6.303553391"),
        ("8.675000000", "5.950000000"), ("8.675000000", "4.612483062"),
        ("9.825000000", "0.000000000"), ("8.675000000", "-4.612483062"),
        ("8.675000000", "-5.950000000"), ("8.821446609", "-6.303553391"),
        ("9.175000000", "-6.450000000"), ("11.400000000", "-6.450000000"),
        ("11.753553391", "-6.303553391"), ("11.900000000", "-5.950000000"),
    )),
    "CUT_SLOT_L": ("LALALALALA", (
        ("-11.900000000", "-5.950000000"), ("-11.900000000", "5.950000000"),
        ("-11.753553391", "6.303553391"), ("-11.400000000", "6.450000000"),
        ("-9.175000000", "6.450000000"), ("-8.821446609", "6.303553391"),
        ("-8.675000000", "5.950000000"), ("-8.675000000", "4.612483062"),
        ("-9.825000000", "0.000000000"), ("-8.675000000", "-4.612483062"),
        ("-8.675000000", "-5.950000000"), ("-8.821446609", "-6.303553391"),
        ("-9.175000000", "-6.450000000"), ("-11.400000000", "-6.450000000"),
        ("-11.753553391", "-6.303553391"), ("-11.900000000", "-5.950000000"),
    )),
    "CORE": ("LALALALA", (
        ("11.600000000", "-5.450000000"), ("11.600000000", "5.450000000"),
        ("11.365685425", "6.015685425"), ("10.800000000", "6.250000000"),
        ("-10.800000000", "6.250000000"), ("-11.365685425", "6.015685425"),
        ("-11.600000000", "5.450000000"), ("-11.600000000", "-5.450000000"),
        ("-11.365685425", "-6.015685425"), ("-10.800000000", "-6.250000000"),
        ("10.800000000", "-6.250000000"), ("11.365685425", "-6.015685425"),
        ("11.600000000", "-5.450000000"),
    )),
    "LEG_R": ("LALALALALA", (
        ("11.600000000", "-5.450000000"), ("11.600000000", "5.450000000"),
        ("11.365685425", "6.015685425"), ("10.800000000", "6.250000000"),
        ("9.550000000", "6.250000000"), ("8.984314575", "6.015685425"),
        ("8.750000000", "5.450000000"), ("8.750000000", "5.044551516"),
        ("10.100000000", "0.000000000"), ("8.750000000", "-5.044551516"),
        ("8.750000000", "-5.450000000"), ("8.984314575", "-6.015685425"),
        ("9.550000000", "-6.250000000"), ("10.800000000", "-6.250000000"),
        ("11.365685425", "-6.015685425"), ("11.600000000", "-5.450000000"),
    )),
    "LEG_L": ("LALALALALA", (
        ("-11.600000000", "-5.450000000"), ("-11.600000000", "5.450000000"),
        ("-11.365685425", "6.015685425"), ("-10.800000000", "6.250000000"),
        ("-9.550000000", "6.250000000"), ("-8.984314575", "6.015685425"),
        ("-8.750000000", "5.450000000"), ("-8.750000000", "5.044551516"),
        ("-10.100000000", "0.000000000"), ("-8.750000000", "-5.044551516"),
        ("-8.750000000", "-5.450000000"), ("-8.984314575", "-6.015685425"),
        ("-9.550000000", "-6.250000000"), ("-10.800000000", "-6.250000000"),
        ("-11.365685425", "-6.015685425"), ("-11.600000000", "-5.450000000"),
    )),
}

# Plated through holes in R2 order, four per site.
_SITES = (
    ("P1", (
        ("-6.731990mm", "-8.793232mm"), ("-5.556476mm", "-9.579468mm"),
        ("-5.751115mm", "-8.598593mm"), ("-6.537351mm", "-9.774107mm"),
    )),
    ("P1", (
        ("-4.491384mm", "-10.122653mm"), ("-3.164716mm", "-10.612502mm"),
        ("-3.583125mm", "-9.704243mm"), ("-4.072975mm", "-11.030911mm"),
    )),
    ("P1", (
        ("-2.002198mm", "-10.891824mm"), ("-0.597802mm", "-11.058176mm"),
        ("-1.216824mm", "-10.272802mm"), ("-1.383176mm", "-11.677198mm"),
    )),
    ("P1", (
        ("0.597802mm", "-11.058176mm"), ("2.002198mm", "-10.891824mm"),
        ("1.216824mm", "-10.272802mm"), ("1.383176mm", "-11.677198mm"),
    )),
    ("P1", (
        ("3.164716mm", "-10.612502mm"), ("4.491384mm", "-10.122653mm"),
        ("3.583125mm", "-9.704243mm"), ("4.072975mm", "-11.030911mm"),
    )),
    ("P1", (
        ("5.556476mm", "-9.579468mm"), ("6.731990mm", "-8.793232mm"),
        ("5.751115mm", "-8.598593mm"), ("6.537351mm", "-9.774107mm"),
    )),
    ("S1", (
        ("3.269489mm", "10.580693mm"), ("1.894411mm", "10.911088mm"),
        ("2.416753mm", "10.058351mm"), ("2.747147mm", "11.433429mm"),
    )),
    ("S1", (
        ("0.707107mm", "11.051725mm"), ("-0.707107mm", "11.051725mm"),
        ("0.000000mm", "10.344618mm"), ("0.000000mm", "11.758832mm"),
    )),
    ("S1", (
        ("-1.894411mm", "10.911088mm"), ("-3.269489mm", "10.580693mm"),
        ("-2.416753mm", "10.058351mm"), ("-2.747147mm", "11.433429mm"),
    )),
)

WALL_PINS = (
    ("P1_IN", "-6.144233mm", "-9.186350mm"),
    ("P1_OUT", "6.144233mm", "-9.186350mm"),
    ("S1_IN", "2.581950mm", "10.745890mm"),
    ("S1_OUT", "-2.581950mm", "10.745890mm"),
)

WALL_Z = "11.820000mm"
_COLORS = {"P1": "(182 80 59)", "S1": "(40 124 156)", "WALL": "(210 150 55)",
           "CORE": "(110 110 125)", "CUT": "(120 120 120)", "PCB": "(160 160 130)"}
_MATERIALS = {"P1": "PM_COPPER", "S1": "PM_COPPER", "WALL": "PM_COPPER",
              "CORE": "FERRITE_3C95_simple", "CUT": "vacuum", "PCB": "PCB_DIEL_POLYIMIDE"}


def _attributes(name, group):
    bore = name.endswith("_H")
    material = "vacuum" if bore else _MATERIALS[group]
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "", "Color:=", _COLORS[group],
            "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "",
            "MaterialValue:=", '"' + material + '"', "SurfaceMaterialValue:=", '""',
            "SolveInside:=", not bore, "ShellElement:=", False, "ShellElementThickness:=", "0mm",
            "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False]


def _sweep(editor, name, group, tag, z, height):
    kinds, contour = _CONTOURS[tag]
    points = ["NAME:PolylinePoints"]
    for x, y in contour:
        points.append(["NAME:PLPoint", "X:=", x+"mm", "Y:=", y+"mm", "Z:=", z])
    segments = ["NAME:PolylineSegments"]
    start = 0
    for kind in kinds:
        if kind == "A":
            segments.append(["NAME:PLSegment", "SegmentType:=", "Arc", "StartIndex:=", start,
                             "NoOfPoints:=", 3, "NoOfSegments:=", "0"])
            start += 2
        else:
            segments.append(["NAME:PLSegment", "SegmentType:=", "Line", "StartIndex:=", start,
                             "NoOfPoints:=", 2])
            start += 1
    editor.CreatePolyline(
        ["NAME:PolylineParameters", "IsPolylineCovered:=", True, "IsPolylineClosed:=", True,
         points, segments, ["NAME:PolylineXSection", "XSectionType:=", "None", "XSectionOrient:=", "Auto",
         "XSectionWidth:=", "0mm", "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
         "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
        _attributes(name, group))
    editor.SweepAlongVector(
        ["NAME:Selections", "Selections:=", name, "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round",
         "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm",
         "SweepVectorZ:=", height])


def _cylinder(editor, name, group, x, y, z, radius, height):
    editor.CreateCylinder(
        ["NAME:CylinderParameters", "XCenter:=", x, "YCenter:=", y, "ZCenter:=", z,
         "Radius:=", radius, "Height:=", height, "WhichAxis:=", "Z", "NumSides:=", "0"],
        _attributes(name, group))


def _unite(editor, parts):
    editor.Unite(["NAME:Selections", "Selections:=", ",".join(parts)],
                 ["NAME:UniteParameters", "KeepOriginals:=", False])


def _subtract(editor, target, tools, keep=False):
    editor.Subtract(["NAME:Selections", "Blank Parts:=", target, "Tool Parts:=", ",".join(tools)],
                    ["NAME:SubtractParameters", "KeepOriginals:=", keep])


def _ferrite(oProject):
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.AddMaterial(["NAME:FERRITE_3C95_simple", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
        ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
        "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0.2", "mass_density:=", "4800", "saturation_mag:=", "0.41Tesla"])
    # --- Power Ferrite core loss from the JSON material ---
    # Ferroxcube Steinmetz coefficients workbook, 300-400 kHz band  *** EXTRAPOLATED: 500 kHz is outside the tabulated range ***
    # *** WARNING: 500 kHz / 100 C is outside the material's tabulated range - extrapolated. ***
    # Pv[W/m3] = cm*f[Hz]^x*B[T]^y ; cm=0.00078696 x=2.0550 y=2.5350, mass_density=4800 kg/m3
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.EditMaterial("FERRITE_3C95_simple", ["NAME:FERRITE_3C95_simple", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
        ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
        "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0.2",
        ["NAME:core_loss_type", "property_type:=", "ChoiceProperty", "Choice:=", "Power Ferrite"],
        "core_loss_cm:=", "0.00078696", "core_loss_x:=", "2.055000", "core_loss_y:=", "2.535000", "core_loss_kdc:=", "0", "mass_density:=", "4800kg_per_m3", "core_loss_equiv_cut_depth:=", "0.001meter"])


def _board(oProject, editor):
    # PCB dielectric from the selected stack material: Polyimide
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.AddMaterial(["NAME:PCB_DIEL_POLYIMIDE", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
        ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
        "permittivity:=", "3.4", "dielectric_loss_tangent:=", "0.002"])

    # Copper at 100.000 C; conductivity 44130128.1 S/m.
    oDefinitionManager.AddMaterial(["NAME:PM_COPPER", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], "conductivity:=", "44130128.1", "permeability:=", "1"])
    copper = {"P1": [], "S1": []}
    holes = {"P1": [], "S1": []}
    for layer, (tag, z) in enumerate((
            ("S1_t1", "1.970000mm"),
            ("P1_t1", "1.773000mm"),
            ("S1_t2", "1.576000mm"),
            ("P1_t2", "1.379000mm"),
            ("S1_t1", "1.182000mm"),
            ("P1_t3", "0.985000mm"),
            ("S1_t2", "0.788000mm"),
            ("P1_t4", "0.591000mm"),
            ("S1_t1", "0.394000mm"),
            ("P1_t5", "0.197000mm"),
            ("S1_t2", "0.000000mm"),
    ), 1):
        name = tag + "_L%02d" % layer
        winding = tag[:2]
        _sweep(editor, name, winding, tag, z, "0.070000mm")
        copper[winding].append(name)
    for site, (winding, centers) in enumerate(_SITES):
        for index, (x, y) in enumerate(centers):
            name = "VIA_%s_%d_%d" % (winding, site, index)
            _cylinder(editor, name, winding, x, y, "0mm", "0.250000mm", "2.040000mm")
            _cylinder(editor, name+"_H", winding, x, y, "0mm", "0.215000mm", "2.040000mm")
            copper[winding].append(name)
            holes[winding].append(name+"_H")
    for winding in ("P1", "S1"):
        _unite(editor, copper[winding])
        editor.ChangeProperty(["NAME:AllTabs", ["NAME:Geometry3DAttributeTab",
                               ["NAME:PropServers", copper[winding][0]],
                               ["NAME:ChangedProps", ["NAME:Name", "Value:=", winding]]]])
        _subtract(editor, winding, holes[winding], keep=True)
    editor.CreateBox(["NAME:BoxParameters", "XPosition:=", "-13.701725mm", "YPosition:=", "-13.701725mm",
                      "ZPosition:=", "0mm", "XSize:=", "27.403450mm", "YSize:=", "27.403450mm",
                      "ZSize:=", "2.040000mm"], _attributes("PCB", "PCB"))
    _cylinder(editor, "CUT_POLE", "CUT", "0mm", "0mm", "-1mm", "4.175000mm", "4.040000mm")
    _sweep(editor, "CUT_SLOT_R", "CUT", "CUT_SLOT_R", "-1.000000mm", "4.040000mm")
    _sweep(editor, "CUT_SLOT_L", "CUT", "CUT_SLOT_L", "-1.000000mm", "4.040000mm")
    _subtract(editor, "PCB", ["CUT_POLE", "CUT_SLOT_R", "CUT_SLOT_L"])
    _subtract(editor, "PCB", ["P1", "S1"], keep=True)
    _subtract(editor, "PCB", holes["P1"] + holes["S1"])


def _core(editor):
    for side, yoke_z, pole_z in (("BOT", "-2.580000mm", "-0.580000mm"),
                                 ("TOP", "2.620000mm", "1.020000mm")):
        _sweep(editor, "CORE_"+side, "CORE", "CORE", yoke_z, "2.000000mm")
        _cylinder(editor, "POLE_"+side, "CORE", "0mm", "0mm", pole_z, "4.000000mm", "1.600000mm")
        for end in ("R", "L"):
            _sweep(editor, "LEG_"+side+"_"+end, "CORE", "LEG_"+end, pole_z, "1.600000mm")
        _unite(editor, ["CORE_"+side, "POLE_"+side, "LEG_"+side+"_R", "LEG_"+side+"_L"])


def _region(oEditor):
    oEditor.CreateRegion(["NAME:RegionParameters", "+XPaddingType:=", "Absolute Position", "+XPadding:=", "41.105175mm", "-XPaddingType:=", "Absolute Position", "-XPadding:=", "-41.105175mm", "+YPaddingType:=", "Absolute Position", "+YPadding:=", "41.105175mm", "-YPaddingType:=", "Absolute Position", "-YPadding:=", "-41.105175mm", "+ZPaddingType:=", "Absolute Position", "+ZPadding:=", "11.820000mm", "-ZPaddingType:=", "Absolute Position", "-ZPadding:=", "-9.780000mm"],
        ["NAME:Attributes", "Name:=", "Region", "Flags:=", "Wireframe#", "Color:=", "(255 255 255)", "Transparency:=", 1, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"vacuum\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])


def check_faces(boundary, name, faces, log):
    """AEDT 2026 returns the face IDs as strings on some installations."""
    try:
        actual = [int(i) for i in boundary.GetAssignment(name)]
    except Exception as exc:
        log("CHECK %s on faces %s in Boundary Display. Readback unavailable: %s" %
            (name, faces, exc))
        return
    if sorted(actual) != sorted(faces):
        raise RuntimeError("%s faces %s differ from expected %s." % (name, actual, faces))


def outer_flux(design, editor, log, lead_faces=()):
    """Match the R2 flux condition using only the six vacuum Region faces."""
    faces = [int(fid) for fid in (editor.GetFaceIDs("Region") or [])]
    if (len(faces) != 6 or len(set(faces)) != 6 or min(faces) <= 0 or
            set(faces).intersection(lead_faces)):
        raise ValueError("Expected six distinct exterior Region faces clear of terminal IDs: %s" % faces)
    boundary = design.GetModule("BoundarySetup")
    boundary.AssignFluxTangential(["NAME:PM_OuterFlux", "Faces:=", faces])
    log("PM_OuterFlux: Flux Tangential assigned to Region faces %s." % faces)
    check_faces(boundary, "PM_OuterFlux", faces, log)


def core_and_region(oProject, oEditor):
    """Case C. The layout component already supplies all PCB materials and geometry."""
    _ferrite(oProject)
    _core(oEditor)
    _region(oEditor)


def boundary_model(project, editor):
    """Case B. Unite the four wall leads before applying the absolute region."""
    _ferrite(project)
    _board(project, editor)
    _core(editor)
    for pin, x, y in WALL_PINS:
        name = "WALL_" + pin
        _cylinder(editor, name, "WALL", x, y, "2.040000mm", "0.977500mm", "9.780000mm")
        _unite(editor, [pin[:2], name])
    _region(editor)
