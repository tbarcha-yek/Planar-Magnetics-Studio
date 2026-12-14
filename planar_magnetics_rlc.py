"""Distributed winding RLC model for isolated pairs of differential ports.

This is a reduced, linear, sinusoidal circuit. Each foil is split along its
current path. The field solution determines the complete foil R, L and
regional copper-heat forms for currents constant along that path. For the
extra spatial modes needed by the shunt network, this model approximates
R and leakage L as distributed uniformly with angle. The net ampere-turns
through the core depend on the path averages. A field solution with
independent partial arcs would be required to resolve the exact local
couplings, including those near pads. Diode capacitance is small-signal.
"""
import numpy as np

from planar_magnetics_field import _factor_context
from planar_magnetics_rlc_caps import distributed_capacitance


def _positive(value, label):
    if (not np.isscalar(value) or np.asarray(value).dtype.kind not in "fiu"
            or not np.isfinite(value) or value <= 0):
        raise ValueError(f"{label} must be finite and positive.")
    return float(value)


def _shunts(names, shunt_F, loads_ohm):
    """External capacitors and resistors connect across individual ports."""
    shunt, loads = np.zeros(len(names)), np.zeros(len(names))
    for values, target, capacitive in ((shunt_F, shunt, True), (loads_ohm, loads, False)):
        if values is None:
            continue
        for name, value in values.items():
            if name not in names:
                raise ValueError(f"Unknown winding {name} in the external circuit.")
            if capacitive and value == 0:
                continue
            value = _positive(value, "Shunt capacitance" if capacitive else "Parallel load resistance")
            target[names.index(name)] = value if capacitive else 1/value
    return shunt, loads


def _wiring(names, turns, sections):
    """Build branch incidence and differential voltages with separate OUT datums.

    Each series junction is common to the previous turn's exits and the
    next turn's entries. Parallel foils share both endpoints but retain
    independent internal voltages. The conductor equations do not see a
    winding's common offset. Its capacitive effects are included below.
    """
    counts = {}
    for name in names:
        indices = {k for owner, k in turns if owner == name}
        if not indices or indices != set(range(1, len(indices)+1)):
            raise ValueError("Each winding needs consecutive turns starting at 1.")
        counts[name] = len(indices)
    nodes = {(name, k): i for i, (name, k) in enumerate(
        (name, k) for name in names for k in range(counts[name]))}
    ports = np.array([nodes[name, 0] for name in names])
    owner = np.array([names.index(name) for name, _ in turns])
    dim = len(nodes) + len(turns)*(sections-1)
    paths = np.empty((len(turns), sections+1), dtype=int)
    paths[:, 0] = [nodes[name, turn-1] for name, turn in turns]
    paths[:, -1] = [nodes.get(pair, -1) for pair in turns]
    paths[:, 1:-1] = np.arange(len(nodes), dim).reshape(len(turns), sections-1)
    # -1 marks an OUT node. Exclude its voltage from the differential basis.
    lift = np.eye(dim+1)[paths, :-1]
    b = (lift[:, :-1] - lift[:, 1:]).reshape(-1, dim).T
    offset = np.repeat(np.eye(len(names))[owner], sections+1, axis=0)
    return counts, ports, owner, b, lift.reshape(-1, dim), offset


def _floating_y(capacitance, sections, lift, offset):
    """Eliminate charge-neutral winding offsets in Y/omega, in farads.

    Currents entering and leaving a differential port sum to zero. Each
    winding's unknown common potential enforces this condition even when
    displacement current transfers charge between individual layers.
    There can be several independent floating groups and gauges.
    """
    parts = distributed_capacitance(capacitance, sections)
    y = parts["D_F"] + 1j*parts["C_F"]
    common = offset.T @ y
    cc = common @ offset
    # Use an absolute floor based on the original matrix scale. A purely
    # intra-winding network otherwise appears connected through roundoff.
    # Compare to the sum over all nodes. A single column shrinks with
    # increasing section count while the aggregate offset block does not.
    threshold = 64*np.finfo(float).eps*np.abs(y).sum()
    scale = np.linalg.norm(cc, ord=2)
    if scale > threshold:
        cross = common @ lift
        result = lift.T @ y @ lift - cross.T @ np.linalg.pinv(cc, rcond=threshold/scale) @ cross
    else:
        result = lift.T @ y @ lift
    return .5*(result + result.T)


def _overlap(offsets, sections):
    """Integral of pairs of piecewise constant unit segment currents."""
    if sections == 1:
        # The single interval covers the whole circumference for every slit.
        return np.ones((len(offsets), len(offsets)))
    pos = (np.arange(sections) - sections*offsets[:, None]).ravel()
    separation = (pos[:, None] - pos[None, :] + .5*sections) % sections - .5*sections
    return np.maximum(1. - np.abs(separation), 0.) / sections


def _distributed_forms(branch, names, f0, offsets, sections):
    """Extend the field forms to a passive angular approximation.

    The overlap is a Gram matrix of interval indicators. Its row sums in
    each foil pair are 1/sections. Thus a current constant along each
    foil gives back the original droop, mutual flux and each heat integral.

    For L, average currents use the full field matrix. Fluctuations with
    zero angular mean cannot excite the net core flux again. At each angle
    project those deviations onto the zero-total-current subspace, then
    use the remaining field energy as a local leakage approximation.
    Both terms are positive semidefinite for passive field inputs.
    """
    n = len(offsets)
    z = np.asarray(branch["Z_ohm"], complex)
    if z.shape != (n, n) or not np.isfinite(z).all() or not np.allclose(z, z.T, atol=1e-10):
        raise ValueError("Foil impedance must be finite, reciprocal and match the branch order.")
    z = .5*(z+z.T)
    grams = {name: np.asarray(branch["regions_ohm"][name], complex) for name in names}
    for a in (z.real, z.imag, *grams.values()):
        if (a.shape != z.shape or not np.isfinite(a).all() or
                not np.allclose(a, a.conj().T, rtol=1e-9, atol=1e-12) or
                np.linalg.eigvalsh(a)[0] < -1e-10*max(np.max(np.abs(a)), 1.e-7)):
            raise ValueError("Foil R, L and regional heat matrices must be finite and passive.")
    if not np.allclose(sum(grams.values()), z.real, rtol=1e-8, atol=1e-10):
        raise ValueError("Regional heat matrices must sum to the foil resistance matrix.")
    overlap = _overlap(offsets, sections)

    def expand(a):
        return np.repeat(np.repeat(a, sections, axis=0), sections, axis=1)

    resistance = expand(z.real)*overlap
    inductance = z.imag/(2*np.pi*f0)
    projector = np.eye(n) - 1./n
    leakage = projector @ inductance @ projector
    inductance = expand(inductance)/sections**2 + expand(leakage)*(overlap-1./sections**2)
    return resistance, inductance, {name: expand(a)*overlap for name, a in grams.items()}


class _Circuit:
    """Affine frequency pencil for one field solve and one set of shunts."""
    def __init__(self, matrix, capacitance, sections, shunt_F, loads_ohm):
        if (not isinstance(sections, (int, np.integer)) or isinstance(sections, bool)
                or sections < 1):
            raise ValueError("Use a positive integer number of sections per foil.")
        if "branch" not in matrix or "fixture_R_ohm" in matrix:
            raise ValueError("Use the device or top-fed foil matrix without external fixture leads.")
        self.f0 = _positive(matrix["f_hz"], "Field frequency")
        self.names = tuple(matrix["names"])
        self.shunt, self.loads = _shunts(self.names, shunt_F, loads_ohm)
        branch = matrix["branch"]
        turns = tuple(branch["turns"])
        n = len(turns)
        if not n or len(set(self.names)) != len(self.names):
            raise ValueError("Supply nonempty, distinct winding ports.")
        if capacitance is None:
            capacitance = {"C_F": np.zeros((n, n))}
        if (np.shape(capacitance.get("C_F")) != (n, n) or
                ("layer_indices" in capacitance and
                 tuple(capacitance["layer_indices"]) != tuple(branch["layer_indices"]))):
            raise ValueError("The layer capacitance order must match all active foil layers.")
        self.sections = sections
        self.counts, self.ports, self.owner, b, lift, offset = _wiring(self.names, turns, sections)
        self.y = _floating_y(capacitance, sections, lift, offset)
        offsets = np.asarray(capacitance.get("turn_offsets", np.zeros(n)), float)
        r, l, self.grams = _distributed_forms(branch, self.names, self.f0, offsets, sections)
        self.dim = b.shape[0]
        # Unknowns are junction voltages then segment currents, all RMS.
        # B i + (G + omega Y) v = i_injected, B^T v = (R+j omega L) i.
        self.a = np.zeros((sum(b.shape),)*2)
        self.s = np.zeros_like(self.a, dtype=complex)
        m = self.dim
        self.a[:m, m:] = b
        self.a[m:, :m] = b.T
        self.a[m:, m:] = -r
        self.a[self.ports, self.ports] = self.loads
        self.s[:m, :m] = self.y
        self.s[m:, m:] = -1j*l
        self.s[self.ports, self.ports] += 1j*self.shunt

    def solution(self, f, rhs):
        try:
            x = np.linalg.solve(self.a + (2*np.pi*f)*self.s, rhs)
        except np.linalg.LinAlgError as exc:
            raise ValueError("The circuit is singular. Check for an undamped resonance.") from exc
        if not np.isfinite(x).all():
            raise ValueError("The circuit solution exceeds numerical range.")
        return x

    def losses(self, f, currents):
        if set(currents) != set(self.names):
            raise ValueError("Provide one signed RMS current for every winding.")
        drive = np.asarray([currents[n] for n in self.names], complex)
        if drive.shape != self.ports.shape or not np.isfinite(drive).all():
            raise ValueError("Expected finite RMS winding currents.")
        rhs = np.zeros(len(self.a), complex)
        rhs[self.ports] = drive
        x = self.solution(f, rhs)
        v = x[:self.dim]
        i = x[self.dim:]
        ports = v[self.ports]
        segments = i.reshape(-1, self.sections)
        omega = 2*np.pi*f
        windings, coil = {}, {}
        for k, name in enumerate(self.names):
            carrying = segments[self.owner == k]
            # Parallel sheet currents add. Average along all series turns
            # to obtain the current that would produce the same net MMF.
            coil[name] = complex(carrying.sum() / (self.sections*self.counts[name]))
            heat = float(np.vdot(i, self.grams[name] @ i).real)
            load = self.loads[k]*ports[k]
            windings[name] = {
                "P_W": max(heat, 0.), "I_A": complex(drive[k]),
                "I_load_A": complex(load), "I_shunt_A": complex(1j*omega*self.shunt[k]*ports[k]),
                "I_cap_A": complex(drive[k]-load-coil[name]),
                "I_peak_rms_A": float(np.max(np.abs(carrying)))}
        copper = sum(w["P_W"] for w in windings.values())
        dielectric = max(0., float(omega*np.vdot(v, self.y.real @ v).real))
        load = float(self.loads @ np.abs(ports)**2)
        supplied = float(np.vdot(drive, ports).real)
        error = supplied - copper - dielectric - load
        scale = max(copper + dielectric + load, abs(supplied))
        if (not np.isfinite(error) or
                abs(error) > 1e-7*scale + 1e-10*float(np.abs(drive) @ np.abs(ports))):
            raise ValueError("The RLC circuit did not conserve real power at this frequency.")
        return {"f_hz": f, "names": self.names, "P_W": copper, "windings": windings,
                "P_dielectric_W": dielectric, "P_load_W": load, "P_input_W": supplied,
                "P_residual_W": error, "voltages": dict(zip(self.names, map(complex, ports))),
                "coil_currents": coil, "segments_A": segments.copy()}


def solve_rlc(matrix, currents, capacitance, *, sections=4, shunt_F=None, loads_ohm=None,
              f_hz=None):
    """Solve a winding network with differential RMS current injection.

    Supply a field report with independent foils, and layer_network output
    or a matching layer Maxwell matrix as {'C_F': array, 'tan_delta': ...}.
    None disables the internal capacitances. All ports float with respect
    to one another. Optional ideal parallel capacitances in F and resistors
    in ohm are dictionaries by winding. Currents refer to the complete
    parallel circuit. Leave external elements out when already included in
    the input waveforms. An f_hz override holds R and L at the values in
    the supplied report. For harmonic loss, pass a fresh report per tone.

    P_W is copper heat only. I_cap_A is the equivalent diversion of port
    current from the winding's MMF, including dielectric and shunt currents,
    not the current through any particular dielectric interface. segments_A
    is ordered by active foil then path fraction from IN towards OUT.
    """
    circuit = _Circuit(matrix, capacitance, sections, shunt_F, loads_ohm)
    return circuit.losses(circuit.f0 if f_hz is None else _positive(f_hz, "Frequency"), currents)


def sweep_rlc(matrix, driven, capacitance, frequencies, *, sections=4, shunt_F=None,
              loads_ohm=None, stopped=None):
    """Estimate resonances with R and L frozen at the report frequency.

    Drive one differential port at 1 A RMS and leave the external injection
    zero on the other ports. Refine interior |Z| maxima bracketed by the
    supplied samples. A coarse scan can miss closely spaced modes.
    """
    freq = np.asarray(frequencies, float)
    if (freq.ndim != 1 or not len(freq) or not np.isfinite(freq).all()
            or np.any(freq <= 0) or np.any(np.diff(freq) <= 0)):
        raise ValueError("Sweep frequencies must be finite, positive and strictly increasing.")
    if driven not in matrix["names"]:
        raise ValueError("Choose a winding in this design to drive.")
    if stopped is not None and stopped.is_set():
        return None
    with _factor_context():
        circuit = _Circuit(matrix, capacitance, sections, shunt_F, loads_ohm)
        port = circuit.ports[circuit.names.index(driven)]
        rhs = np.zeros(len(circuit.a), complex)
        rhs[port] = 1

        def impedance(f):
            return complex(circuit.solution(f, rhs)[port])

        z = np.empty(len(freq), complex)
        for k, f in enumerate(freq):
            if stopped is not None and stopped.is_set():
                return None
            z[k] = impedance(f)
        peaks, values = [], []
        magnitude = abs(z)
        for k in range(1, len(freq)-1):
            if not (magnitude[k-1] < magnitude[k] >= magnitude[k+1]):
                continue
            # Golden-section search on log frequency, retaining the best
            # measured value for a peak spanning only a fraction of a bin.
            a, b = np.log(freq[k-1]), np.log(freq[k+1])
            ratio = (np.sqrt(5)-1)/2
            left, right = b - ratio*(b-a), a + ratio*(b-a)
            zl, zr = impedance(np.exp(left)), impedance(np.exp(right))
            for _ in range(38):
                if stopped is not None and stopped.is_set():
                    return None
                if abs(zl) < abs(zr):
                    a, left, zl = left, right, zr
                    right = a + ratio*(b-a)
                    zr = impedance(np.exp(right))
                else:
                    b, right, zr = right, left, zl
                    left = b - ratio*(b-a)
                    zl = impedance(np.exp(left))
            peak, value = max([(freq[k], z[k]), (np.exp(left), zl), (np.exp(right), zr)],
                              key=lambda pair: abs(pair[1]))
            peaks.append(float(peak))
            values.append(value)
    return {"field_f_hz": circuit.f0, "f_hz": freq, "Z_ohm": z,
            "peaks_hz": peaks, "peak_Z_ohm": values}
