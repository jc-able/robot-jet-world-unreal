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
rig = fc.Rig()
meta = json.load(open('pd/master_p1_measured.json')); s = [x for x in meta['segments'] if x['name'] == 'W_L'][0]
d = np.load('pd/samples_W_L_measured.npz', allow_pickle=True); i = int(round(s['events']['fold_start'] * 120))
M = {g: d['W'][i, j] for j, g in enumerate(rig.order)}; R = rig.runW
out = {}
for g in rig.order:
    a = np.linalg.inv(M['TORSO']) @ M[g]; b = np.linalg.inv(R['TORSO']) @ R[g]
    out[g] = round(fc.ang_deg(a[:3, :3].T @ b[:3, :3]), 1)
print('key at fold_start vs f101 W (rotation relative to TORSO, deg):', out)
print('TORSO world pitch diff deg', round(fc.ang_deg(M['TORSO'][:3, :3].T @ R['TORSO'][:3, :3]), 1))
