"""Maxwell Circuit helpers for PM_FWX_01 2D and 3D free current sharing.

Derived from Studio 7.28.1's 01_build_foil_circuit.py. Extend both the drawn
schematic and the independently checked SPH reference with signed phase.
AEDT 2026 R1 help, External Circuit Setup for 3D AC Magnetic, specifies
that ISin Phase is a DELAY. The source phasor angle has the opposite sign.
Only the verified schematic export is used to drive the field solution.
"""
import copy
import io
import os
import math
import re


def _foil_number(token, unit):
    # AEDT normally exports SI numbers. Accept explicit units, scientific
    # notation and unambiguous engineering prefixes, including SPICE "meg".
    m = re.match(r"^([+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)([A-Za-z]*)$", token)
    if not m:
        raise ValueError("Expected a numeric foil circuit value, got " + token)
    number, tail = m.groups()
    if unit and tail.lower().endswith(unit):
        tail = tail[:-len(unit)]
    elif tail == "M":
        raise ValueError("Ambiguous bare M suffix. Use meg or an explicit unit.")
    scale = {"": 1., "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3,
             "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
    if tail.lower() == "meg":
        tail = "M"
    if tail not in scale:
        raise ValueError("Unexpected foil circuit unit in " + token)
    value = float(number) * scale[tail]
    if (math.isnan(value) or math.isinf(value)
            or (value == 0. and re.search("[1-9]", number.lower().split("e")[0]))):
        raise ValueError("Out-of-range foil circuit value " + token)
    return value


def _foil_cards(text):
    coils, sources, names = {}, [], set()
    ended = False
    for i, raw in enumerate(text.lstrip(u"\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if ended:
            raise ValueError("Unexpected data after .end in the foil circuit.")
        if line.lower() == ".end":
            ended = True
            continue
        card = line.split(None, 3)
        if len(card) != 4 or not re.match(r"^[LI][A-Za-z0-9_.-]+$", card[0], re.I):
            raise ValueError("Unexpected foil circuit card on line %d: %s" % (i, line))
        name, first, last, params = card
        if name.lower() in names:
            raise ValueError("Duplicate circuit element " + name)
        names.add(name.lower())
        nodes = (first.lower(), last.lower())
        if first.lower() == last.lower() or not all(re.match(r"^[a-z0-9_.-]+$", n) for n in nodes):
            raise ValueError("Shorted or invalid terminals at " + name)
        if name[0].lower() == "l":
            fields = params.split()
            if len(fields) != 2 or fields[1].lower() != "winding" or _foil_number(fields[0], "") != 1.:
                raise ValueError("Expected one external winding at " + name)
            coils[name] = nodes
        else:
            match = re.match(r"^sin\s*\(([^()]*)\)$", params, re.I)
            if not match:
                raise ValueError("Expected a sinusoidal current source at " + name)
            body = match.group(1)
            fields = body.split(",") if "," in body else body.split()
            if len(fields) != 6:
                raise ValueError("Expected six SIN parameters at " + name)
            values = [_foil_number(x.strip(), unit) for x, unit in
                      zip(fields, ("a", "a", "hz", "s", "", "deg"))]
            if any(values[j] != 0. for j in (0, 3, 4)) or values[1] < 0 or values[2] <= 0:
                raise ValueError("Invalid bias, amplitude, frequency, time delay or damping at " + name)
            sources.append((name, nodes, values[1], values[2], values[5]))
    if not ended or not coils or not sources:
        raise ValueError("Incomplete foil circuit. Expected windings, current sources and .end.")
    return coils, sources


def check_schematic_netlist(reference, exported):
    """Return the actual current source names in file order after checking the SPH.

    AEDT assigns node and source identifiers. Each named foil and its ordered
    pins fixes the node correspondence, with node 0 reserved for ground.
    Check both directions to catch split nets as well as unintended joins.
    """
    expected, drives = _foil_cards(reference)
    actual, sources = _foil_cards(exported)
    if set(expected) != set(actual):
        raise ValueError("Unexpected or missing foil windings: " +
                         ", ".join(sorted(set(expected) ^ set(actual))))
    forward, reverse = {"0": "0"}, {"0": "0"}
    for name in sorted(expected):
        for a, b in zip(expected[name], actual[name]):
            if forward.setdefault(a, b) != b or reverse.setdefault(b, a) != a:
                raise ValueError("Check schematic wiring and pin order at " + name)

    # Exactly one 0 -> input SIN source per winding, including passive sides.
    targets = {}
    for name, pair, peak, hz, phase in drives:
        if pair[0] != "0" or pair[1] not in forward or pair[1] in targets:
            raise ValueError("Invalid reference source connection at " + name)
        targets[pair[1]] = (peak, hz, phase)
    for name, pair, peak, hz, phase in sources:
        node = reverse.get(pair[1])
        if pair[0] != "0" or node not in targets:
            raise ValueError("Unexpected source or reversed source polarity at " + name)
        wanted_peak, wanted_hz, wanted_phase = targets.pop(node)
        if abs((phase - wanted_phase + 180.) % 360. - 180.) > 1.e-8:
            raise ValueError("Wrong phase delay at " + name)
        if (abs(peak - wanted_peak) > 1e-9 * wanted_peak or
                abs(hz - wanted_hz) > 1e-9 * wanted_hz):
            raise ValueError("Wrong peak current or frequency at " + name)
    if targets:
        raise ValueError("Missing schematic current source.")
    return [source[0] for source in sources]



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
        _foil_property(editor, source, "Phase", "%gdeg" % side["delay_deg"])
        gx, gy = side["ground"]
        uid += 1
        editor.CreateGround(["NAME:GroundProps", "Id:=", uid], _foil_attrs(page, gx, gy-1))
        for wire in side["wires"]:
            uid += 1
            ends = ["(%.9f, %.9f)" % (a*_FOIL_GRID, b*_FOIL_GRID) for a, b in wire]
            editor.CreateWire(["NAME:WireData", "Name:=", "", "Id:=", uid, "Points:=", ends],
                              ["NAME:Attributes", "Page:=", page])

        top = max(c["y"] for c in side["coils"])
        state = ("%.8g A peak at %g deg" % (side["peak_A"], -side["delay_deg"])
                 if side["peak_A"]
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


# Reference graph and diagram positions from the original two-page fixture.
_REFERENCE = u"""* 0;foil_circuit.ckt
*BeginParamDef
*EndParamDef

*begin toplevel circuit
I1 0 net_1 SIN (0 %(P1_A)g 500000 0 0 %(P1_delay)g)
LSource_L02 net_1 net_2 1 Winding
LSource_L04 net_2 net_3 1 Winding
LSource_L06 net_3 net_4 1 Winding
LSource_L08 net_4 net_5 1 Winding
LSource_L10 net_5 0 1 Winding
I2 0 net_6 SIN (0 %(S1_A)g 500000 0 0 %(S1_delay)g)
LSource_L01 net_6 net_7 1 Winding
LSource_L05 net_6 net_7 1 Winding
LSource_L09 net_6 net_7 1 Winding
LSource_L03 net_7 0 1 Winding
LSource_L07 net_7 0 1 Winding
LSource_L11 net_7 0 1 Winding

*end toplevel circuit
.end
"""
_PAGES = [{'number': 1,
  'winding': 'P1',
  'coils': [{'layer': 2, 'port': 'Source_L02', 'turn': 1, 'x': 7, 'y': 0},
            {'layer': 4, 'port': 'Source_L04', 'turn': 2, 'x': 25, 'y': 0},
            {'layer': 6, 'port': 'Source_L06', 'turn': 3, 'x': 43, 'y': 0},
            {'layer': 8, 'port': 'Source_L08', 'turn': 4, 'x': 61, 'y': 0},
            {'layer': 10, 'port': 'Source_L10', 'turn': 5, 'x': 79, 'y': 0}],
  'wires': [[[0, 0], [5, 0]],
            [[9, 0], [14, 0]],
            [[14, 0], [18, 0]],
            [[18, 0], [23, 0]],
            [[27, 0], [32, 0]],
            [[32, 0], [36, 0]],
            [[36, 0], [41, 0]],
            [[45, 0], [50, 0]],
            [[50, 0], [54, 0]],
            [[54, 0], [59, 0]],
            [[63, 0], [68, 0]],
            [[68, 0], [72, 0]],
            [[72, 0], [77, 0]],
            [[81, 0], [86, 0]],
            [[0, 0], [0, -10]],
            [[0, -10], [41, -10]],
            [[45, -10], [86, -10]],
            [[86, -10], [86, 0]]],
  'source': [43, -10],
  'ground': [86, -10]},
 {'number': 2,
  'winding': 'S1',
  'coils': [{'layer': 1, 'port': 'Source_L01', 'turn': 1, 'x': 7, 'y': 0},
            {'layer': 5, 'port': 'Source_L05', 'turn': 1, 'x': 7, 'y': 8},
            {'layer': 9, 'port': 'Source_L09', 'turn': 1, 'x': 7, 'y': 16},
            {'layer': 3, 'port': 'Source_L03', 'turn': 2, 'x': 25, 'y': 0},
            {'layer': 7, 'port': 'Source_L07', 'turn': 2, 'x': 25, 'y': 8},
            {'layer': 11, 'port': 'Source_L11', 'turn': 2, 'x': 25, 'y': 16}],
  'wires': [[[0, 0], [5, 0]],
            [[9, 0], [14, 0]],
            [[0, 8], [5, 8]],
            [[9, 8], [14, 8]],
            [[0, 0], [0, 8]],
            [[14, 0], [14, 8]],
            [[0, 16], [5, 16]],
            [[9, 16], [14, 16]],
            [[0, 8], [0, 16]],
            [[14, 8], [14, 16]],
            [[14, 0], [18, 0]],
            [[18, 0], [23, 0]],
            [[27, 0], [32, 0]],
            [[18, 8], [23, 8]],
            [[27, 8], [32, 8]],
            [[18, 0], [18, 8]],
            [[32, 0], [32, 8]],
            [[18, 16], [23, 16]],
            [[27, 16], [32, 16]],
            [[18, 8], [18, 16]],
            [[32, 8], [32, 16]],
            [[0, 0], [0, -10]],
            [[0, -10], [14, -10]],
            [[18, -10], [32, -10]],
            [[32, -10], [32, 0]]],
  'source': [16, -10],
  'ground': [32, -10]}]

# Ordered (peak amperes, ISin phase delay in degrees) for P1 then S1.
_DRIVE = {
    "S": ((0., 0.), (1., 0.)),
    "P": ((1., 0.), (0., 0.)),
    "OPP": ((1., 0.), (2.5, -180.)),
    "Q": ((1., 0.), (2.5, -90.)),
}


def plan(drive):
    pages = copy.deepcopy(_PAGES)
    parameters = {}
    for side, pair in zip(pages, _DRIVE[drive]):
        side["peak_A"], side["delay_deg"] = pair
        parameters[side["winding"] + "_A"] = pair[0]
        parameters[side["winding"] + "_delay"] = pair[1]
    return pages, _REFERENCE % parameters


def connect(project, design, design_name, drive, out_dir, log):
    """Attach 11 one-turn external solid windings in a freshly saved project."""
    pages, expected = plan(drive)
    path = os.path.join(out_dir, "foil_circuit.sph")
    exported = os.path.join(out_dir, "Foil_Circuit_from_AEDT.sph")
    if os.path.exists(path) or os.path.exists(exported):
        raise IOError("Existing netlist in output directory. Use a new run.")
    with io.open(path, "w", encoding="ascii") as stream:
        stream.write(expected)
    project.InsertDesign("Maxwell Circuit", _FOIL_SCHEMATIC, "", "")
    try:
        circuit = project.SetActiveDesign(_FOIL_SCHEMATIC)
        editor = circuit.SetActiveEditor("SchematicEditor")
        draw_foil_pages(editor, pages, 500000., log)
        project.Save()
        if circuit.ExportNetlist("", exported) is False or not os.path.isfile(exported):
            raise RuntimeError("Maxwell Circuit did not export a netlist.")
        with io.open(exported, "r", encoding="utf-8-sig", errors="replace") as stream:
            sources = check_schematic_netlist(expected, stream.read())
    finally:
        project.SetActiveDesign(design_name)
    attach_foil_netlist(design.GetModule("BoundarySetup"), exported, sources)
    log("Verified drive %s, ordered pins, peaks and ISin phase delays. Attached %s." %
        (drive, ", ".join(sources)))
    project.Save()
