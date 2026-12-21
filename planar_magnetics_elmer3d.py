"""Optional 3D harmonic analysis of continuous rings and separate return legs.

Coordinates in Grid3D use mm. The Elmer files use SI. Port and foil currents
are peak phasors. Native sector integrals supply the heat, and quadrature
of the exported vector fields supplies a separate check and spatial maps.
"""
from contextlib import nullcontext
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
import tempfile
import time

import numpy as np

from planar_magnetics_elmer import (
    Level, Solution, Study, _check_stop, _run, _terminals, find_solver,
)


@dataclass(frozen=True)
class Mesh3D:
    through: int = 2
    radial: int = 12
    angular: int = 9
    air: int = 1
    far_mm: float = 120.


PRESETS = {"A": Mesh3D(), "B": Mesh3D(3, 20, 12, 1),
           "C": Mesh3D(4, 20, 12, 2), "D": Mesh3D(4, 20, 15, 2)}


@dataclass(frozen=True)
class Grid3D:
    xy_mm: np.ndarray
    patches: tuple  # CCW triangle/quad node indices in the positive quadrant
    zones: np.ndarray  # 0 air, 1 annulus, 2 center post, 3 return leg
    yoke: np.ndarray  # covered by the plate at the top and bottom
    z_mm: np.ndarray
    ids: np.ndarray  # [slab, patch], bodies 1..N copper, N+1 air, N+2 ferrite


@dataclass(frozen=True)
class Study3D(Study):
    core: object


def _drives(n):
    """Unit ports, then quadrature and opposition for each pair of ports."""
    unit = np.eye(n, dtype=complex)
    steps = list(unit)
    for a, b in combinations(unit, 2):
        steps.extend((a + 2j*b, a - 2*b))
    return np.column_stack(steps)


def _loss_forms(loss_mw, n):
    """Polarize Elmer's individual volume integrals, preserving phase.

    For a + 2j b the cross term of uᴴ G u is -4 Im(Gab).
    For a - 2 b it is -4 Re(Gab). Each column is a separate harmonic solve.
    """
    heat = np.asarray(loss_mw, float)/500.
    if (heat.ndim != 2 or heat.shape[1] != n*n or not np.isfinite(heat).all()
            or np.any(heat < 0)):
        raise ValueError("Invalid Elmer 3D foil heat basis.")
    forms = np.zeros((len(heat), n, n), complex)
    diag = np.arange(n)
    forms[:, diag, diag] = heat[:, :n]
    for k, (a, b) in enumerate(combinations(range(n), 2)):
        base = heat[:, a] + 4*heat[:, b]
        q, opp = heat[:, n+2*k:n+2*k+2].T
        forms[:, a, b] = ((base-opp) + 1j*(base-q))/4
        forms[:, b, a] = forms[:, a, b].conj()
    # Intermediate body integrals are printed with seven significant digits.
    values = np.linalg.eigvalsh(forms)
    if np.any(values[:, 0] < -5.e-6*values[:, -1]):
        raise ValueError("A 3D foil loss matrix is not passive. Check native body output.")
    return forms


# A native circuit failure invalidates the basis. The separate VTU projection
# is approximate, so report its residuals and flag a poor map for review.
_LIMITS = {
    "Current superposition (A)": 1.e-6,
    "Voltage superposition (V)": 1.e-6,
    "R reciprocity (%)": .1,
    "L reciprocity (%)": .1,
    "Terminal vs volume power (%)": .1,
    "Magnetic energy (%)": .1,
    "Loss matrix vs ports (%)": .1,
}
_MAP_LIMITS = {
    "Projected current (A)": .01,
    "Current at cuts (A)": .02,
    "Map vs foil heat (%)": 1.,
}


def _audit(model, drives, current, voltage, loss, energy, fields):
    """Check all source steps, both matrix triangles and every foil separately."""
    n = len(model.names)
    i, v = current[:, :n], voltage[:, :n]
    z = _terminals(model, i, v)
    return _check_basis(model, drives, current, voltage, loss, energy, z,
                        fields.grams, fields.reconstructed, fields.cuts)


def _check_basis(model, drives, current, voltage, loss, energy, z, mapped_grams,
                 projected, cuts, map_label="Map vs foil heat (%)"):
    """Audit the complete loss basis for either ring or connected PCB circuits."""
    n = len(model.names)
    i, v = current[:, :n], voltage[:, :n]
    forms = _loss_forms(loss, n)
    result = Solution(z, i, forms)
    for matrix in (z.real, z.imag):
        if (not np.all(np.diag(matrix) > 0)
                or np.linalg.eigvalsh((matrix+matrix.T)/2).min() < -1.e-8*np.diag(matrix).max()):
            raise ValueError("Non-passive Elmer 3D port matrix.")

    def relative(residual, scale):
        diag = np.diag(scale)
        return 100*float(np.max(abs(residual)/np.sqrt(np.outer(diag, diag))))

    def percent(a, b):
        return 100*float(np.max(abs(a-b) / np.maximum(abs(b), 1.e-10*np.max(abs(b)) + 1.e-30)))

    # Peak phasors. Elmer's magnetic energy here is 1/2 Re(IᴴLI).
    va = (current.conj()*voltage).sum(axis=0)
    mapped = 500*np.einsum('is,fij,js->fs', drives.conj(), mapped_grams, drives).real
    errors = {
        "Current superposition (A)": float(abs(current-i@drives).max()),
        "Voltage superposition (V)": float(abs(voltage-v@drives).max()),
        "R reciprocity (%)": relative(z.real-z.real.T, z.real),
        "L reciprocity (%)": relative(z.imag-z.imag.T, z.imag),
        "Terminal vs volume power (%)": percent(500*va.real, loss.sum(axis=0)),
        "Magnetic energy (%)": percent(va.imag, 4*np.pi*model.frequency_hz*energy),
        "Loss matrix vs ports (%)": relative(forms.sum(axis=0)-(z+z.conj().T)/2, z.real),
        "Projected current (A)": float(abs(projected@drives-current).max()),
        "Current at cuts (A)": float(abs(cuts@drives-current).max()),
        map_label: percent(mapped, loss),
    }
    for key, value in errors.items():
        if not np.isfinite(value) or value > _LIMITS.get(key, np.inf):
            raise ValueError(f"Elmer 3D check failed for {key} ({value:.4g}). "
                             "Inspect the mesh, circuit and solver log.")
    return result, errors


def _mesh_name(mesh):
    return next((key for key, value in PRESETS.items() if value == mesh),
                f"{mesh.through}×{mesh.radial}×{mesh.angular} / {mesh.air}")


def _reduce(folder, model, grid, drives):
    from planar_magnetics_elmer3d_deck import read_results
    from planar_magnetics_elmer3d_fields import read_fields

    native = read_results(folder, model, drives)
    fields = read_fields(folder, model, grid, drives)
    result, checks = _audit(model, drives, *native, fields)
    return result, checks, fields


def solve(model, core, meshes=(PRESETS["A"],), *, executable="", output=None,
          progress=None, cancel=None, timeout=3600., tolerance_pct=1., compare=True):
    """Run a fresh serial study. Keep raw decks under output only if requested."""
    from planar_magnetics_elmer3d_deck import write_deck
    from planar_magnetics_elmer3d_mesh import make_grid, write_mesh
    from planar_magnetics_elmer3d_reference import reference, reference_name

    _check_stop(cancel)
    path = find_solver(executable)
    report = progress or (lambda message: None)
    if not (0 < tolerance_pct <= 100 and np.isfinite(timeout) and timeout > 0):
        raise ValueError("Use a positive timeout and a mesh tolerance between 0 and 100%.")
    meshes = tuple(meshes)
    if not meshes or len(set(meshes)) != len(meshes):
        raise ValueError("Use at least one mesh and omit duplicate settings.")
    grids = [make_grid(model, core, mesh) for mesh in meshes]
    drives = _drives(len(model.names))
    references = {}
    if compare:
        name = reference_name(model, core)
        report(f"Computing {name} on the same continuous rings")
        references[name] = reference(model, core)
    history = []
    _check_stop(cancel)
    prefix = "studio-elmer3d-"
    ctx = (nullcontext(tempfile.mkdtemp(prefix=prefix, dir=Path(output).resolve())) if output
           else tempfile.TemporaryDirectory(prefix=prefix))
    with ctx as root:
        for k, (mesh, grid) in enumerate(zip(meshes, grids), 1):
            _check_stop(cancel)
            folder = Path(root)/f"grid_{k:02d}"
            start = time.monotonic()
            label = f"Mesh {_mesh_name(mesh)} ({k}/{len(meshes)})  ·  {grid.ids.size:,} cells"
            report(f"{label}  ·  Writing mesh and circuit")
            write_mesh(folder/"mesh", grid)
            write_deck(folder, model, drives)
            report(f"{label}  ·  Solving {drives.shape[1]} harmonic source steps")
            _run(path, folder, cancel, timeout, three_d=True)
            _check_stop(cancel)
            report(f"{label}  ·  Checking ports and integrating fields")
            result, checks, fields = _reduce(folder, model, grid, drives)
            history.append(Level(mesh, grid.ids.size, result, checks, time.monotonic()-start))
        _check_stop(cancel)
        return Study3D(model, tuple(history), grids[-1], fields, references, path,
                       str(root) if output else "", tolerance_pct, core)


def mesh_rows(study, drive):
    from planar_magnetics_elmer_report import mesh_rows as rows
    return rows(study, drive, label=_mesh_name)


def tables(study, drive):
    """Keep native body totals separate from field-derived exposure estimates."""
    from planar_magnetics_elmer_report import comparison_tables
    yield from comparison_tables(study, drive, current_names=["Studio"]*len(study.references))
    fields = study.fields
    heat = fields.density(drive)*fields.volumes_mm3
    covered = study.grid.yoke[fields.patch_ids]
    rows = []
    labels = ("Total", *study.model.labels)
    for label, values in zip(labels, (heat.sum(axis=0), *heat)):
        under, outside = values[covered].sum(), values[~covered].sum()
        total = under+outside
        rows.append((label, under, outside, total, 100*outside/total if total > 0 else None))
    yield "Yoke exposure", ("Foil", "Under (mW)", "Outside (mW)", "Map total (mW)", "Outside %"), rows
    yield "Convergence", ("Mesh", "Cells", "mW", "R %", "L %", "I %", "Foil %", "Total %",
                          "Time (s)", "Change"), mesh_rows(study, drive)
    checks = []
    limits = {**_LIMITS, **_MAP_LIMITS}
    for level in study.levels:
        for key, value in level.checks.items():
            limit = limits[key]
            checks.append((key, _mesh_name(level.mesh), value, limit,
                           "Review" if value > limit else "OK"))
    yield "Checks", ("Residual", "Mesh", "Value", "Limit", "Check"), checks


def _geometry(study, row):
    core = study.core
    row(["Nominal core", core.name, core.assembly_type])
    row(["Width and depth (mm)", core.a_nom, core.bd_nom])
    row(["Post and return radii (mm)", study.model.pole_mm, study.model.return_mm])
    row(["Quarter symmetry", "Full voltage and heat", "Unscaled peak current"])
    row(["Native body integrals", "Losses", "Field quadrature", "Yoke exposure"])
    row(["Mesh", "Through", "Radial", "Angular", "Surroundings", "Far boundary (mm)"])
    for level in study.levels:
        m = level.mesh
        row([_mesh_name(m), m.through, m.radial, m.angular, m.air, m.far_mm])


def export(study, drive, delimiter=","):
    from planar_magnetics_elmer_report import export_report
    return export_report(study, drive, delimiter, tables, "Elmer 3D", _geometry)
