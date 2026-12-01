import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, clip_rules_car as cr
t0 = time.time()
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
side = sys.argv[2]; kw = {}
for a in sys.argv[3:]:
    k, v = a.split('='); kw[k] = (float(v) if v.replace('.', '', 1).replace('-', '', 1).isdigit() else ('' if v == 'none' else v))
clip = fj.build_fold_tuned(E, side, iters=int(kw.pop('iters', 12)), target=0.95, **kw)
print('built', round(time.time() - t0, 1), flush=True)
R = cr.check(E, clip, 'fold')
print('checked', round(time.time() - t0, 1))
for k, v in R.items():
    if isinstance(v, dict):
        vv = {a: b for a, b in v.items() if a not in ('over', 'over_all', 'fails', 'clusters', 'design', 'fails_all')}
        print(k, json.dumps(vv, default=str)[:600])
if 'COMP' in R:
    for c in R['COMP']['clusters'][:20]: print('  C', c)
