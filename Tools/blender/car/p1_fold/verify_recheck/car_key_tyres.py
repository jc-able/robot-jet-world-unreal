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
meta = json.load(open('pd/master_p1_measured.json')); s = [x for x in meta['segments'] if x['name'] == 'W_L'][0]
d = np.load('pd/samples_W_L_measured.npz', allow_pickle=True); i_k = int(round(s['events']['car_key'] * 120))
M = {g: d['W'][i_k, j] for j, g in enumerate(rig.order)}
tr = np.load(os.path.join(CC, 'blockout/chain/fitdata/tris_32.npz')); lab = json.load(open(os.path.join(CC, 'blockout/chain/labels_32.json')))
V, F, fp, names = tr['V'] * rig.S, tr['F'], tr['face_part'], [str(n) for n in tr['part_names']]
grp = np.array([lab.get(n, {}).get('group', '') for n in names])
allv = []
for g in rig.order:
    pids = np.where(grp == g)[0]
    vi = np.unique(F[np.isin(fp, pids)].ravel())
    A = M[g] @ np.linalg.inv(rig.stageW['32'][g]); W = V[vi] @ A[:3, :3].T + A[:3, 3]; allv.append(W)
    if 'WHEEL' in g: print(g, 'raw-vertex lowest cm', round(100 * W[:, 2].min(), 2), 'proxy disc', round(100 * rig.tyre(M, g)[2], 2))
allv = np.concatenate(allv); print('stage-32 lowest vertex cm', round(100 * allv[:, 2].min(), 2))
cw = json.load(open(os.path.join(CC, 'fit/car_wheels.json'))); print({k: {kk: v[kk] for kk in v if kk in ('radius', 'hub', 'center', 'width')} for k, v in cw.items() if isinstance(v, dict)})
# all tris_32 vertices placed by one rigid car transform (M[TORSO] @ inv(W32[TORSO])): is the chain car pose itself level on its tyres?
A = M['TORSO'] @ np.linalg.inv(rig.stageW['32']['TORSO']); Wr = V @ A[:3, :3].T + A[:3, 3]; print('rigid car mesh lowest cm', round(100 * Wr[:, 2].min(), 2))
print('--- faceting test')
for g in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R'):
    pids = np.where(grp == g)[0]; vi = np.unique(F[np.isin(fp, pids)].ravel())
    A = M[g] @ np.linalg.inv(rig.stageW['32'][g]); W = V[vi] @ A[:3, :3].T + A[:3, 3]
    hub = A[:3, :3] @ (np.array(cw[g]['hub']) * rig.S) + A[:3, 3]
    ax = A[:3, :3] @ np.array([1.0, 0, 0])
    rel = W - hub; radial = rel - np.outer(rel @ ax, ax); rr = np.linalg.norm(radial, axis=1)
    rmax = rr.max(); print(g, 'nverts', len(vi), 'hub z cm', round(100 * hub[2], 1), 'fit r cm', round(100 * cw[g]['radius'] * rig.S, 1), 'mesh rmax cm', round(100 * rmax, 1),
          'hub-rmax cm', round(100 * (hub[2] - rmax), 1), 'lowest vertex cm', round(100 * W[:, 2].min(), 1), 'n verts within 5% of rmax', int((rr > 0.95 * rmax).sum()))
