"""Unit-MMF boundary for an annular copper window in a finite 3D core."""
import numpy as np

from planar_magnetics_core_flux import core_flux


def window_edges(g, r_edges, z_edges):
    """Crop a graded mesh to the pole, inner leg radius and yoke faces."""
    # The nominal inner leg radius is the first radial break outside the foil
    # that lies on the return footprint, not the nominal winding clearance.
    polygon = np.asarray(g.one_leg_polygon_mm)
    leg = np.hypot(*polygon.T).min()
    if g.foil_inner_mm <= g.pole_radius_mm + 1.e-8 or g.foil_outer_mm >= leg - 1.e-8:
        raise ValueError("The annular winding needs radial clearance from the core.")
    lo, hi = g.plate_z_mm[0][1], g.plate_z_mm[1][0]
    def crop(edges, a, b):
        interior = edges[(edges*1000 > a+1e-8) & (edges*1000 < b-1e-8)]
        return np.r_[a*.001, interior, b*.001]
    return crop(r_edges, g.pole_radius_mm, leg), crop(z_edges, lo, hi)


def return_source(g, mesh, r, z, copper_radius=0., box=None):
    """Tangential H integrated cell by cell around the four window walls.

    Phi is the magnetic scalar potential with H = K - grad Phi. The source
    field K has integral 1 A on the post, 0 A along the other three sides.
    Differences telescope so the source balances exactly one turn.
    """
    from planar_magnetics_air_return import window_potential
    r, z = 1000*r, 1000*z
    def phi(x, y):
        return window_potential(g, mesh, *np.broadcast_arrays(x, y), copper_radius=copper_radius, box=box)
    b = np.zeros((len(r)-1, len(z)-1))
    b[:, -1] -= np.diff(phi(r, z[-1]))
    b[:, 0] += np.diff(phi(r, z[0]))
    b[-1] += np.diff(phi(r[-1], z))
    b[0] += np.diff(z)/(z[-1]-z[0]) - np.diff(phi(r[0], z))
    if not np.isclose(b.sum(), 1., rtol=0., atol=1e-9):
        raise ArithmeticError("Magnetic potential boundary does not close.")
    return b.ravel(), core_flux(g, mesh).permeance_H


def window_response(matrix, cells, conductances, observed, source, omega):
    """Solve for all unit-current excitations with a normalized return sheet.

    K u = J - b sum(I), J = G (V - jw 2pi u). The gauge is fixed
    by grounding one cell; integrating K u over the remaining cells and
    imposing the copper currents recovers the omitted equation.
    """
    from scipy.sparse import bmat, coo_matrix, diags
    from scipy.sparse.linalg import splu

    n = len(cells)
    size = matrix.shape[0]
    idx = np.concatenate(cells)
    conduct = np.concatenate(conductances)
    weights = coo_matrix((conduct, (idx, np.repeat(np.arange(n), list(map(len,cells))))),
                         shape=(size, n)).tocsc()
    port = diags(np.asarray(weights.sum(axis=0)).ravel())
    scale = 2j*np.pi*omega
    block = bmat([[matrix, -weights], [-scale*weights.T, port]], format="csc")
    # Eliminate the grounded degree of freedom.
    rhs = np.empty((size-1+n,n), dtype=complex)
    rhs[:size-1] = -source[1:, None]
    rhs[size-1:] = np.eye(n)
    solved = splu(block[1:,1:], permc_spec="MMD_AT_PLUS_A").solve(rhs)
    u = np.vstack([np.zeros((1,n)),solved[:size-1]])
    # The reciprocal voltage uses the same return distribution as the
    # source. Its subtraction also removes the arbitrary flux reference.
    terminal = solved[size-1:] - scale*(source@u)[None,:]
    current = solved[size-1:][np.repeat(np.arange(n), list(map(len,cells)))] - scale*u[idx]
    return u[observed], terminal, current
