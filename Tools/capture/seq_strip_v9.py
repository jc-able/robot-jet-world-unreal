#!/usr/bin/env python3
"""v9: consecutive-frame strip (every rendered frame, 30 fps) of the robot cropped by its colour mask, labelled with t, clip, speed.
Usage: seq_strip_v9.py <frames_dir> <csv> <out.png> <t0> <t1> [cols=8] [legs]   (legs = lower 60 % of the robot only)"""
import csv, glob, os, re, sys
import numpy as np
from PIL import Image, ImageDraw
d, c, out, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
cols = int(sys.argv[6]) if len(sys.argv) > 6 else 8; legs = len(sys.argv) > 7 and sys.argv[7] == 'legs'
fs = sorted((float(re.search(r'_(\d+\.\d+)\.png$', f).group(1)), f) for f in glob.glob(os.path.join(d, '*.png')))
fs = [x for x in fs if t0 <= x[0] <= t1][:48]
rows = list(csv.DictReader(open(c)))
def row(t): return min(rows, key=lambda r: abs(float(r['t']) - t))
# one crop box for the whole strip (union of the robot boxes) so motion between tiles is real motion on screen
bx = []
for t, f in fs:
    a = np.asarray(Image.open(f).convert('RGB').reduce(2)).astype(np.int16)
    m = (a[..., 2] - a[..., 0] > 12) & (a[..., 2] > 35); m[:54] = False
    ys, xs = np.nonzero(m)
    if len(ys) > 400: bx.append((np.percentile(xs, 1) * 2, np.percentile(ys, 1) * 2, np.percentile(xs, 99) * 2, np.percentile(ys, 99) * 2))
x0 = min(b[0] for b in bx) - 30; y0 = min(b[1] for b in bx) - 20; x1 = max(b[2] for b in bx) + 30; y1 = max(b[3] for b in bx) + 30
if legs: y0 = y0 + 0.4 * (y1 - y0)
W = 1600 // cols; H = int(W * (y1 - y0) / (x1 - x0)); R = (len(fs) + cols - 1) // cols
S = Image.new('RGB', (W * cols, (H + 14) * R), (20, 20, 20)); D = ImageDraw.Draw(S)
for k, (t, f) in enumerate(fs):
    im = Image.open(f).convert('RGB').crop((int(x0), int(y0), int(x1), int(y1))).resize((W, H))
    x, y = (k % cols) * W, (k // cols) * (H + 14); S.paste(im, (x, y + 14)); r = row(t)
    D.text((x + 2, y + 1), f"{t:.2f} {r['clip'][2:8]} v{float(r['speed_h'])/100:.1f}", fill=(255, 255, 80))
S.save(out); print(out, S.size)
