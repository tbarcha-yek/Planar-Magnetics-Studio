"""Recover body heat when serial Elmer omits every per-body log entry.

In builds including 11c118114, TotalLoss was summed only under IF(Parallel).
ElmerCSC/elmerfem 5216c95d2 fixed the summation. Affected serial runs still
write the elemental Joule density, eddy power and final native loss.dat.
Use those only on the known failure signature. Never allocate total power
among bodies or infer missing losses from a partially populated log.

Ring quantities here are for one quadrant. PCB quantities cover the board
and its leads. Both stay in solver units through all recovery checks.
"""
import re

import numpy as np

from planar_magnetics_elmer3d_fields import _quadrature, _vtu


_EDDY = "VTU heat vs eddy (%)"
_LAST = "VTU vs loss.dat (%)"
HEAT_LIMITS = {_EDDY: 1.e-4, _LAST: 1.e-4}


def elemental_heat(checks):
    return _EDDY in checks


def heat_source(checks):
    if elemental_heat(checks):
        return "Elemental VTU Joule heating. Final step checked against and taken from loss.dat."
    return "Native body integrals"


def verify_distribution(checks, diagnostics, map_label, map_limit):
    """A matching sum alone cannot detect heat moved between bodies.

    The independent J²/(2σ) map is advisory for native body integrals. When
    using the elemental Joule output, require agreement on every region and
    drive before accepting any heat, even on a single fixed mesh.
    """
    if diagnostics:
        delta = checks.get(map_label, np.inf)
        if not 0 <= delta <= map_limit:
            raise ValueError(f"Recovered heat disagrees with the current density integral. "
                             f"{map_label} reached {delta:.5g}% (limit {map_limit:g}%).")
        checks.update(diagnostics)


def _require(ok, why):
    if not ok:
        raise ValueError(why)


def _signature(folder, raw, n):
    """Validate the untouched log, scalar and final body records first."""
    current, voltage, joule, energy = raw
    log = (folder/"solver.log").read_text(encoding="utf-8", errors="replace")
    _require(log.count("ELMER SOLVER FINISHED") == 1 and "ERROR::" not in log,
             "Elmer did not finish cleanly.")
    _require(re.search(r"MAIN:\s*Version:\s*26\.[12]\b", log) and
             re.findall(r"Initialize #PEs:\s*(\d+)", log) == ["1"] and
             "Running one task without MPI parallelization" in log,
             "Zero Joule output outside the recognized serial Elmer 26.1 or 26.2 case.")
    _require(np.all(joule == 0.) and np.all(energy >= 0.),
             "Expected a zero Joule scalar at every step and valid magnetic energy.")
    parts = re.split(r"MAIN:\s*Steady state iteration:\s*(\d+)", log, flags=re.I)
    _require(list(map(int, parts[1::2])) == list(range(1, len(joule)+1)),
             "Unexpected or incomplete source-step sequence.")
    _require(not re.search(r"Joule Loss by bodies|MagnetoDynamicsCalcFields:\s*Body\b", log, re.I),
             "Partial or duplicate body output is ambiguous. Inspect solver.log.")
    # The deck reader has already validated scalar names, column numbering,
    # time stamps, completeness and finiteness for this solve.
    meta = (folder/"scalars.dat.names").read_text(encoding="utf-8", errors="replace")
    columns = re.findall(r"^\s*(\d+):\s*res:\s*eddy current power\s*$", meta, re.M | re.I)
    _require(len(columns) == 1, "Missing or ambiguous eddy current power column.")
    eddy = np.loadtxt(folder/"scalars.dat", ndmin=2)[:, int(columns[0])-1]
    _require(eddy.shape == joule.shape and np.isfinite(eddy).all() and np.all(eddy > 0.),
             "Invalid eddy current power.")
    for k, step in enumerate(parts[2::2], 1):
        rows = re.findall(r"MagnetoDynamicsCalcFields:\s*Eddy current power:\s*(\S+)", step, re.I)
        _require(len(rows) == 1 and step.count("Harmonic loss for bodies was saved to file:") == 1,
                 f"Incomplete or repeated loss records at step {k}.")
        logged = float(rows[0].upper().replace("D", "E"))
        _require(np.isclose(logged, eddy[k-1], rtol=1.e-6, atol=0.),
                 f"Log and scalar eddy power disagree at step {k}.")
    terminal = .5*np.sum(current.conj()*voltage, axis=0).real
    _require(np.allclose(terminal, eddy, rtol=1.e-3, atol=0.),
             "Terminal and eddy powers disagree by over 0.1%.")
    last = np.loadtxt(folder/"loss.dat", comments="!", ndmin=2)
    _require(last.shape == (n, 4) and np.isfinite(last).all() and
             np.array_equal(last[:, 0], np.arange(1, n+1)) and
             np.all(last[:, 1:3] == 0.) and np.all(last[:, 3] > 0.),
             "Expected one finite positive Joule value per copper body in loss.dat.")
    _require(np.isclose(last[:, 3].sum(), eddy[-1], rtol=1.e-6, atol=0.),
             "Final loss.dat and eddy power disagree.")
    return eddy, last[:, 3]


def _integrals(path, grid, n):
    """Integrate cycle-mean W/m³ with the wedge or brick Jacobian at each point."""
    xyz, conn, offsets, heat = _vtu(path, grid, heat_only=True)
    body = grid.ids.ravel()
    _require(body.min() >= 1, "Invalid mesh body ID.")
    sizes = np.diff(offsets, prepend=0)
    result = np.zeros(n+1)
    for corners in (3, 4):
        idx = np.flatnonzero(sizes == 2*corners)
        quadrature = list(_quadrature(corners))
        for start in range(0, len(idx), 4096):
            keys = idx[start:start+4096]
            points = conn[offsets[keys, None] + np.arange(-2*corners, 0)]
            copper = body[keys] <= n
            values = heat[points]
            _require(not np.any(values[~copper]), "Unexpected Joule heat outside the copper.")
            if not copper.any():
                continue
            coords, values = xyz[points[copper]], values[copper]
            watts = np.zeros(len(values))
            for basis, deriv, weight in quadrature:
                dv = weight*np.linalg.det(deriv.T @ coords)
                _require(np.all(dv > 0.), "Invalid element volume.")
                watts += dv*(values @ basis)
            _require(np.isfinite(watts).all() and np.all(watts >= 0.), "Invalid integrated cell heat.")
            np.add.at(result, body[keys[copper]], watts)
    _require(np.all(result[1:] > 0.), "Missing or nonpositive copper body integral.")
    return result[1:]


def _recover(folder, raw, grid, n):
    """Check all steps before returning any substitute for the omitted records."""
    eddy, final = _signature(folder, raw, n)
    _require(grid is not None, "The generated 3D grid is required to verify elemental heat.")
    expected = [folder/"mesh"/f"fields_t{k:04}.vtu" for k in range(1, len(eddy)+1)]
    _require(sorted((folder/"mesh").glob("fields_t*.vtu")) == expected,
             "Incomplete or unexpected set of field steps. Rerun with the current Studio deck.")
    loss = np.empty((n, len(eddy)))
    for k, path in enumerate(expected):
        try:
            loss[:, k] = _integrals(path, grid, n)
        except (OSError, ValueError, OverflowError) as exc:
            raise ValueError(f"Rejected {path.name}. {exc}") from exc
        _require(np.isclose(loss[:, k].sum(), eddy[k], rtol=1.e-6, atol=0.),
                 f"Integrated body heat disagrees with eddy power at step {k+1}.")
    checks = {_EDDY: 100*np.max(abs(loss.sum(axis=0)/eddy-1.)),
              _LAST: 100*np.max(abs(loss[:, -1]/final-1.))}
    _require(checks[_LAST] <= HEAT_LIMITS[_LAST], "Final field integrals disagree with native loss.dat.")
    loss[:, -1] = final
    return eddy, loss, checks
