"""patch_mid34_look.py - stage 34 (mid3)'s look for the middle of every fold and unfold (Lambo finish round, wave 3b, role
midlook; the independent check's failure 1 in docs/status/check_lambo_final.md: "the fold's / unfold's middle looks like a torn
car": stage 34 alone = a grey exposed chassis / engine bay with pale parts, the 34 + 32 overlap = the car body with torn grey /
white chunks through its engine cover). A colour pass: no motion, no geometry, no new model. Textures only.

Idea: at the 34 <-> 32 meeting (the sidecars' both-solid swap keys) most of mid3's surface lies on the car's skin (58 % of its
triangles within 3 cm of it at the fold's meeting). Every mid3 texel ON or OUTSIDE the car's skin there takes the car's colour
class at that place (Miami Blue paint where the car is painted, dark graphite where the car is dark: louvres, rear, glass, tyres),
keeping mid3's own luminance detail; so in the overlap the parts that poke through the car body are the body's own colour, and in
the 34-alone frames mid3 reads as the car's blue panels and dark mechanics folding. Texels deeper inside the car (the engine bay,
the chassis) keep their colour unless pale / grey (-> dark graphite). The graphite section (M_Graphite_Mech_34, the round-7 fix)
is dark graphite unless on the car's skin. The robot (43) and the car (32) are untouched.

Two runtimes, one file:
  1. Blender 5.2 on the tag's master snapshot (the stage-34 texels in 3D at the meeting keys, nearest point on the car):
       memgate.py run --need 6 -- Blender -b --factory-startup --python-exit-code 1 \
           SourceArt/car/export/<tag>/_input/car_master_p10.blend --python Tools/blender/car/export/patch_mid34_look.py -- <tag>
       -> SourceArt/car/export/<tag>/patched/mid34/texels.npz
  2. python3 (numpy + PIL): the textures
       /opt/homebrew/bin/python3 Tools/blender/car/export/patch_mid34_look.py <tag>
       -> SourceArt/car/export/<tag>/patched/mid34/T_CarLook34_mid_basecolor.jpg (4096, sRGB, q95), T_CarLook34_mid_mask.png (2048,
          the SPEC_LAMBO 5.3 classes), mid34_report.json (inputs' sha256, every number), uv_decision.png (preview)
Unreal: Tools/ue/content/look_car.py (step tex + mis) puts both on MI_Car34 and MI_Graphite34 when mid34_report.json matches the
tag's export (sha256 of T_MS_Car34_basecolor.jpg / _mask.png and of the master snapshot); Tools/ue/content/reimport_car.sh runs
both steps in its "patch" step. Env: RJ_MID34_RES (decision grid, default 2048), RJ_MID34_KEYS (default
A_FoldDrive_L:34>32,A_UnfoldRun_R:32>34: the fold's / unfold's meeting; fold R = fold L within 0.3 cm, the fall's within 1.5 cm,
unfold L = unfold R within 1.4 cm)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, sys, time, hashlib

T0 = time.time()
ROOT = f"{RJ_ROOT}"
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
TAG = (ARGV[0] if ARGV else os.environ.get("RJ_CAR_TAG", "")).strip()
if not TAG:
    raise SystemExit("usage: patch_mid34_look.py <tag>  (python3)  |  Blender ... --python patch_mid34_look.py -- <tag>")
CH = f"{ROOT}/SourceArt/car/export/{TAG}"
OUT = f"{CH}/patched/mid34"
assert os.path.isdir(CH), CH
RES = int(os.environ.get("RJ_MID34_RES", "2048"))
KEYS = [k.strip() for k in os.environ.get("RJ_MID34_KEYS", "A_FoldDrive_L:34>32,A_UnfoldRun_R:32>34").split(",") if k.strip()]
MID = "34"
# --------------------------------------------------------------------- the look (numbers in docs/status/lambo_midlook.md)
P = {
    # the car's skin band: a texel whose signed distance to the car's surface at a meeting key is above SKIN_IN_M (m; + = outside)
    # takes the car's colour class there; a soft ramp over [SKIN_IN_M - SKIN_RAMP_M, SKIN_IN_M]
    "skin_in_m": -0.02, "skin_ramp_m": 0.02,
    # the car's colour class at the nearest point: its 5.3 mask class (paint -> paint; glass / rim / tyre / graphite -> dark); a
    # texel no class claims (Tripo ORM) by its basecolor: paint-like (hue 165-215, sat > 0.45, V > 0.25) -> paint, else dark; the
    # majority over a (2 * class_radius + 1)^2 neighbourhood of the car's class map at 1024 (so a louvre edge does not stripe mid3)
    "class_radius": 1,
    # a texel that pokes OUT of the car's skin (sd > protrude_m) where the car is dark but neither glass, tyre nor rim (the engine
    # cover's louvres, dark trim) on an upward face of the car (normal z > top_nz) is painted too: in the 34 + 32 overlap a dark
    # chunk through the blue engine cover reads as a hole, a blue one as the body's own panel settling
    "protrude_m": 0.01, "top_nz": 0.5,
    # Miami Blue: the car's paint (T_MS_Car32 paint texels: hue median 188.2, sat 0.97, V p10 / 50 / 90 = 0.357 / 0.725 / 0.953);
    # mid3's own luminance RANK -> V, so its shading and seams stay readable
    "paint_hsv": [188.2, 0.97], "paint_v_rank": [0.0, 0.1, 0.5, 0.9, 1.0], "paint_v": [0.22, 0.357, 0.725, 0.953, 0.98],
    # dark graphite (the look role's graphite tint; darker than its 0.08-0.42 so nothing reads as a grey chassis)
    "dark_tint": [0.957, 0.979, 1.0], "dark_v_rank": [0.0, 0.1, 0.5, 0.9, 1.0], "dark_v": [0.07, 0.10, 0.16, 0.24, 0.28],
    # pale = what the check saw as grey / white: not paint, V > 0.28 and sat < 0.45 (grey, white, the pale teal / khaki texels)
    "pale_v": 0.28, "pale_s": 0.45,
    # the 5.3 mask classes (R roughness, G metallic, B coat; 8-bit as in the export's masks)
    "mask_paint": [89, 179, 255], "mask_graphite": [128, 179, 26],
    "gutter_px": 8,
}


def sha(path, n=None):
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    return h[:n] if n else h


def tick(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def _mode():
    try:
        import bpy  # noqa: F401
        return "blender"
    except ImportError:
        return "prep"


# ===================================================================== 1. Blender: mid3's texels in 3D at the meeting keys
def blender_main():
    import bpy
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    sc = bpy.context.scene
    master = bpy.data.filepath
    mk = {m.name: m.frame for m in sc.timeline_markers}
    fps = 120
    clipdir = f"{CH}/_input/clips"
    objs = {st: sorted([o for o in bpy.data.collections[f"Stage_{st}"].objects if o.type == "MESH"], key=lambda o: o.name)
            for st in ("43", MID, "32")}

    def tris(st, uv=True):
        dg = bpy.context.evaluated_depsgraph_get()
        V, UV, S = [], [], []
        for o in objs[st]:
            oe = o.evaluated_get(dg)
            me = oe.to_mesh(); me.calc_loop_triangles()
            M = np.array(oe.matrix_world)
            co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            nt = len(me.loop_triangles)
            tv = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get("vertices", tv)
            V.append(co[tv.reshape(-1, 3)])
            if uv:
                tl = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get("loops", tl)
                luv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", luv)
                UV.append(luv.reshape(-1, 2)[tl.reshape(-1, 3)])
                tm = np.empty(nt, np.int64); me.loop_triangles.foreach_get("material_index", tm)
                sl = [1 if (ms.material and ms.material.name.startswith("M_Graphite")) else 0 for ms in o.material_slots]
                S.append(np.array([sl[m] for m in tm], np.int8) if nt else np.zeros(0, np.int8))
            oe.to_mesh_clear()
        return np.concatenate(V), (np.concatenate(UV) if uv else None), (np.concatenate(S) if uv else None)

    # the raster: every texel centre of the RES x RES grid inside a stage-34 UV triangle -> (triangle, barycentrics)
    sc.frame_set(mk[KEYS[0].split(":")[0]])
    _, UV34, SL34 = tris(MID)
    n = len(UV34)
    tri = np.full(RES * RES, -1, np.int32); b1 = np.zeros(RES * RES, np.float32); b2 = np.zeros(RES * RES, np.float32)
    for i in range(n):
        x = (UV34[i, :, 0] % 1.0) * RES; y = (1.0 - UV34[i, :, 1] % 1.0) * RES
        xa, xb = int(max(math.floor(x.min()), 0)), int(min(math.ceil(x.max()), RES - 1))
        ya, yb = int(max(math.floor(y.min()), 0)), int(min(math.ceil(y.max()), RES - 1))
        if xb < xa or yb < ya:
            continue
        gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-12:
            continue
        a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
        b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
        c = 1 - a - b
        ins = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4)
        if not ins.any():
            continue
        flat = (gy[ins].astype(np.int64) * RES + gx[ins].astype(np.int64))
        tri[flat] = i; b1[flat] = b[ins]; b2[flat] = c[ins]      # weights of corners 1 and 2 (corner 0 = a)
    idx = np.nonzero(tri >= 0)[0]
    T, B1, B2 = tri[idx], b1[idx], b2[idx]
    tick(f"raster {RES}: {len(idx)} texels in {n} triangles")
    res = {"res": RES, "idx": idx.astype(np.int32), "tri": T, "b1": B1, "b2": B2, "slot": SL34, "keys": np.array(json.dumps(KEYS)),
           "master": np.array(master), "master_sha256": np.array(sha(master))}
    for k in KEYS:
        clip, sw = k.split(":")
        js = json.load(open(f"{clipdir}/{clip}.json"))
        t = js["stage_fade"]["solid_keys_t"][sw][0]
        fr = mk[clip] + int(round(t * fps))
        a_, b_ = sw.split(">")
        partner = b_ if a_ == MID else a_
        sc.frame_set(fr)
        V34, _, _ = tris(MID, uv=False)
        VP, UVP, _ = tris(partner)
        Pt = V34[T, 0] * (1 - B1 - B2)[:, None] + V34[T, 1] * B1[:, None] + V34[T, 2] * B2[:, None]
        bvh = BVHTree.FromPolygons(VP.reshape(-1, 3).tolist(), np.arange(len(VP) * 3).reshape(-1, 3).tolist(), all_triangles=True)
        m = len(Pt)
        j = np.zeros(m, np.int64); loc = np.zeros((m, 3)); nrm = np.zeros((m, 3)); dist = np.zeros(m)
        for q in range(m):
            l_, n_, j_, d_ = bvh.find_nearest(Vector(Pt[q]))
            j[q] = j_; loc[q] = l_; nrm[q] = n_; dist[q] = d_
        sgn = np.sign(((Pt - loc) * nrm).sum(1)); sgn[sgn == 0] = 1
        A_, B_, C_ = VP[j, 0], VP[j, 1], VP[j, 2]
        v0, v1, v2 = B_ - A_, C_ - A_, loc - A_
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = d00 * d11 - d01 * d01; den = np.where(np.abs(den) > 1e-18, den, 1.0)
        w1 = (d11 * d20 - d01 * d21) / den; w2 = (d00 * d21 - d01 * d20) / den
        puv = UVP[j, 0] * (1 - w1 - w2)[:, None] + UVP[j, 1] * w1[:, None] + UVP[j, 2] * w2[:, None]
        res[f"{k}|frame"] = fr; res[f"{k}|partner"] = np.array(partner)
        res[f"{k}|sd"] = (sgn * dist).astype(np.float32); res[f"{k}|puv"] = puv.astype(np.float32)
        res[f"{k}|nz"] = nrm[:, 2].astype(np.float16)                    # the car's face normal (world z) at the nearest point
        tick(f"key {k} frame {fr} partner {partner}: sd p5/50/95 cm "
             f"{np.percentile(sgn * dist * 100, [5, 50, 95]).round(1).tolist()}, within skin band {float((sgn * dist > P['skin_in_m']).mean()):.3f}")
    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(f"{OUT}/texels.npz", **res)
    tick(f"MID34_TEXELS_DONE {OUT}/texels.npz")


# ===================================================================== 2. python3: the textures
def _hsv(a):
    import numpy as np
    mx = a.max(-1); mn = a.min(-1); d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.zeros_like(mx); m = d > 1e-9
    rr = m & (mx == r); gg = m & (mx == g) & ~rr; bb = m & ~rr & ~gg
    h[rr] = ((g - b)[rr] / d[rr]) % 6; h[gg] = ((b - r)[gg] / d[gg]) + 2; h[bb] = ((r - g)[bb] / d[bb]) + 4
    return h * 60, s, mx


def _hsv2rgb(H, S, V):
    import numpy as np
    c = V * S; hp = (H / 60.0) % 6; x = c * (1 - np.abs(hp % 2 - 1)); m = V - c
    z = np.zeros_like(c); r, g, b = z.copy(), z.copy(), z.copy()
    for k, (rr, gg, bb) in enumerate(((c, x, z), (x, c, z), (z, c, x), (z, x, c), (x, z, c), (c, z, x))):
        s_ = (hp >= k) & (hp < k + 1); r[s_], g[s_], b[s_] = rr[s_], gg[s_], bb[s_]
    return np.stack([r + m, g + m, b + m], -1)


def _rank(x):
    import numpy as np
    r = np.empty(len(x), np.float64); r[np.argsort(x, kind="stable")] = np.arange(len(x))
    return r / max(len(x) - 1, 1)


def prep():
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    tex = f"{CH}/textures"
    f_bc, f_mk = f"{tex}/T_MS_Car{MID}_basecolor.jpg", f"{tex}/T_MS_Car{MID}_mask.png"
    f_cbc, f_cmk = f"{tex}/T_MS_Car32_basecolor.jpg", f"{tex}/T_MS_Car32_mask.png"
    d = np.load(f"{OUT}/texels.npz", allow_pickle=True)
    res = int(d["res"]); idx, T = d["idx"], d["tri"]; slot = d["slot"][T]
    keys = json.loads(str(d["keys"]))
    rep = {"tag": TAG, "tool": "Tools/blender/car/export/patch_mid34_look.py", "params": P, "res": res, "keys": {},
           "inputs": {"master": str(d["master"]), "master_sha256": str(d["master_sha256"]),
                      f"T_MS_Car{MID}_basecolor.jpg": sha(f_bc), f"T_MS_Car{MID}_mask.png": sha(f_mk),
                      "T_MS_Car32_basecolor.jpg": sha(f_cbc), "T_MS_Car32_mask.png": sha(f_cmk),
                      "texels.npz": sha(f"{OUT}/texels.npz")}}
    # the car's colour class map (1024): 1 = paint, 0 = dark; Tripo-ORM texels by their basecolor; then a neighbourhood majority
    N = 1024
    cm = np.asarray(Image.open(f_cmk).convert("RGB").resize((N, N), Image.NEAREST))
    cb = np.asarray(Image.open(f_cbc).convert("RGB").resize((N, N), Image.BOX)).astype(np.float32) / 255.0
    h, s, v = _hsv(cb)
    classed = np.zeros((N, N), bool)
    paint = np.zeros((N, N), bool)
    keepdark = np.zeros((N, N), bool)
    for c in ("paint", "glass", "rim", "tyre", "graphite"):
        col = {"paint": (89, 179, 255), "glass": (13, 0, 255), "rim": (77, 230, 77), "tyre": (217, 0, 0), "graphite": (128, 179, 26)}[c]
        sel = np.all(cm == np.array(col, np.uint8), -1)
        classed |= sel
        if c == "paint":
            paint |= sel
        if c in ("glass", "rim", "tyre"):
            keepdark |= sel
    paint |= ~classed & (h >= 165) & (h <= 215) & (s > 0.45) & (v > 0.25)
    r = int(P["class_radius"])
    pp = np.pad(paint.astype(np.float32), r, mode="edge")
    share = sum(pp[dy:dy + N, dx:dx + N] for dy in range(2 * r + 1) for dx in range(2 * r + 1)) / float((2 * r + 1) ** 2)
    carpaint = share >= 0.5
    rep["car_class_paint_share"] = round(float(carpaint.mean()), 4)
    # per texel of the decision grid: the skin weight and the car's class (the key where mid3 lies closest to the car's skin)
    m = len(idx)
    w = np.zeros(m, np.float32); cls = np.zeros(m, bool); best = np.full(m, 1e9, np.float32)
    for k in keys:
        sd = d[f"{k}|sd"]; puv = d[f"{k}|puv"]
        wk = np.clip((sd - (P["skin_in_m"] - P["skin_ramp_m"])) / P["skin_ramp_m"], 0, 1)
        x = np.clip(((puv[:, 0] % 1.0) * N).astype(int), 0, N - 1); y = np.clip(((1.0 - puv[:, 1] % 1.0) * N).astype(int), 0, N - 1)
        ck = carpaint[y, x] | ((sd > P["protrude_m"]) & ~keepdark[y, x] & (d[f"{k}|nz"].astype(np.float32) > P["top_nz"]))
        take = (wk > w) | ((wk == w) & (wk > 0) & (np.abs(sd) < best))
        w[take] = wk[take]; cls[take] = ck[take]; best[take] = np.abs(sd[take])
        rep["keys"][k] = {"frame": int(d[f"{k}|frame"]), "partner": str(d[f"{k}|partner"]),
                          "sd_cm_p5_50_95": np.percentile(sd * 100, [5, 50, 95]).round(2).tolist(),
                          "skin_share": round(float((wk > 0.5).mean()), 4), "skin_paint_share": round(float(((wk > 0.5) & ck).mean()), 4)}
    # decision grids (RES): weight, car class, graphite slot; -1 = no triangle
    W = np.zeros(res * res, np.float32); C = np.zeros(res * res, np.int8); S = np.zeros(res * res, np.int8); COV = np.zeros(res * res, bool)
    W[idx] = w; C[idx] = cls; S[idx] = slot; COV[idx] = True
    W, C, S, COV = (a.reshape(res, res) for a in (W, C, S, COV))
    # mid3's basecolor (4096) and its classes
    bc = np.asarray(Image.open(f_bc).convert("RGB")).astype(np.float32) / 255.0
    H4 = bc.shape[0]; k4 = H4 // res
    up = lambda a: np.repeat(np.repeat(a, k4, 0), k4, 1)
    W4, C4, S4, COV4 = up(W), up(C), up(S), up(COV)
    h, s, v = _hsv(bc)
    lum = bc @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    own_paint = (h >= 165) & (h <= 215) & (s > 0.45) & (v > 0.25)
    pale = ~own_paint & (v > P["pale_v"]) & (s < P["pale_s"])
    skin_paint = COV4 & (W4 > 0) & (C4 == 1)
    skin_dark = COV4 & (W4 > 0) & (C4 == 0)
    # base (the inside rule): pale texels and the graphite section -> dark graphite; the rest keep their colour
    to_dark = COV4 & (pale | (S4 == 1) | skin_dark)
    to_paint = skin_paint & ~own_paint | (skin_paint & (S4 == 1))
    out = bc.copy()
    # dark graphite: luminance rank among the texels made dark -> dark_v, tinted
    sel = to_dark
    vd = np.interp(_rank(lum[sel]), P["dark_v_rank"], P["dark_v"]).astype(np.float32)
    dark_rgb = vd[:, None] * np.array(P["dark_tint"], np.float32)[None]
    wd = np.where(skin_dark[sel] & ~(pale | (S4 == 1))[sel], W4[sel], 1.0)[:, None]     # the skin ramp only where the rule is the skin
    out[sel] = bc[sel] * (1 - wd) + dark_rgb * wd
    # Miami Blue: luminance rank among the texels made paint -> paint_v
    sel = to_paint
    vp = np.interp(_rank(lum[sel]), P["paint_v_rank"], P["paint_v"]).astype(np.float32)
    paint_rgb = _hsv2rgb(np.full(sel.sum(), P["paint_hsv"][0], np.float32), np.full(sel.sum(), P["paint_hsv"][1], np.float32), vp)
    wp = W4[sel][:, None]
    out[sel] = out[sel] * (1 - wp) + paint_rgb * wp
    changed = to_dark | to_paint
    # gutters: the changed colours grow into the untouched texels around their islands (no old colour bleeds in at mips)
    filled = changed.copy()
    for _ in range(P["gutter_px"]):
        grow = ~COV4 & ~filled
        acc = np.zeros_like(out); cnt = np.zeros(out.shape[:2], np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = np.roll(np.roll(filled, dy, 0), dx, 1)
            acc += np.where(nb[..., None], np.roll(np.roll(out, dy, 0), dx, 1), 0); cnt += nb
        g = grow & (cnt > 0)
        out[g] = acc[g] / cnt[g][:, None]; filled |= g
    os.makedirs(OUT, exist_ok=True)
    # JPEG q95 4:4:4 like the export's basecolor (the .uasset keeps the source bytes: a PNG would be 12 MB in the repo)
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/T_CarLook{MID}_mid_basecolor.jpg", quality=95,
                                                                            subsampling=0)
    # mask (the export's 2048 grid): paint class where the texel block went (mostly) paint, graphite where it went dark
    mk = np.asarray(Image.open(f_mk).convert("RGB")).copy()
    km = H4 // mk.shape[0]
    red = lambda a: a.reshape(mk.shape[0], km, mk.shape[1], km).mean(axis=(1, 3))
    fp = red((to_paint & (W4 >= 0.5)).astype(np.float32)); fd = red((to_dark & ~(to_paint & (W4 >= 0.5))).astype(np.float32))
    fpg = red((filled & ~COV4).astype(np.float32))
    mk[fd >= 0.5] = P["mask_graphite"]; mk[fp >= 0.5] = P["mask_paint"]
    Image.fromarray(mk).save(f"{OUT}/T_CarLook{MID}_mid_mask.png")
    # preview of the decision (UV space, 1024): blue = Miami Blue, black = dark graphite (skin), grey = dark (inside rule), white = kept
    pv = np.full((H4, H4, 3), 40, np.uint8); pv[COV4] = (200, 200, 200)
    pv[to_dark] = (90, 90, 90); pv[to_dark & skin_dark] = (10, 10, 10); pv[to_paint] = (0, 170, 255)
    Image.fromarray(pv).resize((1024, 1024), Image.NEAREST).save(f"{OUT}/uv_decision.png")
    cov = COV4.sum()
    rep["texels"] = {"covered": int(cov), "to_paint": int(to_paint.sum()), "to_dark": int(to_dark.sum()),
                     "skin_paint": int(skin_paint.sum()), "skin_dark": int(skin_dark.sum()), "pale_before": int((pale & COV4).sum()),
                     "graphite_slot": int((S4 == 1).sum()), "gutter_filled": int((filled & ~COV4).sum())}
    h2, s2, v2 = _hsv(out)
    pale_after = COV4 & ~((h2 >= 165) & (h2 <= 215) & (s2 > 0.45) & (v2 > 0.25)) & (v2 > P["pale_v"]) & (s2 < P["pale_s"])
    rep["texels"]["pale_after"] = int(pale_after.sum())
    rep["mask_cells"] = {"paint": int((fp >= 0.5).sum()), "graphite": int(((fd >= 0.5) & ~(fp >= 0.5)).sum())}
    rep["outputs"] = {f: sha(f"{OUT}/{f}") for f in (f"T_CarLook{MID}_mid_basecolor.jpg", f"T_CarLook{MID}_mid_mask.png")}
    rep["seconds"] = round(time.time() - T0, 1)
    json.dump(rep, open(f"{OUT}/mid34_report.json", "w"), indent=1)
    tick("MID34_LOOK_DONE " + json.dumps(rep["texels"]))


if __name__ == "__main__":
    blender_main() if _mode() == "blender" else prep()
