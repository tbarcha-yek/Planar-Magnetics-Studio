"""Polygonal sweeps of the Maxwell boundary fixture in board coordinates (mm).

The same Studio arcs, layer placements, through drills and terminal paths drive
both exports. Only the PCB analysis requires Shapely.
"""
from math import ceil, cos, pi, radians, sin, sqrt, tau

import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_eddy_boundary import comparison_region, _lead_routes


def _polygon(xy):
    import shapely as sh
    shape = sh.Polygon(np.round(xy, 9))
    if not shape.is_valid or shape.area <= 0:
        raise ValueError("Invalid PCB contour. Increase angular subdivisions and check clearances.")
    return shape


def _disk(x, y, r, n, *, preserve_area=False):
    """Preserve the metal area of leads and thin plated annuli at every level."""
    if not (np.isfinite(r) and r > 0):
        raise ValueError("A drilled via needs a positive bore and plating thickness.")
    step = tau/n
    radius = r*sqrt(step/sin(step)) if preserve_area else r
    return _polygon([(x+radius*cos(i*step), y+radius*sin(i*step)) for i in range(n)])


def _rim_stations(d, foils, mesh):
    """Include every layer's tangencies on both common concentric rims.

    A different chord pattern on each rotated copy would leave slivers in
    the shared planar subdivision, even between nominally identical circles.
    """
    rims = {}
    for kind, center, *data in pm._winding_primitives(d):
        if kind != 'arc' or center != (0., 0.):
            continue
        radius, a, b = data
        ends = [((t+radians(f.rot_deg)) % tau) for f in foils for t in (a, b)]
        step = tau/mesh.angular
        regular = [t for t in np.arange(mesh.angular)*step
                   if min(abs((v-t+pi) % tau-pi) for v in ends) > step*.12]
        rims[radius] = sorted(set(round(t, 12) for t in ends+regular))
    return rims


def _foil(d, f, mesh, rims):
    angle = radians(f.rot_deg)
    c, s = cos(angle), sin(angle)
    xy = []

    def rotate(p):
        x, y = p
        return x*c-y*s, x*s+y*c

    for kind, center, *data in pm._winding_primitives(d):
        if kind == 'line':
            xy.append(rotate(center))
            continue
        r, a, b = data
        if r <= 0:
            continue
        if center == (0., 0.):
            sign = 1 if b > a else -1
            # Keep the first station when its rounded angle wraps at zero.
            # The next primitive contributes the exact endpoint.
            selected = sorted((((t-a-angle)*sign+1.e-9) % tau, t) for t in rims[r])
            xy.extend((r*cos(t), r*sin(t)) for sweep, t in selected
                      if sweep < abs(b-a))
        else:
            x, y = rotate(center)
            n = _arc_count(b-a, mesh)
            xy.extend((x+r*cos(t), y+r*sin(t))
                      for t in np.linspace(a+angle, b+angle, n, endpoint=False))
    return _polygon(xy)


def _arc_count(sweep, mesh):
    return max(1, ceil(abs(sweep)*max(8, mesh.angular/3)/tau - 1.e-10))


def _ferrite(design, mesh, zshift):
    from planar_magnetics_elmer_pcb import Solid
    m, core = design.model, design.core
    frame = pm.core_leg_frame(core, mmc=False)
    hx, hy = core.a_nom/2, core.bd_nom/2
    rc = max(0., min(core.r_outer, hx, hy))
    plate = []
    for i, (x, y) in enumerate(((hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy))):
        if rc == 0:
            plate.append((x, y))
        else:
            n = _arc_count(pi/2, mesh)
            for t in np.linspace(i*pi/2, (i+1)*pi/2, n+1):
                plate.append((x-np.sign(x)*rc+rc*cos(t), y-np.sign(y)*rc+rc*sin(t)))
    plate = _polygon(plate)
    floor, ceiling = m.window_mm
    yield Solid("Bottom plate", -1, "core", m.extent_mm[0]+zshift, floor+zshift, plate)
    yield Solid("Top plate", -1, "core", ceiling+zshift, m.extent_mm[1]+zshift, plate)

    def parts(label, shape, gap):
        lo, hi = gap
        spans = ((floor, lo), (hi, ceiling)) if hi-lo > 1.e-10 else ((floor, ceiling),)
        for j, (low, high) in enumerate(spans):
            if high-low > 1.e-10:
                yield Solid(label+str(j), -1, "core", low+zshift, high+zshift, shape)

    yield from parts("Post", _disk(0, 0, m.pole_mm, mesh.angular), m.pole_gap_mm)
    for side in (-1, 1):
        xy = []
        for kind, center, *data in pm._route_primitives(frame, side):
            if kind == 'line':
                xy.append(center)
            else:
                r, t0, sweep = data
                n = (_arc_count(sweep, mesh) if center != (0., 0.) else
                     max(4, ceil(abs(sweep)*mesh.angular/tau)))
                xy.extend(pm._circle_point(center, r, t) for t in
                          np.linspace(t0, t0+sweep, n, endpoint=False))
        yield from parts(f"Leg{side:+d}", _polygon(xy), m.leg_gap_mm)


def _leads(design, mesh, options, bounds, chains, vias):
    import shapely as sh
    from planar_magnetics_elmer_pcb import Solid
    routes, r, side, lift, h = _lead_routes(
        design.d, design.plan, design.stack, design.core, options)
    z0 = design.stack.total_thickness_mm() if side > 0 else 0.
    wall = bounds[5] if side > 0 else bounds[2]
    n = max(8, 4*ceil(mesh.via_sides/4))
    for winding, kind, x, y, out_y in routes:
        label = f"{winding}_{kind.upper()}"
        port = design.model.names.index(winding)
        pin = _disk(x, out_y, r, n, preserve_area=True)
        pickup = pin if y == out_y else _disk(x, y, r, n, preserve_area=True)
        contacts = {i for i, via in enumerate(vias) if pickup.intersection(via.shape).area > 0.}
        if contacts != chains[winding][0 if kind == "in" else -1]:
            raise ValueError(f"{label} must contact every barrel at its own terminal site only.")
        start = z0
        if y != out_y:
            start = z0 + side*lift
            stop = start + side*h
            yield Solid(label+"_pickup", port, "lead", *sorted((z0, start)), pickup)
            strap = sh.box(x-r, min(y, out_y), x+r, max(y, out_y))
            strap = strap.union(pickup).difference(pin)
            yield Solid(label+"_strap", port, "lead", *sorted((start, stop)), strap)
        yield Solid(label, port, "lead_"+kind, *sorted((start, wall)), pin)


def layout(design, mesh):
    """Return disjoint copper volumes and nominal ferrite for the current board."""
    try:
        import shapely as sh
    except ImportError as exc:
        raise ImportError('Elmer PCB requires Shapely. Install with python -m pip install "shapely>=2.1".') from exc
    from planar_magnetics_elmer_pcb import Layout, Solid
    d, plan, stack = design.d, design.plan, design.stack
    if d.via_drill_mm is not None and not 0 < d.via_plating_um*.001 < d.via_drill_mm/2:
        raise ValueError("A drilled via needs a positive bore and plating thickness.")
    foils, sites, _ = pm.assemble_stack3d(d, plan, stack)
    foils.sort(key=lambda f: f.layer)
    m = design.model
    board = stack.total_thickness_mm()
    thickness = pm.CU_WEIGHTS_UM[stack.cu_weight]*.001
    shift = foils[0].z_mm - m.foil_z_mm[0][0]
    options = dict(t_adh_um=design.t_adh_um, pcb_bottom_clearance_mm=design.pcb_bottom_clearance_mm)
    bounds = comparison_region(d, plan, stack, core=design.core, **options)
    drills, vias, chains = [], [], {}
    for site in sites:
        # The stack assembler emits each winding's sites from IN to OUT.
        # Parallel copies of turn k must touch exactly sites k-1 and k.
        barrels = set()
        chains.setdefault(site.winding, []).append(barrels)
        for x, y, r in pm._site_barrels(d, site.angle_deg):
            n = mesh.via_sides
            if d.via_drill_mm is None:
                n = max(8, 4*ceil(n/4))
            outer = _disk(x, y, r, n, preserve_area=True)
            barrels.add(len(drills))
            drills.append(outer)
            copper = outer
            if d.via_drill_mm is not None:
                bore = _disk(x, y, r-d.via_plating_um*.001, n, preserve_area=True)
                copper = outer.difference(bore)
            vias.append(Solid(f"V{len(vias)+1:03d}", m.names.index(site.winding), "via", 0., board, copper))

    rims = _rim_stations(d, foils, mesh)
    solids = []
    for f in foils:
        copper = _foil(d, f, mesh, rims)
        # The plated shell owns the full drill-wall height, including copper layers.
        # No metal crosses the open bore or gets counted twice in the volume totals.
        chain = chains[f.winding]
        contacts = [i for i, hole in enumerate(drills) if copper.intersects(hole)]
        pads = [drills[i] for i in contacts]
        if set(contacts) != chain[f.turn-1] | chain[f.turn] or not all(copper.contains(p) for p in pads):
            raise ValueError(f"Check clearances or increase angular and via resolution near L{f.layer+1:02d}.")
        copper = copper.difference(sh.union_all(pads))
        solids.append(Solid(f"L{f.layer+1:02d}", m.names.index(f.winding), "foil",
                            f.z_mm, f.z_mm+thickness, copper))
    solids.extend(vias)
    solids.extend(_leads(design, mesh, options, bounds, chains, vias))
    solids.extend(_ferrite(design, mesh, shift))
    return Layout(tuple(bounds), tuple(solids))
