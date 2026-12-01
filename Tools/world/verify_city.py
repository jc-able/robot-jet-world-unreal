#!/usr/bin/env python3
"""Checks on the exported city against the terrain (pure Python): lamp arms over the road, the tower footprint on flat
ground, street-level instances on the ground and out of the water, proto coverage. Writes city/verify.json and a preview.

Usage: /opt/homebrew/bin/python3 Tools/world/verify_city.py [SourceArt/world]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "SourceArt", "world")
C = os.path.join(W, "city")

t = json.load(open(os.path.join(W, "terrain.json")))
H = t["z_min_m"] + np.array(Image.open(os.path.join(W, t["heightmap"]))).astype(np.float32) * t["z_step_m"]
inst = json.load(open(os.path.join(C, "city_instances.json")))
meshes = json.load(open(os.path.join(C, "city_meshes.json")))["meshes"]


def terrain_z(X, Y):
    """Bilinear terrain height at UE metres."""
    fi = (np.asarray(X) - L.ORIGIN) / L.QUAD; fj = (np.asarray(Y) - L.ORIGIN) / L.QUAD
    i = np.clip(np.floor(fi).astype(int), 0, L.SIZE - 2); j = np.clip(np.floor(fj).astype(int), 0, L.SIZE - 2)
    u = np.clip(fi - i, 0, 1); v = np.clip(fj - j, 0, 1)
    return (H[j, i] * (1 - u) * (1 - v) + H[j, i + 1] * u * (1 - v) + H[j + 1, i] * (1 - u) * v + H[j + 1, i + 1] * u * v)


def rows():
    r = [(-92.0, 150.0)]; y = 168.0
    while y < 1400:
        r.append((y, y + 62.0)); y += 80.0
    k = 1
    while True:
        top = -110.0 - 80 * (k - 1); bot = -92.0 - 80 * k
        if bot < -3300:
            break
        r.append((bot, top)); k += 1
    return sorted(r)


GAPS = [(a[1], b[0]) for a, b in zip(rows()[:-1], rows()[1:])]
YLO, YHI = rows()[0][0], rows()[-1][1]


def is_road(X, Y):
    """Road (asphalt between kerbs) at UE metres, from the film grid in Blender coords."""
    x = X; y = -(Y - L.CITY_OFFSET_Y)
    ax = abs(x)
    if ax < 18.0 and YLO <= y <= YHI:
        return True
    if any(a < ax < b for a, b in ((256.0, 284.0), (526.0, 554.0))) and YLO <= y <= YHI:
        return True
    if ax < 760.0 and any(g0 < y < g1 for g0, g1 in GAPS):
        return True
    return False


def apply(m, v):
    return (m[0] * v[0] + m[1] * v[1] + m[2] * v[2] + m[3], m[4] * v[0] + m[5] * v[1] + m[6] * v[2] + m[7],
            m[8] * v[0] + m[9] * v[1] + m[10] * v[2] + m[11])


res = {"checks": {}, "counts": {}}
# ---- lamp arms: proto arm tip at local (3.1, 0, 9) (UE local = Blender local mirrored, y = 0 here)
lamp_ok = lamp_bad = 0; bad_examples = []
sample = None
for e in inst:
    if e["proto"] != "streetlight":
        continue
    for m in e["transforms"]:
        base = (m[3], m[7], m[11]); tip = apply(m, (3.0, 0.0, 9.0))
        ok = is_road(tip[0], tip[1]) and not is_road(base[0], base[1])
        if ok:
            lamp_ok += 1
        else:
            lamp_bad += 1
            if len(bad_examples) < 5:
                bad_examples.append({"group": e["group"], "base": [round(v, 2) for v in base], "tip": [round(v, 2) for v in tip]})
        if sample is None and e["group"] == "film_lamps":
            sample = {"base": [round(v, 2) for v in base], "arm_tip": [round(v, 2) for v in tip]}
res["checks"]["lamp_arm_over_road"] = {"ok": lamp_ok, "bad": lamp_bad, "bad_examples": bad_examples, "film_sample": sample}

# ---- tower footprint (Blender x +-32, y -12..78) on flat ground at z 0 (landscape -0.05)
x0, x1 = -32.0, 32.0; y0, y1 = sorted((L.bl_to_ue(0, -12)[1], L.bl_to_ue(0, 78)[1]))
xs, ys = np.meshgrid(np.arange(x0, x1 + 0.1, 4.0), np.arange(y0, y1 + 0.1, 4.0))
tz = terrain_z(xs, ys)
tower = next(m for m in meshes if m["mesh"] == "SM_City_Tower")
res["checks"]["tower_footprint"] = {"ue_rect_m": [x0, x1, y0, y1], "terrain_z": [float(tz.min()), float(tz.max())],
                                    "tower_bounds_min": tower["bounds_min_m"], "tower_bounds_max": tower["bounds_max_m"],
                                    "ok": bool(abs(tz.max() - L.CITY_GROUND_Z) < 0.02 and abs(tz.min() - L.CITY_GROUND_Z) < 0.02)}

# ---- street-level instances: terrain below them (not buried), no big float, not in water
water_img = Image.new("L", (L.SIZE, L.SIZE), 0); dr = ImageDraw.Draw(water_img)
for w in t["water"]:
    dr.polygon([((px - L.ORIGIN) / L.QUAD, (py - L.ORIGIN) / L.QUAD) for px, py in w["polygon_m"]], fill=255)
water = np.array(water_img) > 0
street = {"film_trees", "film_lamps", "film_signals", "film_furniture", "film_parked_cars", "film_traffic_f1",
          "dress_lamps", "dress_trees", "dress_parked_cars"}
P = []
for e in inst:
    if e["group"] in street:
        for m in e["transforms"]:
            P.append((m[3], m[7], m[11]))
P = np.array(P)
tzp = terrain_z(P[:, 0], P[:, 1])
ii = np.clip(np.round((P[:, 0] - L.ORIGIN) / L.QUAD).astype(int), 0, L.SIZE - 1)
jj = np.clip(np.round((P[:, 1] - L.ORIGIN) / L.QUAD).astype(int), 0, L.SIZE - 1)
res["checks"]["street_instances_on_ground"] = {
    "n": int(len(P)), "buried(terrain above base+0.01)": int((tzp > P[:, 2] + 0.01).sum()),
    "floating(base more than 0.4 m above terrain)": int((P[:, 2] - tzp > 0.4).sum()),
    "in_water": int(water[jj, ii].sum())}
# ---- static meshes: terrain under every sampled low vertex (z < 0.25) must not rise above it
gc = json.load(open(os.path.join(C, "_ground_contacts.json")))
bad_bounds = []
for name, pts in gc.items():
    p = np.array(pts)
    p = p[p[:, 2] >= -0.01]                 # ground-level vertices (wall feet at -4.5 m are meant to be buried)
    if not len(p):
        continue
    z = terrain_z(p[:, 0], p[:, 1])
    over = z - p[:, 2]
    if over.max() > 0.0:
        k = int(np.argmax(over))
        bad_bounds.append({"mesh": name, "terrain_above_vertex_max_m": round(float(over.max()), 3),
                           "at": [round(float(p[k, 0]), 1), round(float(p[k, 1]), 1)], "n_over": int((over > 0).sum())})
res["checks"]["static_low_vertices_terrain_above"] = {"meshes_checked": len(gc), "bad": bad_bounds[:20],
                                                       "n_bad_meshes": len(bad_bounds)}
# ---- proto coverage
protos = {m["mesh"] for m in meshes if m["kind"] == "proto"}
used = {e["proto"] for e in inst}
res["checks"]["protos"] = {"exported": len(protos), "instanced": len(used & protos), "unused": sorted(protos - used),
                           "unknown_in_json": sorted(used - protos)}
for e in inst:
    res["counts"][e["group"]] = res["counts"].get(e["group"], 0) + e["count"]
res["counts"]["total"] = sum(e["count"] for e in inst)
json.dump(res, open(os.path.join(C, "verify.json"), "w"), indent=1)
print(json.dumps(res["checks"], indent=1))

# ---- preview: a 1600 px top view of UE X -800..800, Y -1800..-200 (the tower and the hero avenue start)
X0, Y0, SZ = -800.0, -1800.0, 1600.0
img = Image.new("RGB", (1600, 1600), (40, 40, 44)); d = ImageDraw.Draw(img)
pp = lambda X, Y: ((X - X0) / SZ * 1600, (Y - Y0) / SZ * 1600)
for r0, r1 in rows():
    for s in (1, -1):
        for a, b in ((18.0, 256.0), (284.0, 526.0), (554.0, 760.0)):
            xa, xb = sorted((s * a, s * b)); ya, yb = sorted((L.bl_to_ue(0, r0)[1], L.bl_to_ue(0, r1)[1]))
            d.rectangle([pp(xa, ya), pp(xb, yb)], fill=(95, 95, 100))
d.rectangle([pp(-32, y0), pp(32, y1)], fill=(160, 190, 230))
col = {"lamp": (255, 230, 80), "tree": (60, 200, 60), "car": (230, 60, 60), "signal": (80, 160, 255), "furniture": (200, 120, 255)}
for e in inst:
    fam = e["family"]
    if fam not in col or e["proto"].endswith(("_parts", "_pit", "_wood")):
        continue
    for m in e["transforms"]:
        a, b = pp(m[3], m[7])
        if 0 <= a < 1600 and 0 <= b < 1600:
            if fam == "lamp":
                ta, tb = pp(*apply(m, (3.0, 0.0, 9.0))[:2])
                d.line([a, b, ta, tb], fill=col[fam], width=2)
            elif fam == "car":
                fa, fb = pp(*apply(m, (2.4, 0.0, 0.0))[:2]); ba, bb = pp(*apply(m, (-2.4, 0.0, 0.0))[:2])
                d.line([ba, bb, fa, fb], fill=col[fam], width=3)
            else:
                d.ellipse([a - 2, b - 2, a + 2, b + 2], fill=col[fam])
sx, sy, _ = t["spawn"]["loc_m"]
a, b = pp(sx, sy); d.ellipse([a - 5, b - 5, a + 5, b + 5], fill=(255, 0, 0))
yaw = math.radians(t["spawn"]["yaw_deg"]); d.line([a, b, a + 30 * math.cos(yaw), b + 30 * math.sin(yaw)], fill=(255, 0, 0), width=3)
d.text((8, 8), "UE top view X -800..800 (right), Y -1800..-200 (down). grey blocks, blue tower, yellow lamps (line = arm), "
               "green trees, red cars, blue signals, red dot = spawn + facing", fill=(255, 255, 255))
img.save(os.path.join(W, "preview", "city_dressing_topview.png"))
print("preview written")
