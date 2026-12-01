#!/usr/bin/env python3
"""Robot Jet World horizon (m2_world): the far terrain around the 16.3 km landscape.

One low-poly mesh from the landscape edge (+-8128 m) out to +-40 km: the landscape's edge heights continue outward and
blend (over ~3 km) into a mountain ring 10-30 km from the centre (peaks ~1.0-1.6 km like the west range), north, east
and west; south of the extended coastline (layout.coast_y) it drops to a sea floor under the sea slab, which prep_world
stretches to 60 km. Vertex colours (LINEAR) match the landscape layers near the edge and fade toward a soft haze colour
with distance. A 16 m overlap row runs under the landscape (sunk 8 m) so no crack shows at the seam.

Usage: /opt/homebrew/bin/python3 Tools/world/far_terrain.py [--no-fbx]
  -> Tools/world/_work/far_mesh.npz, then headless Blender (memgate, --factory-startup) writes
     SourceArt/world/far/SM_FarTerrain.fbx (+ far.json, preview/far_terrain.png)
FBX axes as the city: file (x, y, z) = UE (x, -y, z), metres, pivot at the world origin.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
from terrain_noise import fbm, ridged, smoothstep, gauss_blur  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = os.path.join(ROOT, "SourceArt", "world")
OUT = os.path.join(W, "far")
WORK = os.path.join(ROOT, "Tools", "world", "_work")
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
MEMGATE = f"{RJ_ROOT}/Tools/memgate_opt.sh"
T0 = time.time()
E = -L.ORIGIN                 # 8128: landscape half size
FAR = 40000.0                 # mesh half size (m)
STEP_IN = 16.0                # spacing along the landscape edges (every 4th landscape vertex)
GROW = 1.18                   # outward spacing growth per ring ...
STEP_MAX = 300.0              # ... up to this (the ring's ridges need ~300 m quads)
SEA_FLOOR = -58.0
CHUNK_M = 10000.0             # FBX pieces (8 x 8 over +-40 km)

# film-graded landscape layer albedos (linear), = build_world.py GRADE targets
COL = {"grass": np.array([0.055, 0.085, 0.032]), "rock": np.array([0.16, 0.15, 0.14]),
       "snow": np.array([0.72, 0.75, 0.80]), "sand": np.array([0.30, 0.26, 0.19])}
HAZE = np.array([0.20, 0.23, 0.27])      # soft blue-grey the far ring fades toward (with the fog's own inscattering on top)


def log(*a):
    print(f"[far {time.time() - T0:6.1f}s]", *a, flush=True)


def axis():
    inner = np.arange(-E, E + 0.1, STEP_IN)
    out, s, v = [], STEP_IN, E
    while v < FAR:
        s = min(STEP_MAX, s * GROW)
        v = min(FAR, v + s)
        out.append(v)
    out = np.array(out)
    return np.concatenate([-out[::-1], inner, out])


def main():
    T = json.load(open(os.path.join(W, "terrain.json")))
    H = np.asarray(Image.open(os.path.join(W, T["heightmap"]))).astype(np.float32) * L.Z_STEP + L.Z_MIN
    MK = {k.lower(): np.asarray(Image.open(os.path.join(W, v))).astype(np.float32) / 255.0 for k, v in T["layers"].items()}
    ax = axis()
    n = len(ax)
    log("axis", n, "values; outer rings", int((n - int(2 * E / STEP_IN) - 1) / 2))
    X, Y = np.meshgrid(ax, ax)                     # [row = Y, col = X]
    # ---- landscape edge heights, extended outward (clamped to the square); smoothed along the edge with distance
    cx = np.clip(X, -E, E); cy = np.clip(Y, -E, E)

    def sample(A, xx, yy):
        fi = (xx + E) / L.QUAD; fj = (yy + E) / L.QUAD
        i0 = np.clip(np.floor(fi).astype(int), 0, L.SIZE - 2); j0 = np.clip(np.floor(fj).astype(int), 0, L.SIZE - 2)
        a = fi - i0; b = fj - j0
        return (A[j0, i0] * (1 - a) * (1 - b) + A[j0, i0 + 1] * a * (1 - b) + A[j0 + 1, i0] * (1 - a) * b
                + A[j0 + 1, i0 + 1] * a * b)

    # min over the 16 m segment so the seam row never pokes above the landscape between its vertices
    Hp = np.pad(H, 2, mode="edge")
    Hmin = H.copy()
    for dj in range(-2, 3):
        for di in range(-2, 3):
            Hmin = np.minimum(Hmin, Hp[2 + dj:2 + dj + L.SIZE, 2 + di:2 + di + L.SIZE])
    Hs = gauss_blur(H.astype(np.float64), 40).astype(np.float32)        # ~160 m blur for the far extrusion
    Hs2 = gauss_blur(H.astype(np.float64), 150).astype(np.float32)      # ~600 m
    dout = np.sqrt(np.clip(np.abs(X) - E, 0, None) ** 2 + np.clip(np.abs(Y) - E, 0, None) ** 2)
    e_raw = np.maximum(sample(Hmin, cx, cy), sample(H, cx, cy) - 3.0) - 0.3
    e_s1 = sample(Hs, cx, cy)
    e_s2 = sample(Hs2, cx, cy)
    edge = np.where(dout < 1e-3, e_raw,
                    np.where(dout < 600, e_raw + (e_s1 - e_raw) * smoothstep(0, 600, dout),
                             e_s1 + (e_s2 - e_s1) * smoothstep(600, 2500, dout)))
    # ---- the ring (land)
    wx = X + 2500.0 * fbm(X, Y, 14000.0, 3, 201)
    wy = Y + 2500.0 * fbm(X + 3000, Y - 7000, 14000.0, 3, 202)
    rd = ridged(wx, wy, 5200.0, 6, 203)
    belt = 0.65 + 0.35 * (0.5 + 0.5 * fbm(X, Y, 11000.0, 3, 204))
    r = np.sqrt(X * X + Y * Y)
    env = smoothstep(9000.0, 13000.0, r) * (1.0 - 0.45 * smoothstep(26000.0, 36000.0, r))
    low = 70.0 + 120.0 * (0.5 + 0.5 * fbm(X, Y, 6000.0, 4, 205))
    ring = low + env * belt * (120.0 + 1550.0 * rd ** 1.35)
    w = smoothstep(0.0, 3500.0, dout)
    Z = edge * (1 - w) + np.maximum(ring, edge * (1 - smoothstep(0.0, 9000.0, dout))) * w
    # ---- coast: sea south of the extended coastline, beaches/cliffs at it
    # the extended coastline: layout.coast_y at the landscape, bays and headlands (+-1.8 km) further out
    cyv = (np.vectorize(L.coast_y)(ax) + 1800.0 * fbm(ax, np.full_like(ax, 777.0), 16000.0, 4, 208)
           * smoothstep(8600.0, 15000.0, np.abs(ax)))[None, :]
    s = Y - cyv                                             # > 0 sea
    sea = -1.5 - np.minimum(SEA_FLOOR * -1 - 1.5, 2.5 + 0.03 * np.clip(s, 0, None))
    beach = -1.4 + 0.05 * np.clip(-s, 0, None)
    land = beach + (Z - beach) * smoothstep(0.0, 1400.0, -s)
    # land stays above the water; only the rivers' channels run on (filling in) for ~2.5 km past the north edge
    land = np.where(dout < 2500.0, land, np.maximum(land, -1.0))
    land = np.where(dout > 0, np.maximum(land, np.where(Y < -E, -6.0, -1.0)), land)
    Zc = np.where(s > 0, sea, land)
    blend_c = smoothstep(0.0, 2000.0, dout)                 # near the edge the landscape's own coast rules
    Z = Z * (1 - blend_c) + Zc * blend_c
    Z = np.where((dout > 0) & (s > 0), np.minimum(Z, -1.6), Z)            # the sea side of the extended coast stays sea
    # seam: edge row exact (-0.3 m); one overlap row 16 m inside, sunk 8 m under the landscape
    inner = (np.abs(X) < E - 1e-3) & (np.abs(Y) < E - 1e-3)
    Z = np.where(inner, sample(H, X, Y) - 8.0, Z)
    # ---- colours
    gy, gx = np.gradient(Z, ax, ax)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    nz = fbm(X, Y, 2500.0, 3, 206)
    snow = smoothstep(1050.0, 1250.0, Z + 120 * nz) * (1 - smoothstep(32, 45, slope))
    rock = np.clip(smoothstep(24.0, 36.0, slope + 6 * nz) + smoothstep(1250, 1500, Z), 0, 1) * (1 - snow)
    sand = (1 - smoothstep(2.0, 8.0, Z)) * (1 - rock) * (1 - snow)
    grass = np.clip(1 - rock - snow - sand, 0, 1)
    col = (grass[..., None] * COL["grass"] + rock[..., None] * COL["rock"] + snow[..., None] * COL["snow"]
           + sand[..., None] * COL["sand"])
    col *= (0.85 + 0.3 * (0.5 + 0.5 * fbm(X, Y, 3000.0, 3, 207)))[..., None]
    # near the seam: the landscape's own layer mix at the edge
    wts = [sample(MK[k], cx, cy) for k in ("grass", "rock", "snow", "sand")]
    cedge = sum(wk[..., None] * COL[k] for wk, k in zip(wts, ("grass", "rock", "snow", "sand")))
    ce = smoothstep(0.0, 2500.0, dout)[..., None]
    col = cedge * (1 - ce) + col * ce
    hz = (0.45 * smoothstep(4000.0, 22000.0, dout))[..., None]
    col = col * (1 - hz) + HAZE * hz
    # ---- faces (skip the landscape interior, keep the 16 m overlap ring)
    keep = np.ones((n - 1, n - 1), bool)
    xc = 0.5 * (ax[:-1] + ax[1:])
    inside_c = (np.abs(xc) < E - STEP_IN)
    keep &= ~(inside_c[:, None] & inside_c[None, :])
    # deep sea (all four corners below -25 m, > 2.5 km out) is dropped: the sea slab covers it
    zq = np.stack([Z[:-1, :-1], Z[:-1, 1:], Z[1:, 1:], Z[1:, :-1]], 0).max(0)
    dq = np.sqrt(np.clip(np.abs(xc)[None, :] - E, 0, None) ** 2 + np.clip(np.abs(xc)[:, None] - E, 0, None) ** 2)
    keep &= ~((zq < -25.0) & (dq > 2500.0))
    jj, ii = np.nonzero(keep)
    v00 = jj * n + ii
    faces = np.stack([v00, v00 + 1, v00 + n + 1, v00 + n], 1)
    used = np.unique(faces)
    remap = -np.ones(n * n, np.int64)
    remap[used] = np.arange(len(used))
    faces = remap[faces]
    # chunks of CHUNK_M (the FBX importer is slow on one 1M-triangle mesh; city-sized pieces import in seconds)
    ck = (np.floor((xc[ii] + FAR) / CHUNK_M).astype(int) * 100 + np.floor((xc[jj] + FAR) / CHUNK_M).astype(int))
    P = np.stack([X.ravel()[used], -Y.ravel()[used], Z.ravel()[used]], 1).astype(np.float32)   # FBX file space
    C = np.concatenate([col.reshape(-1, 3)[used], np.ones((len(used), 1))], 1).astype(np.float32)
    os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    for f_ in os.listdir(OUT):
        if f_.startswith("SM_FarTerrain") and f_.endswith(".fbx"):
            os.remove(os.path.join(OUT, f_))
    np.savez_compressed(os.path.join(WORK, "far_mesh.npz"), P=P, F=faces.astype(np.int32), C=C, K=ck.astype(np.int32))
    chunks = {}
    for k in np.unique(ck):
        chunks[f"SM_FarTerrain_{k // 100}_{k % 100}"] = int((ck == k).sum()) * 2
    # ---- report + seam check (edge vertices vs the landscape)
    on_edge = (np.abs(np.abs(X) - E) < 1e-3) & (np.abs(Y) <= E + 1e-3) | (np.abs(np.abs(Y) - E) < 1e-3) & (np.abs(X) <= E + 1e-3)
    seam = (Z - sample(H, cx, cy))[on_edge]
    outer = dout > 0
    rep = {"verts": int(len(used)), "faces_quads": int(len(faces)), "tris": int(2 * len(faces)), "half_size_m": FAR,
           "z_range_m": [round(float(Z.min()), 1), round(float(Z.max()), 1)],
           "ring_peak_m": round(float(Z[(r > 10000) & (r < 30000)].max()), 1),
           "ring_peaks_over_1000m_frac": round(float((Z[(r > 10000) & (r < 30000) & (s < -1500)] > 1000).mean()), 3),
           "seam_edge_minus_landscape_m": [round(float(seam.min()), 2), round(float(seam.max()), 2)],
           "land_below_water_outside_sea": int(((Z < -1.5) & (s < -50) & outer).sum()),
           "land_below_water_where": sorted(set(zip((X[(Z < -1.5) & (s < -50) & outer] // 2000 * 2000).astype(int).tolist(),
                                                    (Y[(Z < -1.5) & (s < -50) & outer] // 2000 * 2000).astype(int).tolist())))[:20],
           "rd_p50_p99": [round(float(np.percentile(rd, 50)), 3), round(float(np.percentile(rd, 99.5)), 3)],
           "colours": "LINEAR vertex colours: landscape layer mix at the edge -> slope/height layers -> 45 % haze at 22 km",
           "chunk_m": CHUNK_M, "chunks_tris": chunks,
           "fbx": "far/<chunk>.fbx", "collision": "None", "nanite": True, "distance_field": False,
           "notes": "file (x, y, z) = UE (x, -y, z) m; pivot at the origin; always loaded, no collision"}
    json.dump(rep, open(os.path.join(OUT, "far.json"), "w"), indent=1)
    log("report", json.dumps(rep))
    preview(X, Y, Z, col)
    return rep


def preview(X, Y, Z, col):
    """Top view of the far terrain + landscape (resampled to 1200 px over +-40 km)."""
    N = 1200
    g = np.linspace(-FAR, FAR, N)
    ax = X[0]
    ix = np.clip(np.searchsorted(ax, g) - 1, 0, len(ax) - 1)
    img = col[np.ix_(ix, ix)]
    zz = Z[np.ix_(ix, ix)]
    gy, gx = np.gradient(zz, g, g)
    lx, ly, lz = 0.5, -0.5, 0.707
    sh = np.clip((-gx * lx - gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1), 0, 1)
    rgb = np.clip((img / 0.3) ** (1 / 2.2) * (0.35 + 0.75 * sh[..., None]), 0, 1)
    rgb = np.where((zz < -1.5)[..., None], np.array([0.1, 0.25, 0.4]), rgb)
    Image.fromarray((rgb * 255).astype(np.uint8)).save(os.path.join(W, "preview", "far_terrain.png"))


def fbx():
    out = OUT
    cmd = ["/bin/bash", MEMGATE, "run", "--need", "4", "--", BLENDER, "-b", "--factory-startup",
           "--python", os.path.join(os.path.dirname(os.path.abspath(__file__)), "far_terrain_fbx.py"), "--",
           os.path.join(WORK, "far_mesh.npz"), out]
    log("blender:", " ".join(cmd[5:]))
    r = subprocess.run(cmd, capture_output=True, text=True)
    tail = "\n".join((r.stdout + r.stderr).splitlines()[-8:])
    log("blender rc", r.returncode, "\n" + tail)
    want = json.load(open(os.path.join(OUT, "far.json")))["chunks_tris"]
    got = [f for f in os.listdir(OUT) if f.startswith("SM_FarTerrain_") and f.endswith(".fbx")]
    if r.returncode != 0 or len(got) != len(want):
        raise SystemExit(f"FBX export failed ({len(got)} of {len(want)} chunks)")
    log("fbx chunks", len(got), round(sum(os.path.getsize(os.path.join(OUT, f)) for f in got) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
    if "--no-fbx" not in sys.argv:
        fbx()
