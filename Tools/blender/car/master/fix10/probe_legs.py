import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, math, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, master_core as mc, chainlib as cl
npz = sys.argv[1]
E = fj.Env(npz, f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
print('gnames', C.gnames); print('gpar', [C.gnames[p] if p >= 0 else None for p in C.gpar])
print('MEET', C.MEET, 'TK', C.TK)
def ang(R, a, b): return math.degrees(math.acos(np.clip(a @ b, -1, 1)))
for L in [11, 15, 20, 23, 26, 30, 35, 40, 43, 47, 50, 55, 59, 65, 70, 75, 80, 85, 90, 94]:
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(float(L))
    R, p = mc.group_world(C, Gt, Gq); iT = E.iT
    tp = math.degrees(math.atan2(-(R[iT] @ [0, 0, 1])[1], (R[iT] @ [0, 0, 1])[2]))
    row = f'L{L:3d} torso pitch fwd {tp:6.1f} '
    for s in 'LR':
        th = R[C.gi['THIGH_'+s]] @ (Gt[C.gi['SHIN_'+s]]/np.linalg.norm(Gt[C.gi['SHIN_'+s]]))
        sh = R[C.gi['SHIN_'+s]] @ (Gt[C.gi['FOOT_'+s]]/np.linalg.norm(Gt[C.gi['FOOT_'+s]]))
        thT = R[iT].T @ th
        ua = R[C.gi['UPPERARM_'+s]] @ (Gt[C.gi['FOREARM_'+s]]/np.linalg.norm(Gt[C.gi['FOREARM_'+s]]))
        fa = R[C.gi['FOREARM_'+s]] @ (Gt[C.gi['HAND_'+s]]/np.linalg.norm(Gt[C.gi['HAND_'+s]]))
        qrel = mc.q_from_m(R[iT].T @ R[C.gi['THIGH_'+s]])
        row += f'| {s} knee {ang(R,th,sh):5.1f} thighT {np.round(thT,2)} elbow {ang(R,ua,fa):5.1f} uaT {np.round(R[iT].T@ua,2)} footT {np.round((R[iT].T@(p[C.gi["FOOT_"+s]]-p[iT]))*fj.H,2)} '
    print(row)
