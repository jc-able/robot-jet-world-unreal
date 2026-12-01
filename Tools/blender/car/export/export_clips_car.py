"""export_clips_car.py - the transform clips of the car game master as animation-only FBX + sidecars (SPEC_LAMBO 2.8, 2.12).

  RJ_CHAR_CONFIG=car_<tag>.json memgate.py run --need 8 -- Blender -b --factory-startup <out>/_input/car_master_p10.blend \
      --python Tools/blender/car/export/export_clips_car.py [-- A_CarPose ...]

Per clip of the config (= every marker of the master that has a sidecar): the master's 120 fps keys from its marker to the
next marker, carrier = the master's root (RIG_WORLD on the road, identity rotation: the clip's own root, as car_master.py
wrote the sidecar centroid against it), body = the chain origin (car_export_lib), every bone exact (rj_skeleton
pose_matrices); root keyed identity in the FBX (in place), 120 fps, the jet's FBX_COMMON.
Sidecar = the master's sidecar (car_master.py: phases, boundaries, stages, stage_fade, events, centroid in UE component
space, foot_flat, takeoff_vz_cms, air, ...) unchanged + an `export` block (tag, source sha256, keys, carrier check against
the master npz). Writes verify/_data/<clip>.npz (6 keys: root-space vertices of every part, visibility per stage, carrier)
and ALWAYS rewrites verify/_data/faces.npz + parts.json (E7)."""
import bpy, json, math, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_export_lib as L
import char_config
import rj_skeleton as rj

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = L.CFG
DIRS = char_config.out_dirs(CFG)
CLIPS_DIR = DIRS["clips"]; VDATA = DIRS["vdata"]
ORDER = list(CFG["clips"]["order"])
SEL = [c for c in ARGV if c in ORDER] or ORDER
T0 = time.time()
LOG = {"config": CFG["_path"], "master": rj.MASTER, "master_sha256": L.sha256(rj.MASTER), "clips": {}}


def tick(n):
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


sc = bpy.context.scene
rig = L.load_car(rj)
ao, R = rj.build_armature(rig)
rj.set_scene_fps(120)
WIN = L.clip_windows(sc)
LOCAL = {}
for o in rig.all:
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); LOCAL[o.name] = co.reshape(-1, 3)
# E7: faces + part membership ALWAYS rewritten (a topology change must never leave a stale faces.npz)
fd = {}
for o in rig.all:
    me = o.data; me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri)
    fd[o.name] = tri.reshape(-1, 3)
np.savez_compressed(os.path.join(VDATA, "faces.npz"), **fd)
json.dump({"stage_of": rig.stage_of, "group_of": rig.group_of}, open(os.path.join(VDATA, "parts.json"), "w"))
tick("rig")


def world_verts(S, i, car):
    C = np.asarray(car[i]) * rj.CM
    out = {}
    for o in rig.all:
        M = S["Mp"][o.name][i]
        out[o.name] = ((LOCAL[o.name] @ M[:3, :3].T + M[:3, 3]) * rj.CM - C).astype(np.float32)
    return out


for name in ORDER:
    if name not in SEL:
        continue
    tc = time.time()
    f0, f1 = WIN[name]
    side = L.sidecar(name)
    n = f1 - f0 + 1
    assert n == side["keys"], f"{name}: marker window {f0}-{f1} = {n} keys, sidecar says {side['keys']}"
    times = [float(f) for f in range(f0, f1 + 1)]
    S = rj.sample(rig, times)
    car = np.array([S["Mw"][i][:3, 3] for i in range(n)])
    rot_dev = max(float(np.abs(S["Mw"][i][:3, :3] / np.linalg.norm(S["Mw"][i][:3, :3], axis=0) - np.eye(3)).max())
                  for i in range(n))                     # RIG_WORLD must carry no rotation (pose_matrices assumes it)
    npz = np.load(os.path.join(CFG["paths"]["sidecars"], name + ".npz"), allow_pickle=False)
    off = (car - npz["root"])[0]                         # the master timeline places the clips one after another
    root_dev_cm = float(np.abs(npz["root"] + off - car).max() * 100)   # so only a constant offset is allowed
    P = rj.pose_matrices(rig, S, car, R)
    P = L.apply_car_body(rj, rig, S, car, P, R)
    act = rj.write_action(ao, R, P, name)
    fbx_tmp = os.path.join(CLIPS_DIR, f"{name}.tmp.fbx")
    exp = rj.export_clip(ao, act, fbx_tmp, n, 120)
    os.replace(fbx_tmp, os.path.join(CLIPS_DIR, f"{name}.fbx"))
    # visibility per key from the master (fade >= 0.5) vs the sidecar intervals
    vis = {s: S["vis"][s] for s in S["vis"]}
    t_clip = np.arange(n) / 120.0
    out = dict(side)
    out["export"] = {"tag": CFG["tag"], "tool": "Tools/blender/car/export/export_clips_car.py", "rj_skeleton": rj.VERSION,
                     "master": rj.MASTER, "master_sha256": LOG["master_sha256"], "frames_master": [f0, f1], "keys": n,
                     "root": "keyed identity (in place); move the actor along the carrier",
                     "carrier": "the master's RIG_WORLD (root on the road under the bridged centroid; air: centroid - "
                                f"{CFG['body_rest_z_cm']} cm), identity rotation",
                     "carrier_vs_master_npz_cm": round(root_dev_cm, 6),
                     "timeline_offset_m": [round(float(x), 6) for x in off], "rig_world_rotation_dev": round(rot_dev, 9),
                     "body_bone": CFG["body_bone"]["mode"], "bones": len(ao.data.bones), "nonrigid": act["rj_nonrigid"]}
    js_tmp = os.path.join(CLIPS_DIR, f"{name}.tmp.json")
    with open(js_tmp, "w") as fh:
        json.dump(out, fh, indent=1)
    os.replace(js_tmp, os.path.join(CLIPS_DIR, f"{name}.json"))
    # verify data: 6 keys incl. both ends
    idx = sorted(set(int(round(x)) for x in np.linspace(0, n - 1, CFG["verify"]["keys_per_clip"]))) if n > 1 else [0]
    vd = {"idx": np.array(idx), "t_clip": t_clip[idx], "car": car[idx], "car_all": car, "t_all": t_clip,
          "frames": np.array([f0 + k for k in idx])}
    for k in idx:
        for p, v in world_verts(S, k, car).items():
            vd[f"int|{k}|{p}"] = v
        for s in vis:
            vd[f"vis|{k}|{s}"] = np.array(bool(vis[s][k]))
    for s in vis:
        vd[f"visall|{s}"] = vis[s]
    np.savez_compressed(os.path.join(VDATA, f"{name}.npz"), **vd)
    LOG["clips"][name] = {"keys": n, "frames_master": [f0, f1], "export": exp, "nonrigid": act["rj_nonrigid"],
                          "carrier_vs_master_npz_cm": root_dev_cm, "rig_world_rotation_dev": rot_dev,
                          "seconds": round(time.time() - tc, 1)}
    bpy.data.actions.remove(act)
    tick(f"{name}: {n} keys, fbx {exp['bytes']} B, carrier vs npz {root_dev_cm:.2e} cm")
LOG["total_s"] = round(time.time() - T0, 1)
LOG["missing_roles"] = CFG["clips"].get("missing_roles", {})
json.dump(LOG, open(os.path.join(DIRS["verify"], f"clips_log{'_' + '_'.join(SEL) if SEL != ORDER else ''}.json"), "w"), indent=1, default=str)
print("CLIPS_DONE", LOG["total_s"])
