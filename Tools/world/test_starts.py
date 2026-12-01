#!/usr/bin/env python3
"""Robot Jet World test starts (m2_world): SourceArt/world/test_starts.json, the PlayerStarts build_world_extras.py places.

Tags: Roof (terrain.json spawn), Street, Forest, Mountain, Canyon, Coast (+ Vista, an extra high view). Each start is chosen
from the final heightmap / masks / forest scatter / city instances by the rules below, so it stays valid when the terrain
is rebuilt. loc_m = the feet (ground contact) for ground starts, the body position for air starts; actor_loc_m = where
the PlayerStart actor sits (capsule centre: feet + 4.05 m, like the Roof start in build_world.py). yaw_deg in UE degrees
(0 = +X east, 90 = +Y south, -90 = north).
Run after make_terrain.py and prep_world.py (needs Tools/ue/content/_gen/forest.json):
    /opt/homebrew/bin/python3 Tools/world/test_starts.py
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = os.path.join(ROOT, "SourceArt", "world")
GEN = os.path.join(ROOT, "Tools", "ue", "content", "_gen")
CAPSULE_UP_M = 4.05
T = json.load(open(os.path.join(W, "terrain.json")))
H = np.asarray(Image.open(os.path.join(W, T["heightmap"]))).astype(np.float64) * L.Z_STEP + L.Z_MIN
MK = {k: np.asarray(Image.open(os.path.join(W, v))).astype(np.float32) / 255.0 for k, v in T["layers"].items()}
GY, GX = np.gradient(H, L.QUAD)
SLOPE = np.degrees(np.arctan(np.hypot(GX, GY)))


def ij(x, y):
    return int(round((y - L.ORIGIN) / L.QUAD)), int(round((x - L.ORIGIN) / L.QUAD))


def hz(x, y):
    fi, fj = (x - L.ORIGIN) / L.QUAD, (y - L.ORIGIN) / L.QUAD
    i0, j0 = int(math.floor(fi)), int(math.floor(fj))
    a, b = fi - i0, fj - j0
    return float(H[j0, i0] * (1 - a) * (1 - b) + H[j0, i0 + 1] * a * (1 - b) + H[j0 + 1, i0] * (1 - a) * b + H[j0 + 1, i0 + 1] * a * b)


def slope_at(x, y, r=3):
    j, i = ij(x, y)
    return float(SLOPE[j - r:j + r + 1, i - r:i + r + 1].max())


def entry(tag, x, y, z, yaw, ground, why):
    return {"tag": tag, "loc_m": [round(x, 2), round(y, 2), round(z, 2)],
            "actor_loc_m": [round(x, 2), round(y, 2), round(z + (CAPSULE_UP_M if ground else 0.0), 2)],
            "yaw_deg": round(float(yaw), 1), "ground": ground, "why": why}


def street():
    """Hero avenue (|X| < 18, runs N-S): the lane with the longest stretch free of cars, trees and props, south of the
    tower (Y > -930), facing +Y (yaw 90, the film's run direction) along it."""
    inst = json.load(open(os.path.join(W, "city", "city_instances.json")))
    pts = []
    for e in inst:
        if not e["transforms"]:
            continue
        Tm = np.asarray(e["transforms"]).reshape(-1, 12)
        m = (np.abs(Tm[:, 3]) < 20) & (Tm[:, 11] < 2.0)
        pts += [(t[3], t[7]) for t in Tm[m]]
    P = np.array(pts)
    # lanes of the hero avenue (film traffic sits at |X| 4.2 / 7.8 / 11.2, parked cars at 16.8; |X| < ~5 is the grass
    # median with its trees): the driving lanes |X| 7.8 and 11.2. Pick the free stretch >= 200 m nearest the tower.
    best = None
    for lx in (7.8, 11.2, -7.8, -11.2):
        occ = np.sort(P[np.abs(P[:, 0] - lx) < 2.6][:, 1])
        occ = occ[(occ > -930)]
        edges = np.concatenate([[-925.0], occ, [5600.0]])
        for k in range(len(edges) - 1):
            gap = edges[k + 1] - edges[k]
            if gap >= 200.0:
                g = (float(gap), lx, float(edges[k]), float(edges[k + 1]))
                if best is None or g[2] < best[2]:
                    best = g
                break
    gap, lx, y0, y1 = best
    y = y0 + 12.0
    return entry("Street", lx, y, 0.0, 90.0, True,
                 f"hero avenue lane X {lx}: {gap:.0f} m free of cars/props ahead (Y {y0:.0f}..{y1:.0f}), facing +Y along it")


def forest():
    """m4_world: inside a forest. forest_gen.py (prep_world.py) picks the spot (hills, densest ~480 m neighbourhood, slope
    3-12 deg, the 100 m ahead within 14 deg), thins an open woodland around it (~17 m between trunks within 320 m: room to
    run, trunks to slide around) and clears 16 m around the start + a 100 m x 10 m lane ahead. Here: validate and publish."""
    F = json.load(open(os.path.join(GEN, "forest.json")))
    st = F["forest_start"]
    x, y = st["loc_m"]; yaw = st["yaw_deg"]
    tr = np.concatenate([np.asarray(v).reshape(-1, 4)[:, :2] for v in F["trunks"].values()])
    d = np.hypot(tr[:, 0] - x, tr[:, 1] - y)
    near120, near500 = int((d < 120).sum()), int((d < 500).sum())
    ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    rx, ry = tr[:, 0] - x, tr[:, 1] - y
    along = rx * ux + ry * uy
    off = np.abs(-rx * uy + ry * ux)
    lane_hits = int(((along > 0) & (along < 80) & (off < 4.0)).sum())
    assert d.min() >= 10.0 and lane_hits == 0, (d.min(), lane_hits)
    s = slope_at(x, y, 4)
    return entry("Forest", x, y, hz(x, y), yaw, True,
                 f"forest (hills), slope {s:.1f} deg, open woodland: {near120} trees within 120 m, {near500} within 500 m, "
                 f"nearest {d.min():.0f} m, 80 m lane ahead free of trunks")


def canyon_centre(X):
    return -1300.0 + 320.0 * math.sin(X / 700.0) + 120.0 * math.sin(X / 260.0 + 1.0)


def mountain():
    """High on the west range (z 550-1000 m), 200-900 m from the canyon centreline, local slope < 20 deg, the ground
    falling all the way to the canyon (it is in view), facing the nearest point of the canyon."""
    best = None
    for x in np.arange(-6800.0, -3600.0, 24.0):
        yc = canyon_centre(x)
        for side in (-1, 1):
            for dy in np.arange(200.0, 900.0, 16.0):
                y = yc + side * dy
                z = hz(x, y)
                if not (550.0 <= z <= 1000.0):
                    continue
                s = slope_at(x, y, 3)
                if s > 20.0:
                    continue
                # the canyon must be in view: the ground toward the centreline never rises above the start
                ray = [hz(x, y - side * t) for t in np.arange(8.0, dy, 8.0)]
                if max(ray) > z + 1.0:
                    continue
                score = z - 0.6 * dy - 8.0 * s
                if best is None or score > best[0]:
                    best = (score, x, y, z, s, side, dy)
    _, x, y, z, s, side, dy = best
    xs = np.arange(x - 600.0, x + 600.0, 8.0)
    d = [math.hypot(xx - x, canyon_centre(xx) - y) for xx in xs]
    k = int(np.argmin(d))
    yaw = math.degrees(math.atan2(canyon_centre(xs[k]) - y, xs[k] - x))
    return entry("Mountain", x, y, z, yaw, True,
                 f"west range, z {z:.0f} m, slope {s:.1f} deg, {dy:.0f} m {'south' if side > 0 else 'north'} of the "
                 f"canyon centreline, facing its nearest point")


def canyon():
    """In the air at the canyon mouth (X -3000), 70 m above the floor, facing west along the centreline."""
    x = -3000.0
    y = canyon_centre(x)
    zf = hz(x, y)
    dydx = (canyon_centre(x - 20.0) - canyon_centre(x + 20.0)) / 40.0     # going west (-X)
    yaw = math.degrees(math.atan2(dydx, -1.0))
    return entry("Canyon", x, y, zf + 70.0, yaw, False, f"canyon mouth, floor {zf:.1f} m, 70 m above it, facing west along it")


def coast():
    """East beach between the quay and the lake river (X 2800-4600): dry sand 0.3-2 m above the water, slope < 4 deg,
    facing east along the shore (yaw from the coastline tangent)."""
    best = None
    for x in np.arange(2800.0, 4600.0, 20.0):
        cy = L.coast_y(x)
        for back in np.arange(20.0, 140.0, 4.0):
            y = cy - back
            z = hz(x, y)
            j, i = ij(x, y)
            if not (L.WATER_Z + 1.8 <= z <= L.WATER_Z + 3.5) or MK["Sand"][j, i] < 0.6 or slope_at(x, y, 3) > 4.0:
                continue
            ahead = [hz(x + t, L.coast_y(x + t) - back) for t in (30, 60, 90)]
            if min(ahead) < L.WATER_Z + 0.6:
                continue
            score = -abs(z - (L.WATER_Z + 2.4)) - 0.002 * abs(x - 3600)
            if best is None or score > best[0]:
                best = (score, x, y, z)
    _, x, y, z = best
    yaw = math.degrees(math.atan2(L.coast_y(x + 20.0) - L.coast_y(x - 20.0), 40.0))
    return entry("Coast", x, y, z, yaw, True, f"east beach, {z - L.WATER_Z:.1f} m above the water, facing east along the shore")


def main():
    sp = T["spawn"]
    x, y, z = sp["loc_m"]
    starts = [entry("Roof", x, y, z, sp["yaw_deg"], True, "terrain.json spawn (the launch tower roof), placed by build_world.py"),
              street(), forest(), mountain(), canyon(), coast(),
              entry("Vista", 2600.0, 2400.0, 900.0, -110.0, False,
                    "extra: 900 m over the east plain facing north-north-west (horizon ring, ridge, lake, west range)")]
    for s in starts:
        print(f"{s['tag']:9s} loc {s['loc_m']} yaw {s['yaw_deg']:7.1f}  {s['why']}")
    json.dump({"units": "UE metres / degrees; loc_m = feet (ground) or body (air); actor_loc_m = PlayerStart location "
                        "(capsule centre = feet + 4.05 m on the ground)",
               "placed_by": "Tools/ue/content/build_world_extras.py (PlayerStart, player_start_tag = tag; Roof by "
                            "build_world.py)", "made_by": "Tools/world/test_starts.py", "starts": starts},
              open(os.path.join(W, "test_starts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
