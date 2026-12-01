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
import fold_jump as fj, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
kw = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
side = sys.argv[2] if len(sys.argv) > 2 else 'L'
comp = '--nocomp' not in sys.argv
t0=time.time(); F = (fj.build_fold_tuned if '--tune' in sys.argv else fj.build_fold)(E, side, **kw) if '--tune' not in sys.argv else fj.build_fold_tuned(E, side, iters=20, target=0.95, **kw); print('fb', F['info'].get('f11_feedback')); print('build', round(time.time()-t0,1), 'n', F['n'], 'k_to', F['info']['k_to'], 'meets', F['meets_k'], 'tj', round(F['info']['t_join_leg'],3), round(F['info']['t_join_arm'],3))
t0=time.time(); R = cr.check(E, F, 'fold', comp=comp); print('check', round(time.time()-t0,1))
print('SUMMARY', R['summary'])
for k in ('TUCK','DONE','NUMBERS','GROUND','SOLE'):
    print(k, {a:b for a,b in R[k].items() if a not in ('design',)})
f=R['F11']; print('F11', f['rot_worst'], f['vert_worst'], f['n_over']); print(' over', f['over'][:40])
if comp:
    c=R['COMP']; print('COMP', c['n_fail'], [(x['k'],x['stage'],x['groups'],x['added_cm']) for x in c['fails']])
