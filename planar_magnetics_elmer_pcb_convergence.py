"""Successive-mesh checks on all source steps and complex PCB loss forms."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from planar_magnetics_elmer3d import _drives


@dataclass(frozen=True)
class Change:
    metric: str
    percent: float
    worst: str
    drive: str


def _samples(ports, drive, original=None, depth=False):
    """Order must match the unit, quadrature and opposing solves in _drives."""
    n = len(ports)
    u = _drives(n)
    names = ["P", "S"] if ports == ["P1", "S1"] else ports.copy()
    for a, b in combinations(ports, 2):
        pair = f" {a}/{b}" if n > 2 else ""
        names.extend(("Q"+pair, "OPP"+pair))
    if depth and n == 2:
        # The Hermitian regional forms already determine this drive exactly.
        names.append("CM")
        u = np.column_stack((u, (2., 1.)))
    for label, vector in (("As run", original), ("Selected", drive)):
        if vector is None:
            continue
        x = np.asarray(vector, complex)
        if x.shape != (n,) or not np.isfinite(x).all():
            raise ValueError("Specify one finite peak current per winding.")
        # A common amplitude and phase cancel from a mesh percentage.
        # Scale first to keep very large or small selected drives in range.
        scale = max(abs(x.real).max(), abs(x.imag).max())
        if scale:
            x = x.real/scale + 1j*(x.imag/scale)
            u = np.column_stack((u, x))
            names.append(label)
    return names, u


def depth_values(grid, solution):
    """Connected two-port R12 in mΩ and whole-foil heat in mW for five peak drives."""
    if solution.impedance.shape != (2, 2):
        raise ValueError("The five-drive thickness screen requires two wall ports.")
    names, u = _samples(["P1", "S1"], None, depth=True)
    heat = 500*np.einsum("is,kij,js->ks", u.conj(), solution.grams, u).real
    if (len(heat) != len(grid.regions) or not np.isfinite(heat).all()
            or not np.isfinite(solution.impedance).all()):
        raise ValueError("Invalid PCB result for the thickness screen.")
    values = {("R12", "Matrix", "mΩ"): solution.impedance[0, 1].real*1.e3}
    for region, loss in zip(grid.regions, heat):
        if region.kind == "foil":
            for name, power in zip(names, loss):
                values[region.label, name, "mW"] = power
    return values


def _peak(metric, labels, drives, before, after, *, delta=None, scale=None):
    """Find the largest absolute change relative to the previous mesh."""
    if not labels:
        return Change(metric, 0., "—", "—")
    if delta is None:
        delta = abs(after-before)
    # Keep exact zeros quiet without discarding small open-winding losses.
    # Each column is independent. Adding a selected drive cannot mask a
    # basis change by raising the floor of the other drive columns.
    if scale is None:
        scale = np.maximum(abs(before).max(axis=0), abs(after).max(axis=0))
    denominator = np.maximum(abs(before), 1.e-9*np.maximum(scale, 1.e-30))
    values = 100.*(delta/denominator)
    if not np.isfinite(values).all():
        raise ValueError(f"Non-finite {metric} mesh change.")
    i, j = np.unravel_index(values.argmax(), values.shape)
    return Change(metric, float(values[i, j]), labels[i], drives[j])


def compare(grid, previous, current, drive=None, *, original=None, depth=False):
    """Compare two solutions on the same physical regions at fixed frequency.

    Test every impedance entry, projected inductance and regional heat on
    the full source basis and optional user drive. For each region the
    spectral norm of the Hermitian form difference measures the largest
    absolute heat change over all unit-norm phasors. Scale by that region's
    previous maximum heat. This is not a bound on relative error for a
    drive that produces almost zero heat.
    """
    regions = grid.regions
    z = np.asarray(previous.impedance, complex)
    w = np.asarray(current.impedance, complex)
    g = np.asarray(previous.grams, complex)
    h = np.asarray(current.grams, complex)
    if (not regions or z.ndim != 2 or z.shape[0] == 0 or z.shape[0] != z.shape[1]
            or w.shape != z.shape or g.shape != (len(regions), *z.shape)
            or h.shape != g.shape or not all(np.isfinite(a).all() for a in (z, w, g, h))):
        raise ValueError("Expected finite PCB solutions with matching ports and copper regions.")
    n = len(z)
    ports = [f"Port {k+1}" for k in range(n)]
    for r in regions:
        if not isinstance(r.port, (int, np.integer)) or not 0 <= r.port < n:
            raise ValueError("Invalid PCB region owner.")
        if r.kind == "lead_in" and r.label.endswith("_IN"):
            ports[r.port] = r.label[:-3]
    drives, u = _samples(ports, drive, original, depth)
    entries = [f"{a}, {b}" for a in ports for b in ports]
    changes = [_peak(metric, entries, ["Matrix"], a.reshape(-1, 1), b.reshape(-1, 1))
               for metric, a, b in (("R", z.real, w.real), ("L", z.imag, w.imag))]

    def project(forms):
        # Constants including 1/(2πf) for L and 500 for mW cancel at fixed f.
        return np.einsum("is,kij,js->ks", u.conj(), forms, u).real

    # Opposing currents can nearly cancel the flux. Reference the floor
    # to the largest possible projection at that current norm.
    scale = max(np.linalg.norm(z.imag, 2), np.linalg.norm(w.imag, 2))*(abs(u)**2).sum(axis=0)
    changes.append(_peak("Drive L", ["Projected L"], drives, project(z.imag[None]),
                         project(w.imag[None]), scale=scale))
    old, new = project(g), project(h)
    owners = np.array([r.port for r in regions])
    foil = np.array([r.kind == "foil" for r in regions])
    via = np.array([r.kind == "via" for r in regions])
    board = foil | via
    for metric, mask in (("Foil", foil), ("Via", via), ("Lead", ~board),
                         ("PCB", board), ("Total", np.ones_like(board))):
        indices = np.flatnonzero(mask)
        labels = [regions[i].label for i in indices]
        a, b = old[indices], new[indices]
        if metric in ("PCB", "Total"):
            labels = ["Board" if metric == "PCB" else "Wall"]
            a, b = a.sum(axis=0, keepdims=True), b.sum(axis=0, keepdims=True)
        if metric != "Foil":
            for k, port in enumerate(ports):
                take = mask & (owners == k)
                if take.any():
                    labels.append(f"{port} {metric}")
                    a = np.vstack((a, old[take].sum(axis=0)))
                    b = np.vstack((b, new[take].sum(axis=0)))
        changes.append(_peak(metric, labels, drives, a, b))

    def norm(forms):
        return np.linalg.norm(forms, ord=2, axis=(-2, -1))[:, None]

    changes.append(_peak("Forms", [r.label for r in regions], ["Unit norm"],
                         norm(g), norm(h), delta=norm(h-g)))
    return tuple(changes)
