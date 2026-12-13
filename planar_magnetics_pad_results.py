# -*- coding: utf-8 -*-
"""Pad-port postprocessing for native AEDT scripts (IronPython 2.7 or CPython).

The exporter creates a linear, lossless core and dielectric. Only PCB copper
has conductivity. Currents enter the positive port contact and use peak phasors.
Functions in this module are also embedded in Studio's generated AEDT script.
"""
import io
import math
import os


def _pp_finite(x):
    return not (math.isinf(x) or math.isnan(x))


def _pp_write_csv(path, header, rows):
    def cell(x):
        if x is None:
            return u""
        if isinstance(x, float):
            return u"%.12g" % x
        return u'"%s"' % (u"%s" % x).replace('"', '""')
    with io.open(path, "w", encoding="utf-8") as out:
        for row in [header] + list(rows):
            out.write(u",".join(cell(x) for x in row) + u"\n")


def _pp_read_si(report, kind, solution, ctx, expr, frequency):
    families = ["Freq:=", ["All"]]
    if kind == "Fields":
        families += ["Phase:=", ["0deg"]]
    data = list(report.GetSolutionDataPerVariation(kind, solution, ctx, families, [expr]))
    if len(data) != 1:
        raise ValueError("Expected one solved variation for " + expr)
    data = data[0]
    freqs = [float(v) for v in data.GetSweepValues("Freq", True)]
    hits = [i for i, f in enumerate(freqs) if abs(f-frequency) <= max(.001, frequency*1e-8)]
    if len(hits) != 1:
        raise ValueError("Missing or duplicate requested frequency for " + expr)
    ix = hits[0]
    real = float(data.GetRealDataValues(expr, True)[ix])
    imag = float(data.GetImagDataValues(expr, True)[ix]) if data.IsDataComplex(expr) else 0.
    if not (_pp_finite(real) and _pp_finite(imag)):
        raise ValueError("Nonfinite Maxwell value for " + expr)
    return complex(real, imag)


def _pp_integral(design, solution, frequency, energy):
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    fields.CalcStack("clear")
    if energy:
        fields.EnterQty("B")
        fields.EnterQty("H")
        fields.CalcOp("Conj")
        fields.CalcOp("Dot")
        fields.CalcOp("Real")
        fields.EnterScalar(.25)
        fields.CalcOp("*")
        label = "PM_Pad_Magnetic_J"
    else:
        fields.EnterQty("OhmicLoss")
        label = "PM_Pad_Copper_W"
    fields.EnterVol("AllObjects")
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(label, "Fields")
    value = _pp_read_si(report, "Fields", solution, [], label, frequency)
    if value.imag != 0 or value.real < 0:
        raise ValueError("Invalid field integral " + label)
    return value.real


def _pp_terminal_catalog(report, solution, notes):
    """Enumerate actual quantities. Report types and terminal IDs vary by AEDT release."""
    catalog = {}
    for kind in report.GetAvailableReportTypes():
        if str(kind).lower() == "fields":
            continue
        for ctx in (["Domain:=", "Sweep"], []):
            try:
                categories = report.GetAllCategories(kind, "Data Table", solution, ctx)
            except Exception as error:
                notes.append("%s categories: %s" % (kind, error))
                continue
            for category in categories:
                if not any(s in str(category).lower() for s in ("voltage", "current", "port", "terminal")):
                    continue
                try:
                    q = list(report.GetAllQuantities(kind, "Data Table", solution, ctx, category))
                except Exception as error:
                    notes.append("%s/%s: %s" % (kind, category, error))
                    continue
                notes.append("%s/%s: %s" % (kind, category, ", ".join(map(str, q))))
                for expr in q:
                    catalog.setdefault(str(expr).lower(), (str(kind), ctx, str(expr)))
    return catalog


def _pp_terminals(design, solution, actual_ports, frequency, notes):
    report = design.GetModule("ReportSetup")
    catalog = _pp_terminal_catalog(report, solution, notes)
    values = {}
    for name, info in actual_ports.items():
        if not isinstance(info, dict):
            info = {"port": str(info)}
        port = info["port"]
        # Ansys Maxwell Integration with ECAD names the imported contact T1
        # and its paired reference T1_Ref. Some layout designs expose a port
        # stem already ending in T1. Read only an actual matched pair.
        nodes = []
        if info.get("positive") and info.get("negative"):
            nodes.append((info["positive"], info["negative"]))
        nodes += [(port, port + "_Ref"), (port + "_T1", port + "_T1_Ref")]
        values[name] = {}
        for code, quantity in (("V", "TerminalVoltage"), ("I", "TerminalCurrent")):
            # Layout component prefixes can appear only in ReportSetup. Allow
            # a component-qualified ID only when there is exactly one match.
            pairs = list(nodes)
            suffixes = (("_" + port + "_T1)").lower(), ("_" + port + ")").lower())
            hits = [entry[2] for key, entry in catalog.items()
                    if key.startswith(quantity.lower()+"(") and key.endswith(suffixes)]
            if len(hits) == 1:
                qualified = hits[0].split("(", 1)[1][:-1]
                pairs.append((qualified, qualified + "_Ref"))
            for pos, neg in pairs:
                first = catalog.get(("%s(%s)" % (quantity, pos)).lower())
                second = catalog.get(("%s(%s)" % (quantity, neg)).lower())
                if first is None or second is None:
                    continue
                try:
                    a = _pp_read_si(report, first[0], solution, first[1], first[2], frequency)
                    b = _pp_read_si(report, second[0], solution, second[1], second[2], frequency)
                except Exception as error:
                    notes.append("Cannot read %s and %s: %s" % (first[2], second[2], error))
                    continue
                if code == "V":
                    values[name][code] = a - b
                else:
                    if abs(a+b) > 1e-6 + .01*max(abs(a), abs(b)):
                        raise ValueError("%s terminal currents do not balance: %s, %s" % (name, a, b))
                    values[name][code] = a
                break
    return values


def _pp_terminal_power(drives, ports):
    """Independent real input power. Only driven current or voltage ports contribute."""
    watts = 0.
    for name, (kind, amplitude) in drives.items():
        if not amplitude:
            continue
        measured = ports.get(name, {})
        if kind == "Current" and "V" in measured:
            watts += .5*(measured["V"]*complex(amplitude).conjugate()).real
        elif kind == "Voltage" and "I" in measured:
            watts += .5*(amplitude*measured["I"].conjugate()).real
        else:
            return None
    return watts


def _pp_validate_case(result, drives):
    loss = result["copper_W"]
    if not _pp_finite(loss) or loss <= 0:
        raise ValueError("No positive PCB copper heat for an energized solve. Check layout ports and included volumes.")
    for name, (kind, imposed) in drives.items():
        q = "V" if kind == "Voltage" else "I"
        measured = result.get("ports", {}).get(name, {}).get(q)
        if measured is not None and abs(measured-imposed) > 1e-5 + .01*abs(imposed):
            raise ValueError("%s imposed %s=%s, measured %s. Verify proxy identity, orientation and drive." %
                             (name, q, imposed, measured))


def _pp_collect_results(directory, names, frequency_hz, primary, secondary, run_case, short_peak_A=1.):
    """Solve N unit drives, in-phase pairs, and an independent, voltage-driven short."""
    names = list(names)
    if (not names or len(set(names)) != len(names) or primary not in names
            or secondary is not None and (secondary not in names or secondary == primary)):
        raise ValueError("Pad ports must be distinct; select a valid primary and a separate shorted port.")
    if not (_pp_finite(frequency_hz) and frequency_hz > 0 and _pp_finite(short_peak_A) and short_peak_A > 0):
        raise ValueError("Pad-port comparison requires a positive frequency and positive peak drive.")
    omega = 2 * math.pi * frequency_hz
    run_rows = []
    power_checks = []
    def solve(label, drives):
        result = run_case(label, drives)
        _pp_validate_case(result, drives)
        phasors = result.get("ports", {})
        energy = result.get("magnetic_J")
        if energy is not None and (not _pp_finite(energy) or energy <= 0):
            result["magnetic_J"] = None
        terminal_w = result.get("terminal_power_W")
        if terminal_w is None:
            terminal_w = _pp_terminal_power(drives, phasors)
        source = result.get("copper_source", "field integral")
        if terminal_w is not None and _pp_finite(terminal_w) and not source.startswith("terminal input"):
            field_w = result["copper_W"]
            power_checks.append((abs(terminal_w-field_w)/field_w, label, field_w, terminal_w))
        for name in names:
            v, i = phasors.get(name, {}).get("V"), phasors.get(name, {}).get("I")
            run_rows.append((label, name, drives[name][0], drives[name][1],
                             v.real if v is not None else None, v.imag if v is not None else None,
                             i.real if i is not None else None, i.imag if i is not None else None,
                             result["copper_W"], result.get("magnetic_J"),
                             source, terminal_w))
        _pp_write_csv(os.path.join(directory, "pad_port_runs.csv"),
                      ("case", "port", "source", "source_value_peak_SI", "V_real_V", "V_imag_V",
                       "I_real_A", "I_imag_A", "all_PCB_copper_W", "all_magnetic_energy_avg_J",
                       "copper_power_source", "total_terminal_power_W"), run_rows)
        return result

    bases = {}
    pairs = {}
    for m, driven in enumerate(names):
        drives = dict((name, ("Current", float(name == driven))) for name in names)
        bases[driven] = solve("Open%02d" % (m+1), drives)
    for i, a in enumerate(names):
        for j in range(i+1, len(names)):
            b = names[j]
            drives = dict((name, ("Current", float(name in (a, b)))) for name in names)
            result = solve("Pair%02d_%02d" % (i+1, j+1), drives)
            pairs[a, b] = pairs[b, a] = result

    lines = ["Jumper-free PCB ports | %.6g kHz" % (frequency_hz/1000.),
             "Positive current enters each winding at IN. All currents are peak.",
             "Copper resistance matrix (mOhm), row/column order: " + ", ".join(names)]
    matrix_rows = []
    terminal_z = {}
    field_z = {}
    for a in names:
        line = []
        for b in names:
            ea, eb = bases[a].get("magnetic_J"), bases[b].get("magnetic_J")
            if a == b:
                r = 2.*bases[a]["copper_W"]
                l = 4.*ea if ea is not None else None
            else:
                pair = pairs[a,b]
                r = pair["copper_W"] - bases[a]["copper_W"] - bases[b]["copper_W"]
                e = pair.get("magnetic_J")
                l = 2.*(e-ea-eb) if None not in (e, ea, eb) else None
            # Unit current is imposed exactly at winding b. Terminal voltage
            # is an independent cross-check on the energy/loss extractions.
            z = bases[b].get("ports", {}).get(a, {}).get("V")
            if z is not None:
                terminal_z[a, b] = z
            if l is not None:
                field_z[a, b] = complex(r, omega*l)
            matrix_rows.append((a, b, frequency_hz, 1e3*r, None if l is None else 1e6*l,
                                None if z is None else 1e3*z.real, None if z is None else 1e6*z.imag/omega))
            line.append("%.5f" % (1e3*r))
        lines.append("%s   %s" % (a, "   ".join(line)))
    _pp_write_csv(os.path.join(directory, "rac_matrix.csv"),
                  ("row_port", "column_port", "frequency_Hz", "Rac_mOhm", "L_energy_uH",
                   "Rterminal_mOhm", "Lterminal_uH"), matrix_rows)

    if secondary is not None:
        drives = dict((name, ("Current", 0.)) for name in names)
        drives[primary] = ("Current", short_peak_A)
        drives[secondary] = ("Voltage", 0.)
        sc = solve("DirectShort", drives)
        scale = short_peak_A**2
        rows = [("frequency_Hz", frequency_hz), ("primary_peak_A", short_peak_A),
                ("PCB_copper_W", sc["copper_W"]), ("Rsc_copper_mOhm", 2000.*sc["copper_W"]/scale)]
        if sc.get("magnetic_J") is not None:
            rows += [("Wmag_avg_J", sc["magnetic_J"]), ("Lsc_energy_nH", 4e9*sc["magnetic_J"]/scale)]
        ports = sc.get("ports", {})
        voltage = ports.get(primary, {}).get("V")
        if voltage is not None:
            z = voltage/short_peak_A
            rows += [("Vpri_peak_real_V", voltage.real), ("Vpri_peak_imag_V", voltage.imag),
                     ("Rsc_terminal_mOhm", 1e3*z.real), ("Lsc_terminal_nH", 1e9*z.imag/omega)]
        isec = ports.get(secondary, {}).get("I")
        if isec is not None:
            rows += [("Isec_peak_real_A", isec.real), ("Isec_peak_imag_A", isec.imag)]
        # With other ports open, the selected 2x2 submatrix alone determines
        # the floating zero-voltage secondary. Keep these predictions distinct
        # from the independent voltage-driven short, particularly for tiny Lsc.
        for label, zmat in (("terminal_matrix", terminal_z), ("copper_energy_matrix", field_z)):
            p, s = primary, secondary
            if all(key in zmat for key in ((p,p), (p,s), (s,p), (s,s))) and abs(zmat[s,s]) > 0:
                ratio = -zmat[s,p]/zmat[s,s]
                zin = zmat[p,p] + zmat[p,s]*ratio
                rows += [("Rsc_from_"+label+"_mOhm", 1e3*zin.real),
                         ("Lsc_from_"+label+"_nH", 1e9*zin.imag/omega),
                         ("Isec_over_Ipri_from_"+label+"_real", ratio.real),
                         ("Isec_over_Ipri_from_"+label+"_imag", ratio.imag)]
        _pp_write_csv(os.path.join(directory, "direct_short.csv"), ("quantity","value"), rows)
        lines += ["", "Direct short: drive %s, short %s at the pads" % (primary, secondary)]
        lines.extend("%s = %.9g" % row for row in rows)
        if voltage is None and sc.get("magnetic_J") is None:
            lines.append("Independent direct-short inductance unavailable: no terminal voltage or positive magnetic energy.")
    if power_checks:
        diff, label, field_w, terminal_w = max(power_checks)
        lines += ["", "Largest difference between terminal input and integrated PCB copper power: "
                  "%.4g%% (%s; field %.8g W, terminal %.8g W)." % (100*diff, label, field_w, terminal_w)]
    lines += ["", "Rac from PCB copper heating, with 1 A peak per active matrix port.",
              "See pad_port_runs.csv for power source, total terminal power and phasors for every drive.",
              "Rii = 2 Pi. Rij = P(i+j) - Pi - Pj for two in-phase 1 A peak currents.",
              "Magnetic-energy and terminal-reactance inductances are reported separately.",
              "Blank cells denote quantities not exposed or unavailable in the installed AEDT release.",
              "Each solve has a separate design. Inspect its exported convergence history if available."]
    with io.open(os.path.join(directory,"pad_port_summary.txt"),"w",encoding="utf-8") as out:
        out.write(u"\n".join(lines) + u"\n")


def padport_write_comparison(directory, names, frequency_hz, primary, secondary, analyze_design, short_peak_A=1.):
    """Run fields in independent A-Phi designs. Only PCB copper may dissipate ohmic power."""
    def read_case(label, drives):
        design, solution, actual_ports = analyze_design(label, drives)
        notes = ["Design: %s" % design.GetName(), "Solution: %s" % solution]
        try:
            # Terminal and volume observables are independent. Either can be
            # unavailable on a particular release; keep the extraction usable.
            try:
                ports = _pp_terminals(design, solution, actual_ports, frequency_hz, notes)
            except ValueError:
                raise
            except Exception as error:
                ports = {}
                notes.append("Terminal catalog unavailable: %s" % error)
            terminal_w = _pp_terminal_power(drives, ports)
            try:
                loss = _pp_integral(design, solution, frequency_hz, False)
                if loss <= 0:
                    raise ValueError("The all-object integral contains no driven copper loss.")
                source = "OhmicLoss in AllObjects"
            except Exception as error:
                if terminal_w is None or terminal_w <= 0:
                    raise ValueError("No positive PCB loss integral or independently observable input power: %s" % error)
                # The generated model contains no dielectric, core, lead or external-circuit loss.
                loss = terminal_w
                source = "terminal input power, copper is the only dissipative material"
                notes.append("Field integral unavailable: %s. Using terminal input power." % error)
            try:
                energy = _pp_integral(design, solution, frequency_hz, True)
                if energy <= 0:
                    raise ValueError("No positive magnetic energy in the energized solve.")
            except Exception as error:
                energy = None
                notes.append("Magnetic energy unavailable: %s" % error)
            for name in actual_ports:
                for key in ("I","V"):
                    if key not in ports.get(name, {}):
                        notes.append("No unambiguous %s phasor pair for %s." % (key, name))
            if source == "OhmicLoss in AllObjects" and terminal_w is not None:
                notes.append("Field copper %.12g W; terminal input %.12g W; relative difference %.5g%%."
                             % (loss, terminal_w, 100*(terminal_w-loss)/loss))
            return {"copper_W": loss, "copper_source": source, "terminal_power_W": terminal_w,
                    "magnetic_J": energy, "ports": ports}
        finally:
            with io.open(os.path.join(directory, label+"_report_notes.txt"),"w",encoding="utf-8") as out:
                out.write(u"\n".join(notes)+u"\n")
    return _pp_collect_results(directory,names,frequency_hz,primary,secondary,read_case,short_peak_A)
