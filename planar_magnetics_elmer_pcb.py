"""Routed PCB winding studies with the 3D Elmer harmonic solver.

PCB z = 0 is the bottom surface. Dimensions in mm unless noted. Positive
peak phasors enter IN at the wall. Circuit matrices include both leads.
"""
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
import tempfile
import time

import numpy as np

from planar_magnetics_elmer import Level, Solution, Study, _check_stop, _run, find_solver
from planar_magnetics_elmer3d import _drives, _check_basis, _LIMITS


@dataclass(frozen=True)
class PCBMesh:
    through: int = 1
    angular: int = 24
    via_sides: int = 6
    radial: int = 2
    air: int = 1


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


_MAP_HEAT = "Map vs region heat (%)"
_MAP_LIMITS = {"Projected current (A)": .01, "Current at cuts (A)": .01, _MAP_HEAT: 1.}


def _mesh_name(mesh):
    return next((key for key, value in PRESETS.items() if value == mesh), "Custom")


def _reduce(folder, design, grid, drives):
    from planar_magnetics_elmer_pcb_deck import read_results
    from planar_magnetics_elmer_pcb_fields import read_fields

    current, voltage, loss, energy = read_results(folder, design, grid, drives)
    fields = read_fields(folder, design, grid)
    # One massive component for each whole winding. The first p columns
    # are unit port excitations. Neither turns nor mirror factors enter Z.
    z = voltage[:, :len(design.model.names)]
    result, checks = _check_basis(design.model, drives, current, voltage, loss, energy,
                                  z, fields.grams, fields.projected, fields.cuts, _MAP_HEAT)
    return result, checks, fields


def solve(design, meshes=(PRESETS["A"],), *, executable="", output=None,
          progress=None, cancel=None, timeout=7200., tolerance_pct=1., compare=True):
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
    if not meshes or len(set(meshes)) != len(meshes):
        raise ValueError("Provide at least one mesh and omit duplicate settings.")
    if not (0 < tolerance_pct <= 100 and np.isfinite(timeout) and timeout > 0):
        raise ValueError("Use a positive timeout and a mesh tolerance between 0 and 100%.")
    path = find_solver(executable)
    report = progress or (lambda message: None)
    drives = _drives(len(design.model.names))
    refs, note, history = {}, "", []
    prefix = "studio-elmer-pcb-"
    ctx = (nullcontext(tempfile.mkdtemp(prefix=prefix, dir=Path(output).resolve())) if output
           else tempfile.TemporaryDirectory(prefix=prefix))
    with ctx as root:
        for k, mesh in enumerate(meshes, 1):
            _check_stop(cancel)
            folder = Path(root)/f"grid_{k:02d}"
            start = time.monotonic()
            label = f"Mesh {_mesh_name(mesh)} ({k}/{len(meshes)})"
            report(f"{label}  ·  Meshing routed conductors and checking connectivity")
            grid = make_grid(design, mesh)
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
            history.append(Level(mesh, grid.ids.size, result, checks, time.monotonic()-start))
        _check_stop(cancel)
        if compare:
            name = reference_name(design)
            report(f"Computing {name} with leads to the same wall")
            try:
                refs[name] = reference(design)
            except UnsupportedReference as exc:
                note = str(exc)
        _check_stop(cancel)
        return PCBStudy(design.model, tuple(history), grid, fields, refs, path,
                        str(root) if output else "", tolerance_pct, design, note)


def mesh_rows(study, drive):
    from planar_magnetics_elmer_pcb_report import mesh_rows as rows
    return rows(study, drive)


def tables(study, drive):
    from planar_magnetics_elmer_pcb_report import tables as report
    return report(study, drive)


def export(study, drive, delimiter=","):
    from planar_magnetics_elmer_pcb_report import export as save
    return save(study, drive, delimiter)
