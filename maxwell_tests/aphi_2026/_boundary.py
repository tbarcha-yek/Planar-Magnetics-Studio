# -*- coding: utf-8 -*-
"""Case B: four single-potential wall faces on the native R2 solids."""
import math
import os
import runpy

GEOM = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_r2_geometry.py"))

# R2's "Point out of terminal" is False at P1 OUT and S1 IN. Use those
# positive-X pins as the two signal inputs. Keep both returns at 0 V.
# A zero *current* source lets the passive winding develop an induced voltage.
SOURCES = (("P1", "pri", "P1_OUT", "P1_IN", 0),
           ("S1", "sec", "S1_IN", "S1_OUT", 1))


def _wall_faces(editor):
    ids = {}
    for pin, x, y in GEOM["WALL_PINS"]:
        body = pin[:2]
        fid = int(editor.GetFaceByPosition(
            ["NAME:FaceParameters", "BodyName:=", body, "XPosition:=", x, "YPosition:=", y,
             "ZPosition:=", GEOM["WALL_Z"]]) or 0)
        if fid <= 0 or fid in ids.values() or fid not in set(map(int, editor.GetFaceIDs(body) or [])):
            raise ValueError("Missing, duplicate or incorrect lead face for " + pin)
        ids[pin] = fid
    return ids


def _read(design, name, prop, numeric=True):
    try:
        node = design.GetChildObject("Excitations").GetChildObject(name)
        if prop in list(node.GetPropNames() or []):
            if numeric:
                value = float(node.GetPropSIValue(prop))
                # AEDT can report NaN when a property has no SI readback.
                return None if math.isnan(value) else value
            return node.GetPropValue(prop)
    except Exception:
        return None


def check_ports(design, log):
    """Validate live sources, including when reopening a saved solution."""
    names = list(design.GetModule("BoundarySetup").GetExcitations() or [])
    kinds = dict(zip(names[::2], names[1::2]))
    if len(names) != 8 or len(kinds) != 4:
        raise ValueError("Expected four wall excitations. Found %s." % names)
    ports = {}
    for winding, name, signal, ret, amps in SOURCES:
        for label, kind, value in ((name, "Current", amps), (name+"_ref", "Voltage", 0)):
            if kind.lower() not in str(kinds.get(label, "")).lower():
                raise ValueError("Expected %s on %s. Found %s." % (kind, label, names))
            for prop, want in ((kind, value), ("Phase", 0)):
                read = _read(design, label, prop)
                if read is None:
                    log("CHECK %s %s readback unavailable. Verify %d SI." % (label, prop, want))
                elif math.isnan(read) or math.isinf(read) or abs(read-want) > 1.e-9:
                    raise ValueError("Unexpected %s %s readback %s." % (label, prop, read))
            model = _read(design, label, "Excitation Model", False)
            if model is None:
                log("CHECK %s uses Single Potential. Model readback unavailable." % label)
            elif str(model).strip().lower() not in ("single potential", "0"):
                raise ValueError("%s must use Single Potential, read %s." % (label, model))
        ports[winding] = name
    return ports


def _refine(oDesign, oEditor, boundary_face_ids, log):
    # PM_FWX_01 local P1 mesh experiment, AEDT 2026 R1.
    # Each turn is part of one united solid. Identify its two broad surfaces
    # after all Boolean operations. The final two probes lie between the four
    # holes of each tab. All five probes must identify the same copper face.
    p1_faces = set(int(value) for value in (oEditor.GetFaceIDs("P1") or ()))
    mesh_faces = []
    for layer, side, heights in (("L02", -1, (1.773, 1.843)), ("L10", 1, (.197, .267))):
        points = [(0., 7.), (-7., 0.), (7., 0.),
                  (side*6.144233, -9.186350), (side*3.828050, -10.367577)]
        for z in heights:
            found = set()
            for x, y in points:
                params = ["NAME:FaceParameters", "BodyName:=", "P1",
                          "XPosition:=", "%.6fmm" % x, "YPosition:=", "%.6fmm" % y,
                          "ZPosition:=", "%.6fmm" % z]
                found.add(int(oEditor.GetFaceByPosition(params) or 0))
            if len(found) != 1:
                raise RuntimeError("Ambiguous P1 face on %s at z=%.3f mm." % (layer, z))
            face = found.pop()
            if face <= 0 or face not in p1_faces or face in boundary_face_ids or face in mesh_faces:
                raise RuntimeError("Invalid P1 face on %s at z=%.3f mm." % (layer, z))
            mesh_faces.append(face)

    operation = "P1_L02_L10_R2"
    length = "0.16mm"
    oMesh = oDesign.GetModule("MeshSetup")
    oMesh.AssignLengthOp(["NAME:" + operation, "RefineInside:=", False,
                          "Faces:=", mesh_faces, "RestrictElem:=", False,
                          "RestrictLength:=", True, "MaxLength:=", length,
                          "ApplyToInitialMesh:=", True])
    assigned = set(int(value) for value in (oMesh.GetAssignment(operation) or ()))
    if assigned != set(mesh_faces):
        raise RuntimeError("Mesh assignment differs from the four P1 foil faces.")
    log("%s at %s confirmed on four P1 faces %s." % (operation, length, mesh_faces))


def build(project, design, directory, log):
    """Build in the caller's fresh A-Phi design in Global coordinates and mm."""
    editor = design.SetActiveEditor("3D Modeler")
    GEOM["boundary_model"](project, editor)
    expected = set(["P1", "S1", "PCB", "CORE_BOT", "CORE_TOP", "Region"])
    if set(editor.GetObjectsInGroup("Solids") or []) != expected:
        raise ValueError("Check R2 solid names and Boolean operations.")
    ids = _wall_faces(editor)
    # Apply the enclosing boundary before the four local lead cap sources.
    GEOM["outer_flux"](design, editor, log, ids.values())
    boundary = design.GetModule("BoundarySetup")
    grounds = {}
    for winding, name, signal, ret, amps in SOURCES:
        grounds[winding] = name + "_ref"
        boundary.AssignVoltage(["NAME:" + grounds[winding], "Faces:=", [ids[ret]],
                                "Voltage:=", "0V", "Phase:=", "0deg",
                                "VoltageAphiExcitationModel:=", "Single Potential",
                                "VoltageAPhi_Point_out_of_terminal:=", False])
        boundary.AssignCurrent(["NAME:" + name, "Faces:=", [ids[signal]],
                                "Phase:=", "0deg", "Current:=", "%dA" % amps,
                                "CurrentExcitationModel:=", "Single Potential",
                                "Point out of terminal:=", False])
        log("%s %d A peak inward on %s (+X, face %d). %s 0 V on %s (-X, face %d)." %
            (name, amps, signal, ids[signal], grounds[winding], ret, ids[ret]))
    for winding, name, signal, ret, amps in SOURCES:
        GEOM["check_faces"](boundary, name, [ids[signal]], log)
        GEOM["check_faces"](boundary, grounds[winding], [ids[ret]], log)
    log("Inspect Boundary Display in Solver View. Check the four local lead caps on the +Z wall.")
    ports = check_ports(design, log)
    _refine(design, editor, set(ids.values()), log)
    return {"ports": ports, "grounds": grounds}
