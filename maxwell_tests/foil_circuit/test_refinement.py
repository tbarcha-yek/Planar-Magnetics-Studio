"""Offline CPython tests for script 10. Run python test_refinement.py beside 02, 09 and 10."""
import math
import runpy
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent
DESIGN = 'Foils_188a98455a86'
LABELS = ['L%02d' % n for n in range(1, 12)]
COPPER = ['Foil_' + label for label in LABELS]
FACES = [10, 11, 110, 111]
TOTAL_MW = 3.211801594


def face(args):
    data = dict(zip(args[1::2], args[2::2]))
    layer = COPPER.index(data['BodyName:=']) + 1
    x, y, z = [float(data[c + 'Position:='].rstrip('mm')) for c in 'XYZ']
    height = z - (11 - layer) * .197
    if 4.475 < math.hypot(x, y) < 9.525:
        for side in (0, 1):
            if abs(height - .070 * side) < 1.e-7:
                return 10 * layer + side
    raise ValueError('Off the broad face')


class Project:
    def __init__(self):
        p, d, ed = self.p, self.d, self.ed = Mock(), Mock(), Mock()
        p.GetActiveDesign.return_value = p.SetActiveDesign.return_value = d
        p.GetTopDesignList.return_value = [DESIGN, 'Foil_Circuit']
        d.GetName.return_value = DESIGN
        d.GetDesignType.return_value = 'Maxwell 3D'
        d.GetSolutionType.return_value = 'AC Magnetic'
        d.SetActiveEditor.return_value = ed
        ed.GetModelUnits.return_value = 'mm'
        ed.GetActiveCoordinateSystem.return_value = 'Global'
        ed.GetObjectsInGroup.side_effect = {
            'Solids': COPPER + ['PCB', 'Region', 'CORE_TOP', 'CORE_BOT'],
            'Sheets': ['Section_' + label for label in LABELS]}.__getitem__
        ed.GetObjectsByMaterial.side_effect = {'PM_COPPER': COPPER}.__getitem__
        ed.GetFaceIDs.side_effect = lambda name: (
            [200 + int(name[-2:])] if name.startswith('Section_') else
            [10 * (COPPER.index(name) + 1) + i for i in range(4)])
        ed.GetFaceByPosition.side_effect = face
        ed.ExportModelImageToFile.side_effect = lambda path, *args: Path(path).write_bytes(b'image')

        self.setup, boundary, self.mesh, self.report, self.fields = [Mock() for _ in range(5)]
        d.GetModule.side_effect = dict(
            AnalysisSetup=self.setup, BoundarySetup=boundary, MeshSetup=self.mesh,
            ReportSetup=self.report, FieldsReporter=self.fields).__getitem__
        self.setup.GetSetups.return_value = ['Setup1']
        boundary.GetExcitations.return_value = [
            s for label in LABELS for s in ('Source_' + label, 'Winding Group')]
        boundary.GetDisplacementCurrent.return_value = boundary.GetCoreLossEffect.return_value = False
        boundary.GetEddyEffect.side_effect = COPPER.__contains__
        analysis, excitations, self.node = Mock(), Mock(), Mock()
        d.GetChildObject.side_effect = {'Analysis': analysis, 'Excitations': excitations}.__getitem__
        analysis.GetChildObject.side_effect = {'Setup1': self.node}.__getitem__
        port = excitations.GetChildObject.return_value
        port.GetPropNames.return_value = ['WindingType']
        port.GetPropValue.return_value = 'External'
        props = dict(LossAdaptiveCtrl='0', PercentError=.5, Frequency='500000Hz', MaximumPasses=16)
        self.node.GetPropNames.side_effect = lambda: list(props)
        self.node.GetPropValue.side_effect = props.__getitem__
        self.node.SetPropValue.side_effect = props.__setitem__
        row = self.row = Mock()
        row.GetSweepValues.return_value = [500000.]
        row.GetRealDataValues.return_value = [TOTAL_MW / 1000.]
        row.IsDataComplex.return_value = False
        self.report.GetAvailableReportTypes.return_value = ['AC Magnetic']
        self.report.GetAvailableSolutions.return_value = ['Setup1 : LastAdaptive']
        self.report.GetAllCategories.return_value = ['Loss']
        self.report.GetAllQuantities.return_value = ['SolidLoss']
        self.report.GetSolutionDataPerVariation.return_value = [row]

        operations, plots = {}, []
        self.mesh.GetOperationNames.side_effect = lambda kind: list(operations) if 'Skin' in kind else []
        self.mesh.AssignSkinDepthOp.side_effect = lambda a: operations.update(
            {a[0][5:]: a[a.index('Faces:=') + 1]})
        self.mesh.GetAssignment.side_effect = operations.__getitem__
        self.fields.GetMeshPlotNames.return_value = plots
        self.fields.CreateFieldPlot.side_effect = lambda a, kind: plots.append(a[0][5:])
        self.fields.ExportFieldPlot.side_effect = lambda name, opt, path: Path(path).write_bytes(b'plot')
        d.GenerateMesh.return_value = 0
        d.Analyze.return_value = None
        d.ExportMeshStats.side_effect = lambda setup, var, path, flag: Path(path).write_bytes(b'mesh')

    def open(self, path):
        file = Path(path)
        file.write_bytes(b'project')
        self.p.GetName.return_value = file.stem
        self.p.GetPath.return_value = str(file.parent)


class Refinement(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for script in ('02_read_foil_results_retry.py', '09_check_foil_diffusion.py'):
            shutil.copy(HERE / script, self.root)
        self.source, self.copy = Project(), Project()
        self.source.open(self.root / 'Original.aedt')
        self.copy.report.GetSolutionDataPerVariation.side_effect = (
            lambda *args: [self.copy.row] if self.copy.d.Analyze.called else [])
        self.desktop = Mock()
        self.desktop.GetActiveProject.return_value = self.source.p
        self.source.p.SaveProjectArchive.side_effect = self.archive
        self.desktop.RestoreProjectArchive.side_effect = self.restore
        self.desktop.SetActiveProject.side_effect = self.activate
        self.readers = []

    def archive(self, path, *args):
        self.assertEqual(args, (True, False, [], ''))
        Path(path).write_bytes(b'archive')

    def restore(self, path, new, *args):
        self.assertEqual(args, (False, True))
        self.assertEqual(Path(path).read_bytes(), b'archive')
        self.assertFalse(Path(new).exists())
        self.copy.open(new)
        self.desktop.GetActiveProject.return_value = self.copy.p

    def activate(self, name):
        project = {p.GetName(): p for p in [self.source.p, self.copy.p]}[name]
        self.desktop.GetActiveProject.return_value = project
        return project

    def execute(self, **options):
        load = runpy.run_path
        run = load(str(HERE / '10_refine_foil_thickness.py'))['run']
        run.__globals__.update(options)

        def helper(path, *args, **kwargs):
            module = load(path, *args, **kwargs)
            code = Path(path).name[:2]

            def export(desktop, root):
                self.assertIs(desktop.GetActiveProject(), self.copy.p)
                self.copy.d.Analyze.assert_called_once_with('Setup1')
                self.assertNotEqual(Path(root), self.root)
                self.readers.append(code)
                if code == getattr(self, 'broken_reader', ''):
                    raise RuntimeError('synthetic reader failure')
                out = Path(root) / {'02': 'foil_measurements.csv', '09': 'diffusion_check.txt'}[code]
                if code == '02':
                    rows = [module['HEADER']]
                    for n in range(1, 12):
                        rows.append('%s,500000,%d,0,%.15g,%.15g,%.15g' % (
                            module['CASE']['case_id'], n, (n % 2) / 3., TOTAL_MW / 11., TOTAL_MW))
                    out.write_text('\n'.join(rows) + '\n')
                else:
                    out.write_text('mock diffusion check\n')
                return str(out)

            module['run'] = export  # Keep the actual verification and SolidLoss code.
            return module

        with patch('runpy.run_path', side_effect=helper):
            return run(self.desktop, str(self.root))

    def tearDown(self):
        s = self.source
        for method in (s.p.Save, s.p.SaveAs, s.node.SetPropValue, s.mesh.AssignSkinDepthOp,
                       s.d.GenerateMesh, s.d.Analyze, s.fields.CreateFieldPlot,
                       s.setup.EditSetup, self.copy.setup.EditSetup):
            method.assert_not_called()
        self.assertEqual((self.root / 'Original.aedt').read_bytes(), b'project')

    def test_default(self):
        folder = Path(self.execute())
        c = self.copy
        self.source.p.SaveProjectArchive.assert_called_once()
        self.source.row.GetRealDataValues.assert_called_with('SolidLoss', True)
        c.node.SetPropValue.assert_not_called()
        c.mesh.AssignSkinDepthOp.assert_called_once()
        args, = c.mesh.AssignSkinDepthOp.call_args.args
        self.assertCountEqual(args[args.index('Faces:=') + 1], FACES)
        self.assertEqual(args[args.index('SkinDepth:=') + 1], '0.035mm')
        self.assertEqual(int(args[args.index('NumLayers:=') + 1]), 3)
        self.assertEqual(args[args.index('SurfTriMaxLength:=') + 1], '3.81mm')
        self.assertFalse(args[args.index('RestrictElem:=') + 1])
        c.d.GenerateMesh.assert_called_once_with(['Setup1'])
        c.d.Analyze.assert_called_once_with('Setup1')
        self.assertTrue(c.p.Save.called)
        for file in ('source.ms', 'initial.ms', 'final.ms', 'PM10_XZ.aedtplt', 'PM10_Sections.aedtplt',
                     'PM10_XZ_front.png', 'PM10_XZ_right.png', 'experiment.txt'):
            self.assertTrue((folder / file).is_file(), file)
        self.assertEqual(self.readers, ['02', '09'])
        plot = c.fields.CreateFieldPlot.call_args_list[0].args[0]
        self.assertEqual(plot[plot.index('PlotGeomInfo:=') + 1], [1,'Surface','CutPlane',1,'Global:XZ'])
        self.assertEqual(plot[plot.index('FilterBoxes:=') + 1], [2,'Foil_L01','Foil_L11'])

    def test_plot_failure_does_not_block_exports(self):
        self.copy.fields.CreateFieldPlot.side_effect = RuntimeError('plot unavailable')
        folder = self.execute()
        self.assertIn('clip at y=0', (Path(folder) / 'experiment.txt').read_text())
        self.assertEqual(self.readers, ['02', '09'])

    def test_09_runs_even_if_02_fails(self):
        self.broken_reader = '02'
        with self.assertRaisesRegex(ValueError, 'Check logs for 02'):
            self.execute()
        self.assertEqual(self.readers, ['02', '09'])

    def test_thickness_preserves_nonzero_control(self):
        for project in (self.source, self.copy):
            project.node.SetPropValue.side_effect('LossAdaptiveCtrl', '0.7')
        folder = self.execute()
        self.assertIn('Final  LossAdaptiveCtrl=0.7', (Path(folder) / 'experiment.txt').read_text())
        self.copy.node.SetPropValue.assert_not_called()

    def test_hidden_control_does_not_block_thickness(self):
        for project in (self.source, self.copy):
            project.node.GetPropNames.side_effect = lambda: ['PercentError']
        folder = self.execute()
        self.assertIn('LossAdaptiveCtrl=UNKNOWN', (Path(folder) / 'experiment.txt').read_text())
        self.copy.node.SetPropValue.assert_not_called()

    def test_duplicate_face(self):
        self.copy.ed.GetFaceByPosition.side_effect = lambda args: FACES[0]
        self.stopped('uniquely identify')
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()

    def test_saved_setting_hints(self):
        read = runpy.run_path(str(HERE / '10_refine_foil_thickness.py'))['stored_control']
        f = self.root / 'testfile'
        f.write_bytes(b"\tLossAdaptiveCtrl='0.5'\r\n")
        self.assertEqual(read(f, Mock()), .5)
        f.write_bytes(b"LossAdaptiveCtrl=0\nLossAdaptiveCtrl=1")
        self.assertIsNone(read(f, Mock()))

    def test_mesh_only(self):
        self.execute(MESH_ONLY=True)
        self.copy.d.GenerateMesh.assert_called_once_with(['Setup1'])
        self.copy.d.Analyze.assert_not_called()
        self.assertEqual(self.readers, [])

    def test_loss_control(self):
        self.execute(MODE='LOSS_CONTROL')
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()
        self.copy.node.SetPropValue.assert_called_once()
        name, value = self.copy.node.SetPropValue.call_args.args
        self.assertEqual((name, float(value)), ('LossAdaptiveCtrl', .5))
        self.assertEqual(self.readers, ['02', '09'])

    def stopped(self, reason, **options):
        with self.assertRaisesRegex((ValueError, RuntimeError), reason):
            self.execute(**options)
        self.copy.d.Analyze.assert_not_called()
        self.assertEqual(self.readers, [])

    def test_wrong_project_after_restore(self):
        self.desktop.SetActiveProject.side_effect = lambda name: self.activate('Original')
        self.stopped('Active project does not match')
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()

    def test_unsolved_source(self):
        self.source.report.GetSolutionDataPerVariation.return_value = []
        self.stopped('Missing solved SolidLoss')
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_wrong_baseline(self):
        self.source.row.GetRealDataValues.return_value = [.003083651144]
        self.stopped('Expected refined pass 16')
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_cannot_stack_runs(self):
        self.source.open(self.root / 'PM10_previous.aedt')
        self.stopped('Do not stack')
        self.source.p.SaveProjectArchive.assert_not_called()

    def test_loss_property_hidden(self):
        for project in (self.source, self.copy):
            project.node.GetPropNames.side_effect = lambda: ['PercentError']
        self.stopped('hidden|not exposed|Beta Options', MODE='LOSS_CONTROL')
        self.copy.node.SetPropValue.assert_not_called()

    def test_loss_property_ignored(self):
        self.copy.node.SetPropValue.side_effect = lambda name, value: None
        self.stopped('LossAdaptiveCtrl readback failed', MODE='LOSS_CONTROL')
        self.copy.node.SetPropValue.assert_called_once()

    def test_collateral_setup_change(self):
        write = self.copy.node.SetPropValue.side_effect

        def change_both(name, value):
            write(name, value)
            write('PercentError', 1.)

        self.copy.node.SetPropValue.side_effect = change_both
        self.stopped('changed or lost property percenterror', MODE='LOSS_CONTROL')
        self.copy.d.GenerateMesh.assert_not_called()

    def test_conflicting_skin_operation(self):
        self.copy.mesh.GetOperationNames.side_effect = lambda kind: ['OldSeed']
        self.copy.mesh.GetAssignment.side_effect = lambda name: [FACES[0]]
        self.stopped('Existing skin-depth seed')
        self.copy.mesh.AssignSkinDepthOp.assert_not_called()

    def test_wrong_faces_reported(self):
        self.copy.mesh.GetAssignment.side_effect = lambda name: FACES[:-1] + [112]
        self.stopped('face readback mismatch')
        self.copy.d.GenerateMesh.assert_not_called()

    def test_mesh_refused(self):
        self.copy.d.GenerateMesh.return_value = 1
        self.stopped('GenerateMesh failed')
        self.copy.d.GenerateMesh.assert_called_once()

    def test_failed_solve_skips_readers(self):
        self.copy.d.Analyze.return_value = 1
        with self.assertRaisesRegex(ValueError, 'Analyze failed'):
            self.execute()
        self.assertEqual(self.readers, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
