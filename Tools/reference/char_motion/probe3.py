"""char_motion probe 3 (read-only): how coarse can the transformation windows be sampled? For sample spacings h (frames),
evaluate the true pose at the midpoint of every sample interval and compare with per-bone linear interpolation (slerp +
lerp of every object's LOCAL transform, composed down the hierarchy), measured on visible part vertices (metres).
Also: the largest per-frame local rotation of every group inside the windows."""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Quaternion, Vector

OUT = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
STAGES = {"43": "Robot_Seg", "41": "Stage41_Seg", "42": "Stage42_Seg", "34": "Stage34_Seg", "32": "Jet_Seg"}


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


world = bpy.data.objects["RIG_WORLD"]
groups = [o for o in bpy.data.collections["RIG"].objects if o.name not in ("RIG_WORLD", "RIG_NOSE_BEND")]
parts = []
for s, cn in STAGES.items():
    for o in bpy.data.collections[cn].objects:
        if o.type == "MESH":
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            fd = [fc for fc in fcurves(o) if fc.data_path == '["fade"]']
            parts.append((o, co[:: max(1, len(co) // 40)], fd[0] if fd else None))
objs = groups + [p[0] for p in parts]


def snapshot(t):
    f = int(math.floor(t)); sub = t - f
    scene.frame_set(f, subframe=sub)
    dg = bpy.context.evaluated_depsgraph_get()
    mw = {o.name: o.evaluated_get(dg).matrix_world.copy() for o in objs + [world]}
    loc = {}
    for o in objs:
        pm = mw[o.parent.name]
        loc[o.name] = pm.inverted() @ mw[o.name]
    return mw, loc


def decomp(Mx):
    t, q, s = Mx.decompose()
    return t, q, s


def interp_local(La, Lb, u):
    out = {}
    for n in La:
        ta, qa, sa = decomp(La[n]); tb, qb, sb = decomp(Lb[n])
        if qa.dot(qb) < 0:
            qb = -qb
        t = ta.lerp(tb, u); q = qa.slerp(qb, u); s = sa.lerp(sb, u)
        out[n] = Matrix.LocRotScale(t, q, s)
    return out


def compose(L, mw_world):
    """model-space (RIG_WORLD frame) matrices from local matrices"""
    cache = {}

    def get(n):
        if n in cache:
            return cache[n]
        o = bpy.data.objects[n]
        if o.parent.name == "RIG_WORLD":
            m = L[n]
        else:
            m = get(o.parent.name) @ L[n]
        cache[n] = m
        return m
    return {n: get(n) for n in L}


def err_at(ta, tb, tm, snaps):
    u = (tm - ta) / (tb - ta)
    mwa, La = snaps[ta]; mwb, Lb = snaps[tb]; mwm, Lm = snaps[tm]
    Li = interp_local(La, Lb, u)
    Mi = compose(Li, None)
    Mt = compose(Lm, None)
    worst = (0.0, None)
    for o, sub, fc in parts:
        if fc is not None and fc.evaluate(tm) < 0.5:
            continue
        A = np.array(Mi[o.name]); B = np.array(Mt[o.name])
        pa = sub @ A[:3, :3].T + A[:3, 3]; pb = sub @ B[:3, :3].T + B[:3, 3]
        d = float(np.linalg.norm(pa - pb, axis=1).max()) * 8.0          # RIG_WORLD has scale 8 -> metres
        if d > worst[0]:
            worst = (d, o.name, o.parent.name)
    return worst


res = {}
WINS = {"W1": (69.0, 88.0), "W2": (444.0, 466.0), "W3": (528.0, 547.0), "roll": (465.0, 483.0), "run": (3.0, 27.0)}
for wn, (a, b) in WINS.items():
    res[wn] = {}
    for h in (1.0, 0.5, 1.0 / 3.0, 0.2):
        times = set()
        n = int(round((b - a) / h))
        for k in range(n):
            ta = round(a + k * h, 6); tb = round(a + (k + 1) * h, 6); tm = round(a + (k + 0.5) * h, 6)
            times.update([ta, tb, tm])
        snaps = {t: snapshot(t) for t in sorted(times)}
        worst = (0.0, None, None, None)
        for k in range(n):
            ta = round(a + k * h, 6); tb = round(a + (k + 1) * h, 6); tm = round(a + (k + 0.5) * h, 6)
            e = err_at(ta, tb, tm, snaps)
            if e[0] > worst[0]:
                worst = (e[0], tm, e[1], e[2])
        res[wn][f"h={h:.3f} ({24 / h:.0f} fps)"] = [round(worst[0], 3), worst[1], worst[2], worst[3]]
        print(wn, h, worst, flush=True)
# largest per-frame local rotation step of each group in the windows (integer frames)
steps = {}
for wn, (a, b) in WINS.items():
    prev = None; best = {}
    for f in range(int(a), int(b) + 1):
        _, L = snapshot(float(f))
        if prev is not None:
            for g in groups:
                qa = prev[g.name].to_quaternion(); qb = L[g.name].to_quaternion()
                ang = math.degrees(qa.rotation_difference(qb).angle)
                if ang > best.get(g.name, (0, 0))[0]:
                    best[g.name] = (round(ang, 1), f)
        prev = L
    steps[wn] = dict(sorted(best.items(), key=lambda kv: -kv[1][0])[:6])
res["max_local_rot_step_per_frame"] = steps
json.dump(res, open(os.path.join(OUT, "probe3.json"), "w"), indent=1)
print("PROBE3_DONE")
