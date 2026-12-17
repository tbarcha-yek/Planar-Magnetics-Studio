"""Terminal checks on touching, recessed and adhesive-separated ER23 halves.

Only physical dimensions and the public RMS-port reports enter these checks.
Run with python -m unittest test_gap_continuity.
"""
from dataclasses import replace
import importlib.util
import unittest

import numpy as np

from benchmark_winding_field import INDUCTOR, load_design
import planar_magnetics_toolkit as pm


class GapGeometryTests(unittest.TestCase):
    def test_an_adhesive_joint_alone_triggers_the_1d_fringe_warning(self):
        d = load_design(INDUCTOR, gap_mm=0.)
        def warning(adhesive):
            op = pm.operating_point(d.geometry, d.plan, d.stack, d.core, d.material,
                                    2., .5e-6, 500e3, {"P1": 1.}, temp_C=100.,
                                    waveform="sine", gap_mm=0., t_adh_um=adhesive)
            return op["gap_fringe_excluded"]
        self.assertFalse(warning(0.))
        self.assertTrue(warning(25.))

    def test_reuse_is_only_for_the_same_magnetic_design(self):
        # The fast 1D network uses the same report entry point as the
        # coupled solvers. Changing the RMS current can reuse the fields.
        d = load_design(INDUCTOR, six_series=True, gap_mm=0.)
        m = d.matrix(500, "layers")
        def report(**changes):
            inputs = dict(d=d.geometry, plan=d.plan, stack=d.stack, f_hz=500e3,
                          temp_C=100., core=d.core, mat=d.material, matrix=m)
            inputs.update(changes)
            return pm.acr_field_result(**inputs)
        self.assertAlmostEqual(report(winding_currents={"P1": 2.})["drive"]["P_W"],
                               4*m["R_ohm"][0][0])
        for changes in (dict(gap_mm=.3), dict(t_adh_um=25.),
                        dict(mat=dict(d.material, mu_i=2000)),
                        dict(pcb_bottom_clearance_mm=.1)):
            with self.subTest(keys=list(changes)), self.assertRaisesRegex(ValueError, "design"):
                report(**changes)
        d.stack.layer_turns.reverse()
        with self.assertRaisesRegex(ValueError, "design"):
            report()

    def test_recess_is_shared_and_adhesive_lifts_only_the_upper_core(self):
        from planar_magnetics_field_geometry import build_geometry
        from planar_magnetics_studio import CORE_LIBRARY

        d = load_design(INDUCTOR)
        eq = next(v for k, v in CORE_LIBRARY.items() if k.startswith("EEQ 25 "))
        for core in (d.core, eq):
            with self.subTest(core=core.name):
                shape = pm.derive(core, pm.Margins())
                old = build_geometry(shape, d.stack, core, d.material)
                new = build_geometry(shape, d.stack, core, d.material,
                                     gap_mm=.30, t_adh_um=25.)
                self.assertEqual(new.foil_z_mm, old.foil_z_mm)
                self.assertEqual(new.plate_z_mm[0], old.plate_z_mm[0])
                np.testing.assert_allclose(new.plate_z_mm[1], np.array(old.plate_z_mm[1]) + .025)
                face = old.leg_z_mm[0][1]
                self.assertAlmostEqual(new.leg_z_mm[0][1], face)
                self.assertAlmostEqual(new.leg_z_mm[1][0], face + .025)
                self.assertAlmostEqual(new.pole_z_mm[0][1], face - .15)
                self.assertAlmostEqual(new.pole_z_mm[1][0], face + .15 + .025)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Field solves require SciPy")
class GapContinuityTests(unittest.TestCase):
    def test_thin_joint_reluctance_and_finite_gap_fringing(self):
        # Six turns in series avoid a change of parallel current distribution.
        d = load_design(INDUCTOR, six_series=True, gap_mm=0.)
        n = d.plan.windings[0].turns
        mu0 = 4.e-7 * np.pi
        post = d.core.center_post_area_mm2 * 1.e-6
        legs = d.core.outer_legs_area_mm2 * 1.e-6

        def rl(gap_mm=0., adhesive_um=0.):
            m = replace(d, gap_mm=gap_mm, adhesive_um=adhesive_um).matrix(500, "rings")
            return m["R_ohm"][0][0], m["L_field_H"][0][0]

        r0, l0 = rl()
        # At 1 nm the first variation in N²/L approximates the series
        # reluctance of the added air. A recess replaces some ferrite,
        # whereas adhesive adds air at both the post and the return legs.
        # Allow for nonuniform flux, leakage, eddy currents and grid error.
        dr_post = 1.e-9 / (mu0 * post)
        dr_legs = 1.e-9 / (mu0 * legs)
        for changes, expected in (
                ({"gap_mm": 1.e-6}, dr_post * (1 - 1 / d.material["mu_i"])),
                ({"adhesive_um": .001}, dr_post + dr_legs)):
            with self.subTest(**changes):
                r, l = rl(**changes)
                self.assertAlmostEqual(r / r0, 1., delta=.002)
                delta_reluctance = n**2 * (1 / l - 1 / l0)
                self.assertAlmostEqual(delta_reluctance / expected, 1., delta=.25)

        # Keep sensitivity at actual gap sizes, including a mixed joint.
        # A uniform series reluctance alone cannot induce this fringe loss.
        rg, lg = rl(.30)
        _, lb = rl(.30, 25.)
        self.assertTrue(0. < lb < lg < l0)
        self.assertGreater(rg, 2 * r0)

    def test_coupled_ports_remain_continuous_for_all_current_ratios(self):
        from scipy.linalg import eigvalsh

        # A two-layer fixture keeps the integrated test small. Quadratic
        # forms test leakage and balanced drives as well as each open port.
        d = load_design(INDUCTOR, gap_mm=0.)
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                               pm.Winding("S1", "secondary", 1)])
        stack = replace(d.stack, layer_windings=["P1", "S1"], layer_turns=[1, 1])
        d = replace(d, geometry=replace(d.geometry, vias_per_site=1), plan=plan, stack=stack)

        def ports(solver, **joint):
            m = replace(d, **joint).matrix(500, solver)
            r, l = (np.asarray(m[key]) for key in ("R_ohm", "L_field_H"))
            for a in (r, l):
                np.testing.assert_allclose(a, a.T, atol=1.e-14, rtol=1.e-10)
                self.assertGreater(eigvalsh(a)[0], 0.)
            drive = np.array([.6 + .5j, -.2j])
            loss = pm.matrix_copper_loss(m, dict(zip(m["names"], drive)))
            total = sum(w["P_W"] for w in loss["windings"].values())
            self.assertAlmostEqual(total, np.vdot(drive, r @ drive).real, places=11)
            return r, l

        for solver in ("coupled", "plated"):
            with self.subTest(solver=solver):
                r0, l0 = ports(solver)
                for joint in ({"gap_mm": 1.e-6}, {"adhesive_um": .001}):
                    with self.subTest(**joint):
                        r, l = ports(solver, **joint)
                        # Generalized eigenvalues bound the ratio of the new
                        # and old forms over every nonzero complex drive.
                        np.testing.assert_allclose(eigvalsh(l, l0), 1., rtol=.001)
                        np.testing.assert_allclose(eigvalsh(r, r0), 1., rtol=.002)
                        self.assertLess(l[0, 0], l0[0, 0])
                r, l = ports(solver, gap_mm=.30)
                self.assertLess(l[0, 0], l0[0, 0])
                self.assertGreater(r[0, 0], r0[0, 0])


if __name__ == "__main__":
    unittest.main()
