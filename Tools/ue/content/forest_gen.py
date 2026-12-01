"""m4_world: forest scatter for L_World (OUTSIDE Unreal: system python3 + numpy + PIL). Called by prep_world.py; also runnable
on its own (`/opt/homebrew/bin/python3 Tools/ue/content/forest_gen.py`) once heightmap + masks exist.

Why (m3 capture v2): the Forest start was "an open meadow with a few trees" and there was no forest along the mountain pass or
from altitude (103k trees in ~15 % patches). Now ~311k trees (m4 perf-tuned from 391k):
- a forest-ness field F (0..1): broad patch noise (smoothstep 0.15..0.55 of a 1400 m fbm), boosted in the hills (X > 2300, Y < -3700), along
  the mountain pass (the canyon corridor from the city edge to the west edge: floor banks, rims and slopes) and in valleys
  (ground below its 300 m neighbourhood), thinned on the SE mesa plain (meadows); dense cores, sparse natural edges.
- eligibility: z 2.5..1150 m (tree line fades 950..1150), >= 10 m from water, off beaches (sand < 0.3), snow < 0.1, rock < 0.55,
  slope < 36 deg, outside the city box (|X| <= 2120, Y -3650..5800), clear of the big rocks and of the test-start lanes.
- trees on a jittered 9.5 m grid kept with probability 0.8 F (closed canopy in the cores: crowns are 12-20 m wide); species in
  clusters (4 noise fields), interior trees taller.
- the Forest test start (forest_run): chosen here inside a forest, in an "open woodland" (keep probability capped at 0.32 within
  280 m: ~17 m between trunks, room to run with the odd trunk to slide around), 16 m clear around the start and a 100 m x 10 m
  lane ahead; written to forest.json "forest_start" (test_starts.py validates and publishes it).
- forest_mask.png (1024^2 over the landscape, 8-bit F * eligibility): the landscape material darkens the ground under forests
  (forest floor), so a forest reads as forest from several km even between crowns.
Output: _gen/forest.json (cells of flat 3x4 UE-metre matrices per proto, as before, plus "trunks": per cell flat
[x, y, z, scale] rows for the trunk colliders), _gen/forest_mask.png, _gen/forest_preview.png."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, sys, time
import numpy as np
from PIL import Image

R = f"{RJ_ROOT}"
W = f"{R}/SourceArt/world"
GEN = os.environ.get("RJ_FOREST_OUT", f"{R}/Tools/ue/content/_gen")
sys.path.insert(0, f"{R}/Tools/world")
import layout as LAY  # noqa: E402

SEED = 4065
CELL_M = 2000.0
SP = float(os.environ.get("RJ_FOREST_SP", "9.5"))   # jittered grid spacing (m)
KEEP = float(os.environ.get("RJ_FOREST_KEEP", "0.8"))   # keep probability at F = 1 (m4 perf: 0.92 -> 0.8)
CITY = (2120.0, -3650.0, 5800.0)
WOODLAND_R = 280.0             # open woodland around the Forest start
WOODLAND_KEEP = 0.32
START_CLEAR_R = 16.0
LANE = (100.0, 10.0)           # length, full width
MASK_RES = 1024
FT = tuple(float(v) for v in os.environ.get("RJ_FOREST_FT", "0.15,0.55").split(","))


def canyon_centre(X):
    return -1300.0 + 320.0 * np.sin(X / 700.0) + 120.0 * np.sin(X / 260.0 + 1.0)


def fbm(X, Y, O, scale, octaves, seed):
    r = np.random.default_rng(seed)
    v = np.zeros_like(X); amp, tot = 1.0, 0.0
    for _ in range(octaves):
        cell = scale
        n = int(math.ceil((-2 * O) / cell)) + 3
        lat = r.uniform(-1, 1, (n, n))
        fx = (X - O) / cell; fy = (Y - O) / cell
        x0 = np.clip(np.floor(fx).astype(int), 0, n - 2); y0 = np.clip(np.floor(fy).astype(int), 0, n - 2)
        tx = fx - x0; ty = fy - y0
        tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty)
        a = lat[y0, x0] * (1 - tx) + lat[y0, x0 + 1] * tx
        b = lat[y0 + 1, x0] * (1 - tx) + lat[y0 + 1, x0 + 1] * tx
        v += amp * (a * (1 - ty) + b * ty); tot += amp; amp *= 0.5; scale *= 0.5
    return v / tot * 1.6


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def box_blur(A, r):
    """separable box blur (radius r texels) via cumulative sums, edge-clamped."""
    out = A
    for ax in (0, 1):
        p = np.pad(out, [(r + 1, r) if a == ax else (0, 0) for a in (0, 1)], mode="edge")
        c = np.cumsum(p, axis=ax)
        hi = np.take(c, np.arange(2 * r + 1, p.shape[ax]), axis=ax)
        lo = np.take(c, np.arange(0, p.shape[ax] - 2 * r - 1), axis=ax)
        out = (hi - lo) / (2 * r + 1)
    return out


def run(H=None, MASK=None, T=None, log=print):
    t0 = time.time()
    if T is None:
        T = json.load(open(f"{W}/terrain.json"))
    N = T["size"]; Q = T["quad_m"]; O = T["origin_m"][0]
    Image.MAX_IMAGE_PIXELS = None
    if H is None:
        H = np.asarray(Image.open(f"{W}/{T['heightmap']}")).astype(np.float64) * T["z_step_m"] + T["z_min_m"]
    if MASK is None:
        MASK = {k: np.asarray(Image.open(f"{W}/{v}")).astype(np.float32) / 255.0 for k, v in T["layers"].items()}
    gy, gx = np.gradient(H, Q)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    # water distance proxy: cells at/below the water + 0.6 m, dilated 10 m (box) -> near-water mask
    wet = (H < LAY.WATER_Z + 0.6).astype(np.float32)
    near_wet = box_blur(wet, 3) > 0.0
    # valleys: ground below its ~300 m neighbourhood (coarse grid for speed)
    Hc = H[::8, ::8]
    Hb = box_blur(Hc, 9)
    valley_c = np.clip((Hb - Hc - 6.0) / 30.0, 0.0, 1.0)
    rng = np.random.default_rng(SEED)

    # ---- candidates
    g = np.arange(O + SP / 2, -O, SP)
    XX, YY = np.meshgrid(g, g)
    XX = (XX + rng.uniform(-0.42, 0.42, XX.shape) * SP).ravel()
    YY = (YY + rng.uniform(-0.42, 0.42, YY.shape) * SP).ravel()
    ii = np.clip(np.round((XX - O) / Q).astype(int), 0, N - 1)
    jj = np.clip(np.round((YY - O) / Q).astype(int), 0, N - 1)
    fi = (XX - O) / Q; fj = (YY - O) / Q
    i0 = np.clip(np.floor(fi).astype(int), 0, N - 2); j0 = np.clip(np.floor(fj).astype(int), 0, N - 2)
    a = fi - i0; b = fj - j0
    z = H[j0, i0] * (1 - a) * (1 - b) + H[j0, i0 + 1] * a * (1 - b) + H[j0 + 1, i0] * (1 - a) * b + H[j0 + 1, i0 + 1] * a * b
    sl = slope[jj, ii]
    grass, rock, snow, sand = (MASK[k][jj, ii] for k in ("Grass", "Rock", "Snow", "Sand"))
    val = valley_c[np.clip(jj // 8, 0, valley_c.shape[0] - 1), np.clip(ii // 8, 0, valley_c.shape[1] - 1)]

    # ---- forest-ness
    n1 = fbm(XX, YY, O, 1400.0, 4, 11)
    F = sstep(FT[0], FT[1], n1)                                             # patch noise, soft edges
    hills = sstep(2100.0, 2600.0, XX) * sstep(-3400.0, -3900.0, YY)
    dpass = np.abs(YY - canyon_centre(XX))
    pas = sstep(-2000.0, -2400.0, XX) * sstep(1400.0, 700.0, dpass)        # the pass corridor (city edge -> west edge)
    plain = sstep(2900.0, 3300.0, XX) * sstep(-500.0, -200.0, YY)          # SE mesa plain: more meadow
    F = np.clip(F + 0.35 * hills + 0.55 * pas + 0.35 * val - 0.25 * plain, 0.0, 1.0)
    # eligibility (soft where it can be)
    E = (sstep(2.5, 6.0, z) * sstep(1150.0, 950.0, z) * sstep(36.0, 30.0, sl) * sstep(0.55, 0.40, rock)
         * sstep(0.30, 0.15, sand) * (snow < 0.1) * ~near_wet[jj, ii])
    city = (np.abs(XX) <= CITY[0]) & (YY >= CITY[1]) & (YY <= CITY[2])
    E = E * ~city * sstep(0.30, 0.45, grass + 0.5 * rock)
    # big rocks: no trunk inside a big rock's footprint
    Rk = json.load(open(f"{W}/rocks/rock_instances.json"))
    blocked = np.zeros(len(XX), bool)
    ng = len(g)
    n_rock = 0
    for e in Rk["entries"]:
        if e.get("role") != "big":
            continue
        sz = Rk["meta"][e["glb"].replace(".glb", "")]["size_m_yup"]
        A = np.asarray(e["transforms"]).reshape(-1, 12)
        s = np.linalg.norm(A[:, [0, 4, 8]], axis=1)
        rad = s * max(sz[0], sz[2]) * 0.55 + 1.0
        for k in range(len(A)):
            x, y, rr = A[k, 3], A[k, 7], rad[k]
            c0, c1 = int((x - rr - O) // SP) - 1, int((x + rr - O) // SP) + 2
            r0, r1 = int((y - rr - O) // SP) - 1, int((y + rr - O) // SP) + 2
            c0, r0 = max(c0, 0), max(r0, 0); c1, r1 = min(c1, ng), min(r1, ng)
            if c0 >= c1 or r0 >= r1:
                continue
            idx = (np.arange(r0, r1)[:, None] * ng + np.arange(c0, c1)[None, :]).ravel()
            blocked[idx[np.hypot(XX[idx] - x, YY[idx] - y) < rr]] = True
            n_rock += 1
    E = E * ~blocked

    # ---- test starts kept clear (Mountain / Coast / Street lanes), from the current test_starts.json
    lanes = []
    try:
        for s_ in json.load(open(f"{W}/test_starts.json"))["starts"]:
            if s_["ground"] and s_["tag"] in ("Mountain", "Coast"):
                lanes.append((s_["loc_m"][0], s_["loc_m"][1], s_["yaw_deg"]))
    except Exception as ex:   # first build: no starts yet
        log("no test_starts.json", ex)

    def clear_lane(x, y, yaw, length, width, radius):
        ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        rx, ry = XX - x, YY - y
        al = rx * ux + ry * uy; off = np.abs(-rx * uy + ry * ux)
        return ((al > -radius) & (al < length) & (off < width / 2)) | (np.hypot(rx, ry) < radius)

    for x, y, yaw in lanes:
        E = E * ~clear_lane(x, y, yaw, 160.0, 16.0, 45.0)

    D = F * E

    # ---- the Forest start: inside a forest (hills), gentle ground, then open woodland + lane
    Dc = D.reshape(len(g), len(g))
    Db = box_blur(Dc, 30)                                                   # ~480 m mean density
    cand = []
    inbox = ((g[None, :] > 2600) & (g[None, :] < 7600) & (g[:, None] > -7600) & (g[:, None] < -3900)).ravel()
    order = np.argsort(-np.where(inbox, Db.ravel(), -1.0))
    for k in order[:20000]:
        r_, c_ = divmod(int(k), len(g))
        x, y = g[c_], g[r_]
        j, i = int(round((y - O) / Q)), int(round((x - O) / Q))
        s_loc = float(slope[j - 4:j + 5, i - 4:i + 5].max())
        if not (3.0 <= s_loc <= 12.0) or H[j, i] < 20.0:
            continue
        cand.append((float(Db[r_, c_]), x, y, s_loc))
        if len(cand) > 300:
            break
    best = None
    for score, x, y, s_loc in cand:
        for yaw in range(0, 360, 15):
            ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            ok = True
            for t in (20, 40, 60, 80, 100):
                jx, ix = int(round((y + uy * t - O) / Q)), int(round((x + ux * t - O) / Q))
                if slope[jx - 2:jx + 3, ix - 2:ix + 3].max() > 14.0:
                    ok = False; break
            if ok and (best is None or score - 0.002 * abs(s_loc - 8) > best[0]):
                best = (score - 0.002 * abs(s_loc - 8), x, y, yaw, s_loc)
    _, fx_, fy_, fyaw, fslope = best
    dist_s = np.hypot(XX - fx_, YY - fy_)
    keep_p = np.minimum(KEEP * D, np.where(dist_s < WOODLAND_R, WOODLAND_KEEP + (KEEP - WOODLAND_KEEP) * sstep(WOODLAND_R * 0.6, WOODLAND_R, dist_s), 1.0))
    keep_p = keep_p * ~clear_lane(fx_, fy_, fyaw, LANE[0], LANE[1], START_CLEAR_R)
    keep = rng.uniform(0, 1, keep_p.shape) < keep_p
    log("forest start", round(fx_, 1), round(fy_, 1), "yaw", fyaw, "slope", round(fslope, 1))

    # ---- trees
    Xk, Yk, zk, Fk = XX[keep], YY[keep], z[keep], F[keep]
    n = len(Xk)
    sp_noise = np.stack([fbm(Xk, Yk, O, 700.0, 2, 30 + s) for s in range(4)], 1) + rng.uniform(-0.5, 0.5, (n, 4))
    species = np.argmax(sp_noise, 1)
    yaw = rng.uniform(0, 2 * math.pi, n)
    scl = rng.uniform(1.0, 1.45, n) + 0.35 * np.clip(Fk, 0, 1) * rng.uniform(0.5, 1.0, n)   # 1.0..1.8, cores taller
    zc = zk - 0.35
    cells = {}
    trunks = {}
    c_ = np.cos(yaw) * scl; s_ = np.sin(yaw) * scl
    keys = [f"{int(math.floor(x / CELL_M))}_{int(math.floor(y / CELL_M))}" for x, y in zip(Xk, Yk)]
    for k in range(n):
        row = [round(float(v), 3) for v in (c_[k], -s_[k], 0.0, Xk[k], s_[k], c_[k], 0.0, Yk[k], 0.0, 0.0, scl[k], zc[k])]
        d = cells.setdefault(keys[k], {})
        for part in ("wood", "leaves"):
            d.setdefault(f"tree_{int(species[k])}_{part}", []).extend(row)
        trunks.setdefault(keys[k], []).extend([round(float(Xk[k]), 2), round(float(Yk[k]), 2), round(float(zc[k]), 2), round(float(scl[k]), 3)])
    start = {"loc_m": [round(float(fx_), 2), round(float(fy_), 2)], "yaw_deg": float(fyaw), "slope_deg": round(fslope, 1),
             "woodland_r_m": WOODLAND_R, "woodland_keep": WOODLAND_KEEP, "clear_r_m": START_CLEAR_R, "lane_m": list(LANE)}
    out = {"cell_m": CELL_M, "count": int(n), "seed": SEED, "spacing_m": SP, "forest_start": start,
           "rules": "m4_world forest-ness F = patch noise (1400 m, smoothstep 0.15..0.55) + hills 0.35 + pass corridor 0.55 + valleys 0.35 - SE plain "
                    "0.25; eligible z 2.5..1150 m, >= 10 m from water, sand < 0.3, snow < 0.1, rock < 0.55, slope < 36 deg, outside "
                    "the city box |X| <= 2120 Y -3650..5800, off big rocks and start lanes; jittered 9.5 m grid kept with p = 0.8 F; "
                    "open woodland (p <= 0.32) within 280 m of the Forest start + 100 x 10 m lane; species in 700 m clusters; "
                    "scale 1.0..1.8 (cores taller); base sunk 0.35 m",
           "trunk_collider": "per tree [x, y, z_base, scale] (UE m); collider = trunk cylinder r 0.32 m x scale, 0..4.2 m x scale",
           "cells": cells, "trunks": trunks}
    json.dump(out, open(f"{GEN}/forest.json", "w"))
    # ---- forest mask (forest floor) for the landscape material: F * E on a 1024^2 grid over the landscape (row = Y)
    mres = MASK_RES
    Fg = (F * E).reshape(len(g), len(g))
    yy = (np.arange(mres) + 0.5) / mres * len(g)
    idx = np.clip(yy.astype(int), 0, len(g) - 1)
    Mk = Fg[np.ix_(idx, idx)]
    Mk = box_blur(Mk, 1)
    Image.fromarray(np.clip(Mk * 255.0, 0, 255).astype(np.uint8)).save(f"{GEN}/forest_mask.png")
    # ---- preview (<= 1600 px): height shade, trees green, starts red
    img = np.zeros((1000, 1000, 3), np.uint8)
    hs = np.asarray(Image.fromarray(((H - H.min()) / (H.max() - H.min()) * 255).astype(np.uint8)).resize((1000, 1000)))
    img[..., 0] = img[..., 1] = img[..., 2] = hs // 2
    px = ((Xk - O) / (-2 * O) * 999).astype(int); py = ((Yk - O) / (-2 * O) * 999).astype(int)
    cnt = np.zeros((1000, 1000), np.float32)
    np.add.at(cnt, (py, px), 1.0)
    cap = (16.256 / SP) ** 2 * KEEP                                         # trees per pixel in a full-density core
    a_ = np.clip(cnt / cap, 0.0, 1.0)[..., None]
    img = (img * (1 - a_) + np.array([40, 190, 60]) * a_).astype(np.uint8)
    for x, y in [(fx_, fy_)] + [(l[0], l[1]) for l in lanes]:
        cx, cy = int((x - O) / (-2 * O) * 999), int((y - O) / (-2 * O) * 999)
        img[max(cy - 4, 0):cy + 5, max(cx - 4, 0):cx + 5] = (230, 40, 40)
    Image.fromarray(img).save(f"{GEN}/forest_preview.png")
    stats = {"trees": int(n), "cells": len(cells), "big_rocks": n_rock, "start": start,
             "species": np.bincount(species, minlength=4).tolist(), "seconds": round(time.time() - t0, 1)}
    log("forest", json.dumps(stats))
    return stats


if __name__ == "__main__":
    run()
