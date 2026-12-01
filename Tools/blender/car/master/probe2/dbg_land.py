import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np, itertools
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, unfold_hop as uh
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
grid=eval(sys.argv[1]); keys=list(grid)
for vals in itertools.product(*[grid[k] for k in keys]):
    kw=dict(zip(keys,vals)); U=uh.build_unfold_hop(E,'R',**kw); i=U['info']
    print(kw, 'land peak', round(i['land_peak_ground_g'],2), 'impact', round(i['land_impact_g'],2), 'Fmin', round(i['land_F_min_g'],2), 'ikdef', i['ik_deficit_cm_max'], 'vz_land', round(i['vz_land'],2), 'kick', round(i['push_peak_ground_g'],2), flush=True)
