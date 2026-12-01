import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# the chain's OWN literal detachments at lab times L (stage sets as the lab shows them), aggregated
import sys, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, clip_rules_car as cr
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
Ls = [float(x) for x in np.arange(12, 94.01, float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)]
lab = fj.new_clip(E, len(Ls), 'lab')
for j, L in enumerate(Ls):
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(L)
    lab['Gt'][j] = Gt; lab['Gq'][j] = E.strip_spin(Gq); lab['Pt'][j] = Pt; lab['Pq'][j] = Pq; lab['Ps'][j] = Ps
    i = int(round((L - C.grid[0]) / C.step)); lab['vis'][j] = C.vis_lab[i]
P = cr.Poser(lab, C)
g = cr.comp_gate(P, E.CG, list(range(len(Ls))))
agg = {}
for f in g['fails_all']:
    kk = (f['stage'], tuple(f['groups']), tuple(f['parts'][:3]))
    a = agg.setdefault(kk, [0, 0, 99, 0]); a[0] += 1; a[1] = max(a[1], f['excess_cm']); a[2] = min(a[2], Ls[f['k']]); a[3] = max(a[3], Ls[f['k']])
for kk, a in sorted(agg.items(), key=lambda x: -x[1][1]):
    print('  CHAIN', kk, 'n', a[0], 'worst', a[1], 'L', a[2], '-', a[3])
