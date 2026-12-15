"""Current Galerkin model for slotted, contacted copper with finite thickness.

Each planar transport, contact-transfer or closed current is expanded in
orthonormal polynomials through the thickness. The annular magnetic problem
couples the angular averages of these same currents. The remaining harmonics
use the free-space kernel and a transverse yoke response. The plated
model resolves the finite yoke footprint for matched ungapped cores.
All components share one impedance solve.
"""
from functools import lru_cache
import numpy as np
from scipy import linalg, sparse

from planar_magnetics_field import (_field_matrix, _spacer_inductances, _MU0,
                                    _factor_context)
from planar_magnetics_sheet_field import (_polar_grid, _spectrum, _bond_grams,
    _condense, _ZONES, HorseshoeSolution)
from planar_magnetics_sheet_mesh import sheet_basis, sheet_pitch_mm, contact_fractions
from planar_magnetics_barrels import barrel_network
from planar_magnetics_return import window_edges, return_source
from planar_magnetics_toolkit import CoilPlacement, Derived, via_cluster_offsets


def _depth(x, order):
    """Normalized Legendre basis for depth 0..1, in bottom-to-top order."""
    return np.polynomial.legendre.legvander(2*x-1, order-1)*np.sqrt(2*np.arange(order)+1)


def _depth_kernel(k, a, b, order):
    """Average exp(-k|z-z'|) weighted by the two polynomial profiles."""
    nodes, weights = np.polynomial.legendre.leggauss(12)
    x, w = (1+nodes)/2, weights/2
    t = a[1]-a[0]
    if a == b:
        # Integrate over the two triangles separately; the diagonal has a cusp.
        s = x[:, None]
        low = (1-s)*x
        corr = np.einsum('ijk,ijl,j->ikl', _depth(low+s, order), _depth(low, order), w)
        corr = (corr+corr.swapaxes(1,2)) * ((1-x)*w)[:, None, None]
        return np.einsum('ij,jkl->ikl', np.exp(-np.outer(k*t,x)), corr)
    gap = a[0]-b[1]
    if gap < -1e-12:
        raise ValueError("Expected non-overlapping sheets, upper first.")
    upper = np.exp(-np.outer(k*t, x)) @ (_depth(x, order)*w[:,None])
    lower = np.exp(-np.outer(k*(b[1]-b[0]), x)) @ (_depth(1-x, order)*w[:,None])
    return np.exp(-gap*k)[:,None,None]*upper[:,:,None]*lower[:,None,:]


def _plane_images(k, a, b, order, g):
    """Return the kernel for nonzero reflections between high-mu planes."""
    lo = g.plate_z_mm[0][1]*.001
    hi = g.plate_z_mm[1][0]*.001
    height = hi-lo
    reflect = (g.mu_r-1)/(g.mu_r+1)
    # Use the sum of two geometric series of images above and below.
    nodes, weights = np.polynomial.legendre.leggauss(12)
    x, w = (1+nodes)/2, weights/2
    # All board layers share one copper thickness.
    p = np.exp(-np.outer(k*(a[1]-a[0]),x)) @ (_depth(x,order)*w[:,None])
    q = p * ((-1.)**np.arange(order))[None,:]
    def pair(distance,u,v,coefficient):
        return u[:,:,None]*v[:,None,:]*(coefficient*np.exp(-k*distance))[:,None,None]
    second = reflect**2
    return (pair(a[0]+b[0]-2*lo,p,p,reflect)
           +pair(2*hi-a[1]-b[1],q,q,reflect)
           +pair(2*height+b[0]-a[1],q,p,second)
           +pair(2*height+a[0]-b[1],p,q,second))/(1-second*np.exp(-2*k*height))[:,None,None]


def _angular_inductance(profiles, slices, grid, bounds, order,g,closed):
    """Real inner products on each Fourier shell, reused for every depth mode."""
    k, _, start, count, _ = grid
    size = slices[-1].stop
    matrix = np.empty((size, size))
    cache = {}
    for i, (key_a, a) in enumerate(profiles):
        for j, (key_b, b) in enumerate(profiles[:i+1]):
            key = (key_a, key_b)
            if key not in cache:
                cache[key] = np.array([
                    sum((u[m:m+n].conj().T @ v[m:m+n]).real for u,v in zip(a,b))
                    for m,n in zip(start,count)])
            # The kernels take (upper j, lower i). This block has rows on
            # lower i and columns on upper j, so the two depth axes enter
            # in reverse order. Odd depth moments change sign on reversal.
            weights = _depth_kernel(k[start], bounds[j], bounds[i], order)
            block = np.tensordot(weights, cache[key], axes=(0,0)).transpose(1,2,0,3)
            if closed is not None:
                # Reflect only divergence-free loops. An open pad-to-pad sheet
                # current has no physical image without its vertical return path.
                images = _plane_images(k[start], bounds[j], bounds[i], order, g)
                ca, cb = (closed[i], closed[j]) if isinstance(closed, list) else (closed, closed)
                block[:,ca:,:,cb:] += np.tensordot(
                    images,cache[key][:,ca:,cb:],axes=(0,0)).transpose(1,2,0,3)
            block = block.reshape(order*a[0].shape[1],-1)
            matrix[slices[i],slices[j]] = block
            matrix[slices[j],slices[i]] = block.T
    return .5*(matrix+matrix.T)


def _radial(coords, jx, jy, edges, pitch, chi, plated=False):
    """Azimuthal mean integrated in radial cells. All dimensions here in m.

    Complete the missing angular span of each contacted trace at the outer
    rim for plated vias, or with the log-radius reference for Coupled foil.
    A closed planar loop has zero integral and transport exactly one turn.
    """
    x, y = np.meshgrid(coords*.001, coords*.001)
    radial = np.zeros((len(edges)-1,jx.shape[-1]))
    for data, bx, by, proj in ((jx,x+pitch/2,y,y), (jy,x,y+pitch/2,-x)):
        r2 = bx*bx + by*by
        radius = np.sqrt(r2)
        active = (radius >= edges[0]-pitch) & (radius > 0) & np.any(data, axis=-1)
        values = data[active]*(chi*proj[active]/r2[active]*pitch**2/(2*np.pi))[:,None]
        # Integrate the bond cell over each concentric bin by projecting
        # its square onto the local radial direction.
        half = pitch/2
        rad = radius[active]
        a,b = abs(bx[active])*half/rad,abs(by[active])*half/rad
        outer, inner = np.maximum(a, b), np.minimum(a, b)
        def cdf(t):
            c = np.minimum(abs(t),outer+inner)
            p = np.where(c < outer-inner, .5+c/(2*outer),
                         1-(outer+inner-c)**2/(8*outer*np.maximum(inner,1.e-20)))
            return np.where(t>0,p,1-p)
        for i,(lo,hi) in enumerate(zip(edges, edges[1:])):
            # Carry the circulation of extended copper at the rim. This
            # retains its linkage to flux inside the annulus without
            # smearing its missing part uniformly over the entire foil.
            upper = cdf(hi-rad) if not plated or i+1 < len(radial) else 1.
            lower = cdf(lo-rad) if not plated or i else 0.
            radial[i] += (upper-lower) @ values
    correction = -radial.sum(axis=0)
    correction[0] += 1
    if plated:
        radial[-1] += correction
    else:
        radial += np.outer(np.diff(np.log(edges))/np.log(edges[-1]/edges[0]),correction)
    return radial


def _grid(g, mesh, order, core_mesh):
    """Window mesh aligned to all copper interfaces and dielectric spans."""
    ri,ro = g.foil_inner_mm,g.foil_outer_mm
    nr = 40 if mesh=="standard" else 64
    step = (ro-ri)/nr
    r = np.linspace(ri, ro, nr+1)
    def mesh_axis(edges, step):
        return np.unique(np.concatenate([np.linspace(a,b,max(1,int(np.ceil((b-a)/step)))+1)
                            for a,b in zip(edges,edges[1:])]))
    if core_mesh:
        x,y = window_edges(g, np.array([]),np.array([]))
        x = np.r_[x[0]*1000, r, x[-1]*1000]
        y = np.r_[y*1000,np.ravel(g.foil_z_mm)]
    else:
        # Mesh the whole axisymmetric core and air when the 3D cut is invalid.
        span = max(g.radial_breaks_mm)
        x = np.r_[np.linspace(0,4*span,65),g.radial_breaks_mm,r]
        y = np.r_[g.axial_breaks_mm, -4*span,4*span]
    x = np.unique(np.round(x,10))
    y = np.unique(np.round(y,10))
    x = mesh_axis(x,step*2) if core_mesh else x
    z = []
    for a,b in zip(y,y[1:]):
        # A pole gap or a joint plane can split a copper interval.
        thickness = next((hi-lo for lo,hi in g.foil_z_mm if lo <= (a+b)/2 <= hi), None)
        if thickness:
            count = max(1, int(np.ceil(4*order*(b-a)/thickness - 1.e-8)))
        else:
            count = max(2, int(np.ceil((b-a)/step)))
        z.extend(np.linspace(a,b,min(count,60),endpoint=False))
    return x*.001, np.r_[z,y[-1]]*.001


def _meridian(g, mesh, core_mesh, grid, radial, slices, order, copper_radius=0., box=None):
    """Project the magnetostatic coenergy via the same sources on both sides."""
    re, ze = grid
    r,z = (re[1:]+re[:-1])/2,(ze[1:]+ze[:-1])/2
    ir = np.flatnonzero((r*1000>g.foil_inner_mm)&(r*1000<g.foil_outer_mm))
    shape = len(r),len(z)
    mu = np.ones(shape) if core_mesh else g.permeability(r[:,None]*1000,z[None,:]*1000)
    matrix = _field_matrix(re,ze,mu,np.zeros(shape),0,window=bool(core_mesh)).real.copy().tocsc()
    size = slices[-1].stop
    blocks = []
    for (lo,hi),profile,sl in zip(g.foil_z_mm,radial,slices):
        iz = np.flatnonzero((1000*z>lo)&(1000*z<hi))
        # Integrate the normalized depth profiles over the FV cells.
        x = 2*(1000*ze[iz[0]:iz[-1]+2]-lo)/(hi-lo) - 1
        x[0], x[-1] = -1., 1.
        basis = np.stack([np.diff(np.polynomial.legendre.Legendre.basis(k).integ()(x))
                          *np.sqrt(2*k+1)/2 for k in range(order)],axis=1)
        block = np.einsum("ab,cd->acdb",profile,basis).reshape(len(ir)*len(iz),-1)
        rows = (ir[:,None]*len(z)+iz).ravel()
        blocks.append(sparse.coo_matrix((block.ravel(),(np.repeat(rows,block.shape[1]),
                       np.tile(np.arange(sl.start,sl.stop),len(rows)))),shape=(matrix.shape[0],size)))
    src = sum(blocks).tocsc()
    del blocks
    ports = [s.start for s in slices]
    if core_mesh:
        b,permeance = return_source(g,mesh,re,ze,copper_radius)
        mmf = np.zeros(size)
        mmf[ports] = 1
        src -= sparse.csc_matrix(b[:,None]) @ sparse.csc_matrix(mmf[None,:])
        # Ground one cell of the balanced Neumann problem.
        matrix[0,0] += matrix[0,0]
    lu = sparse.linalg.splu(matrix,permc_spec="MMD_AT_PLUS_A")
    gram = np.empty((size,size))
    for j in range(0,size,32):
        columns = slice(j,j+32)
        gram[:,columns] = 2*np.pi*(src.T@lu.solve(src[:,columns].toarray()))
    if core_mesh:
        gram[np.ix_(ports,ports)] += permeance
    # Changing the outer air boundary changes only the unit-At source.
    # Evaluate the exact rank-two coenergy difference without repeating
    # the large multiple-RHS solve. Keep standalone PCB ports in open air.
    delta = correction = None
    if box is not None:
        wall_b, _ = return_source(g,mesh,re,ze,copper_radius,box)
        delta = b-wall_b
        shift = lu.solve(delta)
        correction = 2*np.pi*(src.T @ shift + .5*(delta @ shift)*mmf)
    def spacers(currents, boundary=False):
        rhs = src @ currents
        if boundary and delta is not None:
            rhs += np.outer(delta,mmf @ currents)
        field = lu.solve(rhs.real) + 1j*lu.solve(rhs.imag)
        halo = slice(ir[0]-1,ir[-1]+2)
        return _spacer_inductances(re[ir[0]-1:ir[-1]+3], ze, _MU0*mu[halo],
            np.asarray(g.spacer_z_mm)*.001,field.reshape(*shape,-1)[halo],np.eye(len(slices)))
    return .5*(gram+gram.T), spacers, correction


def _return_primitives(air, z, r, theta, outer=None):
    """A_phi at the joint and the z integral of the scalar potential (mm).

    The meridian problem already supplies the mean flux through r <= outer.
    Beyond it the impressed current field vanishes. Restore the mean normal
    flux from the air solve on the part of each loop outside the annulus,
    retaining the boundary circulation carried by _radial. Work on each
    side of the rim separately to integrate the step at exactly r=outer.
    """
    from scipy.integrate import cumulative_trapezoid, trapezoid
    from scipy.interpolate import RegularGridInterpolator
    if outer is not None:
        r = np.unique(np.r_[r, outer])
    else:
        outer = r[-1]
    rim = np.searchsorted(r, outer)
    xx,yy = r[:,None]*np.cos(theta),r[:,None]*np.sin(theta)
    phi = air((z[:,None,None],yy[None,:,:],xx[None,:,:]))
    mean = trapezoid(phi, theta, axis=2)/(.5*np.pi)
    diff = phi - mean[:,:,None]
    flux = cumulative_trapezoid(diff[1]*r[:,None],r,axis=0,initial=0)
    ext = r[rim:]
    flux[rim:] += cumulative_trapezoid(mean[1,rim:]*ext,ext,initial=0)[:,None]
    azimuth = -flux/(r[:,None]*z[1])

    # The exterior part of an open path has no additional m=0
    # linkage in the meridian solve. Keep the full air gradient here,
    # matching the interior primitive continuously at the rim.
    diff[:,rim:] = phi[:,rim:] - mean[:,rim,None,None]
    integrated = cumulative_trapezoid(diff,z,axis=0,initial=0)
    return (RegularGridInterpolator((r,theta),azimuth),
            RegularGridInterpolator((z,r,theta),integrated))


def _return_harmonics(g, mesh, coords, pitch, layers, d, chirality, order, panels=(), cross=None, pins=None, pin_cross=None, box=None):
    """Non-axisymmetric vector potential of a unit magnetizing excitation.

    In the axial gauge A_z=0, B_z at the midplane fixes A_phi there.
    Integrate H_x and H_y to the depth of each current sample. Removing
    the angular mean leaves the m=0 window contribution to _meridian.
    """
    from planar_magnetics_air_return import _air_grid
    plated = bool(panels)
    air = _air_grid(g, mesh, coords[-1] if plated else 0., box)
    joint, ceiling = g.leg_z_mm[1]
    extent = max(ceiling, pins.wall if pins else ceiling) - joint
    z = air.grid[0][:np.searchsorted(air.grid[0],extent)+1]
    theta = np.linspace(0,np.pi/2,len(coords))
    r = np.linspace(g.pole_radius_mm, np.max(abs(coords))*np.sqrt(2),len(coords))
    at_mid, primitive = _return_primitives(air, z, r, theta, g.foil_outer_mm if plated else None)
    x,y = np.meshgrid(coords,coords)
    # Sample the scalar primitive at cell corners for centered differences
    # on the same staggered grid as the sheet bond currents.
    shift = pitch*500
    def polar(x,y):
        return (np.clip(np.hypot(x,y),r[0],r[-1]), np.arctan2(abs(y),abs(x)))
    rc,tc = polar(x+shift,y+shift)
    rx,tx = polar(x+shift,y)
    ry,ty = polar(x,y+shift)
    ax = -y/rx*at_mid((rx,tx))
    ay = x/ry*at_mid((ry,ty))
    pin_end = face_linkage = None
    if plated:
        from planar_magnetics_plating import Panel, ring_return, terminal_return
        radius = (d.via_drill_mm-d.via_plating_um*.001)/2
        wall_h = ring_return(panels, radius, pitch, chirality, joint, at_mid, primitive,
                             polar, order)
        face_linkage = terminal_return(panels, len(via_cluster_offsets(d)), radius, pitch,
                                       chirality, joint, at_mid, primitive, polar)
        if pins:
            pin_h = ring_return(pins.panels, pins.radius, pitch, chirality, joint,
                                at_mid, primitive, polar, order)
            ends = [Panel((cx, cy), (winding, True), pins.wall, pins.wall)
                    for winding, _, cx, cy, _ in pins.contacts]
            pin_end = ring_return(ends, pins.radius, pitch, chirality, joint, at_mid,
                                  primitive, polar, order).reshape(-1,3)
    result = []
    column = 0
    nodes, w = np.polynomial.legendre.leggauss(order)
    basis = {}
    for (rot,_),(lo,hi) in zip(layers,g.foil_z_mm):
        if rot not in basis:
            foil = CoilPlacement(0, "sheet", 1, rot, 0.)
            basis[rot] = sheet_basis(d, foil, pitch*1000, chirality=chirality, coupled=True, plated=plated)
            if plated:
                wx, wy = contact_fractions(d, rot, coords, pitch*1000, chirality)
                _, jx, jy = basis[rot]
                basis[rot] = coords, jx*wx[..., None], jy*wy[..., None]
        _, jx, jy = basis[rot]
        if plated:
            cross[:, column] += wall_h
            if pins:
                pin_cross[:, column] += pin_h
            column += order*jx.shape[-1]
        values = []
        for sample in (lo+hi)/2+nodes*(hi-lo)/2:
            potential = primitive((abs(sample-joint),rc,tc))
            bx = ax - (potential-np.roll(potential,1,axis=0))/(pitch*1000)
            by = ay + (potential-np.roll(potential,1,axis=1))/(pitch*1000)
            values.append(np.einsum('ij,ijk->k',bx,jx)+np.einsum('ij,ijk->k',by,jy))
        result.append((_depth((1+nodes)/2,order).T @ (w[:,None]*values)/2).ravel())
    return -chirality*_MU0*pitch**2*np.concatenate(result), pin_end, face_linkage

@lru_cache(maxsize=1)
def _operators(dimensions, layers, g, mesh, chirality, core_mesh, panels=(), lead_fixture=None):
    d = Derived(**dict(dimensions))
    # Start with the enriched sheet mesh to resolve rim and edge currents.
    # Refine XY, depth and the magnetic window together on the fine setting.
    pitch = sheet_pitch_mm(d, "standard")*.001 / (1.4 if mesh == "standard" else 1.8)
    order = 3 if mesh=="standard" else 4
    grid = _grid(g, mesh, order, core_mesh)
    re = grid[0]
    radial_edges = re[(re*1000>=g.foil_inner_mm-1e-9)&(re*1000<=g.foil_outer_mm+1e-9)]
    plated = bool(panels)
    shapes, traces = {}, {}
    profiles, grams, radial, slices = [], [], [], []
    offset = 0
    for rot,axis in layers:
        key = (rot,axis)
        if key not in shapes:
            foil = CoilPlacement(0,"sheet",1,rot,0.)
            coords,jx,jy = sheet_basis(d,foil,pitch*1000,chirality=chirality,coupled=True, plated=plated)
            if plated:
                from planar_magnetics_sheet_mesh import rim_injections
                traces[key] = rim_injections(d, rot, pitch*1000, chirality)
            if not shapes:
                polar = _polar_grid(coords,pitch)
            if plated:
                wx, wy = contact_fractions(d, rot, coords, pitch*1000, chirality)
                heat = _bond_grams(coords, jx*np.sqrt(wx)[..., None], jy*np.sqrt(wy)[..., None],
                                  pitch, axis, g.foil_outer_mm)
                jx, jy = jx*wx[..., None], jy*wy[..., None]
            else:
                heat = _bond_grams(coords, jx, jy, pitch, axis, g.foil_outer_mm)
            shapes[key] = (_spectrum(coords,jx,jy,pitch,polar),
                heat,
                _radial(coords,jx,jy,radial_edges,pitch,chirality,plated))
        spectrum, forms, profile = shapes[key]
        profiles.append((key,spectrum))
        grams.append(forms)
        radial.append(profile)
        end = offset+order*profile.shape[1]
        slices.append(slice(offset,end))
        offset = end
    bounds = [tuple(a) for a in np.asarray(g.foil_z_mm)*.001]
    plating = pin_fields = None
    if plated:
        from planar_magnetics_plating import magnetic_operators
        radius = (d.via_drill_mm - d.via_plating_um*.001)/2
        moments = tuple(traces[key] for key in layers)
        fields = magnetic_operators(panels, radius, profiles, slices, polar, bounds, order)
        plating = panels, moments, fields, None
        if lead_fixture is not None:
            pin_fields = magnetic_operators(lead_fixture.panels, lead_fixture.radius, profiles,
                                            slices, polar, bounds, order)
    closed = None if plated else 2*len(via_cluster_offsets(d))-1
    angular = _angular_inductance(profiles,slices,polar,bounds,order,g,closed)
    if plated:
        from planar_magnetics_yoke import yoke_response
        angular += yoke_response(profiles,slices,polar,bounds,order,g,mesh)
    del profiles, shapes
    box = None
    if core_mesh and lead_fixture and lead_fixture.half_widths:
        # The scalar solution uses odd symmetry about the core joint.
        # For an asymmetric fixture retain the open-air return.
        joint = g.leg_z_mm[1][0]
        if abs(lead_fixture.wall+lead_fixture.bottom-2*joint) < 1.e-9:
            box = (*lead_fixture.half_widths, lead_fixture.wall-joint)
    meridian, spacers, delta = _meridian(
        g, mesh, core_mesh, grid, radial, slices, order, coords[-1] if plated else 0., box)
    boundary_terms = None
    if core_mesh:
        args = (g, mesh, coords, pitch, layers, d, chirality, order, panels)
        if box:
            # The sheet and cylinder magnetic response to unit MMF must
            # use the same boundary as the meridian source.
            wall_fields = (*fields[:2],fields[2].copy())
            wall_h, pin_end, _ = _return_harmonics(
                *args, wall_fields[2], lead_fixture, pin_fields[2], box)
            h, _, face_linkage = _return_harmonics(*args, fields[2])
            boundary_terms = (delta + wall_h - h, (panels,moments,wall_fields,None))
        else:
            h, pin_end, face_linkage = _return_harmonics(
                *args, fields[2] if plated else None, lead_fixture,
                pin_fields[2] if pin_fields else None)
        if plated:
            plating = panels, moments, fields, face_linkage
        if pin_fields:
            pin_fields += (pin_end,)
        ports = [s.start for s in slices]
        angular[ports,:] += h
        angular[:,ports] += h[:,None]
    return meridian+angular,spacers,grams,slices,len(coords),order,plating,pin_fields,boundary_terms


def _axial_network(d, foils, meta, slices, top, planar, inductance, rho):
    transform,paths,lengths,owners,axial_l = barrel_network(d,foils,meta,slices,top)
    # This basis change is a permutation except for a few eliminated rim
    # currents. Keep every coefficient, but skip the zeros when transforming
    # the two dense field operators at each harmonic.
    transform = sparse.csr_matrix(transform)
    area = np.pi*meta["via_cyl_r"]**2
    if d.via_drill_mm is not None:
        wall = d.via_plating_um/1000
        area = np.pi*wall*(d.via_drill_mm-wall)
    via = lengths*rho*1000/area
    r = transform.T@planar@transform + paths.T@(via[:,None]*paths)
    l = transform.T@inductance@transform+axial_l

    def dissipation(ac):
        axial = paths@ac
        barrels = {}
        for owner in set(owners):
            selected = np.array([o==owner for o in owners])
            current = axial[selected]
            barrels[owner] = current.conj().T@(via[selected,None]*current)
        return barrels, None

    return transform, r, l, dissipation


def _solve(d, foils, meta, geometry, f_hz, rho, mesh, top, core_mesh, plated=False,
           lead_fixture=None, boundary=False):
    layers = tuple((foil.rot_deg,meta["axes_deg"][foil.winding]) for foil in foils)
    thickness = np.diff(geometry.foil_z_mm,axis=1).ravel()*.001
    panels = ()
    if plated:
        from planar_magnetics_plating import assemble, wall_panels
        panels = wall_panels(d, foils, meta, thickness[0]*1000, mesh)
    if boundary and not (top and plated and lead_fixture is not None):
        raise ValueError("The coupled lead solution requires top-fed plated vias and straight pins.")
    (inductance, spacers, grams, slices, nxy, order, plating,
     pin_fields, boundary_terms) = _operators(
        tuple(vars(d).items()), layers, geometry, mesh,
        1 if meta["chirality"]=="CW" else -1, core_mesh, panels, lead_fixture)
    if boundary and boundary_terms:
        delta, plating = boundary_terms
        ports = [s.start for s in slices]
        inductance = inductance.copy()
        inductance[ports,:] += delta
        inductance[:,ports] += delta[:,None]
    rates = rho/thickness
    planar = linalg.block_diag(*(np.kron(np.eye(order),rate*forms[:3].sum(axis=0))
                               for rate,forms in zip(rates,grams)))
    if boundary:
        transform, r, l, dissipation, pin_loss, pin_dc = assemble(
            d, foils, meta, slices, top, order, plating, planar, inductance, rho,
            boundary=(lead_fixture, pin_fields, f_hz))
    elif plated:
        transform, r, l, dissipation = assemble(
            d, foils, meta, slices, top, order, plating, planar, inductance, rho)
    else:
        transform, r, l, dissipation = _axial_network(
            d, foils, meta, slices, top, planar, inductance, rho)
    z = r + 2j*np.pi*f_hz*l
    n = len(foils)
    ports,loops = np.arange(n),np.arange(n,len(r))
    ac = _condense(z,ports,loops)
    dc_r = pin_dc if boundary else r
    dc_ac = _condense(dc_r,ports,loops).real
    dc_network = dc_r[:n]@dc_ac
    fixture_dc = pin_loss(dc_ac, dc=True) if boundary else None
    fixture = pin_loss(ac) if boundary else None
    response = transform@ac
    barrels, gaps = dissipation(ac)
    zones = {key:np.empty((n,n,n),complex) for key in _ZONES}
    dc = np.zeros(n)
    for i,(s,forms,rate) in enumerate(zip(slices,grams,rates)):
        unit = rate*forms[:3].sum(axis=0)
        dc[i] = 1/np.linalg.solve(unit, np.eye(len(unit))[0])[0]
        currents = response[s].reshape(order,-1,n)
        thermal = sum(c.conj().T@(rate*forms)@c for c in currents)
        for key,gram in zip(_ZONES,thermal):
            zones[key][i] = .5*(gram+gram.conj().T)
    total = sum(zones[key] for key in _ZONES[:3])
    impedance = z[:n] @ ac
    # Test Joule heat against the independently condensed terminal power.
    dissipative = .5*(impedance + impedance.conj().T)
    generated = total.sum(axis=0) + sum(barrels.values())
    if boundary:
        generated += sum(fixture.values())
    if not np.allclose(generated, dissipative,
                       atol=1.e-10, rtol=1.e-7):
        raise ArithmeticError("Coupled foil and barrel losses do not close at the ports.")
    return HorseshoeSolution(impedance, total, dc, (nxy, nxy), spacers(response,boundary),
                             zones, dc_network, barrels, gaps, fixture, fixture_dc)


def solve_coupled(d, foils, meta, geometry, f_hz, rho, mesh, *, top, core_mesh, plated=False, lead_fixture=None, boundary=False):
    """Solve at the requested frequency, reusing the geometry operators."""
    with _factor_context():
        return _solve(d, foils, meta, geometry, f_hz, rho, mesh, top, core_mesh, plated,
                      lead_fixture, boundary)
