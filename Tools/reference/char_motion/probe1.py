"""char_motion probe 1 (read-only): inventory, visibility keys, part scale keys, stage sizes, per-frame rig dump, visible
centroid recomputed from the evaluated parts. Never saves the blend.
  Blender -b --factory-startup master.blend --python probe1.py -- <out_dir>
"""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
t_start = time.time()
scene = bpy.context.scene
res = {"file": bpy.data.filepath, "fps": scene.render.fps, "fps_base": scene.render.fps_base,
       "frame_range": [scene.frame_start, scene.frame_end], "unit_scale": scene.unit_settings.scale_length,
       "collections": {c.name: len(c.objects) for c in bpy.data.collections}}
STAGE_COLS = {"43": "Robot_Seg", "41": "Stage41_Seg", "42": "Stage42_Seg", "34": "Stage34_Seg", "32": "Jet_Seg"}


def fcurves(o):
    ad = o.animation_data if o else None
    if not ad or not ad.action:
        return []
    act = ad.action
    out = []
    try:
        slot = getattr(ad, "action_slot", None)
        for layer in act.layers:
            for strip in layer.strips:
                cb = None
                if slot is not None:
                    try:
                        cb = strip.channelbag(slot)
                    except Exception:
                        cb = None
                if cb is not None:
                    out.extend(cb.fcurves)
                else:
                    for cb2 in strip.channelbags:
                        out.extend(cb2.fcurves)
    except AttributeError:
        out = list(act.fcurves)
    return out


def fc_summary(o):
    d = {}
    for fc in fcurves(o):
        k = f"{fc.data_path}[{fc.array_index}]"
        kps = fc.keyframe_points
        d[k] = dict(n=len(kps), first=round(kps[0].co.x, 4) if len(kps) else None, last=round(kps[-1].co.x, 4) if len(kps) else None,
                    interp=sorted({kp.interpolation for kp in kps}), handles=sorted({kp.handle_left_type for kp in kps}))
    return d


# ---------------------------------------------------------------- RIG inventory
rig_objs = list(bpy.data.collections["RIG"].objects) if "RIG" in bpy.data.collections else [o for o in bpy.data.objects if o.name.startswith("RIG_")]
res["rig"] = {}
for o in rig_objs:
    res["rig"][o.name] = dict(type=o.type, parent=o.parent.name if o.parent else None, rotation_mode=o.rotation_mode,
                              location=[round(c, 5) for c in o.location], scale=[round(c, 5) for c in o.scale],
                              parent_inverse_identity=all(abs(o.matrix_parent_inverse[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)),
                              fcurves=fc_summary(o))
# ---------------------------------------------------------------- parts: visibility / scale / correction keys
parts = {}
vis_sets = {}
scale_dev = {}
corr_times = {}
mods = []
for s, cn in STAGE_COLS.items():
    col = bpy.data.collections.get(cn)
    if col is None:
        continue
    obs = [o for o in col.objects if o.type == "MESH"]
    parts[s] = obs
    vs = {}
    sd = []
    ct = {}
    for o in obs:
        fcs = fcurves(o)
        fade = [fc for fc in fcs if fc.data_path == '["fade"]']
        hide = [fc for fc in fcs if fc.data_path == "hide_render"]
        key = (tuple((round(kp.co.x, 4), round(kp.co.y, 3), kp.interpolation) for kp in fade[0].keyframe_points) if fade else None,
               tuple((round(kp.co.x, 4), round(kp.co.y, 3), kp.interpolation) for kp in hide[0].keyframe_points) if hide else None)
        vs.setdefault(key, []).append(o.name)
        cmw = Matrix([o["chain_mw"][0:4], o["chain_mw"][4:8], o["chain_mw"][8:12], o["chain_mw"][12:16]]) if "chain_mw" in o else None
        cs = cmw.to_scale() if cmw is not None else Vector((1, 1, 1))
        for fc in fcs:
            if fc.data_path == "scale":
                vals = [kp.co.y for kp in fc.keyframe_points]
                sd.append(max(abs(v - cs[fc.array_index]) for v in vals) if vals else 0.0)
            if fc.data_path in ("location", "rotation_quaternion") and fc.array_index == 0:
                ct.setdefault(fc.data_path, set()).update(round(kp.co.x, 3) for kp in fc.keyframe_points)
        for m in o.modifiers:
            mods.append(dict(obj=o.name, stage=s, name=m.name, type=m.type, fc=[(round(kp.co.x, 3), round(math.degrees(kp.co.y), 2))
                             for fc in fcurves(o) if fc.data_path.startswith(f'modifiers["{m.name}"]') for kp in fc.keyframe_points]))
    vis_sets[s] = [dict(n=len(v), example=v[0], fade=list(k[0]) if k[0] else None, hide=list(k[1]) if k[1] else None) for k, v in vs.items()]
    scale_dev[s] = dict(max_dev_from_chain_scale=round(max(sd) if sd else 0.0, 8), n_scale_curves=len(sd))
    corr_times[s] = {k: sorted(v) for k, v in ct.items()}
res["visibility_sets"] = vis_sets
res["scale_keys"] = scale_dev
res["modifiers"] = mods
res["part_key_times_union"] = {s: {k: (len(v), v[:60]) for k, v in d.items()} for s, d in corr_times.items()}
res["part_counts"] = {s: len(v) for s, v in parts.items()}
res["parents"] = {s: sorted({o.parent.name if o.parent else None for o in v}, key=str) for s, v in parts.items()}
res["materials"] = {s: sorted({sl.material.name for o in v for sl in o.material_slots if sl.material}) for s, v in parts.items()}
res["verts"] = {s: int(sum(len(o.data.vertices) for o in v)) for s, v in parts.items()}

# ---------------------------------------------------------------- stage sizes in their natural form (chain_mw, x8 = metres)
sizes = {}
for s, obs in parts.items():
    P = []
    for o in obs:
        cmw = np.array(o["chain_mw"]).reshape(4, 4)
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        P.append(co @ cmw[:3, :3].T + cmw[:3, 3])
    P = np.concatenate(P) * 8.0
    mn, mx = P.min(0), P.max(0)
    sizes[s] = dict(min=[round(float(c), 3) for c in mn], max=[round(float(c), 3) for c in mx], extent=[round(float(c), 3) for c in (mx - mn)],
                    n_verts=int(len(P)))
    if s == "32":
        iy0, iy1 = int(np.argmin(P[:, 1])), int(np.argmax(P[:, 1]))
        iz1 = int(np.argmax(P[:, 2]))
        sizes[s]["min_y_point"] = [round(float(c), 3) for c in P[iy0]]
        sizes[s]["max_y_point"] = [round(float(c), 3) for c in P[iy1]]
        sizes[s]["max_z_point"] = [round(float(c), 3) for c in P[iz1]]
        # span measured at the wing tips (|x| max) and where they sit along y
        ix0, ix1 = int(np.argmin(P[:, 0])), int(np.argmax(P[:, 0]))
        sizes[s]["wingtips"] = [[round(float(c), 3) for c in P[ix0]], [round(float(c), 3) for c in P[ix1]]]
    if s == "43":
        iz1 = int(np.argmax(P[:, 2])); iz0 = int(np.argmin(P[:, 2]))
        sizes[s]["top_point"] = [round(float(c), 3) for c in P[iz1]]
        sizes[s]["bottom_point"] = [round(float(c), 3) for c in P[iz0]]
res["natural_sizes_m"] = sizes
# which robot part is the top
top_part = None; top_z = -1e9
for o in parts["43"]:
    cmw = np.array(o["chain_mw"]).reshape(4, 4)
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    z = float((co @ cmw[:3, :3].T + cmw[:3, 3])[:, 2].max())
    if z > top_z:
        top_z = z; top_part = (o.name, o.parent.name if o.parent else None)
res["robot_top_part"] = [top_part, round(top_z * 8, 3)]

# ---------------------------------------------------------------- per-part local geometry for the centroid and contacts
geo = {}
for s, obs in parts.items():
    for o in obs:
        me = o.data
        me.calc_loop_triangles()
        n = len(me.vertices); nt = len(me.loop_triangles)
        co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        tri = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get("vertices", tri); tri = tri.reshape(-1, 3)
        a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
        # area in WORLD units depends on the object scale: use the chain_mw scale (uniform) x8 later; keep local area + centroid
        ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        A = float(ar.sum())
        C = ((a + b + c) / 3.0 * ar[:, None]).sum(0) / A if A > 0 else co.mean(0)
        sub = co[:: max(1, n // 60)]
        geo[o.name] = (s, A, C, sub, fcurves(o))

fade_fc = {name: next((fc for fc in g[4] if fc.data_path == '["fade"]'), None) for name, g in geo.items()}
hide_fc = {name: next((fc for fc in g[4] if fc.data_path == 'hide_render'), None) for name, g in geo.items()}
obj = {o.name: o for s in parts for o in parts[s]}
E = {o.name: o for o in rig_objs}
GROUPS = [n for n in E if n not in ("RIG_WORLD", "RIG_NOSE_BEND")]
tracks = json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "tracks.json")))
body_ref = tracks["body"]
nose = obj.get("R_001")
nose_fc = [fc for fc in (fcurves(nose) if nose else []) if fc.data_path.startswith('modifiers["NoseBend"]')]

frames = {}
T_END = scene.frame_end
for f in range(1, T_END + 1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    row = {}
    w = E["RIG_WORLD"].evaluated_get(dg)
    row["world_loc"] = [round(c, 5) for c in w.location]
    row["world_eul_deg"] = [round(math.degrees(c), 4) for c in w.rotation_euler]
    row["world_mw"] = [round(c, 6) for r in w.matrix_world for c in r]
    row["g"] = {}
    for gname in GROUPS:
        e = E[gname].evaluated_get(dg)
        row["g"][gname] = dict(loc=[round(c, 6) for c in e.location], q=[round(c, 6) for c in e.rotation_quaternion],
                               mw=[round(c, 6) for r in e.matrix_world for c in r])
    # visible parts by the fade property (CONSTANT keys)
    vis = {s: 0 for s in parts}
    accA = 0.0; acc = np.zeros(3); zmin = 1e9; zmin_part = None
    acc_s = {}
    feet = {"FOOT_L": 1e9, "FOOT_R": 1e9}
    for name, (s, A, C, sub, _) in geo.items():
        fc = fade_fc[name]
        fv = fc.evaluate(f) if fc else 1.0
        hfc = hide_fc[name]
        hv = hfc.evaluate(f) if hfc else 0.0
        o = obj[name].evaluated_get(dg)
        if fv < 0.5 or hv > 0.5:
            continue
        vis[s] += 1
        M = np.array(o.matrix_world)
        sc = np.linalg.norm(M[:3, :3], axis=0).mean()
        Aw = A * sc * sc
        Cw = M[:3, :3] @ C + M[:3, 3]
        acc += Aw * Cw; accA += Aw
        a_s = acc_s.setdefault(s, [0.0, np.zeros(3)]); a_s[0] += Aw; a_s[1] += Aw * Cw
        W = sub @ M[:3, :3].T + M[:3, 3]
        zi = float(W[:, 2].min())
        if zi < zmin:
            zmin = zi; zmin_part = (name, o.parent.name if o.parent else None)
        pn = o.parent.name[4:] if o.parent else ""
        if pn in feet:
            feet[pn] = min(feet[pn], zi)
    row["vis"] = vis
    row["centroid"] = [round(float(c), 4) for c in (acc / accA)] if accA > 0 else None
    row["centroid_by_stage"] = {s: [round(float(c), 4) for c in (v[1] / v[0])] for s, v in acc_s.items()}
    row["body_ref"] = body_ref[f - 1]
    row["zmin"] = [round(zmin, 4), zmin_part]
    row["feet_zmin"] = {k: round(v, 4) for k, v in feet.items()}
    row["nose_bend_deg"] = round(math.degrees(nose_fc[0].evaluate(f)), 3) if nose_fc else None
    frames[f] = row
res["frames"] = frames
# nose bend keys + robot parts parented to which groups
res["nose_bend_keys"] = [(round(kp.co.x, 4), round(math.degrees(kp.co.y), 3)) for fc in nose_fc for kp in fc.keyframe_points]
res["elapsed_s"] = round(time.time() - t_start, 1)
json.dump(res, open(os.path.join(OUT, "probe1.json"), "w"))
print("PROBE1_DONE", res["elapsed_s"], "s")
