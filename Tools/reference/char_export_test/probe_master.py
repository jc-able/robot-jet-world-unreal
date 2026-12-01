# Read-only probe of the frozen v5.3 master (never saved). Writes probe_master.json into this folder.
import bpy, json, os, math, time
from collections import Counter, defaultdict

OUTD = os.path.dirname(os.path.abspath(__file__))
t0 = time.time()
sc = bpy.context.scene
out = {"file": bpy.data.filepath, "fps": sc.render.fps, "frame_start": sc.frame_start, "frame_end": sc.frame_end,
       "blender": bpy.app.version_string}


def fcs(idd):
    ad = getattr(idd, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    res = list(getattr(act, "fcurves", []) or [])
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    res += list(cb.fcurves)
    except Exception:
        pass
    return res


out["collections"] = {c.name: {"n_obj": len(c.objects), "children": [ch.name for ch in c.children]} for c in bpy.data.collections}
STAGE_COLS = ["Robot_Seg", "Stage41_Seg", "Stage42_Seg", "Stage34_Seg", "Jet_Seg"]

# ---- rig
rig = {}
for o in sorted(bpy.data.collections["RIG"].objects, key=lambda o: o.name):
    paths = Counter((fc.data_path, fc.array_index) for fc in fcs(o))
    keys = [len(fc.keyframe_points) for fc in fcs(o)]
    interp = Counter(kp.interpolation for fc in fcs(o) for kp in fc.keyframe_points)
    fr = [kp.co.x for fc in fcs(o) for kp in fc.keyframe_points]
    rig[o.name] = {"parent": o.parent.name if o.parent else None, "rot_mode": o.rotation_mode,
                   "scale": [round(x, 4) for x in o.scale], "loc": [round(x, 4) for x in o.location],
                   "paths": sorted({p for p, i in paths}), "n_fcurves": len(keys), "keys_per_fc_max": max(keys) if keys else 0,
                   "interp": dict(interp), "key_range": [min(fr), max(fr)] if fr else None,
                   "subframe_keys": sum(1 for x in fr if abs(x - round(x)) > 1e-3),
                   "constraints": [c.type for c in o.constraints], "drivers": len(o.animation_data.drivers) if o.animation_data else 0,
                   "mpi_identity": all(abs(o.matrix_parent_inverse[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4))}
out["rig"] = rig

# ---- parts
stages = {}
part_parent = Counter()
mods = Counter()
all_paths = Counter()
interp_by_path = defaultdict(Counter)
sc_min = {}
nonuni = 0
for cn in STAGE_COLS:
    col = bpy.data.collections[cn]
    meshes = [o for o in col.all_objects if o.type == "MESH"]
    others = [o.type for o in col.all_objects if o.type != "MESH"]
    nv = sum(len(o.data.vertices) for o in meshes)
    nt = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    nloops = sum(len(o.data.loops) for o in meshes)
    mats = Counter(sl.material.name for o in meshes for sl in o.material_slots if sl.material)
    imgs = set()
    for mname in mats:
        m = bpy.data.materials[mname]
        if m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    imgs.add((n.image.name, n.image.filepath, tuple(n.image.size), n.image.colorspace_settings.name))
    uv = Counter(len(o.data.uv_layers) for o in meshes)
    shared_mesh = len(meshes) - len({o.data.name for o in meshes})
    parents = Counter(o.parent.name if o.parent else None for o in meshes)
    for o in meshes:
        part_parent[(cn, o.parent.name if o.parent else None)] += 1
        for md in o.modifiers:
            mods[(cn, o.name, md.type, md.name)] += 1
        for fc in fcs(o):
            all_paths[(cn, fc.data_path)] += 1
            for kp in fc.keyframe_points:
                interp_by_path[fc.data_path][kp.interpolation] += 1
            if fc.data_path == "scale":
                vals = [kp.co.y for kp in fc.keyframe_points]
                sc_min[o.name] = min(sc_min.get(o.name, 9), min(vals))
        if any(abs(o.scale[i] - o.scale[0]) > 1e-4 for i in range(3)):
            nonuni += 1
    stages[cn] = {"n_parts": len(meshes), "non_mesh": others, "verts": nv, "tris": nt, "loops": nloops,
                  "materials": dict(mats), "images": sorted([list(x) for x in imgs]), "uv_layers": dict(uv),
                  "shared_mesh_datablocks": shared_mesh, "parents": dict(parents),
                  "has_chain_mw": sum(1 for o in meshes if "chain_mw" in o.keys()),
                  "fade_prop": sum(1 for o in meshes if "fade" in o.keys())}
out["stages"] = stages
out["part_paths"] = {f"{c}|{p}": n for (c, p), n in sorted(all_paths.items())}
out["interp_by_path"] = {p: dict(c) for p, c in interp_by_path.items()}
out["modifiers"] = [list(k) for k in mods]
out["scale_key_min_overall"] = min(sc_min.values()) if sc_min else None
out["nonuniform_scale_parts_at_current_frame"] = nonuni

# ---- NoseBend
nb = {}
for o in bpy.data.objects:
    for md in getattr(o, "modifiers", []):
        if md.type == "SIMPLE_DEFORM":
            keys = []
            for fc in fcs(o):
                if "modifiers" in fc.data_path:
                    keys += [(round(kp.co.x, 3), round(math.degrees(kp.co.y), 3), kp.interpolation) for kp in fc.keyframe_points]
            nb[o.name] = {"modifier": md.name, "method": md.deform_method, "axis": md.deform_axis,
                          "origin": md.origin.name if md.origin else None, "angle_now_deg": math.degrees(md.angle),
                          "limits": list(md.limits), "lock": [md.lock_x, md.lock_y], "keys": keys,
                          "obj_parent": o.parent.name if o.parent else None, "verts": len(o.data.vertices),
                          "collection": [c.name for c in o.users_collection]}
            if md.origin:
                e = md.origin
                nb[o.name]["origin_parent"] = e.parent.name if e.parent else None
                nb[o.name]["origin_matrix_basis"] = [[round(v, 5) for v in r] for r in e.matrix_basis]
out["nosebend"] = nb

# ---- per-frame visibility of each stage over 440..500, and the bend angle
vis = {}
r001 = bpy.data.objects.get("R_001")
for f in list(range(440, 501)):
    sc.frame_set(f)
    row = {}
    for cn in STAGE_COLS:
        ms = [o for o in bpy.data.collections[cn].all_objects if o.type == "MESH"]
        on = sum(1 for o in ms if not o.hide_render)
        fade = sum(float(o.get("fade", 0.0)) for o in ms) / max(1, len(ms))
        zero_scale = sum(1 for o in ms if min(abs(s) for s in o.matrix_world.to_scale()) < 1e-4)
        row[cn] = (on, round(fade, 3), zero_scale)
    if r001:
        row["nose_angle_deg"] = round(math.degrees(r001.modifiers["NoseBend"].angle), 3) if "NoseBend" in r001.modifiers else None
    rw = bpy.data.objects["RIG_WORLD"]
    row["RIG_WORLD"] = [round(x, 3) for x in rw.matrix_world.translation]
    vis[f] = row
out["vis_440_500"] = vis

# ---- full-range stage visibility intervals (hide_render) by sampling every frame
iv = {cn: [] for cn in STAGE_COLS}
ivf = {cn: [] for cn in STAGE_COLS}
same = {}
for cn in STAGE_COLS:
    ms = [o for o in bpy.data.collections[cn].all_objects if o.type == "MESH"]
    def hr_fc(o):
        return next((fc for fc in fcs(o) if fc.data_path == "hide_render"), None)
    def fd_fc(o):
        return next((fc for fc in fcs(o) if fc.data_path == '["fade"]'), None)
    sig = Counter(tuple((round(kp.co.x, 3), kp.co.y) for kp in hr_fc(o).keyframe_points) if hr_fc(o) else None for o in ms)
    same[cn] = len(sig)
    fc_h, fc_f = hr_fc(ms[0]), fd_fc(ms[0])
    iv[cn] = [(round(kp.co.x, 3), kp.co.y) for kp in fc_h.keyframe_points] if fc_h else None
    ivf[cn] = [(round(kp.co.x, 3), kp.co.y) for kp in fc_f.keyframe_points] if fc_f else None
out["stage_hide_render_keys"] = iv
out["stage_fade_keys"] = ivf
out["distinct_visibility_signatures_per_stage"] = same

# ---- FX burner objects
fx = {}
for o in bpy.data.objects:
    if o.name.startswith("FX_burner") or o.name.startswith("FX_haze"):
        fx[o.name] = {"type": o.type, "parent": o.parent.name if o.parent else None,
                      "loc": [round(x, 5) for x in o.location], "rot": [round(math.degrees(x), 2) for x in o.rotation_euler],
                      "scale": [round(x, 4) for x in o.scale],
                      "dims": [round(x, 4) for x in o.dimensions] if o.type == "MESH" else None,
                      "hide_keys": [(round(kp.co.x, 2), kp.co.y) for fc in fcs(o) if fc.data_path == "hide_render" for kp in fc.keyframe_points]}
        if o.type == "LIGHT":
            fx[o.name]["light"] = {"type": o.data.type, "color": list(o.data.color), "radius": o.data.shadow_soft_size}
out["fx_burners"] = fx
out["seconds"] = round(time.time() - t0, 1)
json.dump(out, open(os.path.join(OUTD, "probe_master.json"), "w"), indent=1, default=str)
print("PROBE_DONE", out["seconds"])
