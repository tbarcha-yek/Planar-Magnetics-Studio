"""Maxwell Circuit SPH export for independently ported, solid foil rings.

The SPH winding card's '1 Winding' links an external Maxwell port. Its flux
and copper impedance come from that field solution. No extra series impedance
or prescribed parallel current split belongs in the circuit.
"""

import math
import re


def _circuit(case):
    """Return ASCII SPH text and its source names in declaration order."""
    peak, freq = case["peak_A"], case["frequency_hz"]
    for value in (peak, freq):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0):
            raise ValueError("Foil excitation requires positive finite peak A and Hz.")

    layers, ports, sides = set(), set(), {}
    for foil in case["foils"]:
        layer, turn = foil["layer"], foil["turn"]
        port, winding = foil["port"], foil["winding"]
        if not all(type(x) is int and x >= 1 for x in (layer, turn)):
            raise ValueError("Foil layer and turn must be positive integers.")
        if not isinstance(port, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", port):
            raise ValueError("Invalid Maxwell external winding identifier.")
        if layer in layers or port.lower() in ports:
            raise ValueError("Repeated foil layer or Maxwell winding identifier.")
        if not isinstance(winding, str) or not winding.strip():
            raise ValueError("Each foil needs a winding name.")
        layers.add(layer)
        ports.add(port.lower())
        sides.setdefault(winding, {}).setdefault(turn, []).append((layer, port))
    if case["drive"] not in sides:
        raise ValueError("The selected winding has no foils.")

    lines = ["* 0;foil_circuit.ckt", "*BeginParamDef", "*EndParamDef",
             "", "*begin toplevel circuit"]
    sources = []
    node = 1
    for side, winding in enumerate(sorted(sides), 1):
        turns = sides[winding]
        if set(turns) != set(range(1, len(turns) + 1)):
            raise ValueError("Nonconsecutive turn numbers in " + winding)

        # A single shared datum gives each side a voltage reference. Every
        # other node is private to that side. Inject into the first dot and
        # return from the last turn. A zero-amp source leaves a side
        # nominally open while allowing circulation between parallel foils.
        # Check net currents on readback, including any source shunt error.
        source = "I%d" % side
        sources.append(source)
        amps = peak if winding == case["drive"] else 0
        lines.append("%s 0 net_%d SIN (0 %.16g %.16g 0 0 0)" % (source, node, amps, freq))
        for turn in sorted(turns):
            end = "0" if turn == len(turns) else "net_%d" % (node + 1)
            for _, port in sorted(turns[turn]):
                lines.append("L%s net_%d %s 1 Winding" % (port, node, end))
            node += 1
    lines.extend(["", "*end toplevel circuit", ".end", ""])
    return "\n".join(lines), sources


def circuit_netlist(case):
    """Wire all foils of each turn in parallel, with turns in series."""
    return _circuit(case)[0]


def circuit_attach_script(case):
    """Emit IronPython for BoundarySetup after assigning all external coils.

    Use the five-argument API used by PyAEDT, with the three-argument form
    from the Maxwell Scripting Guide for wrappers expecting that signature.
    Each SIN source has Type TIME (enum 1). No auxiliary schematic is needed.
    """
    netlist, sources = _circuit(case)
    return '''# Validate the companion circuit before attaching it to this field model.
import io
import os
_sph = os.path.abspath(os.path.join(output_dir, "foil_circuit.sph"))
with io.open(_sph, "r", encoding="ascii") as _stream:
    if _stream.read() != %r:
        raise ValueError("Circuit mismatch. Restore foil_circuit.sph from the same export.")
_sources = %r
_types = [1] * len(_sources)
try:
    _attached = oModule.EditExternalCircuit(_sph, _sources, _types, [], [])
except TypeError:
    _attached = oModule.EditExternalCircuit(_sph, _sources, _types)
if _attached is False:
    raise RuntimeError("Maxwell rejected the external foil circuit.")
''' % (netlist, sources)
