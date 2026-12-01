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
for kw in eval(sys.argv[1]):
    U=uh.build_unfold_hop(E,'R',**kw); i=U['info']; r=cr.step_series(E,U,1,i['k_to']+2)
    k0=i['k_b0']-10
    print(kw, 'k_b0', i['k_b0'], 'k_td', i['k_td'], 'k_to1', i['k_to1'], 'k_td2', i['k_td2'], 'max late', round(r[k0:].max(),3), 'at', k0+int(r[k0:].argmax()), 'early', round(r[:k0].max(),3))
    print('  late>1:', [(k, round(float(r[k]),2)) for k in range(k0, len(r)) if r[k] > 1.0][:30])
