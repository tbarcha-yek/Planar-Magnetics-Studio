"""Delivery and independent failure handling of the AEDT saved-field review."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

from maxwell_tests import pm_fwx_01_review_short as review


class SavedFieldReviewTests(unittest.TestCase):
    def test_download_contains_the_current_review_scripts(self):
        folder = Path(review.__file__).parent
        names = {"pm_fwx_01_review_short.py", "pm_fwx_01_short_breakdown.py",
                 "pm_fwx_01_short_energy.py", "pm_fwx_01_direct_short.py",
                 "pm_fwx_01_secondary_regions.py"}
        with ZipFile(folder / "PM_FWX_01_Saved_Field_Diagnostics.zip") as archive:
            self.assertEqual(set(archive.namelist()), names)
            for name in names:
                self.assertEqual(archive.read(name), (folder / name).read_bytes())

    def test_partial_energy_preserves_successful_copper_output_and_source(self):
        desktop = MagicMock()
        project = desktop.GetActiveProject.return_value
        design = project.GetActiveDesign.return_value
        design.GetModule.return_value.GetSetups.return_value = ["PM_DirectShort_500k"]
        def energy(active, directory):
            raise RuntimeError("missing named body")
        def copper(active, directory):
            self.assertIs(active, design)
            (Path(directory) / "copper.txt").write_text("P1 and S1 totals")
        stages = [("Energy", energy, "energy.txt"), ("Copper", copper, "copper.txt")]
        with TemporaryDirectory() as tmp:
            project.GetPath.return_value = tmp
            first = Path(review.write_review(desktop, stages))
            second = Path(review.write_review(desktop, stages))
            self.assertNotEqual(first.parent, second.parent)
            self.assertIn("missing named body", first.read_text())
            self.assertIn("P1 and S1 totals", first.read_text())
            self.assertEqual(desktop.AddMessage.call_args.args[2], 1)
        project.Save.assert_not_called()
        design.Analyze.assert_not_called()


if __name__ == "__main__":
    unittest.main()
