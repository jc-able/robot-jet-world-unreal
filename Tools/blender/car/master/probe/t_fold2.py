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
import fold_jump as fj
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
for ns, dz in [(22,0.22),(24,0.25),(24,0.18),(26,0.25),(28,0.25)]:
    c = fj.build_fold(E, 'L', n_s=ns, dz_push=dz)
    i = c['info']; p = i['push']
    print(ns, dz, 'F_min', round(p['F_min'],1), 'peak g', round(p['F_peak_g'],2), 'avg g', round(p['avg_g'],2), 'vz_to', round(p['vz_to'],2), 'z_to', round(p['z_to'],2), 'Tair', round(i['T_air'],3), 'ikdef', i['ik_deficit_cm_max'], 'defs', np.round(np.array(i.get('ik_defs', [])) * 100, 0).tolist())
