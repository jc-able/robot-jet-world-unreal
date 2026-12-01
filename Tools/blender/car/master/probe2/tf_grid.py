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
import fold_jump as fj, unfold_hop as uh, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
for tf in eval(sys.argv[1]):
    U=uh.build_unfold_tuned(E,'R',iters=12,T_f=tf); i=U['info']; R=cr.check(E,U,'unfold',comp=False)
    print(tf, 'F11', i['f11_feedback']['kept'], 'kick', round(i['push_peak_ground_g'],2), 'land', round(i['land_peak_ground_g'],2), 'Fmin', round(i['land_F_min_g'],2), 'vz_land', round(i['vz_land'],2), 'fail', R['summary']['failed'], 'F3', R['F3']['az_min_g'], R['F3']['az_max_g'], flush=True)
