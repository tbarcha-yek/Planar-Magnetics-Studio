"""ER reference checks using the native Studio solver. Elmer is optional."""
from dataclasses import replace
import importlib.util
import json
from types import SimpleNamespace
import unittest

import numpy as np

from benchmark_elmer3d import DRIVES, FIXTURES, fixture, verify
from benchmark_winding_field import INDUCTOR, load_design
from planar_magnetics_elmer3d_reference import _geometry, reference, reference_name
from planar_magnetics_elmer_design import from_design
from planar_magnetics_field_geometry import build_geometry
from planar_magnetics_studio import CORE_LIBRARY
from planar_magnetics_toolkit import Margins, derive


class ERReferenceTests(unittest.TestCase):
    def test_gaps_blank_layers_and_offset_match_active_studio_geometry(self):
        self._check_geometry(load_design(FIXTURES / "X02.json"))
        d = load_design(INDUCTOR)
        for name, core in CORE_LIBRARY.items():
            with self.subTest(core=name):
                d.core = core
                d.geometry = derive(core, Margins())
                self._check_geometry(d)

    def _check_geometry(self, d):
        case = dict(gap_mm=.2, t_adh_um=25., pcb_bottom_clearance_mm=.14)
        model = from_design(d.geometry, d.plan, d.stack, d.core, d.material, 400e3, 80., **case)
        actual = _geometry(model, d.core)
        native = build_geometry(d.geometry, d.stack, d.core, d.material, **case)
        self.assertEqual(reference_name(model, d.core), "Studio angular Fine"
                         if len(native.pole_z_mm) == 2 else "Studio RZ Fine")
        center = (native.plate_z_mm[0][1] + native.plate_z_mm[1][0]) / 2
        for attr in ("plate_z_mm", "pole_z_mm", "leg_z_mm", "foil_z_mm", "axial_breaks_mm"):
            np.testing.assert_allclose(getattr(actual, attr), np.asarray(getattr(native, attr))-center,
                                       atol=1e-12, err_msg=attr)
        for attr in ("plate_polygon_mm", "one_leg_polygon_mm", "radial_breaks_mm",
                     "foil_inner_mm", "foil_outer_mm", "mu_r"):
            self.assertEqual(getattr(actual, attr), getattr(native, attr), attr)

    def test_mismatched_or_asymmetric_core_rejected(self):
        model, core = fixture("X01")
        self.assertEqual(reference_name(replace(model, mu_r=1.), core), "Studio RZ Fine")
        for bad in (replace(model, return_mm=10.), replace(model, pole_gap_mm=(0., .1))):
            with self.assertRaises(ValueError):
                reference(bad, core)
        with self.assertRaises(ValueError):
            reference(model, CORE_LIBRARY["EIR 23 (ER 23/5/13 + I 23/2/13)"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Studio Fine requires SciPy")
    def test_gapped_e_plus_i_matches_native_studio_ring_model(self):
        d = load_design(INDUCTOR)
        d.core = CORE_LIBRARY["EIR 23 (ER 23/5/13 + I 23/2/13)"]
        d.geometry = derive(d.core, Margins())
        d.adhesive_um = 25.
        m = from_design(d.geometry, d.plan, d.stack, d.core, d.material, 500e3, 100.,
                        d.gap_mm, d.adhesive_um)
        result = reference(m, d.core)
        native = d.matrix(500., solver="rings", mesh="fine", terminal_feed="ideal")
        self.assertFalse(native["model_parts"]["core_3d"])
        np.testing.assert_allclose(result.impedance.real, native["R_ohm"], rtol=1e-6)
        np.testing.assert_allclose(result.impedance.imag/(2*np.pi*m.frequency_hz),
                                   native["L_field_H"], rtol=1e-6)
        np.testing.assert_allclose(result.grams.real, native["foil_regions_ohm"], rtol=1e-6)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Studio Fine requires SciPy")
    def test_er_fine_matches_archived_phase_2b_studio_results(self):
        # Independent Fine ER continuous-ring results from Studio 7.30.0.
        # The quadrature drive exercises the imaginary part of each loss form.
        for case, r, l, opp, quadrature in (
                ("X01", [[38.0375916, 4.88772722], [4.88772722, 7.67897818]],
                 [[123.58786216, 61.78204188], [61.78204188, 30.89977712]],
                 [1.56324205, 1.63500985, 1.79423426, 2.13625122,
                  11.56879121, 3.79519231, 1.82872043, .27985637],
                 [4.50281964, 3.08271829, 2.65922474, 2.53811503,
                  6.17928243, 1.57693599, 6.11082322, 7.72683281]),
                ("X02", [[37.21688327, 4.78006419], [4.78006419, 7.93680995]],
                 [[123.59208267, 61.76279891], [61.76279891, 30.90021743]],
                 [1.66588446, 1.74316115, 1.91152357, 2.17171798,
                  11.45188989, 3.88308069, 1.76115263, .33352278],
                 [4.48679094, 3.12483351, 2.88005301, 3.05000078,
                  6.48419041, 1.7308482, 5.52554116, 7.19980352])):
            with self.subTest(case=case):
                model, core = fixture(case)
                result = reference(model, core)
                np.testing.assert_allclose(result.impedance.real*1000, r, rtol=1e-6)
                np.testing.assert_allclose(result.impedance.imag*1e6/(2*np.pi*model.frequency_hz),
                                           l, rtol=1e-6)
                np.testing.assert_allclose(result.heat_mw(DRIVES["OPP"]), opp, rtol=1e-6)
                np.testing.assert_allclose(result.heat_mw(DRIVES["Q"]), quadrature, rtol=1e-6)
                np.testing.assert_allclose(result.grams.sum(axis=0), result.impedance.real,
                                           rtol=1e-6, atol=1e-10)
                for pair in ([4, 6], [5, 7]):
                    np.testing.assert_allclose(result.currents[pair].sum(axis=0), [0., 1.], atol=1e-9)

    def test_native_archive_power_and_foil_order(self):
        archive = json.loads((FIXTURES / "phase2b_expected.json").read_text(encoding="utf-8"))
        for case in ("X01", "X02"):
            data = archive[case]
            model, _ = fixture(case)
            r = np.asarray(data["R_mohm"])
            for name in ("P", "S", "OPP"):
                drive = np.array(DRIVES[name])
                np.testing.assert_allclose(.5*drive @ r @ drive,
                                           sum(data[name]["foil_mW"]), rtol=1e-5)
            with self.assertRaisesRegex(ValueError, "foil order"):
                verify(case, SimpleNamespace(model=replace(model, labels=model.labels[::-1])))
