#!/usr/bin/env python3
"""Contact sheet of render-run screenshots (<= 1600 px wide), each tile labelled with its time and, from the CSV, the mode,
the camera-to-velocity yaw angle and the visible lean.
Usage: contact_sheet.py <shots_dir> <out.png> [--csv log.csv] [--t0 s] [--t1 s] [--every s] [--cols n] [--prefix name]"""
import csv, glob, math, os, re, sys
from PIL import Image, ImageDraw

def arg(name, default=None, cast=str):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

def main():
    d, out = sys.argv[1], sys.argv[2]
    t0, t1, every, cols = arg('--t0', 0.0, float), arg('--t1', 1e9, float), arg('--every', 0.0, float), arg('--cols', 5, int)
    prefix = arg('--prefix', '')
    rows = list(csv.DictReader(open(arg('--csv')))) if arg('--csv') else []
    files = []
    for f in sorted(glob.glob(os.path.join(d, f'{prefix}*.png'))):
        m = re.search(r'_(\d+\.\d+)\.png$', f)
        if m and t0 <= float(m.group(1)) <= t1: files.append((float(m.group(1)), f))
    if every > 0:
        keep, nxt = [], -1e9
        for t, f in files:
            if t >= nxt: keep.append((t, f)); nxt = t + every
        files = keep
    files = files[:cols * 6]
    if not files: print('no shots'); return 1
    tw = 1600 // cols; th = int(tw * 9 / 16)
    sheet = Image.new('RGB', (tw * cols, th * ((len(files) + cols - 1) // cols)), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for k, (t, f) in enumerate(files):
        im = Image.open(f).convert('RGB').resize((tw, th))
        x, y = (k % cols) * tw, (k // cols) * th
        sheet.paste(im, (x, y))
        lab = f't={t:.2f}'
        if rows:
            r = min(rows, key=lambda r: abs(float(r['t']) - t))
            if 'cam_yaw' in r:
                a = (float(r['cam_yaw']) - float(r['vel_yaw']) + 180) % 360 - 180
                lab += f" m{r['mode']} in({float(r['in_mx']):+.0f},{float(r['in_my']):+.0f}) cam-vel {a:+.0f} lean {float(r['lean_vis']):+.0f}"
        dr.rectangle([x, y, x + tw, y + 14], fill=(0, 0, 0))
        dr.text((x + 3, y + 1), lab, fill=(255, 255, 0))
    sheet.save(out)
    print(out, sheet.size)

if __name__ == '__main__':
    sys.exit(main())
