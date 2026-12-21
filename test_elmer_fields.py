"""Independent field and VTU tests. No external Elmer installation required."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

from planar_magnetics_elmer import Grid
from planar_magnetics_elmer_fields import integrate, read_field


class TestFieldIntegrals(unittest.TestCase):
    def setUp(self):
        self.model = SimpleNamespace(labels=("L01",), names=("P1", "S1"), mu_r=7.,
                                     sigma=3., frequency_hz=1/(2*np.pi))
        # Three adjacent cells, one each of ferrite, copper and air.
        self.grid = Grid(np.arange(7)*.5, np.arange(3)*.5, np.array([[3, 1, 2]]))

    def test_closed_form_polynomial_and_phase(self):
        # A_phi = c r(1+z), Br = -c r, Bz = 2c(1+z). The r = 0 axis
        # must be integrable. Only 1 < r < 2 carries azimuthal current.
        c = np.array([1+2j, -1j])
        potentials = [a * self.grid.r * (1+self.grid.z[:, None]) for a in c]
        fields = integrate(self.model, self.grid, potentials, np.zeros((1, 2)))
        alpha = -3j * c
        np.testing.assert_allclose(fields.br[:, 0], -c[:, None] * [.5, 1.5, 2.5])
        np.testing.assert_allclose(fields.bz[:, 0], 3*c[:, None]*np.ones(3))
        np.testing.assert_allclose(fields.j[:, 0], alpha[:, None] * [0, 2.25, 0])
        np.testing.assert_allclose(fields.reconstructed[0], 2.25 * alpha)
        # Joule heat uses the volume integral of r²(1+z)², not its center value.
        volume = 2*np.pi * (16-1)/4 * 7/3
        np.testing.assert_allclose(fields.grams[0], np.outer(alpha.conj(), alpha) * volume/3)
        drive = np.array([1., 2j])
        power = .5 * (drive.conj() @ fields.grams[0] @ drive)
        self.assertAlmostEqual(power.real, .5 * abs(alpha @ drive)**2 * volume/3)
        self.assertAlmostEqual(power.imag, 0.)
        # Integrate |B|² over all three bodies, using their own permeability.
        r = np.arange(4, dtype=float)
        integral = np.diff(r**4/4 + 4*(7/3)*r**2/2) @ [1/7, 1., 1.]
        np.testing.assert_allclose(fields.energy_h, abs(c)**2 * integral * 2*np.pi/(4e-7*np.pi))

    def test_pure_voltage_term(self):
        # For zero potential and 1 < r < 2 the cut integral scales as ln(2).
        v = np.array([3-1j, -2+4j])
        fields = integrate(self.model, self.grid, np.zeros((2, 3, 7)), v[None, :])
        np.testing.assert_allclose(fields.j[:, 0, 1], 3*v/(2*np.pi*1.5))
        g = 3*np.log(2)/(2*np.pi)
        np.testing.assert_allclose(fields.reconstructed[0], g*v, rtol=2e-6)
        np.testing.assert_allclose(fields.grams[0], g*np.outer(v.conj(), v), rtol=2e-6)

    def test_invalid_input(self):
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            integrate(self.model, self.grid, np.zeros((2, 3, 5)), [[1., 1.]])
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            integrate(self.model, self.grid, np.zeros((2, 3, 7)), [[np.nan, 1.]])


class TestRawVTU(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        (self.path / "mesh").mkdir()
        self.filename = self.path / "mesh" / "fields_t0001.vtu"
        self.grid = Grid(np.arange(3)*.5, np.arange(3)*.5, np.array([[1]]))
        r, z = np.meshgrid(self.grid.r, self.grid.z)
        self.points = np.stack([r, z, np.zeros_like(r)], axis=-1)
        self.a = np.zeros((3, 3), complex)
        self.a[1, 1] = 2+3j

    def _save(self, big=False):
        payload = bytearray()
        order, header, size = ("BigEndian", "UInt64", 8) if big else ("LittleEndian", "UInt32", 4)

        def data(name, values, components=1):
            offset = len(payload)
            block = values.astype(">f8" if big else "<f8").tobytes()
            payload.extend(len(block).to_bytes(size, "big" if big else "little"))
            payload.extend(block)
            return (f'<DataArray type="Float64" Name="{name}" offset="{offset}" '
                    f'format="appended" NumberOfComponents="{components}"/>')

        doc = (f'<VTKFile type="UnstructuredGrid" byte_order="{order}" header_type="{header}">'
               '<UnstructuredGrid><Piece NumberOfPoints="9"><PointData>'
               f'{data("A re", self.a.real)}{data("a im", self.a.imag)}'
               f'</PointData><Points>{data("", self.points, 3)}</Points>'
               '</Piece></UnstructuredGrid><AppendedData encoding="raw">\n_')
        self.filename.write_bytes(doc.encode() + payload + b'\n</AppendedData>\n</VTKFile>\n')

    def test_complex_data_and_byte_order(self):
        for big in (False, True):
            with self.subTest(big=big):
                self._save(big)
                np.testing.assert_array_equal(read_field(self.path, self.grid), self.a)

    def test_reject_truncation_and_duplicate_files(self):
        self._save()
        self.filename.write_bytes(self.filename.read_bytes()[:-40])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            read_field(self.path, self.grid)
        (self.filename.parent / "fields_t0002.vtu").touch()
        with self.assertRaisesRegex(ValueError, "Expected one"):
            read_field(self.path, self.grid)

    def test_reject_overlapping_blocks(self):
        self._save()
        doc = self.filename.read_bytes().replace(b'offset="76"', b'offset="0"')
        self.filename.write_bytes(doc)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            read_field(self.path, self.grid)

    def test_reject_invalid_geometry_and_field(self):
        self.points[0, 1, 0] = 0.
        self._save()
        with self.assertRaisesRegex(ValueError, "coordinates"):
            read_field(self.path, self.grid)
        self.points[0, 1, 0] = .5
        self.a[0, 1] = 1.
        self._save()
        with self.assertRaisesRegex(ValueError, "boundary"):
            read_field(self.path, self.grid)
        self.a[0, 1] = np.nan
        self._save()
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            read_field(self.path, self.grid)
