"""Core loss for one linear flux rise, one linear reset and optional dwell.

Venkatachalam et al., "Accurate prediction of ferrite core loss with
nonsinusoidal waveforms using only Steinmetz parameters", COMPEL 2002.
The operating point describes one excursion. This calculation does not
model minor loops, relaxation during dwell or a DC-bias correction.
"""
import math


def igse_ratio(alpha, rise, reset):
    """iGSE / sine loss at equal peak-to-peak flux swing and frequency.

    Times are fractions of the period. With normalized flux swing 1, a
    linear ramp of duration d contributes d**(1-alpha) to the integral
    of |dB/dt|**alpha. For a sine with that swing the integral is
    pi**alpha * mean(|cos|**alpha). All k, f and delta-B factors cancel.
    """
    if not math.isfinite(alpha) or alpha <= 0:
        raise ValueError("A positive finite frequency exponent is required for iGSE.")
    if not (0 < rise < 1 and 0 < reset < 1 and rise + reset <= 1 + 1e-14):
        raise ValueError("Reset duty must be positive and fit in the off-time.")
    try:
        sine = (math.pi ** (alpha - 0.5) * math.gamma((alpha + 1) / 2)
                / math.gamma(1 + alpha / 2))
        ratio = (rise ** (1 - alpha) + reset ** (1 - alpha)) / sine
    except OverflowError as exc:
        raise ValueError("Core loss is out of range. Check reset time and material.") from exc
    if not math.isfinite(ratio) or ratio <= 0:
        raise ValueError("Core loss is out of range. Check reset time and material.")
    return ratio


def matched_reset_fits(duty):
    """Allow roundoff in the conversion from a half-cycle time to duty."""
    return 2 * duty <= 1 + 1e-14


def _auto_reset(wave, duty):
    """Infer the duration, never the amplitude, from the ideal timing model."""
    if wave["shape"] == "sine":
        return None, "Sine reference at ΔB/2."
    if wave["shape"] == "pulse":
        if not matched_reset_fits(duty):
            return None, "Equal-voltage reset will not fit. Enter reset duty. Sine reference only."
        return min(duty, 1 - duty), "Assumes equal on and reverse voltages."
    if wave["mismatch"] or (wave["shape"] == "flyback" and wave["notes"]):
        return None, "Currents do not establish reset timing. Sine reference only."
    # A valid flyback has secondary conduction during reset. Ripple has
    # its own down-ramp. A vanishing time does not specify a usable slope.
    for segments in wave["segments"].values():
        for start, end, top, bottom in segments:
            # At the exact minimum RMS, rounding in the span ~ RMS²
            # can leave a few ulps of apparent reset time.
            if start == duty and top > bottom and end - start > 1e-14:
                return end - start, "Reset inferred from the ideal %s ramp." % wave["shape"]
    return None, "No finite return ramp. Sine reference only."


def operating_core_loss(sine, wave, duty, V_on, reset_duty=None):
    """Apply the voltage cycle and append conflicting timing to wave's checks."""
    duty = float(duty)
    if reset_duty is not None:
        reset = float(reset_duty)
        if not (0 < reset < 1 and duty + reset <= 1 + 1e-14):
            raise ValueError("Reset duty must be positive and fit in the off-time.")
        reset = min(reset, 1 - duty)
        note = "Entered reset sets core voltage only. Copper timing is unchanged."
        expected, _ = _auto_reset(wave, duty)
        if (wave["shape"] in ("flyback", "ripple") and expected is not None
                and not math.isclose(expected, reset, abs_tol=0.00005)):
            # Allow rounding of a percentage to two decimal places.
            wave["mismatch"].append(
                "Entered reset lasts %.4g %% of the cycle. The ideal %s current falls over %.4g %%."
                % (100 * reset, wave["shape"], 100 * expected))
            wave["mismatch_short"].append("reset duty and ideal current timing disagree")
    else:
        reset, note = _auto_reset(wave, duty)
    result = dict(sine, sine_P_W=sine["P_W"], igse_factor=None, reset_duty=None,
                  dwell_duty=None, reset_V=None, method="Steinmetz", method_note=note)
    if sine["P_W"] is None:
        result.update(method="Unavailable", method_note=sine["note"])
        return result
    if reset is None:
        return result

    fit = sine["fit"]
    alpha = fit.get("alpha", fit.get("x"))  # legacy ACT models use x and y
    factor = igse_ratio(float(alpha), duty, reset)
    reset_V = -float(V_on) * duty / reset
    if fit.get("alpha_assumed"):
        note += " Frequency exponent assumed."
    result.update(method="iGSE", method_note=note + " No DC-bias or minor-loop correction.",
                  P_W=sine["P_W"] * factor, Pv_kW_m3=sine["Pv_kW_m3"] * factor,
                  igse_factor=factor, alpha_assumed=bool(fit.get("alpha_assumed")),
                  reset_duty=reset, dwell_duty=max(0.0, 1 - duty - reset), reset_V=reset_V)
    if not all(math.isfinite(x) for x in (reset_V, result["P_W"], result["Pv_kW_m3"])):
        raise ValueError("Core loss is out of range. Check reset time and material.")

    # The neighboring band has its own frequency exponent. Compare like
    # waveforms on both sides of the join, including the step right at it.
    near = sine.get("near_join")
    if near:
        other = igse_ratio(near["other_alpha"], duty, reset)
        scale = other / factor
        join = dict(near, Pv_other_kW_m3=near["Pv_other_kW_m3"] * other)
        if near["ratio"] is not None:
            join["ratio"] *= scale
        if near["step_at_join"] is not None:
            join["step_at_join"] *= scale if near["side"] == "below" else 1 / scale
        result["near_join"] = join
    return result
