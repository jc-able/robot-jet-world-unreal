#!/usr/bin/env python3
"""Procedural source textures for the Robot Jet World effects (numpy + PIL, deterministic, owned).
Writes Tools/fx/textures/*.png; build_fx.py imports them to /Game/RobotJet/FX/Textures.

  T_FX_Puff   512 x 512, a 2 x 2 sheet of soft cloudy dust puffs (alpha = density, rgb = soft top light)
  T_FX_Crack  1024 x 1024, ground crack decal: 6 jagged fissures + crushed centre + scuffed halo
              (R = fissure darkness, G = halo / scuff, B = crushed centre, A = coverage)
  T_FX_Chip   128 x 128, a hard-edged irregular chip / droplet silhouette (alpha)
  T_FX_Scorch 512 x 512 (P44), blaster scorch decal: R = soot density (lumpy disc + radial burn streaks),
              G = hot core, A = R
"""
import math
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'textures')


def value_noise(n, cells, rng):
    """tileable smooth value noise n x n with `cells` lattice cells"""
    g = rng.random((cells, cells))
    x = np.linspace(0, cells, n, endpoint=False)
    i0 = np.floor(x).astype(int)
    f = x - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % cells
    a = g[np.ix_(i0, i0)]
    b = g[np.ix_(i0, i1)]
    c = g[np.ix_(i1, i0)]
    d = g[np.ix_(i1, i1)]
    fy = f[:, None]
    fx = f[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(n, rng, octaves=5, base=4):
    out = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * value_noise(n, base * 2 ** o, rng)
        tot += amp
        amp *= 0.5
    return out / tot


def puff_sheet():
    n = 256
    rng = np.random.default_rng(7)
    sheet = np.zeros((2 * n, 2 * n, 4), np.float32)
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    for k in range(4):
        nz = fbm(n, rng, 5, 3)
        nz2 = fbm(n, rng, 4, 6)
        # a lumpy boundary: radius modulated by noise
        ang = np.arctan2(yy, xx)
        lump = 0.92 + 0.05 * np.sin(ang * (2 + k % 2) + k) + 0.22 * (nz2 - 0.5)
        r = np.sqrt(xx ** 2 + yy ** 2) / lump
        body = np.clip(1 - r, 0, 1) ** 0.9
        dens = np.clip(body * (0.7 + 1.1 * (nz - 0.4)), 0, 1)
        dens = np.clip(dens * 1.6, 0, 1)
        # soft light from above (-y is up in the image): lighter top, darker underside
        light = np.clip(0.72 - 0.28 * yy + 0.25 * (nz - 0.5), 0.35, 1.0)
        tile = np.dstack([light, light * 0.99, light * 0.97, dens])
        oy, ox = (k // 2) * n, (k % 2) * n
        sheet[oy:oy + n, ox:ox + n] = tile
    Image.fromarray((sheet * 255).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'T_FX_Puff.png'))


def draw_line(img, p0, p1, w, val):
    """max-blend a soft line of half width w (pixels) into img"""
    n = img.shape[0]
    x0, y0 = p0
    x1, y1 = p1
    xmin, xmax = int(max(0, min(x0, x1) - w - 2)), int(min(n - 1, max(x0, x1) + w + 2))
    ymin, ymax = int(max(0, min(y0, y1) - w - 2)), int(min(n - 1, max(y0, y1) + w + 2))
    if xmax <= xmin or ymax <= ymin:
        return
    yy, xx = np.mgrid[ymin:ymax + 1, xmin:xmax + 1]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy + 1e-9
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
    d = np.sqrt((xx - (x0 + t * dx)) ** 2 + (yy - (y0 + t * dy)) ** 2)
    v = np.clip(1 - d / max(w, 0.5), 0, 1) * val
    img[ymin:ymax + 1, xmin:xmax + 1] = np.maximum(img[ymin:ymax + 1, xmin:xmax + 1], v)


def crack():
    n = 1024
    rng = np.random.default_rng(11)
    c = n / 2
    fis = np.zeros((n, n), np.float32)

    def branch(x, y, ang, length, w, depth):
        seg = 14
        for _ in range(int(length / seg)):
            radial = math.atan2(y - c, x - c)
            ang += rng.normal(0, 0.16) + 0.25 * math.atan2(math.sin(radial - ang), math.cos(radial - ang))
            nx, ny = x + math.cos(ang) * seg, y + math.sin(ang) * seg
            draw_line(fis, (x, y), (nx, ny), w, 1.0)
            if depth < 2 and rng.random() < 0.07:
                branch(nx, ny, ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1), length * rng.uniform(0.25, 0.45), w * 0.6, depth + 1)
            x, y = nx, ny
            w = max(0.8, w * 0.985)
            if math.hypot(x - c, y - c) > n * 0.48:
                break

    base = rng.uniform(0, 2 * math.pi)
    for i in range(6):
        a = base + i * 2 * math.pi / 6 + rng.normal(0, 0.25)
        r0 = n * 0.09
        branch(c + math.cos(a) * r0, c + math.sin(a) * r0, a, n * rng.uniform(0.30, 0.42), 5.5, 0)
    # concentric breaks near the centre
    for ring in (0.10, 0.16):
        a0 = rng.uniform(0, 2 * math.pi)
        pts = []
        for k in range(40):
            a = a0 + k * 2 * math.pi / 39
            rr = n * ring * (1 + rng.normal(0, 0.06))
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        for k in range(len(pts) - 1):
            if rng.random() < 0.75:
                draw_line(fis, pts[k], pts[k + 1], 2.5, 0.85)
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (n / 2)
    nz = fbm(n, rng, 6, 8)
    centre = np.clip((0.13 - r) / 0.05, 0, 1) * (0.6 + 0.4 * nz)
    halo = np.clip(1 - r / 0.75, 0, 1) ** 1.5 * (0.35 + 0.65 * nz) * 0.6
    edge = np.clip((0.98 - r) / 0.2, 0, 1)
    fis = fis * edge
    a = np.clip(np.maximum.reduce([fis, centre, halo * 0.8]), 0, 1)
    img = np.dstack([fis, halo, centre, a])
    Image.fromarray((img * 255).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'T_FX_Crack.png'))


def chip():
    n = 128
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    ang = np.arctan2(yy, xx)
    k = rng.integers(5, 8)
    pts = np.sort(rng.uniform(0, 2 * np.pi, k))
    rad = rng.uniform(0.55, 0.92, k)
    # polygon radius as a function of angle (piecewise linear between random corners)
    ra = np.interp(ang, np.concatenate([pts - 2 * np.pi, pts, pts + 2 * np.pi]), np.concatenate([rad, rad, rad]))
    r = np.sqrt(xx ** 2 + yy ** 2)
    a = np.clip((ra - r) * 30, 0, 1)
    img = np.dstack([np.ones_like(a), np.ones_like(a), np.ones_like(a), a])
    Image.fromarray((img * 255).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'T_FX_Chip.png'))


def scorch():
    n = 512
    rng = np.random.default_rng(23)
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    r = np.sqrt(xx ** 2 + yy ** 2)
    ang = np.arctan2(yy, xx)
    nz = fbm(n, rng, 6, 6)
    nz2 = fbm(n, rng, 4, 12)
    # radial burn streaks: random spikes over the angle (48 bins, squared: a few long ones)
    bins = 48
    sv = rng.random(bins) ** 3
    a = (ang + np.pi) / (2 * np.pi) * bins
    i0 = np.floor(a).astype(int) % bins
    fr = a - np.floor(a)
    fr = fr * fr * (3 - 2 * fr)
    streak = sv[i0] * (1 - fr) + sv[(i0 + 1) % bins] * fr
    lump = 0.50 + 0.22 * (nz - 0.5) + 0.42 * streak
    soot = np.clip(1 - r / lump, 0, 1) ** 0.8 * (0.55 + 0.6 * nz2)
    centre = np.clip(1 - r / 0.24, 0, 1) ** 1.4
    soot = np.clip(np.maximum(soot, centre * 0.95), 0, 1) * np.clip((0.98 - r) / 0.12, 0, 1)
    core = np.clip(1 - r / 0.16, 0, 1) ** 1.2 * (0.6 + 0.4 * nz)
    img = np.dstack([soot, core, np.zeros_like(soot), soot])
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'T_FX_Scorch.png'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    puff_sheet()
    crack()
    chip()
    scorch()
    print('wrote', sorted(os.listdir(OUT)))
