import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import chainlib as cl, master_core as mc
CG = mc.ChainGrid(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = CG.C
rig = json.load(open(mc.RIG_JSON)); PIV = {g: np.array(v) for g, v in rig['pivots'].items()}
print('pivots', {g: np.round(PIV[g],3).tolist() for g in ['TORSO','THIGH_L','SHIN_L','FOOT_L','RWHEEL_L','UPPERARM_L','FOREARM_L','HAND_L','SHOULDER_L','FWHEEL_L','HEAD']})
run = mc.Run(C)
def report(tag, Gt, Gq):
    R, p = mc.group_world(C, Gt, Gq)
    T = C.gi['TORSO']; RT = R[T]
    out = [tag]
    for g in ['THIGH_L','SHIN_L','FOOT_L','THIGH_R','SHIN_R','UPPERARM_L','FOREARM_L']:
        gi = C.gi[g]
        # direction of the group's local -Z axis (rest: down) in torso frame
        d = RT.T @ R[gi] @ np.array([0,0,-1.0])
        out.append(f'{g}:' + ','.join(f'{x:+.2f}' for x in d))
    tp = RT @ np.array([0,0,1.0])
    out.append('torsoUp:' + ','.join(f'{x:+.2f}' for x in tp))
    print(*out)
for k in [0, 7, 18, 28, 40, 53, 74, 86]:
    Gt, Gq = run.at(k); report(f'run{k:3d}', Gt, Gq)
for L in [11, 14, 18, 23, 30, 38, 43, 48, 52, 59, 73, 94]:
    Gt, Gq, Pt, Pq, Ps = CG.at(L); report(f'L{L:4.0f}', Gt, Gq)
# leg reach: hip to lowest sole point distance at run toe-off/touchdown
