"""Postprocess PM_FWX_01 Studio plated single-drive heat in Maxwell's P1 slices.

Run python benchmark_open_primary.py [standard|fine] outside AEDT.
No files are changed. Uses the Studio solver as provided, capturing the maps
at assembly and branch condensation solely to partition the resulting power.
The AEDT diagnostic embeds the original v7.24.0 top-fed predictions.
Current Studio versions report the PCB portion of the coupled boundary solve.
"""
import json
import sys
from unittest.mock import patch

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design, pm
import planar_magnetics_coupled as cf
import planar_magnetics_plating as wall


def _disk(a, b, width, r):
    """Fraction of a staggered bond inside the disk x*x+y*y<=r*r in mm.

    a is the center coordinate along the bond, b the constant coordinate.
    Nonzero bonds can only cross the radial boundary at the protruding tabs.
    This excludes apparent square-cell overlap outside the curved free edge.
    The 24 outer cylinders lie well beyond r. Their partial-length correction
    is already applied by the solver and does not intersect the radial cut.
    """
    reach = np.sqrt(np.maximum(0., (r-b)*(r+b)))
    overlap = np.minimum(a+width/2, reach) - np.maximum(a-width/2, -reach)
    return np.clip(overlap/width, 0., 1.)


def _tab_form(coords, jx, jy, pitch, axis, radius, *, nodal=False):
    """Joule form outside the circular body. Contacts are already weighted.

    Use line intersections on staggered bonds. A vertical current samples
    the node itself, with all nonzero samples confined to copper. Retain
    the form only, so the fine solve can release the large basis arrays.
    """
    x, y = np.meshgrid(coords, coords)
    width = pitch*1000.
    if nodal:
        samples = ((jx, (x*x + y*y) > radius*radius),)
    else:
        samples = ((jx, 1.-_disk(x+width/2, y, width, radius)),
                   (jy, 1.-_disk(y+width/2, x, width, radius)))
    tab = np.zeros((jx.shape[-1],)*2)
    for values, weights in samples:
        active = (weights > 1.e-10) & np.any(values != 0, axis=-1)
        # All protruding tabs and their partial-length contacts face the
        # winding terminals. The opposite half is inside the circle.
        assert np.all(y[active]*np.sin(np.deg2rad(axis)) > 0)
        basis = np.asarray(values[active], float)*pitch
        tab += basis.T @ (weights[active, None]*basis)
    return tab


def _foil(forms, drive, resistance, ref, thickness=.000070):
    """Resolve the radial mask, including vertical heat exactly once."""
    planar, vertical = forms
    nz = len(vertical)
    normal = cf.primitive_matrix(len(drive)) @ drive[1:, -nz:]
    def loss(j, matrix):
        return np.vdot(j, j @ matrix).real
    tab = resistance*(loss(drive, planar) + thickness**2*loss(normal, vertical))
    total = 1000.*ref["P_W"]
    opposite = 1000.*ref["zone_loss_W"]["opposite"]
    body = total-tab
    if not 0. <= opposite <= body <= total:
        raise ArithmeticError("Invalid foil region split")
    return dict(back=opposite, front=body-opposite, body=body, tab=tab, sheet=total)


def _barrels(info, response, heights, winding="P1"):
    """Evaluate Joule heat from the top stub to the bottom stub.

    Return alternating gap and foil powers. S1 touches both external
    faces, so the first and last entries are zero for that winding.
    """
    order = info["order"]
    rho = info["rho"]
    cols, factors = info["wallmap"]
    data = np.asarray(factors @ response[cols])
    u, w, _ = wall._depth_integrals(order)
    levels = np.sort(np.r_[0.,2.040,heights.ravel()])
    plates = {}
    n = 0
    for panel in info["panels"]:
        nrows = len(w)*3 + 3 + (order*3 if panel.tap else 0)
        vals = data[n:n+nrows]
        n += nrows
        if panel.owner[0] != winding:
            continue
        # All walls lie outside the disk, on their winding's terminal side.
        assert np.hypot(*panel.center)-.25 > 9.525
        assert panel.center[1]*(1 if winding == "S1" else -1) > .25
        plate = plates.setdefault((*panel.center,panel.owner[1]), np.zeros(len(levels)-1))
        if panel.tap:
            k = np.searchsorted(levels, (panel.top+panel.bottom)/2)-1
            np.testing.assert_allclose(levels[k:k+2],[panel.bottom,panel.top],atol=1e-9)
            plate[k] += np.vdot(vals,vals).real
        else:
            # Axial profiles are linear between contacts. Azimuthal
            # current density is constant. Integrate partial spans exactly.
            axial = vals[:-3].reshape(-1,3)/np.sqrt(w[:,None])
            ring = np.vdot(vals[-3:],vals[-3:]).real
            for k,(low,high) in enumerate(zip(levels,levels[1:])):
                lo, hi = max(low,panel.bottom), min(high,panel.top)
                if hi-lo < 1e-12:
                    continue
                frac = (hi-lo)/panel.height
                pos = ((lo+hi)/2-panel.bottom)/panel.height+frac*np.array([-1.,1.])/np.sqrt(12)
                current = axial[0]+(pos[:,None]-u[0])*(axial[-1]-axial[0])/(u[-1]-u[0])
                plate[k] += frac*(.5*np.vdot(current,current).real+ring)
    assert n==len(data)
    holes = [dict(x=x, y=y, terminal=term, heat=v.sum()*rho*1e6)
             for (x,y,term),v in plates.items()]
    return sum(plates.values())[::-1]*rho*1e6,holes


def predict(mesh="standard", *, inspect_solution=None):
    """Capture the existing boundary solution in a standalone process.

    An optional inspection callback receives the top-fed report (including
    maxwell_boundary), captured basis data, RMS foil transport and full
    response in network coordinates. Treat them as read-only.
    """
    info = {"xy": [], "vertical": []}
    bond_grams = cf._bond_grams
    assemble = wall.assemble
    wall_map = wall._wall_map

    def read_grams(coords, jx, jy, pitch, axis, radius, *, nodal=False):
        if axis == 270.:
            form = _tab_form(coords, jx, jy, pitch, axis, radius, nodal=nodal)
            info["vertical" if nodal else "xy"].append(form)
        return bond_grams(coords, jx, jy, pitch, axis, radius, nodal=nodal)

    def read_maps(panels, *args):
        out = wall_map(panels,*args)
        # assemble() scales the Joule factors in place. Save the unscaled form.
        info.update(panels=panels, wallmap=(out[0], out[4].copy()))
        return out

    def read_asm(d, foils, meta, slices, top, order, plating, planar, inductance, rho, **options):
        transform, r, l, heat, *extras = assemble(
            d, foils, meta, slices, top, order, plating, planar, inductance, rho, **options)
        info.update(order=order,rho=rho,foils=foils,slices=slices,transform=transform)
        def capture(ac):
            info["ac"]=ac
            return heat(ac)
        return transform, r, l, capture, *extras

    d = load_design(TRANSFORMER)
    cf._operators.cache_clear()
    with (patch.object(cf, "_bond_grams", read_grams),
          patch.object(wall, "assemble", read_asm),
          patch.object(wall, "_wall_map", read_maps)):
        standalone = d.matrix(500, "plated", terminal_feed="maxwell_top", mesh=mesh)
    board = standalone["maxwell_boundary"]
    if "unavailable" in board:
        raise ValueError(board["unavailable"])
    assert list(board["names"])==["P1","S1"]
    drive = {"P1":0., "S1":np.sqrt(.5)}
    stack = pm.stackup_field_profile(board,drive)
    total = 1e3*pm.matrix_copper_loss(board.get("board", board),drive)["windings"]["P1"]["P_W"]
    sheet = (np.asarray(board["sheet_current_real"])+1j*np.asarray(board["sheet_current_imag"]))[:,1]*drive["S1"]
    response = info["ac"] @ sheet
    modes = info["transform"] @ response
    if inspect_solution is not None:
        inspect_solution(standalone, info, sheet, response)
    rows = {}
    levels = []
    for i,f in enumerate(info["foils"]):
        if f.winding!="P1":
            continue
        levels.append([f.z_mm,f.z_mm+.07])
        ref = stack["foils"][i]
        assert ref["layer"]==f.layer+1
        forms = info["xy"][len(rows)], info["vertical"][len(rows)]
        power = _foil(forms, modes[info["slices"][i]].reshape(info["order"],-1),
                      info["rho"]*1e3/.000070,ref)
        rows["L%02d"%ref["layer"]]=power
    assert len(rows)==len(info["xy"])==len(info["vertical"])==5
    vals, holes = _barrels(info,response,np.asarray(levels))
    wall_mw = 1000*stack["link_loss_W"]["P1"]
    between = 1000*np.vdot(sheet,board["branch"]["between_levels_ohm"]["P1"] @ sheet).real
    np.testing.assert_allclose([vals.sum(),vals[2:-1:2].sum()],[wall_mw,between],atol=1e-11)
    links=1000*stack["series_link_loss_W"]["P1"]
    terminals=1000*stack["terminal_feed_loss_W"]["P1"]
    np.testing.assert_allclose([sum(h["heat"] for h in holes if h["terminal"]==flag) for flag in (False,True)],
                               [links,terminals],atol=1e-11)
    for row,bar in zip(rows.values(),vals[1::2]):
        row["barrel"]=bar
        row["ends"]=row["tab"]+bar
        row["level"]=row["sheet"]+bar
    sums = {k:sum(v[k] for v in rows.values()) for k in next(iter(rows.values()))}
    np.testing.assert_allclose(total,sums["level"]+vals[::2].sum(),atol=1e-10)
    np.testing.assert_allclose(total,sums["back"]+sums["front"]+sums["tab"]+wall_mw,atol=1e-10)
    return dict(levels=rows, sums=sums, gaps_top_to_bottom=vals[::2].tolist(),
                interlevel=between, all_barrels=wall_mw, total=total,
                link_barrels=links, terminal_barrels=terminals, holes=holes)


def by_region(m):
    s=m['sums']
    v=dict(board=m['total'], opposite=s['back'], front=s['front'], body=s['body'],
           facing_all=m['total']-s['back'], tabs=s['tab'], terminals=m['terminal_barrels'],
           links=m['link_barrels'], barrels=m['all_barrels'], inner_gaps=m['interlevel'],
           at_levels=s['barrel'])
    for key,row in m['levels'].items():
        v[key]=row['level']
        v[key+'_opp']=row['back']
        v[key+'_body']=row['body']
        v[key+'_end']=row['level']-row['back']
        v[key+'_tips']=row['ends']
        v[key+'_front']=row['front']
    gaps=('top_stub','gap02_04','gap04_06','gap06_08','gap08_10','bottom_stub')
    v.update(dict(zip(gaps,m['gaps_top_to_bottom'])))
    for site in range(6):
        for hole in range(4):
            v['via%d_%d'%(site,hole)] = m['holes'][site*4+hole]['heat']
        v['site%d'%site]=sum(v['via%d_%d'%(site,hole)] for hole in range(4))
    return v


if __name__ == "__main__":
    from maxwell_tests.eddy_comparison import pm_fwx_01_boundary_p1_heat as export
    mesh = sys.argv[1] if len(sys.argv) > 1 else "standard"
    forecast = predict(mesh)
    # Confirm the Maxwell masks are indexed in the same order as the solver.
    np.testing.assert_allclose([(h["x"], h["y"]) for h in forecast["holes"]],
                               [xy for site in export.SITES for xy in site], atol=5.1e-7, rtol=0.)
    values = by_region(forecast)
    if mesh == "standard":
        assert values.keys() == export.STUDIO.keys()
        if pm.__version__ == "7.24.0":
            for key, value in values.items():
                np.testing.assert_allclose(value, export.STUDIO[key], atol=1.e-9, err_msg=key)
    print(json.dumps(values, indent=2))
