"""Generate standalone IronPython geometry helpers from saved Studio designs.

Developer utility. Run with the Studio checkout on the Python 3 path. The
generated modules only create materials, modeler objects and the outer region.
No winding definitions or legacy jumper polarities survive the export.
"""
import ast
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmark_winding_field import load_design
from planar_magnetics_eddy_boundary import boundary_script, comparison_region, _lead_routes
import planar_magnetics_toolkit as pm


_WALL_FUNCTION = '''
def walls(ed):
    """Identify the two distinct, planar terminal faces of each winding."""
    result = {}
    for tag, x, y in WALL_PINS:
        owner = tag.rsplit("_", 1)[0]
        face = int(ed.GetFaceByPosition(["NAME:FaceParameters", "BodyName:=", owner,
                   "XPosition:=", x, "YPosition:=", y, "ZPosition:=", WALL_Z]) or 0)
        if (face <= 0 or face in result.values() or
                face not in set(int(n) for n in (ed.GetFaceIDs(owner) or []))):
            raise ValueError("Invalid or duplicate terminal face for " + tag)
        result[tag] = face
    return result
'''


def _geometry_only(source):
    """Keep Studio's literal AEDT geometry calls and explicitly bound their scope."""
    start = source.index('oDefinitionManager = oProject.GetDefinitionManager()')
    end = source.index('oModule = oDesign.GetModule("BoundarySetup")', start)
    block = source[start:end]
    allowed = {"oDefinitionManager": {"AddMaterial", "EditMaterial"},
               "oEditor": {"CreatePolyline", "CreateCylinder", "CreateBox",
                           "SweepAlongVector", "Subtract", "Unite", "ChangeProperty",
                           "CreateRegion"}}
    operations = []
    lines = block.splitlines()
    for node in ast.parse(block).body:
        if isinstance(node, ast.Assign) and lines[node.lineno-1].strip() == (
                "oDefinitionManager = oProject.GetDefinitionManager()"):
            continue
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            raise ValueError("Unexpected geometry statement")
        call = node.value
        f = call.func
        if (not isinstance(f, ast.Attribute) or not isinstance(f.value, ast.Name)
                or f.attr not in allowed.get(f.value.id, ()) or call.keywords):
            raise ValueError("Unexpected method in Studio geometry")
        for item in call.args:
            ast.literal_eval(item)
        operations.append("\n".join(lines[node.lineno-1:node.end_lineno]))
    if not operations[-1].startswith("oEditor.CreateRegion("):
        raise ValueError("Missing final vacuum region")
    # Keep generated methods small for the AEDT IronPython compiler.
    body = ["def boundary_model(project, ed):",
            "    materials = project.GetDefinitionManager()"]
    for i in range(0, len(operations), 12):
        body.append("    _part_%d(ed, materials)" % (i//12))
    for i in range(0, len(operations), 12):
        body.extend(["", "def _part_%d(oEditor, oDefinitionManager):" % (i//12)])
        for operation in operations[i:i+12]:
            body.extend("    "+line for line in operation.splitlines())
    return "\n".join(body) + "\n"


def _mm(v):
    """Use the same terminal rounding as the native boundary script."""
    return float("%.6f" % v)


def export(settings_path, output_py, frequency_hz=500000.):
    """Write one straight-pin geometry helper and return its fixture metadata."""
    path = Path(settings_path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc["stack"].get("pcb_placement", {}).get("mode", "centered") != "centered":
        raise ValueError("The validation model uses a centered stack.")
    d = load_design(path)
    names = [w.name for w in d.plan.windings]
    if not all(re.fullmatch("[PS][1-9][0-9]*", n) for n in names):
        raise ValueError("Use Studio P1, P2, S1, S2 naming for winding solids.")
    if not d.geometry.via_drill_mm:
        raise ValueError("The validation model requires plated through holes.")
    grade = doc["coil"]["material"]
    options = dict(core=d.core, gap_mm=d.gap_mm, mat=d.material, material_grade=grade,
                   t_adh_um=d.adhesive_um, drive="current", temp_C=100.,
                   f_hz=frequency_hz, sweep_start_hz=frequency_hz,
                   sweep_stop_hz=frequency_hz, freq_dep_material=False)
    design = (d.geometry, d.plan, d.stack)
    routes, radius, side, lift, _ = _lead_routes(*design, d.core, options)
    if side != 1 or lift or any(y != exit_y for _, _, x, y, exit_y in routes):
        raise ValueError("The validation model requires straight pins to the upper wall.")
    pins = {name+"_"+kind.upper(): [_mm(x), _mm(y)] for name, kind, x, y, _ in routes}
    if set(pins) != {n+s for n in names for s in ("_IN", "_OUT")}:
        raise ValueError("Missing terminal contact in generated fixture")
    region = [_mm(x) for x in comparison_region(*design, **options)]
    board = _mm(d.stack.total_thickness_mm())
    solids = names + ["PCB", "CORE_BOT", "CORE_TOP", "Region"]
    # IN to OUT travels clockwise on CW turns. Use the same +phi convention
    # for every winding, independent of its location about the via ring.
    positive = "OUT" if d.plan.chirality == "CW" else "IN"
    sigma = float("%.9g" % (1000./pm._rho_cu(100.)))
    mu = d.material["mu_i" if d.material.get("A_L_model") == "mu_i_chain" else "mu_e"]
    with TemporaryDirectory() as tmp:
        script = Path(tmp)/"template.py"
        pm.export_maxwell_eddy_script(script, *design, **options)
        source = boundary_script(script.read_text(encoding="utf-8"), *design, **options)
    body = _geometry_only(source)
    wall_pins = [(tag, "%.6fmm" % x, "%.6fmm" % y) for tag, (x, y) in pins.items()]
    if (body.count("oEditor.CreateRegion(") != 1 or "PM_COPPER" not in body or
            any(('WALL_'+tag+'"') not in body for tag in pins)):
        raise ValueError("Incomplete wall fixture")
    constants = dict(SOLIDS=tuple(solids), WALL_PINS=wall_pins, REGION_MM=tuple(region),
                     WALL_Z_MM=region[5], WALL_Z="%.6fmm" % region[5], BOARD_Z_MM=board,
                     PIN_RADIUS_MM=_mm(radius), POSITIVE_END=positive,
                     SIGMA_CU=sigma, FERRITE_MU=int(mu))
    header = ["# -*- coding: utf-8 -*-",
              '"""Generated by Planar Magnetics Studio %s. Import via the campaign launcher."""'
              % pm.__version__, ""]
    header.extend("%s = %r" % (key, val) for key, val in constants.items())
    code = "\n".join(header) + "\n" + _WALL_FUNCTION + "\n" + body
    compile(code, str(output_py), "exec")
    output = Path(output_py)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(code, encoding="utf-8")
    return dict(pins_mm=pins, board_mm=board, wall_mm=region[5], pin_radius_mm=_mm(radius),
                region_mm=region, positive_end=positive, solids=solids)
