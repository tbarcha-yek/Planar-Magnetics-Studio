# -*- coding: utf-8 -*-
"""AEDT IronPython runtime. Embedded verbatim in each standalone pad-port export."""
import math
import os


def _pp_edb_object(obj, description):
    if obj is None or (hasattr(obj, "IsNull") and obj.IsNull()):
        raise RuntimeError("EDB could not create " + description)
    return obj


def _pp_edb_check(result, description):
    # Some EDB setters have a void return, others return a success flag.
    if result is not None and not result:
        raise RuntimeError("EDB rejected " + description)


def _pp_edb_contour(edb, segments):
    """Build true circular arcs. Check their midpoints, including the long horseshoe arcs."""
    from System.Collections.Generic import List
    geom = edb.Geometry
    val = edb.Utility.Value

    def point(xy):
        return geom.PointData(val(xy[0] * .001), val(xy[1] * .001))

    arcs = List[geom.ArcData]()
    for segment in segments:
        a, b = segment[1], segment[-1]
        start, end = point(a), point(b)
        if segment[0] == "line":
            arcs.Add(geom.ArcData(start, end))
            continue
        mid = segment[2]
        height_m = .001 * math.hypot(mid[0] - .5 * (a[0] + b[0]),
                                      mid[1] - .5 * (a[1] + b[1]))
        for h in (height_m, -height_m):
            arc = geom.ArcData(start, end, h)
            p = arc.GetMidPoint()
            error_m = math.hypot(p.X.ToDouble() - .001 * mid[0], p.Y.ToDouble() - .001 * mid[1])
            if error_m <= 1.e-9:
                arcs.Add(arc)
                break
        else:
            raise RuntimeError("EDB arc midpoint does not reproduce the Studio contour.")
    return _pp_edb_object(geom.PolygonData.CreateFromArcs(arcs, True), "closed contour")


def _pp_layer_handle(layer):
    # The collection owns its native layers. Newer EDB wrappers can otherwise
    # free a layer a second time when the managed wrapper is collected.
    from System.Reflection import BindingFlags
    prop = layer.GetType().GetProperty("IsOwner", BindingFlags.Instance | BindingFlags.NonPublic)
    if prop is not None and prop.CanWrite:
        prop.SetValue(layer, False, None)
    return layer


def _pp_edb_layers(edb, layout, spec):
    cell, val = edb.Cell, edb.Utility.Value
    layers = cell.LayerCollection()
    _pp_edb_check(layers.SetMode(cell.LayerCollectionMode.Overlapping), "explicit stack elevations")
    for item in spec["layers"]:
        signal = item["signal"]
        kind = cell.LayerType.SignalLayer if signal else cell.LayerType.DielectricLayer
        layer = cell.StackupLayer(item["name"], kind, val(item["thickness_mm"] * .001),
                                  val(item["z_mm"] * .001), "PM_Pad_Cu" if signal else "PM_Pad_Diel")
        if signal:
            _pp_edb_check(layer.SetFillMaterial("PM_Pad_Diel"), "dielectric filling")
        _pp_edb_check(layers.AddStackupLayerAtElevation(layer), "stack layer " + item["name"])
        _pp_layer_handle(layer)
    outline_layer = cell.Layer("PM_Outline", cell.LayerType.OutlineLayer)
    _pp_edb_check(layers.AddLayerBottom(outline_layer), "outline layer")
    _pp_layer_handle(outline_layer)
    _pp_edb_check(layout.SetLayerCollection(layers), "ordered PCB stackup")
    actual = layout.GetLayerCollection()
    signals = []
    for item in spec["layers"]:
        layer = _pp_layer_handle(_pp_edb_object(cell.Layer.FindByName(actual, item["name"]), item["name"]))
        if item["signal"]:
            signals.append(layer)
        if abs(float(layer.GetLowerElevation()) - .001 * item["z_mm"]) > 1.e-9:
            raise RuntimeError("Imported PCB elevation differs for " + item["name"])
    return signals


def _pp_edb_materials(edb, db, spec):
    definition = edb.Definition
    properties = definition.MaterialPropertyId
    for name, sigma, er in (("PM_Pad_Cu", spec["sigma_S_m"], 1.),
                            ("PM_Pad_Diel", 0., spec["er"])):
        material = _pp_edb_object(definition.MaterialDef.Create(db, name), name)
        for prop, magnitude in ((properties.Conductivity, sigma), (properties.Permittivity, er),
                                (properties.Permeability, 1.), (properties.DielectricLossTangent, 0.),
                                (properties.MagneticLossTangent, 0.)):
            _pp_edb_check(material.SetProperty(prop, edb.Utility.Value(magnitude)), name + " material data")


def _pp_edb_padstack(edb, db, name, layers, diameter_mm, hole_mm=None, plating=None):
    from System import Array
    definition, val = edb.Definition, edb.Utility.Value
    zero = val(0.)
    data = definition.PadstackDefData.Create()
    _pp_edb_check(data.SetMaterial("PM_Pad_Cu"), name + " material")
    circle = definition.PadGeometryType.Circle
    if hole_mm is not None:
        hole = Array[val]([val(hole_mm * .001)])
        _pp_edb_check(data.SetHoleParameters(circle, hole, zero, zero, zero), name + " drill")
        _pp_edb_check(data.SetHoleRange(definition.PadstackHoleRange.Through), name + " hole range")
        _pp_edb_check(data.SetHolePlatingPercentage(val(plating)), name + " plating")
    size = Array[val]([val(diameter_mm * .001)])
    for layer in layers:
        _pp_edb_check(data.SetPadParameters(layer.GetName(), definition.PadType.RegularPad,
                                            circle, size, zero, zero, zero), name + " land")
    pad = _pp_edb_object(definition.PadstackDef.Create(db, name), name)
    _pp_edb_check(pad.SetData(data), name + " padstack definition")
    return pad


def _pp_edb_contacts(edb, db, layout, spec, signals, nets):
    """Use the through barrels for conduction. Put port pins on top copper only."""
    from System.Collections.Generic import List
    val, cell = edb.Utility.Value, edb.Cell
    top, bottom = signals[0], signals[-1]
    barrel_def = _pp_edb_padstack(edb, db, "PM_Through", signals, spec["land_diameter_mm"],
                                  spec["drill_mm"], spec["plating_percent"])
    contact_def = _pp_edb_padstack(edb, db, "PM_TopContact", [top], spec["contact_diameter_mm"])
    ports = dict(spec["windings"])
    pins = {}
    pad_instance = cell.Primitive.PadstackInstance
    cmp_def = _pp_edb_object(edb.Definition.ComponentDef.Create(db, "PM_TerminalLands", None),
                             "surface contact component definition")
    all_pins = []
    for site_no, site in enumerate(spec["sites"]):
        winding, kind = site["winding"], site["kind"]
        for index, (x, y) in enumerate(site["barrels"]):
            point = edb.Geometry.PointData(val(.001 * x), val(.001 * y))
            name = "V%03d_%02d" % (site_no + 1, index + 1)
            _pp_edb_object(pad_instance.Create(layout, nets[winding], name, barrel_def, point, val(0.),
                                              top, bottom, None, None), name)
            if kind == "link":
                continue
            # Place each zero-height feed inside an existing surface annulus. It cannot
            # introduce copper outside the pad, fill its bore or feed a hidden foil.
            x_contact = x + spec["contact_offset_mm"]
            pt = edb.Geometry.PointData(val(.001 * x_contact), val(.001 * y))
            name = "%s_%s_%02d" % (ports[winding], kind.upper(), index + 1)
            pin = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, contact_def, pt,
                                                     val(0.), top, top, None, None), name)
            _pp_edb_check(pin.SetIsLayoutPin(True), "surface pin " + name)
            _pp_edb_object(edb.Definition.ComponentDefPin.Create(cmp_def, name), "definition pin " + name)
            all_pins.append(pin)
            pins.setdefault((winding, kind), []).append(pin)
    component = _pp_edb_object(cell.Hierarchy.Component.Create(layout, "PM_Lands", cmp_def.GetName()),
                               "terminal lands")
    for pin in all_pins:
        _pp_edb_check(component.AddMember(pin), "terminal land " + pin.GetName())
    _pp_edb_check(component.SetComponentType(edb.Definition.ComponentType.Other), "terminal component type")
    _pp_edb_check(component.SetPlacementLayer(top), "top-side port placement")

    for winding, port_name in spec["windings"]:
        terms = []
        for kind, is_reference in (("in", False), ("out", True)):
            members = List[pad_instance]()
            for pin in pins[(winding, kind)]:
                members.Add(pin)
            group = _pp_edb_object(cell.Hierarchy.PinGroup.Create(layout, port_name + "_" + kind, members),
                                   winding + " " + kind + " pad cluster")
            _pp_edb_check(group.SetNet(nets[winding]), "pad group net")
            terminal_name = port_name + ("_Ref" if is_reference else "")
            term = _pp_edb_object(cell.Terminal.PinGroupTerminal.Create(layout, nets[winding], terminal_name,
                                                                       group, is_reference), terminal_name)
            _pp_edb_check(term.SetBoundaryType(cell.Terminal.BoundaryType.PortBoundary), terminal_name)
            _pp_edb_check(term.SetIsCircuitPort(True), terminal_name + " circuit port")
            terms.append(term)
        _pp_edb_check(terms[0].SetReferenceTerminal(terms[1]), port_name + " reference")
        # Reference impedance is layout metadata. Applied I/V is set in Maxwell.
        _pp_edb_check(terms[0].SetImpedance(val(50.)), port_name + " reference impedance")


def build_pad_layout(desktop, directory, spec):
    """Return an on-disk single-cell EDB and the positive circuit port of each winding."""
    import clr
    import sys
    from System import Tuple, Double, Boolean
    install = desktop.GetExeDir()
    if install not in sys.path:
        sys.path.append(install)
    clr.AddReference("Ansys.Ansoft.Edb")
    from Ansys.Ansoft import Edb as edb
    path = os.path.abspath(os.path.join(directory, "PM_Windings.aedb"))
    if os.path.exists(path):
        raise RuntimeError("The pad-port layout path already exists: " + path)
    db = _pp_edb_object(edb.Database.Create(path), "device layout " + path)
    try:
        cell = _pp_edb_object(edb.Cell.Cell.Create(db, edb.Cell.CellType.CircuitCell, "PM_Windings"),
                              "PCB design")
        layout = cell.GetLayout()
        _pp_edb_materials(edb, db, spec)
        signals = _pp_edb_layers(edb, layout, spec)
        nets = dict((w, _pp_edb_object(edb.Cell.Net.Create(layout, w), w)) for w, p in spec["windings"])
        profile = _pp_edb_contour(edb, spec["outline"])
        for cutout in spec["cutouts"]:
            profile.AddHole(_pp_edb_contour(edb, cutout))
        if len(list(profile.Holes)) != len(spec["cutouts"]):
            raise RuntimeError("The routed PCB profile is missing a cutout.")
        outline_net_name = "PM_Outline"
        while outline_net_name.lower() in [name.lower() for name in nets]:
            outline_net_name += "_"
        outline_net = _pp_edb_object(edb.Cell.Net.Create(layout, outline_net_name), "board outline net")
        outline = _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, "PM_Outline", outline_net, profile),
                                 "routed board outline")
        extent = cell.GetHFSSExtentInfo()
        extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.Polygon
        extent.DielectricBasePolygon = outline
        extent.DielectricExtentSize = Tuple[Double, Boolean](0., False)
        _pp_edb_check(cell.SetHFSSExtentInfo(extent), "PCB dielectric extent")
        for foil in spec["foils"]:
            _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, foil["layer"], nets[foil["winding"]],
                                                            _pp_edb_contour(edb, foil["contour"])),
                           foil["layer"] + " " + foil["winding"] + " copper")
        _pp_edb_contacts(edb, db, layout, spec, signals, nets)
        _pp_edb_check(db.Save(), "finished pad-port database")
    finally:
        db.Close()
    if not os.path.isfile(os.path.join(path, "edb.def")):
        raise RuntimeError("Missing edb.def after saving " + path)
    return path, spec["windings"]
