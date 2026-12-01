#!/usr/bin/env python3
"""p44_capture contact sheet: sheet_v7.py <frames_dir> <csv> <out.png> <t0> <t1> [cols=4] [n=12] [crop x0,y0,x1,y1]
Tiles labelled with game t, mode, clip, crash_phase, roll_type, hp, speed; <= 1600 px wide."""
import csv, glob, os, re, sys
from PIL import Image, ImageDraw
d, c, out, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
cols = int(sys.argv[6]) if len(sys.argv) > 6 else 4; n = int(sys.argv[7]) if len(sys.argv) > 7 else 12
crop = tuple(int(v) for v in sys.argv[8].split(',')) if len(sys.argv) > 8 else None
fs = sorted((float(re.search(r'_(\d+\.\d+)\.png$', f).group(1)), f) for f in glob.glob(os.path.join(d, '*.png')))
fs = [x for x in fs if t0 <= x[0] <= t1]
pick = [fs[round(i * (len(fs) - 1) / max(n - 1, 1))] for i in range(n)] if len(fs) >= n else fs
rows = list(csv.DictReader(open(c)))
def row(t): return min(rows, key=lambda r: abs(float(r['t']) - t))
W = 1600 // cols; im0 = Image.open(pick[0][1]); cw, ch = (crop[2] - crop[0], crop[3] - crop[1]) if crop else im0.size
H = int(W * ch / cw); R = (len(pick) + cols - 1) // cols
S = Image.new('RGB', (W * cols, H * R), (20, 20, 20)); D = ImageDraw.Draw(S)
for k, (t, f) in enumerate(pick):
    im = Image.open(f).convert('RGB'); im = im.crop(crop) if crop else im
    x, y = (k % cols) * W, (k // cols) * H; S.paste(im.resize((W, H)), (x, y)); r = row(t)
    lab = f"t={t:.2f} m{r['mode']} {r['clip'][:14]} cp{r.get('crash_phase','')} rt{r.get('roll_type','')} hp{r.get('hp','')} v{float(r['speed'])/100:.0f}"
    D.rectangle((x, y, x + W, y + 13), fill=(0, 0, 0)); D.text((x + 2, y + 1), lab, fill=(255, 255, 80))
S.save(out); print(out, S.size)
