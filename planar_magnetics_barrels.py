"""Axial barrel segments coupled to the horseshoe sheet-current basis."""
import numpy as np

import planar_magnetics_toolkit as pm


def partial_inductance(segments):
    """Neumann integral for parallel z filaments, mm in, H out.

    Regularize collinear terms at the wall radius (thin cylindrical shell).
    External pins, ferrite images and redistribution within a wall are omitted.
    """
    x, y, lo, hi, radius = np.asarray(segments).T
    spacing = np.hypot(np.subtract.outer(x, x), np.subtract.outer(y, y))
    spacing = np.maximum(spacing, np.sqrt(np.outer(radius, radius)))

    def primitive(a, b):
        z = np.subtract.outer(a, b)
        return z * np.arcsinh(z / spacing) - np.hypot(z, spacing)

    cross = primitive(hi, lo)
    return 1e-10 * (cross + cross.T - primitive(hi, hi) - primitive(lo, lo))


def barrel_network(d, foils, meta, slices, top, *, transform_only=False, segments_only=False):
    """Map sheet modes to individual downward barrel currents.

    Transport draws 1/N at each IN and returns 1/N at each OUT.
    The next N-1 coordinates per end draw at barrel j and return at 0.
    A floating link has no connection above the first or below the last
    tap. Eliminate its first differential injection by barrel-wise KCL.
    Common-mode KCL follows from the winding turn constraints. Ideal
    terminals short the rims locally; physical terminals join at board top.
    """
    n = len(pm.via_cluster_offsets(d))
    size = slices[-1].stop
    sites = {}
    chi = 1 if meta["chirality"] == "CW" else -1
    for foil, s in zip(foils, slices):
        for end in (0, 1):
            site = foil.turn - 1 + end
            angle = foil.rot_deg + 90 + chi * (2*end-1) * pm.via_pitch_deg(d)
            offset = s.start + 1 + end*(n-1)
            taps = sites.setdefault((foil.winding, site), [])
            taps.append((foil.z_mm, angle, s.start, 1-2*end, np.arange(offset, offset+n-1)))

    eliminated, rows, segments, owners = {}, [], [], []
    for (name, _), taps in sites.items():
        terminal = len({t[3] for t in taps}) == 1
        if terminal and not top:
            continue
        if not terminal:
            for j, idx in enumerate(taps[0][4]):
                eliminated[idx] = [tap[4][j] for tap in taps[1:]]
        barrels = pm._site_barrels(d, taps[0][1])
        flow = np.zeros((n, size))
        for k in reversed(range(len(taps))):
            z, _, port, sign, modes = taps[k]
            flow[:, port] += sign/n
            flow[1:, modes] += np.eye(n-1)
            flow[0, modes] -= 1
            if k == 0 and not terminal:
                break
            upper = taps[k-1][0] if k else meta["stack_top_z"]
            if upper > z:
                rows.extend(flow.copy())
                segments.extend((x, y, z, upper, r) for x, y, r in barrels)
                owners.extend([(name, terminal)] * n)

    if segments_only:
        return segments, owners
    # Keep all foil transport ports first, then independent local modes.
    ports = [s.start for s in slices]
    free = sorted(set(range(size)) - set(ports) - set(eliminated))
    transform = np.eye(size)[:, ports + free]
    for idx, others in eliminated.items():
        transform[idx] = -transform[others].sum(axis=0)
    if transform_only:
        return transform
    paths = np.asarray(rows).reshape(-1, size) @ transform
    lengths = np.array([hi-lo for _, _, lo, hi, _ in segments])
    inductance = (paths.T @ partial_inductance(segments) @ paths if segments
                  else np.zeros((transform.shape[1],)*2))
    return transform, paths, lengths, owners, inductance
