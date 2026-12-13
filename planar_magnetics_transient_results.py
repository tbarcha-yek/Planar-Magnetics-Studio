# -*- coding: utf-8 -*-
"""Periodic copper heat and terminal impedance from Maxwell Transient A-Phi.

This file is embedded in the self-contained IronPython script. Each value is
sampled in SI. The imposed waveform is A*sin(omega*t). Peak phasors use that
sine as their real axis, so an inductive drop has positive imaginary part.
"""
import io
import math
import os


def _td_finite(x):
    return not (math.isnan(x) or math.isinf(x))


def _td_csv(path, header, rows):
    def cell(x):
        if x is None:
            return u""
        if isinstance(x, float):
            return u"%.12g" % x
        return u'"%s"' % (u"%s" % x).replace('"', '""')
    with io.open(path, "w", encoding="utf-8") as out:
        for row in [header] + list(rows):
            out.write(u",".join(cell(x) for x in row) + u"\n")


def _td_delta(a, b, floor):
    return abs(a-b) / max(abs(a), abs(b), floor)


def _td_cycle_metrics(traces, drives, frequency, steps, cycles, tolerance):
    """Check three complete periods, including their endpoints, on the specified grid."""
    t = traces["time_s"]
    n = 3*steps + 1
    if len(t) < n:
        raise ValueError("Need all steps in three complete saved periods, including both endpoints.")
    start = len(t)-n
    times = t[start:]
    dt = 1. / (frequency*steps)
    for k, value in enumerate(times):
        expected = (cycles*steps - 3*steps + k)*dt
        if not _td_finite(value) or abs(value-expected) > 1.e-4*dt:
            raise ValueError("Transient grid does not cover the requested final three periods at the specified step.")

    channels = {}
    for tag in ("copper_W", "magnetic_J"):
        if traces.get(tag) is not None:
            channels[tag] = traces[tag]
    for name in drives:
        for q, y in traces["ports"].get(name, {}).items():
            if q in ("V", "I") and y is not None:
                channels[(name,q)] = y
    for key, y in list(channels.items()):
        if len(y) != len(t) or not all(_td_finite(x) for x in y[start:]):
            raise ValueError("Nonfinite or incomplete transient trace for %s" % (key,))
        channels[key] = y[start:]
    sin = [math.sin(2.*math.pi*frequency*x) for x in times]
    cos = [math.cos(2.*math.pi*frequency*x) for x in times]

    # A 0-V port and a 0-A port do no terminal work. For an imposed sinusoidal
    # current we can use the specified current if the reporter omits measured I.
    port_power = [0.]*n
    for name, (mode, peak) in drives.items():
        if not peak:
            continue
        v = channels.get((name, "V"))
        i = channels.get((name, "I"))
        if mode == "Current" and i is None:
            i = [peak*s for s in sin]
        if v is None or i is None:
            port_power = None
            break
        port_power = [p + a*b for p, a, b in zip(port_power, v, i)]
    if port_power is not None:
        channels["terminal_input_W"] = port_power
    if "copper_W" not in channels and port_power is None:
        raise ValueError("No PCB loss trace or differential voltage on all driven current ports.")

    periods = []
    for period in range(3):
        metrics = {}
        k = period*steps
        # Composite trapezoid on an integer period is exact for periodic,
        # uniformly sampled sinusoids below Nyquist (including their square).
        def avg(y):
            return (.5*(y[0] + y[-1]) + math.fsum(y[1:-1]))/steps
        for key, y in channels.items():
            block = y[k:k+steps+1]
            mean = avg(block)
            if isinstance(key,tuple):
                re_part = 2.*avg([x*sin[k+j] for j,x in enumerate(block)])
                im_part = 2.*avg([x*cos[k+j] for j,x in enumerate(block)])
                metrics[key] = complex(re_part, im_part)
                metrics[(key[0],key[1]+"dc")] = mean
            else:
                metrics[key] = mean
        periods.append(metrics)

    p = periods[-1]
    observed_ports = dict((name, dict((q,p[(name,q)]) for q in ("V","I") if (name,q) in p))
                          for name in drives)
    field = p.get("copper_W")
    if field is not None and field <= 0:
        field = None
    watts = p.get("terminal_input_W")
    if field is None and watts is None:
        raise ValueError("No positive copper loss or observable total input power.")
    source = (traces.get("copper_source") or "PCB copper heat") if field is not None else "period-average terminal input"
    issues = []
    worst = (0., "none")
    for key, value in p.items():
        # The terminal estimator is ill-conditioned in an inductive open
        # run. When a copper trace exists evaluate its disagreement separately.
        if key == "terminal_input_W" and field is not None:
            continue
        floor = 1.e-12
        if isinstance(key,tuple):
            name, q = key
            is_dc = q.endswith("dc")
            axis = q[0]
            # Bound drift of zero/open channels with a small absolute tolerance.
            floor = 1.e-7 if axis=="I" else 1.e-8
            fundamental = abs(p[(name,axis)])
            if is_dc:
                ratio = abs(value) / max(fundamental, floor/tolerance)
                worst = max(worst, (ratio, name+" "+q+" residual"))
                # DC should vanish in this linear zero-mean model, even when
                # a long decay changes negligibly from one period to the next.
                for a,b in zip(periods[:-1], periods[1:]):
                    change = abs(b[key]-a[key])/max(fundamental, floor/tolerance)
                    worst = max(worst, (change, name+" "+q+" drift"))
                continue
            floor /= tolerance
        for a, b in zip(periods[:-1], periods[1:]):
            change = _td_delta(a[key],b[key],floor)
            worst = max(worst, (change, str(key)))
    # A drifting magnetic-energy reservoir can supply mean terminal work.
    # In the fallback guard compare J/s against watts, never against volt-amperes.
    if field is None and "magnetic_J" in channels and watts is not None:
        energy = channels["magnetic_J"]
        for k in (0,steps,2*steps):
            ratio = abs((energy[k+steps]-energy[k])*frequency) / max(abs(watts),1.e-12)
            worst = max(worst, (ratio,"stored-energy drift / terminal power"))
    if worst[0] > tolerance:
        issues.append("cycle/DC residual %.3g%% on %s" % (100.*worst[0], worst[1]))
    for name, (mode, expected) in drives.items():
        quantity = "I" if mode=="Current" else "V"
        measured = observed_ports[name].get(quantity)
        allowed_error = .01*abs(expected) if expected else 1.e-5
        if measured is not None and abs(measured-expected) > allowed_error:
            raise ValueError("%s imposed %s %.8g, observed fundamental %s" % (name, quantity, expected, measured))
    return dict(ports=observed_ports, copper_W=field, terminal_W=watts, source=source,
                energy_J=p.get("magnetic_J"), residual=worst[0], residual_channel=worst[1],
                issues=issues, cycles=cycles, steps=steps)


def _td_case_specs(names, primary, secondary, amplitude):
    cases = []
    for i,a in enumerate(names):
        cases.append(("Open%02d" % (i+1), (a,a),
                      dict((x,("Current",float(x==a))) for x in names)))
    for i,a in enumerate(names):
        for j in range(i+1,len(names)):
            b = names[j]
            cases.append(("Pair%02d_%02d" % (i+1,j+1), (a,b),
                          dict((x,("Current",float(x in (a,b)))) for x in names)))
    if secondary is not None:
        drives = dict((x,("Current",0.)) for x in names)
        drives[primary] = ("Current",amplitude)
        drives[secondary] = ("Voltage",0.)
        cases.append(("DirectShort",None,drives))
    return cases


def _td_extract(names, primary, secondary, amplitude, results, frequency):
    """All other winding currents are constrained to zero in each basis run."""
    omega = 2.*math.pi*frequency
    rac, z = {}, {}
    for i,a in enumerate(names):
        for j,b in enumerate(names):
            single_a, single_b = results[(a,a)], results[(b,b)]
            pa, pb = single_a["accepted_W"], single_b["accepted_W"]
            if a==b:
                rac[a,b] = 2.*pa if pa is not None else None
            else:
                pair = results[(a,b) if i<j else (b,a)]["accepted_W"]
                rac[a,b] = pair-pa-pb if None not in (pair,pa,pb) else None
            v = single_b["ports"][a].get("V")
            i_drive = single_b["ports"][b].get("I",1.+0j)
            if v is not None and not single_b["issues"]:
                z[a,b] = v / i_drive
    short = {}
    if secondary is not None:
        sc = results[None]
        i = sc["ports"][primary].get("I",complex(amplitude))
        v = sc["ports"][primary].get("V") if not sc["issues"] else None
        isec = sc["ports"][secondary].get("I") if not sc["issues"] else None
        short["Ipri_peak_real_A"], short["Ipri_peak_imag_A"] = i.real, i.imag
        if v is not None:
            zin = v/i
            short["Vpri_peak_real_V"], short["Vpri_peak_imag_V"] = v.real,v.imag
            short["Rsc_terminal_mOhm"] = 1.e3*zin.real
            short["Lsc_terminal_nH"] = 1.e9*zin.imag/omega
        if isec is not None:
            short["Isec_peak_real_A"],short["Isec_peak_imag_A"] = isec.real,isec.imag
        if sc["accepted_W"] is not None:
            short["PCB_copper_W"] = sc["accepted_W"]
            short["Rsc_copper_mOhm"] = 2000.*sc["accepted_W"]/(abs(i)**2)
        if not sc["issues"] and sc["energy_J"] is not None and sc["energy_J"]>0:
            short["Wmag_avg_J"] = sc["energy_J"]
            short["Lsc_energy_nH"] = 4.e9*sc["energy_J"]/(abs(i)**2)
        p,s = primary,secondary
        def copper_at_ratio(ratio):
            return 1000.*(rac[p,p] + 2.*rac[p,s]*ratio.real + rac[s,s]*abs(ratio)**2)
        has_copper = all(rac[k] is not None for k in ((p,p),(p,s),(s,s)))
        if isec is not None and has_copper:
            short["Rsc_from_copper_matrix_at_measured_I_mOhm"] = copper_at_ratio(isec/i)
        if (s,p) in z and (s,s) in z and abs(z[s,s])>0 and has_copper:
            # Predict secondary current from independent basis voltages; compute
            # heat from the Rac matrix, immune to cancellation in Re(Zin).
            short["Rsc_from_copper_matrix_mOhm"] = copper_at_ratio(-z[s,p]/z[s,s])
        if all(k in z for k in ((p,p),(p,s),(s,p),(s,s))) and abs(z[s,s])>0:
            ratio = -z[s,p]/z[s,s]
            reduced = z[p,p] + z[p,s]*ratio
            short["Rsc_from_terminal_matrix_mOhm"] = 1.e3*reduced.real
            short["Lsc_from_terminal_matrix_nH"] = 1.e9*reduced.imag/omega
            short["Isec_over_Ipri_from_terminal_matrix_real"] = ratio.real
            short["Isec_over_Ipri_from_terminal_matrix_imag"] = ratio.imag
    return rac, z, short


def td_write_comparison(directory, names, frequency_hz, primary, secondary, analyze_case,
                        short_peak_A=1., steps_per_cycle=64, cycles=8, max_cycles=32,
                        repeat_tolerance=.005, refine=True, precheck_only=False):
    """Compare periodic time-domain drives at one frequency and optionally half the time step."""
    names = list(names)
    if (not names or len(set(names)) != len(names) or primary not in names
            or secondary is not None and (secondary==primary or secondary not in names)):
        raise ValueError("Invalid transient winding selection.")
    if not (_td_finite(frequency_hz) and frequency_hz>0 and _td_finite(short_peak_A) and short_peak_A>0):
        raise ValueError("Transient frequency and peak current must be positive and finite.")
    if (any(int(x)!=x for x in (steps_per_cycle,cycles,max_cycles)) or steps_per_cycle<16 or cycles<3
            or max_cycles<cycles or not 0<repeat_tolerance<1):
        raise ValueError("Use at least 16 steps/cycle, three periods, and a valid maximum duration and tolerance.")
    steps_per_cycle,cycles,max_cycles = int(steps_per_cycle),int(cycles),int(max_cycles)
    step_limit = .05
    cases = _td_case_specs(names,primary,secondary,short_peak_A)
    levels, convergence, run_rows, warnings = [], [], [], []
    conv_columns = ("case","steps_per_cycle","cycles","periodic","worst_cycle_error_pct","test",
                    "mean_PCB_Joule_W","mean_terminal_input_W","power_source")
    for steps in ([steps_per_cycle,2*steps_per_cycle] if refine else [steps_per_cycle]):
        results = {}
        for label,key,drives in cases:
            duration = cycles
            while True:
                run = "%s_s%d_c%d" % (label,steps,duration)
                traces = analyze_case(run,drives,steps,duration)
                if precheck_only:
                    return traces  # The case callback saved the validated, unsolved project.
                record = _td_cycle_metrics(traces,drives,frequency_hz,steps,duration,repeat_tolerance)
                convergence.append((run,steps,duration,"settled" if not record["issues"] else "unsettled",
                                    100.*record["residual"],record["residual_channel"],record["copper_W"],
                                    record["terminal_W"],record["source"]))
                _td_csv(os.path.join(directory,"transient_convergence.csv"),conv_columns,convergence)
                if not record["issues"] or duration==max_cycles:
                    break
                duration = min(2*duration,max_cycles)
            results[key] = record
            power = record["copper_W"]
            if record["issues"]:
                warnings.append("%s: %s. Increase TRANSIENT_SETTINGS['max_cycles']." % (run,", ".join(record["issues"])))
                power = None
            elif power is None:
                power = record["terminal_W"]
                if power is None or power <= 0:
                    warnings.append("%s: no positive copper heat or positive mean input power." % run)
                    power = None
            record["accepted_W"] = power
            for name in names:
                v,i = record["ports"][name].get("V"), record["ports"][name].get("I")
                run_rows.append((run,name,drives[name][0],drives[name][1],None if v is None else v.real,
                                 None if v is None else v.imag,None if i is None else i.real,
                                 None if i is None else i.imag,record["copper_W"],record["terminal_W"],
                                 record["energy_J"],record["source"]))
            _td_csv(os.path.join(directory,"pad_port_runs.csv"),
                    ("case","port","source","source_value_peak_SI","V_real_V","V_imag_V","I_real_A","I_imag_A",
                     "average_PCB_Joule_W","average_terminal_input_W","average_magnetic_J","power_source"),run_rows)
        levels.append(results)

    final = levels[-1]
    coarse = levels[0] if refine else None
    for label,key,drives in cases:
        record = final[key]
        if record["copper_W"] is None:
            # Mean terminal work is a copper estimator only in a periodic lossless-core/dielectric
            # model. Check this small real number, distinct from its much larger reactive component.
            previous = coarse[key]["accepted_W"] if coarse is not None else None
            power = record["accepted_W"]
            if (power is None or previous is None or _td_delta(power,previous,1.e-12)>step_limit):
                record["accepted_W"] = None
                warnings.append("%s: terminal-only copper estimate unavailable without settled, "
                                "time-step-consistent positive input power." % label)
    rac,z,short = _td_extract(names,primary,secondary,short_peak_A,final,frequency_hz)
    old_r,old_z,old_short = _td_extract(names,primary,secondary,short_peak_A,coarse,frequency_hz) if refine else ({},{},{})
    header = ["Transient pad ports | %.6g kHz" % (frequency_hz/1000.),
              "Peak sine reference, positive current into IN. Copper resistance matrix (mOhm).",
              "Rows and columns: " + ", ".join(names)]
    matrix_rows = []
    omega = 2.*math.pi*frequency_hz
    for i,a in enumerate(names):
        display = []
        for j,b in enumerate(names):
            r = rac[a,b]
            old = old_r.get((a,b))
            err = 100.*_td_delta(r,old,1.e-6) if old is not None and r is not None else None
            if i<=j and refine and err is None:
                warnings.append("R(%s,%s): two accepted step sizes are unavailable." % (a,b))
            if i<=j and err is not None and err>100.*step_limit:
                warnings.append("R(%s,%s): time-step change %.4g%%. Increase TRANSIENT_SETTINGS['steps_per_cycle']." % (a,b,err))
            terminal = z.get((a,b))
            display.append("unavailable" if r is None else "%.5f" % (1.e3*r))
            matrix_rows.append((a,b,frequency_hz,None if r is None else 1.e3*r,
                                None if terminal is None else 1.e3*terminal.real,
                                None if terminal is None else 1.e6*terminal.imag/omega,
                                None if old is None else 1.e3*old,err))
        header.append(a+"   "+"   ".join(display))
    _td_csv(os.path.join(directory,"rac_matrix.csv"),
            ("row_port","column_port","frequency_Hz","Rac_mOhm","Rterminal_mOhm",
             "Lterminal_uH","coarse_Rac_mOhm","Rac_timestep_change_pct"),matrix_rows)

    header.extend(["", "Open-circuit self inductance (uH), with all other terminal currents set to zero."])
    for name in names:
        basis = (name, name)
        terminal = z.get(basis)
        if terminal is None:
            header.append("Lopen(%s) = unavailable" % name)
            warnings.append("Lopen(%s): missing differential voltage or unsettled open-circuit case." % name)
            continue
        header.append("Lopen(%s) = %.8g uH" % (name, 1.e6*terminal.imag/omega))
        if refine:
            previous = old_z.get(basis)
            if previous is None:
                warnings.append("Lopen(%s): no accepted coarse value for time-step comparison." % name)
            else:
                error = _td_delta(terminal.imag, previous.imag, 1.e-12)
                if error > step_limit:
                    warnings.append("Lopen(%s): time-step change %.4g%%." % (name, 100.*error))

    if secondary is not None:
        header.extend(["","Direct short: drive "+primary+", floating 0 V on "+secondary])
        rows = [("frequency_Hz",frequency_hz),("primary_peak_A",short_peak_A)]
        for key in sorted(short):
            value = short[key]
            rows.append((key,value))
            if key.startswith(("Lsc","Rsc")) or key.startswith("Isec_peak"):
                header.append("%s = %.8g" % (key,value))
            if refine and key.startswith(("Lsc","Rsc")) and key not in old_short:
                warnings.append("%s: no accepted coarse value for time-step comparison." % key)
            if key.startswith(("Lsc","Rsc")) and key in old_short:
                error = _td_delta(value,old_short[key],.001)
                rows.append((key+"_timestep_change_pct",100.*error))
                if error>step_limit:
                    warnings.append("%s: time-step change %.4g%%." % (key,100.*error))
        if "Lsc_terminal_nH" not in short:
            warnings.append("Independent terminal Lsc unavailable: missing primary voltage or unsettled direct short.")
        if "Lsc_from_terminal_matrix_nH" not in short:
            warnings.append("Matrix-reduced short unavailable: an open-port transfer voltage is missing.")
        if "Rsc_from_copper_matrix_mOhm" not in short:
            warnings.append("Copper-matrix short prediction unavailable: need accepted Rac and secondary basis voltages.")
        _td_csv(os.path.join(directory,"direct_short.csv"),("quantity","value"),rows)

    source_text = ["%s: %s" % (label,final[key]["source"]) for label,key,drives in cases]
    header += ["", "Copper power source per drive: " + " | ".join(source_text)]
    checks = [(abs(s["terminal_W"]-s["copper_W"])/s["copper_W"],label) for label,k,d in cases
              for s in [final[k]] if s["terminal_W"] is not None and s["copper_W"] is not None]
    if checks:
        difference,label = max(checks)
        if difference > step_limit:
            warnings.append("Terminal power differs from PCB field heat by %.4g%% in %s. "
                            "Review terminal real impedances and prefer converged copper heat." % (100.*difference,label))
        header.append("Largest PCB field heat vs mean terminal input difference: %.4g%% (%s)." % (100.*difference,label))
    if not refine:
        warnings.append("Single time step only. Enable TRANSIENT_SETTINGS['refine'] to check discretization.")
    header += ["", "Convergence: " + ("review diagnostics" if warnings else "passed periodic and time-step checks")]
    header.extend(warnings)
    header.extend(["", "Cycle checks use three complete periods including DC offset. "
                   "Step comparison target is 5% on extracted quantities.",
                   "Terminal R is Re(V1/I1); large reactive voltages can obscure milliohm losses. "
                   "Independent direct short and matrix reduction are reported separately.",
                   "See transient_convergence.csv for all attempts and pad_port_runs.csv for heat and peak phasors."])
    with io.open(os.path.join(directory,"pad_port_summary.txt"),"w",encoding="utf-8") as out:
        out.write(u"\n".join(header)+u"\n")
