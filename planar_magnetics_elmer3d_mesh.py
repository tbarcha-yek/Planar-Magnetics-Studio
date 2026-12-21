"""Conforming quarter-ring mesh for a split ER/EQ return.

The native Studio profile fixes the two ends of the return arc. Splitting the
plan at the yoke edge before extrusion keeps the exposed copper and the
ferrite aligned even where that edge runs through a foil. All coordinates
are in mm until the Elmer files are written.
"""
from collections import Counter
from math import dist, hypot
from pathlib import Path

import numpy as np

from planar_magnetics_elmer_deck import _validate
from planar_magnetics_elmer_design import check_domain
from planar_magnetics_toolkit import _slot_shape, core_leg_frame


class MeshLimit(ValueError):
    """A proposed grid exceeds the maximum swept element count."""


def _graded(lo, hi, n, ratio, cap=np.inf):
    weights = np.minimum(ratio ** np.minimum(np.arange(n), np.arange(n)[::-1]), cap)
    return np.r_[lo, lo + (hi-lo)*weights.cumsum()/weights.sum()]


def _axial(model, mesh):
    """Include every foil and both magnetic joints, including off-centre gaps."""
    d, far = mesh.air, mesh.far_mm
    z = []
    for sign, yoke, face, foil in zip(
            (-1, 1), model.extent_mm, model.window_mm,
            (model.foil_z_mm[-1][0], model.foil_z_mm[0][1])):
        weights = np.geomspace(1, 115, d+4)
        z.extend(yoke + (sign*far-yoke)*weights.cumsum()/weights.sum())
        z.extend(np.linspace(face, yoke, d+2))
        z.extend(_graded(foil, face, 2+d, 1.6))
    last = None
    for lo, hi in reversed(model.foil_z_mm):
        if last is not None:
            z.extend(_graded(last, lo, d if lo-last < .265 else d+2, 1.4))
        z.extend(np.linspace(lo, hi, mesh.through+1))
        last = hi
    for lo, hi in (model.pole_gap_mm, model.leg_gap_mm):
        if hi > lo:
            z.extend(np.linspace(lo, hi, mesh.through+1))
    z = np.unique(np.round(z, 10))
    if np.diff(z).min() < 1.e-8:
        raise ValueError("Nearly coincident gap and layer faces. Change the thickness subdivision.")
    return z


def _triangulate(xy, boundary):
    """Constrained Delaunay triangles of a small simple CCW polygon.

    Clip convex ears, then flip illegal interior diagonals. The outlines of
    the three material regions are fixed. No additional points are inserted
    on the structured ring or on the cuts.
    """
    path = [k for i, k in enumerate(boundary) if k != boundary[i-1]]
    if len(path) < 3:
        return []
    if len(set(path)) != len(path):
        raise ValueError("The core profile crosses itself.")

    def orient(a, b, c):
        (x, y), (u, v), (s, t) = xy[a], xy[b], xy[c]
        return (u-x)*(t-y) - (v-y)*(s-x)

    # Four samples of a circular fillet can be almost cocircular. Evaluate
    # the circle predicate in exact integer units on their binary grid.
    scale = max(x.as_integer_ratio()[1] for k in path for x in xy[k])
    scaled = {k: tuple(int(x*scale) for x in xy[k]) for k in path}

    def in_circle(a, b, c, d):
        (x, y), (u, v), (s, t), (p, q) = scaled[a], scaled[b], scaled[c], scaled[d]
        x, y, u, v, s, t = x-p, y-q, u-p, v-q, s-p, t-q
        return ((x*x+y*y)*(u*t-v*s) - (u*u+v*v)*(x*t-y*s)
                + (s*s+t*t)*(x*v-y*u)) > 0

    tris = []
    while len(path) > 2:
        for j, b in enumerate(path):
            a, c = path[j-1], path[(j+1) % len(path)]
            if orient(a, b, c) <= 1.e-12:
                continue
            if any(min(orient(a, b, k), orient(b, c, k), orient(c, a, k)) >= -1.e-12
                   for k in path if k not in (a, b, c)):
                continue
            tris.append((a, b, c))
            del path[j]
            break
        else:
            raise ValueError("Cannot triangulate this split return. Check the profile and mesh.")

    for _ in range(len(tris)**2 + 1):
        edges = {}
        for i, tri in enumerate(tris):
            for a, b, c in (tri, tri[1:]+tri[:1], tri[2:]+tri[:2]):
                other = edges.get((b, a))
                edges[a, b] = i, c
                if other is None:
                    continue
                j, d = other
                if min(orient(c, a, d), orient(c, d, b)) <= 1.e-12:
                    continue
                if in_circle(a, b, c, d):
                    tris[i], tris[j] = (c, a, d), (c, d, b)
                    break
            else:
                continue
            break
        else:
            return tris
    raise ValueError("Unable to resolve a triangulation near the return. Change the mesh.")


def copper_radii(model, mesh):
    """Retain the initial grading when bisecting individual radial bands."""
    inner, outer, n = model.inner_mm, model.outer_mm, mesh.radial
    if mesh.radii_mm:
        r = np.asarray(mesh.radii_mm, float)
        if (r.shape != (n+1,) or not np.isfinite(r).all()
                or abs(r[0]-inner) > 1.e-10 or abs(r[-1]-outer) > 1.e-10
                or np.min(np.diff(r)) < 1.e-8 or not 4 <= mesh.seed_radial < n):
            raise ValueError("Invalid adaptive copper radii.")
        return r
    return (_graded(inner, outer, n, 1+4/n) if mesh.air == 1 else
            _graded(inner, outer, n, 1.72, 14.))


def _plan(model, core, mesh):
    n, nt, d = mesh.radial, mesh.angular, mesh.air
    profile = _slot_shape(core_leg_frame(core, mmc=False))
    height, R, width = (profile[k] for k in ('h', 'R', 'xo'))
    if not (model.pole_mm < height < R and width-profile['ro'] >= R
            and 0 < profile['a'] <= np.arcsin(height/R) + 1.e-12):
        raise ValueError("The 3D ring mesh requires a split, rounded ER or EQ return.")
    height = round(height, 10)
    tip, edge = profile['a'], np.arcsin(height/R)
    # Phase 2B places an additional angular station by the leg tip on D.
    a = nt//3
    b = a + (0 if abs(edge-tip) < 1.e-10 else (2 if nt >= 15 else 1))
    angles = np.r_[np.linspace(0, tip, a+1), np.linspace(tip, edge, b-a+1)[1:],
                   np.linspace(edge, np.pi/2, nt-b+1)[1:]]
    if nt == 15 and np.allclose([R, height, profile.get('xn', 0)], [10.1, 6.25, 8.75]):
        angles[a+1] = np.radians(33.9)
        if (mesh.seed_radial or n) == 20 and d == 2:
            angles[10] += np.radians(.5)  # avoid a sliver at the yoke edge
    pole, inner, outer = model.pole_mm, model.inner_mm, model.outer_mm
    copper = copper_radii(model, mesh)
    radii = np.r_[np.linspace(0, pole, d+3)[:-1], _graded(pole, inner, d+1, 1.5)[:-1],
                  copper[:-1], _graded(outer, R, d+1, 1.5)]
    points, nodes = [], {}
    patches, zones, yoke = [], [], []

    def node(x, y):
        key = round(float(x), 10), round(float(y), 10)
        if key not in nodes:
            nodes[key] = len(points)
            points.append(key)
        return nodes[key]

    def polar(r, t):
        return node(r*np.cos(t), r*np.sin(t))

    def add(v, zone, covered):
        patches.append(tuple(v))
        zones.append(zone)
        yoke.append(covered)

    def split(v, zone):
        ys = [points[k][1] for k in v]
        if not min(ys) < height < max(ys):
            add(v, zone, max(ys) <= height)
            return
        for sign in (-1, 1):
            p = []
            for i, j in zip(v, v[1:]+v[:1]):
                x, y = points[i]
                u, w = points[j]
                if sign*(y-height) >= 0:
                    p.append(i)
                if (y-height)*(w-height) < 0:
                    p.append(node(x+(u-x)*(height-y)/(w-y), height))
            if len(p) == 5:
                # The shortest diagonal makes one prism and one brick.
                k = min(range(5), key=lambda j: dist(points[p[j]], points[p[j-3]]))
                p = p[k:] + p[:k]
                add(p[:3], zone, sign < 0)
                p = [p[0]] + p[2:]
            add(p, zone, sign < 0)

    rays = [[polar(r, t) for r in radii] for t in angles]
    # A yoke split can create several patches in a single annular cell.
    # Retain their common cell number to recombine the field integrals.
    copper_bins = []
    for sector, (ray, nxt) in enumerate(zip(rays, rays[1:])):
        for j, r in enumerate((radii[:-1]+radii[1:])/2):
            v = [ray[j], ray[j+1], nxt[j+1]]
            if j:
                v.append(nxt[j])
            first = len(patches)
            split(v, 2 if r < pole else 1 if inner < r < outer else 0)
            if inner < r < outer:
                index = sector*n + np.searchsorted(copper, r)-1
                copper_bins.extend([index]*(len(patches)-first))

    # Region boundaries coincide with the nominal ferrite profile, using
    # chordal approximations for all the arcs, including the inside fillet.
    hole = [ray[-1] for ray in rays]
    apron = max(np.ceil(hypot(width, height)), 1.04*hypot(width, height))
    rim = [polar(apron, t) for t in angles]
    ro, rt = profile['ro'], profile['rt']
    turn = np.pi if profile['kind'] == 'flat' else np.pi+tip
    corner = [node(width-ro+ro*np.cos(t), height-ro+ro*np.sin(t))
              for t in np.linspace(0, np.pi/2, d+2)]
    fillet = [node(profile['xc']+rt*np.cos(t), profile['yc']+rt*np.sin(t))
              for t in np.linspace(np.pi/2, turn, d+2)]
    start = node(width, 0.)
    leg = [hole[0], start] + corner + fillet + hole[a:0:-1]
    under = [hole[a]] + fillet[::-1] + hole[b:a:-1]
    outside = [start] + rim + hole[:b-1:-1] + [fillet[0]] + corner[::-1]
    for outline, zone, covered in ((leg, 3, True), (under, 0, True), (outside, 0, False)):
        for tri in _triangulate(points, outline):
            add(tri, zone, covered)

    weights = np.geomspace(1, 60, d+3)
    for r in apron + (mesh.far_mm-apron)*weights.cumsum()/weights.sum():
        nxt = [polar(r, t) for t in angles]
        for j in range(nt):
            add([rim[j], nxt[j], nxt[j+1], rim[j+1]], 0, False)
        rim = nxt
    return np.asarray(points), tuple(patches), np.array(zones), np.array(yoke), tuple(copper_bins)


def _sides(xy, patches, far):
    """Check orientation and closure before exporting any cells."""
    sides = [[] for _ in patches]
    edges = set()
    for k, v in enumerate(patches):
        for j, b in enumerate(v):
            a, c = v[j-1], v[(j+1) % len(v)]
            (x, y), (u, w), (s, t) = xy[[a, b, c]]
            if (u-x)*(t-y) - (w-y)*(s-x) <= 1.e-12 or (a, b) in edges:
                raise ValueError("Degenerate mesh near the yoke edge. Change the mesh settings.")
            if (b, a) in edges:
                edges.remove((b, a))
            else:
                edges.add((a, b))
            if y == w == 0:
                tag = 1
            elif x == u == 0:
                tag = 2
            elif min(hypot(x, y), hypot(u, w)) > far-1.e-8:
                tag = 3
            else:
                continue
            sides[k].append((tag, a, b))
    if edges != {(a, b) for faces in sides for _, a, b in faces}:
        raise ValueError("Nonconforming 3D mesh. Check the profile and mesh controls.")
    return sides


def make_grid(model, core, mesh):
    """Make a swept conforming quarter model from the active stack."""
    from planar_magnetics_elmer3d import Grid3D

    count = _validate(model)
    if not (model.pole_mm < model.inner_mm and model.outer_mm < model.return_mm):
        raise ValueError("The rings require positive clearance from both pole and return.")
    if core is None or not np.allclose(
            [core.din_nom/2, core.dout_nom/2, core.a_nom/2],
            [model.pole_mm, model.return_mm, model.shell_mm], rtol=0, atol=1.e-8):
        raise ValueError("Select the same nominal core as the winding model.")
    for name, lo, hi in [('through', 1, 12), ('radial', 4, 64), ('angular', 6, 48), ('air', 1, 5)]:
        value = getattr(mesh, name)
        if not isinstance(value, (int, np.integer)) or not lo <= value <= hi:
            raise ValueError(f"Use {lo}–{hi} divisions for {name}.")
    check_domain(model, mesh.far_mm)
    if mesh.far_mm > 1000:
        raise ValueError("The far boundary must be within 1 m.")
    xy, patches, zones, yoke, copper_bins = _plan(model, core, mesh)
    _sides(xy, patches, mesh.far_mm)
    z = _axial(model, mesh)
    mid = ((z[1:]+z[:-1])/2)[:, None]
    if len(mid)*len(patches) > 250000:
        raise MeshLimit("Mesh exceeds 250,000 elements. Reduce mesh density.")

    def inside(bounds):
        return (mid >= bounds[0]) & (mid < bounds[1])

    joint = ((zones == 2) & ~inside(model.pole_gap_mm)) | ((zones == 3) & ~inside(model.leg_gap_mm))
    ferrite = inside(model.extent_mm) & np.where(inside(model.window_mm), joint, yoke)
    ids = np.where(ferrite, count+2, count+1)
    for k, foil in enumerate(model.foil_z_mm, 1):
        ids[inside(foil) & (zones == 1)] = k
    return Grid3D(xy, patches, zones, yoke, z, ids, copper_bins)


def write_mesh(folder, grid):
    """Stream native Elmer files. Boundary tags are 1 and 2 on cuts, 3 outside."""
    out = Path(folder)
    out.mkdir(exist_ok=True, parents=True)
    xy, z = grid.xy_mm, grid.z_mm
    sides = _sides(xy, grid.patches, z[-1])
    with (out/'mesh.nodes').open('w') as fp:
        for j, h in enumerate(z):
            for i, (x, y) in enumerate(xy):
                fp.write(f'{j*len(xy)+i+1} -1 {x*.001:.14g} {y*.001:.14g} {h*.001:.14g}\n')
    counts = Counter()
    nface = 0

    def face(tag, parent, ns):
        nonlocal nface
        nface += 1
        typ = 101*len(ns)
        counts[typ] += 1
        bd.write(' '.join(map(str, [nface, tag, parent, 0, typ, *ns])) + '\n')

    with (out/'mesh.elements').open('w') as el, (out/'mesh.boundary').open('w') as bd:
        for j, row in enumerate(grid.ids):
            off = j*len(xy)+1
            for k, (v, body) in enumerate(zip(grid.patches, row)):
                base = [off+i for i in v]
                top = [i+len(xy) for i in base]
                cell = j*len(row)+k+1
                typ = 808 if len(v) == 4 else 706
                counts[typ] += 1
                el.write(' '.join(map(str, [cell, body, typ, *base, *top])) + '\n')
                if j == 0:
                    face(3, cell, base[::-1])
                if j == len(grid.ids)-1:
                    face(3, cell, top)
                for tag, a, b in sides[k]:
                    face(tag, cell, [off+a, off+b, off+b+len(xy), off+a+len(xy)])
    (out/'mesh.header').write_text(
        f'{len(z)*len(xy)} {grid.ids.size} {nface}\n{len(counts)}\n' +
        ''.join(f'{k} {counts[k]}\n' for k in sorted(counts)))
