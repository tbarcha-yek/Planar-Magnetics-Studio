"""Conformity, electrical connectivity and native prism output for PCB studies."""
from pathlib import Path

import numpy as np


def _interfaces(grid):
    """Planar edge incidence with oriented exterior edges and paired neighbors."""
    tri = grid.triangles
    edges = {}
    pairs = []
    for k, (a, b, c) in enumerate(tri.tolist()):
        for u, v in ((a, b), (b, c), (c, a)):
            if (u, v) in edges:
                raise ValueError("Repeated edge in PCB mesh.")
            other = edges.pop((v, u), None)
            if other is None:
                edges[u, v] = k
            else:
                pairs.append((other, k))
    lo, hi = grid.xy_mm.min(axis=0), grid.xy_mm.max(axis=0)
    for a, b in edges:
        x, y = grid.xy_mm[[a, b]]
        if not np.any((x == y) & ((x == lo) | (x == hi))):
            raise ValueError("Open seam inside the PCB mesh.")
    return np.asarray(pairs, int).reshape(-1, 2), edges


def _terminals(grid):
    """Map every end face, including holes, to its actual material."""
    n = len(grid.regions)
    wall = np.array([1 if s.kind == 'lead_in' else 2 if s.kind == 'lead_out' else 0
                     for s in grid.regions])
    ends = grid.ids[[0, -1]]
    touch = ends[ends <= n]
    if set(touch) != set(np.flatnonzero(wall)+1):
        raise ValueError("Only the input and output terminals may reach the excitation wall.")
    if np.any(ends == n+2) or np.any(ends[0] <= n) == np.any(ends[1] <= n):
        raise ValueError("All PCB leads must exit at the same wall, clear of ferrite.")
    return np.r_[3, wall, 3, 3][ends]


def check_connectivity(grid):
    """Require a single face-connected conductor per winding and no inter-port touch.

    A shared edge or node alone is insufficient contact for a physical connection.
    A node shared across two different windings could short their potentials.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    n = len(grid.regions)
    ids = grid.ids
    if (ids.shape != (len(grid.z_mm)-1, len(grid.triangles))
            or not np.array_equal(np.unique(ids), np.arange(1, n+3))
            or not np.all(np.diff(grid.z_mm) > 0)):
        raise ValueError("Missing copper, core or air, or inconsistent PCB grid.")
    xy = grid.xy_mm[grid.triangles]
    if not np.all(np.linalg.det(xy[:, 1:]-xy[:, :1]) > 0):
        raise ValueError("Reversed or degenerate PCB prism.")
    _terminals(grid)
    pairs, edges = _interfaces(grid)
    if not np.all(ids[:, list(edges.values())] == n+1):
        raise ValueError("Leave an air margin around the core and copper.")
    copper = ids <= n
    iz, it = np.nonzero(copper)
    which = ids[iz, it]-1
    ports = np.array([s.port for s in grid.regions])[which]
    nn = len(grid.xy_mm)
    owner = np.full(nn*len(grid.z_mm), -1, int)
    nodes = iz[:, None]*nn + grid.triangles[it]
    for off in (0, nn):
        owner[nodes+off] = ports[:, None]
    for off in (0, nn):
        if np.any(owner[nodes+off] != ports[:, None]):
            raise ValueError("Different windings touch. Check the terminals and via clearances.")

    # Enumerate all copper-copper faces in the sweep and in its cross-section.
    ix = np.full(ids.shape, -1, int)
    ix[copper] = np.arange(len(iz))
    vertical = copper[:-1] & copper[1:]
    j, k = np.nonzero(copper[:, pairs[:, 0]] & copper[:, pairs[:, 1]])
    a = np.r_[ix[:-1][vertical], ix[j, pairs[k, 0]]]
    b = np.r_[ix[1:][vertical], ix[j, pairs[k, 1]]]
    graph = coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(len(iz), len(iz)))
    count, components = connected_components(graph, directed=False)
    if count != len(set(ports)):
        bad = next(p for p in set(ports) if len(set(components[ports == p])) > 1)
        raise ValueError(f"Open copper on port {bad+1}. Check foil, via and terminal contacts.")
    return edges


def write_mesh(folder, grid):
    """Export the whole board in SI. Only terminal end faces get W values."""
    edges = check_connectivity(grid)
    tags = _terminals(grid)
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    xy, z = grid.xy_mm, grid.z_mm
    nn, nt = len(xy), len(grid.triangles)
    with (target/'mesh.nodes').open('w') as out:
        for k, height in enumerate(z):
            for i, (x, y) in enumerate(xy):
                out.write(f'{k*nn+i+1} -1 {x*.001:.14g} {y*.001:.14g} {height*.001:.14g}\n')
    tri = grid.triangles.tolist()
    with (target/'mesh.elements').open('w') as out:
        for iz, row in enumerate(grid.ids.tolist()):
            off = iz*nn+1
            for j, (a, b, c) in enumerate(tri):
                a, b, c = a+off, b+off, c+off
                out.write(f'{iz*nt+j+1} {row[j]} 706 {a} {b} {c} {a+nn} {b+nn} {c+nn}\n')
    with (target/'mesh.boundary').open('w') as out:
        k = 0
        for iz, parent, end in ((0, 0, 0), (len(z)-1, len(z)-2, 1)):
            off = iz*nn+1
            for j, abc in enumerate(tri):
                a, b, c = abc if end else abc[::-1]
                k += 1
                out.write(f'{k} {tags[end,j]} {parent*nt+j+1} 0 303 {a+off} {b+off} {c+off}\n')
        for iz in range(len(z)-1):
            off = iz*nn+1
            for (a, b), j in edges.items():
                k += 1
                out.write(f'{k} 3 {iz*nt+j+1} 0 404 {a+off} {b+off} {b+off+nn} {a+off+nn}\n')
    (target/'mesh.header').write_text(
        f'{len(z)*nn} {grid.ids.size} {k}\n3\n303 {2*nt}\n404 {k-2*nt}\n706 {grid.ids.size}\n')
