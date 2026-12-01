import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np, math
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import car_build as cb, master_core as mc
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = E.C; CG = E.CG
for w, g in E.wheel_g.items():
    tw = [math.degrees(mc.q_twist_angle(CG.Gq[s, g], E.axle[w])) for s in range(0, len(C.grid), 16)]
    print(w, 'twist deg over lab (every 2 frames):', np.round(tw, 1).tolist()[::2])
    parts = [C.pnames[j]+':'+str(C.stage[j]) for j in C.pidx_group[w] if C.stage[j]==32]
    print('   car parts', parts)
