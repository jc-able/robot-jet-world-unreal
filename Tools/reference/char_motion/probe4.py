"""char_motion probe 4 (read-only): size of the sub-frame part snaps at the window edges (correction key at the meeting and a
base 'hold' key 0.01 frame away). Measures every part's vertex jump RELATIVE TO ITS GROUP (metres) across each pair of times."""
import bpy, json, math, os, sys
import numpy as np

OUT = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
STAGES = {"43": "Robot_Seg", "41": "Stage41_Seg", "42": "Stage42_Seg", "34": "Stage34_Seg", "32": "Jet_Seg"}
parts = []
for s, cn in STAGES.items():
    for o in bpy.data.collections[cn].objects:
        if o.type == "MESH":
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            parts.append((s, o, co[:: max(1, len(co) // 60)]))


def local_pts(t):
    f = int(math.floor(t)); scene.frame_set(f, subframe=t - f)
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for s, o, sub in parts:
        oe = o.evaluated_get(dg)
        L = np.array(oe.parent.matrix_world.inverted() @ oe.matrix_world)     # part relative to its group (chain units)
        out[o.name] = (s, sub @ L[:3, :3].T + L[:3, 3])
    return out


PAIRS = [("W1 34>32 edge", 85.235, 85.255), ("W1 film frames 85->86", 85.0, 86.0), ("W2 edge 444.99->445.0", 444.985, 445.0),
         ("W2 film frames 444->445", 444.0, 445.0), ("W3 34>32 edge", 544.235, 544.255), ("W3 film frames 544->545", 544.0, 545.0),
         ("W1 robot hold 73.23->73.24", 73.225, 73.245), ("W2 end hold 457.0->457.01", 457.0, 457.015)]
res = {}
for name, ta, tb in PAIRS:
    A = local_pts(ta); B = local_pts(tb)
    per_stage = {}
    for n in A:
        s, pa = A[n]; _, pb = B[n]
        d = float(np.linalg.norm(pa - pb, axis=1).max()) * 8.0
        cur = per_stage.get(s, (0.0, None, 0))
        per_stage[s] = (max(cur[0], d), n if d > cur[0] else cur[1], cur[2] + (1 if d > 0.01 else 0))
    res[name] = {s: [round(v[0], 3), v[1], v[2]] for s, v in per_stage.items()}
    print(name, res[name], flush=True)
json.dump(res, open(os.path.join(OUT, "probe4.json"), "w"), indent=1)
print("PROBE4_DONE")
