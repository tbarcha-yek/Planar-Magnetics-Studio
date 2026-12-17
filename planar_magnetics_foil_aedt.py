"""Native Maxwell Circuit drawing and export. Embedded in AEDT IronPython 2.7."""
import io
import os
import traceback

_FOIL_GRID = 0.00254  # The Maxwell Circuit symbol grid is 100 mil, in metres.
_FOIL_SCHEMATIC = "Foil_Circuit"


def _foil_attrs(page, x, y, angle=0):
    return ["NAME:Attributes", "Page:=", page, "X:=", x * _FOIL_GRID,
            "Y:=", y * _FOIL_GRID, "Angle:=", angle, "Flip:=", False]


def _foil_property(editor, ref, name, value, unit=""):
    # Legacy Maxwell libraries spell the name parameter with a lowercase n.
    if name == "Name":
        try:
            names = list(editor.GetProperties("PassedParameterTab", ref) or [])
        except Exception:
            names = []
        name = next((k for k in names if k.lower() == "name"), name)
    change = ["NAME:" + name, "OverridingDef:=", True, "Value:=", value + unit]
    if unit:
        change.extend(["NetlistUnits:=", unit])
    editor.ChangeProperty(["NAME:AllTabs", ["NAME:PassedParameterTab",
                           ["NAME:PropServers", ref], ["NAME:ChangedProps", change]]])


def _foil_component(editor, number, symbol, page, x, y, angle=0):
    lib = "Maxwell Circuit Elements\\" + symbol
    ref = editor.CreateComponent(["NAME:ComponentProps", "Name:=", lib, "Id:=", str(number)],
                                 _foil_attrs(page, x, y, angle))
    if not ref:
        raise RuntimeError("Cannot place " + symbol + " on page " + str(page))
    return ref


def _foil_horizontal_source(editor, ref):
    # Some desktop wrappers pass angles in radians rather than native degrees.
    # Read pin geometry if available and correct a nonhorizontal placement
    # before any wires are drawn. The final SPH check is mandatory either way.
    try:
        pins = list(editor.GetComponentPins(ref) or [])
        if len(pins) != 2:
            return
        y = [float(str(editor.GetComponentPinLocation(ref, p, False)).split("=")[-1])
             for p in pins]
    except Exception:
        return
    if abs(y[0]-y[1]) > 1.e-7:
        editor.ChangeProperty(["NAME:AllTabs", ["NAME:BaseElementTab",
            ["NAME:PropServers", ref], ["NAME:ChangedProps",
            ["NAME:Component Angle", "Value:=", "270deg"]]]])


def _foil_text(editor, number, page, x, y, text, size, log):
    # Decorative labels are separate from the electrical component names.
    xx, yy = x*_FOIL_GRID, y*_FOIL_GRID
    try:
        editor.CreateText(["NAME:TextData", "X:=", xx, "Y:=", yy, "Size:=", size,
                           "Angle:=", 0, "Text:=", text, "Color:=", 0, "Id:=", number,
                           "ShowRect:=", False, "X1:=", xx, "Y1:=", yy,
                           "X2:=", xx+.04, "Y2:=", yy-.006, "RectLineWidth:=", 0,
                           "RectBorderColor:=", 0, "RectFill:=", 0, "RectColor:=", 0],
                          ["NAME:Attributes", "Page:=", page])
    except Exception as exc:
        log(u"Optional schematic label unavailable: %s" % exc)


def draw_foil_pages(editor, pages, hz, log):
    """One isolated current loop per page, with a common voltage datum."""
    uid = 1000
    for side in pages:
        page = side["number"]
        if page > 1:
            editor.CreatePage("Page%d" % page)
        log(u"Page %d: %s, %.12g A peak" % (page, side["winding"], side["peak_A"]))
        turns = {}
        for coil in side["coils"]:
            uid += 1
            part = _foil_component(editor, uid, "Dedicated Elements:Winding",
                                   page, coil["x"], coil["y"])
            _foil_property(editor, part, "Name", coil["port"])
            turns[coil["turn"]] = coil["x"]

        # Ground the end of the last series turn. For a positive source the
        # bottom branch must inject toward the first (left) winding terminal.
        uid += 1
        x, y = side["source"]
        source = _foil_component(editor, uid, "Sources:ISin", page, x, y, -90)
        _foil_horizontal_source(editor, source)
        _foil_property(editor, source, "Ia", "%.16g" % side["peak_A"], "A")
        _foil_property(editor, source, "IFreq", "%.16g" % hz)
        _foil_property(editor, source, "Phase", "0deg")
        gx, gy = side["ground"]
        uid += 1
        editor.CreateGround(["NAME:GroundProps", "Id:=", uid], _foil_attrs(page, gx, gy-1))
        for wire in side["wires"]:
            uid += 1
            ends = ["(%.9f, %.9f)" % (a*_FOIL_GRID, b*_FOIL_GRID) for a, b in wire]
            editor.CreateWire(["NAME:WireData", "Name:=", "", "Id:=", uid, "Points:=", ends],
                              ["NAME:Attributes", "Page:=", page])

        top = max(c["y"] for c in side["coils"])
        state = ("%.8g A peak at 0 deg" % side["peak_A"] if side["peak_A"]
                 else "Open port (0 A)")
        title = u"%s    |    %s    |    %.8g kHz" % (side["winding"], state, hz/1000.)
        uid += 1
        _foil_text(editor, uid, page, 0, top+10, title, 14, log)
        for turn in sorted(turns):
            uid += 1
            _foil_text(editor, uid, page, turns[turn]-3, top+5, "Turn %d" % turn, 11, log)
        editor.ZoomToFit()


def attach_foil_netlist(boundary, path, sources):
    """Use source IDs assigned by the editor. All ISin sources use TIME."""
    types = [1]*len(sources)
    try:
        result = boundary.EditExternalCircuit(path, sources, types, [], [])
    except Exception as exc:
        # IronPython may surface COM DISP_E_BADPARAMCOUNT for the older
        # three-argument binding. Propagate actual circuit import failures.
        code = getattr(exc, "ErrorCode", getattr(exc, "HResult", None))
        if not isinstance(exc, TypeError) and code not in (-2147352562, 0x8002000E):
            raise
        result = boundary.EditExternalCircuit(path, sources, types)
    if result is False:
        raise RuntimeError("Maxwell rejected the external foil circuit.")


def build_foil_schematic(desktop, project, field, project_path, job, check_netlist):
    root = os.path.dirname(project_path)
    log_path = os.path.join(root, "foil_build.log")
    reference = os.path.join(root, "foil_circuit.sph")
    exported = os.path.join(root, "Foil_Circuit_from_AEDT.sph")

    def log(message):
        with io.open(log_path, "a", encoding="utf-8") as out:
            out.write(u"%s\n" % message)

    try:
        log(u"Building %s and %s" % (job["design"], _FOIL_SCHEMATIC))
        if os.path.exists(exported):
            raise IOError("Existing schematic export. Use a fresh kit folder.")
        with io.open(reference, "r", encoding="ascii") as stream:
            if stream.read() != job["reference"]:
                raise ValueError("Circuit mismatch. Restore foil_circuit.sph from the same export.")
        project.InsertDesign("Maxwell Circuit", _FOIL_SCHEMATIC, "", "")
        circuit = project.SetActiveDesign(_FOIL_SCHEMATIC)
        editor = circuit.SetActiveEditor("SchematicEditor")
        draw_foil_pages(editor, job["pages"], job["frequency_hz"], log)
        # Give the exported SPH its true project and design link. Keep the
        # drawing available for diagnosis if verification fails.
        project.SaveAs(project_path, False)
        log("Exporting schematic to " + exported)
        if circuit.ExportNetlist("", exported) is False or not os.path.isfile(exported):
            raise RuntimeError("The Maxwell Circuit editor did not export a netlist.")
        # The only non-ASCII characters can be in header comments, e.g. a path.
        with io.open(exported, "r", encoding="utf-8-sig", errors="replace") as stream:
            sources = check_netlist(job["reference"], stream.read())
        log("Verified winding connections, polarity and sources: " + ", ".join(sources))
        project.SetActiveDesign(job["design"])
        attach_foil_netlist(field.GetModule("BoundarySetup"), exported, sources)
        project.SetActiveDesign(_FOIL_SCHEMATIC)
        circuit.SetActiveEditor("SchematicEditor").ZoomToFit()
        project.Save()
        log("Circuit attached. Build complete. No analysis started.")
    except Exception as exc:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, u"Foil circuit build incomplete: %s. See %s" % (exc, log_path))
        raise
    desktop.AddMessage(project.GetName(), _FOIL_SCHEMATIC, 0,
        "Circuit verified and attached. Inspect the pages here. To solve, select " +
        job["design"] + " and analyze Setup1.")
