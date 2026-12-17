"""Audit the Maxwell Circuit SPH export before attaching it to the foil model.

This source also runs inside AEDT IronPython 2.7. Recognize only the linear
winding and sinusoidal source cards that Studio generates. Never evaluate a
netlist expression or ignore an unrecognized circuit element.
"""
import math
import re


def _foil_number(token, unit):
    # AEDT normally exports SI numbers. Accept explicit units, scientific
    # notation and unambiguous engineering prefixes, including SPICE "meg".
    m = re.match(r"^([+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)([A-Za-z]*)$", token)
    if not m:
        raise ValueError("Expected a numeric foil circuit value, got " + token)
    number, tail = m.groups()
    if unit and tail.lower().endswith(unit):
        tail = tail[:-len(unit)]
    elif tail == "M":
        raise ValueError("Ambiguous bare M suffix. Use meg or an explicit unit.")
    scale = {"": 1., "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3,
             "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
    if tail.lower() == "meg":
        tail = "M"
    if tail not in scale:
        raise ValueError("Unexpected foil circuit unit in " + token)
    value = float(number) * scale[tail]
    if (math.isnan(value) or math.isinf(value)
            or (value == 0. and re.search("[1-9]", number.lower().split("e")[0]))):
        raise ValueError("Out-of-range foil circuit value " + token)
    return value


def _foil_cards(text):
    coils, sources, names = {}, [], set()
    ended = False
    for i, raw in enumerate(text.lstrip(u"\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if ended:
            raise ValueError("Unexpected data after .end in the foil circuit.")
        if line.lower() == ".end":
            ended = True
            continue
        card = line.split(None, 3)
        if len(card) != 4 or not re.match(r"^[LI][A-Za-z0-9_.-]+$", card[0], re.I):
            raise ValueError("Unexpected foil circuit card on line %d: %s" % (i, line))
        name, first, last, params = card
        if name.lower() in names:
            raise ValueError("Duplicate circuit element " + name)
        names.add(name.lower())
        nodes = (first.lower(), last.lower())
        if first.lower() == last.lower() or not all(re.match(r"^[a-z0-9_.-]+$", n) for n in nodes):
            raise ValueError("Shorted or invalid terminals at " + name)
        if name[0].lower() == "l":
            fields = params.split()
            if len(fields) != 2 or fields[1].lower() != "winding" or _foil_number(fields[0], "") != 1.:
                raise ValueError("Expected one external winding at " + name)
            coils[name] = nodes
        else:
            match = re.match(r"^sin\s*\(([^()]*)\)$", params, re.I)
            if not match:
                raise ValueError("Expected a sinusoidal current source at " + name)
            body = match.group(1)
            fields = body.split(",") if "," in body else body.split()
            if len(fields) != 6:
                raise ValueError("Expected six SIN parameters at " + name)
            values = [_foil_number(x.strip(), unit) for x, unit in
                      zip(fields, ("a", "a", "hz", "s", "", "deg"))]
            if any(values[j] != 0. for j in (0, 3, 4, 5)) or values[1] < 0 or values[2] <= 0:
                raise ValueError("Invalid bias, amplitude, frequency, delay, damping or phase at " + name)
            sources.append((name, nodes, values[1], values[2]))
    if not ended or not coils or not sources:
        raise ValueError("Incomplete foil circuit. Expected windings, current sources and .end.")
    return coils, sources


def check_schematic_netlist(reference, exported):
    """Return the actual current source names in file order after checking the SPH.

    AEDT assigns node and source identifiers. Each named foil and its ordered
    pins fixes the node correspondence, with node 0 reserved for ground.
    Check both directions to catch split nets as well as unintended joins.
    """
    expected, drives = _foil_cards(reference)
    actual, sources = _foil_cards(exported)
    if set(expected) != set(actual):
        raise ValueError("Unexpected or missing foil windings: " +
                         ", ".join(sorted(set(expected) ^ set(actual))))
    forward, reverse = {"0": "0"}, {"0": "0"}
    for name in sorted(expected):
        for a, b in zip(expected[name], actual[name]):
            if forward.setdefault(a, b) != b or reverse.setdefault(b, a) != a:
                raise ValueError("Check schematic wiring and pin order at " + name)

    # Exactly one 0 -> input SIN source per winding, including passive sides.
    targets = {}
    for name, pair, peak, hz in drives:
        if pair[0] != "0" or pair[1] not in forward or pair[1] in targets:
            raise ValueError("Invalid reference source connection at " + name)
        targets[pair[1]] = (peak, hz)
    for name, pair, peak, hz in sources:
        node = reverse.get(pair[1])
        if pair[0] != "0" or node not in targets:
            raise ValueError("Unexpected source or reversed source polarity at " + name)
        wanted_peak, wanted_hz = targets.pop(node)
        if (abs(peak - wanted_peak) > 1e-9 * wanted_peak or
                abs(hz - wanted_hz) > 1e-9 * wanted_hz):
            raise ValueError("Wrong peak current or frequency at " + name)
    if targets:
        raise ValueError("Missing schematic current source.")
    return [source[0] for source in sources]
