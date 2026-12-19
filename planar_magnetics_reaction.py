"""Current-dependent magnetic return at the exposed edges of an ER/EQ pair.

The reference air solve uses a logarithmic distribution through the full
window. Its high-permeability surface potentials stay fixed. Departures from
that winding distribution drive a second scalar air problem, via the normal
flux on the open window boundary. The reciprocal trace has zero net turns.
"""
from functools import lru_cache
import numpy as np
from scipy import sparse
from scipy.interpolate import RegularGridInterpolator
from scipy.sparse.linalg import splu

from planar_magnetics_air_return import _angular_mean, _axis, _weights
from planar_magnetics_core_flux import joint_midplane_mm
from planar_magnetics_toolkit import _polygon_grid_mask

_MU0 = 4.e-7*np.pi


def _air_operator(g, mesh, copper_radius, box):
    """Odd scalar perturbations on a separate coarser air grid (mm).

    Variations vanish on the ferrite, including the prescribed joint lift.
    Count all eight reflected octants when normalizing the field energy.
    """
    hx, hy = np.max(np.abs(g.plate_polygon_mm), axis=0)
    joint = joint_midplane_mm(g)
    h = g.leg_z_mm[1][1] - joint
    top = g.plate_z_mm[1][1] - joint
    xmax, ymax, zmax = box or (5*max(hx,hy,top),)*3
    step = max(hx,hy)/(24 if mesh == "standard" else 32)
    def count(a):
        return max(2, int(np.ceil(a/step)))
    x = _axis(hx, count(hx), xmax, copper_radius)
    y = _axis(hy, count(hy), ymax, copper_radius)
    z = np.r_[np.linspace(0., h, count(h), endpoint=False),
              h + _axis(top-h, count(top-h), zmax-h)]
    z[count(h)+count(top-h)] = top
    z[-1] = zmax
    def inside(outline):
        return _polygon_grid_mask(np.asarray(outline),x,y) | _polygon_grid_mask(
            np.asarray(outline),x*(1-1.e-12),y*(1-1.e-12))
    legs = inside(g.one_leg_polygon_mm)
    post = np.hypot(x[None,:],y[:,None]) <= g.pole_radius_mm
    plate = inside(g.plate_polygon_mm)
    fixed = np.where((z<h)[:,None,None], legs | post, (z<=top)[:,None,None] & plate)
    fixed[0] = True
    if box is None:
        fixed[-1] = fixed[:,-1] = fixed[:,:,-1] = True
    grid = (z,y,x)
    number = np.full(fixed.shape, -1, dtype=int)
    n = np.count_nonzero(~fixed)
    number[~fixed] = np.arange(n)
    diagonal = np.zeros_like(number, dtype=float)
    dz,dy,dx = map(_weights,grid)
    links = (dy[None,:,None]*dx[None,None,:]/np.diff(z)[:,None,None],
             dz[:,None,None]*dx[None,None,:]/np.diff(y)[None,:,None],
             dz[:,None,None]*dy[None,:,None]/np.diff(x)[None,None,:])
    edges = []
    for axis,weight in enumerate(links):
        lo,hi = [slice(None)]*3, [slice(None)]*3
        lo[axis],hi[axis] = slice(None,-1), slice(1,None)
        lo,hi = tuple(lo),tuple(hi)
        diagonal[lo] += weight
        diagonal[hi] += weight
        both = ~(fixed[lo] | fixed[hi])
        edges.append((-weight[both],number[lo][both],number[hi][both]))
    values,rows,cols = map(np.concatenate, zip(*edges))
    a = sparse.csc_matrix((values,(rows,cols)),shape=(n,n))
    a = a+a.T+sparse.diags(diagonal[~fixed])
    return grid,number,(8*_MU0*1.e-3*a).tocsc()


def _samples(grid, number, radii, heights):
    """Sparse map to angular mean trace samples and, by transpose, flux loads."""
    angle = (np.arange(96)+.5)*np.pi/192
    xyz = (np.broadcast_to(heights[:,None],(len(radii),len(angle))),
           radii[:,None]*np.sin(angle),radii[:,None]*np.cos(angle))
    corners = []
    for axis,point in zip(grid,xyz):
        left = np.clip(np.searchsorted(axis,point)-1,0,len(axis)-2)
        w = (point-axis[left])/(axis[left+1]-axis[left])
        corners.append(((left,1-w),(left+1,w)))
    samples = np.broadcast_to(np.arange(len(radii))[:,None],xyz[0].shape)
    terms = []
    for iz,wz in corners[0]:
        for iy,wy in corners[1]:
            for ix,wx in corners[2]:
                col = number[iz,iy,ix]
                use = col >= 0
                terms.append(((wz*wy*wx)[use]/len(angle),samples[use],col[use]))
    values,rows,cols = map(np.concatenate,zip(*terms))
    return sparse.csr_matrix((values,(rows,cols)), shape=(len(radii),number.max()+1))


@lru_cache(maxsize=4)
def _modes(g, mesh, copper_radius, box):
    """Dominant energy-normalized air responses to unit flux rings.

    Principal axes of T A^-1 T^T maximize exposed mean trace for unit
    magnetic energy. Keep the full angular variation of each volume mode.
    The input and output maps for the final reduction use identical traces.
    """
    grid, number, a = _air_operator(g, mesh, copper_radius, box)
    z,y,x = grid
    h = g.leg_z_mm[1][1] - joint_midplane_mm(g)
    inner = g.pole_radius_mm
    outer = np.hypot(*np.asarray(g.one_leg_polygon_mm).T).min()
    rr = np.linspace(inner, outer, 1+int(np.ceil((outer-inner)/min(x[1],y[1]))))[1:]
    zz = z[(z>0)&(z<h)]
    radii = np.r_[rr,np.full(len(zz),outer)]
    heights = np.r_[np.full(len(rr),h),zz]
    t = _samples(grid, number, radii, heights)
    if not t.count_nonzero():
        return ()
    lu = splu(a,permc_spec="MMD_AT_PLUS_A",diag_pivot_thresh=0.,
              options={"SymmetricMode":True})
    fields = lu.solve(t.T.toarray())
    gram = t @ fields
    eigen, u = np.linalg.eigh((gram+gram.T)*.5)
    keep = np.flatnonzero(eigen > eigen[-1]*1.e-10)[::-1][:(8 if mesh=="standard" else 12)]
    result = []
    for col in (fields @ (u[:,keep]/np.sqrt(eigen[keep]))).T:
        values = np.zeros(number.shape)
        values[number>=0] = col
        values.flags.writeable = False
        result.append(RegularGridInterpolator(grid,values))
    return tuple(result)


def responses(g, mesh, r, z, copper_radius=0., box=None):
    """Return scalar trace divergence D, reference current, volume modes.

    For per-cell currents J, the departure J - ref * sum(J) induces mode
    amplitudes 2π Dᵀ K⁻¹ (J - ref * sum(J)). K is the grounded meridian
    stiffness without mass. The angular mean of every perturbation is
    represented here; its remaining harmonics couple to nonuniform currents.
    """
    modes = _modes(g,mesh,copper_radius,box)
    joint = joint_midplane_mm(g)
    ri,ro = g.foil_inner_mm,g.foil_outer_mm
    profile = np.diff(np.log(np.clip(r*1.e3,ri,ro)))/np.log(ro/ri)
    ref = np.outer(profile,np.diff(z)/(z[-1]-z[0])).ravel()
    d = np.zeros((len(r)-1,len(z)-1,len(modes)))
    wall_r = np.r_[r,r[0]*np.ones_like(z),r[-1]*np.ones_like(z)]*1.e3
    wall_z = np.r_[np.full_like(r,z[-1]),z,z]*1.e3-joint
    for j,mode in enumerate(modes):
        phi = _angular_mean(mode,mesh,wall_r,np.abs(wall_z))*np.sign(wall_z)
        top,inner,outer = np.split(phi,[len(r),len(r)+len(z)])
        # The side and face traces must meet even after SI conversion.
        inner[-1],outer[-1] = top[0],top[-1]
        inner[0],outer[0] = -top[0],-top[-1]
        d[:,-1,j] -= np.diff(top)
        d[:,0,j] -= np.diff(top)
        d[0,:,j] -= np.diff(inner)
        d[-1,:,j] += np.diff(outer)
    return d.reshape(ref.size,len(modes)),ref,modes
