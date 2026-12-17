"""Validate a saved foil-circuit measurement against its frozen Studio solution."""
import cmath
import csv
import hashlib
import io
import json
import math
from pathlib import Path


SCHEMA = "studio-foil-circuit/1"
COLUMNS = ("case_id", "frequency_hz", "layer", "real_A_peak", "imag_A_peak",
           "loss_mW", "solid_loss_mW")
# Integration consistency gates, independent of the model agreement target.
CLOSURE = .02


def case_id(payload):
    """Bind readback to the geometry, connections, drive and frozen reference."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()[:20]


def _case(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("Expected a Studio foil circuit case.json.")
    identifier = data.pop("case_id", None)
    if case_id(data) != identifier:
        raise ValueError("Modified or incomplete case.json. Use the original exported kit.")
    data["case_id"] = identifier
    return data


def _measure(path, case):
    by_layer = {}
    total = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, ())) != COLUMNS:
            raise ValueError("Select foil_measurements.csv from the AEDT readback script.")
        for n, row in enumerate(rows, 2):
            if len(row) != len(COLUMNS) or row[0] != case["case_id"]:
                raise ValueError("Row %d is incomplete or belongs to a different case." % n)
            try:
                layer = int(row[2])
                hz, re, im, heat, solid_mw = map(float, (row[1], *row[3:]))
            except (ValueError, OverflowError) as exc:
                raise ValueError("Invalid numerical data at row %d." % n) from exc
            if (not all(map(math.isfinite, (hz, re, im, heat, solid_mw, math.hypot(re, im))))
                    or heat < 0 or solid_mw <= 0):
                raise ValueError("Nonfinite values or invalid copper loss at row %d." % n)
            if not math.isclose(hz, case["frequency_hz"], rel_tol=1e-8):
                raise ValueError("Wrong frequency at row %d." % n)
            if layer in by_layer:
                raise ValueError("Duplicate layer L%02d." % layer)
            if total is not None and total != solid_mw:
                raise ValueError("Inconsistent SolidLoss totals.")
            total = solid_mw
            by_layer[layer] = (complex(re, im), heat)
    if not by_layer or set(by_layer) != {f["layer"] for f in case["foils"]}:
        raise ValueError("The measured layer set must match every occupied foil exactly once.")
    heat_sum = math.fsum(loss for _, loss in by_layer.values())
    if abs(heat_sum - total) > CLOSURE * total:
        raise ValueError("Sum of foil heat differs from Maxwell SolidLoss by over 2%.")
    return by_layer, heat_sum, total


def turn_checks(case, currents, tolerance):
    """Every series turn must carry the drive, or zero net A on a passive side."""
    groups = {}
    for f in case["foils"]:
        groups.setdefault((f["winding"], f["turn"]), []).append(currents[f["layer"]])
    checks = {}
    for (name, turn), group in groups.items():
        target = case["peak_A"] if name == case["drive"] else 0.
        residual = abs(sum(group) - target)
        if not math.isfinite(residual) or residual > tolerance * case["peak_A"]:
            raise ValueError("%s turn %d fails current balance by %.6g A peak. "
                             "Check drive, polarity, circuit connections and mesh." %
                             (name, turn, residual))
        checks[name, turn] = dict(residual_A=residual, count=len(group))
    return checks


def _error(predicted, measured):
    return 100. * ((predicted - measured) / measured) if measured > 0 else None


def _phase(z, floor):
    return math.degrees(cmath.phase(z)) if abs(z) > floor else None


def safe_name(name):
    """Keep a custom winding label from becoming a spreadsheet formula."""
    return "'"+name if name.lstrip().startswith(("=", "-", "+", "@")) else name


def _write_report(folder, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(dict(row, winding=safe_name(row["winding"])))
    data = buf.getvalue().encode("utf-8-sig")
    path = folder / "foil_comparison.csv"
    i = 1
    while True:
        try:
            with path.open("xb") as fh:
                fh.write(data)
            return str(path)
        except FileExistsError:
            if not path.is_symlink() and path.is_file() and path.read_bytes() == data:
                return str(path)
            i += 1
            path = folder / ("foil_comparison_%d.csv" % i)


def compare_measurements(csv_path):
    """Read a matched kit and write a per-foil report only after all checks pass."""
    path = Path(csv_path).resolve()
    try:
        case = _case(path.with_name("case.json"))
        measured, measured_sum, solid_loss = _measure(path, case)
        checks = turn_checks(case, {k: v[0] for k, v in measured.items()}, CLOSURE)
    except FileNotFoundError as exc:
        raise ValueError("Keep foil_measurements.csv and the matching case.json together.") from exc
    except (KeyError, TypeError, OverflowError, csv.Error) as exc:
        raise ValueError("Invalid foil validation files. Use the exported files unchanged.") from exc

    peak = case["peak_A"]
    current_floor = 1e-3 * peak
    meta = {k: case[k] for k in ("case_id", "drive", "peak_A", "frequency_hz", "temp_C")}
    rows = []
    for f in case["foils"]:
        layer, name, turn = f["layer"], f["winding"], f["turn"]
        check = checks[name, turn]
        calc = complex(f["real_A_peak"], f["imag_A_peak"])
        obs, heat = measured[layer]
        # A single open foil has exactly zero prescribed net current, even
        # if the numerical integral leaves a small residual. Its heat matters.
        open_foil = name != case["drive"] and check["count"] == 1
        cp = None if open_foil else _phase(calc, current_floor)
        op = None if open_foil else _phase(obs, current_floor)
        dp = None if cp is None or op is None else (cp - op + 180.) % 360. - 180.
        diff = abs(calc - obs)
        rows.append(dict(layer=layer, winding=name, turn=turn,
                         predicted_A=abs(calc), measured_A=abs(obs),
                         predicted_deg=cp, measured_deg=op, phase_error_deg=dp,
                         current_error_A=diff,
                         current_error_pct=None if op is None else 100. * (diff / abs(obs)),
                         predicted_mW=f["loss_mW"], measured_mW=heat,
                         loss_error_pct=_error(f["loss_mW"], heat) if heat > 1.e-6*measured_sum else None,
                         predicted_real_A_peak=calc.real, predicted_imag_A_peak=calc.imag,
                         measured_real_A_peak=obs.real, measured_imag_A_peak=obs.imag,
                         turn_residual_A=check["residual_A"], **meta))
    predicted_sum = math.fsum(row["predicted_mW"] for row in rows)
    windings = []
    for name in sorted({r["winding"] for r in rows}):
        group = [r for r in rows if r["winding"] == name]
        calc = math.fsum(r["predicted_mW"] for r in group)
        actual = math.fsum(r["measured_mW"] for r in group)
        windings.append(dict(winding=name, count=len(group), predicted_mW=calc,
                             measured_mW=actual, loss_error_pct=_error(calc, actual)
                             if actual > 1.e-6*measured_sum else None))
    return dict(rows=rows, windings=windings, report_path=_write_report(path.parent, rows),
                predicted_total_mW=predicted_sum, measured_total_mW=measured_sum,
                solid_loss_mW=solid_loss, total_error_pct=_error(predicted_sum, measured_sum),
                max_kcl_A=max(c["residual_A"] for c in checks.values()), **meta)
