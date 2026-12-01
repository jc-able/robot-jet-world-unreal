import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, itertools, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
side=sys.argv[1]; base=eval(sys.argv[2]); grid=eval(sys.argv[3])
keys=list(grid)
for vals in itertools.product(*[grid[k] for k in keys]):
    kw=dict(base); kw.update(zip(keys,vals))
    F=fj.build_fold(E, side, **kw); R=cr.check(E,F,'fold',comp=False)
    i=F['info']; r=cr.step_series(E,F,max(i['k_td'],1),F['n']-1)
    k1=i['k_to']+30
    print(dict(zip(keys,vals)), 'fail', R['summary']['failed'], 'F11', R['F11']['rot_worst']['ratio'], R['F11']['vert_worst']['ratio'], 'early(<k_to+30)', round(r[:k1].max(),3), 'at', int(r[:k1].argmax()), 'late', round(r[k1:].max(),3), 'knee', R['TUCK']['knee_flex_deg_at_0p2s'], 'sole', R['SOLE']['sole_min_after_toeoff_cm'], flush=True)
