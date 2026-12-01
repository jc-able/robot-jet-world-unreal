"""char_motion probe 2 (read-only): body landmarks, run/jet extents, rig key times inside the windows, FX burner parents,
robot fitted pose vs rest. Never saves the blend."""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
res = {}
P = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain")
poses = json.load(open(f"{P}/poses.json"))
rig = json.load(open(f"{P}/fitdata/rig.json"))
# robot fitted pose vs identity
W43 = poses["43"]["W"]
dev = 0.0
for g, m in W43.items():
    M = np.array(m).reshape(4, 4) if len(m) == 16 else np.array(m)
    dev = max(dev, float(np.abs(M - np.eye(4)).max()))
res["poses43_max_dev_from_identity"] = dev
res["poses_keys"] = list(poses.keys())


def fcurves(o):
    ad = o.animation_data
    if not ad or not ad.action:
        return []
    out = []
    slot = getattr(ad, "action_slot", None)
    for layer in ad.action.layers:
        for strip in layer.strips:
            cb = strip.channelbag(slot) if slot is not None else None
            out.extend(cb.fcurves if cb else [f for c in strip.channelbags for f in c.fcurves])
    return out


# key times of the group empties inside each window
tor = bpy.data.objects["RIG_TORSO"]
kt = sorted({round(kp.co.x, 4) for fc in fcurves(tor) for kp in fc.keyframe_points})
res["torso_key_times_windows"] = {w: [k for k in kt if a <= k <= b] for w, (a, b) in
                                  {"W1": (69, 87), "W2": (444, 466), "W3": (529, 547)}.items()}
res["torso_key_count"] = len(kt)
res["torso_key_times_all_nonint"] = [k for k in kt if abs(k - round(k)) > 1e-3][:400]
# NoseBend interpolation
r001 = bpy.data.objects.get("R_001")
res["nosebend_interp"] = sorted({kp.interpolation for fc in fcurves(r001) if "NoseBend" in fc.data_path for kp in fc.keyframe_points}) if r001 else None
# landmarks in rest (metres above the soles at chain z -0.5)
piv = rig["pivots"]
res["pivot_heights_m_above_soles"] = {g: round((v[2] + 0.5) * 8, 3) for g, v in piv.items()}
res["pivot_y_m"] = {g: round(v[1] * 8, 3) for g, v in piv.items()}
groups = {}
for o in bpy.data.collections["Robot_Seg"].objects:
    if o.type != "MESH":
        continue
    cmw = np.array(o["chain_mw"]).reshape(4, 4)
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    Wv = co @ cmw[:3, :3].T + cmw[:3, 3]
    g = o.parent.name[4:]
    groups.setdefault(g, []).append(Wv)
res["robot_group_z_range_m_above_soles"] = {g: [round(float((np.concatenate(v)[:, 2].min() + 0.5) * 8), 3), round(float((np.concatenate(v)[:, 2].max() + 0.5) * 8), 3)] for g, v in groups.items()}
# extents per frame (run loop, roll, jet) relative to the visible centroid's ground point
tracks = json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "tracks.json")))
STAGES = {"43": "Robot_Seg", "41": "Stage41_Seg", "42": "Stage42_Seg", "34": "Stage34_Seg", "32": "Jet_Seg"}
geo = []
for s, cn in STAGES.items():
    for o in bpy.data.collections[cn].objects:
        if o.type == "MESH":
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            fades = [fc for fc in fcurves(o) if fc.data_path == '["fade"]']
            geo.append((o, s, co[:: max(1, len(co) // 120)], fades[0] if fades else None))
ext = {}
for f in list(range(3, 28)) + list(range(465, 523)) + [300, 545]:
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o, s, sub, fc in geo:
        if fc is not None and fc.evaluate(f) < 0.5:
            continue
        M = np.array(o.evaluated_get(dg).matrix_world)
        pts.append(sub @ M[:3, :3].T + M[:3, 3])
    Pp = np.concatenate(pts)
    b = np.array(tracks["body"][f - 1])
    d = Pp - b
    ext[f] = dict(rmax_xy=round(float(np.linalg.norm(d[:, :2], axis=1).max()), 3), xmin=round(float(d[:, 0].min()), 3), xmax=round(float(d[:, 0].max()), 3),
                  ymin=round(float(d[:, 1].min()), 3), ymax=round(float(d[:, 1].max()), 3), zmin=round(float(d[:, 2].min()), 3), zmax=round(float(d[:, 2].max()), 3))
res["extents_rel_centroid"] = ext
# FX burners: parents and where they sit in the jet hold
scene.frame_set(300)
dg = bpy.context.evaluated_depsgraph_get()
W = bpy.data.objects["RIG_WORLD"].evaluated_get(dg).matrix_world
burn = {}
for o in bpy.data.objects:
    if o.name.startswith("FX_burner") or "burner" in o.name:
        loc_body = W.inverted() @ o.evaluated_get(dg).matrix_world.translation
        burn[o.name] = dict(type=o.type, parent=o.parent.name if o.parent else None, parent_type=o.parent_type,
                            parent_bone_or_vertex=getattr(o, "parent_bone", ""), loc_rig_world_chain=[round(c, 4) for c in loc_body],
                            loc_rig_world_m=[round(c * 8, 3) for c in loc_body])
res["burners"] = burn
json.dump(res, open(os.path.join(OUT, "probe2.json"), "w"), indent=1)
print("PROBE2_DONE")
