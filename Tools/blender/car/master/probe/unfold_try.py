import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import car_build as cb, car_unfold as cu, clip_rules_car as cr
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
P = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
t0 = time.time(); U = cu.UnfoldBuilder(E, P); clip = cu.build_unfold(U, passes=3, verbose=True)
print('build', round(time.time()-t0,1), 'n', clip.n, 'stances', U.stances, 'k_apex', U.k_apex, 'k_11', U.k_11, 'meets', [(a,b,round(t,3)) for a,b,t in U.meet_times()])
meta = cu.unfold_meta(clip, E)
R = cr.check(cb.clip_dict(clip, meta), E.CG, E.run, comp=False)
for k in ['F1','F2','F3','F4','F5','F6','F8','F9','F10','F11']:
    d = {kk: vv for kk, vv in R[k].items() if kk not in ('tyres','stances','rows','fails','series','vert_limit_per_group_cm','game_rows_before_lock')}
    print(k, json.dumps(d, default=float)[:400])
print('F10', [(d['side'], d['k0'], d['k1'], d['drift_cm']) for d in R['F10']['stances']])
