"""Native 3D harmonic Elmer circuit for a quadrant of continuous rings.

Each steady step changes the current sources at one frequency. Reuse the
complex factorization of the linear system for all right-hand sides.
"""
from math import pi
from pathlib import Path
import re

import numpy as np

from planar_magnetics_elmer_deck import _validate


def _drives(model, drives):
    _validate(model)
    u = np.asarray(drives, dtype=complex)
    if (u.ndim != 2 or u.shape[0] != len(model.names) or not u.shape[1]
            or not np.isfinite(u).all()):
        raise ValueError("Specify finite peak currents with one row per winding and one column per step.")
    return u


def _groups(model):
    groups = {}
    for i, key in enumerate(zip(model.ports, model.turns)):
        groups.setdefault(key, []).append(i)
    return groups


def _circuit(n, groups, drives):
    """Each group is one imposed current split over equal-voltage components."""
    m = 2*n
    lines = ['$ Circuits = 1', f'$ C.1.variables = {m}', f'$ C.1.perm = zeros({m})']
    lines.extend(f'$ C.1.{s} = zeros({m},{m})' for s in ('A', 'B', 'Mre', 'Mim'))
    for k in range(m):
        lines.append(f'$ C.1.name.{k+1} = "{"iv"[k//n]}_component({k%n+1})"')

    sources = ['Body Force 1']
    for (port, _), rows in groups.items():
        first = rows[0]
        lines.extend(f'$ C.1.B({first},{j}) = 1' for j in rows)
        for j in rows[1:]:
            lines.append(f'$ C.1.B({j},{n+first}) = 1')
            lines.append(f'$ C.1.B({j},{n+j}) = -1')
        name = f'amp{first+1}'
        lines.append(f'$ C.1.source.{first+1} = "{name}"')
        for part, values in (('Re', drives[port].real), ('Im', drives[port].imag)):
            if np.all(values == values[0]):
                sources.append(f'  {name} {part} = Real {float(values[0])}')
            else:
                sources.extend([f'  {name} {part} = Variable Time', '    Real'])
                sources.extend(f'    {k} {v:.17g}' for k, v in enumerate(values, 1))
                sources.append('    End')
    return '\n'.join(lines + sources + ['End', ''])


def _header(model, nsteps, *, elemental=False):
    """Harmonic solver, materials and boundary tags shared by 3D studies."""
    no_average = "\n  Average Within Materials = False" if elemental else ""
    omega = 2*pi*model.frequency_hz
    return f"""\
Header
  Mesh DB "." "mesh"
End
Simulation
  Max Output Level = 6
  Coordinate System = Cartesian 3D
  Coordinate Mapping(3) = 1 2 3
  Simulation Type = Steady
  Steady State Max Iterations = {nsteps}
  Steady State Min Iterations = {nsteps}
  Angular Frequency = {omega}
End
Constants
  Permeability Of Vacuum = 1.256637061435917e-6
End
Solver 1
  Exec Solver = Before All
  Procedure = "WPotentialSolver" "Wsolve"
  Equation = "Wire direction"
  Variable = W
  Linear System Solver = Direct
  Linear System Direct Method = UMFPACK
End
Solver 2
  Exec Solver = Always
  Equation = Circuits
  Procedure = "CircuitsAndDynamics" "CircuitsAndDynamicsHarmonic"
End
Solver 3
  Equation = "MGDynamics"
  Variable = "A[A re:1 A im:1]"
  Procedure = "MagnetoDynamics" "WhitneyAVHarmonicSolver"
  Angular Frequency = {omega}
  Export Lagrange Multiplier = Logical True
  Use Tree Gauge = Logical False
  Linear System Symmetric = Logical False
  Linear System Complex = Logical True
  Linear System Solver = Direct
  Linear System Direct Method = MUMPS
  Linear System Refactorize = Logical False
  Linear System Free Factorization = Logical False
  Linear System Abort Not Converged = True
End
Solver 4
  Equation = "MGDynamicsCalc"
  Procedure = "MagnetoDynamics" "MagnetoDynamicsCalcFields"
  Potential Variable = String "A"
  Calculate Nodal Fields = False
  Calculate Elemental Fields = True
  Calculate Current Density = True
  Calculate Joule Heating = True
  Separate Magnetic Energy = True
  Calculate harmonic peak power = False
  Loss Estimation = True
  Harmonic Loss Filename = File "loss.dat"
  Linear System Solver = Iterative
  Linear System Preconditioning = None
  Linear System Iterative Method = CG
  Linear System Max Iterations = 1000
  Linear System Convergence Tolerance = 1.e-9
End
Solver 5
  Exec Solver = Always
  Equation = Circuits Output
  Procedure = "CircuitsAndDynamics" "CircuitsOutput"
End
Solver 6
  Exec Solver = Always
  Equation = Scalars
  Procedure = "SaveData" "SaveScalars"
  Filename = scalars.dat
End
Solver 7
  Exec Solver = Always
  Equation = ResultOutput
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = fields
  Vtu Format = True
  Binary Output = True
  Single Precision = False
  Save Geometry Ids = True
  Save Bulk Only = True
  {"Discontinuous Galerkin = True" if elemental else "Discontinuous Bodies = True"}{no_average}
End
Equation 1
  Active Solvers(2) = 3 4
End
Equation 2
  Active Solvers(4) = 1 2 3 4
End
Material 1
  Name = copper
  Electric Conductivity = {float(model.sigma)}
  Relative Permeability = 1.
  Harmonic Loss Linear Coefficient = 0.0
  Harmonic Loss Quadratic Coefficient = 0.0
End
Material 2
  Name = air
  Electric Conductivity = 0.0
  Relative Permeability = 1.
End
Material 3
  Name = ferrite
  Electric Conductivity = 0.0
  Relative Permeability = {float(model.mu_r)}
End
Boundary Condition 1
  Target Boundaries(1) = 1
  W = Real 1.0
  A re {{e}} = Real 0
  A im {{e}} = Real 0
End
Boundary Condition 2
  Target Boundaries(1) = 2
  W = Real 0.0
  A re {{e}} = Real 0
  A im {{e}} = Real 0
End
Boundary Condition 3
  Target Boundaries(1) = 3
  A re {{e}} = Real 0
  A im {{e}} = Real 0
End
"""


def write_deck(folder, model, drives, *, elemental=True):
    """Write case.sif for a mesh in folder/mesh. All input quantities are SI."""
    drives = _drives(model, drives)
    header = _header(model, drives.shape[1], elemental=elemental)
    n = len(model.labels)
    bodies = []
    for k in range(1, n+1):
        bodies.append(f"""Body {k}
  Target Bodies(1) = {k}
  Equation = 2
  Material = 1
  Body Force = 1
End
Component {k}
  Name = String ring{k}
  Master Bodies = Integer {k}
  Coil Type = String massive
  Circuit Equation Voltage Factor = Real 1.0
End
""")
    for k, material in ((n+1, 2), (n+2, 3)):
        bodies.append(f"""Body {k}
  Target Bodies(1) = {k}
  Equation = 1
  Material = {material}
End
""")
    (Path(folder)/'case.sif').write_text(header + ''.join(bodies) + _circuit(n, _groups(model), drives),
                                        encoding='ascii')


def _scalars(folder, nsteps, n):
    """Read named scalar columns by explicit index and verify the step sequence."""
    meta = (folder/'scalars.dat.names').read_text(encoding='utf-8', errors='replace')
    columns = re.findall(r'^\s*(\d+):\s*res:\s*(.+)$', meta.lower(), re.M)
    data = np.loadtxt(folder/'scalars.dat', ndmin=2)
    names = [name.strip() for _, name in columns]
    indices = [int(i) for i, _ in columns]
    if (data.shape != (nsteps, len(columns)) or not np.isfinite(data).all()
            or len(set(names)) != len(names) or sorted(indices) != list(range(1, len(names)+1))):
        raise ValueError("Incomplete or ambiguous Elmer scalar output.")
    scalars = {key: data[:, i-1] for key, i in zip(names, indices)}

    def components(key):
        return np.array([scalars[f'{key}_component({i}) re'] + 1j*scalars[f'{key}_component({i}) im']
                         for i in range(1, n+1)])

    try:
        if not np.array_equal(scalars['time'], np.arange(1, nsteps+1)):
            raise ValueError("Incorrect step sequence in Elmer scalar output.")
        return components('i'), components('v'), scalars['joule loss'], scalars['magnetic field energy']
    except KeyError as exc:
        raise ValueError(f"Missing Elmer scalar {exc}. Check the 3D modules and Elmer version.") from exc


def _losses(folder, nsteps, n):
    """Extract native body integrals. Elmer overwrites loss.dat each step."""
    log = (folder/'solver.log').read_text(encoding='utf-8', errors='replace')
    if 'ELMER SOLVER FINISHED' not in log or 'ERROR::' in log:
        raise ValueError("Elmer 3D reported an error or did not finish.")
    split = re.split(r'MAIN:\s*Steady state iteration:\s*(\d+)', log, flags=re.I)
    if list(map(int, split[1::2])) != list(range(1, nsteps+1)):
        raise ValueError("Wrong number or order of steady steps in Elmer log.")
    loss = np.empty((n, nsteps))
    for k, text in enumerate(split[2::2]):
        rows = re.findall(r'MagnetoDynamicsCalcFields:\s*Body\s+(\d+)\s*:\s*(\S+)', text, re.I)
        if sorted(int(i) for i, _ in rows) != list(range(1, n+1)):
            raise ValueError(f"Missing or duplicate copper body losses at Elmer step {k+1}. "
                             f"Expected IDs 1–{n}, found {len(rows)} rows. Inspect solver.log, "
                             "scalars.dat and loss.dat.")
        for i, value in rows:
            loss[int(i)-1, k] = float(value.upper().replace('D', 'E'))

    # Use the higher-precision record for the final step after checking that
    # it agrees with the log to the precision of the log's seven digits.
    last = np.loadtxt(folder/'loss.dat', comments='!', ndmin=2)
    if (last.shape != (n, 4) or not np.isfinite(last).all()
            or not np.array_equal(last[:, 0], np.arange(1, n+1))
            or not np.isfinite(loss).all() or np.any(loss < 0)
            or not np.allclose(last[:, 3], loss[:, -1], rtol=1e-6, atol=0)):
        raise ValueError("Invalid Elmer body losses or disagreement between loss.dat and solver.log.")
    loss[:, -1] = last[:, 3]
    return loss


def _measurements(folder, nsteps, components, bodies, grid, diagnostics):
    """Use native heat unless the serial build omitted the whole Joule series."""
    raw = _scalars(folder, nsteps, components)
    current, voltage, joule, energy = raw
    if np.all(joule == 0.):
        from planar_magnetics_elmer3d_heat import _recover
        joule, loss, checks = _recover(folder, raw, grid, bodies)
        if diagnostics is not None:
            diagnostics.update(checks)
    else:
        loss = _losses(folder, nsteps, bodies)
    if np.any(energy < 0) or not np.allclose(loss.sum(axis=0), joule, rtol=1.e-6, atol=0):
        raise ValueError("Invalid magnetic energy or inconsistent body losses in Elmer output.")
    return current, voltage, loss, energy


def read_results(folder, model, drives, *, grid=None, diagnostics=None):
    """Return foil currents (A peak), full voltages (V peak), mean losses (mW)
    and full magnetic energy (J). Columns follow the source steps in the SIF.
    """
    folder = Path(folder)
    drives = _drives(model, drives)
    n = len(model.labels)
    current, voltage, loss, energy = _measurements(folder, drives.shape[1], n, n, grid, diagnostics)
    # A conductor passes through the four quadrants in series.
    voltage *= 4.
    for (port, turn), rows in _groups(model).items():
        if not np.allclose(current[rows].sum(axis=0), drives[port], atol=1e-6, rtol=0):
            raise ValueError(f"Elmer current sum failed on {model.names[port]} turn {turn}.")
        if not np.allclose(voltage[rows], voltage[rows[0]], rtol=1e-9, atol=1e-8):
            raise ValueError(f"Unequal Elmer branch voltages on {model.names[port]} turn {turn}.")
    return current, voltage, loss*4000., energy*4.
