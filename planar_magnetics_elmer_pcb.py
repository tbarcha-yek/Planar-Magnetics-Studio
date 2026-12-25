"""Routed PCB winding studies with the 3D Elmer harmonic solver.

PCB z = 0 is the bottom surface. Dimensions in mm unless noted. Positive
peak phasors enter IN at the wall. Circuit matrices include both leads.
"""
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
import tempfile
import time

import numpy as np

from planar_magnetics_elmer import Level, Solution, Study, _check_stop, _run, find_solver
from planar_magnetics_elmer3d import _drives, _check_basis, _LIMITS
from planar_magnetics_elmer_adaptive import Adaptive
from planar_magnetics_elmer3d_heat import elemental_heat, verify_distribution
from planar_magnetics_elmer_pcb_convergence import compare as compare_levels


@dataclass(frozen=True)
class PCBMesh:
    through: int = 1
    angular: int = 24
    via_sides: int = 6
    radial: int = 2
    air: int = 1
    # Optional physical foil labels. The remaining copper uses 'through'.
    depth_labels: tuple = ()
    depth_count: int = 0


def depth_series(seed, labels, counts=(2, 4, 8)):
    """Hold the planar seed and other foil depths fixed across a nested sweep."""
    if not isinstance(seed, PCBMesh) or seed.depth_count or seed.depth_labels:
        raise ValueError("Start the depth series with an untargeted PCB mesh.")
    if isinstance(labels, str):
        labels = tuple(x.strip().upper() for x in labels.split(","))
    else:
        labels = tuple(labels)
    meshes = tuple(replace(seed, depth_labels=labels, depth_count=n) for n in counts)
    if not labels or len(meshes) < 2:
        raise ValueError("Choose at least one copper layer and two thickness resolutions.")
    _depth_plan(meshes)
    return meshes


def _depth_plan(meshes):
    from planar_magnetics_elmer_pcb_mesh import _check_mesh

    for mesh in meshes:
        _check_mesh(mesh)
    if not any(m.depth_count for m in meshes):
        return False
    for a, b in zip(meshes, meshes[1:]):
        if not a.depth_count or b != replace(a, depth_count=2*a.depth_count):
            raise ValueError("Each depth step must double the count on the same layers "
                             "and keep the remaining mesh settings fixed.")
    return True


PRESETS = {"A": PCBMesh(), "B": PCBMesh(2, 24, 6, 2, 1),
           "C": PCBMesh(2, 28, 8, 3, 1), "D": PCBMesh(2, 28, 8, 6, 1)}


@dataclass(frozen=True)
class PCBDesign:
    model: object
    d: object
    plan: object
    stack: object
    core: object
    mat: object
    gap_mm: float
    t_adh_um: float
    pcb_bottom_clearance_mm: object


def from_design(d, plan, stack, core, mat, frequency_hz, temperature_c, gap_mm=0.,
                t_adh_um=0., pcb_bottom_clearance_mm=None):
    """Capture material and layer data with the same conventions as the ring studies."""
    from planar_magnetics_elmer_design import from_design as parameters
    model = parameters(d, plan, stack, core, mat, frequency_hz, temperature_c,
                       gap_mm, t_adh_um, pcb_bottom_clearance_mm)
    return PCBDesign(model, d, plan, stack, core, mat, gap_mm, t_adh_um, pcb_bottom_clearance_mm)


@dataclass(frozen=True)
class Solid:
    label: str
    port: int
    kind: str
    low: float
    high: float
    shape: object


@dataclass(frozen=True)
class Layout:
    bounds: tuple
    solids: tuple


@dataclass(frozen=True)
class PCBGrid:
    xy_mm: np.ndarray
    triangles: np.ndarray
    z_mm: np.ndarray
    ids: np.ndarray
    regions: tuple

    @property
    def patches(self):
        return self.triangles


@dataclass(frozen=True)
class PCBStudy(Study):
    design: PCBDesign
    comparison_note: str = ""
    adaptive: Adaptive = None
    adaptive_drive: tuple = None
    run_target_pct: float = None
    stop_reason: str = ""
    marks: tuple = ()  # accepted conductor-side marks leading to each mesh
    work_bounds: tuple = ()  # signed real/reactive power discrepancy ranges by mesh


_MAP_HEAT = "Map vs region heat (%)"
_MAP_LIMITS = {"Projected current (A)": .01, "Current at cuts (A)": .01, _MAP_HEAT: 1.}
_WORK = "Complex work (µΩ)"
_WORK_LIMIT = 50.


def _mesh_name(mesh):
    if mesh.depth_count:
        return f"T{mesh.depth_count}"
    return next((key for key, value in PRESETS.items() if value == mesh), "Custom")


def _work_bounds(model, solution, fields):
    """All-drive relative power extrema. Singular reference forms have no grade."""
    if getattr(fields, "magnetic", None) is None:
        return ()
    t = solution.currents.conj().T @ solution.impedance
    g = fields.grams.sum(axis=0)
    x = (2*np.pi*model.frequency_hz)*fields.magnetic
    bounds = []
    for volume, ref in ((g, (t+t.conj().T)/2), (x, (t-t.conj().T)/(2j))):
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                w = np.linalg.solve(np.linalg.cholesky(ref), np.eye(len(t)))
                a = w @ (volume-ref) @ w.conj().T
                values = 100*np.linalg.eigvalsh((a+a.conj().T)/2)
                if not np.isfinite(values).all():
                    raise FloatingPointError
            bounds.append((float(values[0]), float(values[-1])))
        except (np.linalg.LinAlgError, FloatingPointError):
            bounds.append((None, None))
    return tuple(bounds)


def _reduce(folder, design, grid, drives):
    from planar_magnetics_elmer_pcb_deck import read_results
    from planar_magnetics_elmer_pcb_fields import read_fields

    diagnostics = {}
    current, voltage, loss, energy = read_results(folder, design, grid, drives, diagnostics=diagnostics)
    fields = read_fields(folder, design, grid)
    # One massive component for each whole winding. The first p columns
    # are unit port excitations. Neither turns nor mirror factors enter Z.
    z = voltage[:, :len(design.model.names)]
    result, checks = _check_basis(design.model, drives, current, voltage, loss, energy,
                                  z, fields.grams, fields.projected, fields.cuts, _MAP_HEAT)
    verify_distribution(checks, diagnostics, _MAP_HEAT, _MAP_LIMITS[_MAP_HEAT])
    # Validate cross terms as well as self terms using the full B and J
    # fields. Circuit currents are measured, not assumed to be exactly 1 A.
    work = fields.grams.sum(axis=0) + 2j*np.pi*design.model.frequency_hz*fields.magnetic
    delta = float(np.max(abs(work - result.currents.conj().T @ z)) * 1.e6)
    if not np.isfinite(delta):
        raise ValueError("Non-finite PCB complex work discrepancy.")
    checks[_WORK] = delta
    return result, checks, fields


def _label(study, index):
    name = _mesh_name(study.levels[index].mesh)
    return f"{name}.{index}" if study.adaptive else name


def _fields_ok(level):
    default = np.inf if level.mesh.depth_count else 0.
    return (0 <= level.checks.get(_WORK, default) < _WORK_LIMIT
            and all(0 <= level.checks.get(key, np.inf) <= limit
                    for key, limit in _MAP_LIMITS.items()))


def _grade(grid, before, after, drive, target, streak, original=None):
    """A mesh change is meaningful only when both field audits passed."""
    changes = compare_levels(grid, before.solution, after.solution, drive, original=original,
                             depth=bool(after.mesh.depth_count))
    clean = _fields_ok(before) and _fields_ok(after)
    stable = clean and after.cells > before.cells and max(c.percent for c in changes) < target
    return changes, streak+1 if stable else 0


def solve(design, meshes=(PRESETS["A"],), *, executable="", output=None,
          progress=None, cancel=None, timeout=7200., tolerance_pct=1., compare=True,
          adaptive=None, adaptive_drive=None):
    """Solve at fixed frequency and temperature. Keep a fresh raw folder on request.

    Each level's Solution contains terminal I, wall impedance and heat forms
    per copper region, in the same order as grid.regions. Only the last grid
    retains the full vector fields.
    """
    from planar_magnetics_elmer_pcb_deck import write_deck
    from planar_magnetics_elmer_pcb_io import write_mesh
    from planar_magnetics_elmer_pcb_mesh import make_grid
    from planar_magnetics_elmer_pcb_reference import reference, reference_name, UnsupportedReference

    _check_stop(cancel)
    meshes = tuple(meshes)
    depth = _depth_plan(meshes)
    if not meshes or len(set(meshes)) != len(meshes):
        raise ValueError("Provide at least one mesh and omit duplicate settings.")
    if not (0 < tolerance_pct <= 100 and np.isfinite(timeout) and timeout > 0):
        raise ValueError("Use a positive timeout and a mesh tolerance between 0 and 100%.")
    if adaptive is not None:
        if depth:
            raise ValueError("Study through-thickness and adaptive edge refinement separately.")
        if not isinstance(adaptive, Adaptive) or len(meshes) != 1:
            raise ValueError("Adaptive PCB refinement requires one starting mesh and Adaptive limits.")
        adaptive.validate()
        if adaptive_drive is not None:
            u = np.asarray(adaptive_drive, complex)
            if u.shape != (len(design.model.names),) or not np.isfinite(u).all():
                raise ValueError("Supply a finite adaptive drive for each port.")
            adaptive_drive = tuple(u)
    elif adaptive_drive is not None:
        raise ValueError("An adaptive drive requires adaptive refinement.")
    path = find_solver(executable)
    report = progress or (lambda message: None)
    if depth:
        # Check every requested subdivision before paying for the first
        # solve. Each transition reuses one triangulation and material map.
        from planar_magnetics_elmer_pcb_mesh import depth_grids
        _check_stop(cancel)
        fixed_grids = depth_grids(design, meshes)
    drives = _drives(len(design.model.names))
    refs, note, history, bounds = {}, "", [], []
    prefix = "studio-elmer-pcb-"
    ctx = (nullcontext(tempfile.mkdtemp(prefix=prefix, dir=Path(output).resolve())) if output
           else tempfile.TemporaryDirectory(prefix=prefix))
    with ctx as root:
        total = adaptive.max_passes if adaptive else len(meshes)
        streak, marks, reason = 0, [], ""
        for k in range(1, total+1):
            mesh = meshes[0] if adaptive else meshes[k-1]
            _check_stop(cancel)
            folder = Path(root)/f"grid_{k:02d}"
            start = time.monotonic()
            label = f"Mesh {_mesh_name(mesh)} ({k}/{total})"
            report(f"{label}  ·  Meshing routed conductors and checking connectivity")
            if not adaptive or k == 1:
                grid = fixed_grids[k-1] if depth else make_grid(design, mesh)
                if adaptive and grid.ids.size > adaptive.max_cells:
                    raise ValueError(f"Starting mesh has {grid.ids.size:,} cells, above the "
                                     f"{adaptive.max_cells:,} cell limit. Choose a smaller seed.")
                marks.append(())
            else:
                from planar_magnetics_elmer_pcb_refine import refine
                candidate, marked, reason = refine(design.model, grid, fields, drives, adaptive)
                if candidate is None:
                    break  # retain the last fully solved grid and its own fields
                if not grid.ids.size < candidate.ids.size <= adaptive.max_cells:
                    raise ValueError("Invalid adaptive mesh growth.")
                marks.append(marked)
                grid = candidate
                report(f"{label}  ·  Refining {len(marked)} conductor faces")
                _check_stop(cancel)
            parts = tuple((r.kind, r.port, r.label) for r in grid.regions)
            if k == 1:
                baseline = parts
            elif parts != baseline:
                raise ValueError("PCB copper identities changed during refinement.")
            write_mesh(folder/"mesh", grid)
            write_deck(folder, design, grid, drives)
            label += f"  ·  {grid.ids.size:,} cells"
            report(f"{label}  ·  Solving {drives.shape[1]} harmonic drives")
            _check_stop(cancel)
            _run(path, folder, cancel, timeout, three_d=True)
            _check_stop(cancel)
            report(f"{label}  ·  Checking power and integrating fields")
            result, checks, fields = _reduce(folder, design, grid, drives)
            bounds.append(_work_bounds(design.model, result, fields))
            if checks.get(_WORK, 0.) >= _WORK_LIMIT:
                report(f"{label}  ·  Review complex work discrepancy "
                       f"({checks[_WORK]:.5g} µΩ, target < {_WORK_LIMIT:g} µΩ)")
            if elemental_heat(checks):
                report(f"{label}  ·  Verified elemental heat against eddy power and loss.dat")
            history.append(Level(mesh, grid.ids.size, result, checks, time.monotonic()-start))
            if adaptive:
                if not _fields_ok(history[-1]):
                    reason = "Field checks require review. Stopped before further refinement."
                    break
                if k > 1:
                    changes, streak = _grade(grid, history[-2], history[-1], adaptive_drive,
                                             tolerance_pct, streak)
                    worst = max(changes, key=lambda c: c.percent)
                    report(f"{label}  ·  Largest change {worst.percent:.3g}% on "
                           f"{worst.worst} ({worst.metric}, {worst.drive})")
                    if streak >= 2:
                        reason = "Two successive refinements below target."
                        break
                if k == total:
                    reason = "Pass limit reached before two successive changes below target."
        _check_stop(cancel)
        if reason:
            report(reason)
        if compare:
            name = reference_name(design)
            report(f"Computing {name} with leads to the same wall")
            try:
                refs[name] = reference(design)
            except UnsupportedReference as exc:
                note = str(exc)
        _check_stop(cancel)
        return PCBStudy(design.model, tuple(history), grid, fields, refs, path,
                        str(root) if output else "", tolerance_pct, design, note,
                        adaptive, adaptive_drive, tolerance_pct, reason, tuple(marks), tuple(bounds))


def mesh_rows(study, drive):
    from planar_magnetics_elmer_pcb_report import mesh_rows as rows
    return rows(study, drive)


def tables(study, drive):
    from planar_magnetics_elmer_pcb_report import tables as report
    return report(study, drive)


def export(study, drive, delimiter=","):
    from planar_magnetics_elmer_pcb_report import export as save
    return save(study, drive, delimiter)
