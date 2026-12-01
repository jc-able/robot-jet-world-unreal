#!/usr/bin/env python3
"""check_v11: labelled frame sheet (<= 1600 px wide) from a 1920x1080 render-run frame folder.
Usage: sheet_v11.py <frames_dir> <csv> <out.png> <t0> <t1> <every> [--cols N] [--crop x0,y0,x1,y1] [--ref t_ref] [--title text]
Each tile: game t (and t - t_ref), mode / clip / crash_phase, speed, from the nearest CSV row. --crop cuts the same box from every
frame (1920x1080 pixels) so motion between tiles is real motion on screen."""
import argparse, bisect, csv, glob, os, re
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('d'); ap.add_argument('csv'); ap.add_argument('out')
ap.add_argument('t0', type=float); ap.add_argument('t1', type=float); ap.add_argument('every', type=float)
ap.add_argument('--cols', type=int, default=6); ap.add_argument('--crop', default=None)
ap.add_argument('--ref', type=float, default=None); ap.add_argument('--title', default='')
a = ap.parse_args()
fs = sorted((float(re.search(r'_(\d+\.\d+)\.png$', f).group(1)), f) for f in glob.glob(os.path.join(a.d, '*.png'))
            if re.search(r'_(\d+\.\d+)\.png$', f))
fs = [x for x in fs if a.t0 - 1e-6 <= x[0] <= a.t1 + 1e-6]
keep, nxt = [], -1e9
for t, f in fs:
    if t >= nxt - 1e-6: keep.append((t, f)); nxt = t + a.every
keep = keep[:a.cols * 8]
rows = list(csv.DictReader(open(a.csv)))
ts = [float(r['t']) for r in rows]
def row(t):
    i = bisect.bisect_left(ts, t); i = min(max(i, 0), len(rows) - 1)
    if i > 0 and abs(ts[i - 1] - t) < abs(ts[i] - t): i -= 1
    return rows[i]
crop = tuple(int(v) for v in a.crop.split(',')) if a.crop else (0, 0, 1920, 1080)
cw, ch = crop[2] - crop[0], crop[3] - crop[1]
W = min(1600, a.cols * 400) // a.cols; H = int(W * ch / cw)
rows_n = (len(keep) + a.cols - 1) // a.cols
top = 22 if a.title else 0
S = Image.new('RGB', (W * a.cols, H * rows_n + top), (20, 20, 20))
d = ImageDraw.Draw(S)
if a.title: d.text((6, 4), a.title, fill=(255, 255, 0))
for k, (t, f) in enumerate(keep):
    im = Image.open(f).convert('RGB').crop(crop).resize((W, H), Image.LANCZOS)
    x, y = (k % a.cols) * W, (k // a.cols) * H + top
    S.paste(im, (x, y))
    r = row(t)
    lab = f"t{t:.2f}" + (f" ({t - a.ref:+.2f})" if a.ref is not None else '') + f" cp{r.get('crash_phase', '')} {r.get('clip', '')[:14]}"
    lab2 = f"v{float(r.get('speed') or 0):.0f} vz{float(r.get('vz') or 0):.0f} agl{float(r.get('agl') or 0):.0f}"
    d.rectangle((x, y, x + W, y + 24), fill=(0, 0, 0))
    d.text((x + 3, y + 1), lab, fill=(255, 255, 255)); d.text((x + 3, y + 12), lab2, fill=(180, 220, 255))
S.save(a.out)
print(a.out, S.size, len(keep), 'tiles')
