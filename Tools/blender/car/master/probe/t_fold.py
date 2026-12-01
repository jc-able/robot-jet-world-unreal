import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj
t0=time.time()
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
print('env', round(time.time()-t0,1), 's car', {k: v for k, v in E.car.items() if k != 'under_pts'})
print('demand total keys', E.effort_tab[1].sum())
t0=time.time()
c = fj.build_fold(E, 'L')
inf = c['info']
print('fold', round(time.time()-t0,1), 's n', c['n'])
print(json.dumps({k: v for k, v in inf.items() if k not in ('ta','params')}, default=float, indent=0)[:3000])
