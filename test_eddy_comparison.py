"""Check the bundled designs and publication of a complete three-file set."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import planar_magnetics_toolkit as pm
from benchmark_winding_field import ROOT, TRANSFORMER, load_design


class ComparisonExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(TRANSFORMER)

    def export(self, output, **options):
        d = self.design
        return pm.export_maxwell_eddy_comparison(
            output, d.geometry, d.plan, d.stack, prefix="pm_fwx_01", core=d.core,
            mat=d.material, material_grade="3C95_simple", gap_mm=d.gap_mm,
            t_adh_um=d.adhesive_um, f_hz=500e3, temp_C=100., I_primary_A=1.,
            **options)

    def test_examples_reproduce_same_loss_reports_frequency_material_and_region(self):
        regions = []
        with tempfile.TemporaryDirectory() as out:
            paths = self.export(out)
            self.assertEqual(set(paths), {"jumper", "boundary", "rings"})
            for mode, filename in paths.items():
                path = Path(filename)
                self.assertEqual(path.name, "pm_fwx_01_eddy_%s.py" % mode)
                source = path.read_text(encoding="utf-8")
                sample = ROOT / "maxwell_tests" / "eddy_comparison" / path.name
                # Keep the shipped fixture frozen. Only the generator version may change.
                archived = sample.read_text(encoding="utf-8")
                self.assertIn("# toolkit v7.25.0", archived)
                self.assertEqual(source, archived.replace("# toolkit v7.25.0",
                                                          "# toolkit v" + pm.__version__, 1))
                self.assertIn('"EddyCurrent"', source)
                self.assertIn('500000Hz', source)
                self.assertIn('"HasSweepSetup:=", False', source)
                self.assertIn('44130128.1', source)
                for report in ("Winding R", "Winding L", "Balanced copper loss"):
                    self.assertIn(report, source)
                regions.append(next(ln for ln in source.splitlines() if ln.startswith('oEditor.CreateRegion(')))
            self.assertEqual(len(set(regions)), 1)
            self.assertIn("Absolute Position", regions[0])

    def test_existing_files_survive_collision_and_interrupted_overwrite(self):
        with tempfile.TemporaryDirectory() as out:
            target = Path(out) / "pm_fwx_01_eddy_boundary.py"
            target.write_text("earlier export", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.export(out)
            self.assertEqual(list(Path(out).iterdir()), [target])
            replace = Path.replace

            def fail_on_final_install(path, destination):
                if path.name == "pm_fwx_01_eddy_rings.py" and destination.parent == Path(out):
                    raise OSError("simulated write failure")
                return replace(path, destination)

            with patch.object(Path, "replace", fail_on_final_install), self.assertRaisesRegex(OSError, "simulated"):
                self.export(out, overwrite=True)
            self.assertEqual(list(Path(out).iterdir()), [target])
            self.assertEqual(target.read_text(), "earlier export")
