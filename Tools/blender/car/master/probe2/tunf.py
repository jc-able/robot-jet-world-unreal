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
import fold_jump as fj, clip_rules_car as cr, unfold_hop as uh
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
kw = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
side = sys.argv[2] if len(sys.argv) > 2 else 'R'
comp = '--nocomp' not in sys.argv
t0=time.time(); U = (uh.build_unfold_tuned if '--tune' in sys.argv else uh.build_unfold_hop)(E, side, **kw); i=U['info']
print('build', round(time.time()-t0,1), 'n', U['n'], {k: (round(v,3) if isinstance(v,float) else v) for k,v in i.items() if k not in ('params','warp','swap_steps_cm')})
R = cr.check(E, U, 'unfold', comp=comp)
print('SUMMARY', R['summary'])
for k in ('F1','F2','F3','SOLE','GROUND','NUMBERS'):
    print(k, {a:b for a,b in R[k].items()})
f=R['F11']; print('F11', f['rot_worst'], f['vert_worst'], f['n_over']); print(' over', f['over'][:20])
if comp: c=R['COMP']; print('COMP', c['n_fail'], [(x['k'],x['stage'],x['groups'],x['added_cm']) for x in c['fails']])
