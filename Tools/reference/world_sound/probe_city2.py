"""Read-only probe 2: prop placement ranges, UVs/attributes on building meshes, traffic animation, FX objects. Never saves."""
import bpy, json, os, math, collections
from mathutils import Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe_city2.json")
R = {}


def rng_of(objs):
    xs = [o.matrix_world.translation.x for o in objs]; ys = [o.matrix_world.translation.y for o in objs]
    zs = [o.matrix_world.translation.z for o in objs]
    if not xs:
        return None
    absx = sorted(set(round(abs(x), 1) for x in xs))
    return {"n": len(objs), "x": [round(min(xs), 1), round(max(xs), 1)], "y": [round(min(ys), 1), round(max(ys), 1)],
            "z": [round(min(zs), 2), round(max(zs), 2)], "abs_x_values": absx[:12]}

st = bpy.data.collections["CITY_STREET"].all_objects
groups = collections.defaultdict(list)
for o in st:
    p = o.name.split("_")
    groups[p[0] + ("_" + p[1] if p[0] in ("tree", "lamp", "BILLBOARD", "STREET") else "")].append(o)
R["street_ranges"] = {k: rng_of(v) for k, v in groups.items()}
tr = bpy.data.collections["CITY_TRAFFIC"].all_objects
tg = collections.defaultdict(list)
for o in tr:
    tg[o.name.split("_")[0]].append(o)
R["traffic_ranges"] = {k: rng_of(v) for k, v in tg.items()}
# traffic animation: frame range + speed of a few moving cars
anim = []
for o in tr:
    ad = o.animation_data
    if ad and ad.action:
        fr = list(ad.action.frame_range)
        bpy.context.scene.frame_set(1); p1 = o.matrix_world.translation.copy()
        bpy.context.scene.frame_set(25); p2 = o.matrix_world.translation.copy()
        anim.append((o.name, [round(f, 1) for f in fr], round((p2 - p1).length, 2), [round(c, 2) for c in p1]))
R["traffic_anim_sample"] = anim[:12]
R["traffic_speeds_mps"] = sorted(set(a[2] for a in anim))[:40]
# building meshes: UV layers + attributes
bl = []
for o in bpy.data.collections["CITY_BUILDINGS"].all_objects:
    if o.type == "MESH" and (o.name.startswith("BLD_E0_-812") or o.name.startswith("FAR_landmarks") or o.name.startswith("FAR_1400")):
        me = o.data
        bl.append({"name": o.name, "uv_layers": [u.name for u in me.uv_layers],
                   "attributes": [(a.name, a.domain, a.data_type) for a in me.attributes if not a.name.startswith(".")],
                   "color_attrs": [c.name for c in me.color_attributes], "mats": len(me.materials)})
for o in bpy.data.collections["CITY_STREET"].all_objects:
    if o.type == "MESH" and o.name in ("STREET_ground", "STREET_paint", "STREET_median"):
        me = o.data
        bl.append({"name": o.name, "uv_layers": [u.name for u in me.uv_layers],
                   "attributes": [(a.name, a.domain, a.data_type) for a in me.attributes if not a.name.startswith(".")]})
for o in bpy.data.objects:
    if o.name in ("car_sedan", "tree_0_leaves", "rp_03_water_tower", "TOWER_core"):
        me = o.data
        bl.append({"name": o.name, "uv_layers": [u.name for u in me.uv_layers],
                   "attributes": [(a.name, a.domain, a.data_type) for a in me.attributes if not a.name.startswith(".")]})
R["mesh_attrs"] = bl
# GN roof-prop points object
rp = [o for o in bpy.data.objects if o.name.startswith("ROOF_props") or o.name == "TOWER_roof_props"]
R["roofprop_points"] = [{"name": o.name, "verts": len(o.data.vertices),
                         "attrs": [(a.name, a.domain, a.data_type) for a in o.data.attributes if not a.name.startswith(".")]} for o in rp]
fu = [o for o in bpy.data.objects if o.name.startswith("STREET_furniture")]
R["furniture_points"] = [{"name": o.name, "verts": len(o.data.vertices) if o.type == "MESH" else None,
                          "attrs": [(a.name, a.domain, a.data_type) for a in o.data.attributes if not a.name.startswith(".")] if o.type == "MESH" else None} for o in fu]
# FX objects: names, type, materials, modifiers, frame visibility keys
fx = []
for o in bpy.data.objects:
    if o.name.startswith("FX_") and not any(t in o.name for t in ("_000", "_001", "_002", "_003", "_004", "_006", "_007", "_008", "_009")):
        d = {"name": o.name, "type": o.type, "dims": [round(x, 2) for x in o.dimensions]}
        if o.type == "MESH":
            d["verts"] = len(o.data.vertices)
            d["mats"] = [s.material.name for s in o.material_slots if s.material]
            d["mods"] = [m.type for m in o.modifiers]
        fx.append(d)
R["fx"] = fx[:150]
# FX material key parameters (emission colours/strengths, volume density)
fxm = {}
for m in bpy.data.materials:
    if m.name.startswith("FX_") and not any(t in m.name for t in ("_000", "_001", "_002", "_003", "_004", "_006", "_007", "_008", "_009")) and m.node_tree:
        info = {"types": dict(collections.Counter(n.type for n in m.node_tree.nodes).most_common(10))}
        for n in m.node_tree.nodes:
            if n.type in ("EMISSION", "BSDF_PRINCIPLED", "PRINCIPLED_VOLUME", "VOLUME_ABSORPTION", "VOLUME_SCATTER", "BLACKBODY"):
                vals = {}
                for k in ("Color", "Strength", "Base Color", "Emission Color", "Emission Strength", "Density", "Temperature",
                          "Blackbody Intensity", "Anisotropy", "Alpha", "Roughness", "Absorption Color"):
                    if k in n.inputs and not n.inputs[k].is_linked:
                        v = n.inputs[k].default_value
                        try:
                            v = [round(x, 3) for x in v]
                        except TypeError:
                            v = round(v, 3)
                        vals[k] = v
                info[n.type + ":" + n.name] = vals
        fxm[m.name] = info
R["fx_materials"] = fxm
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("PROBE2_DONE", OUT)
