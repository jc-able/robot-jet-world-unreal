"""Compare corner normals after the FBX round trip with the master's (rest space), per stage."""
import bpy, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
FBX = sys.argv[sys.argv.index("--") + 1]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.fbx(filepath=FBX, use_anim=False, use_custom_normals=True, anim_offset=0.0)
ref = np.load(os.path.join(HERE, "master_corner_normals.npz"))
rep = {}
for m in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
    me = m.data
    n = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", n); n = n.reshape(-1, 3)
    lv = np.empty(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", lv)
    vg = {g.index: g.name for g in m.vertex_groups}
    vpart = np.empty(len(me.vertices), dtype=object)
    for v in me.vertices:
        vpart[v.index] = vg[v.groups[0].group]
    lpart = vpart[lv]
    angs, bad, cnt = [], 0, 0
    for name in vg.values():
        sel = np.where(lpart == name)[0]
        r = ref[name]
        if len(sel) != len(r):
            bad += 1; continue
        d = np.clip(np.sum(n[sel] * r, axis=1) / (np.linalg.norm(n[sel], axis=1) * np.linalg.norm(r, axis=1) + 1e-12), -1, 1)
        angs.append(np.degrees(np.arccos(d)))
    a = np.concatenate(angs) if angs else np.zeros(1)
    rep[m.name] = {"loops": int(len(a)), "parts_loopcount_mismatch": bad, "max_deg": round(float(a.max()), 3),
                   "p99_deg": round(float(np.percentile(a, 99)), 3), "loops_over_5deg": int((a > 5).sum()),
                   "loops_over_90deg": int((a > 90).sum())}
json.dump(rep, open(os.path.join(HERE, "normals_roundtrip.json"), "w"), indent=1)
print("NRT", json.dumps(rep))
