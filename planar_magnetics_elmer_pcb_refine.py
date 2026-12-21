"""Field-driven, conforming bisection of swept PCB conductor edges.

Marking is a spatial resolution heuristic, not an estimate of the global
solution error. Only differences between independent solves grade stability.
"""
from dataclasses import dataclass, replace
from math import pi, sqrt

import numpy as np


@dataclass(frozen=True)
class Mark:
    body: str
    x_mm: float
    y_mm: float
    depth_um: float
    score: float


def _rank(model, grid, fields, drives):
    """Rank each copper side by unresolved loss in its incident wedges.

    For a straight side the two opposite edges go into the copper. Their
    midpoints create a parallel edge halfway into that column. The weight
    is the squared normal depth in skin depths, saturated at one. Include
    every drive, normalized separately so source amplitude cannot bias marking.
    """
    skin = 1.e3/sqrt(4.e-7*pi*pi*model.frequency_hz*model.sigma)
    n = len(grid.regions)
    t = grid.triangles
    bodies = grid.ids
    cell = fields.cells
    if not np.array_equal(cell, np.flatnonzero(bodies.ravel() <= n)):
        raise ValueError("PCB indicator and copper grid do not match.")
    power = np.einsum("is,kij,js->ks", drives.conj(), fields.cell_grams, drives).real
    totals = power.sum(axis=0)
    if not np.isfinite(power).all() or np.any(totals <= 0):
        raise ValueError("A positive finite copper loss is required for every adaptive source.")
    share = np.zeros(bodies.shape)
    share.flat[cell] = (power/totals).max(axis=1)

    # Each half edge points CCW. The reverse half edge identifies the
    # neighbor in every slab, without a tolerance-based geometry search.
    links = {(a, b): k for k, tri in enumerate(t.tolist())
             for a, b in zip(tri, tri[1:]+tri[:1])}
    ranked = []
    for (a, b), k in links.items():
        other = links.get((b, a))
        if other is None:
            continue
        sides = bodies[:, k]
        active = (sides <= n) & (sides != bodies[:, other])
        if not active.any():
            continue
        c = int(t[k].sum())-a-b
        x, y, z = grid.xy_mm[[a, b, c]]
        dx, dy = y-x
        depth = abs(dx*(z[1]-x[1])-dy*(z[0]-x[0]))/np.hypot(dx, dy)
        weight = share[:, k]*active
        score = weight.sum()*min(1., (depth/skin)**2)
        if score <= 0:
            continue
        region = grid.regions[sides[weight.argmax()]-1]
        mid = (x+y)/2
        edges = tuple(tuple(sorted((i, c))) for i in (a, b))
        kind = region.kind.split("_")[0]
        ranked.append((Mark(region.label, *mid, depth*1000., score), kind, edges))
    return sorted(ranked, key=lambda item: -item[0].score)


def _split(grid, edges):
    """Insert one vertex per shared edge and split both incident prisms.

    Handle one, two or three split sides on a triangle. For two, keep the
    line joining the midpoints and use the shorter diagonal on the remainder.
    """
    t = grid.triangles
    new = {e: len(grid.xy_mm)+i for i, e in enumerate(sorted(edges))}
    midpoints = grid.xy_mm[np.array(list(new))].mean(axis=1)
    xy = np.vstack((grid.xy_mm, midpoints))
    tris, parents = [], []
    for k, tri in enumerate(t.tolist()):
        ids = [new.get(tuple(sorted(pair))) for pair in zip(tri, tri[1:]+tri[:1])]
        count = 3-ids.count(None)
        if count == 0:
            children = [tri]
        elif count == 3:
            a, b, c = tri
            u, v, w = ids
            children = [(a, u, w), (u, b, v), (w, v, c), (u, v, w)]
        else:
            start = (next(i for i, q in enumerate(ids) if q is not None) if count == 1
                     else (ids.index(None)+1) % 3)
            a, b, c = tri[start:]+tri[:start]
            u, v, _ = ids[start:]+ids[:start]
            if count == 1:
                children = [(a, u, c), (u, b, c)]
            else:
                children = [(u, b, v)]
                if np.linalg.norm(xy[a]-xy[v]) <= np.linalg.norm(xy[u]-xy[c]):
                    children.extend(((a, u, v), (a, v, c)))
                else:
                    children.extend(((a, u, c), (u, v, c)))
        tris.extend(children)
        parents.extend([k]*len(children))
    if len(tris) != len(t)+2*len(edges):
        raise ValueError("Only shared interior edges can be refined.")
    return replace(grid, xy_mm=xy, triangles=np.asarray(tris, int), ids=grid.ids[:, parents])


def refine(model, grid, fields, drives, adaptive):
    """Return the next mesh, accepted marks and an optional stop explanation."""
    adaptive.validate()
    # One new interior midpoint adds two triangles in every slab.
    limit = min(adaptive.max_cells-grid.ids.size,
                int(grid.ids.size*adaptive.growth_pct/100))
    budget = limit//(2*len(grid.ids))
    if budget < 2:
        return None, (), "Cell or growth limit leaves no room for an edge pair."
    ranked = _rank(model, grid, fields, drives)
    # Visit the highest priority face of each copper type before distributing
    # the remaining space. A small plated barrel may have little total heat.
    leaders = {}
    for entry in ranked:
        leaders.setdefault(entry[1], entry)
    marks, edges = [], set()
    for mark, _, pair in [*leaders.values(), *ranked]:
        extra = set(pair)-edges
        if not extra or len(edges)+len(extra) > budget:
            continue
        edges.update(extra)
        marks.append(mark)
        if len(edges) == budget:
            break
    if not marks:
        return None, (), "No eligible copper edge remains."
    return _split(grid, edges), tuple(marks), ""
