# -*- coding: utf-8 -*-
"""Local controls for the unchanged Phase 2B X01 fixed-current closed rings."""
from __future__ import division
import os

PROFILES = ("R1", "R2", "R3")
PLAN = {"R1": (.35, ()), "R2": (.50, ("L04",)), "R3": (.50, ("L03", "L04"))}


def controls(profile):
    if profile not in PROFILES:
        raise ValueError("Select only R1, R2 or R3")
    length, labels = PLAN[profile]
    return dict(length_mm=length, depth_labels=list(labels),
                depth_mm=.030 if labels else None, surface_mm=.25 if labels else None,
                depth_layers=3 if labels else 0)


def check(spec):
    expected = controls(spec["profile"])
    if (spec["case"] != "X01" or spec["job"] != "X01_FIX" or spec["drive"] != "FIX"
            or any(spec[k] != v for k,v in expected.items())):
        raise ValueError("Unexpected light profile or mesh request")


def faces(d, spec):
    """Match both +/- X probes to the same unique face on each side of each ring."""
    check(spec)
    ed = d.SetActiveEditor("3D Modeler")
    values = []
    for label in spec["depth_labels"]:
        name = "Foil_"+label
        center = spec["centers_mm"][spec["labels"].index(label)]
        members = set(int(v) for v in ed.GetFaceIDs(name))
        for z in (center-.035,center+.035):
            hits = [int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", name,
                    "XPosition:=", x, "YPosition:=", "0mm", "ZPosition:=", "%.9fmm"%z]))
                    for x in ("7mm", "-7mm")]
            if hits[0]!=hits[1] or hits[0]<=0 or hits[0] not in members or hits[0] in values:
                raise ValueError("Cannot uniquely identify both broad faces of "+name)
            values.append(hits[0])
    return values


def verify(d, spec, expected):
    """Never assume a requested depth seed was assigned to the intended faces."""
    selected = faces(d,spec)
    if len(expected)!=len(selected) or set(expected)!=set(selected):
        raise ValueError("Depth face identities changed")
    mesh = d.GetModule("MeshSetup")
    try:
        operations = list(mesh.GetOperationNames("Skin Depth Based") or [])
    except Exception:
        operations = None  # Some versions expose assignment queries only.
    if operations and (not selected or operations!=["RingDepth"]):
        raise ValueError("Unexpected depth operation on the light model")
    if not selected:
        return
    for method in ("GetAssignment","GetMeshOpAssignment"):
        try:
            observed = [int(v) for v in getattr(mesh,method)("RingDepth") or []]
        except Exception:
            continue
        if observed:
            if len(observed)!=len(selected) or set(observed)!=set(selected):
                raise ValueError("RingDepth assignment mismatch")
            return
    raise ValueError("Cannot verify the RingDepth assignment")


def seed(d, spec, log):
    selected = faces(d, spec)
    if selected:
        mesh = d.GetModule("MeshSetup")
        if mesh.AssignSkinDepthOp(["NAME:RingDepth", "Faces:=", list(selected),
                "RestrictElem:=", False, "NumMaxElem:=", 1000000, "SkinDepth:=", "0.030mm",
                "SurfTriMaxLength:=", "0.25mm", "NumLayers:=", 3]) is False:
            raise ValueError("RingDepth was rejected")
        verify(d,spec,selected)
        log("RingDepth on %s. Verified %d distinct broad faces. Check layer coverage in Mesh Feedback."
            %(", ".join(spec["depth_labels"]),len(selected)))
    else:
        log("R1 length-only mesh. No depth operation requested.")
    return selected


def stats(d, root, name, log):
    path = os.path.join(root,name+".ms")
    try:
        d.ExportMeshStats("Setup1","",path,False)
        if os.path.getsize(path)>0:
            log("Saved "+path)
            return os.path.basename(path)
    except Exception as exc:
        log(u"Mesh statistics unavailable. %s"%exc)
    log("Inspect Mesh Statistics in Maxwell.")
    return None
