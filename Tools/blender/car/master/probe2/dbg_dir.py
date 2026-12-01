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
import fold_jump as fj, master_core as mc
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; iT=E.iT
def dirs(Gt,Gq):
    R,p=mc.group_world(C,Gt,Gq); out={}
    for s in 'LR':
        h=p[C.gi['THIGH_'+s]]; kn=p[C.gi['SHIN_'+s]]; an=p[C.gi['FOOT_'+s]]
        out[s]=(np.round(R[iT].T@(kn-h)*fj.H,2).tolist(), np.round(R[iT].T@(an-kn)*fj.H,2).tolist())
    return out
for ka in (28,74): print('run',ka, dirs(*E.run_pose(ka)))
for L in (11.,15.,25.): G=E.lab_pose(L); print('lab',L, dirs(G[0],G[1]))
