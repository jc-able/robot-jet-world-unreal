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
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
comp = '--comp' in sys.argv
for which in sys.argv[1].split(','):
    t0 = time.time()
    if which.startswith('fold'):
        c = fj.build_fold(E, which[-1]); kind = 'fold'
    elif which == 'car':
        c = fj.build_carpose(E); kind = 'carpose'
        c['bridged'] = np.array([E.centroid(c['Gt'][k], c['Gq'][k], c['Pt'][k], c['Pq'][k], c['Ps'][k], E.C.pidx_stage[32]) * fj.H + c['root'][k] for k in range(c['n'])])
    else:
        c = fj.build_unfold(E, which[-1]); kind = 'unfold'
    R = cr.check(E, c, kind, comp=comp)
    print(which, round(time.time() - t0, 1), 's', R['summary'])
    for k, x in R.items():
        if isinstance(x, dict) and k != 'summary':
            print('  ', k, json.dumps({a: b for a, b in x.items() if a not in ('design', 'over', 'fails')}, default=float)[:400])
