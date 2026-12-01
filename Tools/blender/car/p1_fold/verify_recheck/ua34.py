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
rig = fc.Rig(); CC = fc.CC
tr = np.load(os.path.join(CC, 'blockout/chain/fitdata/tris_34.npz')); lab = json.load(open(os.path.join(CC, 'blockout/chain/labels_34.json')))
V, F, fp, names = tr['V'] * rig.S, tr['F'], tr['face_part'], [str(n) for n in tr['part_names']]
W34, W32 = rig.stageW['34'], rig.stageW['32']
for g in ('UPPERARM_L', 'HAND_R', 'HOOD'):
    D = W32[g] @ np.linalg.inv(W34[g]); ang = fc.ang_deg(D[:3, :3])
    # relative to TORSO too
    Dt = np.linalg.inv(W32['TORSO']) @ W32[g] @ np.linalg.inv(np.linalg.inv(W34['TORSO']) @ W34[g]); angt = fc.ang_deg(Dt[:3, :3])
    pids = [i for i, n in enumerate(names) if lab.get(n, {}).get('group') == g]
    vi = np.unique(F[np.isin(fp, pids)].ravel()); P = V[vi]
    piv34 = W34[g][:3, :3] @ rig.pivot[g] + W34[g][:3, 3]
    print(g, 'world rot 34->32 deg', round(ang, 1), '| rel TORSO', round(angt, 1), '| parts', [names[i] for i in pids][:6],
          '| part dist from group pivot (m) max', round(float(np.linalg.norm(P - piv34, axis=1).max()), 2),
          '| z at 34 pose (chain, m) min', round(float(P[:, 2].min()), 2), '| z after W32*inv(W34) min', round(float((P @ D[:3, :3].T + D[:3, 3])[:, 2].min()), 2))
