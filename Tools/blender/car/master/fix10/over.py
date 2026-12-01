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
import fold_jump as fj, clip_rules_car as cr
from master_core import DT
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
kw = {}
for a in sys.argv[3:]:
    k, v = a.split('='); kw[k] = float(v)
it_ = int(kw.pop('iters', 0)); clip = fj.build_fold_tuned(E, sys.argv[2], iters=it_, target=0.95, **kw) if it_ else fj.build_fold(E, sys.argv[2], **kw); i = clip['info']
P = cr.Poser(clip, C); sc = cr.steps_check(E, P, clip['bridged'], max(i['k_td'], 1), clip['n'] - 1)
print('windows', {k: {a: round((b - i['t_to']) / DT) for a, b in v.items()} for k, v in i['limb_windows'].items()}, 'k_to', i['k_to'], 'meets', [m[2] for m in i['meets_k']])
over = sorted(sc['over'], key=lambda x: -x[3]) if False else None
import collections
d = collections.defaultdict(float)
for (k, g, kind, a) in cr.steps_check.__globals__['steps_check'](E, P, clip['bridged'], max(i['k_td'], 1), clip['n'] - 1)['over_all']:
    d[(k, g, kind)] = a
print(sc['n_over'], sorted(d.items(), key=lambda x: -x[1])[:25])
