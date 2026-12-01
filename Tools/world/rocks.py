#!/usr/bin/env python3
"""Robot Jet World rocks (m2_world): copy CC0 Poly Haven rock scans from ~/CretaceaBlackout/assets/rocks into
SourceArt/world/rocks/ (licence in LICENCES.md) and scatter them on slopes and the mountains ->
SourceArt/world/rocks/rock_instances.json (same layout as city_instances.json: UE-metre 3x4 row-major matrices per proto).

Only closed scans are used (the open-backed rock_face / coastal_cliff shells would show their hollow backs at random
yaw). Small rocks (0.5-2.8 m) are RJ_Prop (overlap: dust/scrape), big ones (5-26 m) RJ_World (block robot, jet, camera).
Rules: outside the city box (|X| <= 2300, Y -3800..5900), out of the water (z > water + 0.6), off the beaches (sand < 0.5),
clear of every test start (45 m) and of the ground starts' 90 m run lanes; small rocks follow slope (> 12 deg) and the
rock mask, sit on the ground tilted half way to its normal; big rocks follow steep slopes (> 26 deg), the rock mask and
the mountains (z > 300), sunk to the lowest ground under their footprint. Seeded (4065): re-runs give the same scatter.
Run after make_terrain.py and test_starts.py:  /opt/homebrew/bin/python3 Tools/world/rocks.py
"""
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = os.path.join(ROOT, "SourceArt", "world")
OUT = os.path.join(W, "rocks")
SRC = os.path.expanduser("~/CretaceaBlackout/assets")
SEED = 4065
USE = {  # id -> role(s)
    "boulder_01": ("small", "big"),
    "namaqualand_boulder_02": ("small",),
    "namaqualand_boulder_03": ("small", "big"),
    "namaqualand_boulder_04": ("small", "big"),
    "mountainside": ("big",),
}
SMALL_H = (0.5, 2.8)
BIG_H = (5.0, 26.0)
CULL_SMALL_M = 900.0
CULL_BIG_M = 0.0          # never culled (Nanite)


def copy_assets():
    man = json.load(open(os.path.join(SRC, "materials_manifest.json")))
    meta = {}
    lic = ["# Rock scans (CC0)", "", "Copied by `Tools/world/rocks.py` from `~/CretaceaBlackout/assets/rocks/` (that project's",
           "`materials_manifest.json`). All are Poly Haven scans under **CC0 1.0** (public domain); credit is optional and",
           "given here.", "", "| file | source | authors | licence | size (m, y-up) | triangles |", "|---|---|---|---|---|---|"]
    for r in man["rocks"]:
        if r["id"] not in USE:
            continue
        src = os.path.join(SRC, "rocks", r["id"], r["id"] + ".glb")
        dst = os.path.join(OUT, r["id"] + ".glb")
        if not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)):
            shutil.copy2(src, dst)
        meta[r["id"]] = {"glb": r["id"] + ".glb", "size_m_yup": r["size_m_xyz_yup"], "aabb_min_m_yup": r["aabb_min_m"],
                         "aabb_max_m_yup": r["aabb_max_m"], "triangles": r["triangles"], "url": r["url"],
                         "license": r["license"], "authors": list(r["authors"])}
        lic.append(f"| `{r['id']}.glb` | {r['url']} | {', '.join(r['authors'])} | {r['license']} | "
                   f"{' x '.join(str(v) for v in r['size_m_xyz_yup'])} | {r['triangles']:,} |")
    lic += ["", "Textures (2k diffuse / normal (OpenGL) / roughness) are embedded in each GLB."]
    open(os.path.join(OUT, "LICENCES.md"), "w").write("\n".join(lic) + "\n")
    return meta


def mat(yaw, scl, nrm=None, tilt_frac=0.0, rng=None):
    """3x3 rotation*scale: yaw about Z, then (optionally) tilt toward the ground normal by tilt_frac."""
    c, s = math.cos(yaw), math.sin(yaw)
    R = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    if nrm is not None and tilt_frac > 0:
        z = np.array([0.0, 0.0, 1.0])
        n = np.asarray(nrm, float); n /= np.linalg.norm(n)
        ax = np.cross(z, n); sa = np.linalg.norm(ax)
        if sa > 1e-6:
            ang = math.asin(min(1.0, sa)) * tilt_frac
            k = ax / sa
            K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
            Rt = np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
            R = Rt @ R
    return R * scl


def main():
    os.makedirs(OUT, exist_ok=True)
    meta = copy_assets()
    T = json.load(open(os.path.join(W, "terrain.json")))
    H = np.asarray(Image.open(os.path.join(W, T["heightmap"]))).astype(np.float64) * L.Z_STEP + L.Z_MIN
    MK = {k: np.asarray(Image.open(os.path.join(W, v))).astype(np.float32) / 255.0 for k, v in T["layers"].items()}
    gy, gx = np.gradient(H, L.QUAD)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    starts = json.load(open(os.path.join(W, "test_starts.json")))["starts"]
    rng = np.random.default_rng(SEED)

    def at(A, x, y):
        i = np.clip(np.round((x - L.ORIGIN) / L.QUAD).astype(int), 0, L.SIZE - 1)
        j = np.clip(np.round((y - L.ORIGIN) / L.QUAD).astype(int), 0, L.SIZE - 1)
        return A[j, i]

    def keep_out(x, y):
        bad = (np.abs(x) <= 2300.0) & (y >= -3800.0) & (y <= 5900.0)
        for s in starts:
            sx, sy, _ = s["loc_m"]
            bad |= np.hypot(x - sx, y - sy) < 45.0
            if s["ground"]:
                ux, uy = math.cos(math.radians(s["yaw_deg"])), math.sin(math.radians(s["yaw_deg"]))
                along = (x - sx) * ux + (y - sy) * uy
                off = np.abs(-(x - sx) * uy + (y - sy) * ux)
                bad |= (along > 0) & (along < 90.0) & (off < 12.0)
        return bad

    def candidates(spacing):
        g = np.arange(L.ORIGIN + spacing / 2, -L.ORIGIN - 10.0, spacing)
        X, Y = np.meshgrid(g, g)
        X = (X + rng.uniform(-0.45, 0.45, X.shape) * spacing).ravel()
        Y = (Y + rng.uniform(-0.45, 0.45, Y.shape) * spacing).ravel()
        m = (np.abs(X) < -L.ORIGIN - 40) & (np.abs(Y) < -L.ORIGIN - 40)
        return X[m], Y[m]

    out = {}
    # ---------------------------------------------------------------- small rocks
    X, Y = candidates(20.0)
    z = at(H, X, Y); sl = at(slope, X, Y); rk = at(MK["Rock"], X, Y); sd = at(MK["Sand"], X, Y); sn = at(MK["Snow"], X, Y)
    dens = 0.035 * np.clip((sl - 12.0) / 14.0, 0, 1) + 0.08 * rk
    dens *= (z > L.WATER_Z + 0.6) & (sd < 0.5) & (sn < 0.6) & ~keep_out(X, Y)
    k = rng.uniform(0, 1, len(X)) < dens
    X, Y, z, sl = X[k], Y[k], z[k], sl[k]
    small_ids = [r for r, roles in USE.items() if "small" in roles]
    pick = rng.integers(0, len(small_ids), len(X))
    for n in range(len(X)):
        rid = small_ids[pick[n]]
        m_ = meta[rid]
        h = rng.uniform(*SMALL_H) ** 1.0
        scl = h / m_["size_m_yup"][1]
        j = int(round((Y[n] - L.ORIGIN) / L.QUAD)); i = int(round((X[n] - L.ORIGIN) / L.QUAD))
        nrm = (-gx[j, i], -gy[j, i], 1.0)
        M = mat(rng.uniform(0, 2 * math.pi), scl, nrm, 0.5)
        zb = z[n] - 0.25 * h + (-m_["aabb_min_m_yup"][1]) * scl
        row = [M[0, 0], M[0, 1], M[0, 2], X[n], M[1, 0], M[1, 1], M[1, 2], Y[n], M[2, 0], M[2, 1], M[2, 2], zb]
        out.setdefault((rid, "small"), []).append([round(float(v), 4) for v in row])
    n_small = len(X)
    # ---------------------------------------------------------------- big rocks
    X, Y = candidates(55.0)
    z = at(H, X, Y); sl = at(slope, X, Y); rk = at(MK["Rock"], X, Y); sd = at(MK["Sand"], X, Y)
    dens = (0.22 * np.clip((sl - 26.0) / 14.0, 0, 1) + 0.16 * rk) * (0.35 + 0.65 * np.clip((z - 120.0) / 400.0, 0, 1))
    dens *= (z > L.WATER_Z + 2.0) & (sd < 0.5) & ~keep_out(X, Y)
    k = rng.uniform(0, 1, len(X)) < dens
    X, Y, z, sl = X[k], Y[k], z[k], sl[k]
    big_ids = [r for r, roles in USE.items() if "big" in roles]
    wts = np.array([3.0 if r == "mountainside" else 1.0 for r in big_ids]); wts /= wts.sum()
    pick = rng.choice(len(big_ids), len(X), p=wts)
    for n in range(len(X)):
        rid = big_ids[pick[n]]
        m_ = meta[rid]
        h = rng.uniform(*BIG_H) * (1.25 if rid == "mountainside" else 1.0)
        scl = h / m_["size_m_yup"][1]
        rad = 0.5 * max(m_["size_m_yup"][0], m_["size_m_yup"][2]) * scl
        # lowest ground under the footprint (centre + 8 points on the radius * 0.8)
        pts = [(X[n], Y[n])] + [(X[n] + 0.8 * rad * math.cos(a), Y[n] + 0.8 * rad * math.sin(a)) for a in np.arange(8) * math.pi / 4]
        zmin = min(float(at(H, np.array(px), np.array(py))) for px, py in pts)
        yaw = rng.uniform(0, 2 * math.pi)
        if rid == "mountainside":
            # an open-backed slope scan: net area normal (0.08, 0.23, 0.96) in the GLB = +Z (glTF) = local +Y after the
            # UE glTF import (UE (x, y, z) = glTF (x, z, y), checked from the imported bounds). Local +Y faces downhill,
            # the open back goes into the hill: yaw = downhill - 90 deg.
            j = int(round((Y[n] - L.ORIGIN) / L.QUAD)); i = int(round((X[n] - L.ORIGIN) / L.QUAD))
            yaw = math.atan2(-gy[j, i], -gx[j, i]) - math.pi / 2 + rng.uniform(-0.35, 0.35)
        M = mat(yaw, scl)
        tilt = mat(0.0, 1.0, (rng.normal(0, 0.12), rng.normal(0, 0.12), 1.0), 1.0)
        M = tilt @ M
        zb = zmin - 0.18 * h + (-m_["aabb_min_m_yup"][1]) * scl
        row = [M[0, 0], M[0, 1], M[0, 2], X[n], M[1, 0], M[1, 1], M[1, 2], Y[n], M[2, 0], M[2, 1], M[2, 2], zb]
        out.setdefault((rid, "big"), []).append([round(float(v), 4) for v in row])
    n_big = len(X)
    entries = []
    for (rid, role), rows in sorted(out.items()):
        entries.append({"proto": f"SM_Rock_{rid}", "glb": meta[rid]["glb"], "role": role,
                        "collision": "RJ_World" if role == "big" else "RJ_Prop",
                        "cull_m": CULL_BIG_M if role == "big" else CULL_SMALL_M, "count": len(rows),
                        "transforms": [v for r in rows for v in r]})
    json.dump({"made_by": "Tools/world/rocks.py", "seed": SEED, "units": "UE metres; transforms flat 3x4 row-major per "
               "instance (rotation*scale | translation), mesh base at local z = aabb_min_y (glTF y-up -> UE z-up)",
               "meta": meta, "counts": {"small": n_small, "big": n_big}, "entries": entries},
              open(os.path.join(OUT, "rock_instances.json"), "w"))
    print("rocks small", n_small, "big", n_big, {f"{e['proto']}/{e['role']}": e["count"] for e in entries})
    preview(H, out)


def preview(H, out):
    f = 4
    h = H[::f, ::f]
    n = h.shape[0]
    g = np.clip((h + 60) / 1500.0, 0, 1)
    img = np.stack([g * 0.6 + 0.2] * 3, -1)
    img = np.where((h < L.WATER_Z)[..., None], np.array([0.1, 0.25, 0.4]), img)
    for (rid, role), rows in out.items():
        a = np.asarray(rows)
        px = np.clip(((a[:, 3] - L.ORIGIN) / (L.QUAD * f)).astype(int), 0, n - 1)
        py = np.clip(((a[:, 7] - L.ORIGIN) / (L.QUAD * f)).astype(int), 0, n - 1)
        img[py, px] = (1.0, 0.25, 0.1) if role == "big" else (1.0, 0.9, 0.2)
    Image.fromarray((img * 255).astype(np.uint8)).save(os.path.join(W, "preview", "rocks_topview.png"))


if __name__ == "__main__":
    main()
