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
import fold_jump as fj, unfold_hop as uh, master_core as mc
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; H=fj.H
U=uh.build_unfold_hop(E,'R'); i=U['info']; gF=C.gi['FOOT_R']
feet=np.array([j for j in C.pidx_stage[43] if C.pg[j]==gF])
print('ikdef', i['ik_deficit_cm_max'])
for k in range(i['k_td']-2, i['k_to']+2, 2):
    _,_,Rw,pw=E.world(U['Gt'][k],U['Gq'][k],U['Pt'][k],U['Pq'][k],U['Ps'][k],feet); V=np.concatenate(mc.verts_of(C,Rw,pw,feet))*H+U['root'][k]
    R,p=mc.group_world(C,U['Gt'][k],U['Gq'][k])
    print(k, 'foot min z', round(float(V[:,2].min())*100,1), 'lowest y', round(float(V[np.argmin(V[:,2]),1]),3), 'ankle', np.round(p[gF]*H+U['root'][k],3))
# A_Run own
for ta in range(51, 77, 3):
    Gt,Gq=E.run_pose(ta); _,_,Rw,pw=E.world(Gt,Gq,*E.Prob,feet); V=np.concatenate(mc.verts_of(C,Rw,pw,feet))*H+[0,-E.v*ta/120,0]
    print('run', ta, round(float(V[:,2].min())*100,1), round(float(V[np.argmin(V[:,2]),1]),3))
