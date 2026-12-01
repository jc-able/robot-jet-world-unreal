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
import car_build as cb, master_core as mc, clip_rules_car as cr
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
P = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
B = cb.FoldBuilder(E, P); clip = cb.build_fold(B, passes=4)
meta = cb.fold_meta(clip, E)
t0 = time.time()
R = cr.check(cb.clip_dict(clip, meta), E.CG, E.run, comp='comp' in sys.argv)
print('check s', round(time.time()-t0,1))
for k in ['F1','F2','F3','F4','F5','F6','F7','F8','F9','F10','F11','SLIDE','COMP']:
    if k in R:
        d = {kk: vv for kk, vv in R[k].items() if kk not in ('tyres','stances','rows','fails','series')}
        print(k, json.dumps(d, default=float)[:600])
print('F4 tyres', {w: (t['contact_key'], t['n_off'], t['approach_vz_max']) for w, t in R['F4']['tyres'].items()})
print('F10', [(d['side'], d['k0'], d['k1'], d['drift_cm']) for d in R['F10']['stances']])
print('swaps', [(s['old'], s['new'], s['step_norm_cm']) for s in R['swaps']])
json.dump(R, open(f'{RJ_ROOT}/SourceArt/car/master/work/try_rules.json','w'), default=float)
