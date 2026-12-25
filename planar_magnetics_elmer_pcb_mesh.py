"""Conforming swept-prism mesh of the PCB, leads, core and surrounding air.

All horizontal interfaces share a planar subdivision, including the bores.
A triangle keeps its three corner indices throughout the extrusion, even
where copper on one layer is replaced by dielectric on the next. Distances
are mm. One-based body IDs follow the retained copper solids, air and core.

Mesh counts control through-thickness slices of each foil (`through`),
nominal full-circle stations on the winding (`angular`), polygon sides
of plated vias (`via_sides`) and cosine-spaced winding bands (`radial`).
`air` sets both the number of exterior rings where space permits and the
subdivisions in each non-foil z interval. Terminal pins get `air` bands
in the first skin depth, one fewer when `via_sides` is below eight.
"""
from dataclasses import replace
import numpy as np


# Snap coincident arcs and intersections to 0.1 nm in board coordinates.
_SNAP = 1.e-7


def _check_mesh(mesh):
    for name, low, high in (("through", 1, 12), ("angular", 12, 240),
                            ("via_sides", 4, 64), ("radial", 1, 32), ("air", 1, 5)):
        count = getattr(mesh, name)
        if isinstance(count, bool) or not isinstance(count, (int, np.integer)) or not low <= count <= high:
            raise ValueError(f"Use {low}–{high} divisions for {name}.")
    labels, count = mesh.depth_labels, mesh.depth_count
    if (not isinstance(labels, tuple)
            or not all(isinstance(s, str) and s.strip() for s in labels)
            or len(set(labels)) != len(labels)):
        raise ValueError("Provide distinct, nonempty physical copper layer labels.")
    if (isinstance(count, bool) or not isinstance(count, (int, np.integer))
            or count not in ((2, 4, 8) if labels else (0,))):
        raise ValueError("Use 2, 4 or 8 thickness cells on selected copper layers.")


def _planes(layout, mesh):
    """Keep all interfaces, refine copper and subdivide non-foil intervals."""
    z0, z1 = layout.bounds[2], layout.bounds[5]
    levels = [z0, z1]
    copper = []
    missing = set(mesh.depth_labels) - {s.label for s in layout.solids if s.kind == "foil"}
    if missing:
        raise ValueError("Unknown copper layer(s) in depth study: " + ", ".join(sorted(missing)))
    for solid in layout.solids:
        low, high = solid.low, solid.high
        if not z0 <= low < high <= z1:
            raise ValueError(f"{solid.label} has invalid z dimensions for the Elmer box.")
        levels.extend((low, high))
        if solid.kind == "foil":
            count = mesh.depth_count if solid.label in mesh.depth_labels else mesh.through
            levels.extend(np.linspace(low, high, count+1)[1:-1])
            copper.append((low, high))
    z = np.unique(np.round(levels, 10))
    if mesh.air > 1:
        other = []
        for a, b in zip(z, z[1:]):
            if not any(low < (a+b)/2 < high for low, high in copper):
                other.extend(np.linspace(a, b, mesh.air+1)[1:-1])
        z = np.sort(np.r_[z, other])
    if np.diff(z).min() < 1.e-8:
        raise ValueError("Nearly coincident layer and core planes. Change the mesh or placement.")
    return z


def _lead_bands(geo, solid, skin, count):
    """Inset the terminal perimeter in normal increments through one skin depth."""
    center = solid.shape.centroid
    radius = solid.shape.exterior.distance(center)
    xy = np.array(solid.shape.exterior.coords)
    origin = np.array(center.coords[0])
    depth = min(skin, .67*radius)
    for k in range(1, count+1):
        ratio = 1.-depth*k/(count*radius)
        yield geo.LinearRing(origin + (xy-origin)*ratio)


def _lines(geo, layout, model, mesh):
    x0, y0, _, x1, y1, _ = layout.bounds
    # Include wall midpoints to keep remote triangles from spanning the full box.
    xm, ym = (x0+x1)/2, (y0+y1)/2
    yield geo.LinearRing([(x0, y0), (xm, y0), (x1, y0), (x1, ym),
                          (x1, y1), (xm, y1), (x0, y1), (x0, ym)])
    skin = 1.e3/np.sqrt(4.e-7*np.pi**2*model.frequency_hz*model.sigma)
    bands = mesh.air if mesh.via_sides >= 8 else mesh.air-1
    for solid in layout.solids:
        yield solid.shape.boundary
        if bands and solid.kind in ("lead_in", "lead_out"):
            yield from _lead_bands(geo, solid, skin, bands)

    # Cosine stations put narrower bands near each rim of the winding.
    angles = np.arange(mesh.angular) * (2*np.pi / mesh.angular)
    directions = np.column_stack((np.cos(angles), np.sin(angles)))
    width = model.outer_mm-model.inner_mm
    for i in range(1, mesh.radial):
        radius = model.inner_mm + width * np.sin(i*np.pi/(2*mesh.radial))**2
        yield geo.LinearRing(radius*directions)

    # Resolve the exterior of the core independently of the copper rim spacing.
    edge = min(-x0, -y0, x1, y1)
    inner = max(np.hypot(*np.maximum(abs(np.array(s.shape.bounds[:2])),
                                      abs(np.array(s.shape.bounds[2:]))))
                for s in layout.solids)
    if edge > 1.05*inner:
        for radius in np.geomspace(inner, edge, mesh.air+2)[1:-1]:
            yield geo.LinearRing(radius*directions[::2])


def _plan(geo, layout, model, mesh):
    """Node the union of every interface before triangulating disjoint faces."""
    lines = geo.union_all(list(_lines(geo, layout, model, mesh)), grid_size=_SNAP)
    faces = geo.get_parts(geo.polygonize(geo.get_parts(lines)))
    triangles = geo.get_parts(geo.constrained_delaunay_triangles(faces))
    corners = geo.get_coordinates(triangles).reshape(-1, 4, 2)[:, :3]
    if not len(corners):
        raise ValueError("No triangles in PCB section.")
    xy, indices = np.unique(corners.reshape(-1, 2), axis=0, return_inverse=True)
    tri = indices.reshape(-1, 3)
    u = corners[:, 1]-corners[:, 0]
    v = corners[:, 2]-corners[:, 0]
    signed = .5*(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0])
    tri[signed < 0] = tri[signed < 0, ::-1]
    area = abs(signed)
    x0, y0, _, x1, y1, _ = layout.bounds
    if area.min() < 1.e-13 or not np.isclose(area.sum(), (x1-x0)*(y1-y0), rtol=1.e-7):
        raise ValueError("Degenerate or incomplete PCB triangulation. Change the angular count.")
    return xy, tri, corners.mean(axis=1), area


def _materials(geo, solids, centers, area, z):
    """Classify conforming patches. Barrel walls own the copper cut from pads."""
    copper = tuple(s for s in solids if s.kind != "core")
    n = len(copper)
    air, core = n+1, n+2
    ids = np.full((len(z)-1, len(centers)), air, int)
    mid = (z[:-1]+z[1:])/2
    regions = [(k+1, s) for k, s in enumerate(copper)]
    regions.extend((core, s) for s in solids if s.kind == "core")
    for body, solid in regions:
        in_plane = geo.contains_xy(solid.shape, centers[:, 0], centers[:, 1])
        if not in_plane.any() or not np.isclose(area[in_plane].sum(), solid.shape.area,
                                                 rtol=1.e-5, atol=1.e-9):
            raise ValueError(f"PCB mesh area mismatch on {solid.label}. Change the mesh density.")
        slab = (mid > solid.low) & (mid < solid.high)
        loc = np.ix_(slab, in_plane)
        prior = ids[loc]
        if np.any((prior != air) & (prior != body)):
            raise ValueError(f"Overlapping solids at {solid.label}. Inspect the PCB and core.")
        ids[loc] = body
    if np.any(np.bincount(ids.ravel(), minlength=core+1)[1:] == 0):
        raise ValueError("PCB mesh is missing a solid region. Inspect the layer and core geometry.")
    return ids, copper


def make_grid(design, mesh):
    """Build the complete PCB geometry without requiring Elmer to be installed."""
    _check_mesh(mesh)
    try:
        import shapely as geo
        if not hasattr(geo, "constrained_delaunay_triangles") or geo.geos_version < (3, 10):
            raise ImportError("Constrained Delaunay triangulation is unavailable.")
    except ImportError as exc:
        raise ValueError("The PCB mesh needs Shapely 2.1 or newer with GEOS 3.10+. "
                         'Run python -m pip install "shapely>=2.1".') from exc
    from planar_magnetics_elmer_pcb import PCBGrid
    from planar_magnetics_elmer_pcb_geometry import layout

    geometry = layout(design, mesh)
    z = _planes(geometry, mesh)
    try:
        xy, tri, centers, area = _plan(geo, geometry, design.model, mesh)
        if len(tri)*(len(z)-1) > 1_000_000:
            raise ValueError("PCB mesh exceeds 1,000,000 prisms. Reduce mesh density.")
        ids, copper = _materials(geo, geometry.solids, centers, area, z)
    except geo.errors.GEOSException as exc:
        raise ValueError("Unable to triangulate the PCB. Check geometry and angular spacing.") from exc
    return PCBGrid(xy, tri, z, ids, copper)


def depth_grids(design, meshes):
    """Bisect selected copper slabs, keeping all material interfaces and XY nodes."""
    from planar_magnetics_elmer_pcb import _depth_plan

    meshes = tuple(meshes)
    if not _depth_plan(meshes):
        raise ValueError("Select copper layers for a thickness study.")
    first = meshes[0]
    grid = make_grid(design, first)
    grids = [grid]
    selected = np.zeros(len(grid.ids), bool)
    for i, region in enumerate(grid.regions, 1):
        if region.kind == "foil" and region.label in first.depth_labels:
            rows = (grid.ids == i).any(axis=1)
            heights = np.diff(grid.z_mm)[rows]
            if len(heights) != first.depth_count or np.ptp(heights) > 2.e-10:
                raise ValueError(f"An extra interface cuts {region.label}. "
                                 "Cannot isolate the requested thickness refinement.")
            selected |= rows
    for mesh in meshes[1:]:
        if (len(grid.ids)+int(selected.sum()))*len(grid.triangles) > 1_000_000:
            raise ValueError(f"T{mesh.depth_count} exceeds 1,000,000 prisms. "
                             "Reduce mesh density or choose fewer layers.")
        mids = (grid.z_mm[1:]+grid.z_mm[:-1])*.5
        z = np.sort(np.r_[grid.z_mm, mids[selected]])
        if np.diff(z).min() < 1.e-8:
            raise ValueError("Thickness subdivision creates nearly coincident planes.")
        repeats = 1 + selected
        grid = replace(grid, z_mm=z, ids=np.repeat(grid.ids, repeats, axis=0))
        selected = np.repeat(selected, repeats)
        grids.append(grid)
    return tuple(grids)
