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
from master_core import H
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C=E.C
P = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
B = cb.FoldBuilder(E, P); clip = cb.build_fold(B, passes=4)
I = clip.info['infos']
for (s, k0, k1) in B.stances:
    d = [I[k].get('deficit_'+s, 0) for k in range(k0, k1+1)]
    hips = []
    for k in (k0, (k0+k1)//2, k1):
        Rg, pg = mc.group_world(C, clip.Gt[k], clip.Gq[k]); hips.append(np.round(pg[C.gi['THIGH_'+s]]*H + clip.root[k], 2).tolist())
    lk = [l for l in clip.info['locks'] if l['side']==s and l['k0']==k0][0]
    print(s, k0, k1, 'deficit max', round(max(d),3), 'at', k0+int(np.argmax(d)), 'lock', np.round(lk['pf'],2).tolist(), 'hip td/mid/lo', hips)
