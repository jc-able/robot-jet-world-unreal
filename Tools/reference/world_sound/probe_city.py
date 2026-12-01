"""Read-only probe of the v5.3 master's CITY (headless). Writes JSON next to this script. Never saves the blend."""
import bpy, json, os, sys, math, collections

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe_city.json")
sc = bpy.context.scene
R = {}


def tris_of(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def walk(col, depth=0, acc=None):
    acc = acc if acc is not None else []
    acc.append({"name": col.name, "depth": depth, "objects": len(col.objects), "children": [c.name for c in col.children]})
    for c in col.children:
        walk(c, depth + 1, acc)
    return acc


city = bpy.data.collections.get("CITY")
R["city_tree"] = walk(city) if city else None

# per collection stats
def col_stats(col):
    objs = list(col.all_objects)
    types = collections.Counter(o.type for o in objs)
    meshes = {}
    mods = collections.Counter()
    gn_groups = collections.Counter()
    anim = 0
    inst_col = collections.Counter()
    mats = collections.Counter()
    for o in objs:
        if o.animation_data and o.animation_data.action:
            anim += 1
        if o.instance_type == "COLLECTION" and o.instance_collection:
            inst_col[o.instance_collection.name] += 1
        for m in o.modifiers:
            mods[m.type] += 1
            if m.type == "NODES" and m.node_group:
                gn_groups[m.node_group.name] += 1
        if o.type == "MESH":
            me = o.data
            if me.name not in meshes:
                meshes[me.name] = {"verts": len(me.vertices), "faces": len(me.polygons), "tris": tris_of(me), "users": 0,
                                   "mats": [s.material.name if s.material else None for s in o.material_slots]}
            meshes[me.name]["users"] += 1
            for s in o.material_slots:
                if s.material:
                    mats[s.material.name] += 1
    tot_tris_unique = sum(v["tris"] for v in meshes.values())
    tot_tris_objects = sum(v["tris"] * v["users"] for v in meshes.values())
    big = sorted(meshes.items(), key=lambda kv: -kv[1]["tris"])[:12]
    return {"objects": len(objs), "types": dict(types), "unique_meshes": len(meshes), "tris_unique": tot_tris_unique,
            "tris_all_objects": tot_tris_objects, "modifiers": dict(mods), "gn_groups": dict(gn_groups), "animated_objects": anim,
            "collection_instances": dict(inst_col), "materials": dict(mats.most_common(60)), "largest_meshes": big}


R["collections"] = {}
for cname in ["CITY_TOWER", "CITY_BUILDINGS", "CITY_STREET", "CITY_TRAFFIC", "CITY_SKY", "CITY_PROTOS"]:
    c = bpy.data.collections.get(cname)
    if c:
        R["collections"][cname] = col_stats(c)
# sub collections of protos
pc = bpy.data.collections.get("CITY_PROTOS")
if pc:
    R["protos"] = {}
    for c in [pc] + list(pc.children_recursive):
        R["protos"][c.name] = []
        for o in c.objects:
            d = {"name": o.name, "type": o.type}
            if o.type == "MESH":
                me = o.data
                d.update({"verts": len(me.vertices), "tris": tris_of(me), "mats": [s.material.name if s.material else None for s in o.material_slots],
                          "dims": [round(x, 2) for x in o.dimensions]})
            R["protos"][c.name].append(d)

# object name prefixes per collection (to understand the kit)
pref = {}
for cname in ["CITY_TOWER", "CITY_BUILDINGS", "CITY_STREET", "CITY_TRAFFIC", "CITY_SKY"]:
    c = bpy.data.collections.get(cname)
    if not c:
        continue
    cnt = collections.Counter()
    for o in c.all_objects:
        p = o.name.split("_")
        cnt["_".join(p[:2]) if len(p) > 1 else p[0]] += 1
    pref[cname] = dict(cnt.most_common(40))
R["name_prefixes"] = pref

# instancing: count depsgraph instances per (instancer -> source)
sc.frame_set(465)
dg = bpy.context.evaluated_depsgraph_get()
inst = collections.Counter()
inst_tris = collections.Counter()
proto_tris = {}
for o in bpy.data.objects:
    if o.type == "MESH":
        proto_tris[o.name] = tris_of(o.data)
for oi in dg.object_instances:
    if oi.is_instance:
        src = oi.instance_object.original if oi.instance_object else None
        par = oi.parent.original if oi.parent else None
        if src is None:
            continue
        key = ((par.name.split("_")[0] + "_" + par.name.split("_")[1]) if par and "_" in par.name else (par.name if par else "?"), src.name)
        inst[key] += 1
        # evaluated instance tris: use the evaluated source mesh if available
        try:
            inst_tris[key] += len(oi.object.data.polygons) if oi.object.type == "MESH" else 0
        except Exception:
            pass
R["instances"] = [{"instancer": k[0], "source": k[1], "count": v, "polys": inst_tris[k]} for k, v in inst.most_common(80)]
R["instances_total"] = sum(inst.values())

# layout: bounds of buildings / tower / street
from mathutils import Vector

def bounds(objs):
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    return [round(v, 1) for v in mn], [round(v, 1) for v in mx]

lay = {}
for cname in ["CITY_TOWER", "CITY_BUILDINGS", "CITY_STREET"]:
    c = bpy.data.collections.get(cname)
    if c:
        ms = [o for o in c.all_objects if o.type == "MESH"]
        lay[cname] = bounds(ms)
# building block top heights (max z per block mesh) + near-avenue blocks
tops = []
for o in bpy.data.collections["CITY_BUILDINGS"].all_objects:
    if o.type == "MESH" and o.name.startswith("BLD_"):
        zmax = max((o.matrix_world @ v.co).z for v in o.data.vertices) if len(o.data.vertices) else 0
        tops.append((o.name, round(zmax, 1)))
tops.sort(key=lambda t: -t[1])
lay["block_top_z_top10"] = tops[:10]
zs = sorted(t[1] for t in tops)
if zs:
    lay["block_top_z_quartiles"] = [zs[0], zs[len(zs) // 4], zs[len(zs) // 2], zs[3 * len(zs) // 4], zs[-1]]
    lay["n_BLD_blocks"] = len(zs)
# per-building heights: count roof-level face clusters is expensive; sample top faces of E0/W0 blocks (front row)
front = []
for o in bpy.data.collections["CITY_BUILDINGS"].all_objects:
    if o.type == "MESH" and (o.name.startswith("BLD_E0_") or o.name.startswith("BLD_W0_")):
        mw = o.matrix_world
        hs = set()
        for p in o.data.polygons:
            if p.normal.z > 0.99 and p.area > 60:
                hs.add(round((mw @ p.center).z))
        front.append((o.name, sorted(hs)[-3:] if hs else []))
lay["front_row_roof_levels_sample"] = front[:40]
tw = bpy.data.collections.get("CITY_TOWER")
if tw:
    lay["tower_objects"] = [(o.name, o.type, [round(x, 1) for x in o.dimensions], [round(x, 1) for x in o.location]) for o in tw.all_objects]
R["layout"] = lay

# materials: procedural vs images, emission, etc.
matinfo = {}
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    types = collections.Counter(n.type for n in m.node_tree.nodes)
    imgs = [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    em = None
    if bs:
        try:
            es = bs.inputs["Emission Strength"]
            em = (es.default_value if not es.is_linked else "linked")
        except Exception:
            pass
    groups = [n.node_tree.name for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree]
    matinfo[m.name] = {"nodes": len(m.node_tree.nodes), "types": dict(types.most_common(12)), "images": imgs,
                       "emission_strength": em, "groups": groups,
                       "emission_sampling": getattr(m.cycles, "emission_sampling", None) if hasattr(m, "cycles") else None,
                       "users": m.users}
R["materials"] = matinfo
R["images"] = [{"name": i.name, "filepath": i.filepath, "size": list(i.size), "packed": bool(i.packed_file), "source": i.source}
               for i in bpy.data.images]

# world / sun / look
w = sc.world
wd = {"name": w.name if w else None}
if w and w.node_tree:
    for n in w.node_tree.nodes:
        d = {"type": n.type}
        if n.type == "TEX_SKY":
            for k in ("sky_type", "sun_elevation", "sun_rotation", "sun_disc", "sun_size", "sun_intensity", "altitude", "air_density",
                      "aerosol_density", "ozone_density", "dust_density"):
                if hasattr(n, k):
                    v = getattr(n, k)
                    d[k] = round(math.degrees(v), 3) if k in ("sun_elevation", "sun_rotation", "sun_size") else v
        if n.type == "BACKGROUND":
            d["strength"] = n.inputs["Strength"].default_value
        wd[n.name] = d
    wd["mist"] = {"start": w.mist_settings.start, "depth": w.mist_settings.depth, "falloff": w.mist_settings.falloff}
R["world"] = wd
lights = []
for o in bpy.data.objects:
    if o.type == "LIGHT":
        d = o.data
        fwd = o.matrix_world.to_3x3() @ Vector((0, 0, -1))
        lights.append({"name": o.name, "type": d.type, "energy": d.energy, "color": list(d.color),
                       "angle_deg": round(math.degrees(getattr(d, "angle", 0.0)), 2) if d.type == "SUN" else None,
                       "light_dir": [round(x, 4) for x in fwd], "elev_deg": round(math.degrees(math.asin(max(-1, min(1, -fwd.z)))), 2),
                       "users_collection": [c.name for c in o.users_collection]})
R["lights"] = lights
vs = sc.view_settings
look = {"view_transform": vs.view_transform, "look": vs.look, "exposure_static": vs.exposure, "gamma": vs.gamma,
        "white_balance": getattr(vs, "use_white_balance", None), "wb_temp": getattr(vs, "white_balance_temperature", None),
        "wb_tint": getattr(vs, "white_balance_tint", None), "display": sc.display_settings.display_device,
        "engine": sc.render.engine, "res": [sc.render.resolution_x, sc.render.resolution_y], "fps": sc.render.fps,
        "motion_blur": sc.render.use_motion_blur, "shutter": sc.render.motion_blur_shutter}
try:
    look["cycles"] = {"samples": sc.cycles.samples, "max_bounces": sc.cycles.max_bounces}
except Exception:
    pass
# exposure keys (scene action)
ek = []
try:
    act = sc.animation_data.action if sc.animation_data else None
    if act:
        for L in act.layers:
            for s in L.strips:
                for cb in s.channelbags:
                    for fc in cb.fcurves:
                        if "exposure" in fc.data_path or "white_balance" in fc.data_path:
                            ek.append({"path": fc.data_path, "keys": [(round(k.co[0], 2), round(k.co[1], 3)) for k in fc.keyframe_points]})
except Exception as ex:
    ek.append(str(ex))
look["scene_keys"] = ek
R["look"] = look
cg = sc.compositing_node_group
if cg:
    R["compositor"] = {"name": cg.name, "nodes": [(n.bl_idname, n.name) for n in cg.nodes]}
# FX objects summary (names) for the effects inventory
fx = collections.Counter()
for o in bpy.data.objects:
    if o.name.startswith("FX_"):
        p = o.name.split("_")
        fx["_".join(p[:2])] += 1
R["fx_objects"] = dict(fx.most_common(60))
R["counts"] = {"objects": len(bpy.data.objects), "meshes": len(bpy.data.meshes), "materials": len(bpy.data.materials),
               "node_groups": len(bpy.data.node_groups), "images": len(bpy.data.images)}
R["node_groups"] = [(g.name, g.bl_idname, g.users) for g in bpy.data.node_groups]
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("PROBE_CITY_DONE", OUT)
