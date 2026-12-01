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
import fold_jump as fj, clip_rules_car as cr
from master_core import DT
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
side = sys.argv[2]; iters = int(sys.argv[3]); target = 0.95
Ls = E.effort(11.0, 11.0)[0]; boost = np.ones(len(Ls)); off = None
for it in range(iters):
    clip = fj.build_fold(E, side, boost=boost.copy(), off_start=off); i = clip['info']; off = i['robot_end_off_m']
    r = cr.step_series(E, clip, max(i['k_td'], 1), clip['n'] - 1)
    P = cr.Poser(clip, C); sc = cr.steps_check(E, P, clip['bridged'], max(i['k_td'], 1), clip['n'] - 1)
    kw = int(np.argmax(r))
    print(it, 'worst', round(float(r.max()), 2), 'k', kw, 'L', round(float(clip['L'][kw]), 2), 'rot', sc['rot_worst'], 'vert', sc['vert_worst'], 'n', clip['n'], 'k_to', i['k_to'], 'meets', [m[2] for m in i['meets_k']], 'tjl', round(i['t_join_leg'] / DT), flush=True)
    k_fs = int(math.floor(i['t_fs'] / DT))
    for k in range(max(k_fs + 1, 1), clip['n']):
        if r[k] > target:
            La, Lb = clip['L'][k - 1], clip['L'][k]
            if np.isnan(La) or np.isnan(Lb):
                continue
            m = (Ls > min(La, Lb) - 0.25) & (Ls <= max(La, Lb) + 0.25)
            boost[m] *= min((r[k] / target) ** 0.7, 1.3)
