# -*- coding: utf-8 -*-
"""Case C: single-cell EDB with top contacts. Called by the A-Phi launcher."""
from __future__ import print_function

import copy
import os
import runpy


HERE = os.path.dirname(os.path.abspath(__file__))
PORTS = (("P1", "PM_W01"), ("S1", "PM_W02"))
PEAK_A = {"P1": 0., "S1": 1.}
OPEN_PINS = {"C4": (1, 2, 3, 4), "C1": (1,), "C2": (1,)}
UNIT_BOX = (-1., -1., -1., 1., 1., 1.)


def _bindings(case):
    if case == "C":
        return PORTS
    if case in OPEN_PINS:
        return PORTS[1:]
    raise ValueError("Unknown PCB pad case " + str(case))


def _runtime():
    # The portable kit carries only the layout part of the Studio export.
    # In the repo, load the existing export under a non-main name. Its
    # four-solve launcher must never run as part of this single-drive case.
    path = os.path.join(HERE, "_layout.inc")
    if not os.path.isfile(path):
        path = os.path.join(os.path.dirname(HERE), "pm_fwx_01_pad_ports.py")
    if not os.path.isfile(path):
        raise IOError("Missing EDB helpers. Extract the full A-Phi kit before running C.")
    return runpy.run_path(path, run_name="_pm_layout_source")


def layout_spec(runtime=None, case="C"):
    """Keep the Studio PCB lands, R2 barrel OD and wall-source polarity."""
    if runtime is None:
        runtime = _runtime()
    spec = copy.deepcopy(runtime["PAD_MODEL"]["layout"])
    if ([tuple(item) for item in spec["windings"]] != list(PORTS) or
            abs(spec["sigma_S_m"] - 44130128.1) > .01 or
            abs(spec["er"] - 3.4) > 1.e-9 or len(spec["cutouts"]) != 3):
        raise ValueError("Unexpected PM_FWX_01 layout, winding order or material.")
    spec["sigma_S_m"] = 44130128.1
    # The EDB builder reads every lower elevation back after applying the
    # stack. Check all input thicknesses and interfaces independently here.
    if len(spec["layers"]) != 21 or len(spec["foils"]) != 11 or len(spec["sites"]) != 9:
        raise ValueError("Expected 11 copper levels, ten dielectrics and nine via clusters.")
    top = 2.040
    for i, layer in enumerate(spec["layers"]):
        copper = (i % 2 == 0)
        name = ("L" if copper else "D") + "%02d" % (i // 2 + 1)
        thickness = .070 if copper else .127
        top -= thickness
        if (layer["name"] != name or layer["signal"] != copper or
                not abs(layer["z_mm"] - top) < 1.e-8 or
                not abs(layer["thickness_mm"] - thickness) < 1.e-8):
            raise ValueError("Wrong layer order, thickness or elevation at " + name)
    # In Overlapping mode the dielectric must be continuous even where
    # signal layers exist. D01..D10 alone would leave nine 70 um gaps.
    # Only the EDB representation changes. Keep the routed profile, holes
    # and all eleven copper thicknesses and elevations from the physical stack.
    copper = [item for item in spec["layers"] if item["signal"]]
    z0 = copper[-1]["z_mm"]
    z1 = copper[0]["z_mm"] + copper[0]["thickness_mm"]
    spec["layers"] = copper + [dict(name="PM_Laminate", signal=False,
                                    z_mm=z0, thickness_mm=z1-z0)]

    # The bare-barrel override makes the EDB land equal to the drill.
    # Use the original PCB artwork and keep each pin clear of the drill.
    drill, land = spec["drill_mm"], spec["land_diameter_mm"]
    bore = drill * (1. - spec["plating_percent"]/100.)
    offset, radius = spec["contact_offset_mm"], spec["contact_diameter_mm"] / 2.
    if not (abs(land - .85) < 1.e-9 and abs(drill - .50) < 1.e-9 and
            abs(bore - .43) < 1.e-9 and abs(offset - .3375) < 1.e-9 and
            abs(radius - .070) < 1.e-9 and drill/2. < offset-radius < offset+radius < land/2.):
        raise ValueError("Expected 0.85 mm lands, 0.50/0.43 mm barrels and 0.14 mm top contacts "
                         "entirely on the annular lands.")

    # The layout generator uses 'in' for its positive electrode. R2's
    # positive terminals are P1 OUT and S1 IN, both on the +X side.
    expected = {("P1", "in"): (6.144233, -9.186350), ("P1", "out"): (-6.144233, -9.186350),
                ("S1", "in"): (2.581950, 10.745890), ("S1", "out"): (-2.581950, 10.745890)}
    for site in spec["sites"]:
        if len(site["barrels"]) != 4:
            raise ValueError("Each R2 via cluster must include four plated holes.")
        if site["kind"] == "link":
            continue
        if site["winding"] == "P1":
            site["kind"] = {"in": "out", "out": "in"}[site["kind"]]
        xy = expected.pop((site["winding"], site["kind"]))
        if any(abs(sum(axis)/4. - ref) > 1.e-6 for axis, ref in zip(zip(*site["barrels"]), xy)):
            raise ValueError("Port center or polarity differs from the R2 wall fixture.")
    if expected:
        raise ValueError("Missing a terminal cluster in the pad layout.")
    # Removing a winding from "windings" would also remove its EDB net.
    # Keep even the unconnected through pads.
    if case != "C":
        spec["port_pins"] = dict((key, OPEN_PINS[case]) for key, name in _bindings(case))
    if case == "C2":
        runpy.run_path(os.path.join(HERE, "_caps.py"))["add_caps"](spec)
        # A stale _layout.inc would place the large pins on L01 at via 01.
        # Check the actual bundled stack generator before creating an EDB.
        copper_names = [name for item, name, signal, material in runtime["_pp_stackup"](spec)
                        if material == "PM_Pad_Cu"]
        if copper_names != [spec["contact_layer"]["name"]] + [item["name"] for item in copper]:
            raise ValueError("C2 requires the matching _layout.inc. Extract the entire new ZIP.")
    return spec


def _check_position(editor, log, top=2.04):
    # Only call after the EDB and its proxy ports have been checked, and
    # before adding any native geometry. The envelope includes proxy geometry.
    expected = "L11 bottom z=0 mm, L01 top z=2.04 mm"
    if top > 2.04:
        expected += " and S1 cap tops z=%.3f mm" % top
    try:
        box = [float(x) for x in editor.GetModelBoundingBox()]
        if len(box) != 6 or not all(abs(x) < 1.e6 for x in box) or box[5] <= box[2]:
            raise ValueError("missing layout extent")
    except Exception as exc:
        log("CHECK layout bounds manually. Global XY centered, %s. Bounding box unavailable (%s)." %
            (expected, exc))
        return
    log("Layout-only bounding box (mm): %s" % box)
    if tuple(box) == UNIT_BOX:
        # 2026.1.4 can return this cube for a layout-only design. It gives
        # no usable foil elevations. Never move or rescale the PCB from it.
        log("CHECK Maxwell returned [-1,-1,-1,1,1,1] mm. PCB placement unverified. "
            "Use Show Layout before solving. Verify Global origin, %s. "
            "Stop if the actual conductors are missing or offset." % expected)
        return
    half = 13.701725
    if abs(box[2]) > .01 or abs(box[5] - top) > .01:
        raise ValueError("Unexpected layout z bounds %.9g to %.9g mm, expected 0 to %.9g mm. "
                         "Check Global placement and units before solving C." % (box[2], box[5], top))
    if any(abs(box[i]-target) > .01 for i, target in ((0, -half), (1, -half), (3, half), (4, half))):
        # A virtual component may expose copper instead of laminate bounds.
        log("CHECK Confirm the PCB outline spans +/-13.701725 mm on X and Y, "
            "centered at Global (0,0). See layout bounds in run_log.txt.")


def _ports(design, runtime, log, case):
    bindings = _bindings(case)
    tree = design.GetChildObject("Excitations")
    try:
        ports = runtime["_pad_proxy_names"](design, bindings)
        if case in OPEN_PINS and set(tree.GetChildNames() or []) != set(ports.values()):
            raise ValueError("Only the S1 proxy may be present with an unconnected P1.")
        return ports
    except Exception:
        log("CHECK layout import. Expected %s. Actual excitations: %s. "
            "Stop before solving." % ([name for key, name in bindings], list(tree.GetChildNames() or [])))
        raise


def check_ports(design, log, runtime=None, case="C"):
    """Read back the expected proxy ports without changing a saved design."""
    if runtime is None:
        runtime = _runtime()
    tree = design.GetChildObject("Excitations")
    ports = _ports(design, runtime, log, case)
    read = runtime["_pad_read_si"]
    for key, definition in _bindings(case):
        node = tree.GetChildObject(ports[key])
        props = list(node.GetPropNames())
        if (str(node.GetPropValue("Excitation Type")).strip().lower() != "current" or
                str(node.GetPropValue("Negative Terminal")).strip().lower() != "ideal ground"):
            raise ValueError("Expected Current and Ideal Ground on " + ports[key])
        current = read(node.GetPropValue("Current"), "A")
        if not abs(current - PEAK_A[key]) <= 1.e-10:
            raise ValueError("Unexpected peak current on " + ports[key])
        phases = [p for p in props if str(p).strip().lower() in
                  ("phase", "current phase", "phase angle")]
        for p in phases:
            if not abs(read(node.GetPropValue(p), "deg")) <= 1.e-9:
                raise ValueError("Nonzero phase on " + ports[key])
        if not phases:
            log("CHECK 0 deg manually. No phase property exposed for " + ports[key])
        log("%s %s = %s, %g A peak, Ideal Ground." % (key, definition, ports[key], current))
    return ports


def build(project, design, directory, log, desktop, case="C"):
    """Build on a fresh mm design. The caller owns the setup and validation."""
    runtime = _runtime()
    spec = layout_spec(runtime, case)
    editor = design.SetActiveEditor("3D Modeler")
    if editor.GetModelUnits() != "mm" or editor.GetActiveCoordinateSystem() != "Global":
        raise ValueError("Case C requires Global coordinates in mm.")
    log(case + ": creating 11-layer PCB. Keep PM_Windings.aedb with the project. "
        "Requires HFSS 3D Layout and Maxwell 3D.")
    path, bindings = runtime["build_pad_layout"](desktop, directory, spec)
    if tuple(tuple(p) for p in bindings) != _bindings(case):
        raise ValueError("Unexpected EDB port definitions.")
    log("EDB stack checked. 11 copper layers embedded in one continuous PM_Laminate, "
        "L11 bottom 0 mm, nominal L01 top 2.04 mm.")
    log("EDB %s. 36 barrels, 0.50/0.43 mm OD/ID, 0.85 mm lands on L01 through L11. "
        "B and R2 omit the extra lands. "
        "Lossless laminate er 3.4 for displacement OFF." % path)
    top = 2.04
    if case == "C2":
        layer = spec["contact_layer"]
        top = layer["z_mm"] + layer["thickness_mm"]
        log("P1 keeps all 24 barrels and five turns, with no caps, port or ground. "
            "S1 keeps 12 barrels. All drills limited to L01-L11. V008 stays uncapped.")
        for side in ("in", "out"):
            x, y = layer["centers_mm"]["S1"][side]
            log("C2 S1 %s %s center (%.6f, %.6f) mm, diameter %.3f mm, z %.3f to %.3f mm. "
                "One hole-free copper pad also serves as the layout pin." %
                (side.upper(), layer["name"], x, y, spec["contact_diameter_mm"], layer["z_mm"], top))
        log("CHECK After Generate Mesh use Boundary Display (Solver View) for IN_01 and OUT_01_ref. "
            "Verify two broad circular top faces on V007 and V009 at z=2.140 mm. "
            "Stop before Analyze if either is tiny, drilled, offset or disconnected.")
    elif case in OPEN_PINS:
        log("P1 keeps 24 barrels and all five turns, with no pins, port or ground. "
            "S1 keeps 12 barrels. Active S1 top contacts (0.14 mm) on each of IN and OUT: %s."
            % ", ".join("%02d" % i for i in OPEN_PINS[case]))
    else:
        log("Four 0.14 mm top contacts per electrode.")
    runtime["_pad_insert_component"](project, editor, path)
    ports = _ports(design, runtime, log, case)
    log("Imported layout ports " + " ".join("%s=%s" % (k, ports[k]) for k, name in bindings) + ".")
    _check_position(editor, log, top)
    geometry = runpy.run_path(os.path.join(HERE, "_r2_geometry.py"))
    geometry["core_and_region"](project, editor)
    geometry["outer_flux"](design, editor, log)
    if case == "C2":
        log("S1 IN (+X) to OUT (-X). Each cap joins four lands on its own electrode. No leads.")
    elif case in OPEN_PINS:
        log("S1 IN (+X) to S1 OUT (-X). P1 is unassigned. No external copper or bridge.")
    else:
        log("Proxy positives: P1 OUT and S1 IN (+X). Negative terminals at -X. "
            "No external copper, no bridge. P1 is a zero-current port.")
    runtime["_pad_set_drives"](design, ports, dict((k, ("Current", PEAK_A[k])) for k in ports))
    ports = check_ports(design, log, runtime, case)
    log("CHECK imported port directions, layer alignment and layout mesh. "
        "R2 native face IDs do not transfer to the layout.")
    return {"ports": ports, "grounds": {}}
