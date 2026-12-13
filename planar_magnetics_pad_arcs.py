"""Align native winding arcs across the transient layout's stacked foils."""
import math

from planar_magnetics_pad_layout import _xy


def align_winding_arcs(layout, radii_mm):
    """Return foils with shared arc endpoints on their concentric inner and outer walls.

    Each candidate breakpoint is an existing tangent point on a different foil.
    Skip nearby candidates on *both* sides of a cluster, leaving the original
    vertices on their own foils. Each new subarc must span at least one foil
    thickness. No tangent point moves and the arcs retain their original radius.
    """
    foils = layout["foils"]
    min_length = max(layer["thickness_mm"] for layer in layout["layers"] if layer["signal"])
    walls = {r: set() for r in radii_mm}
    radii = {}
    for foil_index, foil in enumerate(foils):
        for index, segment in enumerate(foil["contour"]):
            if segment[0] != "arc":
                continue
            for radius in walls:
                # Coordinates in the serialized layout have nine decimal places in mm.
                if all(abs(math.hypot(*xy) - radius) <= 2.e-9 for xy in segment[1:]):
                    radii[foil_index, index] = radius
                    walls[radius].update((tuple(segment[1]), tuple(segment[-1])))
                    break

    def angle(xy):
        return math.atan2(xy[1], xy[0])

    knots = {}
    for radius, vertices in walls.items():
        ordered = sorted(vertices, key=angle)
        knots[radius] = [xy for i, xy in enumerate(ordered)
                         if math.dist(xy, ordered[i-1]) >= min_length
                         and math.dist(xy, ordered[(i+1) % len(ordered)]) >= min_length]

    result = []
    for foil_index, foil in enumerate(foils):
        contour = []
        for index, segment in enumerate(foil["contour"]):
            radius = radii.get((foil_index, index))
            if radius is None:
                contour.append(segment)
                continue
            start, middle, end = segment[1:]
            a, m, b = map(angle, (start, middle, end))
            ccw_sweep = (b - a) % math.tau
            direction = 1 if (m - a) % math.tau < ccw_sweep else -1
            sweep = (direction * (b - a)) % math.tau
            margin = min_length / radius
            interior = []
            for xy in knots[radius]:
                offset = (direction * (angle(xy) - a)) % math.tau
                if margin < offset < sweep - margin:
                    interior.append((offset, xy))
            if not interior:
                contour.append(segment)
                continue
            points = [start] + [xy for _, xy in sorted(interior)] + [end]
            for p, q in zip(points, points[1:]):
                delta = (direction * (angle(q) - angle(p))) % math.tau
                # Always compute a shared interval from its own native endpoints so
                # identical walls on different layers serialize to identical triplets.
                theta = angle(p) + direction * delta / 2
                mid = _xy((radius * math.cos(theta), radius * math.sin(theta)))
                contour.append(("arc", p, mid, q))
        result.append(dict(foil, contour=contour))
    return result
