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
import fold_jump as fj, master_core as mc, clip_rules_car as cr, chainlib as cl
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C
for side, sw in (('L','R'),('R','L')):
    F = fj.build_fold(E, side, T_b=0.3, L_knee_end=36.0); i=F['info']; P=cr.Poser(F,C); cb=F['bridged']
    out=[]
    for g in ('THIGH_'+sw,'SHIN_'+sw,'FOOT_'+sw):
        gi=C.gi[g]; idx=np.array([j for j in np.where(F['vis'][i['k_to']])[0] if C.pg[j]==gi])
        st=[]; ang=[]
        for k in range(i['k_to']-4, i['k_to']+28):
            a=np.concatenate(P.verts(k-1, idx, 4)); b=np.concatenate(P.verts(k, idx, 4))
            st.append(round(float(np.linalg.norm((b-a)-(cb[k]-cb[k-1]),axis=1).max()),3))
            Ra=P.groups(k-1)[0][gi]; Rb=P.groups(k)[0][gi]; ang.append(round(cl.rot_angle_deg(Ra,Rb),1))
        print(side, g, 'vert m/key', st); print('   rot', ang)
    print('lim foot', E.lim_vert['FOOT_L'], E.lim_rot['FOOT_L'], 'thigh', E.lim_vert['THIGH_L'], E.lim_rot['THIGH_L'])
