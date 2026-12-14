"""PM_FWX_01 boundary-lead Maxwell comparison at 500 kHz and 100 °C."""
import argparse
import numpy as np

from benchmark_winding_field import TRANSFORMER, load_design, pm

# Inside PCB rows of the three saved winding_loss.txt reports, mW.
# Each winding is rounded separately. External lead heat is excluded.
DRIVES = np.array([[1., 0.], [0., 1.], [1., -2.5]])  # Studio, peak A
PCB_MW = np.array([[12.456986, 12.245772],
                   [0.978015, 2.680749],
                   [10.110545, 10.682309]])


def reconstruct(loss_mw):
    """Recover real quadratic terms only. Peak amps require the factor 2."""
    p, s = DRIVES.T
    a, b, c = np.linalg.solve(np.column_stack((p*p, 2*p*s, s*s)), 2*loss_mw)
    return np.array([[a, b], [b, c]])


def predict(report):
    values = []
    for drive in DRIVES:
        loss = pm.matrix_copper_loss(report, dict(zip(("P1", "S1"), drive/np.sqrt(2))))
        values.append([1e3*loss["windings"][w]["P_W"] for w in ("P1", "S1")])
    return np.asarray(values)


def compare(mesh):
    model = load_design(TRANSFORMER).matrix(500, "horseshoe", terminal_feed="maxwell_top", mesh=mesh)
    estimates = predict(model)
    print(f"PM_FWX_01   {mesh}   500 kHz   100 °C   PCB only")
    print(f"{'Quantity':24} {'Maxwell':>10} {'Studio':>10} {'Error':>9}")

    def row(label, ref, value):
        print(f"{label:24} {ref:10.6f} {value:10.6f} {value/ref-1:+9.2%}")

    reference = reconstruct(PCB_MW.sum(axis=1))
    matrix = 1000*np.asarray(model["R_ohm"])
    for i, j in ((0, 0), (0, 1), (1, 1)):
        row(f"R{i+1}{j+1} (mΩ)", reference[i, j], matrix[i, j])
    for case, ref, result in zip(("P only", "S only", "Balanced"), PCB_MW, estimates):
        for name, a, b in zip(("P1", "S1", "total"), [*ref, ref.sum()], [*result, result.sum()]):
            row(f"{case} {name} (mW)", a, b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", choices=("standard", "fine"), default="standard")
    compare(parser.parse_args().mesh)
