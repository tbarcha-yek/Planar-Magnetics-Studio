"""Saved C2 fields. Powers and AEDT reports here are synthetic."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch

from maxwell_tests.aphi_2026 import _export as out
from test_aphi_open_export import Reports, source_ports


def bounds(call):
    args = call.args[0]
    return tuple(float(args[args.index(axis + name + ":=")+1][:-2])
                 for axis in "XYZ" for name in ("Position", "Size"))


class CapExportTests(TestCase):
    def trial(self, cap_powers, report=None):
        design, ed = MagicMock(), MagicMock()
        # Native and terminal power are 4 mW.
        report = report or Reports("C2")
        design.GetModule.return_value = report
        ed.GetObjectsInGroup.side_effect = lambda group: [ed.CreateBox.call_args.args[1][2]]
        pcb = [3.] + [1./35 if key == "P1" else 2./35 for _, key, _ in out.REGIONS()]
        logs = []
        with (TemporaryDirectory() as tmp, patch.object(out, "READ") as read,
              patch.object(out, "power", side_effect=pcb+cap_powers),
              patch.object(out, "integral", return_value=0)):
            out.export(design, ed, "C2", source_ports("C2"), "fixture", tmp, logs.append)
            read.assert_not_called()
            design.Analyze.assert_not_called()
            self.assertTrue(all("Matrix1" not in ctx and group not in ("R", "L")
                                for ctx, group in report.requested))
            self.assertEqual(ed.Delete.call_count, ed.CreateBox.call_count)
            boxes = (Path(tmp)/"board_boxes.csv").read_text().splitlines()[1:]
            self.assertEqual(len(boxes), 70)
            self.assertAlmostEqual(sum(float(b.split(",")[-1]) for b in boxes), 3.)
            self.assertEqual(max(float(b.split(",")[-2]) for b in boxes), 2.040)
            return ((Path(tmp)/"summary.txt").read_text(), "\n".join(logs),
                    [bounds(call) for call in ed.CreateBox.call_args_list[71:]])

    def test_separate_caps_and_combined_checks(self):
        text, log, masks = self.trial([.25, .75, 1.])
        self.assertEqual(len(masks), 3)
        for mask, center in zip(masks[:2], (2.581950, -2.581950)):
            x, dx, y, dy, z, dz = mask
            self.assertAlmostEqual(x + dx/2, center, places=6)
            self.assertAlmostEqual(y + dy/2, 10.745890, places=6)
            self.assertEqual((dx, dy, z, dz), (1.955, 1.955, 2.040, .100))
        self.assertEqual(masks[-1], (-14., 28., -14., 28., 2.040, .100))
        self.assertIn("Independent cap slab 1 mW", log)
        self.assertIn("70 boxes 1.000000 2.000000 3.000000", " ".join(text.split()))
        self.assertIn("Two caps 0.250000 0.750000 1.000000", " ".join(text.split()))
        self.assertIn("PCB + caps   4 mW", text)
        self.assertIn("PCB + caps vs native Solid Loss", text)
        self.assertIn("Terminal vs PCB + caps", text)
        self.assertIn("max |pin| 1 A", text)
        self.assertNotIn("CHECK", text)

    def test_independent_checks_flag_mismatches(self):
        text, _, _ = self.trial([.25, .75, 1.2])
        self.assertIn("CHECK Cap sum differs", text)
        self.assertNotIn("CHECK PCB + caps power", text)
        text, _, _ = self.trial([.5, 1.5, 2.])
        self.assertIn("CHECK PCB + caps power differs", text)
        self.assertIn("CHECK Terminal power differs from PCB + caps", text)

    def test_partial_data_never_compares_pcb_alone_to_total(self):
        for failed in (0., ValueError("missing fields")):
            with self.subTest(failed=failed):
                text, _, _ = self.trial([.25, failed])
                self.assertIn("CHECK Cap losses unavailable", text)
                self.assertIn("70 boxes", text)
                self.assertIn("Terminal vs native Solid Loss", text)
                self.assertNotIn("PCB vs native", text)
                self.assertNotIn("PCB + caps", text)
        text, _, _ = self.trial([.25, .75, ValueError("no slab data")])
        self.assertIn("CHECK Independent cap slab check unavailable", text)
        self.assertIn("PCB + caps   4 mW", text)
        missing_native = Reports("C2")
        del missing_native.data["SolidLoss"]
        text, _, _ = self.trial([.25, .75, 1.], missing_native)
        self.assertIn("CHECK Native Solid Loss unavailable", text)
        self.assertIn("Terminal vs PCB + caps", text)
