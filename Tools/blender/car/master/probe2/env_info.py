import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, master_core as mc
t0=time.time()
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
print('env', round(time.time()-t0,1))
C=E.C
print('groups', [(g, C.gnames[C.gpar[C.gi[g]]] if C.gpar[C.gi[g]]>=0 else None) for g in C.gnames])
print('MEET', C.MEET)
print('v', E.v, 'nrun', E.nrun, 'ff', E.ff, 'car', {k:v for k,v in E.car.items() if k!='under_pts'})
print('lim_rot', {k: round(v,2) for k,v in E.lim_rot.items()})
print('lim_vert', {k: round(v,3) for k,v in E.lim_vert.items()})
# run centroid z over the cycle
zs=[]
for k in range(E.nrun):
    Gt,Gq=E.run_pose(k); zs.append(E.centroid(Gt,Gq,*E.Prob,C.pidx_stage[43])[2]*fj.H)
print('run cen z', np.round(zs[::4],3).tolist())
print('foot_flat', E.run.foot_flat)
