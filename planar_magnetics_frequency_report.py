"""Common numerical tables for the on-screen viewer and spreadsheet export."""
import math
import numpy as np

from planar_magnetics_frequency import MODELS


def _angle(z):
    return math.degrees(np.angle(z)) if abs(z) else None


def _phasor(z):
    return (abs(z), _angle(z))


def drive_summary(screen):
    """Use the highest implied RMS voltage, which may be on an open winding."""
    volts = screen["port_ac_V"]
    name = max(volts, key=volts.get)
    return (f'{name} {volts[name]:.4g} V AC RMS · estimated half-swing '
            f'{screen["half_min_mT"]:.4g} mT at the smallest section')


def _loss_tables(data):
    loss, names = data["loss"], data["names"]
    rows = loss["rows"]
    totals, harmonic, currents, matrices, sections, power = [], [], [], [], [], []
    for n in names:
        w = loss["windings"][n]
        totals.append((n, w["I_rms_A"], w["I_dc_A"], w["I_ac_rms"], w["I_tail_rms"],
                       1e3*w["P_dc_W"], 1e3*w["P_ac_W"], 1e3*w["P_cu_W"], 100*w["ac_resolved"]))
    for row in rows:
        k, freq, rlc = row["k"], row["f_hz"] / 1e3, row["rlc"]
        harmonic.append((k, freq, abs(row["net_At"]), *(row["windings"][n]*1e3 for n in names),
                         row["P_W"]*1e3, row["P_field_W"]*1e3, row["P_dielectric_W"]*1e3))
        for i, n in enumerate(names):
            port, coil = row["currents"][n], row["coil_currents"][n]
            volts = row["port_voltages"][n]
            currents.append((k, n, *_phasor(port), *_phasor(coil),
                             *_phasor(port-coil), *_phasor(volts)))
            if row["R_ohm"] is not None:
                for j, m in enumerate(names):
                    matrices.append((k, freq, n, m, row["R_ohm"][i][j]*1e3,
                                     row["L_field_H"][i][j]*1e6))
        if rlc:
            power.append((k, freq, rlc["P_input_W"]*1e3, row["P_W"]*1e3,
                          row["P_dielectric_W"]*1e3, rlc["P_residual_W"]*1e6))
            for layer, values in zip(data["caps"]["layer_indices"], rlc["segments_A"]):
                for index, z in enumerate(values, 1):
                    sections.append((k, freq, layer+1, data["owners"][layer], index,
                                     *_phasor(z), z.real, z.imag))
    tables = {
        "Winding totals": (("Port", "RMS A", "DC A", "AC A", "Tail A", "DC mW", "AC mW",
                            "Cu mW", "AC I² %"), totals),
        "Harmonics": (("Order", "kHz", "MMF At", *(n+" mW" for n in names),
                       "Cu mW", "No C mW", "Diel. mW"), harmonic),
        "Phasors": (("Order", "Port", "Port A", "Port °", "Coil A", "Coil °", "Cap A", "Cap °",
                     "Port V", "V °"), currents),
        "Port voltages": (("Port", "AC RMS V", "DC V", "Total RMS V"),
                          _voltages(loss, data["screen"])),
        "Field matrices": (("Order", "kHz", "Row", "Column", "R AC mΩ", "L µH"), matrices),
    }
    if sections:
        tables["Foil sections"] = (("Order", "kHz", "Layer", "Port", "Section", "RMS A",
                                    "Phase °", "Real A", "Imag A"), sections)
        tables["Power balance"] = (("Order", "kHz", "Input mW", "Cu mW", "Diel. mW", "Residual µW"), power)
    return tables


def _voltages(loss, screen):
    values = []
    for name, ac in screen["port_ac_V"].items():
        w = loss["windings"][name]
        dc = w["I_dc_A"] * w["R_dc_ohm"]
        values.append((name, ac, dc, math.hypot(ac, dc)))
    return values


def tables_for(data):
    sweep = data["sweep"]
    if sweep is None:
        return _loss_tables(data)
    titles = ("kHz", "|Z| Ω", "Phase °", "Real Ω", "Imag Ω")
    def values(freq, zs):
        return [(f/1e3, *_phasor(z), z.real, z.imag) for f, z in zip(freq, zs)]
    return {"Impedance": (titles, values(sweep["f_hz"], sweep["Z_ohm"])),
            "Impedance peaks": (titles, values(sweep["peaks_hz"], sweep["peak_Z_ohm"]))}


def notes_for(data):
    v, sweep, caps = data["inputs"], data["sweep"], data["caps"]
    lines = [f'{data["model"]} · {data["temperature"]:g} °C · device terminals',
             "Winding order    " + "    ".join(f"{n} {t}T" for n, t in data["turns"].items())]
    if data["model_warning"]:
        lines.append(data["model_warning"])
    if MODELS[v["model"]] == "plated":
        lines.append("Link vias use a thin-wall model with current along and around each barrel. "
                     "Device terminals bypass the terminal feed vias.")
    if sweep is None:
        loss, source = data["loss"], data["source"]
        bare = loss["P_dc_W"] + sum(r["P_field_W"] for r in loss["rows"])
        s = data["screen"]
        ref = s["reference_mT"]
        lines.extend([source["description"], source["note"], *source["warnings"],
                      drive_summary(s),
                      ("Saturation warning. Even a centered swing reaches the material reference. "
                       "Check the imposed currents before using these linear results." if s["exceeds"] else ""),
                      f'Estimated AC swing {s["swing_mT"]:.5g} mT peak to peak on the effective area. '
                      f'The half-swing check uses {s["area_mm2"]:g} mm². ' +
                      (f'Material reference {ref:g} mT assuming core and copper temperatures agree.'
                       if ref is not None else "No material flux reference at this temperature."),
                      "The screen estimates common flux from the turns component of field L and the mean coil ampere-turns. "
                      "Leakage can affect this estimate. DC flux, saturation and omitted harmonics are unresolved. "
                      "Check actual volt-seconds, reset and bias separately.",
                      "Port voltages include retained orders only. DC voltage uses the winding DC resistance.",
                      f'Fundamental {loss["f0_hz"]/1e3:.10g} kHz · orders 1–{loss["harmonics"]} · upper limit {loss["f_top_hz"]/1e3:.10g} kHz',
                      f'DC copper {loss["P_dc_W"]*1e3:.9g} mW · AC copper {loss["P_ac_W"]*1e3:.9g} mW',
                      f'Copper {loss["P_W"]*1e3:.9g} mW · without capacitance {bare*1e3:.9g} mW',
                      f'Dielectric {loss["P_dielectric_W"]*1e3:.9g} mW · copper + dielectric {(loss["P_W"]+loss["P_dielectric_W"])*1e3:.9g} mW',
                      f'Net MMF {loss["net_dc_At"]:.7g} At DC · {loss["net_ac_rms_At"]:.7g} At RMS over retained AC orders',
                      f'Lowest retained AC mean square {loss["ac_resolved"]*100:.7g}% across ports. Higher orders contribute no watts to this sum.',
                      "Currents and voltages are RMS phasors, positive into IN. The phase reference is cosine at the start of the period.",
                      "R and L are the field matrices before adding capacitance. No C is the AC copper heat for the same port currents without capacitive paths.",
                      "The waveform fixes the injected terminal currents. No core heat or empirical AC multiplier is included."])
        if v["shape"] in ("DC plus ripple", "Flyback", "Forward pulses"):
            lines.append(f'On time {v["on"]} µs' + (f' · On voltage {v["v"]} V' if v["shape"] != "Forward pulses" else ""))
        if caps:
            lines.append("Coil current is the signed average per turn after summing parallel paths. Cap A is the magnitude of the port minus coil phasor, including any shunt. Sections run from IN to OUT.")
    else:
        lines.extend([f'Input impedance at {data["driven"]}, 1 A RMS injected. Undriven pairs float except for the listed parallel loads.',
                      "The sweep current normalizes a linear impedance. Check the actual drive under Harmonic loss.",
                      f'Log sweep from {sweep["f_hz"][0]/1e3:.8g} to {sweep["f_hz"][-1]/1e3:.8g} kHz, {len(sweep["f_hz"])} points.',
                      (f'R and L fixed at {data["f_hz"]/1e3:g} kHz. Peak locations are screening estimates.'
                       if sweep["fixed"] else "R and L recomputed at each frequency. Peak locations use sampled values."),
                      "A coarse sweep can miss a narrow peak. Refine the range and compare with measured impedance."])
    if caps:
        lines += [f'{caps["source"]} · {v["sections"]} sections per foil · tan δ {caps["tan_delta"]:g}',
                  caps["note"], "The distributed model apportions foil impedance along the path. Core permeability and loss tangent stay fixed. External capacitances are linear."]
        for n in data["names"]:
            load = v["load_"+n] if sweep is not None else ""
            lines.append(f'{n} external shunt {v["shunt_"+n]} pF' + (f" · load {load} Ω" if str(load).strip() else ""))
    else:
        lines.append("Distributed capacitance disabled.")
    return [s for s in lines if s]


def format_value(value, digits=6):
    if value is None:
        return "—"
    if isinstance(value, str):
        return value.replace("\t", " ").replace("\n", " ")
    return f"{value:.{digits}g}"


def report_text(data, context):
    lines = [data["inputs"]["mode"], context, *notes_for(data)]
    for title, (columns, rows) in tables_for(data).items():
        lines.extend(["", title, "\t".join(columns)])
        lines.extend("\t".join("" if x is None else format_value(x, 12) for x in row) for row in rows)
    return "\n".join(lines)
