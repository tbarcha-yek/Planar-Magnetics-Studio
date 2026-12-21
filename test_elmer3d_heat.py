"""Serial 3D heat recovery using tiny manufactured Elmer outputs, without Elmer."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np

from benchmark_elmer import fixture
import planar_magnetics_elmer3d as rings
from planar_magnetics_elmer3d_deck import read_results
import planar_magnetics_elmer_pcb as pcb
from test_elmer3d_fields import _write


def _rings():
    # One trapezoid plus a triangle. The trapezoid has area 3/2 mm² and
    # centroid y = 4/9 mm. Changing the Jacobian to a constant would bias heat.
    xy = np.array([[0., 0.], [2., 0.], [1., 1.], [0., 1.], [2., 1.]])
    return rings.Grid3D(xy, ((0, 1, 2, 3), (1, 4, 2)), np.ones(2), np.zeros(2),
                        np.array([0., .25, 1., 1.25]), np.array([[2, 2], [1, 1], [3, 3]]))


def _board():
    kinds = ("foil", "via", "lead_in", "lead_out")
    regions = tuple(pcb.Solid(f"{k}{j}", j, k, 0., 1., None) for k in kinds for j in (0, 1))
    xy = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])
    return pcb.PCBGrid(xy, np.array([[0, 1, 2], [0, 2, 3]]), np.arange(6)*.25,
                       np.arange(1, 11).reshape(5, 2), regions)


class SerialHeat(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder/"mesh").mkdir()
        m = fixture("X01")
        self.model = replace(m, labels=m.labels[:2], ports=(0, 1), turns=(1, 1),
                             foil_z_mm=m.foil_z_mm[:2])
        self.grid = _rings()
        self.drive = rings._drives(2)
        self.z = np.array([[.010 + .1j, .001], [.001, .008 + .1j]])
        # P, S, quadrature and opposing steps. The split depends on phase.
        self.mw = np.array([[3., 1., 6., 5.], [2., 3., 15., 14.]])
        self.grams = np.array([[[3., .5+.25j], [.5-.25j, 1.]],
                               [[2., -.25j], [.25j, 3.]]])
        self.paths = [self.folder/"mesh"/f"fields_t{k:04}.vtu" for k in range(1, 5)]

    def current(self, drive, board):
        # Manufacture independent J fields with the prescribed volume-integrated
        # loss matrices in mW. 0.5 * volume * |J|² / sigma is in watts.
        volume = np.full(8, .125) if board else np.array([1.5, .5])  # mm³
        basis = np.linalg.cholesky(self.grams).conj().transpose(0, 2, 1)
        density = np.zeros((len(volume)+2, 3), complex)
        density[:len(volume), :2] = (basis @ drive)*np.sqrt(2.e6*self.model.sigma/volume[:, None])
        sizes = [2*len(face) for face in self.grid.patches]*len(self.grid.ids)
        return np.repeat(density[self.grid.ids.ravel()-1], sizes, axis=0)

    def outputs(self, board=False, native=False):
        names = ["time", "joule loss", "magnetic field energy", "eddy current power"]
        names.extend(f"{key}_component({k}) {part}" for key in "iv"
                     for k in (1, 2) for part in ("re", "im"))
        meta = "".join(f"{k}: res: {name}\n" for k, name in enumerate(names, 1))
        (self.folder/"scalars.dat.names").write_text(meta, encoding="ascii")
        voltage = self.z @ self.drive
        total = .5*np.sum(self.drive.conj()*voltage, axis=0)
        data = [np.arange(1, 5), total.real if native else np.zeros(4),
                total.imag/(2*np.pi*self.model.frequency_hz), total.real]
        for v in (*self.drive, *voltage):
            data.extend((v.real, v.imag))
        np.savetxt(self.folder/"scalars.dat", np.array(data).T)
        log = ["ParCommInit: Initialize #PEs: 1", "MAIN: Version: 26.2-devel",
               "MAIN: Running one task without MPI parallelization."]
        prefix = "MagnetoDynamicsCalcFields: "
        for k, step in enumerate(self.mw.T, 1):
            log.extend([f"MAIN: Steady state iteration: {k}",
                        prefix + f"Eddy current power: {total[k-1].real:.6E}",
                        prefix + "Harmonic loss for bodies was saved to file: loss.dat"])
            if native:
                log.extend(prefix + f"Body {i} : {p/1000:.6E}" for i, p in enumerate(step, 1))
            if board:
                # Eight 1/8 mm³ copper wedges and two nonconducting wedges.
                heat = np.repeat(np.r_[step, 0., 0.]*8.e6, 6)
            else:
                # Profile 1+y on each brick and 1 on each wedge, integrated
                # over the lower and upper copper slabs, gives 2/3 and 2 mm³.
                profile = [1., 1., 2., 2.]*2 + [1.]*6
                heat = np.kron([1.5*step[1], .5*step[0], 0.], profile)*1.e6
            current = self.current(self.drive[:, k-1], board)
            _write(self.paths[k-1], self.grid, big=(k == 2), heat=heat, current=current)
        log.append("ELMER SOLVER FINISHED AT: 12:00:01")
        (self.folder/"solver.log").write_bytes("\r\n".join(log).encode("ascii"))
        last = [[i, 0., 0., p/1000] for i, p in enumerate(self.mw[:, -1], 1)]
        np.savetxt(self.folder/"loss.dat", last)

    def verify(self, result, factor):
        sol, checks, _ = result
        for key in ("VTU heat vs eddy (%)", "VTU vs loss.dat (%)"):
            self.assertLess(checks[key], 1.e-9)
        np.testing.assert_allclose(sol.impedance, self.z*factor)
        np.testing.assert_allclose([sol.heat_mw(u) for u in self.drive.T], self.mw.T*factor)

    def test_ring_quadrants_and_phase_dependent_split(self):
        self.outputs()
        self.verify(rings._reduce(self.folder, self.model, self.grid, self.drive), 4)

    def board_outputs(self):
        self.grid = _board()
        shares = (.4, .3, .2, .1)
        self.mw = np.vstack([self.mw*share for share in shares])
        self.grams = np.vstack([self.grams*share for share in shares])
        self.outputs(board=True)
        return SimpleNamespace(model=self.model)

    def test_whole_board_region_and_terminal_counts_differ(self):
        design = self.board_outputs()
        self.verify(pcb._reduce(self.folder, design, self.grid, self.drive), 1)

    def test_refuse_intermediate_body_swap_even_if_terminal_power_matches(self):
        self.mw[:, 0] = self.mw[::-1, 0]
        self.outputs()
        # Scalar, global integral and final native losses all still agree.
        self.read()
        with self.assertRaisesRegex(ValueError, "current density integral"):
            rings._reduce(self.folder, self.model, self.grid, self.drive)
        design = self.board_outputs()
        with self.assertRaisesRegex(ValueError, "current density integral"):
            pcb._reduce(self.folder, design, self.grid, self.drive)

    def test_native_path_needs_no_auxiliary_heat_fields(self):
        self.outputs(native=True)
        self.paths[-1].unlink()
        checks = {}
        _, _, heat, _ = read_results(self.folder, self.model, self.drive,
                                     grid=self.grid, diagnostics=checks)
        self.assertFalse(checks)
        np.testing.assert_allclose(heat, self.mw*4)

    def test_serial_last_step_retains_native_precision(self):
        self.outputs()
        last = self.folder/"loss.dat"
        rows = np.loadtxt(last)
        rows[:, 3] += np.array([1., -1.])*1.e-9
        np.savetxt(last, rows)
        heat = self.read()[2]
        np.testing.assert_array_equal(heat[:, -1], rows[:, 3]*4000)
        np.testing.assert_allclose(heat[:, :-1], self.mw[:, :-1]*4)

    def read(self):
        return read_results(self.folder, self.model, self.drive, grid=self.grid)

    def test_refuse_partial_or_unrecognized_output(self):
        self.outputs()
        path = self.folder/"solver.log"
        text = path.read_text(encoding="ascii")
        for before, bad in [("26.2", "24.1"), ("#PEs: 1", "#PEs: 2"), ("FINISHED", "ABORTED"),
                            ("iteration: 2", "iteration: 3"), ("5.000000E-03", "5.100000E-03"),
                            ("iteration: 1", "iteration: 1\nMagnetoDynamicsCalcFields: Body 1 : 0"),
                            ("Harmonic loss for bodies", "Missing output")]:
            with self.subTest(before=before):
                self.assertIn(before, text)
                path.write_text(text.replace(before, bad, 1), encoding="ascii")
                with self.assertRaises(ValueError):
                    self.read()

    def test_refuse_inconsistent_totals_or_final_body_assignment(self):
        self.outputs()
        path = self.folder/"scalars.dat"
        data = np.loadtxt(path)
        for column in (1, 3, 8):  # partial Joule scalar, eddy power, terminal voltage
            with self.subTest(column=column):
                changed = data.copy()
                changed[0, column] += .001
                np.savetxt(path, changed)
                with self.assertRaises(ValueError):
                    self.read()
        np.savetxt(path, data)
        path = self.folder/"loss.dat"
        data = np.loadtxt(path)
        data[:, 3] = data[::-1, 3]  # Correct sum, wrong attribution.
        np.savetxt(path, data)
        with self.assertRaises(ValueError):
            self.read()

    def test_refuse_missing_shared_corrupt_and_stale_field_steps(self):
        self.outputs()
        path = self.paths[2]  # The third step is outside the unit-drive field basis.
        good = path.read_bytes()
        path.unlink()
        with self.assertRaises(ValueError):
            self.read()
        _write(path, self.grid)
        with self.assertRaisesRegex(ValueError, "unsmoothed"):
            self.read()
        for bad in (good[:-50], self.paths[0].read_bytes(),
                    good.replace(b"joule heating e", b"unknown field")):
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.read()
        path.write_bytes(good)
        self.grid.xy_mm[0, 0] += .1
        with self.assertRaises(ValueError):
            self.read()

    def test_refuse_air_heat_even_when_copper_sum_matches(self):
        self.outputs()
        # 6 mW on body 1, 15 mW on body 2, plus spurious heat in air.
        heat = np.repeat([15/.5, 6/1.5, 0.], 14)*1.e6
        heat[-1] = 1.
        _write(self.paths[2], self.grid, heat=heat)
        with self.assertRaisesRegex(ValueError, "outside the copper"):
            self.read()


if __name__ == "__main__":
    unittest.main()
