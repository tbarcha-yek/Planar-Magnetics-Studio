"""Saved Maxwell 3D observations at the exact PM_FWX_01 operating point.

This module is for comparison only. Values never enter the field solution.
All winding vectors and matrices use Studio's P1, S1 port order and sign.
"""
from collections.abc import Mapping
import math

import numpy as np


F_HZ = 500e3
OMEGA = 2*np.pi*F_HZ
NAMES = ("P1", "S1")
DRIVES = np.array([[1., 0.], [0., 1.], [1., -2.5]])  # Studio, peak A
# Inside PCB and external leads rows from three separate winding_loss.txt
# reports. Individual winding values are rounded independently to 1e-6 mW.
PCB_MW = np.array([[12.456986, 12.245772],
                   [0.978015, 2.680749],
                   [10.110545, 10.682309]])
LEADS_MW = np.array([[0.503708, 0.284707],
                     [0.051149, 0.321843],
                     [0.334347, 2.291578]])


def _symmetric(a, b, c):
    return np.array([[a, b], [b, c]])


def _impedance(r_mohm, l_uh):
    return _symmetric(*r_mohm)*1e-3 + 1j*OMEGA*_symmetric(*l_uh)*1e-6


# Maxwell 3D LastAdaptive "Winding R" and "Winding L" from the three
# maxwell_tests/eddy_comparison setups. Reverse S1 in BOTH matrices and
# in the balanced drive. Each impedance includes the fixture of that solve.
RINGS = _impedance((45.496876, 11.367580, 5.912143), (194.051775, 77.619155, 31.047690))
WALL = _impedance((52.018228, 11.123760, 8.070100), (194.611325, 77.836412, 31.143274))
JUMPER = _impedance((51.617405, 10.718278, 7.849493), (194.406929, 77.758030, 31.106036))

# Maxwell jumper Loss Table 1 reports only the balanced drive.
JUMPER_MW = np.array([10.874069, 12.668605])

# Maxwell 2026 R1.4 Eddy Current. Direct matrices came from the balanced
# boundary run alone. The three winding_loss.txt exports give P1, S1 and
# total mW, rounded independently. Keep full precision from the balanced
# loss table. These are separate from the earlier saved boundary runs.
WALL_2026 = _impedance((52.69601266, 11.36187766, 8.212609608),
                       (194.4971258, 77.79070886, 31.1249995))
PCB_2026_MW = np.array([[12.489257, 12.920930, 25.410187],
                        [0.992118, 2.703160, 3.695278],
                        [10.154126, 10.769503, 20.923629]])
WALL_2026_MW = np.array([[13.004346, 13.203809, 26.208155],
                         [1.043153, 3.025664, 4.068816],
                         [10.49603653, 13.11168068, 23.60771721]])

for _array in (DRIVES, PCB_MW, LEADS_MW, JUMPER_MW, RINGS, WALL, JUMPER,
               PCB_2026_MW, WALL_2026_MW, WALL_2026):
    _array.flags.writeable = False


def reconstruct(loss_mw):
    """Recover real quadratic terms only. Peak amps require the factor 2."""
    p, s = DRIVES.T
    a, b, c = np.linalg.solve(np.column_stack((p*p, 2*p*s, s*s)), 2*loss_mw)
    return _symmetric(a, b, c)


# Frozen physical inputs, independent of any editable design or library file.
# Tolerate only roundoff from arithmetic such as 20.2 - 0.55.
_BOARD_MM = dict(
    bd_pcb=12.9, din_pcb=8.35, dout_pcb=19.65, a_pcb=23.8, c_pcb=17.35,
    r_in_win=4.475, r_out_win=9.525, r_bd_win=6.45, half_slit=.15,
    x_tab=2.45, y_tab_top=12.125, r_cap=1.15, r_fo=1.15, r_ri=1.15,
    via_drill_mm=.5, slot_radius_mm=.5,
)
_CORE_MM = dict(
    bd_nom=12.5, din_nom=8., dout_nom=20.2, a_nom=23.2, c_nom=17.5,
    half_h_nom=3.6, window_nom=1.6, r_outer=.8, r_tip=.8,
    bd_mmc=12.75, din_mmc=8.2, dout_mmc=19.8, a_mmc=23.65,
    c_mmc=17.5, window_mmc=1.5,
)


def _same(a, b):
    return a is not None and math.isclose(a, b, rel_tol=0., abs_tol=1e-12)


def _matches(d, plan, stack, core, mat):
    if not isinstance(mat, Mapping) or d is None or plan is None or stack is None:
        return False
    if (getattr(core, "name", None) != "ER23/3.6/13" or core.assembly_type != "ER+ER"
            or mat.get("model_name") != "3C95_simple" or mat.get("mu_i") != 3000
            or mat.get("A_L_model") != "mu_i_chain"
            or mat.get("bulk_conductivity_S_m") != .2):
        return False
    for obj, expected in ((core, _CORE_MM), (d, _BOARD_MM)):
        if not all(_same(getattr(obj, key, None), value) for key, value in expected.items()):
            return False
    windings = [(w.name, w.role, w.turns, w.parallel, w.axis_deg) for w in plan.windings]
    return (plan.kind == "transformer" and plan.chirality == "CW" and plan.axis_mode == "fit"
            and windings == [("P1", "primary", 5, 1, None), ("S1", "secondary", 2, 3, None)]
            and d.vias_per_site == 4 and d.via_plating_um == 35.
            and stack.cu_weight == "2 oz" and _same(stack.dielectric_mm, .127)
            and stack.diel_name == "Polyimide" and stack.er == 3.4 and stack.tan_d == .002
            and tuple(stack.layer_windings) == ("S1", "P1")*5 + ("S1",)
            and stack.layer_turns is not None
            and tuple(stack.layer_turns) == (1, 1, 2, 2, 1, 3, 2, 4, 1, 5, 2))


def _drives(peak_a, losses_mw):
    return [(tuple((i/math.sqrt(2)).tolist()), tuple(p.tolist())) for i, p in zip(peak_a, losses_mw)]


def plated_reference_2026(result):
    """Offer the new data only for an exact benchmark with a coupled pin solve."""
    if (not result["maxwell"] or result["matrix"].get("solver") != "plated"
            or "board" not in result["terminals"]["boundary"]):
        return {}
    return {
        "pcb": {"R_mohm": reconstruct(PCB_2026_MW[:, 2]), "L_uH": None,
                "drives": _drives(DRIVES, PCB_2026_MW[:, :2])},
        "boundary": {"R_mohm": WALL_2026.real*1e3, "L_uH": WALL_2026.imag*(1e6/OMEGA),
                     "drives": _drives(DRIVES, WALL_2026_MW[:, :2])},
    }


def saved_reference(d, plan, stack, core, mat, *, gap_mm=0., t_adh_um=0.,
                    pcb_bottom_clearance_mm=None, f_hz, temp_C):
    """Return new copies of measured comparisons or {} for another case.

    R is in mΩ, L in µH. Drives pair signed RMS A with winding heat in mW.
    The PCB R is reconstructed from separate adaptive field solves. Lead
    and jumper matrices come directly from their respective balanced-run
    reports. Keep the independently meshed heat rows as measured, without
    forcing them onto a common matrix. The ideal ring data describe a
    different winding and are deliberately absent from this comparison.
    """
    if (f_hz != F_HZ or temp_C != 100. or gap_mm != 0. or t_adh_um != 0.
            or (pcb_bottom_clearance_mm is not None and not _same(pcb_bottom_clearance_mm, .58))
            or not _matches(d, plan, stack, core, mat)):
        return {}
    return {
        "pcb": {"R_mohm": reconstruct(PCB_MW.sum(axis=1)), "L_uH": None,
                "drives": _drives(DRIVES, PCB_MW)},
        "jumper": {"R_mohm": JUMPER.real*1e3, "L_uH": JUMPER.imag*(1e6/OMEGA),
                   "drives": _drives(DRIVES[-1:], [JUMPER_MW])},
        "boundary": {"R_mohm": WALL.real*1e3, "L_uH": WALL.imag*(1e6/OMEGA),
                     "drives": _drives(DRIVES, PCB_MW + LEADS_MW)},
    }
