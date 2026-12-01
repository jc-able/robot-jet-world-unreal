"""How much does 24 fps sampling + linear/slerp interpolation miss between frames? For every visible part, its bbox corners at
f+0.5 (true, Blender's own sub-frame evaluation of the 1/6-frame chain keys) vs the world-space lerp/slerp of frames f and f+1.
Frames 440..499 (unfold + landing + roll) and 70..90 (W1 fold)."""
import bpy, json, os, math
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
cols = ["Robot_Seg", "Stage41_Seg", "Stage42_Seg", "Stage34_Seg", "Jet_Seg"]
parts = [o for c in cols for o in bpy.data.collections[c].objects if o.type == "MESH"]
corners = {o.name: [Vector(c) for c in o.bound_box] for o in parts}
def state(f, sub=0.0):
    sc.frame_set(f, subframe=sub)
    return {o.name: (o.matrix_world.copy(), float(o.get("fade", 0)) >= 0.5) for o in parts}
res = {}
for lo, hi in ((70, 90), (440, 500)):
    worst, worst_at, errs = 0.0, None, []
    prev = state(lo)
    for f in range(lo, hi):
        mid = state(f, 0.5); nxt = state(f + 1)
        for o in parts:
            (Ma, va), (Mm, vm), (Mb, vb) = prev[o.name], mid[o.name], nxt[o.name]
            if not (va and vb and vm):
                continue
            la, ra, sa = Ma.decompose(); lb, rb, sb = Mb.decompose()
            Mi = Matrix.LocRotScale(la.lerp(lb, 0.5), ra.slerp(rb, 0.5), sa.lerp(sb, 0.5))
            e = max((Mm @ c - Mi @ c).length for c in corners[o.name])
            errs.append(e)
            if e > worst:
                worst, worst_at = e, (f + 0.5, o.name)
        prev = nxt
    a = np.array(errs)
    res[f"{lo}-{hi}"] = {"max_m": round(worst, 3), "at": worst_at, "p95_m": round(float(np.percentile(a, 95)), 4),
                         "p50_m": round(float(np.median(a)), 4), "samples": len(a)}
json.dump(res, open(os.path.join(HERE, "subframe_check.json"), "w"), indent=1)
print("SUBFRAME", json.dumps(res))
