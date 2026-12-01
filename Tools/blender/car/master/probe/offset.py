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
import car_build as cb, master_core as mc
from master_core import H
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C=E.C
Gt11, Gq11, Pt, Pq, Ps = E.ref_lab(11.0); ia = C.pidx_stage[43]
def off(Gt, Gq):
    Rg, pg = mc.group_world(C, Gt, Gq); Rw, pw = mc.part_world(C, Rg, pg, Pt, Pq, Ps, ia)
    c = mc.centroid_of(C, Rw, pw, ia); hip = (pg[C.gi['THIGH_L']] + pg[C.gi['THIGH_R']])/2
    return np.round((c - hip)*H, 3)
Gtr, Gqr = E.ref_run(28)
print('A_Run toe-off', off(Gtr, Gqr), 'lab11', off(Gt11, Gq11))
legs = E.leg_set
for name, sel in [('torso', ['TORSO']), ('head', ['HEAD']), ('arms', [g for g in C.gnames if any(x in g for x in ('ARM','HAND','SHOULDER','FWHEEL'))]), ('hood/roof', ['HOOD','ROOF']), ('legs', [C.gnames[i] for i in legs])]:
    Gq = Gqr.copy(); Gt = Gtr.copy()
    for g in sel: Gq[C.gi[g]] = Gq11[C.gi[g]]
    print('A_Run with lab11', name, off(Gt, Gq))
for k in (0, 20, 40, 60, 80):
    print('A_Run key', k, off(*E.ref_run(k)))
