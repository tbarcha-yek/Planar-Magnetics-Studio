"""Compare a solved winding network with matching Maxwell data, without solving again."""
from dataclasses import dataclass
import math
from typing import Optional

import numpy as np

from planar_magnetics_toolkit import matrix_copper_loss


@dataclass(frozen=True)
class Cell:
    """Values in mΩ, µH or mW. Error is in percent. None means unavailable."""
    studio: Optional[float]
    maxwell: Optional[float]
    error: Optional[float]
    passed: Optional[bool]


def _cell(studio, maxwell, comparable=True):
    if studio is not None:
        studio = float(studio)
    if maxwell is not None:
        maxwell = float(maxwell)
    if any(v is not None and not math.isfinite(v) for v in (studio, maxwell)):
        raise ValueError("Comparison values must be finite.")
    if not comparable or studio is None or maxwell is None or maxwell == 0:
        return Cell(studio, maxwell, None, None)
    # Use the reference magnitude so a higher signed mutual term reads positive.
    error = (studio - maxwell) / abs(maxwell) * 100
    if not math.isfinite(error):
        raise ValueError("The comparison error is outside the numerical range.")
    at_limit = math.isclose(abs(error), 5., rel_tol=0., abs_tol=1e-12)
    return Cell(studio, maxwell, error, abs(error) <= 5 or at_limit)


def _currents(values):
    amps = np.asarray(values)
    if amps.ndim != 1 or not amps.size or amps.dtype.kind not in "fiu" or not np.isfinite(amps).all():
        raise ValueError("Use finite, signed RMS currents in winding order.")
    return tuple(float(i) for i in amps)


def matching_heat(reference, currents):
    """Match RMS drives up to a simultaneous reversal of all currents.

    Allow the six-decimal inputs shown in Studio. A different current ratio
    can move heat between windings, including into an open winding.
    """
    amps = _currents(currents)
    for measured, heat in (reference or {}).get("drives", ()):
        measured = _currents(measured)
        if len(measured) != len(amps) or len(heat) != len(amps):
            raise ValueError("Each Maxwell drive needs one current and loss per winding.")
        # A common 180-degree shift preserves every Joule integral.
        # The sign must be common to all ports to preserve mutual terms.
        if any(all(abs(i - sign*j) <= 5.1e-7 for i, j in zip(amps, measured))
               for sign in (1., -1.)):
            if any(p is not None and (not math.isfinite(p) or p < 0) for p in heat):
                raise ValueError("Winding losses must be nonnegative and finite.")
            return tuple(heat)
    return None


def validate_reference(reference, n):
    """Require complete real R and L tables to be reciprocal and passive.

    Blank entries are unknown, so a partial table cannot be tested as a
    full matrix. A zero eigenvalue is valid for ideal coupling.
    """
    for key, label in (("R_mohm", "Resistance"), ("L_uH", "Inductance")):
        table = reference.get(key)
        if table is None:
            continue
        if np.shape(table) != (n, n):
            raise ValueError(f"Expected a {n} by {n} winding matrix.")
        if any(v is None for row in table for v in row):
            continue
        matrix = np.asarray(table, dtype=float)
        if not np.isfinite(matrix).all() or not np.allclose(matrix, matrix.T, atol=0., rtol=1e-10):
            raise ValueError(f"{label} must be finite and symmetric.")
        # Scale before factoring to retain the same test in any units.
        scale = np.max(np.abs(matrix))
        if scale and np.linalg.eigvalsh(matrix / scale)[0] < -1e-10:
            raise ValueError(f"{label} matrix has a negative eigenvalue. "
                             "Check units, polarity and rounding. Use more digits.")


def _matrix(n, studio, maxwell, scale, comparable=True):
    for matrix in (studio, maxwell):
        if matrix is not None and np.shape(matrix) != (n, n):
            raise ValueError(f"Expected a {n} by {n} winding matrix.")
    return [[_cell(None if studio is None else studio[i][j] * scale,
                   None if maxwell is None else maxwell[i][j], comparable)
             for j in range(n)] for i in range(n)]


def _maxwell_total(heat, resistance, amps):
    # The loss integral and the winding matrix may be from separate meshes.
    # Prefer all measured losses, never a mixture of calculated and measured.
    if all(value is not None for value in heat):
        return sum(heat), "Sum of winding losses"
    if all(c.maxwell is not None for row in resistance for c in row):
        # A² × mΩ = mW. R gives the total only, never the regional split.
        r = np.array([[c.maxwell for c in row] for row in resistance])
        total = float(amps @ r @ amps)
        if total >= 0:
            return total, "From Maxwell R"
    return None, ""


def compare(report, mode, currents, reference=None):
    """Compare one terminal report in its original winding order at signed RMS A.

    The caller selects reference data for this geometry, frequency, temperature
    and terminal choice. Blank measurements and zero references never score.
    """
    if mode not in ("device", "pcb", "jumper", "boundary"):
        raise ValueError("Unknown winding terminal option.")
    if "unavailable" in report:
        raise ValueError(report["unavailable"])
    names = report["names"]
    n = len(names)
    amps = _currents(currents)
    if len(amps) != n:
        raise ValueError("Enter one RMS current per winding.")
    reference = reference or {}
    validate_reference(reference, n)
    resistance = _matrix(n, report["R_ohm"], reference.get("R_mohm"), 1e3)
    # Jumper L uses PCB flux alone. A Maxwell closure includes its own field.
    inductance = _matrix(n, report.get("L_field_H"), reference.get("L_uH"), 1e6,
                         comparable=mode != "jumper")
    heat = matching_heat(reference, amps) or (None,) * n
    total, source = _maxwell_total(heat, resistance, amps)
    power = matrix_copper_loss(report, dict(zip(names, amps)))
    loss = [_cell(power["windings"][name]["P_W"] * 1e3, value)
            for name, value in zip(names, heat)]
    # Fixture heat is already included in each winding's region matrix.
    fixture_r = report.get("fixture_R_ohm", {})
    if "fixture_regions_ohm" in report:
        fixture_mw = [float(1e3*(amps @ np.asarray(report["fixture_regions_ohm"][name]) @ amps))
                      for name in names]
    else:
        fixture_mw = [i*i*fixture_r.get(name, 0.)*1e3 for name, i in zip(names, amps)]
    return {"R": resistance, "L": inductance, "loss": loss,
            "total": _cell(power["P_W"] * 1e3, total), "total_source": source,
            "fixture_mw": fixture_mw}
