"""Single-frequency device matrices for comparison and circuit export.

Keep the complete L from one solve. Adding a separate A_L or an ideal
leakage star to it would count some of its stored energy twice.
"""
from itertools import combinations

import numpy as np


def field_choices(t_adh_um):
    # The ideal-terminal plated path still needs a separate closure reference.
    models = {"Horseshoe sheet": "horseshoe", "2D field": "2d"}
    if not t_adh_um:
        models["Coupled foil"] = "coupled"
    return models


def _positive(matrix, size, name):
    m = np.asarray(matrix, dtype=float)
    if (m.shape != (size, size) or not np.isfinite(m).all() or
            not np.allclose(m, m.T, rtol=1e-10, atol=0)):
        raise ValueError(f"Expected a finite, reciprocal {name} matrix in winding order.")
    m = (m + m.T) * 0.5
    if np.linalg.eigvalsh(m)[0] <= 0:
        raise ValueError(f"The {name} matrix must be positive definite.")
    return m


def field_inductance(d, plan, stack, core, mat, *, f_hz, temp_C, solver="horseshoe",
                     mesh="standard", gap_mm=0., t_adh_um=0., pcb_bottom_clearance_mm=None):
    """Return a device-plane snapshot and each pair's short-circuit impedance.

    leakage_pairs_H preserves Studio's *prescribed* opposing-current definition.
    shorts instead imposes zero terminal voltage with the other windings open.
    """
    from planar_magnetics_toolkit import ac_resistance_matrix, shorted_winding_impedance

    if f_hz is None or not np.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("Specify a positive, finite field frequency in Hz.")
    if mat is None:
        raise ValueError("Field inductance requires a core material.")
    if solver not in field_choices(t_adh_um).values():
        if solver == "coupled" and t_adh_um:
            raise ValueError("Bonded Coupled foil needs further validation. Choose Horseshoe sheet or 2D field.")
        raise ValueError("Choose a supported device inductance solver.")
    if mesh not in ("standard", "fine"):
        raise ValueError("Choose standard or fine field mesh.")
    matrix = ac_resistance_matrix(
        d, plan, stack, f_hz, temp_C, core=core, mat=mat, gap_mm=gap_mm,
        t_adh_um=t_adh_um, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
        solver=solver, mesh=mesh, terminal_feed="ideal", include_top_feed=False)
    names = [w.name for w in plan.windings]
    if (list(matrix["names"]) != names or matrix["terminal_feed"] != "ideal" or
            matrix["f_hz"] != f_hz):
        raise ValueError("Field solution disagrees with the requested winding order, terminals or frequency.")
    n = len(names)
    L = _positive(matrix["L_field_H"], n, "inductance")
    _positive(matrix["R_ohm"], n, "resistance")
    root = np.sqrt(np.diag(L))
    K = L / np.outer(root, root)
    np.fill_diagonal(K, 1.)
    pairs, shorts = {}, {}
    for i, j in combinations(range(n), 2):
        a, b = names[i], names[j]
        ratio = plan.windings[i].turns / plan.windings[j].turns
        pairs[a, b] = float(L[i, i] - 2 * ratio * L[i, j] + ratio**2 * L[j, j])
        shorts[a, b] = shorted_winding_impedance(matrix, a, b)
    return dict(names=names, L_H=L.tolist(), k_matrix=K.tolist(), solver=solver, mesh=mesh,
                temp_C=temp_C, f_hz=f_hz, gap_mm=gap_mm, t_adh_um=t_adh_um, terminal_feed="ideal",
                R_dc_ohm=matrix["R_dc_ohm"], shorts=shorts, leakage_pairs_H=pairs,
                leakage_form="field", warning=matrix.get("model_warning", ""))


def field_report(result):
    """Plain-text report suitable for copying or appending to a circuit README."""
    lines = [
        "DEVICE INDUCTANCE   %s   %g kHz   %g C   %s mesh" %
        (result["solver"], result["f_hz"] / 1e3, result["temp_C"], result["mesh"]),
        "Gap %g mm, bondline %g um. Physical core faces, no catalog A_L cap." %
        (result["gap_mm"], result["t_adh_um"]),
        "Ideal winding terminals. No top feed, fixture leads or displacement current.",
        "Compare below self-resonance. Values vary with frequency and mesh.",
    ]
    if result["warning"]:
        lines.append(result["warning"])
    for title, key, scale in (("Inductance (uH)", "L_H", 1e6), ("Coupling k", "k_matrix", 1)):
        lines.extend(["", title, "      " + "".join(f"{s:>15}" for s in result["names"])])
        for name, row in zip(result["names"], result[key]):
            lines.append(f"{name:<6}" + "".join(f"{scale*v:15.10g}" for v in row))
    if result["shorts"]:
        lines.extend(["", "Drive first, short second, all other terminals open.",
                      "Lsc = Im(Zin) / (2 pi f) from the full AC resistance and L matrices.",
                      "Lopp uses imposed, opposing ampere-turns. The two tests can differ.",
                      "Drive   Short        Rsc (mohm)      Lsc (nH)      Lopp (nH)"])
        for (a, b), q in result["shorts"].items():
            lines.append(f"{a:<8}{b:<8}{q['R_ohm']*1e3:15.7g}{q['L_H']*1e9:14.7g}"
                         f"{result['leakage_pairs_H'][a,b]*1e9:15.7g}")
    return "\n".join(lines)
