"""Import one switching period of simultaneous winding currents.

Export CSV or TSV with one header row, e.g. "Time (us),P1 (A),I(S1) [A]".
Use UTF-8 or UTF-16 with a byte-order mark. Semicolon delimiters also work.
Include both period boundaries. Columns can be reordered. Each winding must
appear once. Use instantaneous amperes, positive entering Studio's IN terminal.
The importer preserves the signed samples, without a peak/RMS conversion.

Time or t defaults to seconds. Bare winding names and I(name) default to A.
Unit suffixes may use brackets, parentheses, a space, a slash or an underscore.
Use s, ms, us, ns or ps and A, mA, uA or nA. Both micro symbols are accepted.
Use decimal points and optionally scientific notation. Time steps may vary.
Consecutive rows at the same time specify the values before and after a jump.
"""
import csv
import io
import math
from pathlib import Path
import re


_TIME = {"s": 1., "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12}
_CURRENT = {"A": 1., "mA": 1e-3, "uA": 1e-6, "nA": 1e-9}
_SUFFIX = r"(?:\s*\[\s*(\w+)\s*\]|\s*\(\s*(\w+)\s*\)|[ _/]+(\w+))?"


def _column(header, pattern, title, units):
    """Match the whole label so P1 never picks up P10 or an RMS channel."""
    matches = []
    for index, label in enumerate(header):
        match = re.fullmatch(pattern + _SUFFIX, label.strip(), re.IGNORECASE)
        if match:
            unit = next((u for u in match.groups() if u), next(iter(units)))
            unit = unit.replace("µ", "u").replace("μ", "u")
            if unit not in units:
                raise ValueError(f"Unknown unit for {title}. Use {', '.join(units)}.")
            matches.append((index, units[unit]))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {title} column. Check the time and winding names.")
    return matches[0]


def _samples(stream, names):
    first = next((line for line in stream if line.strip() and not line.lstrip().startswith("#")), "")
    delimiter = "\t" if "\t" in first else ";" if ";" in first else ","
    header = next(csv.reader([first], delimiter=delimiter, strict=True))
    time = _column(header, r"(?:time|t)", "time", _TIME)
    channels = []
    for name in names:
        key = re.escape(name)
        channels.append(_column(header, rf"(?:{key}|I\s*\(\s*{key}\s*\))", name, _CURRENT))
    rows = []
    for line, fields in enumerate(csv.reader(stream, delimiter=delimiter, strict=True), 2):
        if not fields or (len(fields) == 1 and not fields[0].strip()):
            continue
        if len(fields) != len(header):
            raise ValueError(f"Waveform row {line} has {len(fields)} cells. Expected {len(header)}.")
        try:
            # Subtract the time origin before changing the time unit. This
            # preserves resolution when a short trace starts late in a run.
            t = float(fields[time[0]])
            amps = [float(fields[col].replace("−", "-")) * scale for col, scale in channels]
        except ValueError:
            raise ValueError(f"Expected numeric time and winding currents in row {line}.") from None
        if not math.isfinite(t) or not all(map(math.isfinite, amps)):
            raise ValueError(f"Time and winding currents must be finite in row {line}.")
        if rows and t < rows[-1][0]:
            raise ValueError(f"Time decreases in row {line}. Export one period in time order.")
        rows.append((t, amps))
    return rows, time[1], len(header) - len(channels) - 1


def read_waveforms(path, names, f_hz=None):
    """Return normalized segments for waveform_spectrum and the fundamental Hz.

    If supplied, f_hz must match the captured period within 0.1% to allow
    rounded simulator timestamps. Otherwise the full span defines one period.
    """
    if isinstance(names, str):
        names = (names,)
    names = tuple(names)
    if (not names or any(not isinstance(n, str) or not n.strip() for n in names)
            or len({name.casefold() for name in names}) != len(names)):
        raise ValueError("Supply a nonempty list of distinct winding names.")
    path = Path(path)
    try:
        with path.open("rb") as raw:
            encoding = "utf-16" if raw.peek(2)[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
            with io.TextIOWrapper(raw, encoding=encoding, newline="") as stream:
                rows, scale, ignored = _samples(stream, names)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"Cannot read {path.name} as a waveform table. {exc}") from exc
    if len(rows) < 2 or rows[0][0] == rows[-1][0]:
        raise ValueError("Include both start and end times of one complete period.")
    start = rows[0][0]
    span = rows[-1][0] - start
    duration = span * scale
    if not math.isfinite(duration) or duration <= 0 or not math.isfinite(1 / duration):
        raise ValueError("The waveform duration is outside the numerical range.")
    if f_hz is None:
        f_hz = 1 / duration
    elif not math.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("The switching frequency must be positive and finite.")
    elif not math.isclose(duration, 1 / f_hz, rel_tol=1e-3):
        raise ValueError(f"The file spans {duration*1e6:.9g} µs. Export one full period "
                         f"({1e6/f_hz:.9g} µs at {f_hz/1e3:g} kHz), including both ends.")

    segments = {name: [] for name in names}
    jumps = 0
    for (ta, a), (tb, b) in zip(rows, rows[1:]):
        if ta == tb:
            jumps += int(start < ta < rows[-1][0] and a != b)
            continue
        left, right = (ta - start) / span, (tb - start) / span
        for name, y0, y1 in zip(names, a, b):
            segments[name].append((left, right, y0, y1))
    note = (f"{len(rows)} samples over one period, {jumps} internal steps. "
            "Linear interpolation. Positive current enters IN.")
    if any(parts[-1][3] != parts[0][2] for parts in segments.values()):
        note += " The endpoints form a step at the period boundary."
    if ignored:
        note += f" Ignored {ignored} extra column(s)."
    return {"segments": segments, "f_hz": float(f_hz), "source": path.name, "note": note}
