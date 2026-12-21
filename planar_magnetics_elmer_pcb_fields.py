"""Unscaled, full-domain PCB field integrals from the serial Elmer VTUs."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from planar_magnetics_elmer3d_fields import _vtu, _quadrature


@dataclass(frozen=True)
class PCBFields:
    grams: np.ndarray          # regional dissipative matrices, Ω
    projected: np.ndarray      # -integral(J·grad W) per circuit, peak A
    cuts: np.ndarray           # terminal current, oriented into IN / out of OUT
    axial: np.ndarray          # +z current per region at slab midpoints (A)
    volumes_mm3: np.ndarray    # [slab, triangle]
    cells: np.ndarray          # flat indices of copper cells
    cell_grams: np.ndarray     # [copper cell, winding, winding] Ω
    j: np.ndarray              # [copper cell, winding, xyz] vector mean A/m²
    b: np.ndarray              # vector mean T

    def average(self, drive):
        """Return density in mW/mm³ and complex vector means on the copper grid."""
        u = np.asarray(drive, complex)
        if u.shape != (self.grams.shape[-1],) or not np.isfinite(u).all():
            raise ValueError("Specify a finite complex peak phasor for each port.")
        density = np.zeros_like(self.volumes_mm3)
        heat = 500*np.einsum("i,kij,j->k", u.conj(), self.cell_grams, u).real
        density.flat[self.cells] = heat/self.volumes_mm3.flat[self.cells]

        def vector(values):
            out = np.zeros((*density.shape, 3), complex)
            out.reshape(-1, 3)[self.cells] = np.einsum("kij,i->kj", values, u)
            return out
        return density, vector(self.j), vector(self.b)


def read_fields(folder, design, grid):
    """Reconstruct copper fields from unit drives and integrate linear wedges.

    Each winding has an independent W potential. The voltage reference drops
    from W=1 to W=0 and does not require a symmetry multiplier. The six-point
    rule integrates the products of the exported linear functions exactly.
    """
    p = len(design.model.names)
    n = len(grid.regions)
    sigma = design.model.sigma
    if not (sigma > 0 and np.isfinite(sigma)):
        raise ValueError("Copper conductivity must be positive.")
    copper = np.flatnonzero(grid.ids.ravel() <= n)
    bodies = grid.ids.ravel()[copper]-1
    ports = np.array([s.port for s in grid.regions])[bodies]
    slab = copper//len(grid.triangles)
    points = conn = w = None
    for k in range(p):
        path = Path(folder)/'mesh'/f'fields_t{k+1:04}.vtu'
        xyz, vertex, _, pot, current, flux = _vtu(path, grid)
        if len(xyz) != 6*grid.ids.size or len(np.unique(vertex)) != len(xyz):
            raise ValueError("PCB field output requires independent vertices on every prism.")
        if k == 0:
            points, conn, w = xyz, vertex.reshape(-1, 6)[copper], pot
            js = np.empty((len(xyz), p, 3), complex)
            bs = np.empty_like(js)
        elif (not np.array_equal(points, xyz)
              or not np.array_equal(conn, vertex.reshape(-1, 6)[copper])
              or not np.allclose(w, pot, rtol=1.e-11, atol=1.e-13)):
            raise ValueError("The mesh or W changed between PCB drives.")
        js[:, k], bs[:, k] = current, flux

    xy = grid.xy_mm[grid.triangles]
    area = .5*np.linalg.det(xy[:, 1:]-xy[:, :1])
    volume = np.diff(grid.z_mm)[:, None]*area
    cell_grams = np.zeros((len(copper), p, p), complex)
    mean_j = np.empty((len(copper), p, 3), complex)
    mean_b = np.empty_like(mean_j)
    projected = np.zeros((p, p), complex)
    cuts = np.zeros((2, p, p), complex)
    axial = np.zeros((n, len(grid.ids), p), complex)
    ends = np.array([1 if r.kind == "lead_in" else 2 if r.kind == "lead_out" else 0
                     for r in grid.regions])[bodies]
    block = max(1, 8192//p)
    for start in range(0, len(copper), block):
        loc = slice(start, start+block)
        ids = conn[loc]
        coords, wn = points[ids], w[ids]
        jn = js[ids]
        for basis, deriv, weight in _quadrature(3):
            jac = deriv.T @ coords
            dv = weight*np.linalg.det(jac)
            if not np.all(dv > 0):
                raise ValueError("Nonpositive PCB wedge volume.")
            grad = np.linalg.solve(jac, (wn @ deriv)[..., None])[..., 0]
            jq = np.einsum("i,kipd->kpd", basis, jn)
            cell_grams[loc] += (dv/sigma)[:, None, None]*(jq.conj()@jq.transpose(0, 2, 1))
            np.add.at(projected, ports[loc], -dv[:, None]*np.einsum('kpd,kd->kp', jq, grad))

        # Every wedge is an affine extrusion. Its vector mean equals the
        # arithmetic mean at the six vertices. Evaluate power before averaging.
        mean_j[loc] = jn.mean(axis=1)
        mean_b[loc] = bs[ids].mean(axis=1)
        cross = area[copper[loc] % len(area)]*1.e-6
        np.add.at(axial, (bodies[loc], slab[loc]), mean_j[loc, :, 2]*cross[:, None])
        for level, face, sign in ((0, slice(3), 1.), (len(grid.ids)-1, slice(3, 6), -1.)):
            for end in (1, 2):
                mask = (slab[loc] == level) & (ends[loc] == end)
                if not mask.any():
                    continue
                expected = 1. if end == 1 else 0.
                if not np.allclose(wn[mask, face], expected, rtol=0., atol=1.e-7):
                    raise ValueError("Incorrect W value on the PCB terminal wall.")
                flow = jn[mask, face, :, 2].mean(axis=1)*cross[mask, None]
                np.add.at(cuts[end-1], ports[loc][mask], flow*(sign if end == 1 else -sign))
    grams = np.zeros((n, p, p), complex)
    np.add.at(grams, bodies, cell_grams)
    if not all(np.isfinite(x).all() for x in (grams, projected, cuts, axial, mean_j, mean_b)):
        raise ValueError("Non-finite PCB field integral.")
    return PCBFields(grams, projected, cuts, axial, volume, copper, cell_grams, mean_j, mean_b)
