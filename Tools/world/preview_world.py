#!/usr/bin/env python3
"""Top-down previews (m2_world): SourceArt/world/preview/world_topview.png (the 16.3 km landscape with water, east features,
rocks and the test starts, 1600 px) and world_horizon.png (+-40 km with the far terrain, 1200 px).
Run after make_terrain.py, far_terrain.py, test_starts.py, rocks.py."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = os.path.join(ROOT, "SourceArt", "world")
PREV = os.path.join(W, "preview")


def shade(h, cell):
    gy, gx = np.gradient(h, cell)
    lx, ly, lz = 0.5, -0.5, 0.707
    return np.clip((-gx * lx - gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1), 0, 1)


def main():
    T = json.load(open(os.path.join(W, "terrain.json")))
    H = np.asarray(Image.open(os.path.join(W, T["heightmap"]))).astype(np.float32) * L.Z_STEP + L.Z_MIN
    Q = [np.asarray(Image.open(os.path.join(W, T["layers"][k]))).astype(np.float32) / 255.0 for k in ("Grass", "Rock", "Snow", "Sand")]
    N = 1600
    f = (L.SIZE - 1) / N
    idx = np.clip((np.arange(N) * f).astype(int), 0, L.SIZE - 1)
    h = H[np.ix_(idx, idx)]
    q = [m[np.ix_(idx, idx)] for m in Q]
    col = (q[0][..., None] * np.array([0.36, 0.55, 0.25]) + q[1][..., None] * np.array([0.52, 0.48, 0.44]) +
           q[2][..., None] * np.array([0.95, 0.95, 0.97]) + q[3][..., None] * np.array([0.86, 0.79, 0.58]))
    img = np.clip(col * (0.3 + 0.8 * shade(h, L.QUAD * f)[..., None]), 0, 1)
    img = np.where((h < L.WATER_Z)[..., None], np.array([0.12, 0.30, 0.45]), img)
    im = Image.fromarray((img * 255).astype(np.uint8))
    dr = ImageDraw.Draw(im)
    P = lambda x, y: ((x - L.ORIGIN) / (L.QUAD * f), (y - L.ORIGIN) / (L.QUAD * f))
    R = json.load(open(os.path.join(W, "rocks", "rock_instances.json")))
    for e in R["entries"]:
        a = np.asarray(e["transforms"]).reshape(-1, 12)
        c = (255, 90, 40) if e["role"] == "big" else (250, 220, 70)
        for x, y in a[:, [3, 7]][:: (1 if e["role"] == "big" else 3)]:
            px, py = P(x, y)
            dr.point((px, py), fill=c)
    S = json.load(open(os.path.join(W, "test_starts.json")))["starts"]
    for s in S:
        x, y, z = s["loc_m"]
        px, py = P(x, y)
        a = math.radians(s["yaw_deg"])
        dr.ellipse([px - 7, py - 7, px + 7, py + 7], outline=(255, 255, 255), width=3, fill=(220, 30, 30))
        dr.line([px, py, px + 34 * math.cos(a), py + 34 * math.sin(a)], fill=(255, 255, 255), width=3)
        dr.text((px + 10, py - 18), f"{s['tag']} {z:.0f} m", fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    dr.text((10, 10), "UE top view (+X right/east, +Y down/south), 16.3 km. Red dots = test starts (line = facing), "
                      "orange = big rocks (RJ_World), yellow = small rocks (1 in 3 drawn)", fill=(255, 255, 255),
            stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(os.path.join(PREV, "world_topview.png"))
    print("world_topview.png", im.size)


if __name__ == "__main__":
    main()
