"""Translate one Studio stack into the same continuous-ring problem for both solvers.

The comparison uses Studio's finite-volume field solver. Both models replace
the separate return legs with a complete shell between the nominal winding
window and package radii. Neither includes taps, vias or terminal copper.
"""
from dataclasses import dataclass

import numpy as np

from planar_magnetics_elmer import Model, Solution
from planar_magnetics_field import solve_foils
from planar_magnetics_field_geometry import build_geometry
from planar_magnetics_toolkit import _rho_cu


def from_design(d, plan, stack, core, mat, frequency_hz, temperature_c, gap_mm=0.,
                t_adh_um=0., pcb_bottom_clearance_mm=None):
    """Use the same placement and pole/adhesive dimensions as Studio's 2D model."""
    stack.validate(plan)
    if not np.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("Elmer requires a finite positive frequency in Hz.")
    if core is None or mat is None:
        raise ValueError("Choose a core and material for the Elmer model.")
    # Studio expresses copper resistivity in ohm mm. Elmer uses S/m.
    sigma = 1000. / _rho_cu(temperature_c)
    g = build_geometry(d, stack, core, mat, gap_mm, t_adh_um, pcb_bottom_clearance_mm)
    if not (0 < g.pole_radius_mm < g.foil_inner_mm < g.foil_outer_mm
            < core.dout_nom / 2 < core.a_nom / 2):
        raise ValueError("Copper annuli must fit between the pole and the return shell.")

    names = tuple(w.name for w in plan.windings)
    assignment = stack.turns_map(plan)
    active = [i for i, turn in enumerate(assignment) if turn is not None]
    lower, upper = g.plate_z_mm
    centre = (lower[1] + upper[0]) / 2

    def centred(bounds):
        return tuple(float(v - centre) for v in bounds)

    def joint(parts):
        # On an E+I assembly the opposing face is the bottom of the I plate.
        return centred((parts[0][1], parts[1][0] if len(parts) == 2 else upper[0]))

    return Model(
        names=names,
        labels=tuple(f"L{i + 1:02d}" for i in active),
        ports=tuple(names.index(stack.layer_windings[i]) for i in active),
        turns=tuple(assignment[i] for i in active),
        frequency_hz=float(frequency_hz), temperature_c=float(temperature_c),
        sigma=float(sigma), mu_r=g.mu_r,
        inner_mm=g.foil_inner_mm, outer_mm=g.foil_outer_mm,
        foil_z_mm=tuple(centred(pair) for pair in g.foil_z_mm),
        pole_mm=g.pole_radius_mm, return_mm=core.dout_nom / 2, shell_mm=core.a_nom / 2,
        window_mm=centred((lower[1], upper[0])), extent_mm=centred((lower[0], upper[1])),
        pole_gap_mm=joint(g.pole_z_mm), leg_gap_mm=joint(g.leg_z_mm),
    )


@dataclass(frozen=True)
class _Annulus:
    model: Model
    far_mm: float = 120.

    @property
    def foil_inner_mm(self):
        return self.model.inner_mm

    @property
    def foil_outer_mm(self):
        return self.model.outer_mm

    @property
    def foil_z_mm(self):
        return self.model.foil_z_mm

    @property
    def radial_breaks_mm(self):
        m = self.model
        # Studio puts the air boundary at four times the largest device span.
        extra = tuple(x for x in (self.far_mm / 8, self.far_mm / 4) if x > m.shell_mm)
        return (m.pole_mm, m.return_mm, m.shell_mm) + extra

    @property
    def axial_breaks_mm(self):
        m = self.model
        half = max(map(abs, m.extent_mm))
        edges = {-half, half, *m.window_mm, *m.extent_mm}
        for lo, hi in (m.pole_gap_mm, m.leg_gap_mm):
            if hi > lo:
                edges.update((lo, hi))
        return tuple(sorted(edges))

    def permeability(self, r, z):
        m = self.model

        def inside(pair):
            return (z >= pair[0]) & (z < pair[1])

        ferrite = ((r < m.shell_mm) & inside(m.extent_mm) &
                   (~inside(m.window_mm) |
                    ((r < m.pole_mm) & ~inside(m.pole_gap_mm)) |
                    ((r >= m.return_mm) & ~inside(m.leg_gap_mm))))
        return np.where(ferrite, m.mu_r, 1.)


def check_domain(model, far_mm):
    """The independent Studio solve needs space outside the shell."""
    if not np.isfinite(far_mm) or far_mm < 4 * max(model.shell_mm, 2 * max(map(abs, model.extent_mm))):
        raise ValueError("Choose a far boundary at least four times the core radius and height "
                         "to match the Studio field domain.")


def analytical(model, far_mm=120.):
    """Return the independent Studio Fine ring solution in the Elmer port order."""
    check_domain(model, far_mm)
    field = solve_foils(_Annulus(model, far_mm), model.frequency_hz,
                        1. / model.sigma, refinement=1.6)

    return reduce_foils(model, field)


def reduce_foils(model, foil_solution):
    """Impose perfect links on a Studio model with individually excited foils."""
    from planar_magnetics_field_network import _port_currents

    groups = {}
    for i, pair in enumerate(zip(model.ports, model.turns)):
        groups.setdefault(pair, []).append(i)

    # Start with equal current in each parallel group, then let the field
    # impedance set all circulating currents by enforcing zero loop voltage.
    # This avoids inverting the strongly coupled foil impedance matrix.
    n = len(model.labels)
    equal = np.zeros((n, len(model.names)))
    unit = np.eye(n)
    loops = []
    for (port, turn), rows in groups.items():
        equal[rows, port] = 1. / len(rows)
        loops.extend(unit[i] - unit[rows[-1]] for i in rows[:-1])
    basis = np.asarray(loops).reshape(-1, n).T
    currents = _port_currents(foil_solution.impedance, equal, basis)
    # All branches of a given turn have equal voltage. Average those
    # voltages before summing the series turns of each winding.
    impedance = equal.T @ foil_solution.impedance @ currents
    grams = currents.conj().T @ foil_solution.region_resistance @ currents
    return Solution(impedance, currents, grams)
