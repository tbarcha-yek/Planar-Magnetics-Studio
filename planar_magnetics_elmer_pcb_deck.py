"""Full PCB Elmer deck and terminal measurements for routed 3D conductors.

Each winding is a single massive component spanning all its copper bodies.
The harmonic field equations determine the sharing through every physical
connection. The mesh covers the complete device and both terminal leads.
"""
from pathlib import Path

import numpy as np

from planar_magnetics_elmer3d_deck import _circuit, _drives, _header, _losses, _scalars


def _windings(model, grid):
    """Map zero-based winding ports to the one-based Elmer copper body IDs."""
    owners = [[] for _ in model.names]
    for k, region in enumerate(grid.regions, 1):
        if not isinstance(region.port, (int, np.integer)) or not 0 <= region.port < len(owners):
            raise ValueError(f"Invalid winding assignment on copper region {k}.")
        owners[region.port].append(k)
    for name, ids in zip(model.names, owners):
        parts = [grid.regions[k-1].kind for k in ids]
        if 'foil' not in parts or parts.count('lead_in') != 1 or parts.count('lead_out') != 1:
            raise ValueError(f"Winding {name} needs copper and a single input and return terminal.")
    return owners


def write_deck(folder, design, grid, drives):
    """Write native SIF using one connected wire-potential domain per winding."""
    model = design.model
    drives = _drives(model, drives)
    owners = _windings(model, grid)
    n = len(grid.regions)
    lines = [_header(model, drives.shape[1], elemental=True)]
    for k in range(1, n+3):
        material = 1 if k <= n else k-n+1
        lines.extend([f'Body {k}', f'  Target Bodies(1) = {k}',
                      f'  Equation = {2 if k <= n else 1}', f'  Material = {material}'])
        if k <= n:
            lines.append('  Body Force = 1')
        lines.append('End')
    for j, ids in enumerate(owners, 1):
        lines.extend([f'Component {j}', f'  Name = String winding{j}',
                      f'  Master Bodies({len(ids)}) = Integer ' + ' '.join(map(str, ids)),
                      '  Coil Type = String massive', '  Circuit Equation Voltage Factor = Real 1.0',
                      'End'])
    # A single current constraint per port. There are no separate turn or
    # via excitations in a physically connected board.
    groups = {(port, 1): [port] for port in range(len(owners))}
    lines.append(_circuit(len(owners), groups, drives))
    (Path(folder)/'case.sif').write_text('\n'.join(lines), encoding='ascii')


def read_results(folder, design, grid, drives):
    """Return peak terminal I and V, mean heat per copper region (mW) and energy (J).

    Columns follow the drive sequence. All quantities refer to the whole
    device. Only power needs a unit conversion from the native output.
    """
    folder = Path(folder)
    model = design.model
    drives = _drives(model, drives)
    owners = _windings(model, grid)
    steps = drives.shape[1]
    current, voltage, joule, energy = _scalars(folder, steps, len(owners))
    loss = _losses(folder, steps, len(grid.regions))
    if not np.allclose(current, drives, atol=1.e-6, rtol=0):
        raise ValueError("Elmer PCB terminal currents disagree with the specified sources.")
    if np.any(energy < 0) or not np.allclose(loss.sum(axis=0), joule, rtol=1.e-6, atol=0):
        raise ValueError("Invalid magnetic energy or inconsistent PCB body losses.")
    return current, voltage, loss*1000., energy
