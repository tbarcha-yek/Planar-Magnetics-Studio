"""Regenerate predictions with CPython 3 in the v7.24.0 Studio repo, outside AEDT."""
from pathlib import Path
import math
import sys
import csv
import runpy

def generate():
    import numpy as np
    src = Path(__file__).resolve().parent
    sys.path.insert(0, str(src.parents[1]))
    from benchmark_winding_field import load_design, TRANSFORMER
    import planar_magnetics_toolkit as pm
    from planar_magnetics_rlc import solve_rlc, sweep_rlc
    from planar_magnetics_rlc_caps import layer_network
    assert pm.__version__ == '7.24.0'
    out = src/'reference'
    out.mkdir(exist_ok=True)
    probes = runpy.run_path(str(src/'_cuts.py'))
    d = load_design(TRANSFORMER)
    field = pm.ac_resistance_matrix(d.geometry, d.plan, d.stack, 500000, 100,
        core=d.core, mat=d.material, solver='coupled', mesh='standard',
        gap_mm=d.gap_mm, t_adh_um=d.adhesive_um, include_top_feed=True)
    top = field['maxwell_top_board']
    full = layer_network(d.geometry, d.plan, d.stack, d.core,
                         gap_mm=d.gap_mm, t_adh_um=d.adhesive_um)
    pcb = dict(C_F=pm.layer_capacitance_matrix(d.geometry, d.plan, d.stack,
               core=d.core, core_net=False)['C_pF']*1e-12,
               tan_delta=full['tan_delta'],turn_offsets=full['turn_offsets'])
    targets = [('Device_OFF',field,None),('Device_ON',field,full),
               ('Top_OFF',top,None),('Top_ON',top,dict(full,tan_delta=0.0)),
               ('Top_lossy',top,full),('Top_PCB',top,pcb)]
    with (out/'studio.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['model','P1_board_mW','S1_mW','Cu_board_mW','S1_mean_mA','Pdie_mW',
                    'Zin_re_ohm','Zin_im_ohm','Zin_abs_ohm','first_peak_Hz_frozen'])
        for label,m,c in targets:
            assert tuple(m['branch']['layer_indices'])==tuple(range(11))
            r=solve_rlc(m,{'P1':math.sqrt(.5),'S1':0.},c,sections=4)
            peak=(sweep_rlc(m,'P1',c,np.geomspace(1e4,3e7,161),sections=4)['peaks_hz'][0]
                  if c is not None else 0)
            z=r['voltages']['P1']*math.sqrt(2)
            values=[r['windings'][n]['P_W']*1e3 for n in ('P1','S1')]
            values += [r['P_W']*1e3,abs(r['coil_currents']['S1'])*1e3,r['P_dielectric_W']*1e3,
                       z.real,z.imag,abs(z),peak]
            print(label,*values)
            w.writerow([label]+['%.11g'%x for x in values])
            with (out/(label+'_cuts.csv')).open('w',newline='') as ff:
                ff.write(probes['HEADER'])
                check=probes['_sample'](ff,lambda body,l,s,*args:r['segments_A'][l-1,s-1])
                assert abs(check-r['coil_currents']['S1'])<1e-12
if __name__=='__main__':
    generate()
