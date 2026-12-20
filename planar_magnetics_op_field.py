"""Optional numerical worker for Operating point. No GUI objects are used here."""
from planar_magnetics_frequency import MODELS, number
from planar_magnetics_harmonics import harmonic_loss
import planar_magnetics_toolkit as pm


PREVIEW = "1D preview"
RAMP_FIELD = "2D open, 100 Hz"


def solve_operating_point(study, V_on, t_on_s, f_sw_hz, I_rms, *,
                          temp_C=100., model="2D field", mesh="standard", harmonics=9,
                          field_ramp=False, stopped=None, progress=None, **options):
    """Use FrequencyStudy's per-window matrix cache on the exact Operating point drive.

    Keep flux, current checks and the selected core-loss method from operating_point.
    Only the 1D preview applies a user AC multiplier or estimates loss beyond the
    cutoff. The field path returns the DC network plus retained harmonic heat, with
    a per-port RMS residual and no extrapolation. Return None on cancellation.
    """
    def cancelled():
        return stopped is not None and stopped.is_set()

    if cancelled():
        return None
    if model != PREVIEW:
        if model not in study.models or MODELS[model] == "layers":
            raise ValueError("Choose a supported field solver for this design.")
        if mesh not in ("standard", "fine"):
            raise ValueError("Choose a Standard or Fine field mesh.")
        if options.get("acr_3d_factor", 1.) != 1.:
            raise ValueError("The 3D AC factor applies only to the 1D preview.")
        harmonics = 1 if options.get("waveform") == "sine" else number(
            harmonics, "Highest harmonic", positive=True, integer=True)
        if harmonics > 500:
            raise ValueError("Choose a highest harmonic of 500 or less.")
    if options.get("ramp_inductance_H") is not None:
        raise ValueError("Use field_ramp for the open-self estimate or supply a custom ramp to operating_point.")
    if field_ramp:
        from planar_magnetics_fringe import low_frequency_inductance
        ramp = low_frequency_inductance(study.d, study.plan, study.stack, study.core,
                                       study.mat, temp_C=temp_C, mesh=mesh, **study.geometry)
        if cancelled():
            return None
        options["ramp_inductance_H"] = ramp.self_H[study.primary]

    result = pm.operating_point(study.d, study.plan, study.stack, study.core, study.mat,
                                V_on, t_on_s, f_sw_hz, I_rms, temp_C=temp_C,
                                **study.geometry, **options)
    if cancelled():
        return None
    if model != PREVIEW:
        wave = result["waveform"]
        phasors = None
        if wave["shape"] == "sine":
            phasors = {1: {w.name: I_rms.get(w.name, 0.) * (1 if w.role == "primary" else -1)
                           for w in study.plan.windings}}
        warnings = []
        def matrix_at(freq):
            matrix = study.matrix(freq, temp_C, MODELS[model], mesh)
            warning = matrix.get("model_warning")
            if warning and warning not in warnings:
                warnings.append(warning)
            return matrix

        loss = harmonic_loss(study.d, study.plan, study.stack, f_sw_hz, wave["segments"],
                             temp_C, phasors=phasors, harmonics=harmonics, matrix_at=matrix_at,
                             stopped=stopped, progress=progress)
        if loss is None or cancelled():
            return None
        _use_field_loss(result, loss, model, mesh, warnings)
    if field_ramp:
        result["ramp_mesh"] = mesh
    result["operating_notes"] = _notes(result)
    return result


def _use_field_loss(result, loss, model, mesh, warnings):
    wave = result["waveform"]
    result["field_copper"] = dict(model=model, mesh=mesh, warnings=warnings, loss=loss)
    for name, winding in result["windings"].items():
        solved = loss["windings"][name]
        for key in ("R_dc_ohm", "P_dc_W", "P_ac_W", "P_cu_W", "I_ac_solved_rms",
                    "I_tail_rms", "ac_resolved"):
            winding[key] = solved[key]
        winding.update(R_ac_ohm=solved["R_ac_eff_ohm"], P_ac_rest_W=None, circulating_risk=None)
    core = result["core_loss"]["P_W"]
    result.update(P_cu_W=loss["P_W"], P_cu_dc_W=loss["P_dc_W"], P_cu_ac_W=loss["P_ac_W"],
                  P_total_W=None if core is None else core + loss["P_W"],
                  net_ac_rms_At=loss["net_ac_rms_At"], net_dc_At=loss["net_dc_At"],
                  gap_fringe_excluded=False, gap_fringe_in_factor=False,
                  copper_lower_estimate=loss["ac_resolved"] < 1.)
    wave.update(harmonics=loss["harmonics"], f_top_hz=loss["f_top_hz"],
                ac_resolved=loss["ac_resolved"], P_rest_W=None)
    # The preview may contain its own cutoff warning. Keep only drive notes.
    wave["notes"] = [n for n in wave["notes"] if not n.startswith("The harmonics up to ")]


def _notes(r):
    wave, core = r["waveform"], r["core_loss"]
    field = r.get("field_copper")
    notes = [*wave["mismatch"], *wave["notes"], r["flux_note"], core.get("method_note", "")]
    fit = core.get("fit") or {}
    if fit.get("source"):
        notes.append(fit["source"])
    beyond = [label for key, label in (("out_of_range", "frequency"), ("B_out_of_range", "flux"),
                                       ("T_out_of_range", "temperature")) if core.get(key)]
    if beyond:
        notes.append("Core-loss data are extrapolated in " + " and ".join(beyond) + ".")
    if core.get("near_join"):
        notes.append("Near a core-loss band boundary. Check the alternative estimate in Results.")
    if r.get("ramp_inductance_H"):
        notes.append("The voltage ramp uses the primary open-circuit self-inductance at 100 Hz "
                     f"including leakage. The 2D model uses nominal core geometry on the {r['ramp_mesh']} mesh. "
                     "The separate magnetizing estimate still uses the static inductance factor.")
    if field:
        notes += [*field["warnings"], wave["text"],
                  f"{field['model']} · {field['mesh']} mesh · device terminals · "
                  f"{r['temp_C']:g} °C. Nominal core geometry. No external leads or capacitance.",
                  "DC heat uses the chosen model's DC network. AC heat uses simultaneous RMS "
                  "phasors at each harmonic. No 3D AC multiplier applies.",
                  "The retained AC current fraction uses mean square, separately per winding. "
                  "It does not measure the fraction of heat captured. The effective resistance "
                  "divides regional AC heat by retained AC mean square and is undefined at zero "
                  "AC current. Other windings can still induce heat in an open winding.",
                  "Increase the highest harmonic and check each winding for convergence. "
                  "Loss above the cutoff is excluded. Check that the retained frequencies stay "
                  "within the model's useful range below winding resonance.",
                  "Foil current density and via limits still use RMS currents with equal sharing. "
                  "These checks do not resolve local AC peaks."]
    else:
        notes.append("1D preview with equal sharing. The AC multiplier applies only to AC heat. "
                     "Loss above the cutoff is estimated from the highest harmonics.")
        if r["gap_fringe_excluded"] or r["gap_fringe_in_factor"]:
            notes.append("The 1D model omits gap-fringe loss even when the ramp uses the 2D estimate.")
    return "\n\n".join(filter(None, notes))
