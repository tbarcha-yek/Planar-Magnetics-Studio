"""Integrate Elmer's discontinuous 3D fields on the generated quarter-ring mesh.

Elmer writes peak phasors. Joule heat is integrated before averaging through
the copper thickness. Averages of the vector fields are for display only.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import numpy as np


@dataclass(frozen=True)
class Fields3D:
    grams: np.ndarray          # full ring ohms [foil,port,port]
    cuts: np.ndarray           # A [cut,foil,port] at 0 and 90 degrees
    reconstructed: np.ndarray  # A [foil,port] from -integral(J dot grad W)
    patch_ids: np.ndarray      # copper patch indices in grid.patches
    volumes_mm3: np.ndarray    # all four copies of each column [foil,patch]
    column_grams: np.ndarray   # full ring ohms [foil,patch,port,port]
    j: np.ndarray              # volume mean A/m² [foil,patch,port,xyz]
    b: np.ndarray              # volume mean T [foil,patch,port,xyz]

    def density(self, drive):
        """Cycle-mean mW/mm³ per foil and footprint patch, for peak amperes."""
        x = np.asarray(drive, complex)
        if x.shape != (self.grams.shape[-1],) or not np.isfinite(x).all():
            raise ValueError("Specify one finite complex peak current per winding.")
        power = np.einsum("i,klij,j->kl", x.conj(), self.column_grams, x).real
        return 500. * power / self.volumes_mm3


def _vtu(path, grid, *, heat_only=False):
    """Read one uncompressed, raw, appended VTU from serial Elmer.

    Discontinuous-body output duplicates interface nodes. Check cell ordering,
    materials and physical coordinates against the mesh, rather than assuming
    that the exported points have the original Elmer node numbers. Heat
    recovery reads the elemental Joule field, including the pair drives
    whose J and B vectors aren't needed for the field maps.
    """
    raw = path.read_bytes()
    marker = re.search(rb"""<AppendedData\s+encoding=["']raw["']\s*>\s*_""", raw[:65536])
    trailer = re.search(rb"</AppendedData>\s*</VTKFile>\s*$", raw[-256:])
    if not marker or not trailer:
        raise ValueError(f"Expected a complete raw appended VTU file in {path}")
    try:
        root = ET.fromstring(raw[:marker.start()] + b"</VTKFile>")
    except ET.ParseError as exc:
        raise ValueError("Invalid Elmer VTU header") from exc
    order = {"LittleEndian": "<", "BigEndian": ">"}.get(root.get("byte_order"))
    size = {"UInt32": 4, "UInt64": 8}.get(root.get("header_type", "UInt32"))
    pieces = root.findall("./UnstructuredGrid/Piece")
    if not order or not size or root.get("compressor") or len(pieces) != 1:
        raise ValueError("Expected a single uncompressed Elmer VTU piece")
    piece = pieces[0]
    count = int(piece.get("NumberOfPoints", "-1"))
    cells = grid.ids.size
    if int(piece.get("NumberOfCells", "-1")) != cells or not 0 < count <= 8*cells:
        raise ValueError("Elmer VTU point or cell count differs from the mesh")
    end = max(0, len(raw) - 256) + trailer.start()
    blocks = []

    def load(section, name, rows, components=1):
        matches = [node for node in piece.findall(section + "/DataArray")
                   if not name or node.get("Name", "").strip().lower() == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one Elmer VTU array for {name or section}")
        node = matches[0]
        kind = node.get("type")
        if section in ("PointData", "Points"):
            code = "f8" if kind == "Float64" else None
        else:
            code = {"Int32": "i4", "Int64": "i8", "UInt8": "u1"}.get(kind)
        offset = int(node.get("offset", "-1"))
        if (not code or node.get("format") != "appended" or offset < 0
                or int(node.get("NumberOfComponents", "1")) != components):
            raise ValueError(f"Invalid Elmer VTU metadata for {name or section}")
        dtype = np.dtype(order + code)
        pos = marker.end() + offset
        start = pos + size
        length = int.from_bytes(raw[pos:start], "little" if order == "<" else "big")
        stop = start + length
        if stop > end or length != rows * components * dtype.itemsize:
            raise ValueError(f"Wrong length for Elmer VTU array {name or section}")
        if any(pos < hi and lo < stop for lo, hi in blocks):
            raise ValueError("Overlapping Elmer VTU arrays")
        blocks.append((pos, stop))
        data = np.frombuffer(raw, dtype, count=rows*components, offset=start)
        if not np.isfinite(data).all():
            raise ValueError(f"Non-finite Elmer VTU array {name or section}")
        return data if components == 1 else data.reshape(rows, components)

    xyz = load("Points", "", count, 3)
    body = load("CellData", "geometryids", cells)
    types = load("Cells", "types", cells)
    offsets = load("Cells", "offsets", cells)
    sides = np.array([len(patch) for patch in grid.patches])
    sizes = 2 * np.tile(sides, len(grid.z_mm) - 1)
    if (not np.array_equal(body, grid.ids.ravel())
            or not np.array_equal(types, np.where(sizes == 8, 12, 13))
            or not np.array_equal(offsets, sizes.cumsum())):
        raise ValueError("Elmer VTU materials, cell types or offsets differ from the mesh")
    conn = load("Cells", "connectivity", int(offsets[-1]))
    if conn.min() < 0 or conn.max() >= count:
        raise ValueError("Invalid Elmer VTU connectivity")
    for corners in (3, 4):
        patch_ids = np.flatnonzero(sides == corners)
        if not len(patch_ids):
            continue
        expected = grid.xy_mm[[grid.patches[j] for j in patch_ids]] * .001
        cell_ends = offsets.reshape(grid.ids.shape)[:, patch_ids]
        points = xyz[conn[cell_ends[..., None] + np.arange(-2*corners, 0)]]
        points = points.reshape(len(grid.z_mm)-1, len(patch_ids), 2, corners, 3)
        heights = .001 * np.column_stack((grid.z_mm[:-1], grid.z_mm[1:]))
        if (not np.allclose(points[..., :2], expected[:, None], rtol=1e-12, atol=1e-14)
                or not np.allclose(points[..., 2], heights[:, None, :, None],
                                   rtol=1e-12, atol=1e-14)):
            raise ValueError("Elmer VTU cell coordinates differ from the mesh")

    if heat_only:
        if len(conn) != count or len(np.unique(conn)) != count:
            raise ValueError("Heat recovery needs unsmoothed elemental vertices. "
                             "Repeat the solve with the current Studio deck.")
        return xyz, conn, offsets, load("PointData", "joule heating e", count)

    def vector(name):
        real = load("PointData", name + " re e", count, 3)
        imag = load("PointData", name + " im e", count, 3)
        return real + 1j*imag

    return (xyz, conn, offsets, load("PointData", "w", count),
            vector("current density"), vector("magnetic flux density"))


def _quadrature(corners):
    """Trilinear brick and linear wedge shape functions, gradients and weights."""
    if corners == 4:
        signs = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                          [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]])
        for point in signs/np.sqrt(3.):
            factors = 1 + point*signs
            basis = factors.prod(axis=1)/8.
            yield basis, signs*basis[:, None]/factors, 1.
    else:
        gradient = np.array([[-1., -1.], [1., 0.], [0., 1.]])
        for u, v in ((1/6, 1/6), (1/6, 2/3), (2/3, 1/6)):
            face = np.array([1-u-v, u, v])
            for h in (-1/np.sqrt(3.), 1/np.sqrt(3.)):
                factors = np.array([(1-h)/2, (1+h)/2])
                basis = np.kron(factors, face)
                deriv = np.column_stack((np.kron(factors[:, None], gradient),
                                         np.r_[-face, face]/2))
                yield basis, deriv, 1/6


def _cuts(out, foil, coords, j):
    """Integrate J on the two radial cuts, positive azimuthal on both."""
    corners = coords.shape[1] // 2
    for a in range(corners):
        b = (a+1) % corners
        face = [a, b, b+corners, a+corners]
        for cut, (axis, sign) in enumerate(((1, 1.), (0, -1.))):
            mask = np.max(abs(coords[:, face, axis]), axis=1) < 1.e-11
            if not mask.any():
                continue
            r = coords[mask][:, face]
            area = np.linalg.norm(np.cross(r[:, 1]-r[:, 0], r[:, 3]-r[:, 0]), axis=1)
            normal = sign * j[mask][..., axis][:, face].mean(axis=1)
            np.add.at(out[cut], foil[mask], area[:, None] * normal)


def read_fields(folder, model, grid, drives, *, elemental=False):
    """Integrate the unit-drive VTUs, retaining cross terms for arbitrary phase.

    Each subsequent pair excitation supplies direct losses for comparison by
    the caller. Only the unit steps are needed to reconstruct J and B.
    """
    n, p = len(model.labels), len(model.names)
    drives = np.asarray(drives)
    if not n or not p or drives.ndim != 2 or not np.array_equal(drives[:, :p], np.eye(p)):
        raise ValueError("Elmer 3D fields require a leading unit-port basis")
    if not np.isfinite(model.sigma) or model.sigma <= 0:
        raise ValueError("Copper conductivity must be finite and positive")
    for port in range(p):
        path = Path(folder) / "mesh" / f"fields_t{port+1:04}.vtu"
        xyz, conn, end, w, j, b = _vtu(path, grid)
        if elemental and (len(xyz) != len(conn) or len(np.unique(conn)) != len(xyz)):
            raise ValueError("3D ring analysis needs independent field vertices per element.")
        if port == 0:
            points, connectivity, offsets, potential = xyz, conn, end, w
            current = np.empty((len(xyz), p, 3), complex)
            flux = np.empty_like(current)
        elif (not np.array_equal(xyz, points) or not np.array_equal(conn, connectivity)
              or not np.allclose(w, potential, rtol=1e-11, atol=1e-13)):
            raise ValueError("Elmer VTU nodes, connectivity or W changed between drives")
        current[:, port] = j
        flux[:, port] = b

    patch_ids = np.flatnonzero(grid.zones == 1)
    column = np.full(len(grid.patches), -1, dtype=int)
    column[patch_ids] = np.arange(len(patch_ids))
    size = (n, len(patch_ids))
    volumes = np.zeros(size)
    grams = np.zeros((*size, p, p), complex)
    j_avg = np.zeros((*size, p, 3), complex)
    b_avg = np.zeros_like(j_avg)
    cuts = np.zeros((2, n, p), complex)
    projected = np.zeros((n, p), complex)
    copper = grid.ids.ravel() <= n
    lengths = np.diff(offsets, prepend=0)
    for corners in (3, 4):
        use = np.flatnonzero(copper & (lengths == 2*corners))
        # Bound temporary arrays for large meshes and multiple windings.
        block = max(1, 8192 // p)
        for start in range(0, len(use), block):
            cells = use[start:start+block]
            foil = grid.ids.ravel()[cells] - 1
            patch = column[cells % len(grid.patches)]
            if np.any(patch < 0) or np.any(foil < 0):
                raise ValueError("Invalid Elmer 3D copper body placement")
            nodes = connectivity[offsets[cells, None] + np.arange(-2*corners, 0)]
            coords, jn, bn, wn = points[nodes], current[nodes], flux[nodes], potential[nodes]
            _cuts(cuts, foil, coords, jn)
            for basis, deriv, weight in _quadrature(corners):
                jac = deriv.T @ coords
                dv = weight * np.linalg.det(jac)
                if np.any(dv <= 0):
                    raise ValueError("Inverted or collapsed copper element in Elmer VTU")
                grad_w = np.linalg.solve(jac, (wn @ deriv)[..., None])[..., 0]
                jq = np.einsum("i,kipd->kpd", basis, jn)
                bq = np.einsum("i,kipd->kpd", basis, bn)
                power = jq.conj() @ jq.transpose(0, 2, 1)
                idx = (foil, patch)
                np.add.at(volumes, idx, dv)
                np.add.at(grams, idx, dv[:, None, None] * power)
                np.add.at(j_avg, idx, dv[:, None, None] * jq)
                np.add.at(b_avg, idx, dv[:, None, None] * bq)
                # W drops by one across a quarter. The projected current
                # already represents a whole turn, as does each cut current.
                proj = np.einsum("kpd,kd->kp", jq, grad_w)
                np.add.at(projected, foil, -dv[:, None] * proj)

    if not volumes.size or np.any(volumes <= 0):
        raise ValueError("Elmer VTU is missing copper column volumes")
    j_avg /= volumes[..., None, None]
    b_avg /= volumes[..., None, None]
    grams *= 4. / model.sigma
    if not all(np.isfinite(a).all() for a in (grams, cuts, projected, j_avg, b_avg)):
        raise ValueError("Non-finite integrated Elmer fields")
    return Fields3D(grams.sum(axis=1), cuts, projected, patch_ids, volumes*4.e9,
                    grams, j_avg, b_avg)
