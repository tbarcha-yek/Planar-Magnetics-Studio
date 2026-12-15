"""Regenerate the two standalone AEDT launchers using ordinary Python 3.

The secondary-only export is the source for all model and setup commands.
Run this builder beside the bundled export after regenerating that file.
"""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


TIERS = {"R1": ("refined", "0.25mm"), "R2": ("finer", "0.16mm")}
STEM = "pm_fwx_01_boundary_secondary_"
ARCHIVE = "PM_FWX_01_P1_AEDT.zip"
FILES = ("P1_MESH_CHECK.txt", "pm_fwx_01_p1_refinement.py",
         STEM + "refined.py", STEM + "finer.py")

MESH = '''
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
            raise RuntimeError("Ambiguous P1 face on %s at z=%.3f mm. No project saved." % (layer, z))
        face = found.pop()
        if face <= 0 or face not in p1_faces or face in boundary_face_ids or face in mesh_faces:
            raise RuntimeError("Invalid P1 face on %s at z=%.3f mm. No project saved." % (layer, z))
        mesh_faces.append(face)

# Only the maximum edge length changes between R1 and R2. Leave adaptive
# passes, energy target and every source identical to the original solve.
operation = "P1_L02_L10_{tier}"
length = "{length}"
oMesh = oDesign.GetModule("MeshSetup")
oMesh.AssignLengthOp(["NAME:" + operation, "RefineInside:=", False,
                      "Faces:=", mesh_faces, "RestrictElem:=", False,
                      "RestrictLength:=", True, "MaxLength:=", length,
                      "ApplyToInitialMesh:=", True])
assigned = set(int(value) for value in (oMesh.GetAssignment(operation) or ()))
if assigned != set(mesh_faces):
    raise RuntimeError("Mesh assignment differs from the four P1 foil faces. No project saved.")

'''


def refined_source(source, tier="R1"):
    """Retain all secondary-only model commands. Add seeding before SaveAs."""
    suffix, length = TIERS[tier]
    head, marker, save = source.partition("# Save this single-drive project")
    prefix = "PM_FWX_01_secondary_only_"
    if not marker or save.count(prefix) != 1 or "boundary_face_ids = set()" not in head:
        raise ValueError("Expected the bundled PM_FWX_01 secondary-only boundary export.")
    info = ("# Standalone " + tier + " mesh experiment. Seed both L02 and L10 faces at "
            + length + ".\n# Use Tools > Run Script with " + STEM + suffix
            + ".py. Verify the mesh operation before Analyze.\n")
    head = head.replace("import ScriptEnv\n", info + "import ScriptEnv\n", 1)
    save = save.replace(prefix, prefix + tier + "_")
    save = save.replace("secondary only, 1 A peak. Analyze Setup1",
                        "secondary only, 1 A peak. Check P1_L02_L10_" + tier
                        + " (" + length + ", 4 faces). Analyze Setup1")
    save = save.replace("pm_fwx_01_boundary_winding_loss.py", "pm_fwx_01_p1_refinement.py")
    return head + MESH.format(tier=tier, length=length) + marker + save


if __name__ == "__main__":
    folder = Path(__file__).parent
    original = (folder / (STEM + "only.py")).read_text(encoding="utf-8")
    for tier, (suffix, _) in TIERS.items():
        output = folder / (STEM + suffix + ".py")
        output.write_bytes(refined_source(original, tier).encode("utf-8"))
    with ZipFile(folder / ARCHIVE, "w") as package:
        for name in FILES:
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, (folder / name).read_bytes(), compress_type=ZIP_DEFLATED)
