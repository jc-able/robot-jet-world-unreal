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
import fold_jump as fj, master_core as mc, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
kw = eval(sys.argv[1]); side=sys.argv[2]
F = fj.build_fold(E, side, **kw); C=E.C; i=F['info']
print('k_td', i['k_td'], 'k_to', i['k_to'], 'ikdef', i['ik_deficit_cm_max'], [round(x*100,1) for x in i['ik_defs']])
for g in ('THIGH_'+side, 'SHIN_'+side, 'FOOT_'+side, 'TORSO'):
    gi=C.gi[g]; print(g, [round(mc.q_angle_deg(F['Gq'][k-1,gi],F['Gq'][k,gi]),1) for k in range(i['k_td']-2, i['k_to']+4)])
