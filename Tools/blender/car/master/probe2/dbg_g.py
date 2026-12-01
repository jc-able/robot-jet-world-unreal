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
U=uh.build_unfold_hop(E,'R'); i=U['info']; print('k_td', i['k_td'], 'k_b0', i['k_b0'])
for k in list(range(140,166,3))+list(range(168,178,1)):
    idx=np.where(U['vis'][k])[0]; _,_,Rw,pw=E.world(U['Gt'][k],U['Gq'][k],U['Pt'][k],U['Pq'][k],U['Ps'][k],idx)
    lo=sorted(((float(v[:,2].min())*H, C.gnames[C.pg[j]]) for j,v in zip(idx, mc.verts_of(C,Rw,pw,idx,3))))[:2]
    print(k, [(round(a*100,1),g) for a,g in lo], 'thighL q-step', round(mc.q_angle_deg(U['Gq'][k-1,C.gi['THIGH_L']],U['Gq'][k,C.gi['THIGH_L']]),1))
