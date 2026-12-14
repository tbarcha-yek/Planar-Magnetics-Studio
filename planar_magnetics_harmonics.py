"""Apply a frequency-specific winding field solution to each current harmonic.

Currents are signed into IN. Positive-frequency coefficients use exp(+jωt)
and RMS units. The DC component is handled separately. The reported heat
includes only the harmonics solved, with the omitted RMS shown per port.
"""
from collections.abc import Mapping
import math

import numpy as np

import planar_magnetics_toolkit as pm


def _array_coefficients(data, harmonics, stopped):
    """Batched version of waveform_spectrum's centered linear-segment integral."""
    # A long imported cycle may contain millions of segments. Bound memory
    # in both dimensions and make the calculation interruptible.
    result = np.zeros(harmonics, complex)
    block = min(32, harmonics)
    chunk = 65536 // block
    for first in range(0, harmonics, block):
        k = np.arange(first + 1, min(first + block, harmonics) + 1)[:, None]
        for start in range(0, len(data), chunk):
            if stopped is not None and stopped.is_set():
                return None
            a, b, u, v = data[start:start+chunk].T
            width = b-a
            x = np.pi * (k * width)
            sinc = np.sinc(k * width)
            derivative = (np.cos(x) - sinc) / x
            small = abs(x) < .01
            t = x[small]
            derivative[small] = t * (-1/3 + t*t * (1/30 - t*t/840))
            phase = np.exp(-1j*np.pi*k*(a+b))
            coeff = width/2 * phase * ((u+v)*sinc + 1j*(v-u)*derivative)
            result[first:first+block] += coeff.sum(axis=1)
    return result


def _spectrum(segments, harmonics, stopped):
    """Return the mean, AC mean square and individual complex RMS currents."""
    if not isinstance(segments, (np.ndarray, tuple, list)):
        segments = list(segments)
    if not len(segments):
        return 0., 0., np.zeros(harmonics, complex)
    data = np.asarray(segments)
    if np.iscomplexobj(data):
        raise ValueError("Use real instantaneous samples or supply complex RMS phasors.")
    data = data.astype(float, copy=False)
    if data.ndim != 2 or data.shape[1] != 4 or not np.isfinite(data).all():
        raise ValueError("Each segment needs four finite numbers (t0, t1, i0, i1).")
    if np.any((data[:, 0] < 0) | (data[:, 0] > data[:, 1]) | (data[:, 1] > 1 + 1e-12)):
        raise ValueError("Waveform segments need 0 ≤ t0 ≤ t1 ≤ 1.")
    data = data[data[:, 1] > data[:, 0]]
    if not len(data):
        return 0., 0., np.zeros(harmonics, complex)
    if np.any(np.diff(data[:, 0]) < 0):
        data = data[data[:, 0].argsort()]
    a, b, u, v = data.T
    gaps = a[1:] - b[:-1]
    if np.any(gaps < -1e-12):
        raise ValueError("Waveform segments cannot overlap within a period.")
    # A missing interval carries zero. On fully covered cycles, shift a
    # large DC bias out of the integral to preserve even a tiny AC ripple.
    missing = a[0] + (1 - b[-1]) + gaps.sum()
    shift = float(u[0]) if not missing else 0.
    data[:, 2:] -= shift
    widths = b-a
    mean = float(widths @ ((u+v) / 2))
    left, right = u-mean, v-mean
    ac2 = float(widths @ ((left*left + left*right + right*right)/3)
                + max(0., missing) * mean**2)
    if len(data) <= 64:
        c = pm.waveform_spectrum(data, harmonics)["c"]
    else:
        c = _array_coefficients(data, harmonics, stopped)
        if c is None:
            return None
    amps = np.sqrt(2.) * c
    # Exact nulls of a pulse train can leave a sub-ulp sine residual.
    # Avoid an expensive field solve for an absent spectral line.
    amps[abs(amps) <= 32*np.finfo(float).eps*math.sqrt(ac2)] = 0j
    return mean + shift, ac2, amps


def _order(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 1:
        raise ValueError("Harmonic orders must be positive whole numbers.")
    return int(value)


def _check_names(values, names):
    if not isinstance(values, Mapping):
        raise ValueError("Supply a mapping keyed by winding name.")
    if set(values) - set(names):
        raise ValueError("Unknown winding in the input currents. Expected " + ", ".join(names) + ".")


def _prepare(names, waveforms, phasors, dc, harmonics, stopped):
    if (waveforms is None) == (phasors is None):
        raise ValueError("Supply either waveform segments or RMS phasors.")
    if waveforms is not None:
        if dc is not None:
            raise ValueError("The DC current is already included in a waveform.")
        _check_names(waveforms, names)
        count = _order(5 if harmonics is None else harmonics)
        spectra = {}
        for name in names:
            if stopped is not None and stopped.is_set():
                return None
            spectra[name] = _spectrum(waveforms.get(name, ()), count, stopped)
            if spectra[name] is None:
                return None
    else:
        if not isinstance(phasors, Mapping):
            raise ValueError("Supply a mapping of harmonic orders to winding phasors.")
        dc = dc if dc is not None else {}
        _check_names(dc, names)
        highest = max((_order(k) for k in phasors), default=1)
        count = _order(highest if harmonics is None else harmonics)
        amps = {name: np.zeros(count, complex) for name in names}
        ac2 = dict.fromkeys(names, 0.)
        for k, drive in phasors.items():
            _check_names(drive, names)
            for name, value in drive.items():
                current = complex(value)
                ac2[name] += abs(current)**2
                if k <= count:
                    amps[name][k-1] = current
        if any(complex(v).imag for v in dc.values()):
            raise ValueError("DC currents must be real.")
        spectra = {n: (complex(dc.get(n, 0.)).real, ac2[n], amps[n]) for n in names}
    for mean, ac2, amps in spectra.values():
        if not (math.isfinite(mean*mean) and math.isfinite(ac2) and np.isfinite(amps).all()):
            raise ValueError("The winding current spectrum must be finite.")
    return count, spectra


def _summarize(spectra, turns, f0_hz, rows, resistance):
    windings = {}
    for name, (mean, ac2, amps) in spectra.items():
        represented = float(np.vdot(amps, amps).real)
        missing = max(0., ac2 - represented)
        if missing < 32 * np.finfo(float).eps * ac2:
            missing = 0.
        rms = math.hypot(mean, math.sqrt(ac2))
        p_dc = mean**2 * resistance[name]
        p_ac = sum(row["windings"][name] for row in rows)
        windings[name] = {
            "I_dc": mean, "I_dc_A": mean, "I_rms": rms, "I_rms_A": rms,
            "I_ac_rms": math.sqrt(ac2), "I_ac_solved_rms": math.sqrt(represented),
            "I_tail_rms": math.sqrt(missing), "ac_resolved": 1 - missing/ac2 if ac2 else 1.,
            "R_dc_ohm": resistance[name], "P_dc_W": p_dc, "P_ac_W": p_ac, "P_ac_rest_W": 0.,
            "P_cu_W": p_dc+p_ac, "P_W": p_dc+p_ac,
            "R_ac_eff_ohm": p_ac / represented if represented else None,
        }
    p_dc = sum(w["P_dc_W"] for w in windings.values())
    p_ac = sum(row["P_W"] for row in rows)
    p_dielectric = sum(row["P_dielectric_W"] for row in rows)
    if not math.isfinite(p_dc + p_ac + p_dielectric):
        raise ValueError("Harmonic power is outside the numerical range.")
    return {
        "harmonics": len(rows), "f0_hz": f0_hz, "f_top_hz": len(rows)*f0_hz,
        "windings": windings, "rows": rows, "P_W": p_dc+p_ac, "P_cu_W": p_dc+p_ac,
        "P_dc_W": p_dc, "P_ac_W": p_ac, "P_dielectric_W": p_dielectric,
        "P_ac_by_harmonic_W": [r["P_W"] for r in rows], "P_ac_rest_W": 0.,
        "net_dc_At": sum(turns[n]*w["I_dc"] for n, w in windings.items()),
        "net_ac_rms_At": math.sqrt(sum(abs(row["net_At"])**2 for row in rows)),
        "ac_resolved": min(w["ac_resolved"] for w in windings.values()),
    }


def harmonic_loss(d, plan, stack, f0_hz, waveforms=None, temp_C=20., *,
                  harmonics=None, phasors=None, dc=None, solver="coupled", mesh="standard",
                  matrix_at=None, distributed=None, progress=None, stopped=None, **field_options):
    """DC and frequency-resolved copper heat for an arbitrary simultaneous drive.

    Use either waveforms={name: [(t0,t1,i0,i1), ...]} in normalized time or
    phasors={1: {name: I_rms_complex, ...}, 2: {...}, ...} with optional
    dc={name: I_dc}. Missing currents are zero. The default cutoff is five
    for sampled waveforms and the highest supplied order for phasors.
    I_tail_rms is actual omitted source current. ac_resolved is the share
    of source AC mean square retained, not the fraction of heat captured.
    No guess for the omitted power is added. R_ac_eff_ohm is referenced to
    the retained AC mean square and is undefined for a port without AC.

    matrix_at(f_hz) may provide cached ac_resistance_matrix reports for
    this design and temperature. distributed(matrix, currents) may call
    solve_rlc for the current drive, with no external resistive loads.
    The resulting winding heat replaces the bare field heat. The latter
    remains under rows[k-1]['P_field_W']. P_W always denotes copper.
    Dielectric loss is separate. net_At uses the effective coil currents,
    while port_net_At uses the terminal drive. progress(k,count,f_hz) is
    called before each row. A set threading.Event in stopped returns None.
    """
    if stopped is not None and stopped.is_set():
        return None
    turns = {w.name: w.turns for w in plan.windings}
    names = tuple(turns)
    if not names or len(names) != len(plan.windings):
        raise ValueError("Provide a nonempty set of uniquely named windings.")
    try:
        f0_hz, temp_C = float(f0_hz), float(temp_C)
        pm._rho_cu(temp_C)
        if not math.isfinite(f0_hz) or f0_hz <= 0:
            raise ValueError("Switching frequency must be finite and positive.")
        prepared = _prepare(names, waveforms, phasors, dc, harmonics, stopped)
    except (TypeError, OverflowError) as exc:
        raise ValueError("Check the waveform, harmonic orders, frequency and temperature.") from exc
    if prepared is None:
        return None
    count, spectra = prepared
    if not math.isfinite(f0_hz*count):
        raise ValueError("Harmonic frequency is outside the numerical range.")
    if matrix_at is None:
        def matrix_at(f_hz):
            return pm.ac_resistance_matrix(d, plan, stack, f_hz, temp_C, solver=solver,
                                           mesh=mesh, **field_options)

    rows = []
    only_dc = not any(amps.any() for _, _, amps in spectra.values())
    resistance = None
    for k in range(1, count+1):
        f = k * f0_hz
        if progress is not None:
            progress(k, count, f)
        if stopped is not None and stopped.is_set():
            return None
        currents = {n: complex(spec[2][k-1]) for n, spec in spectra.items()}
        port_mmf = sum(turns[n] * currents[n] for n in names)
        row = {"k": k, "f_hz": f, "currents": currents, "port_net_At": port_mmf,
               "coil_currents": currents, "net_At": port_mmf, "P_W": 0., "P_field_W": 0.,
               "P_dielectric_W": 0., "windings": dict.fromkeys(names, 0.),
               "R_ohm": None, "L_field_H": None, "rlc": None}
        rows.append(row)
        # The first field report also contains the DC network on the same
        # geometry, including contact and barrel paths for the chosen feed.
        if not any(currents.values()) and not (only_dc and k == 1):
            continue
        matrix = matrix_at(f)
        if stopped is not None and stopped.is_set():
            return None
        if (tuple(matrix["names"]) != names or matrix["turns"] != turns
                or not math.isclose(matrix["f_hz"], f, rel_tol=1e-12)
                or not math.isclose(matrix["temp_C"], temp_C, abs_tol=1e-10, rel_tol=0.)):
            raise ValueError("The field matrix must match the winding order, turns, frequency and temperature.")
        if resistance is None:
            resistance = matrix["R_dc_ohm"]
        if only_dc:
            continue
        bare = pm.matrix_copper_loss(matrix, currents)
        row.update(R_ohm=matrix["R_ohm"], L_field_H=matrix.get("L_field_H"), P_field_W=bare["P_W"])
        loss = bare
        if distributed is not None:
            loss = distributed(matrix, currents)
            if stopped is not None and stopped.is_set():
                return None
            if loss.get("P_load_W", 0.) != 0:
                raise ValueError("Use the switching circuit port currents without additional resistive loads.")
            coil = loss["coil_currents"]
            row.update(rlc=loss, P_dielectric_W=loss["P_dielectric_W"], coil_currents=coil,
                       net_At=sum(turns[n] * coil[n] for n in names))
        heat = {n: float(loss["windings"][n]["P_W"]) for n in names}
        if not math.isclose(sum(heat.values()), loss["P_W"], rel_tol=1e-7, abs_tol=1e-14):
            raise ValueError(f"Regional copper heat does not sum to total copper loss at harmonic {k}.")
        row.update(P_W=float(loss["P_W"]), windings=heat)
    return _summarize(spectra, turns, f0_hz, rows, resistance)
