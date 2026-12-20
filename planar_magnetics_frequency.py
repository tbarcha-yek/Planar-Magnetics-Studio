"""Frequency studies of one immutable Studio design. No Tk objects in numerical workers."""
from functools import lru_cache
import math

import numpy as np

import planar_magnetics_toolkit as pm
from planar_magnetics_waveforms import read_waveforms

MODELS = {"Coupled foil": "coupled", "Coupled foil + plated vias": "plated",
          "2D field": "2d", "1D foil network": "layers"}
SHAPES = {"Forward pulses": "pulse", "Flyback": "flyback",
          "DC plus ripple": "ripple", "Sine": "sine", "Current file": "file"}
LOSS = "Harmonic loss"
SWEEP = "Impedance sweep"
FIXED = "Hold R and L fixed"
REBUILD = "Recompute R and L"


def _drive_screen(rows, turns, core, reference_mT):
    """Annotate solved tones with RMS voltages and estimate the common AC flux.

    Fit L ≈ A_L n nᵀ in the Frobenius norm at each tone. This is a linear
    screening approximation, not a separation of every leakage path. Excite
    that common mode with the mean coil MMF, excluding shunt currents.
    """
    n = np.asarray(list(turns.values()), float)
    flux = np.zeros(len(rows)+1, complex)  # Index zero is deliberately empty.
    area = min(core.A_min_mm2 or core.A_e_mm2, core.A_e_mm2)
    for row in rows:
        if row["L_field_H"] is None:  # No AC source at this order.
            row["port_voltages"] = dict.fromkeys(turns, 0j)
            continue
        inductance = np.asarray(row["L_field_H"])
        if row["rlc"] is not None:
            row["port_voltages"] = row["rlc"]["voltages"]
        else:
            z = np.asarray(row["R_ohm"]) + 2j*np.pi*row["f_hz"]*inductance
            volts = z @ [row["currents"][name] for name in turns]
            row["port_voltages"] = dict(zip(turns, volts))
        flux[row["k"]] = (n @ inductance @ n) / (n @ n)**2 * row["net_At"]
    # RMS phasors → real waveform, with at least 128 samples per fastest
    # cycle. A single sinusoid has exact extrema regardless of phase.
    if np.count_nonzero(flux) <= 1:
        swing = 2*math.sqrt(2)*float(np.max(np.abs(flux)))
    else:
        samples = 1 << (128*len(rows)-1).bit_length()
        wave = np.fft.irfft(flux, n=samples, norm="forward") / math.sqrt(2)
        swing = float(np.ptp(wave))
    half_min = swing * 0.5e9 / area  # Wb, mm² → mT
    return dict(port_ac_V={name: math.hypot(*(abs(r["port_voltages"][name]) for r in rows))
                           for name in turns},
                swing_mT=swing*1e9/core.A_e_mm2, half_min_mT=half_min,
                area_mm2=area, reference_mT=reference_mT,
                exceeds=reference_mT is not None and half_min >= reference_mT)


def number(text, label, *, positive=False, nonnegative=False, integer=False):
    try:
        value = float(text)
    except (TypeError, ValueError):
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"Enter a finite value for {label}.")
    if positive and value <= 0:
        raise ValueError(f"{label} must be positive.")
    if nonnegative and value < 0:
        raise ValueError(f"{label} cannot be negative.")
    if integer and not value.is_integer():
        raise ValueError(f"Use a whole number for {label}.")
    return int(value) if integer else value


class FrequencyStudy:
    """One geometry and material per window. Cache only fields, never drives or files."""

    def __init__(self, d, plan, stack, core, mat, *, gap_mm=0., t_adh_um=0.,
                 pcb_bottom_clearance_mm=None):
        self.d, self.plan, self.stack, self.core, self.mat = d, plan, stack, core, mat
        self.geometry = dict(gap_mm=gap_mm, t_adh_um=t_adh_um,
                             pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
        self.turns = {w.name: w.turns for w in plan.windings}
        self.names = tuple(self.turns)
        self.models = tuple(label for label, key in MODELS.items()
                            if key != "plated" or d.via_drill_mm is not None)
        self.primary = next(w.name for w in plan.windings if w.role == "primary")
        self.default_shape = ("DC plus ripple" if plan.kind == "inductor" else
                              "Flyback" if gap_mm else "Forward pulses")
        self.shapes = (self.default_shape, "Sine", "Current file") if plan.kind == "inductor" else (
            "Forward pulses", "Flyback", "Sine", "Current file")
        self.matrix = lru_cache(maxsize=48)(self._matrix)
        self.has_joint = bool(gap_mm or t_adh_um)

    def _matrix(self, freq, temp, model, mesh):
        try:
            return pm.ac_resistance_matrix(self.d, self.plan, self.stack, freq, temp, core=self.core,
                                           mat=self.mat, solver=model, mesh=mesh, **self.geometry)
        except ModuleNotFoundError as exc:
            if (exc.name or "").split(".")[0] == "scipy":
                raise ValueError("Install SciPy for field solves or select 1D foil network.") from exc
            raise

    def inductance(self):
        al = pm.resolve_A_L_nH(self.mat, self.core, self.geometry["gap_mm"], self.geometry["t_adh_um"])
        return self.turns[self.primary] ** 2 * al * 1e-9

    def defaults(self, f_khz, temp):
        # Illustrative, feasible duty and RMS values. For a DCM start use equally
        # long charge and discharge intervals and distribute the secondary MMF.
        on = min(.8, 350. / float(f_khz))
        v = 24.
        duty = on * f_khz * .001
        scale = 1.
        if self.default_shape != "Forward pulses":
            scale = v * on * 1e-6 / self.inductance()
            scale *= math.sqrt(duty / 3.) if self.default_shape == "Flyback" else 1.
        values = dict(mode=LOSS, model="Coupled foil", mesh="Standard", shape=self.default_shape,
                      f=f"{f_khz:g}", t=f"{temp:g}", h="9", v=f"{v:g}", on=f"{on:.9g}",
                      file="", capfile="", rlc=True, fringe=False, sections="4", driven=self.primary,
                      low="10", high="30000", count="161", sweep=FIXED)
        for name, amp in pm.default_winding_currents(self.plan).items():
            values["amp_"+name] = f"{abs(amp) * scale:.9g}"
            values["phase_"+name] = "180" if amp < 0 else "0"
            values["shunt_"+name] = "0"
            values["load_"+name] = ""
        return values

    def excitation(self, v, *, solve_ramp=False):
        """Use the same ideal waveforms as Operating point, or signed measured samples."""
        shape = SHAPES[v["shape"]]
        f = number(v["f"], "Frequency", positive=True) * 1e3
        if shape == "file":
            if not v["file"]:
                raise ValueError("Choose a CSV or TSV with one full period of winding currents.")
            data = read_waveforms(v["file"], self.names, f_hz=f)
            return dict(data, phasors=None, warnings=[], description=data["source"])
        amps = {name: number(v["amp_"+name], name+" RMS", nonnegative=True) for name in self.names}
        if shape == "sine":
            phase = {n: number(v["phase_"+n], n+" phase") for n in amps}
            current = {n: amp * np.exp(1j*np.deg2rad(phase[n])) for n, amp in amps.items()}
            # Sampling here is for the preview only. Pass the exact RMS phasors to the solve.
            t = np.linspace(0., 1., 161)
            segments = {}
            for name, z in current.items():
                a = np.sqrt(2.) * np.real(z * np.exp(2j*np.pi*t))
                segments[name] = list(zip(t[:-1], t[1:], a[:-1], a[1:]))
            return dict(f_hz=f, phasors={1: current}, segments=segments, warnings=[],
                        description="Sine", note="Port currents are RMS phasors referenced to cosine.")
        on = number(v["on"], "On time", positive=True) * 1e-6
        if on*f >= 1.:
            raise ValueError("Leave a positive off interval in each switching period.")
        di = 0.
        note = f"Duty {100*on*f:.4g}%"
        if shape != "pulse":
            voltage = number(v["v"], "On voltage", positive=True)
            fringe = self.has_joint and v.get("fringe", False)
            if fringe and solve_ramp:
                from planar_magnetics_fringe import low_frequency_inductance
                field = low_frequency_inductance(self.d, self.plan, self.stack, self.core, self.mat,
                    temp_C=number(v["t"], "Temperature"), mesh=v["mesh"].lower(), **self.geometry)
                inductance = field.self_H[self.primary]
                basis = f"100 Hz 2D open self-inductance, {v['mesh'].lower()} mesh, including leakage"
            else:
                inductance = self.inductance()
                basis = "static reluctance, no gap fringing"
                if fringe:
                    basis += " (preview only, Calculate uses 2D)"
            di = voltage*on/inductance
            note += f" · Current ramp {di:.5g} A from {inductance*1e6:.5g} µH · {basis}"
        w = pm.ideal_winding_waveforms(self.plan, shape, on*f, amps, di)
        return dict(f_hz=f, phasors=None, segments=w["segments"], description=w["text"],
                    warnings=w["mismatch"] + w["notes"], note=note)

    def solve(self, inputs, *, stopped=None, progress=None):
        """Return None on cooperative cancellation, including during the last field solve."""
        from planar_magnetics_harmonics import harmonic_loss
        from planar_magnetics_rlc import solve_rlc, sweep_rlc
        from planar_magnetics_rlc_caps import layer_network
        v = dict(inputs)
        def cancelled():
            return stopped is not None and stopped.is_set()

        if cancelled():
            return None
        temp = number(v["t"], "Temperature", nonnegative=False)
        pm._rho_cu(temp)
        model = MODELS[v["model"]]
        mesh = "standard" if model == "layers" else v["mesh"].lower()
        sweeping = v["mode"] == SWEEP
        rlc = sweeping or v["rlc"]
        caps, options = None, {}
        def field(f):
            return self.matrix(float(f), temp, model, mesh)

        if sweeping:
            start = number(v["low"], "Start frequency", positive=True)*1e3
            end = number(v["high"], "Stop frequency", positive=True)*1e3
            count = number(v["count"], "Sweep points", positive=True, integer=True)
            if not start < end or not math.isfinite(end):
                raise ValueError("Stop frequency must exceed start frequency.")
            if not 3 <= count <= 2001:
                raise ValueError("Choose 3 to 2001 logarithmically spaced points.")
            f = number(v["f"], "Reference frequency", positive=True)*1e3 if v["sweep"] == FIXED else start
            driven = v["driven"]
            if driven not in self.names:
                raise ValueError("Choose a winding to drive.")
            frequencies = np.geomspace(start, end, count)
            options["loads_ohm"] = {n: number(v["load_"+n], n+" load", positive=True)
                                    for n in self.names if str(v["load_"+n]).strip()}
        else:
            source = self.excitation(v, solve_ramp=True)
            if cancelled():
                return None
            f = source["f_hz"]
            h = 1 if source["phasors"] else number(v["h"], "Highest harmonic", positive=True, integer=True)
            if h > 500:
                raise ValueError("Choose a highest harmonic of 500 or less.")
        if rlc:
            sections = number(v["sections"], "Sections per foil", positive=True, integer=True)
            if not 1 <= sections <= 16:
                raise ValueError("Choose 1 to 16 sections per foil.")
            options["sections"] = sections
            options["shunt_F"] = {n: number(v["shunt_"+n], n+" capacitance", nonnegative=True)*1e-12
                                  for n in self.names}
            caps = layer_network(self.d, self.plan, self.stack, self.core, **self.geometry,
                                 path=v["capfile"] or None)
        if cancelled():
            return None
        result = {"inputs": v, "caps": caps, "names": self.names, "turns": self.turns,
                  "f_hz": f, "model": v["model"] + ("" if model == "layers" else " · "+mesh+" mesh"),
                  "temperature": temp, "owners": self.stack.layer_windings, "sweep": None,
                  "model_warning": pm.field_model_warning(model, self.geometry["t_adh_um"])}
        if not sweeping:
            def distribute(matrix, drives):
                return solve_rlc(matrix, drives, caps, **options)
            loss = harmonic_loss(self.d, self.plan, self.stack, f,
                                 None if source["phasors"] else source["segments"], temp,
                                 harmonics=h, phasors=source["phasors"], matrix_at=field,
                                 solver=model, mesh=mesh, stopped=stopped, progress=progress,
                                 distributed=distribute if rlc else None)
            if loss is None or cancelled():
                return None
            screen = _drive_screen(loss["rows"], self.turns, self.core, pm.flux_reference_mT(self.mat, temp))
            result.update(loss=loss, source=source, screen=screen)
        else:
            if progress:
                progress(1, count if v["sweep"] == REBUILD else 1, f)
            matrix = field(f)
            if cancelled():
                return None
            if v["sweep"] == FIXED:
                sweep = sweep_rlc(matrix, driven, caps, frequencies, stopped=stopped, **options)
                if sweep is None or cancelled():
                    return None
            else:
                z = []
                for k, frequency in enumerate(frequencies):
                    if cancelled():
                        return None
                    if k and progress:
                        progress(k+1, count, frequency)
                    matrix = field(frequency)
                    if cancelled():
                        return None
                    r = solve_rlc(matrix, {n: float(n == driven) for n in self.names}, caps, **options)
                    z.append(r["voltages"][driven])
                # Recomputed sweeps only claim peaks at sampled points.
                magnitude = np.abs(z)
                maxima = np.where((magnitude[1:-1] > magnitude[:-2]) &
                                  (magnitude[1:-1] > magnitude[2:]))[0]+1
                sweep = dict(f_hz=frequencies, Z_ohm=np.asarray(z), peaks_hz=frequencies[maxima].tolist(),
                             peak_Z_ohm=np.asarray(z)[maxima].tolist())
            sweep["fixed"] = v["sweep"] == FIXED
            result.update(sweep=sweep, driven=driven)
        return result
