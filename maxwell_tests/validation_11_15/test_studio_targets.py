"""Exercise PM15 target reporting without assembling a full PCB model."""
import json
import runpy
import unittest
from unittest.mock import patch

import numpy as np
import studio_targets as targets
from planar_magnetics_field_network import _split_fixture


class Quadrature(unittest.TestCase):
    def setUp(self):
        names = ("P1","S1")
        lead = np.array([[.00025, .00002j], [-.00002j, .00005]])
        all_copper = np.eye(2)*.001
        self.wall = dict(
            names=names, turns=dict(P1=5, S1=2), temp_C=100., f_hz=500000.,
            solver="plated", mesh="standard", sheet_current_real=np.eye(2),
            sheet_current_imag=np.zeros((2,2)), R_dc_ohm=dict.fromkeys(names,.001),
            fixture_R_dc_ohm=dict.fromkeys(names,.0001), R_ohm=2*all_copper,
            regions_ohm=dict.fromkeys(names, all_copper),
            regions_imag_ohm=dict.fromkeys(names, np.zeros((2,2))),
            fixture_regions_ohm=dict.fromkeys(names, lead.real),
            fixture_regions_imag_ohm=dict.fromkeys(names, lead.imag))
        _split_fixture(self.wall)

    def test_sign_scale_rotation_and_conservation(self):
        extra = {"reverse": (1.,-2.5j), "rotated": (1j,-2.5),
                 "arbitrary": (1+2j,3-4j)}
        with patch.dict(targets.DRIVES, extra):
            rows = targets.fixture(self.wall, self.wall["board"])
            for drive,(p,s) in targets.DRIVES.items():
                with self.subTest(drive=drive):
                    # Both leads have the same Hermitian form, in mOhm.
                    pins = .25*abs(p)**2 + .05*abs(s)**2 - .04*(p.conjugate()*s).imag
                    total = abs(p)**2 + abs(s)**2
                    row = rows[drive]
                    self.assertAlmostEqual(row["total_mW"], total)
                    self.assertAlmostEqual(row["pcb_mW"], total-pins)
                    self.assertAlmostEqual(row["leads_mW"], pins)
                    self.assertAlmostEqual(row["primary_mW"]+row["secondary_mW"],total)
        self.assertAlmostEqual(rows["Q"]["leads_mW"],.4625)
        self.assertAlmostEqual(rows["reverse"]["leads_mW"],.6625)

    def test_dropping_imaginary_pcb_term_fails_conservation(self):
        board = self.wall["board"].copy()
        del board["R_imag_ohm"]
        with self.assertRaises(AssertionError):
            targets.fixture(self.wall, board)


class PublishedPredictions(unittest.TestCase):
    def test_check_catches_any_changed_prediction_or_wrong_generator(self):
        table = json.loads((targets.HERE/"studio.json").read_text())
        table["studio_version"] = targets.__version__
        targets.check_against_archive(table)
        table["board"]["S"]["total_mW"] *= 1.02
        with self.assertRaises(AssertionError):
            targets.check_against_archive(table)
        with self.assertRaises(AssertionError):
            targets.check_against_archive(dict(table, studio_version="unknown"))

    def test_terminal_matrix_and_quadrature_against_saved_boundary(self):
        from planar_magnetics_references import WALL_2026, reconstruct

        data = json.loads((targets.HERE/"studio.json").read_text())
        # Saved r2 manifests name the published solver version. A later app
        # release must not relabel these results, even with identical predictions.
        driver = runpy.run_path(str(targets.HERE/"campaign_driver.py"))
        self.assertEqual(data["studio_version"], driver["STUDIO_VERSION"])
        self.assertEqual(data["studio_version"], "7.29.0")
        rows = data["board"]
        # Reconstruct from peak-current terminal heat, independently of
        # the kit reducer. The saved 2026 reference includes the pins.
        r = reconstruct(np.array([rows[k]["total_mW"] for k in ("P","S","OPP")]))
        ref = 1000*WALL_2026.real
        np.testing.assert_allclose(r, ref, rtol=.05, atol=0.)
        # Bound the complete real quadratic form, including opposing drives.
        for error in (r-.95*ref, 1.05*ref-r):
            self.assertGreaterEqual(np.linalg.eigvalsh(error).min(), 0.)

        def phase_term(key):
            return rows["Q"][key]-rows["P"][key]-6.25*rows["S"][key]
        self.assertAlmostEqual(phase_term("total_mW"),0.,places=9)
        self.assertGreater(abs(phase_term("pcb_mW")),1.e-5)
        self.assertAlmostEqual(phase_term("pcb_mW"),-phase_term("leads_mW"),places=9)
