"""Studio winding-field comparison at the routed PCB's terminal walls.

The plated model solves the wall leads and PCB together. Heat on the board
uses that solution's currents, including redistribution due to the leads.
Solid vias use Studio's coupled model with fixed-current straight leads.
"""
from dataclasses import dataclass

import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_eddy_boundary import _lead_routes
from planar_magnetics_elmer import Solution
from planar_magnetics_terminals import build_terminals


class UnsupportedReference(ValueError):
    """The routed Elmer design has no matching Studio terminal model."""


@dataclass(frozen=True)
class Reference:
    impedance: np.ndarray   # wall port impedance, ohm
    pcb_grams: np.ndarray   # per winding, foils and vias
    lead_grams: np.ndarray  # per winding, both leads
    layer_grams: np.ndarray # per occupied layer in model.labels, foil and pads
    via_grams: np.ndarray   # per winding, link and terminal barrels combined
    currents: np.ndarray    # occupied layers x ports, complex A/A

    @property
    def grams(self):
        return self.pcb_grams + self.lead_grams

    def heat_mw(self, drive):
        """Per-winding mW including both leads, for complex peak amperes."""
        return Solution(self.impedance, self.currents, self.grams).heat_mw(drive)


def _solver(design):
    return "plated" if design.d.via_drill_mm is not None else "coupled"


def reference_name(design):
    return "Studio " + _solver(design)


def _extract(model, wall):
    """Keep the complex Hermitian forms so induced and quadrature heat survive."""
    labels = tuple(f"L{i+1:02d}" for i in wall["active_layer_indices"])
    turns = tuple((model.names[p], turn) for p, turn in zip(model.ports, model.turns))
    if (tuple(wall["names"]) != model.names or labels != model.labels or
            tuple(wall["branch"]["turns"]) != turns):
        raise ValueError("Studio and Elmer must use the same ports, turns and physical layers.")
    if (wall["f_hz"] != model.frequency_hz or wall["temp_C"] != model.temperature_c or
            wall["terminal_feed"] not in ("maxwell_top", "maxwell_boundary")):
        raise ValueError("Studio and Elmer must use the same frequency, temperature and feed.")

    def forms(key):
        return np.array([np.asarray(wall[key + "_ohm"][name])
                         + 1j*np.asarray(wall[key + "_imag_ohm"][name])
                         for name in model.names])

    impedance = np.asarray(wall["R_ohm"]) + 2j*np.pi*model.frequency_hz*np.asarray(wall["L_field_H"])
    currents = np.asarray(wall["sheet_current_real"]) + 1j*np.asarray(wall["sheet_current_imag"])
    layers = np.asarray(wall["foil_regions_ohm"]) + 1j*np.asarray(wall["foil_regions_imag_ohm"])
    vias = forms("via_regions")
    if "fixture_regions_ohm" in wall:
        leads = forms("fixture_regions")
    else:
        # The fixed-current lead extension only adds diagonal self loss.
        leads = np.zeros_like(vias)
        for i, name in enumerate(model.names):
            leads[i, i, i] = wall["fixture_R_ohm"][name]
    board = vias.copy()
    np.add.at(board, np.asarray(model.ports), layers)
    result = Reference(impedance, board, leads, layers, vias, currents)
    if (not np.isfinite(impedance).all() or not np.isfinite(currents).all() or
            not np.allclose(result.grams, forms("regions"), rtol=1.e-7, atol=1.e-11) or
            not np.allclose(result.grams.sum(axis=0), impedance.real, rtol=1.e-7, atol=1.e-11)):
        raise ArithmeticError("Studio foil, barrel and lead heat must reproduce terminal power.")
    return result


def reference(design):
    """Evaluate the active design using Studio's standard winding-field mesh."""
    options = dict(gap_mm=design.gap_mm, t_adh_um=design.t_adh_um,
                   pcb_bottom_clearance_mm=design.pcb_bottom_clearance_mm)
    d, plan, stack, core = design.d, design.plan, design.stack, design.core
    contacts, _, side, _, _ = _lead_routes(d, plan, stack, core, options)
    if side != 1 or any(y != out_y for _, _, _, y, out_y in contacts):
        raise UnsupportedReference("Studio's wall comparison requires straight upper leads.")
    model = design.model
    top = pm.ac_resistance_matrix(
        d, plan, stack, model.frequency_hz, model.temperature_c, core=core, mat=design.mat,
        mating="ideal", solver=_solver(design), mesh="standard", terminal_feed="maxwell_top",
        **options)
    wall = top.get("maxwell_boundary")
    if wall is None:
        wall = build_terminals(top, d, plan, stack, core, **options)["boundary"]
    if "unavailable" in wall:
        raise UnsupportedReference(wall["unavailable"])
    return _extract(model, wall)
