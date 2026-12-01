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
import fold_jump as fj, master_core as mc
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C
for kw in eval(sys.argv[1]):
    F = fj.build_fold(E, 'R', **kw); i=F['info']; s='R'
    ks=range(i['k_to']-8, i['k_to']+3)
    def knee(k):
        R,p=mc.group_world(C,F['Gt'][k],F['Gq'][k]); a=p[C.gi['SHIN_'+s]]-p[C.gi['THIGH_'+s]]; b=p[C.gi['FOOT_'+s]]-p[C.gi['SHIN_'+s]]
        return round(float(np.degrees(np.arccos(a@b/np.linalg.norm(a)/np.linalg.norm(b)))),1)
    print(kw); print(' knee', [knee(k) for k in ks]); print(' thighstep', [round(mc.q_angle_deg(F['Gq'][k-1,C.gi['THIGH_R']],F['Gq'][k,C.gi['THIGH_R']]),1) for k in ks])
    print(' torso z', [round(float(F['Gt'][k,E.iT,2]*fj.H+F['root'][k,2]),3) for k in ks])
