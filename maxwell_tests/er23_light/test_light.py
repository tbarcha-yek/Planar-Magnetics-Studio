"""Offline audit of the extracted R1–R3 kit with synthetic Maxwell responses.

Run from this directory with python -m unittest -v test_light. The repository
provides the test double and original control for comparison only. The ZIP
itself must supply every runtime module. A licensed AEDT run is still needed
to verify interface availability, actual mesh coverage and physical results.
"""
import csv
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile


HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / 'er23_phase2b'
API = runpy.run_path(str(ORIGINAL / 'test_queue.py'))
arg = API['arg']
PROFILES = {'R1': (0.35, []), 'R2': (0.50, ['L04']), 'R3': (0.50, ['L03', 'L04'])}


def mm(s):
    if not s.endswith('mm'):
        raise ValueError('Expected millimeters')
    return float(s[:-2])


def capture(method):
    """Record even construction tools subsequently removed by Unite/Subtract."""
    def call(self, *args):
        self.commands.append((method, deepcopy(args)))
        return getattr(super(Design, self), method)(*args)
    return call


class Design(API['Design']):
    def __init__(self, project, name):
        super().__init__(project, name)
        self.commands = []
        self.length = self.depth = None

    CreateRegion = capture('CreateRegion')
    CreateRectangle = capture('CreateRectangle')
    CreatePolyline = capture('CreatePolyline')
    CreateCylinder = capture('CreateCylinder')
    SweepAlongVector = capture('SweepAlongVector')
    Subtract = capture('Subtract')
    Unite = capture('Unite')
    AssignWindingGroup = capture('AssignWindingGroup')
    AssignCoilTerminal = capture('AssignCoilTerminal')
    AddWindingTerminals = capture('AddWindingTerminals')
    SetEddyEffect = capture('SetEddyEffect')
    SetCoreLoss = capture('SetCoreLoss')
    AssignMatrix = capture('AssignMatrix')

    def AssignLengthOp(self, params):
        assert self.length is None
        self.length = deepcopy(params)
        return super().AssignLengthOp(params)

    def AssignSkinDepthOp(self, params):
        assert self.depth is None
        self.depth = deepcopy(params)
        return super().AssignSkinDepthOp(params)

    def GetFaceByPosition(self, params):
        if self.project.desktop.fault == 'wrong face' and arg(params, 'BodyName') == 'Foil_L04':
            return self.GetFaceIDs('Foil_L01')[0]
        return super().GetFaceByPosition(params)

    def GetAssignment(self, name):
        result = super().GetAssignment(name)
        if self.project.desktop.fault == name:
            return result[:-1] + [self.GetFaceIDs('Foil_L01')[0]]
        return result

    def GenerateMesh(self, names):
        assert list(names) == ['Setup1'] and not self.solved
        self.project.desktop.previews.append(self)
        return 1 if self.project.desktop.fault == 'mesh' else 0

    def ExportMeshStats(self, setup, variation, path, flag):
        assert setup == 'Setup1' and not variation and not flag
        Path(path).write_text('Synthetic mesh statistics\n')

    def Analyze(self, setup):
        self.project.desktop.attempts.append(self)
        if self.project.desktop.fault == 'solve':
            raise RuntimeError('Synthetic interrupted solve')
        return super().Analyze(setup)

    def series_resistance(self, index):
        return self.project.desktop.scale * super().series_resistance(index)


class Project(API['Project']):
    def InsertDesign(self, kind, name, solver, options):
        super().InsertDesign(kind, name, solver, options)
        self.design = Design(self, name)
        self.materials = []

    def AddMaterial(self, params):
        self.materials.append(deepcopy(params))
        return super().AddMaterial(params)


class Desktop(API['Desktop']):
    def __init__(self, folder):
        super().__init__(folder)
        self.fault = None
        self.previews = []
        self.attempts = []
        self.scale = 1.

    def NewProject(self):
        self.active = Project(self)
        self.projects.append(self.active)
        return self.active


def invoke(folder, launcher, desktop):
    api = types.ModuleType('ScriptEnv')
    def initialize(name):
        assert name == 'Ansoft.ElectronicsDesktop'
    api.Initialize = initialize
    with patch.dict(sys.modules, {'ScriptEnv': api}):
        runpy.run_path(str(folder / (launcher + '.py')), init_globals={'oDesktop': desktop},
                       run_name='__main__')


class LightKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_spec = runpy.run_path(str(ORIGINAL / 'engine.py'))['spec_for']('base', 'X01_FIX')
        base_model = runpy.run_path(str(ORIGINAL / 'maxwell.py'))['build_control']
        cls.control, _ = base_model(Desktop(HERE).NewProject(), cls.base_spec, lambda msg: None)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / 'R1 R2 R3 [offline]'
        with zipfile.ZipFile(HERE / 'PM_ER23_Light.zip') as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()), len({n.lower() for n in z.namelist()}))
            for n in z.namelist():
                self.assertTrue(n.startswith('ER23Light/') and '..' not in n and '\\' not in n)
                self.assertNotIn('/runs/', n)
                self.assertFalse(Path(n).name.startswith('test_'))
                self.assertIn(Path(n).suffix, ('.txt', '.md', '.py', '.json'))
            z.extractall(folder)
        self.root = folder / 'ER23Light'
        self.desktop = Desktop(self.root)
        self.out = self.root / 'runs'

    def tearDown(self):
        self.assertEqual(self.desktop.existing.saves, 0)
        self.assertIn(self.desktop.existing, self.desktop.projects)

    def launch(self, entry):
        invoke(self.root, entry, self.desktop)

    def table(self, profile, name='status'):
        with (self.out / profile / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    def check_model(self, design, profile):
        length, labels = PROFILES[profile]
        self.assertEqual(design.commands, self.control.commands)
        self.assertEqual(design.project.materials, self.control.project.materials)
        self.assertEqual(design.setup, self.control.setup)
        for name, expected in [('MinimumPasses', 12), ('MaximumPasses', 12),
                               ('Frequency', '500000Hz'), ('PercentRefinement', 15),
                               ('PercentError', .2), ('LossAdaptiveCtrl', '0')]:
            self.assertEqual(arg(design.setup['Setup1'], name), expected)
        spec = json.loads((design.project.path.parent / 'case.json').read_text())
        self.assertEqual(spec['profile'], profile)
        self.assertEqual(spec['job'], 'X01_FIX')
        self.assertEqual(spec['depth_labels'], labels)
        for key in ('case', 'drive', 'layers', 'labels', 'centers_mm', 'currents',
                    'temp_C', 'f_hz', 'passes', 'loss_weight'):
            self.assertEqual(spec[key], self.base_spec[key], key)
        self.assertEqual(spec['temp_C'], 100)
        self.assertEqual(arg(design.length, 'Objects'), ['Foil_' + v for v in spec['labels']])
        self.assertTrue(arg(design.length, 'RefineInside'))
        self.assertTrue(arg(design.length, 'ApplyToInitialMesh'))
        self.assertTrue(arg(design.length, 'RestrictLength'))
        self.assertAlmostEqual(mm(arg(design.length, 'MaxLength')), length)
        if not labels:
            self.assertIsNone(design.depth)
            return
        self.assertEqual(arg(design.depth, 'NumLayers'), 3)
        self.assertAlmostEqual(mm(arg(design.depth, 'SkinDepth')), .030)
        self.assertAlmostEqual(mm(arg(design.depth, 'SurfTriMaxLength')), .25)
        # Expected heights from X01 stack pitch and foil thickness, independently
        # of the builder's surface probes. There must be no repeated/extra faces.
        by_id = {v: k for k, v in design.face_ids.items()}
        selected = [by_id[v] for v in arg(design.depth, 'Faces')]
        expected = [('Foil_' + label, round((4.5 - int(label[1:])) * .197 + dz, 9))
                    for label in labels for dz in (-.035, .035)]
        self.assertCountEqual(selected, expected)

    def test_previews_never_solve(self):
        for profile in PROFILES:
            self.launch('PREVIEW_' + profile)
            design = self.desktop.previews[-1]
            self.assertEqual(design.project.path.parents[1], self.out / 'preview' / profile)
            self.check_model(design, profile)
            row = self.table('preview/' + profile)[0]
            self.assertEqual((row['action'], row['status']), ('PREVIEW', 'MESH_ONLY'))
            self.assertTrue((design.project.path.parent / 'initial.ms').is_file())
        self.assertEqual(len(self.desktop.previews), 3)
        self.assertFalse(self.desktop.attempts)

    def test_preview_failure_cannot_start_solver(self):
        self.desktop.fault = 'mesh'
        with self.assertRaises(RuntimeError):
            self.launch('PREVIEW_R2')
        self.assertFalse(self.desktop.attempts)
        self.assertEqual(self.table('preview/R2')[0]['status'], 'ERROR')

    def test_queue_lock_blocks_other_profiles(self):
        lock = runpy.run_path(str(self.root / 'shared' / 'storage.py'))['queue_lock']
        with lock(str(self.root / 'ER23Light.lock')):
            for entry in ('RUN_R1', 'PREVIEW_R3', 'COMPARE'):
                with self.assertRaises(RuntimeError):
                    self.launch(entry)
        self.assertFalse(self.desktop.previews or self.desktop.attempts)
        self.launch('RUN_R1')
        self.assertEqual(len(self.desktop.attempts), 1)

    def test_standalone_launchers_and_resume(self):
        for i, profile in enumerate(PROFILES, 1):
            with patch('time.time', lambda: 1800000000. + 125. * len(self.desktop.solves)):
                self.launch('RUN_' + profile)
            self.assertEqual(len(self.desktop.solves), i, self.desktop.messages[-4:])
            design = self.desktop.solves[-1]
            self.check_model(design, profile)
            self.assertEqual([r['status'] for r in self.table(profile)], ['READ'])
            self.assertEqual([r['job'] for r in self.table(profile)], ['X01_FIX'])
            self.assertEqual(float(self.table(profile)[0]['seconds']), 125.)
            self.assertEqual(self.table(profile, 'quality')[0]['seed_face_count'], str(2 * (i - 1)))
            self.assertEqual([int(r['pass']) for r in self.table(profile, 'convergence')], list(range(1, 13)))
            self.assertEqual(len(self.table(profile, 'matrices')), 9)
            self.assertEqual(len(self.table(profile, 'raw_matrix')), 64)
            self.assertEqual(len(self.table(profile, 'regions')), 8)
            rows = self.table(profile, 'losses')
            self.assertEqual([r['region'] for r in rows], self.base_spec['labels'] + ['P1', 'S1', 'Total'])
            expected = [.5 * (j + 1) * abs(complex(*a))**2 for j, a in enumerate(self.base_spec['currents'])]
            for row, value in zip(rows, expected + [sum(expected[:4]), sum(expected[4:]), sum(expected)]):
                self.assertAlmostEqual(float(row['Maxwell_mW']), value)
            with zipfile.ZipFile(self.out / profile / 'reports.zip') as z:
                self.assertIsNone(z.testzip())
                self.assertFalse(any(n.endswith('.aedt') for n in z.namelist()))
                self.assertEqual(list(csv.DictReader(io.StringIO(z.read('losses.csv').decode('utf-8-sig')))), rows)
            self.launch('RUN_' + profile)
            self.assertEqual(len(self.desktop.attempts), i)
            self.assertEqual(float(self.table(profile)[0]['seconds']), 125.)
        self.launch('COMPARE')
        for profile in PROFILES:
            self.assertEqual(float(self.table(profile)[0]['seconds']), 125.)
        self.assertEqual(self.desktop.projects, [self.desktop.existing])

    def test_reject_bad_surface_or_operation_readback(self):
        for profile, fault in [('R2', 'wrong face'), ('R3', 'RingDepth'), ('R1', 'FoilLength')]:
            with self.subTest(fault=fault):
                self.desktop.fault = fault
                with self.assertRaisesRegex((ValueError, RuntimeError), 'face|assignment|FoilLength'):
                    self.launch('RUN_' + profile)
                self.assertFalse(self.desktop.attempts)
                self.assertEqual(self.table(profile)[0]['status'], 'ERROR')

    def test_stop_then_recover_after_analyze_error(self):
        flag = self.root / 'STOP.txt'
        flag.touch()
        self.launch('RUN_R1')
        self.assertEqual(self.desktop.projects, [self.desktop.existing])
        flag.unlink()
        self.desktop.fault = 'solve'
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            self.launch('RUN_R1')
        self.assertEqual(len(self.desktop.attempts), 1)
        self.assertEqual(self.table('R1')[0]['status'], 'ERROR')
        self.desktop.fault = None
        self.launch('RUN_R1')
        self.assertEqual(len(self.desktop.attempts), 2)
        a, b = self.desktop.attempts
        self.assertNotEqual(a.project.path, b.project.path)
        self.assertTrue(a.project.path.is_file())
        self.assertEqual(self.table('R1')[0]['status'], 'READ')

    def test_changed_active_project(self):
        self.desktop.switch = True
        with self.assertRaises(ValueError):
            self.launch('RUN_R1')
        self.assertEqual(self.table('R1')[0]['status'], 'ERROR')
        self.assertEqual(len(self.desktop.solves), 1)
        self.assertIn(self.desktop.solves[0].project, self.desktop.projects)

    def test_resume_after_completed_solve_missing_read(self):
        self.launch('RUN_R3')
        project = self.desktop.solves[0].project
        (project.path.parent / 'result.json').unlink()
        with self.assertRaisesRegex(ValueError, 'READ_ACTIVE'):
            self.launch('RUN_R3')
        self.assertEqual(len(self.desktop.attempts), 1)
        self.assertNotEqual(self.table('R3')[0]['status'], 'READ')
        self.desktop.active = project
        self.desktop.projects.append(project)
        self.launch('READ_ACTIVE')
        self.assertEqual(self.table('R3')[0]['status'], 'READ')
        self.assertEqual(len(self.desktop.attempts), 1)

    def test_review_is_not_replaced_or_graded(self):
        self.launch('RUN_R2')
        self.desktop.bad_cut = True
        self.launch('RUN_R3')
        self.desktop.bad_cut = False
        self.launch('RUN_R3')
        self.launch('COMPARE')
        self.assertEqual(len(self.desktop.attempts), 2)
        self.assertEqual(self.table('R3')[0]['status'], 'REVIEW')
        self.assertFalse(self.table('R3', 'comparisons'))
        self.assertFalse(self.table('', 'comparison'))
        for row in self.table('R3', 'losses'):
            self.assertEqual(row['Elmer_screen_5pct'], '')
            self.assertEqual(row['Studio_screen_5pct'], '')

    def test_compare_out_of_order_without_original_report(self):
        self.desktop.scale = 1.02
        self.launch('RUN_R3')
        self.assertFalse(self.table('R3', 'comparisons'))
        self.desktop.scale = 1.
        self.launch('RUN_R1')
        self.launch('RUN_R2')
        self.launch('COMPARE')
        self.assertEqual(len(self.desktop.attempts), 3)
        rows = self.table('', 'comparison')
        self.assertEqual(len(rows), 20)
        self.assertEqual(rows, self.table('R3', 'comparisons'))
        self.assertEqual({(r['from_profile'], r['to_profile']) for r in rows}, {('R2', 'R3')})
        for r in rows:
            if r['unit'] == 'mW':
                self.assertAlmostEqual(float(r['signed_change_pct']), 2.)
                self.assertEqual(r['below_1pct'], 'False')
            if r['unit'] == 'uH':
                # Secondary reduction includes equal-voltage sharing. Only L11
                # is independent of resistance in this synthetic network.
                if r['metric'] == 'L11':
                    self.assertAlmostEqual(float(r['signed_change_pct']), 0.)
                self.assertEqual(r['below_1pct'], 'True')

    def test_frozen_excitation_tamper_blocks_build(self):
        path = self.root / 'shared' / 'excitation.json'
        data = json.loads(path.read_text())
        # Preserve the secondary turn sum but alter current sharing.
        data['X01'][4][0] += .01
        data['X01'][6][0] -= .01
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            self.launch('RUN_R3')
        self.assertEqual(self.desktop.projects, [self.desktop.existing])
        self.assertFalse(self.desktop.attempts)

    def test_active_read_does_not_save_or_solve(self):
        with self.assertRaises(ValueError):
            self.launch('READ_ACTIVE')
        self.launch('RUN_R2')
        project = self.desktop.solves[0].project
        self.desktop.active = project
        self.desktop.projects.append(project)
        count = project.saves
        self.launch('READ_ACTIVE')
        self.assertEqual(len(self.desktop.attempts), 1)
        self.assertEqual(project.saves, count)
        self.assertEqual(self.table('R2')[0]['status'], 'READ')
        self.assertIs(self.desktop.active, project)

    def test_preview_is_not_a_readable_solve(self):
        self.launch('RUN_R2')
        before = self.table('R2')
        self.launch('PREVIEW_R2')
        with self.assertRaises(ValueError):
            self.launch('READ_ACTIVE')
        self.assertEqual(self.table('R2'), before)
        self.assertEqual(len(self.desktop.attempts), 1)

    def test_locked_report_does_not_lose_result(self):
        target = self.out / 'R1' / 'losses.csv'
        summary = self.out / 'comparison.csv'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'locked')
        summary.write_bytes(b'locked')
        replace = os.replace

        def locked(src, dest):
            if Path(dest) in (target, summary):
                raise PermissionError('Synthetic report lock')
            return replace(src, dest)
        with patch.object(os, 'replace', locked):
            self.launch('RUN_R1')
            self.launch('COMPARE')
        self.assertEqual(target.read_bytes(), b'locked')
        self.assertEqual(summary.read_bytes(), b'locked')
        self.assertTrue(any('from_profile' in f.read_text() for f in self.out.glob('copy_*_comparison.csv')))
        self.assertEqual(self.table('R1')[0]['status'], 'READ')
        self.assertTrue(any('L04' in f.read_text() for f in target.parent.glob('copy_*_losses.csv')))
        self.launch('RUN_R1')
        self.assertEqual(len(self.desktop.attempts), 1)
        self.assertEqual(len(self.table('R1', 'losses')), 11)

    def test_optional_comparison_with_real_phase2b_report_format(self):
        # Exercise both actual archives. Mocked conductivity losses in the
        # original project are 25% larger, giving a known -20% change.
        with zipfile.ZipFile(ORIGINAL / 'PM_ER23_Phase2B.zip') as z:
            z.extractall(self.root.parent)
        old = self.root.parent / 'PM2B'
        desktop = Desktop(old)
        desktop.scale = 1.25
        desktop.stop = True
        invoke(old, 'RUN_ER23', desktop)
        report = self.out / 'base' / 'reports.zip'
        report.parent.mkdir(parents=True)
        frozen = (old / 'runs' / 'base' / 'reports.zip').read_bytes()
        report.write_bytes(frozen)
        self.launch('RUN_R1')
        rows = self.table('R1', 'mesh_changes')
        self.assertEqual(len(rows), 20)
        self.assertEqual({r['base_job'] for r in rows}, {'X01_FIX'})
        powers = [r for r in rows if r['unit'] == 'mW']
        self.assertEqual(len(powers), 11)
        for row in powers:
            self.assertAlmostEqual(float(row['refined_vs_base_pct']), -20.)
        self.assertEqual(frozen, report.read_bytes())
        with zipfile.ZipFile(report) as z:
            data = json.loads(z.read('X01_FIX.json'))
        data['spec']['currents'][4][0] += .01
        data['spec']['currents'][6][0] -= .01
        with zipfile.ZipFile(report, 'w') as z:
            z.writestr('X01_FIX.json', json.dumps(data))
        self.launch('COMPARE')
        self.assertFalse(self.table('R1', 'mesh_changes'))
        self.assertEqual(len(self.desktop.attempts), 1)


if __name__ == '__main__':
    unittest.main()
