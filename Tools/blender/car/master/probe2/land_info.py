import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, unfold_hop as uh
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
for kw in eval(sys.argv[1]):
    U=uh.build_unfold_hop(E,'R',**kw); i=U['info']
    print(kw, {k: round(float(i[k]),3) for k in ('land1_peak_ground_g','land2_peak_ground_g','land_impact_g','z1','vz1','z2','vz2','z_td','vz_land','push_peak_ground_g','ik_deficit_cm_max')})
