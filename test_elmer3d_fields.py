"""Manufactured brick and prism fields. No solver or VTU library required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np

from planar_magnetics_elmer3d_fields import read_fields


def _grid(wedges):
    # A square millimetre split into unequal layers through the thickness.
    return SimpleNamespace(
        xy_mm=np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]]),
        patches=((0, 1, 2), (0, 2, 3)) if wedges else ((0, 1, 2, 3),),
        z_mm=np.array([0., .25, 1.]),
        zones=np.ones(1 + wedges, int),
        ids=np.ones((2, 1 + wedges), int))


def _write(path, grid, scale=1., big=False, corrupt=None, heat=None, current=None):
    nodes = np.array([[x, y, z] for z in grid.z_mm for x, y in grid.xy_mm])
    nx = len(grid.xy_mm)
    cells = [[i + layer*nx for layer in (k, k+1) for i in patch]
             for k in range(len(grid.ids)) for patch in grid.patches]
    if heat is not None:
        # Discontinuous output has one value per corner, including at shared faces.
        nodes = nodes[np.concatenate(cells)]
        cells = np.split(np.arange(len(nodes)), np.cumsum([len(c) for c in cells])[:-1])
    x, y, z = nodes.T
    w = .5*(1. + x - y)
    j = current
    if j is None:
        j = np.column_stack((-np.ones_like(x), np.ones_like(y), 2*z-1)) * (1.e6 * scale)
    b = np.tile([1., 2., 3.], (len(nodes), 1)) * scale
    order = "big" if big else "little"
    width = 8 if big else 4
    data = bytearray()

    def array(name, values, integer=False):
        values = np.asarray(values)
        if name == corrupt:
            values = values.copy()
            values.flat[0] = 1000 if integer else np.nan
        dtype = (">" if big else "<") + ("i4" if integer else "f8")
        raw = values.astype(dtype).tobytes()
        offset = len(data)
        data.extend(len(raw).to_bytes(width, order))
        data.extend(raw)
        components = values.shape[1] if values.ndim == 2 else 1
        return (f'<DataArray type="{"Int32" if integer else "Float64"}" Name="{name}" '
                f'NumberOfComponents="{components}" format="appended" offset="{offset}"/>')

    header = f"""<VTKFile type="UnstructuredGrid" byte_order="{order.title()}Endian"
                          header_type="UInt{width*8}">
    <UnstructuredGrid><Piece NumberOfCells="{len(cells)}" NumberOfPoints="{len(nodes)}">
    <PointData>
    {array('joule heating e', heat) if heat is not None else ''}
    {array('w', w)}
    {array('current density re e', j.real)}
    {array('current density im e', j.imag)}
    {array('magnetic flux density re e', b.real)}
    {array('magnetic flux density im e', b.imag)}
    </PointData><CellData>{array('GeometryIds', grid.ids.ravel(), True)}</CellData>
    <Points>{array('', nodes*.001)}</Points>
    <Cells>{array('offsets', np.cumsum([len(c) for c in cells]), True)}
    {array('connectivity', np.concatenate(cells), True)}
    {array('types', [12 if len(c) == 8 else 13 for c in cells], True)}</Cells>
    </Piece></UnstructuredGrid><AppendedData encoding="raw">
    _"""
    path.write_bytes(header.encode() + data + b"\n</AppendedData>\n</VTKFile>\n")


class FieldTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/'mesh').mkdir()
        self.one = self.root/'mesh'/'fields_t0001.vtu'
        self.two = self.root/'mesh'/'fields_t0002.vtu'
        self.model = SimpleNamespace(labels=('L01',), names=('P', 'S'), sigma=4.e7)

    def test_manufactured_field(self):
        for wedges in (False, True):
            with self.subTest(wedges=wedges):
                g = _grid(wedges)
                _write(self.one, g)
                _write(self.two, g, scale=1j, big=True)
                f = read_fields(self.root, self.model, g, [[1, 0, 1], [0, 1, -2]])
                np.testing.assert_array_equal(f.patch_ids, np.arange(len(g.patches)))
                np.testing.assert_allclose(f.volumes_mm3, 4./len(g.patches))
                # Each cut and the volume projection carry 1 A per unit,
                # with a 90 degree phase shift in the second column.
                np.testing.assert_allclose(f.reconstructed, [[1., 1j]])
                np.testing.assert_allclose(f.cuts, [[[1., 1j]], [[1., 1j]]])
                np.testing.assert_allclose(f.j[0, 0, 0], [-1.e6, 1.e6, 0.], atol=1.e-8)
                np.testing.assert_allclose(f.b[0, 0, 1], [1j, 2j, 3j])
                # The thickness mean of Jz vanishes but its mean square
                # contributes 1/3. Both maps and foil integrals include it.
                r = 4.e-9 * 1.e12 * (2. + 1./3.) / self.model.sigma
                np.testing.assert_allclose(f.grams[0], r*np.array([[1, 1j], [-1j, 1]]))
                np.testing.assert_allclose(f.density([1., 1j]), 0., atol=1.e-15)
                drive = np.array([1.-2j, -3.+.2j])
                expected = 500. * r * abs(drive[0] + 1j*drive[1])**2
                np.testing.assert_allclose(f.density(drive), expected/4.)
                self.assertAlmostEqual((f.density(drive)*f.volumes_mm3).sum(), expected)
                with self.assertRaises(ValueError):
                    f.density([1.])
                with self.assertRaises(ValueError):
                    f.density([1., np.inf])

    def test_missing_or_wrong_basis(self):
        with self.assertRaisesRegex(ValueError, "unit-port"):
            read_fields(self.root, self.model, _grid(False), [[0, 1], [1, 0]])
        with self.assertRaises(FileNotFoundError):
            read_fields(self.root, self.model, _grid(False), np.eye(2))

    def test_corrupt_or_stale_vtu(self):
        grid = _grid(True)
        _write(self.one, grid)
        for name in ('current density im e', 'connectivity', 'offsets', 'GeometryIds'):
            with self.subTest(name=name):
                _write(self.two, grid, corrupt=name)
                with self.assertRaises(ValueError):
                    read_fields(self.root, self.model, grid, np.eye(2))
        self.two.write_bytes(self.one.read_bytes()[:-50])
        with self.assertRaisesRegex(ValueError, "complete"):
            read_fields(self.root, self.model, grid, np.eye(2))
        other = _grid(True)
        other.z_mm[1] += .01
        _write(self.two, other)
        with self.assertRaisesRegex(ValueError, "coordinates"):
            read_fields(self.root, self.model, grid, np.eye(2))


if __name__ == "__main__":
    unittest.main()
