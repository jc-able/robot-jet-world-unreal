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
import fold_jump as fj, clip_rules_car as cr
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
for s in 'LR':
    td, to = E.ff[s]
    R = fj.build_run(E, td, 22, 'RUN'); P = cr.Poser(R, C)
    gF = C.gi['FOOT_' + s]; feet = np.array([j for j in C.pidx_stage[43] if C.pg[j] == gF])
    Vs = np.array([np.concatenate(P.verts(k, feet, 2)) for k in range(0, 22)]); mid = 10
    cand = np.where(Vs[mid, :, 2] < Vs[mid, :, 2].min() + 0.02)[0]
    d = np.linalg.norm(Vs[:, cand, :2] - Vs[0, cand, :2], axis=2).max(0)
    print(s, 'A_Run td', td, 'to', to, 'own strike-sole drift (rule measure) cm', round(float(d.min()) * 100, 2), 'z at td', round(float(Vs[0, cand, 2].min()) * 100, 2))
