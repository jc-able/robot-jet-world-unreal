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
U=uh.build_unfold_hop(E,'R',**eval(sys.argv[1])); i=U['info']; cb=U['bridged']; tg=U['target']
a=np.diff(cb[:,2],2)/fj.DT**2/fj.G
P=cr.Poser(U,E.C)
for k0 in (i['k_sq'], i['k_lo'], i['k_td'], i['k_to']):
    print('around', k0, [(k, round(float(a[k-1]),2), round(float((cb[k,2]-tg[k,2])*100),2), round(cr.low_of(P,k,('RWHEEL_L','RWHEEL_R','FWHEEL_L','FWHEEL_R','FOOT_L','FOOT_R'),4)*100,1)) for k in range(k0-3,k0+4)])
print('ik def', i['ik_deficit_cm_max'], 'sole_td', i['sole_td_cm'])
