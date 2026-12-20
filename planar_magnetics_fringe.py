"""Opt-in, low-frequency comparison of open-port L and static magnetizing L.

The 100 Hz solve uses the same geometry and linear material as the 2D AC
resistance calculation. A small nonzero frequency gives the port reactance
without the DC shortcut. No inferred A_L or fitted fringe factor is fed
back into the static chain, tolerance model or other field solvers.
"""
from dataclasses import dataclass
import math
from typing import Optional

import planar_magnetics_toolkit as pm


REFERENCE_HZ = 100.0


@dataclass(frozen=True)
class LowFrequencyInductance:
    self_H: dict
    magnetizing_H: dict
    A_L_nH: float
    ideal_A_L_nH: float
    catalog_A_L_nH: Optional[float]
    chain: bool
    gap_mm: float
    t_adh_um: float
    temp_C: float
    mesh: str

    def report(self):
        lines = [
            f"Open self-inductance   /   2D at {REFERENCE_HZ:g} Hz   /   {self.mesh} mesh",
            f"Center cut {self.gap_mm:g} mm, adhesive {self.t_adh_um:g} µm, copper {self.temp_C:g} °C",
            "Device terminals, other windings open. External leads excluded.",
            "",
            "Winding      2D self (µH)     Static N² A_L (µH)     2D vs static",
        ]
        for name, value in self.self_H.items():
            lm = self.magnetizing_H[name]
            lines.append(f"{name:<10} {1e6*value:14.6g} {1e6*lm:22.6g} {value/lm-1:+16.2%}")
        lines.extend(["", f"Static A_L used above   {self.A_L_nH:.6g} nH/turn²"])
        if self.chain:
            lines.append(f"Ideal joint, static     {self.ideal_A_L_nH:.6g} nH/turn²")
            if self.catalog_A_L_nH is None:
                lines.append("No catalog limit is available for this set.")
            else:
                state = "active" if self.ideal_A_L_nH > self.A_L_nH else "inactive"
                lines.append(f"Catalog ceiling         {self.catalog_A_L_nH:.6g} nH/turn² ({state})")
        else:
            lines.append("Legacy material uses the specified ungapped A_L as its starting point.")
        lines.extend([
            "",
            "The 2D model resolves gap fringing and includes winding leakage.",
            "It uses nominal geometry and no extra joint reluctance or catalog cap.",
            "The difference also reflects leakage and the homogenized return legs.",
            "Use open self for a linear voltage ramp with the other ports open.",
            "It does not determine core flux offset, saturation or switching loss.",
        ])
        return "\n".join(lines)


def low_frequency_inductance(d, plan, stack, core, mat, *, gap_mm=0., t_adh_um=0.,
                             pcb_bottom_clearance_mm=None, temp_C=20., mesh="standard"):
    """Compare nominal 2D self inductances with the unchanged design N² A_L.

    The physical model includes the center cut and the entire adhesive layer.
    At a dry joint, its two pieces touch. The static estimate can instead be
    capped at the manufacturer's value for the assembled set.
    """
    static = pm.resolve_A_L_nH(mat, core, gap_mm, t_adh_um)
    ideal = pm.resolve_A_L_nH(mat, core, gap_mm, t_adh_um, mating="ideal")
    if not all(math.isfinite(x) and x > 0 for x in (static, ideal)):
        raise ValueError("The static A_L must be finite and positive.")
    try:
        matrix = pm.ac_resistance_matrix(
            d, plan, stack, REFERENCE_HZ, temp_C, core=core, mat=mat,
            gap_mm=gap_mm, t_adh_um=t_adh_um, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
            solver="2d", terminal_feed="ideal", mating="ideal", mesh=mesh)
    except ModuleNotFoundError as exc:
        if (exc.name or "").split(".")[0] == "scipy":
            raise ValueError("Install SciPy to use the low-frequency 2D estimate.") from exc
        raise
    # The port solve has already reduced parallel foils and series turns.
    # Do not multiply the open-port diagonal by the turns count again.
    open_self = {name: float(matrix["L_field_H"][i][i])
                 for i, name in enumerate(matrix["names"])}
    if not all(math.isfinite(x) and x > 0 for x in open_self.values()):
        raise ValueError("The 2D open self-inductances must be finite and positive.")
    lm = {w.name: w.turns**2 * static * 1.e-9 for w in plan.windings}
    return LowFrequencyInductance(open_self, lm, static, ideal, pm.catalog_A_L_nH(mat),
                                  mat.get("A_L_model") == "mu_i_chain",
                                  gap_mm, t_adh_um, temp_C, mesh)
