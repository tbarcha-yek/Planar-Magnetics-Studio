"""Reconstruct harmonic axisymmetric fields on Studio's quadratic Elmer grid.

Coordinates are in metres, phasors follow exp(+j omega t), and positive foil
current flows in the positive azimuthal direction. Center samples are for the
plots only. Currents, losses and magnetic energies use 4 x 4 Gauss integration
within each 409 element, with the full cylindrical volume factor where needed.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import numpy as np

from planar_magnetics_elmer import Fields


def read_field(path, grid):
    """Read one double-precision, raw appended VTU from a serial Elmer run.

    The mesh writer emits nodes in increasing r, then increasing z. Verify the
    actual coordinates before indexing field values by that ordering.
    """
    files = list((Path(path) / "mesh").glob("fields*.vtu"))
    if len(files) != 1:
        raise ValueError(f"Expected one Elmer VTU field file in {path}, found {len(files)}")
    shape = (len(grid.z), len(grid.r))
    count = shape[0] * shape[1]
    with files[0].open("rb") as stream:
        head = stream.read(65536)
        marker = re.search(rb"""<AppendedData\s+encoding=["']raw["']\s*>\s*_""", head)
        if not marker:
            raise ValueError("Expected an Elmer VTU with raw appended binary data")
        try:
            root = ET.fromstring(head[:marker.start()] + b"</VTKFile>")
        except ET.ParseError as exc:
            raise ValueError("Invalid Elmer VTU header") from exc
        order = {"LittleEndian": "<", "BigEndian": ">"}.get(root.get("byte_order"))
        size = {"UInt32": 4, "UInt64": 8}.get(root.get("header_type", "UInt32"))
        pieces = root.findall("./UnstructuredGrid/Piece")
        if not order or not size or root.get("compressor") or len(pieces) != 1:
            raise ValueError("Expected an uncompressed, single-piece Elmer VTU")
        piece = pieces[0]
        if int(piece.get("NumberOfPoints", "-1")) != count:
            raise ValueError("Elmer VTU node count differs from the generated grid")
        end = stream.seek(0, 2)
        stream.seek(max(0, end - 256))
        trailer = re.search(rb"</AppendedData>\s*</VTKFile>\s*$", stream.read())
        if not trailer:
            raise ValueError("Incomplete Elmer VTU field file")
        data_end = max(0, end - 256) + trailer.start()
        blocks = []

        def load(parent, name, components):
            matches = [node for node in piece.findall(parent + "/DataArray")
                       if not name or node.get("Name", "").strip().lower() == name]
            if len(matches) != 1:
                raise ValueError(f"Expected one Elmer VTU array for {name or parent}")
            node = matches[0]
            offset = int(node.get("offset", "-1"))
            nbytes = count * components * 8
            pos = marker.end() + offset
            if (node.get("type") != "Float64" or node.get("format") != "appended"
                    or int(node.get("NumberOfComponents", "1")) != components
                    or offset < 0 or pos + size + nbytes > data_end):
                raise ValueError(f"Invalid double-precision Elmer VTU array for {name or parent}")
            if any(pos < stop and start < pos + size + nbytes for start, stop in blocks):
                raise ValueError("Overlapping Elmer VTU data arrays")
            blocks.append((pos, pos + size + nbytes))
            stream.seek(pos)
            length = int.from_bytes(stream.read(size), "little" if order == "<" else "big")
            if length != nbytes:
                raise ValueError(f"Wrong length of Elmer VTU array for {name or parent}")
            values = np.frombuffer(stream.read(length), dtype=order + "f8")
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite Elmer VTU values in {name or parent}")
            return values

        points = load("Points", "", 3).reshape(*shape, 3)
        if not (np.allclose(points[:, :, 0], grid.r, rtol=1e-12, atol=1e-14)
                and np.allclose(points[:, :, 1], grid.z[:, None], rtol=1e-12, atol=1e-14)
                and np.all(points[:, :, 2] == 0.)):
            raise ValueError("Elmer VTU coordinates or ordering differ from the generated mesh")
        del points
        field = np.empty(shape, dtype=complex)
        field.real = load("PointData", "a re", 1).reshape(shape)
        field.imag = load("PointData", "a im", 1).reshape(shape)
    if np.any(field[[0, -1], :]) or np.any(field[:, [0, -1]]):
        raise ValueError("Elmer A is nonzero on the prescribed zero-potential boundary")
    return field


def _basis(u):
    """Quadratic Lagrange values and derivatives on the unit interval."""
    return (np.array([2*u*u - 3*u + 1, 4*u*(1 - u), 2*u*u - u]),
            np.array([4*u - 3, 4 - 8*u, 4*u - 1]))


def _quadrature():
    nodes, weights = np.polynomial.legendre.leggauss(4)
    rule = list(zip((1 + nodes) / 2, weights / 2))
    for u, wu in rule:
        a, da = _basis(u)
        for v, wv in rule:
            b, db = _basis(v)
            yield u, wu*wv, np.kron(b, a), np.kron(b, da), np.kron(db, a)


def integrate(model, grid, potentials, voltages):
    """Build the complex per-foil loss forms from independent unit-port drives.

    For any peak port phasor vector x, foil k dissipates xᴴ grams[k] x / 2 W.
    The current integral uses a meridional cut (dr dz), while field energy
    and loss integrate over the volume of the revolved ring (2 pi r dr dz).
    """
    n, p = len(model.labels), len(model.names)
    r, z, ids = grid.r, grid.z, grid.ids
    voltages = np.asarray(voltages, dtype=complex)
    if (len(potentials) != p or voltages.shape != (n, p)
            or any(a.shape != (len(z), len(r)) for a in potentials)
            or (len(z), len(r)) != (2*ids.shape[0] + 1, 2*ids.shape[1] + 1)):
        raise ValueError("Incompatible Elmer mesh, potentials or voltage columns")
    if not np.isfinite(voltages).all() or any(not np.isfinite(a).all() for a in potentials):
        raise ValueError("Non-finite Elmer potential or voltage")
    if (not np.isfinite(r).all() or not np.isfinite(z).all()
            or np.any(np.diff(r) <= 0) or r[0] < 0 or np.any(np.diff(z) <= 0)
            or ids.min() < 1 or ids.max() > n + 2):
        raise ValueError("Invalid Elmer coordinates or material IDs")

    sigma = model.sigma
    jw = 2j*np.pi*model.frequency_hz
    shape = (p, *ids.shape)
    j_center = np.zeros(shape, complex)
    br_center = np.empty(shape, complex)
    bz_center = np.empty(shape, complex)
    grams = np.zeros((n, p, p), complex)
    reconstructed = np.zeros((n, p), complex)
    energy_h = np.zeros(p)
    rule = list(_quadrature())
    # Bound scratch storage regardless of mesh size or number of windings.
    block = max(1, 16384 // p)
    for start in range(0, ids.size, block):
        sl = slice(start, start + block)
        mat = ids.ravel()[sl]
        iz, ir = np.unravel_index(np.arange(start, start + len(mat)), ids.shape)
        iz *= 2
        ir *= 2
        dr = r[ir + 2] - r[ir]
        dz = z[iz + 2] - z[iz]
        inv_mu = 1 / (4e-7*np.pi*np.where(mat == n + 2, model.mu_r, 1.))
        cu = mat <= n
        k = mat[cu] - 1
        # Every column contains a separate unit-drive field. Endpoints,
        # midpoints, then endpoints in r, repeated in increasing z.
        values = np.empty((9, p, len(mat)), complex)
        for port, potential in enumerate(potentials):
            for m in range(9):
                values[m, port] = potential[iz + m//3, ir + m%3]
        center = values[4]
        rc = r[ir + 1]
        br_center.reshape(p, -1)[:, sl] = (values[1] - values[7]) / dz
        bz_center.reshape(p, -1)[:, sl] = (values[5] - values[3]) / dr + center / rc
        v = voltages[k].T
        block_j = j_center.reshape(p, -1)[:, sl]
        block_j[:, cu] = sigma * (v / (2*np.pi*rc[cu]) - jw*center[:, cu])

        for u, weight, basis, d_r, d_z in rule:
            radius = r[ir] + u*dr
            area = weight * dr * dz
            length = 2*np.pi*radius
            a = np.einsum("i,ijk->jk", basis, values)
            br = -np.einsum("i,ijk->jk", d_z, values) / dz
            bz = np.einsum("i,ijk->jk", d_r, values) / dr + a / radius
            energy_h += ((abs(br)**2 + abs(bz)**2) * (inv_mu * length * area)).sum(axis=1)
            if not len(k):
                continue
            j = sigma * (v / length[cu] - jw*a[:, cu])
            cut = j * area[cu]
            np.add.at(reconstructed, k, cut.T)
            weighted = cut * (length[cu] / sigma)
            for port in range(p):
                np.add.at(grams[:, port, :], k, (j[port].conj() * weighted).T)

    return Fields(j_center, br_center, bz_center, grams, reconstructed, energy_h)
