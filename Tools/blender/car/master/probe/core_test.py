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
import master_core as mc
CG = mc.ChainGrid(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = CG.C
run = mc.Run(C); rig = mc.Rig(CG, run)
print('offset drift >1e-6', {g: round(v,4) for g, v in rig.offset_drift.items() if v > 1e-6})
X = np.array([1.0,0,0])
for g in ('SHIN_L','SHIN_R','FOOT_L','THIGH_L'):
    gi = C.gi[g]; q = run.Gq[:, gi]
    sw = [mc.q_angle_deg(mc.q_remove_twist(qq, X), np.array([1,0,0,0.])) for qq in q]
    print('A_Run', g, 'non-X swing max deg', round(max(sw),2), 'X angle range', np.round(np.degrees([min(mc.hinge_angle(qq) for qq in q), max(mc.hinge_angle(qq) for qq in q)]),1))
    qa = CG.Gq[:, gi]
    sw = [mc.q_angle_deg(mc.q_remove_twist(qq, X), np.array([1,0,0,0.])) for qq in qa[::8]]
    print('  lab', g, 'non-X swing max deg', round(max(sw),2))
print('static parts', CG.static.sum(), 'of', C.NP)
