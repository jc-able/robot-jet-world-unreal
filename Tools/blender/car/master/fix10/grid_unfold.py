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
import fold_jump as fj
from master_core import G
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
for zl in (1.6, 1.8, 2.0, 2.2):
    for ts in (0.5, 0.7, 0.9):
        c = fj.build_unfold(E, sys.argv[2], z_lo=zl, t_s=ts, a_up=1.5 * G); i = c['info']
        g = fj.min_ground(E, c, range(i['k_hold'], i['k_r'] + 1, 2))
        print(zl, ts, 'amax', round(i['a_max_g'], 2), 'amin', round(i['a_min_g'], 2), 'def', i['support_deficit_cm_max'], 'ground', round(g * 100, 1), 'T', round(i['t_r'] - i['t_us'], 3), flush=True)
