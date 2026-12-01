"""Headless probe of the working copy of city.blend (read-only use): objects, protos, instances."""
import bpy, json, sys, collections
out = sys.argv[sys.argv.index("--") + 1]
D = {"collections": {}, "objects": {}, "instances": {}, "proto_objects": {}}
def walk(c, depth=0):
    D["collections"][c.name] = {"objects": [o.name for o in c.objects][:2000], "children": [k.name for k in c.children]}
    for k in c.children:
        walk(k, depth + 1)
for c in bpy.data.collections:
    if c.name.startswith("CITY"):
        walk(c)
for o in bpy.data.objects:
    e = {"type": o.type, "colls": [c.name for c in o.users_collection], "loc": list(o.location), "rot": list(o.rotation_euler),
         "scale": list(o.scale), "parent": o.parent.name if o.parent else None}
    if o.type == "MESH":
        me = o.data
        e.update({"mesh": me.name, "verts": len(me.vertices), "faces": len(me.polygons),
                  "tris": sum(len(p.vertices) - 2 for p in me.polygons), "mats": [m.name if m else None for m in me.materials],
                  "attrs": [(a.name, a.domain, a.data_type) for a in me.attributes], "uv": [u.name for u in me.uv_layers],
                  "mods": [(m.type, getattr(getattr(m, "node_group", None), "name", None)) for m in o.modifiers]})
        if me.vertices:
            import mathutils
            bb = [o.matrix_world @ mathutils.Vector(v) for v in o.bound_box]
            e["bbox"] = [[min(v[i] for v in bb) for i in range(3)], [max(v[i] for v in bb) for i in range(3)]]
    if o.instance_type == "COLLECTION" and o.instance_collection:
        e["instance_collection"] = o.instance_collection.name
    if o.animation_data and o.animation_data.action:
        e["animated"] = True
    D["objects"][o.name] = e
dg = bpy.context.evaluated_depsgraph_get()
agg = collections.defaultdict(int)
for inst in dg.object_instances:
    if inst.is_instance:
        par = inst.parent.original.name if inst.parent else None
        agg[(par.split("_")[0] if par and (par.startswith("tree") or par.startswith("lamp") or par.startswith("tl")) else par, inst.object.original.name)] += 1
D["instances"] = {f"{k[0]} -> {k[1]}": v for k, v in sorted(agg.items())}
json.dump(D, open(out, "w"), indent=0)
print("PROBE OK", len(D["objects"]), sum(agg.values()))
