"""Display and export data from one solved linear Elmer basis."""
import csv
from io import StringIO

import numpy as np

from planar_magnetics_elmer import changes
from planar_magnetics_toolkit import __version__


def mesh_rows(study, drive, *, label=lambda mesh: f"{mesh.through} × {mesh.radial}"):
    rows = []
    last = None
    for level in study.levels:
        s = level.solution
        diffs = changes(last, s, drive) if last is not None else {}
        status = ("Single mesh" if len(study.levels) == 1 else "Baseline") if not diffs else (
            "Within target" if max(diffs.values()) < study.tolerance_pct else "Review")
        rows.append((label(level.mesh), level.cells,
                     s.heat_mw(drive).sum(), *[diffs.get(k) for k in ("R", "L", "I", "Foil", "Total")],
                     level.seconds, status))
        last = s
    return rows


def _percent(value, ref):
    return 100*(value-ref)/abs(ref) if abs(ref) > 1.e-12 else None


def comparison_tables(study, drive, *, current_names=("1D", "2D")):
    """Yield plain data. Display rounding never enters either numerical model."""
    m = study.model
    names = m.names
    methods = [study.final, *study.references.values()]
    columns = ("Elmer", *(col for ref in study.references for col in (ref, "Δ %")))

    def compare(label, values):
        v = list(values)
        return (label, v[0], *(cell for x in v[1:] for cell in (x, _percent(x, v[0]))))

    heat = np.array([method.heat_mw(drive) for method in methods])
    loss = [compare("Total", heat.sum(axis=1))]
    for p, name in enumerate(names):
        loss.append(compare(name, heat[:, np.array(m.ports) == p].sum(axis=1)))
    labels = [f"{fo}   {names[p]} · T{t}" for fo, p, t in zip(m.labels, m.ports, m.turns)]
    loss.extend(compare(label, values) for label, values in zip(labels, heat.T))
    yield "Losses", ("Copper (mW)", *columns), loss

    matrices = []
    for kind, unit, factor in (("R", "mΩ", 1e3), ("L", "µH", 1e6/(2*np.pi*m.frequency_hz))):
        for i, source in enumerate(names):
            for j, target in enumerate(names):
                vals = [s.impedance[i, j] for s in methods]
                numbers = np.real(vals) if kind == "R" else np.imag(vals)
                matrices.append(compare(f"{kind}  {source}, {target} ({unit})", numbers*factor))
    yield "RAC & L", ("Matrix entry", *columns), matrices

    shares = np.array([method.currents @ drive for method in methods])
    yield "Foil currents", ("Foil · turn", "Re (A)", "Im (A)", "|I| (A)", "Angle (°)",
                            *(f"{name} |I| (A)" for name in current_names)), [
        (label, x.real, x.imag, abs(x), np.angle(x, deg=True) if abs(x) > 1e-10 else None,
         *map(abs, rest)) for label, (x, *rest) in zip(labels, shares.T)]


def tables(study, drive):
    yield from comparison_tables(study, drive)
    yield "Convergence", ("Min. t × r", "Cells", "mW", "R %", "L %", "I %", "Foil %", "Total %",
                          "Time (s)", "Change"), mesh_rows(study, drive)
    yield "Checks", ("Mesh", "Current (A)", "R sym. %", "L sym. %", "Power %", "Energy %"), [
        (f"{lv.mesh.through} × {lv.mesh.radial}", *lv.checks.values()) for lv in study.levels]


def export(study, drive, delimiter=","):
    """CSV sections include setup, drive, every port column and integrated foil loss forms."""
    return export_report(study, drive, delimiter, tables, "Elmer 2D")


def export_report(study, drive, delimiter, table_source, engine, geometry=None):
    drive = np.asarray(drive, complex)
    m = study.model
    out = StringIO()
    row = csv.writer(out, delimiter=delimiter, lineterminator="\n").writerow
    row(["Planar Magnetics Studio", __version__, engine, "linear continuous annuli"])
    row(["Peak phasors, exp(+jωt)", "Average copper loss", "Ideal links, no vias or leads"])
    row(["Difference (%)", "100 × (Studio − Elmer) / |Elmer|"])
    row(["Frequency (Hz)", m.frequency_hz, "Temperature (°C)", m.temperature_c])
    row(["Conductivity (S/m)", m.sigma, "Relative permeability", m.mu_r])
    if geometry is None:
        row(["Post, window return and shell radii (mm)", m.pole_mm, m.return_mm, m.shell_mm])
    else:
        geometry(study, row)
    row(["Foil radii (mm)", m.inner_mm, m.outer_mm])
    for label, interval in (("Core", m.extent_mm), ("Window", m.window_mm),
                            ("Post gap", m.pole_gap_mm), ("Return gap", m.leg_gap_mm)):
        row([label + " z (mm)", *interval])
    if geometry is None:
        mesh = study.levels[-1].mesh
        row(["Edge grading", mesh.grading, "Far radius and half height (mm)", mesh.far_mm])
    row(["Mesh threshold (%)", study.tolerance_pct, "Compared with previous mesh, unit drives and selected drive"])
    row(["Port", "Re (A peak)", "Im (A peak)"])
    for name, amp in zip(m.names, drive):
        row([name, amp.real, amp.imag])
    for name, header, rows in table_source(study, drive):
        row([])
        row([name])
        row(header)
        for r in rows:
            row(r)
    row([])
    row(["Foil", "Port", "Turn", "Bottom (mm)", "Top (mm)", "Unit drive", "Re (A)", "Im (A)"])
    for i, foil in enumerate(m.labels):
        for port, current in zip(m.names, study.final.currents[i]):
            row([foil, m.names[m.ports[i]], m.turns[i], *m.foil_z_mm[i], port, current.real, current.imag])
    row([])
    row(["Elmer foil loss form", "Row", "Column", "Real (Ω)", "Imaginary (Ω)"])
    for foil, gram in zip(m.labels, study.final.grams):
        for i, name in enumerate(m.names):
            for j, other in enumerate(m.names):
                row([foil, name, other, gram[i, j].real, gram[i, j].imag])
    return out.getvalue()
