"""Independent annular controls for X01/X02, experiments 06 through 08.

Developer tool only. Requires Python 3, NumPy and SciPy in a repository checkout.
Run python generate_mesh_reference.py > ref.json to regenerate the control data.
Use --check to verify the launcher's constants and a further 32-element refinement.
Import generate() to compute both cases with convergence and self-consistency tests.
The ring cross sections and z offsets match the winding region of each PCB.
The ideal closed core has no vias, leads, exits or dielectric current. Resolve
the two parallel paths of each S turn at equal voltage in this ideal fixture,
then freeze the resulting peak currents in all three Maxwell controls.
"""
import json
from pathlib import Path
import runpy
import sys

# This module sets the BLAS thread limits before importing NumPy/SciPy.
_common = runpy.run_path(str(Path(__file__).resolve().parents[1]
                             / "validation_11_15" / "reference_fem.py"))
extend, forms = _common["extend"], _common["forms"]
MU0, SIGMA = _common["MU"], _common["SIG"]
RI, RO, T, PITCH = (_common[k] for k in ("RI", "RO", "T", "PITCH"))

import numpy as np
from scipy.sparse import kron
from scipy.sparse.linalg import splu

# P has four series rings. S has two series turns with two parallel rings each.
SLOTS = {"X01": [1,2,3,4,5,6,7,8], "X02": [1,2,3,4,8,9,10,11]}
GROUP = np.array([0,1,2,3,4,5,4,5])
C = np.eye(6)[GROUP]
B = np.array([[1.,0.]]*4 + [[0.,1.]]*2)
OPP = np.array([1., -2.])


def mesh(code, n):
    """Conforming grid with clustered copper rims, lengths in m."""
    growth = 1. + 2.4/n
    x = np.linspace(0., 1., 10*n+1)
    rf = RI + (RO-RI)*(.20*x + .40*(1-np.cos(np.pi*x)))
    h = rf[1]-RI
    r = np.r_[extend(.004,0,40e-6,growth)[::-1],
              extend(RI,.004,h,growth)[::-1],rf,extend(RO,.0101,h,growth),
              extend(.0101,.0116,35e-6,growth),extend(.0116,.120,65e-6,growth)]
    slots = SLOTS[code]
    centers = ((slots[-1]+1)/2-np.array(slots))*PITCH
    top = centers[0]+T/2
    axial = []
    for i,z0 in enumerate(centers[::-1]-T/2):
        axial.extend(np.linspace(z0,z0+T,n,endpoint=False))
        if i < 7:
            next_z = centers[-2-i]-T/2
            slices = int(round((next_z-z0-T)/(PITCH-T)*n/2))
            axial.extend(np.linspace(z0+T,next_z,slices,endpoint=False))
    tail = np.r_[extend(top,.0016,12e-6,growth),
                 extend(.0016,.0036,38e-6,growth),extend(.0036,.120,65e-6,growth)]
    z = np.r_[-tail[::-1],axial,top,tail]
    if min(np.diff(z))<=0 or min(np.diff(r))<=0:
        raise ArithmeticError("Invalid mesh spacing")
    return r,z,centers


def solve(code, n, hz=500000):
    """Use u = r A_phi and v = group voltage/(2 pi). All phasors are peak.
    In each foil, J_phi = sigma (v_g - j omega u)/r. The current integral
    uses the r-z section. Heat includes the full 2 pi r revolution.
    """
    r,z,centers = mesh(code,n)
    mr,kr = forms(r,True)
    mz,kz = forms(z)
    rc,zc = (r[1:]+r[:-1])/2,(z[1:]+z[:-1])/2
    mc = forms(r,True,(rc>RI)&(rc<RO))[0]
    layers = [forms(z,False,abs(zc-center)<T/2)[0] for center in centers]
    stiff = kron(kr,mz,format="csc") + kron(mr,kz,format="csc")
    # Inverse permeability on the post, annular outer wall, and yokes.
    wall = (rc<.004) | ((rc>.0101)&(rc<.0116))
    plates = (abs(zc)>.0016)&(abs(zc)<.0036)
    for rr,zz in [(wall,abs(zc)<.0016),(rc<.0116,plates)]:
        rm,rk = forms(r,True,rr)
        zm,zk = forms(z,False,zz)
        stiff += (1/3000.-1)*(kron(rk,zm,format="csc")+kron(rm,zk,format="csc"))
    jw = 2j*np.pi*hz
    # Columns of q integrate the nodal basis on each copper ring with 1/r weight.
    q = np.column_stack([np.kron(mc@np.ones(len(r)-2),m@np.ones(len(z)-2))
                         for m in layers])
    np.testing.assert_allclose(q.sum(axis=0), T*np.log(RO/RI),rtol=1e-10,atol=0)
    rhs = (MU0*SIGMA*(q@C)).astype(complex)
    mat = stiff + (jw*MU0*SIGMA)*kron(mc,sum(layers),format="csc")
    del stiff
    lu = splu(mat.tocsc(),permc_spec="MMD_AT_PLUS_A")
    basis = lu.solve(rhs)
    # Correct residuals before subtracting almost equal potentials.
    high = mat.astype(np.clongdouble)
    for j in range(basis.shape[1]):
        x = basis[:,j].astype(np.clongdouble)
        basis[:,j] = x + lu.solve((rhs[:,j]-high@x).astype(complex))
    del high,lu,rhs,mat
    # Schur complement for the six independent group voltages.
    y = np.zeros_like(C,dtype=complex)
    for k in range(8):
        idx = q[:,k]>0
        y[k] = SIGMA*(q[idx,k]@(C[k]-jw*basis[idx]))
    v = np.linalg.solve(C.T@y,B)
    currents = y@v
    Z = 2*np.pi*(B.T@v)
    u = (basis@v).reshape(len(r)-2,len(z)-2,2)
    gram = np.zeros((2,2),complex)
    check = np.zeros((8,2),complex)
    heat = []
    for k,m in enumerate(layers):
        rows = np.flatnonzero(mc.diagonal())
        cols = np.flatnonzero(m.diagonal())
        weights = kron(mc[rows,:][:,rows],m[cols,:][:,cols],format="csr")
        e = (v[GROUP[k]]-jw*u[rows][:,cols]).reshape(-1,2)
        gram += np.pi*SIGMA*(e.conj().T@(weights@e))
        check[k] = SIGMA*(weights@e).sum(axis=0)
        field = e@OPP
        heat.append(float(1000*np.pi*SIGMA*np.vdot(field,weights@field).real))
    np.testing.assert_allclose(C.T@check,B,atol=1e-7,rtol=0)
    np.testing.assert_allclose(check,currents,atol=1e-7,rtol=0)
    np.testing.assert_allclose(Z,Z.T,rtol=1e-7,atol=1e-10)
    np.testing.assert_allclose(gram,(Z+Z.conj().T)/4,atol=1e-6,rtol=1e-5)
    np.testing.assert_allclose(sum(heat),500*OPP@Z.real@OPP,rtol=1e-5)
    amps = check@OPP
    if hz==0:
        r0 = 2*np.pi/(SIGMA*T*np.log(RO/RI))
        np.testing.assert_allclose(Z,r0*np.diag([4.,1.]),rtol=1e-8,atol=1e-12)
        np.testing.assert_allclose(amps,[1.]*4+[-1.]*4,atol=1e-10)
    # Remove roundoff so the frozen net current constraints are exact.
    amps[:4] = 1
    amps[6:] = -2-amps[4:6]
    return dict(currents=np.c_[amps.real,amps.imag].tolist(),
                foil_mW=heat,total_mW=sum(heat))


def generate():
    """Check both controls and return the fine mesh data in physical stack order."""
    result = {}
    for name in SLOTS:
        solve(name,6,hz=0)
        coarse = solve(name,12)
        fine = solve(name,24)
        result[name] = fine
        dt = abs(coarse["total_mW"]/fine["total_mW"]-1)
        dh = max(abs(np.array(coarse["foil_mW"])/fine["foil_mW"]-1))
        di = max(np.linalg.norm(np.subtract(coarse["currents"],fine["currents"]),axis=1))
        print(f"{name} 12 vs 24 depth elements, total {dt:.4%}, max foil {dh:.4%}, "
              f"max current change {di:.6g} A",file=sys.stderr)
        if dt>.003 or dh>.01 or di>.002:
            raise ArithmeticError("Refine the independent mesh before freezing currents")
    return result


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: python generate_mesh_reference.py [--check]")
    result = generate()
    if sys.argv[1:]:
        launcher = Path(__file__).with_name("06_run_mesh_study.py")
        frozen = runpy.run_path(str(launcher))["REFERENCE"]
        for code, data in result.items():
            for key, values in data.items():
                np.testing.assert_allclose(values, frozen[code][key], rtol=1e-7, atol=1e-9)
            fine = solve(code,32)
            total = abs(data["total_mW"]/fine["total_mW"]-1)
            worst = max(abs(np.array(data["foil_mW"])/fine["foil_mW"]-1))
            print(f"{code} 24 vs 32 depth elements, total {total:.5%}, max foil {worst:.5%}")
            if max(total,worst)>=.01:
                raise ArithmeticError("Refinement change reached 1%")
        return
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
