"""Axisymmetric copper benchmark for the PM_FWX_01 ring stack. Python 3.10+.
Developer tool outside AEDT. Install numpy and scipy, then redirect stdout
to reference.json using UTF-8. Both controls are solved on the same
120 mm domains as the previous RZ study (nr=240, nz=24).
No AEDT or Studio needed. This program prints results and writes no files.

This independent reference omits all vias, leads and dielectric effects.
Cases are air only and a hypothetical closed annular lossless core (mu_r=3000).
It solves a linear eddy-current problem in a finite box,
without displacement current. It does not predict the ER-core assembly.
SI units internally, complex peak phasors exp(+i omega t), same positive phi
orientation for all currents. Top-to-bottom layer numbering starts at L01.
References for the ideas:
  D. Meeker https://www.femm.info/doku/doku.php?id=axisymmetricformulation
  Puskarczyk and Jez https://www.comsol.com/paper/download/199493/puskarczyk_paper.pdf
The quadrilateral implementation, dimensional choices and tests here are original.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key] = '1'

import json
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

MU = 4e-7*np.pi
SIG = 44130128.1
RI, RO, T, PITCH = 4.475e-3, 9.525e-3, 70e-6, 197e-6
# Seven independent group EMFs. P has five series rings. S has two
# series turns of three paralleled rings each. Each triplet has a
# common voltage. The two series turns can have different voltages.
GROUP = np.array([5,0,6,1,5,2,6,3,5,4,6])
C = np.eye(7)[GROUP]
B = np.array([[1.,0.]]*5 + [[0.,1.]]*2)

def extend(a, b, h0, growth):
    """Monotonically graded mesh nodes, excluding a, including b."""
    length = abs(b-a)
    n = int(np.ceil(np.log1p(length*(growth-1)/h0)/np.log(growth)))
    h = growth**np.arange(n)
    return a+(b-a)*np.cumsum(h)/np.sum(h)

def mesh(nr, nz, gap, box, growth, pot):
    x = np.linspace(0.,1.,nr+1)
    # Symmetric clustering at both rims. Only radial grading depends on nr.
    rf = RI+(RO-RI)*(.20*x+.40*(1-np.cos(np.pi*x)))
    h = rf[1]-RI
    r = np.r_[extend(RI,0,h,growth)[::-1],rf,extend(RO,box,h,growth)]
    z = []
    for k in range(11):
        a = (k-5)*PITCH - T/2
        z.extend(np.linspace(a,a+T,nz,endpoint=False))
        if k < 10:
            z.extend(np.linspace(a+T,a+PITCH,gap,endpoint=False))
    z.append(a+T)
    zh = extend(z[-1],box,12.e-6,growth)
    z = np.r_[-zh[::-1],z,zh]
    if pot:
        # Conform to the post, inner/outer wall and plate surfaces.
        # Dimensions are for an idealized pot, NOT the actual ER return.
        r = np.r_[extend(.004,0,40e-6,growth)[::-1],
                  extend(RI,.004,h,growth)[::-1],rf,extend(RO,.0101,h,growth),
                  extend(.0101,.0116,35e-6,growth),extend(.0116,box,65e-6,growth)]
        tail = np.r_[extend(.00102,.0016,12.e-6,growth),
                     extend(.0016,.0036,38e-6,growth),extend(.0036,box,65e-6,growth)]
        z = np.r_[-tail[::-1],z[abs(z)<.001020001],tail]
    if min(np.diff(z))<=0 or min(np.diff(r))<=0:
        raise ArithmeticError('Invalid mesh spacing')
    return r,z

def forms(x, radial=False, select=None):
    """Element mass and stiffness integrals. Edge nodes have zero flux.
    Radial basis functions are linear in r² and weighted by 1/r.
    Axial basis functions are linear in z with unit weight.
    """
    n = len(x)
    idx = np.arange(n-1) if select is None else np.flatnonzero(select)
    a, b = x[idx], x[idx+1]
    u, w = np.polynomial.legendre.leggauss(5)
    p = a[:,None]+(b-a)[:,None]*(1+u)/2
    weight = (b-a)[:,None]*w/2
    if radial:
        shape = (p*p-a[:,None]**2)/(b*b-a*a)[:,None]
        deriv = 2*p/(b*b-a*a)[:,None]
        weight /= p
    else:
        shape = (p-a[:,None])/(b-a)[:,None]
        deriv = 1/(b-a)[:,None] + 0*p
    def assemble(f,g):
        loc = np.stack((f,g),axis=-1)
        val = np.einsum('eia,eib,ei->eab',loc,loc,weight)
        ids = idx[:,None]+np.arange(2)
        i = np.broadcast_to(ids[:,:,None],val.shape)
        j = np.broadcast_to(ids[:,None,:],val.shape)
        return sp.coo_matrix((val.ravel(),(i.ravel(),j.ravel())),
                             shape=(n,n)).tocsr()[1:-1,1:-1]
    return assemble(1-shape,shape),assemble(-deriv,deriv)

def solve(nr=80, nz=6, gap=4, box_mm=60., growth=1.25, hz=500000., pot=False):
    """Solve both unit peak port drives together. Report four drives.

    u = r A_phi, v = group voltage / (2 pi).
    Within layer k, J_phi = sigma (v_g - j omega u) / r.
    Magnetic weak form for zero-boundary test function w:
       integral grad(w).grad(u)/(mu_r r) dr dz = mu0 integral w J_phi dr dz.
    Group constraints integrate signed J_phi over dr dz (no 2 pi r).
    Copper heat integrates |J_phi|^2/(2 sigma) over 2 pi r dr dz.
    """
    r,z = mesh(nr,nz,gap,box_mm*.001,growth,pot)
    mr,kr = forms(r,True)
    mz,kz = forms(z)
    rc,zc = (r[1:]+r[:-1])/2,(z[1:]+z[:-1])/2
    mc = forms(r,True,(rc>RI)&(rc<RO))[0]
    layers = [forms(z,False,abs(zc-(5-k)*PITCH)<T/2)[0] for k in range(11)]
    mc_z = sum(layers)
    stiff = sp.kron(kr,mz,format='csc') + sp.kron(mr,kz,format='csc')
    if pot:
        # Modify the inverse permeability element by element on the ferrite.
        wall = (rc<.004) | ((rc>.0101)&(rc<.0116))
        plates = (abs(zc)>.0016)&(abs(zc)<.0036)
        for rr,zz in [(wall,abs(zc)<.0016),(rc<.0116,plates)]:
            rm,rk = forms(r,True,rr)
            zm,zk = forms(z,False,zz)
            block = sp.kron(rk,zm,format='csc')+sp.kron(rm,zk,format='csc')
            stiff = stiff + (1/3000.-1)*block
    mass = sp.kron(mc,mc_z,format='csc')
    jw = 2j*np.pi*hz
    # Integrate each nodal basis over each foil with the 1/r weight.
    q = np.column_stack([np.kron(mc@np.ones(len(r)-2),m@np.ones(len(z)-2))
                        for m in layers])
    drives = q@C
    mat = (stiff + (jw*MU*SIG)*mass).astype(complex)
    lu = splu(mat.tocsc(),permc_spec='MMD_AT_PLUS_A')
    basis = lu.solve((MU*SIG*drives).astype(complex))
    # The closed high-permeability return leads to large nearly cancelling
    # voltages. Refine each solution once with a wider residual if available.
    if pot:
        high = mat.astype(np.clongdouble)
        for j in range(basis.shape[1]):
            x = basis[:,j].astype(np.clongdouble)
            rhs = (MU*SIG*drives[:,j]).astype(np.clongdouble)
            x += lu.solve((rhs-high@x).astype(complex))
            basis[:,j] = x
        del high
    del lu
    # Enforce the group totals using a small admittance matrix.
    areas = q.sum(axis=0)
    y = SIG*(areas[:,None]*C-jw*q.T@basis)
    if pot:
        # Compute the loop admittance by integrating E rather than
        # subtracting high-Q terms after the spatial integration.
        for k in range(11):
            idx = q[:,k]>0
            y[k] = SIG*(q[idx,k]@(C[k]-jw*basis[idx]))
    v = np.linalg.solve(C.T@y,B)
    currents = y@v
    Z = 2*np.pi*(B.T@v)
    u = (basis@v).reshape(len(r)-2,len(z)-2,2)
    del basis
    # Both port basis fields solve the same linear PDE. Combine complex
    # amplitudes before squaring to retain per-foil cross terms.
    names = ("P","S","OPP","Q")
    drives = np.array([[1,0,1,1],[0,1,-2.5,2.5j]])
    loss = np.zeros((11,len(names)))
    depth = np.zeros_like(loss)
    # Independent predictions on the same radial/depth sampling grid as 09.
    # Interpolate u in r^2,z, then evaluate J at the true sample radius.
    from scipy.interpolate import RegularGridInterpolator
    edges = RI + (RO-RI)*.5*(1.-np.cos(np.pi*np.arange(49)/48))
    mid = (edges[1:]+edges[:-1])/2
    rc_pts = np.repeat(mid,6)
    weights_uW = (1.e6*np.pi/SIG*T/6*mid*np.diff(edges))[:,None,None]
    sample = np.zeros_like(loss)
    sample_depth = np.zeros_like(loss)
    gram = np.zeros((2,2),complex)
    icheck = np.zeros((11,2),complex)
    for k,m in enumerate(layers):
        # Evaluate the integrals in the copper using the FE mass matrices.
        rows = np.flatnonzero(mc.diagonal())
        cols = np.flatnonzero(m.diagonal())
        mrk, mzk = mc[rows,:][:,rows], m[cols,:][:,cols]
        weights = sp.kron(mrk,mzk,format='csr')
        e = v[GROUP[k]]-jw*u[rows][:,cols]
        interp = RegularGridInterpolator((r[1:-1][rows]**2, z[1:-1][cols]), e)
        z_pts = (5-k)*PITCH + T*((np.arange(6)+.5)/6-.5)
        points = np.c_[rc_pts**2, np.tile(z_pts,48)]
        js = ((SIG/rc_pts[:,None])*(interp(points)@drives)).reshape(48,6,len(names))
        sample[k] = np.sum(weights_uW*abs(js)**2,axis=(0,1))
        fluct = js-js.mean(axis=1,keepdims=True)
        sample_depth[k] = np.sum(weights_uW*abs(fluct)**2,axis=(0,1))
        axial_average = np.einsum('rzi,z->ri', e, mzk@np.ones(len(cols)))/T
        d = (e-axial_average[:,None,:]).reshape(-1,2)@drives
        e = e.reshape(-1,2)
        gram += np.pi*SIG*(e.conj().T@(weights@e))
        icheck[k] = SIG*(weights@e).sum(axis=0)
        e = e@drives
        loss[k] = np.pi*SIG*np.real((e.conj()*(weights@e)).sum(axis=0))
        depth[k] = np.pi*SIG*np.real((d.conj()*(weights@d)).sum(axis=0))
    balance = np.max(abs(C.T@icheck-B))
    reciprocity = np.max(abs(Z-Z.T))/np.max(abs(Z))
    # Gram contains the time-averaged powers for unit PEAK drive, hence 1/2.
    power_error = np.max(abs(gram-(Z+Z.conj().T)/4))/np.max(abs(gram))
    # Absolute balance and reciprocity are tight. For the pot X/R is
    # about 20,000 so extracting R as a voltage difference is sensitive
    # to roundoff. Reject more than 0.01% maximum normalized discrepancy.
    if power_error>1e-4 or max(balance,reciprocity,np.max(abs(currents-icheck)))>1e-7:
        raise ArithmeticError('Current, reciprocity or energy test failed')
    if np.max(abs(loss-loss[::-1]))/np.max(loss)>1.e-6:
        raise ArithmeticError('Mirror symmetry test failed')
    # Use field-integrated heat, after the independent voltage check.
    rac = 1e3*(gram+gram.conj().T).real
    if hz == 0:
        r0 = 2*np.pi/(SIG*T*np.log(RO/RI))
        np.testing.assert_allclose(rac,1e3*r0*np.diag([5.,2/3]),rtol=1e-8,atol=1e-10)
    cases = {}
    for i,name in enumerate(names):
        amps = icheck@drives[:,i]
        amps[abs(amps)<1.e-10] = 0j
        heat = 1000*loss[:,i]
        expect = (drives[:,i].conj()@rac@drives[:,i]).real/2
        np.testing.assert_allclose(heat.sum(),expect,rtol=1e-5)
        np.testing.assert_allclose(C.T@amps,B@drives[:,i],atol=1e-7)
        cases[name] = dict(
            currents=np.c_[amps.real,amps.imag].tolist(),
            sampled_uW=sample[:,i].tolist(),sample_depth_uW=sample_depth[:,i].tolist(),
            foil_mW=heat.tolist(),depth_uW=(1e6*depth[:,i]).tolist(),
            total_mW=heat.sum(),primary_mW=heat[1::2].sum(),secondary_mW=heat[0::2].sum())
    return dict(R_mohm=rac.tolist(),X_mohm=(1e3*Z.imag).tolist(),
                quads=(len(r)-1)*(len(z)-1),cases=cases)


def generate():
    solve(40,2,2,hz=0.)
    data = dict(frequency_hz=500000,conductivity_S_m=SIG,
                temperature_C=100,box_mm=120,foil_thickness_um=70,
                pitch_um=197,inner_radius_mm=4.475,outer_radius_mm=9.525)
    for core in ["air","closed"]:
        data[core] = solve(240,24,12,120.,1.10,pot=(core=="closed"))
    return data


if __name__=="__main__":
    print(json.dumps(generate(),indent=2,sort_keys=True,allow_nan=False))
