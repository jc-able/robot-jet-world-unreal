import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os, json
sys.dont_write_bytecode = True
FD = f'{RJ_ROOT}/Tools/blender/car/p1_fold'; sys.path.insert(0, FD)
import numpy as np, fold_core as fc
from stage_geom import StageGeom
rig = fc.Rig(); SG = StageGeom(rig)
meta = json.load(open('pd/master_p1_measured.json'))
for name in ('W_L', 'W_R'):
    s = [x for x in meta['segments'] if x['name'] == name][0]; ev = s['events']; fs = ev['fold_start']
    d = np.load(f'pd/samples_{name}_measured.npz', allow_pickle=True); t = d['times']; n = len(t)
    Ms = [{g: d['W'][i, j] for j, g in enumerate(rig.order)} for i in range(n)]
    iv = {k: tuple(v) for k, v in s['intervals'].items()}; i_k = int(round(ev['car_key'] * 120))
    vis = lambda tt: [x for x, (a, z) in iv.items() if a - 1e-9 <= tt < z - 1e-9]
    def hw(M, st, g):
        V, Winv = SG.sets[st][g]; A = M[g] if Winv is None else M[g] @ Winv; return V @ A[:3, :3].T + A[:3, 3]
    worst = []; 
    for i in range(1, i_k + 1):
        common = [x for x in vis(t[i]) if x in vis(t[i - 1])]
        m = 0; who = None
        for st in common:
            for g in SG.sets[st]:
                v = float(np.linalg.norm(hw(Ms[i], st, g) - hw(Ms[i - 1], st, g), axis=1).max())
                if v > m: m, who = v, f'{st}:{g}'
        worst.append((round(float(t[i]), 4), round((t[i] - fs) * 24, 2), round(m, 3), who))
    lim = meta['params']['v_c'] / 120 + 0.10
    bad = [w for w in worst if w[2] > lim]
    print(name, 'visible-vertex step limit', round(lim, 3), 'n keys over', len(bad), 'max', max(worst, key=lambda w: w[2]))
    print('  over:', bad[:14])
    # soles of W_R lead-in: which foot planted
    so = [(round(float(t[i]), 3), round(100 * min(float(hw(Ms[i], '43', 'FOOT_L')[:, 2].min()), 9), 1), round(100 * float(hw(Ms[i], '43', 'FOOT_R')[:, 2].min()), 1)) for i in range(0, 60, 6)]
    print('  soles L/R cm (t, L, R) 0..0.5 s:', so, 'events', {k: round(v, 4) for k, v in ev.items() if isinstance(v, float)})
