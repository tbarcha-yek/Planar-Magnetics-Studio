"""Opt-in ER23 reduced-order comparison, isolated from production model selection.

Z acts on eight foil currents, G partitions Joule work in the same basis.
No reference losses, interpolated fixtures or empirical coefficients are used.
E3 supplies only a common current excitation, never a fit to a loss.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

import planar_magnetics_field_network as nw

MODELS = Path(__file__).resolve().with_name("v3z_models")
FREQ = 500_000
TEMP = 100
CASES = ("X01", "X02")
DRIVES = {"P": (1, 0), "S": (0, 1), "Q": (1, 2j), "OPP": (1, -2), "CM": (2, 1)}
PASSIVE = "Natural sharing"
HELD = "E3 common split"
MODES = (PASSIVE, HELD)
# Hashes cover the complete operator set and design description on disk.
DIGESTS = {
    "X01.json": "ef98ad36f1205eef45e18a68889e4c37141d4e6c8bba7fe814022fe03a72efb0",
    "X01_S0.json": "94eefe1bdf65365d5a4b91233df9269cc3f1faaa0b24bed26c054fa7abe527b0",
    "X02.json": "ed91c511c3a20985510d8630495af070f71258f352f87c6c137574d2f8ddcbec",
    "X02_S0.json": "507efae29ae5934c8a7dc3d394e9d77550ec7507da86ec4f7815c4de08ffbaf3"
}


class UnsupportedDesign(ValueError):
    """No matching solved V3z conductor and core geometry."""


def configuration(d):
    # Match physical inputs even if two designs use the same file name.
    # Model includes the z positions, sigma, real permeability, turns and foil IDs.
    return dict(geometry=asdict(d.d), stack=asdict(d.stack), plan=asdict(d.plan),
                core=asdict(d.core), model=asdict(d.model), gap_mm=d.gap_mm,
                adhesive_um=d.t_adh_um, bottom_clearance_mm=d.pcb_bottom_clearance_mm)


def _match(a, b):
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_match(a[k], b[k]) for k in a)
    if isinstance(a, (tuple, list)):
        return isinstance(b, (tuple, list)) and len(a) == len(b) and all(_match(u, v) for u, v in zip(a, b))
    if isinstance(a, (float, int)) and not isinstance(a, bool):
        return isinstance(b, (int, float)) and not isinstance(b, bool) and abs(a-b) <= 1.e-11
    return a == b


def _read(name):
    raw = (MODELS / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != DIGESTS[name]:
        raise ValueError(f"{name} has changed. Restore v3z_models from the complete Studio release.")
    return json.loads(raw)


def identify(design):
    if design.mat.get("model_name") != "3C95_simple" or design.mat.get("mu_i") != 3000:
        raise UnsupportedDesign("The ER23 comparison requires the original 3C95_simple material.")
    current = configuration(design)
    for case in CASES:
        if _match(_read(case + "_S0.json")["design"], current):
            return case
    raise UnsupportedDesign(
        "V3z requires the exact routed ER23 X01 or X02 design at 500 kHz and 100 °C. "
        "Open examples/elmer/X01.json or X02.json with its original layers, clearances, "
        "materials, winding plan and centered PCB. No results were substituted.")


def solve_studio(d):
    """Reassemble the standard plated S0 field model at the fixture terminals."""
    import planar_magnetics_coupled as cp
    from planar_magnetics_lead_field import straight_fixture

    placements, _, meta = nw.pm.assemble_stack3d(d.d, d.plan, d.stack)
    foils, turns, loops, _, _ = nw._winding_network(d.plan, placements, meta["stack_top_z"])
    g = nw.build_geometry(d.d, d.stack, d.core, d.mat, d.gap_mm, d.t_adh_um,
                          d.pcb_bottom_clearance_mm)
    pins = straight_fixture(d.d, d.plan, d.stack, d.core, "standard", gap_mm=d.gap_mm,
                            t_adh_um=d.t_adh_um, pcb_bottom_clearance_mm=d.pcb_bottom_clearance_mm)
    v = cp.solve_coupled(d.d, foils, meta, g, d.model.frequency_hz,
                         nw.pm._rho_cu(d.model.temperature_c)*1.e-3, "standard", top=True,
                         core_mesh="standard", plated=True, lead_fixture=pins, boundary=True)
    via = [sum(x for (p, _), x in v.barrel_grams.items() if p == name) for name in d.model.names]
    pins = [v.fixture_grams[name] for name in d.model.names]
    return v.impedance, np.concatenate((v.region_resistance, via, pins)), turns, loops


def _operators(data):
    def unpack(key):
        x = np.asarray(data[key], dtype=float)
        if x.shape[-1] != 2:
            raise ValueError(f"Invalid complex encoding for {key}")
        return x[..., 0] + 1j*x[..., 1]
    z, g = unpack("Z"), unpack("G")
    return z, g, np.asarray(data["turns"], float), np.asarray(data["loops"], float)


def _check(error, tolerance, label):
    if not np.isfinite(error) or error > tolerance:
        raise ValueError(f"Comparison stopped. {label} exceeded the numerical limit ({error:.4g}).")


@dataclass(frozen=True)
class Network:
    name: str
    branch: np.ndarray
    heat: np.ndarray
    natural: np.ndarray
    terminal: np.ndarray
    checks: dict

    @classmethod
    def reduce(cls, name, z, g, turns, loops):
        for x, shape in ((z, (8, 8)), (g, (12, 8, 8)), (turns, (8, 2)), (loops, (8, 2))):
            if x.shape != shape or not np.isfinite(x).all():
                raise ValueError("Inconsistent or nonfinite model operators.")
        c = nw._port_currents(z, turns, loops)
        port = turns.T @ z @ c
        checks = {}

        def check(label, value, threshold=1.e-9):
            error = float(np.max(np.abs(value)))
            _check(error, threshold, label)
            checks[label] = error

        check("Branch reciprocity (ohm)", z-z.T)
        check("Hermitian heat (ohm)", g-g.conj().transpose(0, 2, 1), 1.e-11)
        check("Negative part of heat spectrum (ohm)", min(0., np.linalg.eigvalsh(g).min()), 1.e-11)
        check("Branch power balance (ohm)", g.sum(0)-(z+z.conj().T)/2)
        check("Natural KCL (A per A)", _kcl(c), 1.e-11)
        check("Natural loop voltage (V per A)", loops.T @ z @ c)
        check("Port reciprocity (ohm)", port-port.T)
        check("Natural power balance (ohm)", c.conj().T @ g.sum(0) @ c-(port+port.conj().T)/2)
        return cls(name, z, g, c, port, checks)

    def at(self, peak, imposed):
        split = self.natural if imposed is None else imposed
        i = split @ peak
        gram = split.conj().T @ self.heat @ split
        with np.errstate(over="raise", invalid="raise"):
            power = 500.*(peak.conj() @ gram @ peak)
        wall = 500.*np.vdot(i, self.branch @ i).real
        delta = abs(power.sum()-wall)
        _check(delta, 2.e-8*max(1., abs(wall)), "Driven power closure")
        _check(max(0., -power.real.min()), 1.e-10*max(1., abs(wall)), "Negative Joule loss")
        # Individual regional cross terms sum to R12 only for natural sharing.
        return i, power.real, gram[:, 0, 1]*1.e3, float(delta)


def _kcl(u):
    if u.shape != (8, 2):
        raise ValueError("Expected two independent drive columns for eight foils.")
    return np.vstack((u[:4], u[4:6]+u[6:])) - np.eye(2)[[0, 0, 0, 0, 1, 1]]


@dataclass(frozen=True)
class Comparison:
    case: str
    labels: tuple
    standard: Network
    trial: Network
    prescribed: np.ndarray

    @classmethod
    def load(cls, design, *, rebuild=False):
        case = identify(design)
        v = _read(case + ".json")
        if (v["schema"], v["case"], v["frequency_hz"], v["temperature_c"], tuple(v["labels"])) != (
                1, case, FREQ, TEMP, design.model.labels):
            raise ValueError("The V3z operators do not match the active design.")
        standard = solve_studio(design) if rebuild else _operators(_read(case + "_S0.json"))
        candidate = _operators(v)
        for a, b in zip(standard[2:], candidate[2:]):
            _check(float(np.max(abs(a-b))), 1.e-12, "Branch topology mismatch")
        target = np.asarray(v["target"], float) @ np.array([1., 1j])
        _check(float(np.max(abs(_kcl(target)))), 1.e-11, "Prescribed KCL")
        return cls(case, tuple(v["labels"]), Network.reduce("S0", *standard),
                   Network.reduce("V3z", *candidate), target)

    def compare(self, peak, mode=PASSIVE):
        u = np.asarray(peak, complex)
        if mode not in MODES or u.shape != (2,) or not np.isfinite(u).all():
            raise ValueError("Select a sharing method and two finite peak currents.")
        x = self.prescribed if mode == HELD else None
        a, b = self.standard, self.trial
        ia, pa, ca, ea = a.at(u, x)
        ib, pb, cb, eb = b.at(u, x)
        rows = []

        def add(section, quantity, unit, left, right):
            left, right = float(left), float(right)
            change = None if section == "Checks" or abs(left) < 1.e-12 else 100.*(right-left)/abs(left)
            rows.append((section, quantity, unit, left, right, right-left, change))

        # Passive R and L always solve the equal-voltage problem, including in E3 view.
        for kind, unit, scale in (("R", "mΩ", 1.e3), ("L", "µH", 1.e6/(2*np.pi*FREQ))):
            for j, k in np.ndindex(2, 2):
                elem = [net.terminal[j, k] for net in (a, b)]
                add("Passive ports", f"{kind}{j+1}{k+1}", unit,
                    *(scale*(v.real if kind == "R" else v.imag) for v in elem))
        opp = np.asarray(DRIVES["OPP"])
        add("Passive ports", "Lopp", "nH", *(1.e9*(opp @ net.terminal.imag @ opp)/(2*np.pi*FREQ)
                                                 for net in (a, b)))
        parts = self.labels + ("P vias", "S vias", "P leads", "S leads")
        groups = {"P foils": range(4), "S foils": range(4, 8), "vias": [8, 9],
                  "leads": [10, 11], "P PCB": [0, 1, 2, 3, 8], "S PCB": [4, 5, 6, 7, 9],
                  "PCB": range(10), "Wall": range(12)}
        regions = {name: [i] for i, name in enumerate(parts)}
        for key, indices in {**regions, **groups}.items():
            idx = list(indices)
            add("Loss", key, "mW", pa[idx].sum(), pb[idx].sum())
            add("Re G12", key, "mΩ", ca[idx].sum().real, cb[idx].sum().real)
            add("Im G12", key, "mΩ", ca[idx].sum().imag, cb[idx].sum().imag)
        for i, label in enumerate(self.labels):
            for name, f in (("Peak", abs), ("Real", np.real), ("Imaginary", np.imag)):
                add("Branches", f"{label} · {name}", "A", f(ia[i]), f(ib[i]))
        for key in a.checks:
            add("Checks", *key[:-1].split(" ("), a.checks[key], b.checks[key])
        add("Checks", "Driven power closure", "mW", ea, eb)
        return rows


def export_csv(path, comparison, scenarios):
    """Write (name, complex peak pair, sharing mode) scenarios as tidy records."""
    records = []
    for drive, peak, mode in scenarios:
        rows = comparison.compare(peak, mode)
        for row in rows:
            records.append((comparison.case, FREQ, TEMP, drive, mode, peak[0].real, peak[0].imag,
                            peak[1].real, peak[1].imag, *row))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(("case", "Hz", "degC", "drive", "heating_split", "P_re_peak_A", "P_im_peak_A",
                      "S_re_peak_A", "S_im_peak_A", "section", "quantity", "unit", "S0", "V3z",
                      "V3z_minus_S0", "delta_pct_of_abs_S0"))
        out.writerows(records)
