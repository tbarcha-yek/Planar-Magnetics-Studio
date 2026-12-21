"""Shared ring geometry and Studio winding reduction. No Elmer installation needed."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, load_design
from planar_magnetics_elmer import Mesh
from planar_magnetics_elmer_deck import make_grid
from planar_magnetics_elmer_design import _Annulus, analytical, from_design
from planar_magnetics_studio import CORE_LIBRARY
from planar_magnetics_toolkit import Margins, derive


EXAMPLES = Path(__file__).resolve().parent / 'examples' / 'elmer'


def _model(design, **kwargs):
    settings = dict(frequency_hz=500_000., temperature_c=100.,
                    gap_mm=design.gap_mm, t_adh_um=design.adhesive_um)
    settings.update(kwargs)
    return from_design(design.geometry, design.plan, design.stack, design.core,
                       design.material, **settings)


class ElmerDesignTests(unittest.TestCase):
    def test_opposing_stack_and_blanks(self):
        for code, slots in [('X01', [1, 2, 3, 4, 5, 6, 7, 8]),
                            ('X02', [1, 2, 3, 4, 8, 9, 10, 11])]:
            with self.subTest(code=code):
                model = _model(load_design(EXAMPLES / (code + '.json')))
                self.assertEqual(model.names, ('P1', 'S1'))
                self.assertEqual(model.ports, (0, 0, 0, 0, 1, 1, 1, 1))
                self.assertEqual(model.turns, (1, 2, 3, 4, 1, 2, 1, 2))
                self.assertEqual(model.labels, tuple(f'L{k:02}' for k in slots))
                self.assertEqual(model.mu_r, 3000)
                self.assertAlmostEqual(model.sigma, 44130128.1, places=2)
                np.testing.assert_allclose([model.pole_mm, model.inner_mm, model.outer_mm,
                                            model.return_mm, model.shell_mm],
                                           [4., 4.475, 9.525, 10.1, 11.6])
                centres = ((slots[-1] + 1) / 2 - np.array(slots)) * .197
                np.testing.assert_allclose(model.foil_z_mm, centres[:, None] + [-.035, .035])

    def test_placement_gaps_and_implicit_turns(self):
        d = load_design(INDUCTOR)
        d.stack.layer_turns = None
        for core, gap in [(d.core, [-.16, .16]),
                          (CORE_LIBRARY['EIR 23 (ER 23/5/13 + I 23/2/13)'], [1.24, 1.56])]:
            with self.subTest(core=core.name):
                d.core = core
                d.geometry = derive(core, Margins())
                model = _model(d, t_adh_um=20, pcb_bottom_clearance_mm=.25)
                self.assertEqual(model.turns, (1, 1, 2, 2, 3, 3))
                self.assertAlmostEqual(model.foil_z_mm[-1][0] - model.window_mm[0], .25)
                np.testing.assert_allclose(model.pole_gap_mm, gap, atol=1e-12)
                self.assertAlmostEqual(model.leg_gap_mm[1] - model.leg_gap_mm[0], .02)

    def test_catalog_materials_on_elmer_cells(self):
        d = load_design(INDUCTOR)
        for name, core in CORE_LIBRARY.items():
            with self.subTest(core=name):
                d.core = core
                d.geometry = derive(core, Margins())
                model = _model(d, t_adh_um=20, pcb_bottom_clearance_mm=.1)
                # Independent Studio and Elmer material assignment, sampled on Elmer cells.
                grid = make_grid(model, Mesh())
                relative = _Annulus(model).permeability(grid.r[None, 1::2] * 1000,
                                                        grid.z[1::2, None] * 1000)
                np.testing.assert_array_equal(relative > 1, grid.ids == len(model.labels) + 2)

    def test_reject_invalid_design(self):
        d = load_design(INDUCTOR)
        for option in [dict(frequency_hz=0.), dict(temperature_c=float('nan')),
                       dict(pcb_bottom_clearance_mm=3.), dict(gap_mm=-.1)]:
            with self.subTest(option=option), self.assertRaises(ValueError):
                _model(d, **option)
        d.stack.layer_turns[0] = 2
        with self.assertRaises(ValueError):
            _model(d)

    @unittest.skipUnless(importlib.util.find_spec('scipy'), 'Studio field solve requires SciPy')
    def test_studio_fine_annular_reference(self):
        # Independent v7.30 Fine ring results at +1 A, -2 A peak (mW).
        cases = {
            'X01': [1.56541806, 1.63684187, 1.79551959, 2.13616519,
                    11.56183215, 3.78903185, 1.82614598, .28051592],
            'X02': [1.66933487, 1.74630869, 1.91482876, 2.17451065,
                    11.43275229, 3.87141407, 1.75511189, .33497039],
        }
        for code, expected in cases.items():
            with self.subTest(code=code):
                model = _model(load_design(EXAMPLES / (code + '.json')))
                result = analytical(model)
                drive = np.array([1., -2.])
                heat = 500 * (drive @ result.grams @ drive).real
                np.testing.assert_allclose(heat, expected, rtol=1e-5)
                np.testing.assert_allclose(result.impedance.T, result.impedance, rtol=1e-8)
                np.testing.assert_allclose(result.grams.sum(axis=0), result.impedance.real,
                                           rtol=1e-5, atol=1e-8)
                for pair in ([4, 6], [5, 7]):
                    np.testing.assert_allclose(result.currents[pair].sum(axis=0),
                                               [0., 1.], atol=1e-8)
