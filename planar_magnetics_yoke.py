"""Reduced Galerkin response of the two finite horizontal ferrite faces.

The unknown on either face is a set of closed, transverse current images.
Use scalar stream hats on the actual plate footprint. Both faces use the
same trial and test functions. The longitudinal spectrum carries no normal
flux at a plane. Only the transverse, non-axisymmetric part of the source
enters here since the meridian model supplies its angular mean.
"""
import numpy as np
from scipy.linalg import solve_triangular

from planar_magnetics_toolkit import _polygon_grid_mask


def _face_basis(g, grid, mesh):
    """Transforms of the curls of tensor product linear hat functions.

    Uniform internal nodes give hats that vanish on the rectangular edges.
    Omit centers outside the rounded plate outline. The common normalization
    of the hats is arbitrary since it cancels in the energy projection.
    """
    k, theta, _, count, dk = grid
    plate = np.asarray(g.plate_polygon_mm)
    limits = np.max(np.abs(plate),axis=0)
    nx, ny = np.maximum(3,np.ceil(limits/max(limits)*(24 if mesh=='standard' else 36))).astype(int)
    dx,dy = 2*limits/np.array([nx,ny])
    x,y = dx*(np.arange(1,nx)-nx/2),dy*(np.arange(1,ny)-ny/2)
    mask = _polygon_grid_mask(plate,x,y)
    cx,cy = (a[mask]*.001 for a in np.meshgrid(x,y))
    kx,ky = k*np.cos(theta),k*np.sin(theta)
    shape = np.sinc(kx*dx*.001/(2*np.pi))**2*np.sinc(ky*dy*.001/(2*np.pi))**2
    weight = 1j*k*shape*np.sqrt(1.e-7*dk/np.repeat(count,count))
    out = np.empty((len(k),len(cx)),np.complex64)
    for i in range(0,len(k),512):
        r = slice(i,i+512)
        phase = kx[r,None]*cx + ky[r,None]*cy
        out[r] = weight[r,None]*np.exp(-1j*phase)
    return out


def _reaction(basis, decay, reflect, bottom, top):
    """Sum repeated reflections by solving for even and odd face currents.

    For complete Fourier bases each channel reduces to two geometric
    series with denominators 1 ± reflect*exp(-k*height). Use real inner
    products because these are the spectra on half of the Fourier plane.
    """
    a = (basis.conj().T @ basis).real.astype(float)
    cross = (basis.conj().T @ (decay[:,None]*basis)).real.astype(float)
    result = np.zeros((bottom.shape[1],)*2)
    for sign in (-1,1):
        gram = a - sign*reflect*cross
        root = np.linalg.cholesky((gram+gram.T)/2)
        fields = solve_triangular(root,bottom+sign*top,lower=True)
        result += (.5*reflect)*(fields.T @ fields)
    return result


def yoke_response(profiles, slices, grid, bounds, order, g, mesh):
    """Inductance from the finite faces with through-foil source depth."""
    k, _, starts, counts, _ = grid
    lo,hi = g.plate_z_mm[0][1]*.001,g.plate_z_mm[1][0]*.001
    reflect = (g.mu_r-1)/(g.mu_r+1)
    basis = _face_basis(g,grid,mesh)
    bottom = np.empty((basis.shape[1],slices[-1].stop))
    top = np.empty_like(bottom)
    nodes,w = np.polynomial.legendre.leggauss(12)
    p = np.polynomial.legendre.legvander(nodes,order-1)*np.sqrt(2*np.arange(order)+1)
    for (_,(_,current)),sl,(a,b) in zip(profiles,slices,bounds):
        z = .5*((b+a)+nodes*(b-a))
        for distance,target in ((z-lo,bottom),(hi-z,top)):
            depth = np.exp(-np.outer(k[starts],distance)) @ (p*(w/2)[:,None])
            for i,values in enumerate(depth.T):
                weights = np.repeat(values,counts).astype(np.float32)
                first = sl.start + i*current.shape[1]
                target[:,first:first+current.shape[1]] = (
                    basis.T @ (weights[:,None]*current.conj())).real
    return _reaction(basis,np.exp(-k*(hi-lo)).astype(np.float32),reflect,bottom,top)
