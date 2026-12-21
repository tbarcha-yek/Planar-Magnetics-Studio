"""Optional, serial Elmer harmonic analysis of annular copper windings.

Units are SI except for explicit suffixes. All complex drives are peak
phasors in the positive azimuthal sense. Nothing in Studio's normal startup
or unrelated analyses needs Elmer, its libraries, or its environment.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import time

import numpy as np


@dataclass(frozen=True)
class Model:
    names: tuple  # winding names P1,S1 etc
    labels: tuple # per-foil e.g. "L01", "L02"
    ports: tuple # integer port index per foil 0-based
    turns: tuple # physical turn number per foil, 1-based. Same (port,turn) = parallel
    frequency_hz: float
    temperature_c: float
    sigma: float
    mu_r: float
    inner_mm: float # copper
    outer_mm: float
    foil_z_mm: tuple # pairs (bottom,top) relative to windows center, top to bottom
    pole_mm: float # radius
    return_mm: float # inside radius
    shell_mm: float # outside radius
    window_mm: tuple # (bottom, top)
    extent_mm: tuple # (bottom, top) of ferrite
    pole_gap_mm: tuple # bottom,top location of gap with adhesive included; equal means none
    leg_gap_mm: tuple # as above


@dataclass(frozen=True)
class Mesh:
    through: int = 2
    radial: int = 80
    grading: float = 0.7 # fraction cosine grading, 0..0.95
    far_mm: float = 120.


@dataclass(frozen=True)
class Grid:
    r: np.ndarray  # SI m coordinate 1D incl midpoints
    z: np.ndarray  # m upward incl midpoints
    ids: np.ndarray # shape (nz, nr) cells=half intervals, copper=1..n, air=n+1, core=n+2


@dataclass(frozen=True)
class Fields:
    j: np.ndarray # complex A/m² [port, nz,nr] center values, zero outside copper
    br: np.ndarray # complex T [port,nz,nr]
    bz: np.ndarray # complex T [port,nz,nr]
    grams: np.ndarray # [foil, port, port] complex ohm, using quadrature
    reconstructed: np.ndarray # [foil, port] complex A, quadrature
    energy_h: np.ndarray # inductance [port] calculated from |B|^2 integral, real H


@dataclass(frozen=True)
class Solution:
    impedance: np.ndarray # Z complex ohms [port,port]
    currents: np.ndarray # complex foil currents [foil,port]
    grams: np.ndarray # same as above

    def heat_mw(self, drive):
        """Time-average heat per foil for a vector of complex peak amperes."""
        x = np.asarray(drive, complex)
        if x.shape != (len(self.impedance),) or not np.isfinite(x).all():
            raise ValueError("Specify one finite complex peak current per winding.")
        return 500. * np.einsum("i,kij,j->k", x.conj(), self.grams, x).real



@dataclass(frozen=True)
class Level:
    mesh: Mesh
    cells: int
    solution: Solution
    checks: dict
    seconds: float



@dataclass(frozen=True)
class Study:
    model: Model
    levels: tuple
    grid: Grid
    fields: Fields
    references: dict
    executable: str
    directory: str
    tolerance_pct: float

    @property
    def final(self):
        return self.levels[-1].solution


class Cancelled(Exception):
    """The user stopped the study."""


def find_solver(executable=""):
    """Resolve an explicit path or an installed serial ElmerSolver."""
    explicit = str(executable or os.environ.get("ELMER_SOLVER", "")).strip().strip('"')
    home = os.environ.get("ELMER_HOME")
    if explicit:
        candidates = [os.path.expanduser(explicit)]
    else:
        candidates = ["ElmerSolver"]
        if home:
            candidates.append(str(Path(home) / "bin" / "ElmerSolver"))
        if os.name == "nt":
            for key in ("ProgramFiles", "ProgramFiles(x86)"):
                if os.environ.get(key):
                    candidates.extend(str(b) for b in sorted(
                        Path(os.environ[key]).glob("Elmer*/bin/ElmerSolver.exe"), reverse=True))
    for name in candidates:
        path = shutil.which(name)
        if path and (os.name != "nt" or path.lower().endswith(".exe")):
            return str(Path(path).absolute())
    raise FileNotFoundError("ElmerSolver was not found. Browse to the installed serial "
                            "ElmerSolver executable or add its bin folder to PATH.")


def _check_stop(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled("Stopped. No partial solution was used.")


def _run(executable, folder, cancel, timeout, *, three_d=False):
    """Use a local child environment. Reap the solver on cancellation or timeout."""
    _check_stop(cancel)
    log = folder / "solver.log"
    threads = "2" if three_d else "1"
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS=threads,
               MKL_NUM_THREADS=threads, LC_NUMERIC="C", LC_ALL="C")
    binary = Path(executable).parent
    env["PATH"] = str(binary) + os.pathsep + env.get("PATH", "")
    # An explicit Windows installation may differ from the global one.
    if os.name == "nt" and binary.name.lower() == "bin":
        env["ELMER_HOME"] = str(binary.parent)
    with log.open("wb") as output:
        with subprocess.Popen([executable, "case.sif"], cwd=folder, env=env,
                              stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            start = time.monotonic()
            try:
                while proc.poll() is None:
                    _check_stop(cancel)
                    if time.monotonic() - start > timeout:
                        unit = "mesh" if three_d else "excitation"
                        raise TimeoutError(f"Elmer exceeded {timeout:g} seconds per {unit}.")
                    time.sleep(.12)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=4.)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
    _check_stop(cancel)
    with log.open("rb") as stream:
        stream.seek(max(0, log.stat().st_size - 8192))
        tail = stream.read().decode("utf-8", errors="replace")
    if proc.returncode or "ELMER SOLVER FINISHED" not in tail:
        if three_d and (proc.returncode in (-9, -1073741801, 3221225495)
                        or "out of memory" in tail.lower() or "cannot allocate" in tail.lower()):
            raise RuntimeError(f"Elmer stopped during {folder.name} (exit {proc.returncode}). "
                               "Check free memory. Try mesh A and run one 3D study at a time.\n"
                               + tail[-900:])
        modules = ("WPotentialSolver, 3D MagnetoDynamics, UMFPACK and complex MUMPS"
                   if three_d else "harmonic modules and UMFPACK")
        raise RuntimeError(f"Elmer did not finish {folder.name} (exit {proc.returncode}). "
                           f"Check the installation, {modules}.\n" + tail[-1300:])


def _terminals(model, currents, voltages):
    """Series turns add voltage once, even where parallel foils share a turn."""
    n = len(model.names)
    z = np.zeros((n, n), complex)
    groups = {}
    for k, key in enumerate(zip(model.ports, model.turns)):
        groups.setdefault(key, []).append(k)
    for (port, turn), rows in groups.items():
        if not np.allclose(currents[rows].sum(axis=0), np.eye(n)[port], rtol=0, atol=1e-6):
            raise ValueError(f"Elmer current sum failed on {model.names[port]} turn {turn}.")
        if not np.allclose(voltages[rows], voltages[rows[0]], rtol=1e-9, atol=1e-8):
            raise ValueError(f"Unequal Elmer branch voltages on {model.names[port]} turn {turn}.")
        z[port] += voltages[rows[0]]
    return z


def _audit(model, result, fields):
    z = result.impedance
    inductance = z.imag / (2*np.pi*model.frequency_hz)
    heat = result.grams.sum(axis=0)
    # Scale each mutual residual to its two self terms, including near-zero mutuals.
    def relative(residual, scale):
        diag = np.diag(scale)
        if not np.all(diag > 0):
            raise ValueError("Nonpositive self term in Elmer R or L.")
        return float(np.max(abs(residual) / np.sqrt(np.outer(diag, diag)))) * 100

    errors = {
        "net current (A)": float(np.max(abs(result.currents - fields.reconstructed))),
        "R reciprocity (%)": relative(z.real - z.real.T, z.real),
        "L reciprocity (%)": relative(inductance - inductance.T, inductance),
        "field vs terminal power (%)": relative(heat - (z + z.conj().T) / 2, z.real),
        "magnetic energy (%)": relative(np.diag(fields.energy_h - inductance.diagonal()), inductance),
    }
    for key, value in errors.items():
        limit = 1e-4 if key.endswith("(A)") else .1
        if not np.isfinite(value) or value > limit:
            raise ValueError(f"Elmer {key} residual {value:.4g} exceeds {limit:g}. "
                             "Refine the mesh and check the solver output.")
    for matrix in (z.real, inductance):
        if np.linalg.eigvalsh((matrix + matrix.T)/2).min() < -1e-8 * matrix.diagonal().max():
            raise ValueError("Non-passive Elmer port matrix.")
    return errors


def mesh_sequence(base, levels):
    """Refine through copper and across the radii, keeping the outer boundary fixed."""
    if type(levels) is not int or not 1 <= levels <= 4:
        raise ValueError("Choose one to four mesh levels.")
    meshes = [base]
    for i in range(1, levels):
        radial = max(meshes[-1].radial + 1, int(round(base.radial*2**(i/2)/8))*8)
        meshes.append(replace(base, through=base.through+i, radial=radial))
    return tuple(meshes)


def _solve_level(folder, model, mesh, executable, cancel, progress, timeout):
    from planar_magnetics_elmer_deck import make_grid, write_mesh, sif, solution
    from planar_magnetics_elmer_fields import read_field, integrate
    t0 = time.monotonic()
    grid = make_grid(model, mesh)
    potentials, currents, voltages = [], [], []
    for i, drive in enumerate(np.eye(len(model.names))):
        _check_stop(cancel)
        progress(f"{folder.name}  ·  {grid.ids.size:,} elements  ·  "
                 f"Driving {model.names[i]} ({i+1}/{len(model.names)})")
        path = folder / f"port_{i+1:02d}"
        path.mkdir(parents=True)
        write_mesh(path / "mesh", grid)
        (path / "case.sif").write_text(sif(model, drive), encoding="ascii")
        _run(executable, path, cancel, timeout)
        current, voltage = solution(path, len(model.labels))
        currents.append(current)
        voltages.append(voltage)
        potentials.append(read_field(path, grid))
    _check_stop(cancel)
    progress(f"{folder.name}  ·  Checking current, power and magnetic energy")
    i, v = np.column_stack(currents), np.column_stack(voltages)
    z = _terminals(model, i, v)
    fields = integrate(model, grid, potentials, v)
    result = Solution(z, i, fields.grams)
    checks = _audit(model, result, fields)
    return Level(mesh, grid.ids.size, result, checks, time.monotonic()-t0), grid, fields


def solve(model, mesh=Mesh(), *, levels=2, executable="", directory=None,
          tolerance_pct=1., cancel=None, progress=lambda message: None, timeout=3600.):
    """Run one independent basis per grid. Keep raw files only when requested.

    Each invocation owns a new private directory. No previous solver outputs
    are reused. Only the finest grid's field samples are kept in memory.
    """
    from contextlib import nullcontext
    from planar_magnetics_elmer_deck import make_grid
    from planar_magnetics_elmer_design import analytical
    from planar_magnetics_elmer_reference import layers
    _check_stop(cancel)
    path = find_solver(executable)
    if not (0 < tolerance_pct <= 100 and np.isfinite(timeout) and timeout > 0):
        raise ValueError("Use a positive timeout and a mesh tolerance between 0 and 100%.")
    meshes = mesh_sequence(mesh, levels)
    for item in meshes:
        make_grid(model, item)  # reject oversized refinement before launching a solver
    progress("Computing analytical layers and Studio 2D on the same rings")
    references = {"1D layers": layers(model)}
    _check_stop(cancel)
    references["Studio 2D"] = analytical(model, mesh.far_mm)
    history = []
    if directory:
        ctx = nullcontext(tempfile.mkdtemp(prefix="studio-elmer-", dir=directory))
    else:
        ctx = tempfile.TemporaryDirectory(prefix="studio-elmer-")
    with ctx as root:
        for k, item in enumerate(meshes, 1):
            _check_stop(cancel)
            step = Path(root) / f"mesh_{k}_{item.through}x{item.radial}"
            level, grid, fields = _solve_level(step, model, item, path, cancel, progress, timeout)
            history.append(level)
        _check_stop(cancel)
        return Study(model, tuple(history), grid, fields, references, path,
                     str(root) if directory else "", tolerance_pct)


def changes(previous, current, drive):
    """Largest changes (%) relative to the previous mesh, including open-port heat.

    Include every unit excitation as well as the requested drive. A tiny
    absolute floor per quantity prevents noise at a true zero dominating.
    """
    def worst(a, b):
        scale = max(np.max(np.abs(a)), np.max(np.abs(b)), 1e-30)
        return 100*float(np.max(abs(b-a) / np.maximum(abs(a), 1e-9 * scale)))

    z, w = previous.impedance, current.impedance
    tests = [*np.eye(len(z)), np.asarray(drive, complex)]
    current_pct = max(
        100 * np.max(abs((current.currents - previous.currents) @ x)) /
        max(np.max(abs(x)), 1.e-30) for x in tests)
    return {
        "I": float(current_pct),
        "R": worst(z.real, w.real),
        "L": worst(z.imag, w.imag),
        "Foil": max(worst(previous.heat_mw(x), current.heat_mw(x)) for x in tests),
        "Total": max(worst(previous.heat_mw(x).sum(), current.heat_mw(x).sum()) for x in tests),
    }
