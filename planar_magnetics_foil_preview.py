"""Offline SVG view of the layout sent to the Maxwell Circuit editor."""

from collections import Counter
from html import escape


def schematic_svg(case, pages):
    """Render existing circuit pages without re-deriving any connectivity."""
    ink, muted, teal, copper = "#112f46", "#486375", "#006d69", "#aa4816"
    # Ten SVG units per grid step. Invert Y once for the screen coordinate system.
    layouts = []
    width, top = 760, 92
    for page in pages:
        xs, ys = zip(*(pt for segment in page["wires"] for pt in segment))
        width = max(width, 10 * (max(xs) - min(xs)) + 132, 440 + 22 * len(page["winding"]))
        layouts.append((page, top, 5 * (min(xs) + max(xs)), max(ys)))
        top += 192 + 10 * (max(ys) - min(ys))
    height = top + 54
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Arial, sans-serif" role="img">',
        '<title>Maxwell Circuit · External foil connections</title>',
        '<desc>One page per winding. A dot marks the positive current reference '
        'of each foil. Source arrows show the positive direction.</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
    ]

    def label(x, y, value, size=15, color=ink, anchor="start", weight=400):
        out.append(f'<text x="{x:g}" y="{y:g}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def line(x1, y1, x2, y2):
        out.append(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" '
                   f'stroke="{ink}" stroke-width="2.2" stroke-linecap="round"/>')

    def dot(x, y, color=ink):
        out.append(f'<circle cx="{x:g}" cy="{y:g}" r="3.6" fill="{color}"/>')

    out.append(f'<rect width="{width}" height="92" fill="{ink}"/>')
    label(36, 32, "PLANAR MAGNETICS STUDIO    /    MAXWELL CIRCUIT", 13, "#97d7d7", weight=700)
    label(35, 68, "External foil connections", 28, "white", weight=700)
    hz = case["frequency_hz"]
    frequency = f"{hz / 1000:g} kHz" if hz >= 1000 else f"{hz:g} Hz"
    if "temp_C" in case:
        frequency += f'   ·   {case["temp_C"]:g} °C'
    label(width - 36, 65, frequency, 19, "white", "end", 700)

    for page, y0, middle, ymax in layouts:
        def xy(x, y):
            return width / 2 + 10 * x - middle, y0 + 134 + 10 * (ymax - y)

        out.append(f'<g id="page-{page["number"]}">')
        out.append(f'<rect y="{y0}" width="{width}" height="54" fill="#edf4f7"/>')
        label(36, y0 + 34, f'PAGE {page["number"]:02d}', 14, muted, weight=700)
        label(128, y0 + 36, page["winding"], 22, weight=700)
        status = "Driven" if page["peak_A"] else "Nominally open"
        color = teal if page["peak_A"] else muted
        label(width - 36, y0 + 35, status, 17, color, "end", 700)

        # Draw junctions only where branches join. Each bend is just a corner.
        degree = Counter()
        for start, end in page["wires"]:
            line(*xy(*start), *xy(*end))
            degree.update((tuple(start), tuple(end)))
        for pt, count in degree.items():
            if count > 2:
                dot(*xy(*pt))

        seen = set()
        for coil in page["coils"]:
            x, y = xy(coil["x"], coil["y"])
            if coil["turn"] not in seen:
                label(x, y0 + 83, f'TURN {coil["turn"]}', 13, muted, "middle", 700)
                seen.add(coil["turn"])
            label(x, y - 21, coil["port"], 15, copper, "middle", 700)
            # The two winding pins are two grid steps either side of the centre.
            out.append(f'<path d="M{x-20:g} {y:g}' + ' a5 8 0 0 1 10 0' * 4 +
                       f'" fill="none" stroke="{copper}" stroke-width="2.7" stroke-linecap="round"/>')
            dot(x - 28, y - 8, copper)

        x, y = xy(*page["source"])
        out.append(f'<circle cx="{x:g}" cy="{y:g}" r="20" fill="white" stroke="{color}" '
                   'stroke-width="2.5"/>')
        out.append(f'<path d="M{x-13:g} {y:g} l10 -7 v5 h15 v4 h-15 v5 z" fill="{color}"/>')
        label(x, y + 42, f'ISin   ·   {page["peak_A"]:g} A peak', 15, color, "middle", 700)
        gx, gy = xy(*page["ground"])
        dot(gx, gy)
        line(gx, gy, gx, gy + 11)
        for i, span in enumerate((13, 8, 3)):
            line(gx - span, gy + 11 + 5*i, gx + span, gy + 11 + 5*i)
        out.append('</g>')

    out.append(f'<rect y="{top}" width="{width}" height="54" fill="#edf4f7"/>')
    dot(40, top + 27, copper)
    label(55, top + 32, "Positive foil terminal (+X current reference)", 15, ink)
    label(width - 36, top + 32, "Source phase   0°", 15, muted, "end")
    out.append('</svg>')
    return "\n".join(out) + "\n"
