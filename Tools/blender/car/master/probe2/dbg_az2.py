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
import fold_jump as fj, unfold_hop as uh
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
for kw in eval(sys.argv[1]):
    U=uh.build_unfold_hop(E,'R',**kw); i=U['info']; cb=U['bridged']; a=np.diff(cb[:i['k_to']+2,2],2)/fj.DT**2/fj.G
    bad=[(k+1, round(float(x),2)) for k,x in enumerate(a) if x < -1.05 or x > 6.5]
    print(kw, 'squat', round(i['squat_m'],3), 'kick peak ground', round(i['push_peak_ground_g'],2), 'kick f0', round(i['kick_impact_g'],2), 'land peak', round(i['land_peak_ground_g'],2), 'Fmin', round(i['land_F_min_g'],2), 'bad az', bad[:8])
