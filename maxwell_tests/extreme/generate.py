"""Regenerate frozen Studio predictions and independent AEDT geometry. Python 3 only."""
from pathlib import Path
from itertools import combinations
import json
import runpy
import binascii

import numpy as np
from generate_geometry import export
from benchmark_winding_field import load_design
import planar_magnetics_studio as ui
import planar_magnetics_toolkit as pm

HERE = Path(__file__).resolve().parent
TESTS = {
    "X01": ("Blocked windings", "Separate the primary and secondary blocks. Stress proximity loss and leakage with opposing ampere-turns."),
    "X02": ("Three blank layers", "Keep the X01 turns and order. Insert three unused slots between the blocks to increase separation."),
    "X03": ("Wide center gap", "Keep the X01 winding geometry. Introduce a 0.60 mm center-post gap and check the effect of fringing with S1 open."),
    "X04": ("Uneven parallel paths", "Place one secondary foil above the primary and three below. Test redistribution in four parallel paths."),
    "X05": ("Four windings", "Couple two primaries and two secondaries. Drive two balanced pairs in quadrature to test mutual terms and individual winding heat."),
    "X06": ("EQ core and N97", "Transfer the X01 stack to a larger EQ core with N97. Core shape, material, conductor geometry and pin length change together."),
    "X07": ("Thick copper inductor", "Combine six series turns, 105 um copper and a 0.80 mm center gap. Test fringing and self impedance at 0.1 A peak."),
    "X08": ("Single via per site", "Repeat X04 with one plated hole per site in place of four. Check barrel and terminal crowding with the same load."),
}
SCREEN = [["X01","OPP"],["X02","OPP"],["X01","P"],["X03","P"],["X04","OPP"],
          ["X08","OPP"],["X05","MIX"],["X06","P"],["X07","P"]]


def drives(names, turns):
    if len(names) == 1:
        return {"P": [.1]}
    if len(names) == 2:
        n = turns[0]/turns[1]
        return dict(P=[1.,0.], S=[0.,1.], OPP=[1.,-n], Q=[1.,1j*n], AID=[1.,n])
    assert names == ["P1","P2","S1","S2"] and turns == [2,2,1,1]
    port = np.eye(4)
    rows = dict(zip(names, port))
    for i,j in combinations(range(4), 2):
        rows["D%d%d"%(i+1,j+1)] = port[i]-(turns[i]/turns[j])*port[j]
    rows.update(MIX=[1.,1j,-2.,-2j], LOAD=[1.,1.,-2.,-2.])
    return rows


def new_solution(code, path, design):
    return design.matrix(500., solver="plated", mesh="standard",
                         terminal_feed="maxwell_top")["maxwell_boundary"]


def crc(path):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return "%08x" % (binascii.crc32(data) & 0xffffffff)


def predictions(wall, drive):
    board = wall["board"]
    i = np.asarray(drive, complex)
    rms = dict(zip(wall["names"], i/np.sqrt(2.)))
    def losses(m):
        results = pm.matrix_copper_loss(m, rms)
        return np.array([1000*results["windings"][n]["P_W"] for n in wall["names"]])
    whole, pcb = losses(wall), losses(board)
    lead = []
    for n in wall["names"]:
        h = np.array(wall["fixture_regions_ohm"][n])+1j*np.array(wall["fixture_regions_imag_ohm"][n])
        lead.append(500.*np.vdot(i,h@i).real)
    np.testing.assert_allclose(pcb+lead, whole, atol=1.e-9, rtol=1.e-8)
    total = 500*np.vdot(i,np.asarray(wall["R_ohm"])@i).real
    np.testing.assert_allclose(whole.sum(), total, rtol=1.e-8)
    assert min(lead+pcb.tolist()+whole.tolist()) >= 0.
    return dict(total_mW=float(total), whole_mW=whole.tolist(), pcb_mW=pcb.tolist(),
                leads_mW=list(map(float,lead)), ports=[[float(x.real),float(x.imag)] for x in i])


def generate(solution=new_solution):
    tests = {}
    for code, (title,purpose) in TESTS.items():
        folder = HERE/"cases"/code
        path = folder/"studio.json"
        doc = json.loads(path.read_text())
        if ui.validate_settings(doc):
            raise ValueError((code, ui.validate_settings(doc)))
        assert doc["app_version"] == pm.__version__
        design = load_design(path)
        axes = pm.region_axes(design.geometry, design.plan)[0]
        clearance = pm.via_geometry_check(design.geometry, design.plan, axes)
        assert all(clearance[k+"_ok"] for k in ("via_other", "via_same", "pcb_edge"))
        geom = folder/"geometry.py"
        meta = export(path, geom)
        constants = runpy.run_path(str(geom))
        wall = solution(code,path,design)
        names = [w.name for w in design.plan.windings]
        turns = [w.turns for w in design.plan.windings]
        assert list(wall["names"]) == names and wall["mesh"] == "standard"
        assert wall["temp_C"] == 100. and wall["f_hz"] == 500000.
        assert wall["model_parts"]["mu_r"] == constants["FERRITE_MU"]
        r,l = np.array(wall["R_ohm"])*1.e3, np.array(wall["L_field_H"])*1.e6
        for block in (r,l):
            np.testing.assert_allclose(block,block.T,rtol=1.e-8,atol=1.e-10)
            assert np.min(np.linalg.eigvalsh(block))>0
        rows = {k: predictions(wall,i) for k,i in drives(names,turns).items()}
        tests[code] = dict(title=title,purpose=purpose,geometry=meta, names=names,turns=turns,
                           R_mohm=r.tolist(),L_uH=l.tolist(), drives=rows,
                           core=doc["coil"]["core"],material=doc["coil"]["material"],
                           gap_mm=design.gap_mm, mu_r=constants["FERRITE_MU"],
                           geometry_crc=crc(geom),settings_crc=crc(path))
        print(code, title, "terminal mW", {k: round(v['total_mW'],5) for k,v in rows.items()},flush=True)
    book=dict(revision="PM_EXT_01", version=pm.__version__, cases=tests,screen=SCREEN)
    (HERE/"catalog.json").write_text(json.dumps(book,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return book


if __name__=="__main__":
    generate()
