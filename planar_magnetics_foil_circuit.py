"""Maxwell Circuit SPH export for independently ported, solid foil rings.

The SPH winding card's '1 Winding' links an external Maxwell port. Its flux
and copper impedance come from that field solution. No extra series impedance
or prescribed parallel current split belongs in the circuit.
"""

import json
import math
from pathlib import Path
import re


def _sides(case):
    """Resolve the populated layers once using physical turn assignments."""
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

    for winding, turns in sides.items():
        if set(turns) != set(range(1, len(turns) + 1)):
            raise ValueError("Nonconsecutive turn numbers in " + winding)
    return sorted(sides.items())


def circuit_netlist(case):
    """Reference SPH for a separate audit of the exported graphical circuit."""
    lines = ["* 0;foil_circuit.ckt", "*BeginParamDef", "*EndParamDef",
             "", "*begin toplevel circuit"]
    peak, freq = case["peak_A"], case["frequency_hz"]
    node = 1
    for side, (winding, turns) in enumerate(_sides(case), 1):
        # A single shared datum gives each side a voltage reference. Every
        # other node is private to that side. Inject into the first dot and
        # return from the last turn. A zero-amp source leaves a side
        # nominally open while allowing circulation between parallel foils.
        # Check net currents on readback, including any source shunt error.
        source = "I%d" % side
        amps = peak if winding == case["drive"] else 0
        lines.append("%s 0 net_%d SIN (0 %.16g %.16g 0 0 0)" % (source, node, amps, freq))
        for turn in sorted(turns):
            end = "0" if turn == len(turns) else "net_%d" % (node + 1)
            for _, port in sorted(turns[turn]):
                lines.append("L%s net_%d %s 1 Winding" % (port, node, end))
            node += 1
    lines.extend(["", "*end toplevel circuit", ".end", ""])
    return "\n".join(lines)


def schematic_pages(case):
    """Place the circuit on a 100 mil grid. Each line ends at a pin or junction.

    A page has one source, a ground reference and private turn nodes. Each
    column is one series turn. Separate rails on either side of each column
    avoid ambiguous four-way wire crossings between adjacent parallel groups.
    """
    pages = []
    for number, (name, turns) in enumerate(_sides(case), 1):
        coils, wires = [], []
        for turn in sorted(turns):
            x = 7 + (turn - 1) * 18
            left, right = x - 7, x + 7
            if turn > 1:
                wires.append([[left-4, 0], [left, 0]])
            for row, (layer, port) in enumerate(sorted(turns[turn])):
                y = 8*row
                coils.append(dict(layer=layer, port=port, turn=turn, x=x, y=y))
                wires.extend([[[left, y], [x-2, y]], [[x+2, y], [right, y]]])
                if row:
                    for rail in (left, right):
                        wires.append([[rail, y-8], [rail, y]])
        # Winding pin 1 is on the left. The return branch injects from
        # ground on the right toward the left of the first winding.
        mid = right // 2
        wires.extend([[[0, 0], [0, -10]], [[0, -10], [mid-2, -10]],
                      [[mid+2, -10], [right, -10]], [[right, -10], [right, 0]]])
        pages.append(dict(number=number, winding=name, coils=coils, wires=wires,
                          source=[mid, -10], ground=[right, -10],
                          peak_A=case["peak_A"] if name == case["drive"] else 0.))
    return pages


def circuit_attach_script(case):
    """Embed the native Maxwell Circuit builder and SPH verifier for IronPython."""
    base = Path(__file__).resolve().parent
    payload = dict(design=case["design"], frequency_hz=case["frequency_hz"],
                   pages=schematic_pages(case), reference=circuit_netlist(case))
    return "\n".join([
        (base / "planar_magnetics_foil_netlist.py").read_text(encoding="utf-8"),
        (base / "planar_magnetics_foil_aedt.py").read_text(encoding="utf-8"),
        "import json",
        "_foil_job = json.loads(%r)" % json.dumps(payload, ensure_ascii=True, allow_nan=False),
        "build_foil_schematic(oDesktop, oProject, oDesign, project_path, _foil_job, check_schematic_netlist)",
    ])
