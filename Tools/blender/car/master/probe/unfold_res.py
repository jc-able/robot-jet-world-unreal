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
import car_build as cb, car_unfold as cu, master_core as mc
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
for st in [(24,8,24,10,24), (28,6,28,8,24), (30,4,30,4,22), (26,10,26,14,22)]:
    for kS in (24, 36):
        U = cu.UnfoldBuilder(E, dict(st=st, k_S=kS)); clip = cu.build_unfold(U, passes=2)
        I = clip.info; dm = max(abs(I['infos'][k].get('deficit_R', 0)) for k in range(U.n_rise))
        print(st, kS, 'res', round(I['res'],4), 'amax', round(I['a'].max()/9.81,2), 'zS', round(I['zS'],3), 'rise s', round((U.k_apex-kS)/120,3), 'defR', round(dm,2))
