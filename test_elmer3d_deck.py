"""3D harmonic source, sector conversion and native output checks without Elmer."""
from dataclasses import replace
from pathlib import Path
import re
import tempfile
import unittest

import numpy as np

from planar_magnetics_elmer import Model
from planar_magnetics_elmer3d_deck import read_results, write_deck


def model():
    return Model(
        names=('P', 'S', 'T'), labels=('L01', 'L02', 'L03', 'L05', 'L06', 'L08'),
        ports=(0, 1, 0, 2, 1, 0), turns=(1, 1, 1, 1, 2, 1),
        frequency_hz=375000., temperature_c=25., sigma=5.68e7, mu_r=2100.,
        inner_mm=4.475, outer_mm=9.525, pole_mm=4., return_mm=10.1, shell_mm=11.6,
        foil_z_mm=((.5, .57), (.32, .39), (.1, .17), (-.08, -.01), (-.32, -.25),
                   (-.5, -.43)), window_mm=(-1.6, 1.6), extent_mm=(-3.6, 3.6),
        pole_gap_mm=(0., 0.), leg_gap_mm=(0., 0.))


class HarmonicDeck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.model = model()

    def deck(self, drives):
        write_deck(self.folder, self.model, drives)
        return (self.folder/'case.sif').read_text(encoding='ascii')

    def test_multistep_circuit_and_harmonic_outputs(self):
        final = np.array([1+2j, -2, -3j])
        deck = self.deck(np.column_stack([np.eye(3), final]))
        for text in ('Coordinate System = Cartesian 3D', 'WPotentialSolver', 'W = Real 1.0',
                     'W = Real 0.0', 'WhitneyAVHarmonicSolver', 'CircuitsAndDynamicsHarmonic',
                     'Linear System Direct Method = MUMPS', 'Linear System Refactorize = Logical False',
                     'Calculate harmonic peak power = False', 'Separate Magnetic Energy = True',
                     'Steady State Min Iterations = 4', 'Steady State Max Iterations = 4',
                     'Electric Conductivity = 56800000.0', 'Relative Permeability = 2100.0',
                     f'Angular Frequency = {2*np.pi*self.model.frequency_hz}',
                     'amp4 Im = Variable Time\n    Real\n    1 0\n    2 0\n    3 0\n    4 -3',
                     'amp5 Re = Variable Time\n    Real\n    1 0\n    2 1\n    3 0\n    4 -2'):
            self.assertIn(text, deck)
        self.assertEqual(deck.count('A re {e} = Real 0'), 3)
        self.assertEqual(deck.count('Coil Type = String massive'), 6)
        self.assertEqual(re.findall(r'C\.1\.source\.(\d+) =', deck), ['1', '2', '4', '5'])
        # Three branches in parallel with a circulating component. Two S turns in series.
        b = np.zeros((6, 12))
        for r, c, value in re.findall(r'C\.1\.B\((\d+),(\d+)\) = (-?\d+)', deck):
            b[int(r), int(c)] = int(value)
        currents = [2j, -2, -1, -3j, -2, 2]
        voltages = [3+1j, 4, 3+1j, 5, 6, 3+1j]
        np.testing.assert_allclose(b @ (currents+voltages), [1+2j, -2, 0, -3j, -2, 0])
        self.assertEqual(np.linalg.matrix_rank(b), len(currents))

    def test_single_winding_one_step(self):
        self.model = replace(self.model, names=('P',), ports=(0,), turns=(1,),
                             labels=('L02',), foil_z_mm=((.05, .12),))
        deck = self.deck([[-2j]])
        self.assertRegex(deck, r'amp1 Re = Real -?0\.0')
        self.assertIn('amp1 Im = Real -2.0', deck)
        self.assertIn('Steady State Max Iterations = 1', deck)
        self.assertNotIn('Variable Time', deck)
        self.assertIn('Body 3\n  Target Bodies(1) = 3\n  Equation = 1\n  Material = 3', deck)

    def test_reject_invalid_drive_or_material(self):
        for bad in ([1., 0., 0.], [[1]], np.empty((3, 0)), [[1], [np.nan], [0]]):
            with self.assertRaises(ValueError):
                self.deck(bad)
        self.model = replace(self.model, mu_r=np.inf)
        with self.assertRaises(ValueError):
            self.deck(np.eye(3))

    def data(self):
        # Two parallel branches driven at 1 A then -2j A. Sector voltages in V,
        # Joule loss in W, magnetic energy in J. Deliberately shuffle labels and IDs.
        self.model = replace(self.model, names=('P',), ports=(0, 0), turns=(1, 1),
                             frequency_hz=5e6/np.pi, labels=('L02', 'L04'),
                             foil_z_mm=((.05, .12), (-.12, -.05)))
        self.drive = np.array([[1., -2j]])
        labels = ['time', 'joule loss', 'magnetic field energy']
        labels.extend(f'{key}_component({i}) {part}' for key in 'iv'
                      for i in (1, 2) for part in ('re', 'im'))
        names = ''.join(f'{i}: res: {name}\n' for i, name in reversed(list(enumerate(labels, 1))))
        values = ('1 .005 1e-9 .6 .25 .4 -.25 .01 .02 .01 .02\n'
                  '2 .020 4e-9 .5 -1.2 -.5 -.8 .04 -.02 .04 -.02\n')
        log = ('MAIN:  Steady state iteration:   1\n'
               'MagnetoDynamicsCalcFields: Body 2 :   2.0E-3\n'
               'MagnetoDynamicsCalcFields: Body 1 :   3.0E-3\n'
               'MAIN:  Steady state iteration:   2\n'
               'MagnetoDynamicsCalcFields: Body 1 :   1.2D-2\n'
               'MagnetoDynamicsCalcFields: Body 2 :   8.0E-3\n'
               'ELMER SOLVER FINISHED AT: 12:00:00\n')
        last = '!body_id h1 h2 joule\n1 0 0 0.012000001\n2 0 0 0.007999999\n'
        for name, text in (('scalars.dat.names', names), ('scalars.dat', values),
                           ('solver.log', log), ('loss.dat', last)):
            (self.folder/name).write_text(text, encoding='ascii')

    def test_quadrant_reduction_and_last_step_precision(self):
        self.data()
        i, v, q, energy = read_results(self.folder, self.model, self.drive)
        np.testing.assert_allclose(i, [[.6+.25j, .5-1.2j], [.4-.25j, -.5-.8j]])
        np.testing.assert_allclose(v, [[.04+.08j, .16-.08j]]*2)
        np.testing.assert_allclose(q, [[12, 48.000004], [8, 31.999996]], rtol=1e-12)
        np.testing.assert_allclose(energy, [4e-9, 16e-9])
        iv = (i.conj()*v).sum(axis=0)
        np.testing.assert_allclose(q.sum(axis=0), 500*iv.real)
        np.testing.assert_allclose(energy, iv.imag/(4*np.pi*self.model.frequency_hz))

    def test_refuse_ambiguous_incomplete_or_inconsistent_output(self):
        for name, before, bad in [
                ('scalars.dat.names', '1: res: time', '2: res: time'),
                ('scalars.dat.names', 'v_component(2)', 'v_component(1)'),
                ('scalars.dat.names', 'magnetic field energy', 'electric field energy'),
                ('scalars.dat', '1e-9', 'nan'), ('scalars.dat', '1e-9', '-1e-9'),
                ('scalars.dat', '2 .020', '3 .020'), ('scalars.dat', '.005', '.006'),
                ('scalars.dat', '.6 .25', '.5 .25'), ('scalars.dat', '.02 .01', '.02 .03'),
                ('solver.log', 'FINISHED', 'ABORTED'), ('solver.log', 'MAIN:', 'ERROR::'),
                ('solver.log', 'Body 2', 'Body 1'), ('solver.log', '2.0E-3', 'nan'),
                ('solver.log', 'iteration:   2', 'iteration:   1'),
                ('loss.dat', '0.012000001', '0.012001'), ('loss.dat', '2 0 0', '1 0 0')]:
            with self.subTest(name=name, before=before, bad=bad):
                self.data()
                path = self.folder/name
                text = path.read_text(encoding='ascii')
                self.assertIn(before, text)
                path.write_text(text.replace(before, bad), encoding='ascii')
                with self.assertRaises(ValueError):
                    read_results(self.folder, self.model, self.drive)


if __name__ == '__main__':
    unittest.main()
