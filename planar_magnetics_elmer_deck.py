"""Native Elmer quadratic annular mesh, harmonic circuit and scalar output.

All calculations of mesh positions are in mm until Grid construction. Foils
are massive conductors. Each series turn has its own current constraint.
The field equations determine sharing between parallel foils of a turn.
"""
from math import ceil, log, log1p, pi
from pathlib import Path
import re

import numpy as np

from planar_magnetics_elmer import Grid


def _graded(start, end, step, ratio):
    """Geometrically increasing cells starting at the refined face."""
    span = abs(end - start)
    if span < 1e-11:
        return np.array([start])
    n = max(1, ceil(log1p(span / step * (ratio - 1)) / log(ratio)))
    values = start + (end - start) * (ratio ** np.arange(n + 1) - 1) / (ratio ** n - 1)
    values[-1] = end  # r = 0 must be exactly on the axis
    return values


def _join(*pieces):
    return np.concatenate([s[:-1] for s in pieces] + [pieces[-1][-1:]])


def _both(a, b, step, ratio):
    m = (a + b) / 2
    return _join(_graded(a, m, step, ratio), _graded(b, m, step, ratio)[::-1])


def _nodes(edges):
    coords = np.empty(2 * len(edges) - 1)
    coords[::2] = edges
    coords[1::2] = (edges[:-1] + edges[1:]) / 2
    return coords * 1e-3


def _validate(model):
    n = len(model.labels)
    if not (1 <= n <= 128 and n == len(model.ports) == len(model.turns)
            == len(model.foil_z_mm) and model.names
            and set(model.ports) == set(range(len(model.names)))
            and all(isinstance(i, (int, np.integer)) for i in model.ports + model.turns)
            and min(model.turns) >= 1):
        raise ValueError("Invalid foil assignment or unsupported count (1–128 foils).")
    if not all(np.isfinite(v) and v > 0 for v in
               (model.frequency_hz, model.mu_r, model.sigma)):
        raise ValueError("Frequency, relative permeability and conductivity must be positive.")
    if not (0 < model.pole_mm <= model.inner_mm < model.outer_mm <= model.return_mm
            < model.shell_mm < np.inf):
        raise ValueError("The annular copper must clear the post and outer return.")
    bottom, top = model.window_mm
    if not (model.extent_mm[0] < bottom < top < model.extent_mm[1]):
        raise ValueError("The core must have a window and two yokes.")
    ceiling = top
    for i, (low, high) in enumerate(model.foil_z_mm):
        if not (bottom - 1e-11 <= low < high <= ceiling + 1e-11 and high-low > 1e-10
                and (i == 0 or ceiling - high > 1e-11)):
            raise ValueError("Copper layers must fit in the window in top-down order.")
        ceiling = low
    for low, high in (model.pole_gap_mm, model.leg_gap_mm):
        if not bottom - 1e-11 <= low <= high <= top + 1e-11:
            raise ValueError("Pole and leg gaps must lie within the window.")
    return n


def make_grid(model, mesh):
    """Conforming r-z mesh. Gap planes may add rows across copper."""
    count = _validate(model)
    n, nr, grade, far = mesh.through, mesh.radial, mesh.grading, mesh.far_mm
    if not (isinstance(n, (int, np.integer)) and 1 <= n <= 32
            and isinstance(nr, (int, np.integer)) and 2 <= nr <= 1024
            and 0 <= grade <= .95):
        raise ValueError("Use 1–32 cells through copper, 2–1024 radial cells and grading 0–0.95.")
    if not (max(model.shell_mm, *map(abs, model.extent_mm)) < far <= 1e6):
        raise ValueError("Far boundary must enclose the core and be at most 1 km away.")
    pole, leg, shell = model.pole_mm, model.return_mm, model.shell_mm
    bottom, top = model.window_mm
    lower, upper = model.extent_mm
    inner, outer = model.inner_mm, model.outer_mm
    ratio = 1 + 1.2 / n
    w = np.linspace(0., 1., nr + 1)
    rim = inner + (outer - inner) * ((1-grade)*w + .5*grade*(1-np.cos(pi*w)))
    step = min(min(b-a for a, b in model.foil_z_mm) / n, rim[1]-rim[0])
    r = _join(_graded(pole, 0., .06/n, ratio)[::-1],
              _both(pole, inner, step, 1+.55/n), rim,
              _both(outer, leg, step, 1+.55/n),
              _both(leg, shell, .1/n, ratio), _graded(shell, far, .2/n, ratio))

    edges = np.array(model.foil_z_mm[::-1]).ravel()
    interior = [np.linspace(a, b, n+1) if i % 2 == 0 else _both(a, b, .09/n, ratio)
                for i, (a, b) in enumerate(zip(edges, edges[1:]))]
    z = _join(_graded(lower, -far, .2/n, ratio)[::-1], _both(lower, bottom, .1/n, ratio),
              _graded(edges[0], bottom, .06/n, ratio)[::-1], *interior,
              _graded(edges[-1], top, .06/n, ratio), _both(top, upper, .1/n, ratio),
              _graded(upper, far, .2/n, ratio))

    # Resolve real gap interfaces even if they cross the middle of a turn.
    # A closed joint introduces no interface in this linear model.
    for lo, hi in (model.pole_gap_mm, model.leg_gap_mm):
        if hi > lo:
            for face in np.linspace(lo, hi, n+1):
                if np.min(np.abs(z - face)) > 1e-11:
                    z = np.insert(z, np.searchsorted(z, face), face)
    if not (np.all(np.diff(r) > 0) and np.all(np.diff(z) > 0)):
        raise ValueError("The requested mesh has coincident or reversed faces.")
    if (len(r)-1) * (len(z)-1) > 250000:
        raise ValueError("Mesh exceeds 250,000 quadratic elements. Reduce mesh density.")

    rc = (r[1:] + r[:-1]) / 2
    zc = ((z[1:] + z[:-1]) / 2)[:, None]

    def outside(span):
        # An element centred on a closed joint still belongs to ferrite.
        return (zc < span[0]) | (zc >= span[1])

    ferrite = ((rc < shell) & (zc > lower) & (zc < upper)
               & (outside(model.window_mm)
                  | ((rc < pole) & outside(model.pole_gap_mm))
                  | ((rc > leg) & outside(model.leg_gap_mm))))
    ids = np.where(ferrite, count+2, count+1)
    for i, (lo, hi) in enumerate(model.foil_z_mm, 1):
        cells = (zc > lo) & (zc < hi) & (rc > inner) & (rc < outer)
        if np.count_nonzero(cells) < nr*n or np.any(ids[cells] != count + 1):
            raise ValueError(f"Unresolved or overlapping copper on {model.labels[i-1]}.")
        ids[cells] = i
    return Grid(_nodes(r), _nodes(z), ids)


def write_mesh(folder, grid):
    """Elmer 409 quadrilaterals and ordered, parented 203 boundary edges."""
    folder = Path(folder)
    x, y, ids = grid.r, grid.z, grid.ids
    ny, nx = ids.shape
    if (not (nx and ny and len(x) == 2*nx+1 and len(y) == 2*ny+1)
            or not np.issubdtype(ids.dtype, np.integer)
            or ids.min() != 1 or len(np.unique(ids)) != ids.max()
            or not np.all(np.diff(x) > 0) or not np.all(np.diff(y) > 0)):
        raise ValueError("Invalid quadratic mesh dimensions, coordinates or body IDs.")
    folder.mkdir(exist_ok=True, parents=True)
    nn = len(x)*len(y)
    nodes = np.arange(1, nn+1).reshape(len(y), len(x))
    elems = np.arange(1, nx*ny+1).reshape(ids.shape)
    boundary = []

    def edge(a, parents, tag):
        for u, v, w, p in zip(a[::2], a[2::2], a[1::2], parents):
            boundary.append(f'{len(boundary)+1} {tag} {p} 0 203 {u} {v} {w}\n')

    edge(nodes[0, :], elems[0, :], 1)
    edge(nodes[:, -1], elems[:, -1], 2)
    edge(nodes[-1, ::-1], elems[-1, ::-1], 3)
    edge(nodes[::-1, 0], elems[::-1, 0], 4)
    nb = len(boundary)
    (folder/'mesh.header').write_text(f'{nn} {nx*ny} {nb}\n2\n409 {nx*ny}\n203 {nb}\n',
                                      encoding='ascii')
    (folder/'mesh.boundary').write_text(''.join(boundary), encoding='ascii')
    with (folder/'mesh.nodes').open('w', encoding='ascii') as f:
        for row, z in zip(nodes, y):
            for i, r in zip(row, x):
                f.write(f'{i} -1 {r:.17g} {z:.17g} 0\n')
    with (folder/'mesh.elements').open('w', encoding='ascii') as f:
        stride = len(x)
        for e, k, v in zip(elems.flat, ids.flat, nodes[:-1:2, :-1:2].flat):
            f.write(f'{e} {k} 409 {v} {v+2} {v+2+2*stride} {v+2*stride} '
                    f'{v+1} {v+2+stride} {v+1+2*stride} {v+stride} {v+1+stride}\n')


def _circuit(model, drive):
    """One equation per foil. Current sum for each turn, equal V for peers."""
    n = len(model.labels)
    m = 2*n
    drive = np.asarray(drive, dtype=complex)
    if drive.shape != (len(model.names),) or not np.isfinite(drive).all():
        raise ValueError("Provide one finite complex phasor per winding.")
    out = ['$ Circuits = 1', f'$ C.1.variables = {m}', f'$ C.1.perm = zeros({m})']
    out.extend(f'$ C.1.{s} = zeros({m},{m})' for s in ('A', 'B', 'Mre', 'Mim'))
    for k in range(m):
        out.append(f'$ C.1.name.{k+1} = "{"iv"[k//n]}_component({k%n+1})"')

    groups = {}
    for i, key in enumerate(zip(model.ports, model.turns)):
        groups.setdefault(key, []).append(i)
    sources = ['Body Force 1']
    for (port, _), peers in groups.items():
        first = peers[0]
        out.extend(f'$ C.1.B({first},{j}) = 1' for j in peers)
        for j in peers[1:]:
            out.append(f'$ C.1.B({j},{n+first}) = 1')
            out.append(f'$ C.1.B({j},{n+j}) = -1')
        amp = drive[port]
        if amp:
            name = f'amp{first+1}'
            out.append(f'$ C.1.source.{first+1} = "{name}"')
            sources.extend([f'  {name} Re = Real {float(amp.real)}',
                            f'  {name} Im = Real {float(amp.imag)}'])
    return '\n'.join(out + sources + ['End', ''])


def sif(model, drive):
    """One harmonic solve, SI units. Only generated numeric IDs enter the SIF."""
    n = _validate(model)
    header = f"""\
Header
  Mesh DB "." "mesh"
End
Simulation
  Max Output Level = 5
  Coordinate System = Axi Symmetric
  Simulation Type = Steady
  Steady State Max Iterations = 1
  Angular Frequency = {2*pi*model.frequency_hz}
End
Constants
  Permeability Of Vacuum = 1.256637061435917e-6
End
Solver 1
  Exec Solver = Always
  Equation = Circuits
  Variable = X
  No Matrix = Logical True
  Procedure = "CircuitsAndDynamics" "CircuitsAndDynamicsHarmonic"
End
Solver 2
  Equation = "Mag"
  Variable = A[A re:1 A im:1]
  Procedure = "MagnetoDynamics2D" "MagnetoDynamics2DHarmonic"
  Export Lagrange Multiplier = Logical True
  Linear System Solver = Direct
  Linear System Direct Method = UMFPACK
  Linear System Complex = Logical True
  Linear System Symmetric = Logical False
  Linear System Abort Not Converged = True
End
Solver 3
  Exec Solver = Always
  Equation = Circuits Output
  Procedure = "CircuitsAndDynamics" "CircuitsOutput"
End
Solver 4
  Exec Solver = Always
  Equation = Scalars
  Procedure = "SaveData" "SaveScalars"
  Filename = scalars.dat
End
Solver 5
  Exec Solver = Always
  Equation = ResultOutput
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = fields
  Vtu Format = Logical True
  Binary Output = Logical True
  Single Precision = Logical False
  Save Geometry Ids = Logical True
End
Equation 1
  Active Solvers(2) = 1 2
End
Material 1
  Name = copper
  Electric Conductivity = {float(model.sigma)}
  Relative Permeability = 1.0
End
Material 2
  Name = air
  Electric Conductivity = 0.0
  Relative Permeability = 1.0
End
Material 3
  Name = ferrite
  Electric Conductivity = 0.0
  Relative Permeability = {float(model.mu_r)}
End
Boundary Condition 1
  Target Boundaries(4) = 1 2 3 4
  A Re = Real 0.0
  A Im = Real 0.0
End
"""
    bodies = []
    for k in range(1, n+3):
        bodies.append(f"""Body {k}
  Target Bodies(1) = {k}
  Equation = 1
  Material = {max(1, k-n+1)}
  Body Force = 1
End
""")
        if k <= n:
            bodies.append(f"""Component {k}
  Name = String foil{k}
  Master Bodies = Integer {k}
  Coil Type = String Massive
  Number Of Turns = Real 1.0
End
""")
    return header + ''.join(bodies) + _circuit(model, drive)


def solution(path, nfoils):
    """Read a single completed solve by column identity, never column order."""
    path = Path(path)
    metadata = (path/'scalars.dat.names').read_text(encoding='utf-8', errors='replace')
    columns = re.findall(r'^\s*(\d+):\s*res:\s*(.+)$', metadata.lower(), re.M)
    data = np.loadtxt(path/'scalars.dat', ndmin=2)
    if data.shape != (1, len(columns)) or not np.isfinite(data).all():
        raise ValueError("Expected one complete, finite Elmer scalar result.")
    names = [name.strip() for _, name in columns]
    indices = [int(i) for i, _ in columns]
    if len(set(names)) != len(names) or sorted(indices) != list(range(1, len(columns)+1)):
        raise ValueError("Ambiguous Elmer scalar names or column indices.")
    scalars = {name: data[0, i-1] for name, i in zip(names, indices)}

    def vec(key):
        return np.array([complex(scalars[f'{key}_component({i}) re'],
                                 scalars[f'{key}_component({i}) im'])
                         for i in range(1, nfoils+1)])

    try:
        return vec('i'), vec('v')
    except KeyError as exc:
        raise ValueError(f"Missing circuit output {exc} in Elmer scalar data.") from exc
