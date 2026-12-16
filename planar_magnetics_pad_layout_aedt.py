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


def _pp_stackup(spec):
    """Yield actual EDB strata, with optional contact metal above the PCB."""
    embedded = "core_slabs" in spec
    if "contact_layer" in spec:
        layer = spec["contact_layer"]
        yield layer, layer["name"], True, "PM_Pad_Cu"
    for item in spec["layers"]:
        signal = item["signal"]
        if signal or not embedded:
            yield item, item["name"], signal, "PM_Pad_Cu" if signal else "PM_Pad_Diel"
    if embedded:
        # The stack uses one laminate material throughout, including blank copper levels.
        bottom = min(item["z_mm"] for item in spec["layers"])
        top = max(item["z_mm"] + item["thickness_mm"] for item in spec["layers"])
        yield dict(z_mm=bottom, thickness_mm=top - bottom), "PM_Laminate", False, "PM_Pad_Diel"
    for slab in spec.get("core_slabs", []):
        yield slab, slab["name"], True, "PM_Pad_Ferrite"


def _pp_edb_layers(edb, layout, spec):
    cell, val = edb.Cell, edb.Utility.Value
    layers = cell.LayerCollection()
    _pp_edb_check(layers.SetMode(cell.LayerCollectionMode.Overlapping), "explicit stack elevations")
    embedded = "core_slabs" in spec
    for item, name, signal, material in _pp_stackup(spec):
        kind = cell.LayerType.SignalLayer if signal else cell.LayerType.DielectricLayer
        layer = cell.StackupLayer(name, kind, val(item["thickness_mm"] * .001),
                                  val(item["z_mm"] * .001), material)
        if signal:
            fill = "PM_Pad_Vacuum" if embedded or item is spec.get("contact_layer") else "PM_Pad_Diel"
            _pp_edb_check(layer.SetFillMaterial(fill), "fill for " + name)
        _pp_edb_check(layers.AddStackupLayerAtElevation(layer), "stack layer " + name)
        _pp_layer_handle(layer)
    outline_layer = cell.Layer("PM_Outline", cell.LayerType.OutlineLayer)
    _pp_edb_check(layers.AddLayerBottom(outline_layer), "outline layer")
    _pp_layer_handle(outline_layer)
    _pp_edb_check(layout.SetLayerCollection(layers), "ordered PCB stackup")
    actual = layout.GetLayerCollection()
    signals = []
    for item, name, signal, material in _pp_stackup(spec):
        layer = _pp_layer_handle(_pp_edb_object(cell.Layer.FindByName(actual, name), name))
        if material == "PM_Pad_Cu":
            signals.append(layer)
        if abs(float(layer.GetLowerElevation()) - .001 * item["z_mm"]) > 1.e-9:
            raise RuntimeError("Imported elevation differs for " + name)
        if embedded or "contact_layer" in spec:
            top = .001 * (item["z_mm"] + item["thickness_mm"])
            if not abs(float(layer.GetUpperElevation()) - top) <= 1.e-9 or layer.GetMaterial() != material:
                raise RuntimeError("Imported thickness or material differs for " + name)
    return signals


def _pp_edb_materials(edb, db, spec):
    import clr
    definition = edb.Definition
    properties = definition.MaterialPropertyId
    materials = [("PM_Pad_Cu", spec["sigma_S_m"], 1., 1.),
                 ("PM_Pad_Diel", 0., spec["er"], 1.)]
    if "core_slabs" in spec:
        mu_r = spec["core_mu_r"]
        if not spec["core_slabs"] or not (mu_r > 0. and mu_r < float("inf")):
            raise ValueError("Embedded ferrite requires core geometry and a positive finite permeability.")
        materials.append(("PM_Pad_Ferrite", 0., 1., mu_r))
    if "core_slabs" in spec or "contact_layer" in spec:
        materials.append(("PM_Pad_Vacuum", 0., 1., 1.))
    for name, sigma, er, mu in materials:
        material = _pp_edb_object(definition.MaterialDef.Create(db, name), name)
        for prop, magnitude in ((properties.Conductivity, sigma), (properties.Permittivity, er),
                                (properties.Permeability, mu), (properties.DielectricLossTangent, 0.),
                                (properties.MagneticLossTangent, 0.)):
            _pp_edb_check(material.SetProperty(prop, edb.Utility.Value(magnitude)), name + " material data")
            if name == "PM_Pad_Ferrite":
                # IronPython needs the out-double argument to distinguish EDB's overloads.
                stored = clr.StrongBox[float]()
                if not material.GetProperty(prop, stored):
                    raise RuntimeError("EDB could not read ferrite property " + str(prop))
                measured = stored.Value
                if math.isnan(measured) or abs(measured - magnitude) > 1.e-10 * max(1., abs(magnitude)):
                    raise RuntimeError("EDB ferrite %s: expected %.12g, read %.12g" %
                                       (prop, magnitude, measured))


def _pp_edb_padstack(edb, db, name, layers, diameter_mm, hole_mm=None, plating=None, limit_to_pads=False):
    from System import Array
    definition, val = edb.Definition, edb.Utility.Value
    zero = val(0.)
    data = definition.PadstackDefData.Create()
    _pp_edb_check(data.SetMaterial("PM_Pad_Cu"), name + " material")
    circle = definition.PadGeometryType.Circle
    if hole_mm is not None:
        hole = Array[val]([val(hole_mm * .001)])
        _pp_edb_check(data.SetHoleParameters(circle, hole, zero, zero, zero), name + " drill")
        ranges = definition.PadstackHoleRange
        hole_range = ranges.UpperPadToLowerPad if limit_to_pads else ranges.Through
        _pp_edb_check(data.SetHoleRange(hole_range), name + " hole range")
        _pp_edb_check(data.SetHolePlatingPercentage(val(plating)), name + " plating")
    size = Array[val]([val(diameter_mm * .001)])
    for layer in layers:
        _pp_edb_check(data.SetPadParameters(layer.GetName(), definition.PadType.RegularPad,
                                            circle, size, zero, zero, zero), name + " land")
    pad = _pp_edb_object(definition.PadstackDef.Create(db, name), name)
    _pp_edb_check(pad.SetData(data), name + " padstack definition")
    return pad


def _pp_check_range(instance, top, bottom, name):
    ok, first, last = instance.GetLayerRange()
    if not ok or set([first.GetName(), last.GetName()]) != set([top.GetName(), bottom.GetName()]):
        raise RuntimeError("Unexpected padstack layer range for " + name)


def _pp_edb_contacts(edb, db, layout, spec, signals, nets):
    """Keep drills within the PCB. Put each port pin on one copper layer."""
    from System.Collections.Generic import List
    val, cell = edb.Utility.Value, edb.Cell
    cap = spec.get("contact_layer")
    placement = signals[0]
    if cap is not None:
        if placement.GetName() != cap["name"] or len(signals) < 2:
            raise ValueError("Missing top contact metal or PCB copper layers.")
        # The hole-free regular pad itself forms a finite-thickness cap.
        # It must never become a land or drill layer of the PCB padstack.
        signals = signals[1:]
    top, bottom = signals[0], signals[-1]
    bounded = cap is not None or "core_slabs" in spec
    barrel_def = _pp_edb_padstack(edb, db, "PM_Through", signals, spec["land_diameter_mm"],
                                  spec["drill_mm"], spec["plating_percent"], bounded)
    contact_def = _pp_edb_padstack(edb, db, "PM_TopContact", [placement], spec["contact_diameter_mm"])
    ports = dict(spec["windings"])
    # An optional map selects one-based contact numbers on both electrodes.
    # Keep every net, foil and through pad, even on windings without a port.
    selected = spec.get("port_pins")
    if selected is not None and (not selected or not set(selected).issubset(ports)):
        raise ValueError("Expected port pins on known windings.")
    if cap is not None and (not selected or set(selected) != set(cap["centers_mm"]) or
                            any(tuple(numbers) != (1,) for numbers in selected.values())):
        raise ValueError("Each capped electrode requires exactly one centered pin.")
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
            barrel = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, barrel_def, point, val(0.),
                                                       top, bottom, None, None), name)
            if bounded:
                _pp_check_range(barrel, top, bottom, name)
            if kind == "link":
                continue
            if selected is not None and index + 1 not in selected.get(winding, ()):
                continue
            if cap is None:
                x_contact, y_contact = x + spec["contact_offset_mm"], y
            else:
                # 01 labels the one cluster contact, independent of via 01.
                x_contact, y_contact = cap["centers_mm"][winding][kind]
            pt = edb.Geometry.PointData(val(.001 * x_contact), val(.001 * y_contact))
            name = "%s_%s_%02d" % (ports[winding], kind.upper(), index + 1)
            pin = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, contact_def, pt,
                                                     val(0.), placement, placement, None, None), name)
            if cap is not None:
                _pp_check_range(pin, placement, placement, name)
            _pp_edb_check(pin.SetIsLayoutPin(True), "surface pin " + name)
            _pp_edb_object(edb.Definition.ComponentDefPin.Create(cmp_def, name), "definition pin " + name)
            all_pins.append(pin)
            pins.setdefault((winding, kind), []).append(pin)
    component = _pp_edb_object(cell.Hierarchy.Component.Create(layout, "PM_Lands", cmp_def.GetName()),
                               "terminal lands")
    for pin in all_pins:
        _pp_edb_check(component.AddMember(pin), "terminal land " + pin.GetName())
    _pp_edb_check(component.SetComponentType(edb.Definition.ComponentType.Other), "terminal component type")
    _pp_edb_check(component.SetPlacementLayer(placement), "top-side port placement")

    bindings = [pair for pair in spec["windings"] if selected is None or pair[0] in selected]
    for winding, port_name in bindings:
        terms = []
        for kind, is_reference in (("in", False), ("out", True)):
            contacts = pins.get((winding, kind), [])
            if not contacts or (selected is not None and len(contacts) != len(selected[winding])):
                raise ValueError("Missing or duplicate contacts on " + port_name + "_" + kind)
            members = List[pad_instance]()
            for pin in contacts:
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
    return bindings


def _pp_drill_discs(edb, sites, diameter_mm):
    discs = []
    r = .5 * diameter_mm
    for site in sites:
        for x, y in site["barrels"]:
            east, west = (x + r, y), (x - r, y)
            discs.append(_pp_edb_contour(edb, [("arc", east, (x, y + r), west),
                                                ("arc", west, (x, y - r), east)]))
    return discs


def _pp_edb_embedded_solids(edb, layout, spec, support_net):
    """Create finite magnetic and laminate volumes, each in its physical Z interval."""
    from System.Collections.Generic import List
    polygon = edb.Geometry.PolygonData
    def polygons(items):
        result = List[polygon]()
        for item in items:
            result.Add(item)
        return result

    insulators = []
    def draw(layer, data):
        shape = _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, layer, support_net, data),
                               "insulating solid on " + layer)
        insulators.append(shape)
        return shape

    # A positive signal layer with insulating material represents a finite
    # dielectric brick in HFSS 3D Layout. Only its drawn polygons are magnetic.
    # Preserve each plate/leg/post, including any volume outside the PCB profile.
    ferrite = []
    for slab in spec["core_slabs"]:
        if not slab["contours"] or slab["thickness_mm"] <= 0.:
            raise ValueError("Empty ferrite slab " + slab["name"])
        cross_section = polygons([_pp_edb_contour(edb, contour) for contour in slab["contours"]])
        ferrite.append((slab, cross_section))
        for boundary in cross_section:
            primitive = draw(slab["name"], boundary)
            expected = abs(boundary.Area())
            measured = abs(primitive.GetPolygonData().Area())
            if expected <= 0. or abs(measured - expected) > 1.e-9 * expected:
                raise RuntimeError("EDB ferrite footprint differs for " + slab["name"])

    # Embed the PCB signal layers in one finite dielectric. In the layout
    # mesher copper takes precedence by conductivity. The inner foil edge is
    # therefore defined only by the foil, without a second cut on the resin.
    outer = polygons([_pp_edb_contour(edb, spec["outline"])])
    routs = [_pp_edb_contour(edb, ct) for ct in spec["cutouts"]]
    bore_mm = spec["drill_mm"] * (1. - spec["plating_percent"] / 100.)
    bores = _pp_drill_discs(edb, spec["sites"], bore_mm) if bore_mm > 0. else []
    apertures = polygon.Unite(polygons(routs + bores))
    board = list(polygon.Subtract(outer, apertures))
    if not board or any(piece.IsNull() or abs(piece.Area()) <= 0. for piece in board):
        raise RuntimeError("EDB could not construct the routed laminate.")
    for piece in board:
        draw("PM_Laminate", piece)

    # Compare ferrite with all occupied material, including copper that could
    # project into a routed aperture. Z intervals distinguish pads/foils from
    # via walls and permit yokes over the PCB. A finished via bore is empty.
    barrels = _pp_drill_discs(edb, spec["sites"], spec["drill_mm"])
    lands = barrels if spec["land_diameter_mm"] == spec["drill_mm"] else _pp_drill_discs(
        edb, spec["sites"], spec["land_diameter_mm"])
    foils = {}
    for foil in spec["foils"]:
        foils.setdefault(foil["layer"], []).append(_pp_edb_contour(edb, foil["contour"]))
    bore_polygons = polygons(bores)
    for item in spec["layers"]:
        name = item["name"]
        copper = lands + foils.get(name, []) if item["signal"] else barrels
        footprint = polygon.Unite(polygons(board + copper))
        for slab, core_section in ferrite:
            z1 = max(item["z_mm"], slab["z_mm"])
            z2 = min(item["z_mm"] + item["thickness_mm"], slab["z_mm"] + slab["thickness_mm"])
            if z2 - z1 <= 1.e-9:
                continue
            overlap = polygon.Intersect(core_section, footprint)
            if bores and len(list(overlap)):
                overlap = polygon.Subtract(overlap, bore_polygons)
            area_mm2 = 1.e6 * sum(abs(part.Area()) for part in overlap)
            if area_mm2 > 1.e-8:
                raise RuntimeError("Physical ferrite intersection: %s overlaps PCB layer %s "
                                   "by %.6g mm2 at z=%.6g..%.6g mm" %
                                   (slab["name"], name, area_mm2, z1, z2))

    return insulators


def _pp_insulator_net_assignment(edb, layout, isolated, shapes):
    """Detach only these insulating shapes if this EDB build supports a verified no-net binding."""
    # The new layout contains only nonempty, explicitly named nets.
    candidates = [None]
    try:
        missing = edb.Cell.Net.FindByName(layout, "")
        if missing is not None and missing.IsNull():
            candidates.insert(0, missing)
    except Exception:
        pass

    for candidate in candidates:
        try:
            for shape in shapes:
                _pp_edb_check(shape.SetNet(candidate), "netless insulating polygon")
                net = shape.GetNet()
                if net is not None and not net.IsNull():
                    raise RuntimeError("EDB retained a net on an insulating polygon.")
            return "Insulating polygons have no electrical net (verified on %d shapes)." % len(shapes)
        except Exception:
            # Restore the whole attempted group before another binding or the named fallback.
            # Any failure to restore/read back the known isolated net must stop the export.
            for shape in shapes:
                try:
                    net = shape.GetNet()
                except Exception:
                    net = None  # Binding state is unknown. Explicitly restore and read it back.
                if net is not None and not net.IsNull() and net.GetName() == isolated.GetName():
                    continue
                _pp_edb_check(shape.SetNet(isolated), "restoring the insulating net")
                net = shape.GetNet()
                if net is None or net.IsNull() or net.GetName() != isolated.GetName():
                    raise RuntimeError("Could not restore the isolated net on an insulating polygon.")
    return "EDB retained the isolated net %s for the insulating geometry." % isolated.GetName()


def build_pad_layout(desktop, directory, spec):
    """Return an on-disk single-cell EDB and only its assigned circuit ports."""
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
        if "core_slabs" in spec:
            # Build all physical solids before computing a bounding extent.
            # The magnetic yokes may cover the routed apertures or extend
            # past the board edge. A PCB-only aperture is not their boundary.
            insulators = _pp_edb_embedded_solids(edb, layout, spec, outline_net)
            binding = _pp_insulator_net_assignment(edb, layout, outline_net, [outline] + insulators)
            with open(os.path.join(directory, "geometry_notes.txt"), "w") as notes:
                notes.write(binding + "\n")
            extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.BoundingBox
            extent.HonorUserDielectric = True
        else:
            extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.Polygon
            extent.DielectricBasePolygon = outline
        extent.DielectricExtentSize = Tuple[Double, Boolean](0., False)
        _pp_edb_check(cell.SetHFSSExtentInfo(extent), "PCB dielectric extent")
        for foil in spec["foils"]:
            _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, foil["layer"], nets[foil["winding"]],
                                                            _pp_edb_contour(edb, foil["contour"])),
                           foil["layer"] + " " + foil["winding"] + " copper")
        bindings = _pp_edb_contacts(edb, db, layout, spec, signals, nets)
        _pp_edb_check(db.Save(), "finished pad-port database")
    finally:
        db.Close()
    if not os.path.isfile(os.path.join(path, "edb.def")):
        raise RuntimeError("Missing edb.def after saving " + path)
    return path, bindings
