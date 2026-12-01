"""Headless: re-import exported FBX files and report bounds (Blender space), colours and materials."""
import bpy, sys, json, numpy as np
args = sys.argv[sys.argv.index("--") + 1:]
out = {}
for p in args:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=p, colors_type="LINEAR")
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        me = o.data
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world); co = co @ mw[:3, :3].T + mw[:3, 3]
        rec = {"bbox_min": co.min(0).round(3).tolist(), "bbox_max": co.max(0).round(3).tolist(),
               "mats": [m.name for m in me.materials], "tris": sum(len(p.vertices) - 2 for p in me.polygons),
               "matrix": [list(map(lambda v: round(v, 4), r)) for r in o.matrix_world]}
        if me.color_attributes:
            ca = me.color_attributes[0]
            c = np.empty(len(ca.data) * 4); ca.data.foreach_get("color", c); c = c.reshape(-1, 4)
            rec["color"] = {"name": ca.name, "type": ca.data_type, "domain": ca.domain,
                            "G_unique": sorted(set(np.round(c[:, 1], 4).tolist()))[:12],
                            "R_range": [round(float(c[:, 0].min()), 4), round(float(c[:, 0].max()), 4)]}
        out[p.split("/")[-1] + ":" + o.name] = rec
print("FBXCHECK " + json.dumps(out))
