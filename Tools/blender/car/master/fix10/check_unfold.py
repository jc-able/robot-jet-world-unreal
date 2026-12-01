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
import fold_jump as fj, clip_rules_car as cr, unfold_hop as uh
from master_core import G
t0 = time.time()
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
mode, side = sys.argv[2], sys.argv[3]; kw = {}
for a in sys.argv[4:]:
    k, v = a.split('='); kw[k] = float(v) * (G if k == 'a_up' else 1)
if mode == 'rise':
    clip = fj.search_unfold(E, side, **kw)
elif mode == 'rise1':
    clip = fj.build_unfold(E, side, **kw)
else:
    clip = uh.build_unfold_tuned(E, side, iters=int(kw.pop('iters', 8)), target=0.95, **kw)
print('built', round(time.time() - t0, 1), {k: v for k, v in clip['info'].items() if k in ('params', 't_strike', 'k_lo', 't_us', 't_r')}, flush=True)
R = cr.check(E, clip, 'unfold')
print('checked', round(time.time() - t0, 1))
for k, v in R.items():
    if isinstance(v, dict):
        vv = {a: b for a, b in v.items() if a not in ('over', 'over_all', 'fails', 'clusters', 'design', 'fails_all')}
        print(k, json.dumps(vv, default=str)[:700])
