# -*- coding: utf-8 -*-
"""Read physical, instantaneous waveforms from an AEDT transient A-Phi solution.

Embedded in the standalone IronPython script. Only board copper dissipates
power in the exported model. Time and all dependent variables are read in SI.
"""
import math


def _td_value_is_finite(x):
    return not (math.isnan(x) or math.isinf(x))


def _td_read_series(report, kind, solution, context, expr):
    rows = list(report.GetSolutionDataPerVariation(kind, solution, context,
                                                   ["Time:=", ["All"]], [expr]))
    if len(rows) != 1:
        raise ValueError("Expected one solved design variation for " + expr)
    data = rows[0]
    try:
        # Query each quantity separately because saved fields may span only the
        # final cycles, while terminal quantities are recorded from startup.
        times = list(map(float, data.GetSweepValues("Time", True)))
        values = list(map(float, data.GetRealDataValues(expr, True)))
        if len(times) != len(values) and data.IsPerQuantityPrimarySweep():
            times = list(map(float, data.GetPerQuantityPrimarySweepValues(expr, True)))
        if len(times) != len(values) or len(times) < 2:
            raise ValueError("Time and data lengths differ, or too few samples for " + expr)
        if data.IsDataComplex(expr):
            imag = list(map(float, data.GetImagDataValues(expr, True)))
            if len(imag) != len(values) or any(x != 0. for x in imag):
                raise ValueError("Expected a real transient waveform for " + expr)
        if not all(_td_value_is_finite(x) for x in times):
            raise ValueError("Nonfinite time in " + expr)
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("Time is duplicated or out of order for " + expr)
        # Before the first saved-field instant a reporter may return NaN.
        # Accept only a missing prefix; an interior gap can corrupt phase.
        start = 0
        while start < len(values) and not _td_value_is_finite(values[start]):
            start += 1
        if len(values) - start < 2 or not all(_td_value_is_finite(x) for x in values[start:]):
            raise ValueError("Nonfinite or insufficient saved samples in " + expr)
        return times[start:], values[start:]
    finally:
        # Older COM bindings can release the solution-data result only by GC.
        release = getattr(data, "ReleaseData", None)
        if release is not None:
            release()


def _td_report_quantities(report, solution, notes):
    catalog = {}
    for kind in report.GetAvailableReportTypes():
        if str(kind).lower() == "fields":
            continue
        for ctx in (["Domain:=", "Sweep"], []):
            try:
                categories = report.GetAllCategories(kind, "Data Table", solution, ctx)
            except Exception:
                continue
            for category in categories:
                if not any(tag in str(category).lower() for tag in ("loss", "current", "voltage", "terminal")):
                    continue
                try:
                    names = list(report.GetAllQuantities(kind, "Data Table", solution, ctx, category))
                except Exception as error:
                    notes.append("%s/%s: %s" % (kind, category, error))
                    continue
                for name in names:
                    key = str(name).lower().replace(" ", "")
                    entry = (str(kind), ctx, str(name))
                    if entry not in catalog.setdefault(key, []):
                        catalog[key].append(entry)
    notes.append("Reported terminal and loss quantities: " + ", ".join(sorted(catalog)))
    return catalog


def _td_catalog_series(report, solution, entries, notes):
    for kind, ctx, expr in entries:
        try:
            return _td_read_series(report, kind, solution, ctx, expr)
        except Exception as error:
            notes.append("%s/%s: %s" % (kind, expr, error))
    return None


def _td_contact_ids(port, quantity, catalog):
    # Prefer exact identities. Allow a component-qualified alias only when
    # unique; never choose a port from the order of a COM collection.
    info = port if isinstance(port, dict) else {"port": port}
    if info.get("positive") and info.get("negative"):
        return str(info["positive"]).lower(), str(info["negative"]).lower()
    alias = str(info["port"]).lower()
    stem = quantity + "("
    nodes = [key[len(stem):-1] for key in catalog if key.startswith(stem) and key.endswith(")")]
    for node in (alias, alias + "_t1"):
        if node in nodes:
            return node, node + "_ref"
    suffixes = ("_" + alias, "_" + alias + "_t1")
    matches = [node for node in nodes if node.endswith(suffixes)]
    if len(matches) == 1:
        return matches[0], matches[0] + "_ref"
    return None


def _td_common_time(series):
    """Trim initial unsaved fields. Require the same final time and sample nodes.

    All selected quantities come from one design and its fixed solver time step.
    Resampling terminal voltage on a slightly shifted grid would bias real power.
    """
    if not series:
        raise ValueError("AEDT supplied no usable terminal or field time history; see report diagnostics.")
    start = max(t[0] for t, v in series.values())
    canonical = None
    aligned = {}
    for key, (times, values) in series.items():
        tol = max(1e-18, 2e-10 * max(abs(times[-1]), abs(start)))
        i = 0
        while i < len(times) and times[i] < start - tol:
            i += 1
        trimmed = times[i:]
        if not trimmed or abs(trimmed[0] - start) > tol:
            raise ValueError("Saved transient grids have different time nodes at " + str(key))
        if canonical is None:
            canonical = trimmed
        elif len(canonical) != len(trimmed) or any(abs(a-b) > tol for a,b in zip(canonical, trimmed)):
            raise ValueError("Missing, shifted or truncated transient samples for " + str(key))
        aligned[key] = values[i:]
    if not canonical or len(canonical) < 2:
        raise ValueError("No overlapping transient waveforms")
    return canonical, aligned


def _td_field_series(design, report, solution, energy):
    fields = design.GetModule("FieldsReporter")
    fields.CalcStack("clear")
    # This exporter uses a linear core. Instantaneous Wmag = integral B.H/2.
    if energy:
        fields.EnterQty("B")
        fields.EnterQty("H")
        fields.CalcOp("Dot")
        fields.EnterScalar(.5)
        fields.CalcOp("*")
        label = "PM_Transient_Magnetic_J"
    else:
        fields.EnterQty("OhmicLoss")
        label = "PM_Transient_Copper_W"
    fields.EnterVol("AllObjects")
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(label, "Fields")
    return _td_read_series(report, "Fields", solution, [], label)


def _td_positive_series(trace):
    # A returned all-zero trace can mean the geometry selection did not
    # include the layout component (both windings are inside that component).
    return trace is not None and min(trace[1]) >= 0 and max(trace[1]) > 0


def transient_read_traces(design, solution, actual_ports, notes):
    """Return synchronized SI series. The cycle reducer handles periodic power balance."""
    report = design.GetModule("ReportSetup")
    catalog = _td_report_quantities(report, solution, notes)
    traces = {}
    for port, actual in actual_ports.items():
        for code, quantity in (("V", "terminalvoltage"), ("I", "terminalcurrent")):
            ids = _td_contact_ids(actual, quantity, catalog)
            if ids is None:
                notes.append("No unique %s for port %s (%s)." % (quantity, port, actual))
                continue
            pos, neg = [_td_catalog_series(report, solution, catalog.get("%s(%s)" % (quantity, node), []),
                                           notes) for node in ids]
            if pos is None or (code == "V" and neg is None):
                notes.append("Missing measured %s for %s." % (code, port))
                continue
            traces[(port, code)] = pos
            if neg is not None:
                traces[(port, code + "_ref")] = neg

    # Global SolidLoss includes current in every foil, barrel and land. It
    # excludes core loss and is an instantaneous power, unlike TotalLoss.
    heat = _td_catalog_series(report, solution, catalog.get("solidloss", []), notes)
    source = "SolidLoss, all PCB copper"
    if not _td_positive_series(heat):
        try:
            heat = _td_field_series(design, report, solution, False)
            source = "integrated instantaneous OhmicLoss, all PCB copper"
        except Exception as error:
            notes.append("OhmicLoss field integral unavailable: " + str(error))
            heat = None
    if _td_positive_series(heat):
        traces["copper_W"] = heat
    else:
        source = None
        notes.append("No resolved copper heat waveform. Only a periodic mean terminal power can represent heat.")

    # A magnetic energy integral provides a second route to short inductance
    # if voltage is missing, or an energy-balance check for the power fallback.
    need_energy = source is None or any((name, "V") not in traces for name in actual_ports)
    if need_energy:
        try:
            energy = _td_field_series(design, report, solution, True)
            if _td_positive_series(energy):
                traces["magnetic_J"] = energy
        except Exception as error:
            notes.append("Magnetic energy unavailable: " + str(error))

    times, aligned = _td_common_time(traces)
    ports = {}
    for name in actual_ports:
        values = {}
        if (name, "V") in aligned:
            values["V"] = [a-b for a,b in zip(aligned[name,"V"], aligned[name,"V_ref"])]
        if (name, "I") in aligned:
            values["I"] = aligned[name, "I"]
            if (name, "I_ref") in aligned:
                reference = aligned[name, "I_ref"]
                # Use the latter half to avoid startup artifacts reported in
                # the first samples. Both nodes' currents point into the board.
                half = len(times)//2
                peak = max(abs(a) for a in values["I"][half:])
                imbalance = max(abs(a+b) for a,b in zip(values["I"][half:], reference[half:]))
                if imbalance > 1e-6 + .01*peak:
                    raise ValueError("Terminal currents disagree in winding %s (peak residual %.6g A)." %
                                     (name, imbalance))
            else:
                notes.append("No return-current trace for %s; using its identified positive node." % name)
        ports[name] = values
    return {"time_s": times, "ports": ports, "copper_W": aligned.get("copper_W"),
            "copper_source": source, "magnetic_J": aligned.get("magnetic_J")}
