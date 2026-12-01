"""patch_checks.py - the checks of patch_tyres_glass.py (Lambo finish round, role carmesh), in a fresh factory Blender.

  memgate.py run --need 6 -- Blender -b --factory-startup --python-exit-code 1 \
      --python Tools/blender/car/export/patch_checks.py -- <tag> [<fbx>]

<fbx> default: SourceArt/car/export/<tag>/patched/RJ_Character.fbx; run it on <tag>/RJ_Character.fbx for the "before" numbers.
Writes <tag>/patched/checks_<patched|original>.json:
1. wobble (the look role's metric, done on geometry instead of renders): every vehicle-stage wheel (all its stage_hubs member
   parts, tyre + rim) posed at A_CarPose's hold and spun 360 deg in 72 steps about the RUNTIME axis (the first member part's
   part_axle through its part_hub_cm, posed); seen from the front (orthographic along the car's forward axis): the silhouette's
   bottom band (lowest 15 % of R) centre sway and width change, the top band's centre, the tilt between them (deg), the lowest
   point's height (hop) and its distance from the axle in the wheel plane (contact radius) vs wheels.json radius_cm; all peak to
   peak over the turn; "tyre only" = the same on the tyre geometry alone (patched: slot MS_CarTyre; original: the member-part
   faces every vertex of which lies beyond the patch's R_cut)
2. rigidity in the transform clips: at every key where the vehicle stage is visible (sidecar `stages`), each wheel's member
   parts vs the tyre's carrier part (how far the tyre would drift from a rim part), and each glass panel's carrier part
   vs the frame parts of its window (how far the window frame moves away from the panel: a door opening, by design)
3. the skeleton: bone names / parents / count, mesh slots, triangles per stage."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:]
TAG = A[0]
ROOT = f"{RJ_ROOT}"
CH = f"{ROOT}/SourceArt/car/export/{TAG}"
FBX = A[1] if len(A) > 1 else f"{CH}/patched/RJ_Character.fbx"
KIND = "patched" if "/patched/" in FBX else "original"
W = json.load(open(f"{CH}/wheels.json"))
PI = json.load(open(f"{CH}/verify/_data/parts.json"))
REPORT = json.load(open(f"{CH}/patched/patch_report.json"))
VEH = str(W["stage"])
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = 120
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=FBX, anim_offset=0.0)
new = [o for o in bpy.data.objects if o not in before]
CHAR = next(o for o in new if o.type == "ARMATURE")
MESH = {o.name: o for o in new if o.type == "MESH"}
CB = CHAR.data.bones
AW = CHAR.matrix_world.copy()
CPAR = {b.name: (b.parent.name if b.parent else None) for b in CB}
CREL = {b.name: ((CB[CPAR[b.name]].matrix_local.inverted() @ b.matrix_local) if CPAR[b.name] else b.matrix_local.copy()).inverted() for b in CB}
for pb in CHAR.pose.bones:
    pb.rotation_mode = "QUATERNION"
OUT = {"tag": TAG, "fbx": FBX, "kind": KIND, "bones": len(CB), "bone_names_sha": __import__("hashlib").sha256(
    "|".join(f"{b.name}<{CPAR[b.name]}" for b in CB).encode()).hexdigest()[:16]}
stage_mesh = {}
for n, o in MESH.items():
    g = o.vertex_groups[o.data.vertices[0].groups[0].group].name
    stage_mesh[PI["stage_of"][g]] = o
OUT["meshes"] = {}
for s, o in stage_mesh.items():
    o.data.calc_loop_triangles()
    OUT["meshes"][s] = {"mesh": o.name, "tris": len(o.data.loop_triangles), "slots": [m.name for m in o.data.materials]}
car = stage_mesh[VEH]
me = car.data
gi = np.array([v.groups[0].group for v in me.vertices]); gnames = [g.name for g in car.vertex_groups]
vpart = np.array([gnames[g] for g in gi])
ls = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_start", ls)
lt = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_total", lt)
vi = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", vi)
mi = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("material_index", mi)
slot_names = [m.name for m in me.materials]
tyre_slot = slot_names.index("MS_CarTyre") if "MS_CarTyre" in slot_names else -1
glass_slot = slot_names.index("MS_CarGlass") if "MS_CarGlass" in slot_names else -1


def ub(v):
    return Vector((float(v[0]), -float(v[1]), float(v[2])))


def unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def import_clip(clip):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{CH}/clips/{clip}.fbx", anim_offset=0.0)
    added = [o for o in bpy.data.objects if o not in before]
    return next(o for o in added if o.type == "ARMATURE"), added


def pose_at(arm, key):
    sc.frame_set(int(key))
    P = {pb.name: pb.matrix.copy() for pb in arm.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])
    bpy.context.view_layer.update()
    return {pb.name: np.array(pb.matrix) for pb in CHAR.pose.bones}


def rest_cm(o):
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co)
    M = np.array(AW.inverted() @ o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


V0 = rest_cm(car)                     # bind, armature cm
REST = {b.name: np.array(b.matrix_local) for b in CB}


def skin(PB, idx):
    """rigid skin of vertices idx (each to its own part bone)"""
    out = np.zeros((len(idx), 3))
    for p in np.unique(vpart[idx]):
        k = vpart[idx] == p
        M = PB[p] @ np.linalg.inv(REST[p])
        out[k] = V0[idx[k]] @ M[:3, :3].T + M[:3, 3]
    return out


def rot(axis, a):
    axis = unit(axis); K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def spin_metrics(P, hub, ax, R, fwd):
    """front view (orthographic along fwd): bottom / top band centres, width, tilt, hop, contact radius; p2p over a turn"""
    side = np.cross(fwd, [0.0, 0.0, 1.0]); side = unit(side)          # screen x
    rows = []
    for a in np.linspace(0, 2 * math.pi, 72, endpoint=False):
        Q = (P - hub) @ rot(ax, a).T + hub
        z = Q[:, 2]; x = Q @ side
        zmin, zmax = z.min(), z.max()
        b = z < zmin + 0.15 * R; t = z > zmax - 0.15 * R
        cb = 0.5 * (x[b].min() + x[b].max()); ct = 0.5 * (x[t].min() + x[t].max())
        low = Q[np.argmin(z)] - hub
        rc = float(np.linalg.norm(low - (low @ ax) * ax))
        rows.append((cb, x[b].max() - x[b].min(), ct, math.degrees(math.atan2(ct - cb, (z[t].mean() - z[b].mean()))), zmin, rc))
    r = np.array(rows)
    p2p = lambda c: round(float(r[:, c].max() - r[:, c].min()), 3)
    return {"bottom_sway_cm": p2p(0), "bottom_width_change_cm": p2p(1), "top_sway_cm": p2p(2), "tilt_deg": p2p(3),
            "hop_cm": p2p(4), "contact_radius_cm": [round(float(r[:, 5].min()), 3), round(float(r[:, 5].max()), 3)]}


# ------------------------------------------------------------------ 1. wobble at A_CarPose's hold
arm, added = import_clip("A_CarPose")
keys = json.load(open(f"{CH}/clips/A_CarPose.json"))["keys"]
PB = pose_at(arm, keys // 2)
OUT["wobble"] = {}
for wn, wv in W["wheels"].items():
    sh = wv["stage_hubs"][VEH]
    parts = list(sh["parts"])
    p0 = parts[0]
    Mp = PB[p0] @ np.linalg.inv(REST[p0])
    hb = REST[p0] @ np.append(np.array(ub(sh["parts"][p0]["part_hub_cm"])), 1.0)
    hub = (Mp @ hb)[:3]
    ax = unit(Mp[:3, :3] @ REST[p0][:3, :3] @ np.array(ub(sh["parts"][p0]["part_axle"])))
    R = float(sh["radius_cm"])
    idx = np.where(np.isin(vpart, parts))[0]
    # the tyre alone
    tr = REPORT["tyres"].get(f"{wn}|{VEH}", {})
    if KIND == "patched":
        fset = np.where(mi == tyre_slot)[0] if tyre_slot >= 0 else np.zeros(0, np.int64)
        tv = np.unique(np.concatenate([vi[ls[f]:ls[f] + lt[f]] for f in fset])) if len(fset) else np.zeros(0, np.int64)
        tv = tv[np.isin(vpart[tv], parts)]
    else:
        Pall = skin(PB, idx)
        d = Pall - hub; a_ = d @ ax; rr = np.linalg.norm(d - np.outer(a_, ax), axis=1)
        rmap = dict(zip(idx.tolist(), rr.tolist()))
        cut = tr.get("R_cut_cm", 0.75 * R)
        fset = [f for f in range(len(ls)) if vpart[vi[ls[f]]] in parts and all(rmap.get(int(v), 0) > cut for v in vi[ls[f]:ls[f] + lt[f]])]
        tv = np.unique(np.concatenate([vi[ls[f]:ls[f] + lt[f]] for f in fset])) if fset else np.zeros(0, np.int64)
    fwd = np.array([0.0, -1.0, 0.0])                     # the car's nose is Blender -Y in A_CarPose
    OUT["wobble"][wn] = {"parts": parts, "R_wheels_json_cm": R,
                         "whole_wheel": spin_metrics(skin(PB, idx), hub, ax, R, fwd),
                         "tyre_only": spin_metrics(skin(PB, tv), hub, ax, R, fwd) if len(tv) else None,
                         "tyre_vertices": int(len(tv))}
    tw = OUT["wobble"][wn]["tyre_only"]
    if tw:
        tw["contact_vs_wheels_json_cm"] = round(max(abs(tw["contact_radius_cm"][0] - R), abs(tw["contact_radius_cm"][1] - R)), 3)
PB_CAR = PB
for o in added:
    bpy.data.objects.remove(o)

# ------------------------------------------------------------------ 2. rigidity through the transform clips
# (relative to the car pose: if part a carries the geometry, how far would part b have taken it at this key)
def drift(PB, a, b, P_car):
    Ma = PB[a] @ np.linalg.inv(PB_CAR[a]); Mb = PB[b] @ np.linalg.inv(PB_CAR[b])
    return float(np.abs(P_car @ (Ma[:3, :3] - Mb[:3, :3]).T + (Ma[:3, 3] - Mb[:3, 3])).max())



side_parts = {p["carrier_part"]: p for p in REPORT.get("side_panels", []) if "carrier_part" in p}
OUT["clips"] = {}
for js in sorted(os.listdir(f"{CH}/clips")):
    if not js.endswith(".json") or js == "A_CarPose.json":
        continue
    clip = js[:-5]
    sd = json.load(open(f"{CH}/clips/{js}"))
    iv = sd.get("stages", {}).get(VEH, [])
    keys_vis = sorted({int(round(t * 120)) for (t0, t1) in iv for t in np.linspace(t0, t1, 7)})
    keys_vis = [k for k in keys_vis if 0 <= k < sd["keys"]]
    if not keys_vis:
        continue
    arm, added = import_clip(clip)
    res = {"keys": keys_vis, "tyre_vs_rim_parts_cm": {}, "panel_vs_frame_cm": {}}
    for k in keys_vis:
        PB = pose_at(arm, k)
        for wn, wv in W["wheels"].items():
            sh = wv["stage_hubs"][VEH]
            tr = REPORT["tyres"].get(f"{wn}|{VEH}", {})
            car_p = tr.get("carrier_part")
            if not car_p:
                continue
            idx = np.where(vpart == car_p)[0]
            P_car = skin(PB_CAR, idx)
            for p in sh["parts"]:
                if p == car_p:
                    continue
                key = f"{wn}:{car_p}-{p}"
                res["tyre_vs_rim_parts_cm"][key] = max(res["tyre_vs_rim_parts_cm"].get(key, 0.0), round(drift(PB, car_p, p, P_car), 3))
        for cp, pinfo in side_parts.items():
            fset = np.where(mi == glass_slot)[0] if glass_slot >= 0 else []
            pv = np.unique(np.concatenate([vi[ls[f]:ls[f] + lt[f]] for f in fset])) if len(fset) else np.zeros(0, np.int64)
            pv = pv[vpart[pv] == cp]
            if not len(pv):
                continue
            P_car = skin(PB_CAR, pv)
            for fp in pinfo.get("frame_parts", {}):
                if fp == cp or fp not in REST:
                    continue
                key = f"{pinfo['side']}:{cp}-{fp}"
                res["panel_vs_frame_cm"][key] = res["panel_vs_frame_cm"].get(key, []) + [round(drift(PB, cp, fp, P_car), 2)]
    OUT["clips"][clip] = res
    for o in added:
        bpy.data.objects.remove(o)
json.dump(OUT, open(f"{CH}/patched/checks_{KIND}.json", "w"), indent=1)
print("PATCH_CHECKS_DONE", KIND, json.dumps({w: (v["whole_wheel"]["tilt_deg"], v["whole_wheel"]["bottom_sway_cm"],
                                                 (v["tyre_only"] or {}).get("tilt_deg"), (v["tyre_only"] or {}).get("bottom_sway_cm"))
                                             for w, v in OUT["wobble"].items()}))
