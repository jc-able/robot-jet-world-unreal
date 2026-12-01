import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, master_core as mc, chainlib as cl
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
P = dict(fj.FOLD_DEFAULT); tq = fj.tuck_pose(E, P)
for Lj in (59.0, 94.0):
    Gt, Gq, *_ = E.lab_pose(Lj); G2 = Gq.copy()
    for g, q in tq.items(): G2[C.gi[g]] = q
    Ra, _ = mc.group_world(C, Gt, G2); Rb, _ = mc.group_world(C, Gt, Gq)
    print(Lj, {g: round(cl.rot_angle_deg(Ra[C.gi[g]], Rb[C.gi[g]]), 1) for g in tq}, 'lim', {g: round(E.lim_rot[g], 1) for g in tq})
