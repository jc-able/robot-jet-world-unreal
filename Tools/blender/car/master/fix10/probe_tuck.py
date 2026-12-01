import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, math, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, master_core as mc
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
def rep(Gt, Gq, lab):
    R, p = mc.group_world(C, Gt, Gq); iT = E.iT; out = lab
    for s in 'LR':
        th = R[C.gi['THIGH_'+s]] @ (Gt[C.gi['SHIN_'+s]]/np.linalg.norm(Gt[C.gi['SHIN_'+s]]))
        sh = R[C.gi['SHIN_'+s]] @ (Gt[C.gi['FOOT_'+s]]/np.linalg.norm(Gt[C.gi['FOOT_'+s]]))
        ua = R[C.gi['UPPERARM_'+s]] @ (Gt[C.gi['FOREARM_'+s]]/np.linalg.norm(Gt[C.gi['FOREARM_'+s]]))
        fa = R[C.gi['FOREARM_'+s]] @ (Gt[C.gi['HAND_'+s]]/np.linalg.norm(Gt[C.gi['HAND_'+s]]))
        out += f' | {s} knee {math.degrees(math.acos(np.clip(th@sh,-1,1))):5.1f} thT {np.round(R[iT].T@th,2)} elb {math.degrees(math.acos(np.clip(ua@fa,-1,1))):5.1f} uaT {np.round(R[iT].T@ua,2)} footT {np.round(R[iT].T@(p[C.gi["FOOT_"+s]]-p[iT])*fj.H,2)} handT {np.round(R[iT].T@(p[C.gi["HAND_"+s]]-p[iT])*fj.H,2)}'
    print(out)
Gt, Gq, Pt, Pq, Ps = E.lab_pose(11.0)
Gi = Gq.copy()
for g in C.gnames:
    if fj.is_limb(g): Gi[C.gi[g]] = [1, 0, 0, 0]
rep(Gt, Gi, 'identity')
Gr, Qr = E.run_pose(0.0); rep(Gr, Qr, 'run0    ')
for hf, kf in ((30, 105), (70, 110), (90, 120)):
    P = dict(fj.FOLD_DEFAULT, hip_flex=hf, knee_flex=kf)
    tq = fj.tuck_pose(E, P); G2 = Gq.copy()
    for g, q in tq.items(): G2[C.gi[g]] = q
    rep(Gt, G2, f'tuck {hf}/{kf}')
