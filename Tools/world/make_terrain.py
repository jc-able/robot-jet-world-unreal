#!/usr/bin/env python3
"""Robot Jet World terrain: 4065 x 4065 16-bit heightmap (4 m quads, 16.3 km), weight masks, terrain.json, previews.

Usage: /opt/homebrew/bin/python3 Tools/world/make_terrain.py [--quick]   (numpy + Pillow only)
Coordinates: column i -> UE X = -8128 + 4 i, row j -> UE Y = -8128 + 4 j (metres). Code = (z - Z_MIN) / 0.025.
"""
import json
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
from terrain_noise import (fbm, ridged, smoothstep, upsample4_cubic, gauss_blur, thermal, stream_power)  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "world")
PREV = os.path.join(OUT, "preview")
QUICK = "--quick" in sys.argv
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# ============================================================================================== 1. coarse natural terrain
NC = (L.SIZE - 1) // 4 + 1          # 1017
CC = L.QUAD * 4                     # 16 m
xc = L.ORIGIN + CC * np.arange(NC)
Xc, Yc = np.meshgrid(xc, xc)        # [row j (Y), col i (X)]


def canyon_centre(X):
    return -1300.0 + 320.0 * np.sin(X / 700.0) + 120.0 * np.sin(X / 260.0 + 1.0)


def natural_coarse():
    # lowland: gentle 2..10 m
    low = 5.0 + 4.0 * fbm(Xc, Yc, 1400.0, 4, 11)
    # hills: east and north sectors
    hm = np.maximum(smoothstep(2300, 3600, Xc), smoothstep(-3700, -5000, Yc) * (1 - smoothstep(-2900, -4300, Xc) * 0))
    hm = np.clip(hm, 0, 1)
    hn = 0.5 + 0.5 * fbm(Xc + 911, Yc - 377, 2600.0, 6, 21)
    hills = 45.0 + 290.0 * hn ** 1.4 + 95.0 * ridged(Xc, Yc, 1300.0, 6, 23)
    # m2_world: the east is no longer one rough plateau. South-east = a low plain (mesas/buttes rise from it at full res);
    # around the NE ridge the hills drop to foothills so the ridge and its pass read clearly.
    plain = east_plain_mask(Xc, Yc)
    plain_h = 26.0 + 22.0 * hn + 14.0 * ridged(Xc + 300, Yc - 200, 900.0, 4, 24)
    hills = hills * (1 - plain) + plain_h * plain
    _, rt = ridge_frame(Xc, Yc)
    hills = hills * (1.0 - 0.55 * np.exp(-(rt / 1900.0) ** 2) * smoothstep(2300, 3300, Xc))
    # mountains: west sector, crest wandering along X ~ -5700
    env = smoothstep(-2900, -4700, Xc) * smoothstep(4000, 2300, Yc)
    xr = -5700.0 + 500.0 * np.sin(Yc / 2300.0) + 250.0 * np.sin(Yc / 900.0 + 2.0)
    across = np.exp(-((Xc - xr) / 2300.0) ** 2)
    wx = Xc + 400.0 * fbm(Xc, Yc, 3000.0, 3, 31)
    wy = Yc + 400.0 * fbm(Xc + 500, Yc - 800, 3000.0, 3, 32)
    rd = ridged(wx, wy, 3200.0, 7, 33)
    mtn = env * (220.0 + across * (420.0 + 1150.0 * rd ** 1.25))
    # keep the hills out of the mountains and both away from the far city strip; mountains win where both
    h = low + hm * hills * (1 - env)
    h = np.maximum(h, mtn + low * (1 - env))
    # peaks 1.0-1.5 km: rescale everything above 300 m so the highest coarse peak is PEAK_COARSE
    top = float(h.max())
    h = np.where(h > 300.0, 300.0 + (h - 300.0) * (PEAK_COARSE - 300.0) / (top - 300.0), h)
    # the NE ridge with its pass (added after the peak rescale: crest ~850 m, saddle ~260 m)
    r = ridge_height(Xc, Yc) + low
    h = 0.5 * (h + r + np.sqrt((h - r) ** 2 + 60.0 ** 2))         # smooth max (k 60 m): no bench at the ridge foot
    return h, env


PEAK_COARSE = 1440.0

# ============================================================================================== east features (m2_world)
# All UE metres. SE plain with mesas/buttes, a sea-level lake in the middle east drained by a river valley to the coast,
# a NE ridge with a pass. The city island, its rivers, the coast west of X 2600 and the canyon are untouched.
RIDGE_P0 = (2700.0, -6500.0)          # ridge crest line start (fades in) ...
RIDGE_P1 = (8800.0, -4300.0)          # ... runs ENE past the east edge
RIDGE_PASS_S = 0.47                    # pass position along the crest (0..1): ~ (5570, -5470)
LAKE_C = (5150.0, -1850.0)
LAKE_AB = (820.0, 470.0)               # semi-axes (m)
LAKE_ROT = 0.35                        # rad, ellipse major axis from +X toward +Y
LAKE_DEEP = 12.0                       # max depth below the water (m)
RIVER_L_Y0 = -1850.0                   # the lake river starts at the lake centre row and runs south to the sea
MESAS = [  # (cx, cy, a, b, rot rad, rise above the plain m, seed)  a/b = top outline semi-axes
    (3500.0, 1250.0, 520.0, 300.0, 0.40, 210.0, 1),
    (4150.0, 2650.0, 150.0, 120.0, 0.00, 255.0, 2),
    (6950.0, 750.0, 600.0, 380.0, -0.30, 240.0, 3),
    (7350.0, 2450.0, 170.0, 130.0, 0.60, 230.0, 4),
    (3350.0, 3100.0, 260.0, 170.0, 1.10, 175.0, 5),
    (6250.0, 2950.0, 95.0, 80.0, 0.20, 150.0, 6),
    (6500.0, 3250.0, 70.0, 60.0, 0.90, 120.0, 7),
]


def east_plain_mask(X, Y):
    return smoothstep(-1500.0, -300.0, Y) * smoothstep(2300.0, 3200.0, X)


def ridge_frame(X, Y):
    """(s along the crest 0..1, signed distance t across, m)."""
    dx, dy = RIDGE_P1[0] - RIDGE_P0[0], RIDGE_P1[1] - RIDGE_P0[1]
    ln = math.hypot(dx, dy)
    ux, uy = dx / ln, dy / ln
    rx, ry = X - RIDGE_P0[0], Y - RIDGE_P0[1]
    return (rx * ux + ry * uy) / ln, rx * (-uy) + ry * ux


def ridge_height(X, Y):
    """Jagged crest (warped ridged multifractal like the west range) along the ridge line, a saddle at RIDGE_PASS_S."""
    s, t = ridge_frame(X, Y)
    t = t + 160.0 * np.sin(s * 9.0) + 90.0 * fbm(X, Y, 1500.0, 3, 91)          # crest wanders
    wx = X + 300.0 * fbm(X, Y, 2000.0, 3, 93)
    wy = Y + 300.0 * fbm(X + 700, Y - 300, 2000.0, 3, 94)
    rd = ridged(wx, wy, 1700.0, 7, 92)
    env = smoothstep(0.0, 0.16, s) * np.clip(1.0 - np.abs(t) / 1700.0, 0.0, 1.0) ** 1.3
    across = np.exp(-(t / 760.0) ** 2)
    dip = 1.0 - 0.72 * np.exp(-((s - RIDGE_PASS_S) / 0.05) ** 2)               # saddle
    return env * (110.0 + across * dip * 980.0 * rd ** 1.15)


def _outline_r(th, seed):
    r = np.random.default_rng(seed).uniform(0, 2 * np.pi, 3)
    return 1.0 + 0.11 * np.sin(3 * th + r[0]) + 0.06 * np.sin(5 * th + r[1]) + 0.04 * np.sin(9 * th + r[2])


def ellipse_sd(X, Y, cx, cy, a, b, rot, seed):
    """Approximate signed distance (m, <0 inside) to a wobbly ellipse; outline r(theta) analytic (polygon = exact)."""
    c, s = math.cos(rot), math.sin(rot)
    u = (X - cx) * c + (Y - cy) * s
    v = -(X - cx) * s + (Y - cy) * c
    rho = np.sqrt((u / a) ** 2 + (v / b) ** 2)
    th = np.arctan2(v / b, u / a)
    return (rho - _outline_r(th, seed)) * min(a, b)


def ellipse_polygon(cx, cy, a, b, rot, seed, pad_m, n=96):
    c, s = math.cos(rot), math.sin(rot)
    out = []
    for k in range(n):
        th = 2 * math.pi * k / n
        r = float(_outline_r(np.array(th), seed)) + pad_m / min(a, b)
        u, v = a * r * math.cos(th), b * r * math.sin(th)
        out.append([round(cx + u * c - v * s, 2), round(cy + u * s + v * c, 2)])
    return out


def mesas(H, X, Y):
    """Flat-topped mesas and buttes on the SE plain: ~72 deg cliffs to 60 % of the rise, then a ~31 deg talus apron."""
    for (cx, cy, a, b, rot, rise, seed) in MESAS:
        r = int(round((max(a, b) * 1.3 + rise * 2.2) / L.QUAD))
        i0 = int(round((cx - L.ORIGIN) / L.QUAD)); j0 = int(round((cy - L.ORIGIN) / L.QUAD))
        sl = (slice(max(0, j0 - r), j0 + r + 1), slice(max(0, i0 - r), i0 + r + 1))
        x, y, h = X[sl], Y[sl], H[sl]
        base = float(np.median(h))
        top = base + rise + 3.0 * fbm(x, y, 150.0, 2, 95 + seed)
        d = ellipse_sd(x, y, cx, cy, a, b, rot, 300 + seed) + 14.0 * fbm(x, y, 90.0, 3, 96 + seed)
        dd = np.clip(d, 0.0, None)
        cliff = 0.6 * rise
        # ledges: the cliff steps every ~24 m (strata) without changing its overall angle
        k = 3.1 * dd
        k = k + 4.0 * np.sin(k / 24.0 * 2 * np.pi) * smoothstep(0.0, 6.0, dd) * (k < cliff)
        drop = np.minimum(k, cliff) + np.clip(dd - cliff / 3.1, 0.0, None) * 0.6
        z = top - drop
        hm = 0.5 * (h + z + np.sqrt((h - z) ** 2 + 36.0))                  # smooth max, k = 6 m
        H[sl] = hm.astype(H.dtype)
    return H


def lake_river(H, X, Y, x):
    """Carve the lake basin and its river valley (both at the sea's water level). Returns H, mask, polygons, distance."""
    WZ = L.WATER_Z
    H_in = H.copy()
    vno = (0.5 + 0.5 * fbm(X, Y, 700.0, 3, 87)).astype(np.float32)
    vno2 = (0.5 + 0.5 * fbm(X, Y, 650.0, 3, 86)).astype(np.float32)
    # lake
    dl = ellipse_sd(X, Y, *LAKE_C, *LAKE_AB, LAKE_ROT, 501).astype(np.float32)
    bed = WZ - (2.5 * smoothstep(0.0, 40.0, -dl) + (LAKE_DEEP - 2.5) * smoothstep(80.0, 420.0, -dl))
    shore = WZ + 0.045 * np.clip(dl, 0, None) + 1.0 * smoothstep(0, 40, dl)
    shore = shore + 0.0005 * np.clip(dl - 120, 0, None) ** 2 * (0.35 + 1.3 * vno2)
    shore = shore + 7.0 * fbm(X, Y, 260.0, 4, 88) * smoothstep(40.0, 300.0, dl)
    sm = smin(H, shore, 2.0 + 18.0 * smoothstep(30.0, 200.0, dl) + 70.0 * smoothstep(200.0, 700.0, dl))   # soft rim
    H = np.where(dl < 0, bed, np.minimum(H, sm))
    # river: per-row centre / width from the lake south to the sea
    yy = x.astype(np.float64)
    q = np.clip(yy - RIVER_L_Y0, 0.0, None)
    cen = 5300.0 + 260.0 * np.sin(q / 850.0) + 110.0 * np.sin(q / 330.0 + 0.7) - 150.0 * np.exp(-q / 400.0)
    wid = 120.0 + 30.0 * np.sin(yy / 600.0)
    north = np.clip(RIVER_L_Y0 - yy, 0.0, None)[:, None].astype(np.float32)     # taper into the lake basin northward
    dr = (np.abs(X - cen[:, None].astype(np.float32)) - wid[:, None].astype(np.float32) / 2.0 + 2.5 * north).astype(np.float32)
    bed = WZ - 2.5 * smoothstep(0.0, 30.0, -dr)
    bank = WZ + np.clip(dr, 0, None) * 0.06 + 1.0 * smoothstep(0, 40, dr)
    valley = np.where(dr < 0, bed, np.maximum(bank, WZ + 0.06 * np.clip(dr, 0, None)))
    valley = valley + 0.0004 * np.clip(dr - 220, 0, None) ** 2 * (0.75 + 0.5 * vno)
    valley = valley + 5.0 * fbm(X, Y, 220.0, 4, 89) * smoothstep(40.0, 260.0, dr)
    sm = smin(H, valley, 2.0 + 18.0 * smoothstep(30.0, 200.0, dr) + 50.0 * smoothstep(200.0, 600.0, dr))
    H = np.where(dr < 0, np.minimum(valley, H), np.minimum(H, sm))
    mask = (dl < 0) | (dr < 0)
    # the soft minimum undershoots where lake shore and valley meet: keep dry land above the water outside the bodies
    H = np.where(mask, H, np.maximum(H, np.minimum(H_in, WZ + 0.1)))
    polys = [{"name": "Lake", "polygon_m": ellipse_polygon(*LAKE_C, *LAKE_AB, LAKE_ROT, 501, 6.0), "z_m": WZ,
              "depth_m": LAKE_DEEP, "note": "m2_world: sea-level lake, 2.5 m deep within 40 m of the shore"}]
    left, right = [], []
    ys = list(np.arange(RIVER_L_Y0, L.coast_y(5400.0) + 400.0, 16.0))
    for y_ in ys:
        qq = max(0.0, y_ - RIVER_L_Y0)
        c_ = 5300.0 + 260.0 * math.sin(qq / 850.0) + 110.0 * math.sin(qq / 330.0 + 0.7) - 150.0 * math.exp(-qq / 400.0)
        w_ = 120.0 + 30.0 * math.sin(y_ / 600.0)
        left.append([round(c_ - w_ / 2 - 6.0, 2), round(float(y_), 2)])
        right.append([round(c_ + w_ / 2 + 6.0, 2), round(float(y_), 2)])
    polys.append({"name": "River_Lake", "polygon_m": left + right[::-1], "z_m": WZ, "bed_m": WZ - 2.5, "depth_m": 2.5,
                  "note": "m2_world: the lake's river valley to the east coast"})
    return H, mask, polys, np.minimum(dl, dr)


def carve_canyon(h, X=None, Y=None):
    """E-W canyon through the range: floor ~110 m wide, walls ~65 deg near the floor, opening onto the lowland."""
    X = Xc if X is None else X
    Y = Yc if Y is None else Y
    yc = canyon_centre(X)
    d = np.abs(Y - yc)
    floor = 28.0 + np.clip(-2700.0 - X, 0, None) * 0.028          # 28 m at the mouth, ~176 m at the west edge
    e = 10.0 * np.logaddexp(0.0, (d - 55.0) / 10.0)                # soft kink at the floor edge (no grid sawtooth)
    allowed = floor + 2.2 * e + 0.004 * e * e + 6.0 * fbm(X, Y, 400.0, 3, 41)
    act = smoothstep(-2500, -3100, X)                               # only inside the range
    sm = smin(h, allowed, 25.0)
    return h * (1 - act) + sm * act, yc


def smin(a, b, k):
    """Polynomial smooth minimum (undershoot <= k/4)."""
    d = a - b
    g = np.where(d <= -k, d, np.where(d >= k, 0.0, -(d - k) ** 2 / (4.0 * k)))
    return b + g


# ============================================================================================== 2. full-res shaping
def rect_dist(X, Y, x0, x1, y0, y1):
    dx = np.maximum(np.maximum(x0 - X, X - x1), 0.0)
    dy = np.maximum(np.maximum(y0 - Y, Y - y1), 0.0)
    return np.sqrt(dx * dx + dy * dy)


def flat_distance(X, Y):
    """Distance (m) to the city's flat zones (0 inside)."""
    rects = [(-L.RIVER_X[0], L.RIVER_X[0], L.ISLAND_Y[0], L.QUAY_Y + 16.0),
             (L.RIVER_X[1], L.FAR_SHORE_X[1], L.FAR_SHORE_Y[0], L.QUAY_Y + 16.0),
             (-L.FAR_SHORE_X[1], -L.RIVER_X[1], L.FAR_SHORE_Y[0], L.QUAY_Y + 16.0),
             # the channels between (rivers carved afterwards)
             (L.RIVER_X[0], L.RIVER_X[1], L.FAR_SHORE_Y[0], L.QUAY_Y + 16.0),
             (-L.RIVER_X[1], -L.RIVER_X[0], L.FAR_SHORE_Y[0], L.QUAY_Y + 16.0)]
    d = np.full(X.shape, 1e9, np.float32)
    for r in rects:
        d = np.minimum(d, rect_dist(X, Y, *r))
    for (lx, ly, lr) in L.landmarks_ue():
        dd = np.maximum(np.sqrt((X - lx) ** 2 + (Y - ly) ** 2) - (lr * 1.42 + L.LANDMARK_PAD_M), 0.0)
        d = np.minimum(d, dd)
    return np.maximum(d - L.FLAT_MARGIN, 0.0)


def main():
    log("coarse natural terrain", NC, "x", NC, "@", CC, "m")
    h, env = natural_coarse()
    h, _ = carve_canyon(h)
    if not QUICK:
        log("thermal + hydraulic (stream-power) erosion (coarse)")
        h = thermal(h, CC, 42.0, 12, 0.5)
        emask = np.clip(smoothstep(120, 450, h), 0.0, 1.0)
        h0 = h.copy()
        h = stream_power(h, CC, iters=5, k=0.005, mask=emask, max_total=70.0)
        h = h0 + gauss_blur(h - h0, 1.2)                          # soften D8 straight lines
        del h0
        h = thermal(h, CC, 40.0, 6, 0.5)
        h, _ = carve_canyon(h)   # keep the canyon floor flyable after deposition
    log("upsample to", L.SIZE)
    H = upsample4_cubic(h.astype(np.float64)).astype(np.float32)
    del h
    x = (L.ORIGIN + L.QUAD * np.arange(L.SIZE)).astype(np.float32)
    X, Y = np.meshgrid(x, x)
    # fine detail scaled by height (rocky mountains, smooth lowland)
    det = fbm(X, Y, 130.0, 4, 51).astype(np.float32)
    H += det * (0.6 + 0.006 * np.clip(H, 0, None))
    del det
    if not QUICK:
        H = thermal(H, L.QUAD, 48.0, 3, 0.4).astype(np.float32)
    # the canyon again at full resolution: crisp, smooth walls (no coarse-grid aliasing)
    H = carve_canyon(H.astype(np.float64), X, Y)[0].astype(np.float32)
    log("mesas / buttes")
    H = mesas(H, X, Y)

    # ---- city flat zone
    log("city flats, rivers, coast")
    df = flat_distance(X, Y)
    wf = smoothstep(0.0, 520.0, df).astype(np.float32)
    H = L.CITY_GROUND_Z + (H - L.CITY_GROUND_Z) * wf
    flat = df <= 0.0

    # ---- rivers
    river_mask = np.zeros(H.shape, bool)
    river_polys = []
    vnoise = (0.5 + 0.5 * fbm(X, Y, 700.0, 3, 81)).astype(np.float32)
    for side in (1, -1):
        cw = np.array([L.river_centre_width(float(yy), side) for yy in x], np.float32)   # per row
        c = cw[:, 0][:, None]; w = cw[:, 1][:, None]
        d = np.abs(X - c) - w / 2.0                                   # <0 inside
        straight = (Y >= L.RIVER_STRAIGHT_Y0)
        ax = np.abs(X)
        inside_s = straight & (ax >= L.RIVER_X[0] - 2.0) & (ax <= L.RIVER_X[1])
        # natural: shelving banks 2.5 m deep, bank lip +1 m, valley at 6 % that the hills follow (soft min)
        bed = L.WATER_Z - 2.5 * smoothstep(0.0, 30.0, -d)
        bank = L.WATER_Z + np.clip(d, 0, None) * 0.06 + 1.0 * smoothstep(0, 40, d)
        valley = np.where(d < 0, bed, np.maximum(bank, L.WATER_Z + 0.06 * np.clip(d, 0, None)))
        valley = valley + 0.0004 * np.clip(d - 200, 0, None) ** 2 * (0.75 + 0.5 * vnoise)
        sm = smin(H, valley, 2.0 + 18.0 * smoothstep(30.0, 200.0, d))
        nat = (~straight)
        H = np.where(nat, np.where(d < 0, valley, np.minimum(H, sm)), H)
        H = np.where(inside_s & (Y <= L.QUAY_Y + 20), L.RIVER_BED_Z, H)
        river_mask |= (inside_s & (Y <= L.QUAY_Y + 20)) | (nat & (d < 0))
        # polygon (UE metres): straight walled section, then the natural channel to the north edge
        ys = [L.QUAY_Y + 30.0, L.RIVER_STRAIGHT_Y0]
        ys += list(np.arange(L.RIVER_STRAIGHT_Y0 - 16.0, L.ORIGIN - 1.0, -16.0)) + [L.ORIGIN]
        left, right = [], []
        for yy in ys:
            cc, ww = L.river_centre_width(float(yy), side)
            pad = 2.5 if yy >= L.RIVER_STRAIGHT_Y0 else 6.0     # edges tucked inside the walls / under the banks
            left.append([round(cc - ww / 2 - pad, 2), round(float(yy), 2)])
            right.append([round(cc + ww / 2 + pad, 2), round(float(yy), 2)])
        river_polys.append({"name": "River_" + ("E" if side > 0 else "W"), "polygon_m": left + right[::-1],
                            "z_m": L.WATER_Z, "bed_m": L.RIVER_BED_Z, "depth_m": 2.5})

    # ---- the east lake + its river valley (m2_world)
    log("lake + river valley")
    H, lake_mask, lake_polys, d_lake = lake_river(H, X, Y, x)
    river_polys += lake_polys

    # ---- coast and sea
    cy = np.array([L.coast_y(float(xx)) for xx in x], np.float32)[None, :]
    s = Y - cy                                                        # >0 sea
    quay = (np.abs(X) <= L.QUAY_X)
    shelf = np.where(quay, 2.5, 2.5 * smoothstep(0.0, 40.0, s))
    zsea = L.WATER_Z - (shelf + 0.5 * smoothstep(40, 300, s) + 17.0 * smoothstep(300, 1800, s)
                         + 36.0 * smoothstep(1800, 4000, s))
    zsea += 0.6 * fbm(X, Y, 300.0, 3, 61) * smoothstep(60, 300, s)
    east = X > 0
    lb = np.where(east, 320.0, 160.0)
    beach = L.WATER_Z + (-s) * np.where(east, 0.035, 0.06)
    # m2_world: east of the far shore a real beach: ~90 m of sand at <= 2 deg, then a 410 m rise to the plain
    ew = smoothstep(L.QUAY_X + 100.0, L.QUAY_X + 600.0, X)
    cb = (smoothstep(-lb, 0.0, s) * (1 - ew) + smoothstep(-500.0, -90.0, s) * ew) * (~quay)
    land = H * (1 - cb) + beach * cb
    land = np.where(d_lake < 80.0, np.minimum(H, land), land)        # the lake river keeps its channel to the sea
    H = np.where(s > 0, np.minimum(zsea, np.where(river_mask, L.RIVER_BED_Z, zsea)), land)
    sea = s > 0
    # re-assert the flat city exactly (rivers/sea never touch it)
    H = np.where(flat & ~river_mask & ~sea, L.CITY_GROUND_Z, H)
    H = np.clip(H, L.Z_MIN, L.Z_MAX)

    # ---- quantise + write heightmap
    code = np.clip(np.round((H - L.Z_MIN) / L.Z_STEP), 0, 65535).astype(np.uint16)
    Hq = L.Z_MIN + code.astype(np.float32) * L.Z_STEP
    os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    Image.fromarray(code).save(os.path.join(OUT, "heightmap_4065.png"))
    log("heightmap written; z range", float(Hq.min()), float(Hq.max()))

    # ---- weight masks
    gy, gx = np.gradient(Hq, L.QUAD)
    slope = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy))).astype(np.float32)
    del gx, gy
    nz = fbm(X, Y, 180.0, 3, 71).astype(np.float32)
    snow = smoothstep(980.0, 1120.0, Hq + 70.0 * nz) * (1 - smoothstep(34.0, 46.0, slope))
    rock = smoothstep(29.0, 39.0, slope + 4.0 * nz) * (1 - snow)
    rock = np.maximum(rock, smoothstep(1150.0, 1350.0, Hq) * (1 - snow))
    near_coast = smoothstep(-260.0, -40.0, s)
    sand = np.maximum(near_coast * (1 - smoothstep(2.5, 5.5, Hq + 1.5 * nz)), (Hq < L.WATER_Z + 0.2).astype(np.float32))
    # natural river banks get sand/gravel
    sand = np.maximum(sand, (river_mask & (Y < L.RIVER_STRAIGHT_Y0)).astype(np.float32))
    # lake + lake-river shores: sand/gravel up to ~2 m above the water
    sand = np.maximum(sand, ((d_lake < 70.0) & (Hq < L.WATER_Z + 3.5 + 1.5 * nz)).astype(np.float32))
    sand = sand * (1 - rock) * (1 - snow)
    grass = np.clip(1.0 - rock - snow - sand, 0.0, 1.0)
    W = np.stack([grass, rock, snow, sand], 0).astype(np.float32)
    W /= np.maximum(W.sum(0, keepdims=True), 1e-6)
    Q = np.floor(W * 255.0).astype(np.int32)
    rem = 255 - Q.sum(0)
    am = np.argmax(W * 255.0 - Q, 0)                                  # give the remainder to the biggest fraction
    for k in range(4):
        Q[k] += np.where(am == k, rem, 0)
    assert int(Q.sum(0).min()) == 255 and int(Q.sum(0).max()) == 255 and Q.min() >= 0
    names = ["w_grass.png", "w_rock.png", "w_snow.png", "w_sand.png"]
    for k, nm in enumerate(names):
        Image.fromarray(Q[k].astype(np.uint8)).save(os.path.join(OUT, nm))
    log("masks written")

    # ---- water polygons + dry-hole check
    sea_poly = [[float(L.ORIGIN), float(-L.ORIGIN)]]
    for xx in np.arange(L.ORIGIN, -L.ORIGIN + 0.1, 32.0):
        sea_poly.append([round(float(xx), 2), round(L.coast_y(float(xx)) - (0.0 if abs(xx) <= L.QUAY_X else 4.0), 2)])
    sea_poly.append([float(-L.ORIGIN), float(-L.ORIGIN)])
    water = [{"name": "Sea", "polygon_m": sea_poly, "z_m": L.WATER_Z, "depth_near_shore_m": 2.5,
              "depth_edge_m": round(L.WATER_Z - float(Hq[-1, :].mean()), 1)}] + river_polys
    wm = Image.new("L", (L.SIZE, L.SIZE), 0)
    dr = ImageDraw.Draw(wm)
    for wp in water:
        dr.polygon([((px - L.ORIGIN) / L.QUAD, (py - L.ORIGIN) / L.QUAD) for px, py in wp["polygon_m"]], fill=255)
    wmask = np.array(wm) > 0
    below = Hq < L.WATER_Z - 0.01
    dry_holes = int((below & ~wmask).sum())
    we = wmask.copy()                       # one cell inside the polygon edges (edges sit inside walls / under banks)
    for sh in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        we &= np.roll(wmask, sh, (0, 1))
    flooded_land = int((we & (Hq > L.WATER_Z + 0.5)).sum())

    # ---- checks
    i_of = lambda X_: int(round((X_ - L.ORIGIN) / L.QUAD))
    tower = Hq[i_of(L.bl_to_ue(0, 78)[1]):i_of(L.bl_to_ue(0, -12)[1]) + 1, i_of(-32):i_of(32) + 1]
    island = Hq[i_of(-2300):i_of(2300), i_of(-740):i_of(740)]
    mtn = Hq[:, : i_of(-2900)]
    # mountain base width: span in X (at the crest row band) where z > 100 m
    prof = (mtn > 100).mean(0)
    stats = {
        "z_min": float(Hq.min()), "z_max": float(Hq.max()),
        "tower_footprint_z": [float(tower.min()), float(tower.max())],
        "island_z": [float(island.min()), float(island.max())],
        "peaks_over_1000m_cells": int((Hq > 1000).sum()), "peak_max": float(mtn.max()),
        "mountain_base_cols_over_100m_frac>0.5_width_m": float((prof > 0.5).sum() * L.QUAD),
        "slope_deg_p50_p99": [float(np.percentile(slope, 50)), float(np.percentile(slope, 99))],
        "dry_cells_below_water_outside_polygons": dry_holes,
        "water_polygon_inner_cells_above_water+0.5": flooded_land,
        "mask_means": {nm: round(float(Q[k].mean() / 255), 4) for k, nm in enumerate(["grass", "rock", "snow", "sand"])},
        "canyon": canyon_report(Hq, x),
        "east": east_report(Hq, X, Y),
    }
    log("stats", json.dumps(stats))

    sx, sy, sz = L.bl_to_ue(*L.SPAWN_BL)
    tj = {
        "size": L.SIZE, "quad_m": L.QUAD, "heightmap": "heightmap_4065.png",
        "z_min_m": round(L.Z_MIN, 4), "z_max_m": round(L.Z_MAX, 4), "z_step_m": L.Z_STEP,
        "origin_m": [L.ORIGIN, L.ORIGIN],
        "ue_landscape_import": {"note": "UE landscape: z = (code - 32768) * scale_z / 128 cm + location_z. These values "
                                        "reproduce z_min/z_max exactly.", "scale_xy_cm": 400.0, "scale_z": 320.0,
                                "location_cm": [L.ORIGIN * 100, L.ORIGIN * 100, round((L.Z_MIN + 32768 * L.Z_STEP) * 100, 3)]},
        "water_level_m": L.WATER_Z,
        "layers": {"Grass": "w_grass.png", "Rock": "w_rock.png", "Snow": "w_snow.png", "Sand": "w_sand.png"},
        "city_offset_m": [0.0, L.CITY_OFFSET_Y, 0.0],
        "city_ground_z_m": L.CITY_GROUND_Z,
        "spawn": {"loc_m": [round(sx, 3), round(sy, 3), round(sz, 3)], "yaw_deg": L.SPAWN_YAW_UE,
                  "note": "launch tower roof (240 m), run lane X +-10, facing UE +Y = the film's run toward the roof edge "
                          "at UE Y -938; loc = feet on the roof surface"},
        "water": water,
        "zones": {"island_flat": {"x_abs_max": L.RIVER_X[0], "y": [L.ISLAND_Y[0], L.QUAY_Y]},
                  "far_shores_flat": {"x_abs": [L.RIVER_X[1], L.FAR_SHORE_X[1]], "y": [L.FAR_SHORE_Y[0], L.QUAY_Y]},
                  "quay_y": L.QUAY_Y, "mountains": "X < -2900 (crest ~X -5700), Y < 4000",
                  "canyon": "E-W through the range, centre Y = -1300 + 320 sin(X/700) + 120 sin(X/260 + 1), "
                            "floor ~110 m wide, 28 m at the mouth (X -2700) rising to ~176 m at the west edge",
                  "hills": "X > 2300 and Y < -3700",
                  "east": "m2_world: SE plain (Y > -300, X > 3200) with mesas/buttes " + json.dumps([m[:2] for m in MESAS]) +
                          "; sea-level Lake centre " + json.dumps(LAKE_C) + " drained south by River_Lake to the east coast; "
                          "NE ridge " + json.dumps([RIDGE_P0, RIDGE_P1]) + " crest ~850 m with a pass (~260 m) near "
                          "(5570, -5470)", "coast": "sea south (UE +Y); beaches east, cliffs west"},
        "stats": stats,
        "notes": "UE metres, X fwd, Y right, Z up. Row j = UE Y -8128 + 4 j, column i = UE X -8128 + 4 i. "
                 "Weight masks 8-bit, the four sum to 255 per texel. Built by Tools/world/make_terrain.py.",
    }
    with open(os.path.join(OUT, "terrain.json"), "w") as f:
        json.dump(tj, f, indent=1)
    log("terrain.json written")
    previews(Hq, Q, slope, water, X, Y)
    log("done")


def east_report(Hq, X, Y):
    """m2_world features: mesa tops / cliff heights, ridge crest and pass, lake area and depth."""
    out = {"mesas": []}
    for (cx, cy, a, b, rot, rise, seed) in MESAS:
        i = int(round((cx - L.ORIGIN) / L.QUAD)); j = int(round((cy - L.ORIGIN) / L.QUAD))
        r = int(round((max(a, b) + rise * 2.5) / L.QUAD))
        sub = Hq[j - r:j + r + 1, i - r:i + r + 1]
        out["mesas"].append({"c": [cx, cy], "top_z": round(float(Hq[j, i]), 1), "foot_z": round(float(np.percentile(sub, 5)), 1)})
    s, t = ridge_frame(X, Y)
    band = (np.abs(t) < 900) & (s > 0.1) & (s < 0.95)
    out["ridge_crest_max_z"] = round(float(Hq[band].max()), 1)
    zs = []
    for sv in np.linspace(0.3, 0.65, 36):
        m = band & (np.abs(s - sv) < 0.005)
        if m.any():
            zs.append((float(Hq[m].max()), float(sv)))
    pz, ps = min(zs)
    out["pass"] = {"s": round(ps, 3), "crest_z_at_pass": round(pz, 1),
                   "xy": [round(RIDGE_P0[0] + ps * (RIDGE_P1[0] - RIDGE_P0[0])), round(RIDGE_P0[1] + ps * (RIDGE_P1[1] - RIDGE_P0[1]))]}
    lake = ellipse_sd(X, Y, *LAKE_C, *LAKE_AB, LAKE_ROT, 501) < 0
    out["lake"] = {"area_km2": round(float(lake.sum()) * L.QUAD ** 2 / 1e6, 3), "deepest_z": round(float(Hq[lake].min()), 2)}
    return out


def canyon_report(Hq, x):
    out = []
    for X_ in (-3200.0, -4500.0, -5700.0, -7000.0):
        i = int(round((X_ - L.ORIGIN) / L.QUAD))
        col = Hq[:, i]
        yc = float(canyon_centre(np.array(X_)))
        j = int(round((yc - L.ORIGIN) / L.QUAD))
        lo = col[j - 60:j + 61]
        jmin = j - 60 + int(np.argmin(lo)); zf = float(col[jmin])
        # width at floor + 50 m and floor + 300 m
        def width(dz):
            a = jmin
            while a > 0 and col[a] < zf + dz: a -= 1
            b = jmin
            while b < len(col) - 1 and col[b] < zf + dz: b += 1
            return (b - a) * L.QUAD
        rim = float(max(col[max(0, j - 250):j - 30].max(), col[j + 30:j + 250].max()))
        out.append({"X": X_, "floor_z": round(zf, 1), "rim_z": round(rim, 1), "w_at_floor+50": width(50.0),
                    "w_at_floor+300": width(300.0)})
    return out


def previews(Hq, Q, slope, water, X, Y):
    f = 3                                                  # 4065 -> 1355 px
    h = Hq[::f, ::f]
    gy, gx = np.gradient(h, L.QUAD * f)
    az, alt = math.radians(315), math.radians(40)
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    lx, ly, lz = math.cos(alt) * math.sin(az), -math.cos(alt) * math.cos(az), math.sin(alt)
    shade = np.clip((nx * lx + ny * ly + nz * lz) / n, 0, 1)
    q = Q[:, ::f, ::f].astype(np.float32) / 255.0
    col = (q[0][..., None] * np.array([0.36, 0.55, 0.25]) + q[1][..., None] * np.array([0.50, 0.46, 0.42]) +
           q[2][..., None] * np.array([0.95, 0.95, 0.97]) + q[3][..., None] * np.array([0.86, 0.79, 0.58]))
    wet = h < L.WATER_Z
    col = np.where(wet[..., None], np.array([0.10, 0.28, 0.42]) * (0.6 + 0.4 * np.clip(1 + (h[..., None] + 1.5) / 40, 0, 1)), col)
    img = np.clip(col * (0.35 + 0.75 * shade[..., None]), 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(im)
    P = lambda X_, Y_: ((X_ - L.ORIGIN) / (L.QUAD * f), (Y_ - L.ORIGIN) / (L.QUAD * f))
    # city footprint: island, far shores, quay, landmarks, tower, spawn
    for (x0, x1, y0, y1, c) in [(-L.ISLAND_X, L.ISLAND_X, L.ISLAND_Y[0], L.QUAY_Y, (255, 210, 0)),
                                (L.FAR_SHORE_X[0], L.FAR_SHORE_X[1], L.FAR_SHORE_Y[0], L.QUAY_Y, (255, 140, 0)),
                                (-L.FAR_SHORE_X[1], -L.FAR_SHORE_X[0], L.FAR_SHORE_Y[0], L.QUAY_Y, (255, 140, 0))]:
        dr.rectangle([P(x0, y0), P(x1, y1)], outline=c, width=2)
    for (lx, ly, lr) in L.landmarks_ue():
        a, b = P(lx, ly); dr.ellipse([a - 4, b - 4, a + 4, b + 4], outline=(255, 0, 255), width=2)
    for wp in water:
        pts = [P(px, py) for px, py in wp["polygon_m"]]
        dr.line(pts + [pts[0]], fill=(0, 220, 255), width=1)
    sx, sy, _ = L.bl_to_ue(*L.SPAWN_BL)
    a, b = P(sx, sy); dr.ellipse([a - 5, b - 5, a + 5, b + 5], fill=(255, 0, 0))
    dr.line([a, b, a, b + 25], fill=(255, 0, 0), width=2)    # yaw 90 = +Y = down in the image
    # canyon centreline
    xs = np.arange(-8128, -2700, 64.0)
    dr.line([P(xx, float(canyon_centre(np.array(xx)))) for xx in xs], fill=(255, 60, 60), width=1)
    dr.text((8, 8), "UE top view: +X right, +Y down. yellow island, orange far shores, magenta landmarks, cyan water, "
                    "red dot spawn (arrow = facing), red line canyon", fill=(255, 255, 255))
    im.save(os.path.join(PREV, "hillshade_city.png"))
    # masks 2x2 at 800 px
    g = Image.new("RGB", (1600, 1600))
    for k, nm in enumerate(["grass", "rock", "snow", "sand"]):
        m = Image.fromarray(Q[k].astype(np.uint8), "L").resize((800, 800), Image.BILINEAR).convert("RGB")
        ImageDraw.Draw(m).text((8, 8), nm, fill=(255, 0, 0))
        g.paste(m, ((k % 2) * 800, (k // 2) * 800))
    g.save(os.path.join(PREV, "masks.png"))
    # height colour ramp
    hn = np.clip((h - L.Z_MIN) / (1500 - L.Z_MIN), 0, 1)
    ramp = Image.fromarray((np.stack([hn, hn ** 0.7, hn ** 1.5], -1) * 255 * (0.4 + 0.6 * shade[..., None])).astype(np.uint8), "RGB")
    ramp.save(os.path.join(PREV, "height.png"))
    # close-up of the city edge (island + rivers) at full res: 1600 px = 6.4 km
    c0 = int((-3200 - L.ORIGIN) / L.QUAD); r0 = int((-4400 - L.ORIGIN) / L.QUAD)
    sub = Hq[r0:r0 + 1600, c0:c0 + 1600]
    gy, gx = np.gradient(sub, L.QUAD)
    n = np.sqrt(gx * gx + gy * gy + 1)
    sh = np.clip((-gx * lx - gy * ly + lz) / n, 0, 1)
    wet = sub < L.WATER_Z
    rgb = np.where(wet[..., None], np.array([30, 80, 120]), (np.stack([sh] * 3, -1) * 230))
    Image.fromarray(rgb.astype(np.uint8), "RGB").save(os.path.join(PREV, "city_north_detail.png"))
    # mountains + canyon at full res: X -8128..-1728, Y -4500..1900 (1600 px = 6.4 km)
    c0 = 0; r0 = int((-4500 - L.ORIGIN) / L.QUAD)
    sub = Hq[r0:r0 + 1600, c0:c0 + 1600]
    gy, gx = np.gradient(sub, L.QUAD)
    n = np.sqrt(gx * gx + gy * gy + 1)
    sh = np.clip((-gx * lx - gy * ly + lz) / n, 0, 1)
    qq = Q[:, r0:r0 + 1600, c0:c0 + 1600].astype(np.float32) / 255.0
    cc = (qq[0][..., None] * np.array([0.36, 0.55, 0.25]) + qq[1][..., None] * np.array([0.50, 0.46, 0.42]) +
          qq[2][..., None] * np.array([0.95, 0.95, 0.97]) + qq[3][..., None] * np.array([0.86, 0.79, 0.58]))
    rgb = np.clip(cc * (0.3 + 0.8 * sh[..., None]), 0, 1) * 255
    Image.fromarray(rgb.astype(np.uint8), "RGB").save(os.path.join(PREV, "mountains_canyon_detail.png"))


if __name__ == "__main__":
    main()
