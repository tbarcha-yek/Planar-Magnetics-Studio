"""Closed transverse currents in a finite conducting foil.

With u measured from the lower face to the upper face, expand currents as
    J_xy = G(x,y) p_n(u)/t,    J_z = -div_xy(G) F_n(u).
The p_n are normalized shifted Legendre polynomials and F_n their primitives
from u=0. Only n >= 1 is admissible. This is curl T for
T=(G_y,-G_x,0) F_n. A bond has no degrees of freedom outside copper or
across an electrode. The existing contact basis supplies all rim injection.
"""
import numpy as np
from scipy import linalg, sparse


def primitive_matrix(order):
    """F_n, n=1..order-1, in the normalized Legendre basis of degree 0..order."""
    if not isinstance(order, (int, np.integer)) or order < 2:
        raise ValueError("At least two depth profiles are required.")
    n = np.arange(1, order)
    c = np.zeros((order+1, order-1))
    c[n-1, n-1] = -.5/np.sqrt((2*n+1)*(2*n-1))
    c[n+1, n-1] = .5/np.sqrt((2*n+1)*(2*n+3))
    return c


def strip_response(width_m, thickness_m, f_hz, H_rms, rho, order=3, cells=80):
    """RMS transverse and vertical losses per metre in an isolated long strip.

    An x-directed uniform surface field drives a y-z section. T_x vanishes
    around its perimeter. In this limit the internal reaction H_x is exactly
    T_x and there is no exterior reaction. Use the same depth basis and
    divergence energy as in the sheet model, with piecewise-linear lateral
    functions on a graded grid resolving both edges. All inputs are SI.
    """
    if (not np.isfinite([width_m, thickness_m, f_hz, rho, H_rms]).all()
            or min(width_m, thickness_m, rho) <= 0 or f_hz < 0
            or not isinstance(cells, (int, np.integer)) or cells < 2):
        raise ValueError("Invalid strip dimensions, frequency, field, resistivity or cell count.")
    c = primitive_matrix(order)
    t = thickness_m
    h = np.diff(-.5*width_m*np.cos(np.linspace(0, np.pi, cells+1)))
    # Assemble exact linear-element Gram matrices after grounding both ends.
    def tridiag(diag, off):
        return sparse.diags((off[1:-1], diag[:-1]+diag[1:], off[1:-1]), (-1, 0, 1),
                            shape=(cells-1, cells-1), format='csc')
    mass = tridiag(h/3, h/6)
    slope = tridiag(1/h, -1/h)
    ry = rho/t*sparse.kron(mass, np.eye(order-1), format="csc")
    rz = rho*t*sparse.kron(slope, c.T@c, format="csc")
    magnetic = t*sparse.kron(mass, c.T@c, format="csc")
    drive = t*np.kron(.5*(h[1:]+h[:-1]), c[0])
    scale = 2j*np.pi*f_hz*(4.e-7*np.pi)
    current = sparse.linalg.spsolve(ry + rz + scale*magnetic, -scale*H_rms*drive)
    return tuple(float(np.vdot(current, r@current).real) for r in (ry, rz))


def divergence(gx, gy, pitch):
    """Outgoing flux per area on the sheet nodes for staggered G in A/m."""
    return ((gx - np.roll(gx, 1, axis=1)) + (gy - np.roll(gy, 1, axis=0)))/pitch


def edge_patterns(d, rot_deg, coords, pitch, active, mesh, fractions=None):
    """Return G on interior bonds in A/m and its discrete divergence in A/m².

    Gradients on the copper graph are orthogonal to pure plaquette curls.
    Allow a nonconstant potential on every insulating contour. This admits
    currents driven by uniform tangential fields, fields at the two return
    legs, a winding around the open slit and fields local to each pad.
    Geometry and coordinates are in mm. Pitch is in m.
    """
    h = pitch*1000
    bx = active & np.roll(active, -1, axis=1)
    by = active & np.roll(active, -1, axis=0)
    if fractions is not None:
        bx &= fractions[0] >= 1.-1.e-12
        by &= fractions[1] >= 1.-1.e-12
    # Rotate nodes into the actual slit frame. The angle cut is on +y,
    # never through the back of the horseshoe.
    x, y = np.meshgrid(coords, coords)
    a = np.deg2rad(rot_deg)
    u, v = np.cos(a)*x + np.sin(a)*y, -np.sin(a)*x + np.cos(a)*y
    r = np.maximum(np.hypot(u, v), .5*h)
    theta = np.arctan2(u, -v)
    ri, ro = d.r_in_win, d.r_out_win
    width = ro-ri
    s = (r-ri)/width
    log_r = np.log(r/ri)
    potentials = [u, v, log_r, theta, s*s]
    for m in (1, 2):
        potentials.extend([np.sin(m*theta), np.cos(m*theta)])
    # The two angular quadrupoles with radial variation distinguish
    # flux entering one side of the winding from a uniform axial field.
    potentials.extend([s*np.cos(2*theta), s*np.sin(2*theta)])
    for edge in (s, 1-s):
        decay = np.exp(-np.abs(edge)*width/max(2*h, width/8))
        potentials.append(decay)
        if mesh == "fine":
            potentials.extend([decay*np.cos(2*theta), decay*np.sin(2*theta)])
    for sign in (-1, 1):
        center = sign*(d.half_slit+d.r_cap)
        for cy, radius in ((ro, width/2), (d.y_tab_top-d.r_cap, d.r_cap)):
            du, dv = (u-center)/radius, (v-cy)/radius
            local = np.exp(-.5*(du**2+dv**2))
            potentials.extend([local, du*local, dv*local])
    if mesh == "fine":
        for m in (3, 4):
            potentials.extend([np.sin(m*theta), np.cos(m*theta),
                               s*np.sin(m*theta), s*np.cos(m*theta)])
    # Rank-reveal the bond gradients. Scale first so basis selection
    # is independent of which dimensional units describe the outline.
    modes = np.stack([np.r_[(np.roll(p, -1, axis=1)-p)[bx],
                              (np.roll(p, -1, axis=0)-p)[by]] for p in potentials], axis=1)
    norms = np.linalg.norm(modes, axis=0)
    keep = norms > 1.e-12
    q, upper, _ = linalg.qr(modes[:, keep]/norms[keep], mode="economic", pivoting=True)
    q = q[:, np.abs(np.diag(upper)) > 1.e-9]
    if not q.shape[1]:
        raise ValueError("The sheet mesh cannot resolve a transverse copper path.")
    gx = np.zeros((*active.shape, q.shape[1]))
    gy = np.zeros_like(gx)
    gx[bx] = q[:bx.sum()]/pitch
    gy[by] = q[bx.sum():]/pitch
    return gx, gy, divergence(gx, gy, pitch)
