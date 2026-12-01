"""jet_steps.py (lambo_p10, P61) - measure the jet's fold clip's own largest per-group steps (the "nothing pops" reference).

memgate run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python jet_steps.py -- <out.json> [f0 f1]
Read only (never saves). A_FoldLevel_L = film 522-545 at 120 fps (export_clips.py CLIPS). Per jet group, over consecutive
1/120 s keys: the world rotation step (deg) and the largest visible-vertex step RELATIVE to the visible centroid's own step
(m, jet scale = 8 m robot; the car scales lengths by s = H/8). Parts newly shown on a key are skipped on that key."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, sys, os, json, math
import numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/char')
import rj_skeleton as rj
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]; F0 = float(argv[1]) if len(argv) > 1 else 522.0; F1 = float(argv[2]) if len(argv) > 2 else 545.0
rig = rj.load()
times = rj.film_times(F0, F1, 120)
S = rj.sample(rig, times)
cen = rj.visible_centroid(rig, S)
N = len(times)
verts = {}
for o in rig.all:
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co)
    verts[o.name] = co.reshape(-1, 3)[::3]
rot = {g: np.zeros(N) for g in rig.groups}
vst = {g: np.zeros(N) for g in rig.groups}
for g in rig.groups:
    M = S['Mg'][g]
    for i in range(1, N):
        A = M[i - 1, :3, :3] / np.linalg.norm(M[i - 1, :3, :3], axis=0); B = M[i, :3, :3] / np.linalg.norm(M[i, :3, :3], axis=0)
        c = (np.trace(A.T @ B) - 1) / 2; rot[g][i] = math.degrees(math.acos(max(-1, min(1, c))))
dc = np.vstack([np.zeros(3), np.diff(cen, axis=0)])
for o in rig.all:
    s = rig.stage_of[o.name]; g = rig.group_of[o.name]; vis = S['vis'][s]; M = S['Mp'][o.name]; v = verts[o.name]
    for i in range(1, N):
        if not (vis[i] and vis[i - 1]):
            continue
        P0 = v @ M[i - 1, :3, :3].T + M[i - 1, :3, 3]; P1 = v @ M[i, :3, :3].T + M[i, :3, 3]
        d = np.linalg.norm(P1 - P0 - dc[i], axis=1).max()
        vst[g][i] = max(vst[g][i], d)
out = dict(film=[F0, F1], keys=N, robot_height_m=8.0, centroid_speed_mps=float(np.linalg.norm(np.diff(cen[:, :2], axis=0), axis=1).mean() * 120),
           rot_max_deg={g: round(float(rot[g].max()), 3) for g in rig.groups},
           rot_p99_deg={g: round(float(np.percentile(rot[g][1:], 99)), 3) for g in rig.groups},
           vert_rel_max_m={g: round(float(vst[g].max()), 4) for g in rig.groups},
           vert_rel_p99_m={g: round(float(np.percentile(vst[g][1:], 99)), 4) for g in rig.groups},
           rot_all_max_deg=round(float(max(r.max() for r in rot.values())), 3),
           vert_all_max_m=round(float(max(r.max() for r in vst.values())), 4),
           per_key_rot_max=[round(float(max(rot[g][i] for g in rig.groups)), 2) for i in range(N)],
           per_key_vert_max=[round(float(max(vst[g][i] for g in rig.groups)), 4) for i in range(N)])
json.dump(out, open(OUT, 'w'), indent=1)
print('WROTE', OUT, out['rot_all_max_deg'], out['vert_all_max_m'])
