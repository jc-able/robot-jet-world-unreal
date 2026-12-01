import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import car_build as cb, master_core as mc
from master_core import H, DT
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = E.C
B = cb.FoldBuilder(E, dict())
clip = cb.build_fold(B, passes=1)
for l in clip.info['locks']: print('lock', l['side'], l['k0'], l['k1'], np.round(l['pf'],3))
for k in list(range(0, 44, 4)) + [60, 80, 100, 110]:
    Rg, pg = mc.group_world(C, clip.Gt[k], clip.Gq[k])
    for s in 'LR':
        hip = pg[C.gi['THIGH_'+s]]*H + clip.root[k]; ank = pg[C.gi['FOOT_'+s]]*H + clip.root[k]
        Rr, pr = cb.run_world(E, 80+min(k,40), k*DT)
        print(k, s, 'hip', np.round(hip,2), 'ankle', np.round(ank,2), 'runankle', np.round(pr[C.gi['FOOT_'+s]],2), 'runhip', np.round(pr[C.gi['THIGH_'+s]],2), 'dist', round(np.linalg.norm(hip-ank),2))
