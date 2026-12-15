"""Independent electrical checks for the plated sheet contacts."""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design
import planar_magnetics_toolkit as pm


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Sheet solves require SciPy")
class SheetPortTests(unittest.TestCase):
    def test_bond_clipping_removes_exact_drilled_chords(self):
        from planar_magnetics_sheet_mesh import contact_fractions

        g = load_design(TRANSFORMER).geometry
        pitch = .117
        coords = np.arange(-17., 17., pitch)
        rot = 33.
        holes = [h for sign in (-1, 1)
                 for h in pm._site_barrels(g, rot+90+sign*pm.via_pitch_deg(g))]
        wx, wy = contact_fractions(g, rot, coords, pitch, -1)
        for weights, axis in ((wx, 1), (wy, 0)):
            self.assertGreaterEqual(weights.min(), 0.)
            self.assertLessEqual(weights.max(), 1.)
            chords = sum(2*np.sqrt(np.maximum(0., r*r-(coords-(x, y)[axis])**2))
                         for x, y, r in holes)
            np.testing.assert_allclose(pitch*(1.-weights).sum(axis=axis), chords, atol=1.e-13)

    def test_unresolved_angular_modes_and_adjacent_bores(self):
        from planar_magnetics_sheet_mesh import _contact_currents, _rim_streams

        # In a single-width path only mean transport is representable.
        mask = np.zeros((7, 7), bool)
        mask[3, 1:6] = True
        ids = np.full(mask.shape, -1, int)
        ids[3, [1, 5]] = [0, 1]
        holes = np.array([[1., 3., .25], [5., 3., .25]])
        _, _, flux = _contact_currents(mask, ids, 2, .001, np.arange(7), holes)
        self.assertEqual(flux.shape, (2, 3, 1))
        np.testing.assert_array_equal(flux[:, 0, 0], [1., -1.])
        # Two bores sharing a plaquette admit one common circulation.
        mask[:] = True
        ids[:] = -1
        ids[3, [3, 4]] = [0, 1]
        occupied = ids < 0
        cells = occupied[:-1, :-1] & occupied[:-1, 1:] & occupied[1:, :-1] & occupied[1:, 1:]
        loops = _rim_streams(mask, ids, 1, cells, 1., 1., individual=True)
        self.assertEqual(len(loops), 1)
        np.testing.assert_array_equal(loops[0][~cells], 1.)

    def test_rim_currents_from_crossing_bonds(self):
        from planar_magnetics_sheet_mesh import rim_injections, sheet_basis, sheet_pitch_mm

        g = load_design(TRANSFORMER).geometry
        foil = pm.CoilPlacement(0, "P1", 1, 33., 0.)
        pitch = sheet_pitch_mm(g, "fine")
        grid, jx, jy = sheet_basis(g, foil, pitch, chirality=-1, coupled=True, plated=True)
        moments = rim_injections(g, foil.rot_deg, pitch, -1)
        xy = np.stack(np.meshgrid(grid, grid), axis=-1)
        holes = [hole for sign in (1, -1)
                 for hole in pm._site_barrels(g, foil.rot_deg+90+sign*pm.via_pitch_deg(g))]
        self.assertEqual(moments.shape, (len(holes), 3, jx.shape[-1]))
        self.assertFalse(moments.flags.writeable)
        divergence = (jx-np.roll(jx, 1, axis=1) + jy-np.roll(jy, 1, axis=0)) * pitch/1000
        for hole, (x, y, radius) in enumerate(holes):
            delta = xy - [x, y]
            bore = np.sum(delta**2, axis=-1) <= radius**2
            divergence[bore] = 0.
            observed = np.zeros_like(moments[hole])
            for axis, j in ((1, jx), (0, jy)):
                neighbor = np.roll(bore, -1, axis)
                np.testing.assert_array_equal(j[bore & neighbor], 0.)
                hit = bore ^ neighbor
                sign = np.where(bore[hit], 1., -1.)
                # Solve for the outward intersection along the bond.
                outside = np.roll(delta, -1, axis)[hit]
                origin = np.where(bore[hit, None], delta[hit], outside)
                direction = (outside-delta[hit])*sign[:, None]/pitch
                dot = (origin*direction).sum(axis=1)
                length = np.sqrt(dot**2 + radius**2 - (origin**2).sum(axis=1))-dot
                at_rim = origin + length[:, None]*direction
                weights = np.column_stack((np.ones(len(sign)), np.sqrt(2.)*at_rim/radius))
                observed += weights.T @ (j[hit] * sign[:, None]*pitch/1000)
            np.testing.assert_allclose(observed, moments[hole], atol=1e-6)
        np.testing.assert_allclose(divergence, 0., atol=1e-6)

    def test_first_harmonic_columns_are_neutral_and_independent(self):
        from planar_magnetics_sheet_mesh import sheet_basis, sheet_pitch_mm, rim_injections

        base = load_design(TRANSFORMER).geometry
        foil = pm.CoilPlacement(0, "S1", 1, 0., 0.)
        for count in (1, 4):
            g = replace(base, vias_per_site=count)
            pitch = sheet_pitch_mm(g)
            opts = (g, foil, pitch)
            _, jx, jy = sheet_basis(*opts, coupled=True, plated=True)
            moments = rim_injections(g, 0., pitch)
            first, stop = 2*count-1, 6*count-1
            np.testing.assert_array_equal(moments[:, 0, first:], 0.)
            np.testing.assert_array_equal(moments[:, :, stop:], 0.)
            self.assertEqual(np.linalg.matrix_rank(moments[:, 1:, first:stop].reshape(4*count, -1)),
                             4*count)
            _, old_x, old_y = sheet_basis(*opts, coupled=True)
            energy = np.zeros((stop, stop))
            for j, old in ((jx, old_x), (jy, old_y)):
                np.testing.assert_allclose(j[..., :first], old[..., :first], rtol=1e-6, atol=1e-7)
                flat = j[..., :stop].astype(float).reshape(-1, stop) * pitch/1000
                energy += flat.T @ flat
            np.testing.assert_allclose(energy[:first, first:], 0., atol=1e-6)
            np.testing.assert_allclose(energy[first:, first:], np.eye(stop-first), atol=1e-6)


if __name__ == "__main__":
    unittest.main()
