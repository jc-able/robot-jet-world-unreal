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
C=E.C
for L in (11.0, 15.0, 20.0, 30.0):
    Gt,Gq,*_=E.lab_pose(L)
    print('lab',L, {g: round(mc.q_angle_deg(Gq[C.gi[g]], np.array([1.,0,0,0])),1) for g in ('THIGH_L','THIGH_R','SHIN_L','SHIN_R','FOOT_L','UPPERARM_L','UPPERARM_R','FOREARM_L','HAND_L')})
for ka in (28, 40, 74, 86):
    Gt,Gq=E.run_pose(ka)
    print('run',ka, {g: round(mc.q_angle_deg(Gq[C.gi[g]], np.array([1.,0,0,0])),1) for g in ('THIGH_L','THIGH_R','SHIN_L','SHIN_R','FOOT_L','UPPERARM_L','UPPERARM_R','FOREARM_L','HAND_L')})
    Gl,Ql,*_=E.lab_pose(15.0)
    print('   vs lab15', {g: round(mc.q_angle_deg(Gq[C.gi[g]], Ql[C.gi[g]]),1) for g in ('THIGH_L','THIGH_R','SHIN_L','SHIN_R','FOOT_L','UPPERARM_L','UPPERARM_R','FOREARM_L','HAND_L')})
print('--- swing vs twist')
def sw(ka, L, g, child):
    Gt,Gq=E.run_pose(ka); Gl,Ql,*_=E.lab_pose(L); gi=C.gi[g]; ci=C.gi[child]
    a=mc.m_from_q(Gq[gi])@ (Gt[ci]/np.linalg.norm(Gt[ci])); b=mc.m_from_q(Ql[gi])@(Gl[ci]/np.linalg.norm(Gl[ci]))
    return round(float(np.degrees(np.arccos(np.clip(a@b,-1,1)))),1), round(mc.q_angle_deg(Gq[gi],Ql[gi]),1)
for ka in (28,74):
    for g,c in (('THIGH_L','SHIN_L'),('SHIN_L','FOOT_L'),('THIGH_R','SHIN_R'),('SHIN_R','FOOT_R'),('UPPERARM_L','FOREARM_L'),('FOREARM_L','HAND_L'),('UPPERARM_R','FOREARM_R'),('FOREARM_R','HAND_R')):
        print(ka, g, 'bone swing / total', sw(ka, 15.0, g, c))
