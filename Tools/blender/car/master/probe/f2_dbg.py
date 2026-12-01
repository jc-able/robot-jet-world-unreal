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
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = E.C
B = cb.FoldBuilder(E, {}); clip = cb.build_fold(B, passes=2)
Gt, Gq = E.ref_run(80)
for g in C.gnames:
    i = C.gi[g]; da = mc.q_angle_deg(Gq[i], clip.Gq[0, i]); dt = np.abs(Gt[i]-clip.Gt[0, i]).max()*4.891
    if da > 0.01 or dt > 1e-4: print(g, round(float(da),3), 'deg', round(dt*100,3), 'cm')
