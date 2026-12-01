"""Headless on the frozen master (read only, never saved):
  Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python dump_master.py -- <out.json>
Dumps (chain units = group-empty local coordinates; metres = x8):
  parts: per robot (stage 43) part: group, world area (m^2), area centroid in its group's local frame
  group_pts: per group, <= 600 local vertices (ground clearance checks)
  group_bbox: per group, local vertex bbox + the vertex farthest from the pivot (hand plants)
  frames: per film frame 1..623: RIG_WORLD matrix_world and every group's local (loc, quat w x y z)
  check: our centroid vs tracks.json 'body' on a few frames"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import bpy, json, sys, math
import numpy as np
from mathutils import Matrix, Vector
OUT = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene; vl = bpy.context.view_layer
KEEP = {"Robot_Seg", "RIG"}


def prune(lc):
    for ch in lc.children:
        if ch.name in KEEP:
            ch.exclude = False
        else:
            sub = {c.name for c in ch.collection.children_recursive}
            if sub & KEEP:
                prune(ch)
            else:
                ch.exclude = True


prune(vl.layer_collection)
rig = {o.name: o for o in bpy.data.collections["RIG"].objects}
W = rig["RIG_WORLD"]
GROUPS = [n[4:] for n in rig if n not in ("RIG_WORLD", "RIG_NOSE_BEND")]
parts = sorted([o for o in bpy.data.collections["Robot_Seg"].objects if o.type == "MESH"], key=lambda o: o.name)
sc.frame_set(10)
out = {"groups": GROUPS, "parent": {g: (None if rig["RIG_" + g].parent.name == "RIG_WORLD" else rig["RIG_" + g].parent.name[4:]) for g in GROUPS},
       "parts": {}, "group_bbox": {}}
loc_pts = {g: [] for g in GROUPS}
for o in parts:
    g = o.parent.name[4:]
    me = o.data
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    Mw = np.array(o.matrix_world); cw = co @ Mw[:3, :3].T + Mw[:3, 3]
    tri = np.empty(len(me.loop_triangles) * 3, dtype=np.int64); me.loop_triangles.foreach_get("vertices", tri); tri = tri.reshape(-1, 3)
    a, b, c = cw[tri[:, 0]], cw[tri[:, 1]], cw[tri[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    cen = ((a + b + c) / 3 * ar[:, None]).sum(0) / max(1e-12, ar.sum())
    Gi = np.array(rig["RIG_" + g].matrix_world.inverted())
    cl = Gi[:3, :3] @ cen + Gi[:3, 3]
    out["parts"][o.name] = {"group": g, "area_m2": float(ar.sum()), "c_local": cl.round(6).tolist()}
    loc_pts[g].append(cw @ Gi[:3, :3].T + Gi[:3, 3])
for g in GROUPS:
    if not loc_pts[g]:
        continue
    P = np.concatenate(loc_pts[g]); far = P[np.argmax(np.linalg.norm(P, axis=1))]
    sel = P[np.linspace(0, len(P) - 1, min(len(P), 600)).astype(int)]
    out.setdefault("group_pts", {})[g] = sel.round(5).tolist()
    out["group_bbox"][g] = {"min": P.min(0).round(5).tolist(), "max": P.max(0).round(5).tolist(), "far": far.round(5).tolist(),
                            "lowest_rest": P[np.argmin(P[:, 2])].round(5).tolist()}
frames = {}
for f in range(1, 624):
    sc.frame_set(f)
    row = {"W": [list(r) for r in W.matrix_world]}
    for g in GROUPS:
        e = rig["RIG_" + g]; mb = e.matrix_basis
        row[g] = [list(mb.to_translation()), list(mb.to_quaternion())]
    frames[f] = row
out["frames"] = frames
# centroid check vs tracks.json body
tr = json.load(open(f"{_RJ_HOME}/RobotUltraBlender/master/v5_rev5/tracks.json"))
chk = {}
for f in (1, 10, 25, 470, 500, 522):
    sc.frame_set(f)
    num = Vector((0, 0, 0)); den = 0.0
    for n, p in out["parts"].items():
        Mg = rig["RIG_" + p["group"]].matrix_world
        num += (Mg @ Vector(p["c_local"])) * p["area_m2"]; den += p["area_m2"]
    c = num / den
    chk[f] = {"ours": [round(x, 4) for x in c], "tracks_body": tr["body"][f - 1]}
out["check"] = chk
json.dump(out, open(OUT, "w"))
print("CHECK", json.dumps(chk))
print("DONE", OUT, flush=True)
