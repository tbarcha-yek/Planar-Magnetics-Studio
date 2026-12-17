"""Heat per length of a long copper strip driven by an axial RMS field.

The strip is invariant in x, with width along y and thickness along z.
The boundary value Hx = H_rms on the entire perimeter gives zero normal
current there. For exp(+jwt), Hx obeys the diffusion equation
    Laplacian(Hx) = k2 Hx,   k2 = j omega mu0 / rho.
The outputs are rho times the area integrals of |Jy|² and |Jz|², in W/m,
where Jy = dHx/dz and Jz = -dHx/dy. No peak-to-RMS conversion is needed.

Run python benchmark_transverse.py for the numerical and analytical sweep
or add --reference-only for the two independent analytical calculations.
The prescribed field here is a test excitation, independent of any PCB.
"""
import argparse
import csv
from math import pi
import sys

import numpy as np


MU0 = 4*pi*1.e-7
# Width (m), thickness (m), frequency (Hz), Hx (A/m RMS), rho (ohm m).
# The audit specified a copper conductivity of 44.1301281 MS/m at 100 °C.
STRIP = (5.05e-3, 70.e-6, 500.e3, 1000., 1/44_130_128.1)


def separated_power(width_m, thickness_m, f_hz, H_rms, rho, modes=4096):
    """Expand Hx - H_rms in odd depth sines and solve each lateral ODE."""
    w, t = width_m, thickness_m
    k2 = 2j*pi*f_hz*MU0/rho
    n = np.arange(modes)*2. + 1.
    kz = n*pi/t
    q = np.sqrt(kz**2 + k2)
    # Center y on the strip. The amplitude for sin(kz*z) is
    # d * (1-F), F = cosh(q*y)/cosh(q*w/2), which vanishes at both edges.
    d = -4*H_rms*k2/(pi*n*q**2)
    a, b = q.real, q.imag
    # Integrate |1-F|² and |dF/dy|² in y. Scaling the hyperbolic
    # functions by exp(-a*w) avoids overflow on wide foils.
    scale = np.exp(-a*w)
    den = 1 + 2*scale*np.cos(b*w) + scale**2
    sinh = -np.expm1(-2*a*w)/a
    sine = 2*w*scale*np.sinc(b*w/pi)
    int_f = 2*np.tanh(q*w/2)/q
    jy = kz**2 * (w - 2*int_f.real + (sinh+sine)/den)
    jz = abs(q)**2 * (sinh-sine)/den
    # Orthogonal depth modes each integrate to t/2.
    return (rho*t/2)*np.array([jy, jz]) @ abs(d)**2


def double_series_power(width_m, thickness_m, f_hz, H_rms, rho,
                        width_modes=8192, depth_modes=256):
    """Solve the 2D Dirichlet problem by a double sine expansion.

    Each count specifies the number of odd sine indices. The large
    aspect ratio needs many more width modes to resolve Jz at the edges.
    """
    k2 = 2j*pi*f_hz*MU0/rho
    n = 2.*np.arange(depth_modes) + 1.
    kz2 = (n*pi/thickness_m)**2
    heat = np.zeros(2)
    # Work in blocks to bound the storage for the two-dimensional sum.
    for start in range(0, width_modes, 128):
        m = (2.*np.arange(start, min(start+128, width_modes)) + 1.)[:, None]
        ky2 = (m*pi/width_m)**2
        # The constant forcing has sine coefficient 16/(pi² m n).
        coeff = -16*H_rms*k2 / (pi**2*m*n*(ky2+kz2+k2))
        squared = abs(coeff)**2
        heat += [(squared*kz2).sum(), (squared*ky2).sum()]
    return rho*width_m*thickness_m/4 * heat


def uniform_strip(width_m, thickness_m, f_hz, H_rms, rho, order, cells):
    """Isolate the effect of finite bond spacing on an invariant strip.

    Give every interior bond an independent coefficient for each nonconstant
    depth function. As for the board, integrate squared horizontal current
    on bonds and squared normal current on nodes. Use the exact local
    magnetic interaction for this 1D-invariant magnetic problem.
    """
    from planar_magnetics_transverse import primitive_matrix, divergence
    from scipy import sparse
    from scipy.sparse.linalg import spsolve

    h = width_m/cells
    c = primitive_matrix(order)
    # Strip is invariant along x. A zero bond above and below closes
    # the edge. The first axis of the node grid points along y.
    gy = np.eye(cells)[:, None, :-1]
    div = divergence(np.zeros_like(gy), gy, h)[:, 0]
    identity = sparse.eye(cells-1)
    t = thickness_m
    z = sparse.csr_matrix(div.T @ div)
    ry = (rho*h/t)*sparse.eye((cells-1)*(order-1))
    rz = (rho*h*t)*sparse.kron(z, c.T @ c)
    volume = (t*h)*sparse.kron(identity, c.T @ c)
    forcing = (t*h)*np.tile(c[0], cells-1)
    scale = 2j*pi*f_hz*MU0
    response = spsolve((ry+rz+scale*volume).tocsc(), -scale*H_rms*forcing)
    return np.array([np.vdot(response, r @ response).real for r in (ry, rz)])


def run(reference_only=False):
    """Print a CSV convergence table at the audit conditions."""
    ref = separated_power(*STRIP)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["method", "order_or_depth_modes", "cells_or_width_modes",
                     "Jy_W_per_m", "Jz_W_per_m", "total_W_per_m", "total_error_pct",
                     "Jz_error_pct"])

    def record(method, depth, width, components):
        y, z = components
        writer.writerow([method, depth, width, f"{y:.12g}", f"{z:.12g}", f"{y+z:.12g}",
                         f"{100*((y+z)/ref.sum()-1):+.8g}", f"{100*(z/ref[1]-1):+.8g}"])

    record("separated", 4096, "", ref)
    record("double_sine", 256, 8192, double_series_power(*STRIP))
    if not reference_only:
        from planar_magnetics_transverse import strip_response
        for order in (3, 4, 6):
            for cells in (40, 80, 160):
                record("strip", order, cells, strip_response(*STRIP, order=order, cells=cells))

        # The first two choices approximate the width/pitch ratios of
        # the Standard and Fine meshes for PM_FWX_01. They are independent
        # samples of this rectangular limit, not board error estimates.
        for order, cells in ((3, 37), (4, 48), (4, 96), (4, 192), (4, 384), (4, 768)):
            record("uniform_bonds", order, cells, uniform_strip(*STRIP, order, cells))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true",
                        help="Compute just the separated and double-sine references.")
    run(parser.parse_args().reference_only)
