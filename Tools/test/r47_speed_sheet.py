#!/usr/bin/env python3
"""P47-repair: "does the crash fall look different at different speeds" sheet. Rows = the crash cases of one render run (each
starts at an events token p47i=), columns = fixed times after the hit; each tile labelled with the case speed, the time after the
hit, the horizontal / vertical speed and the phase. <= 1600 px wide.
Usage: r47_speed_sheet.py <shots_dir> <run.csv> <out.png> [--offs 0.3,0.6,1,1.5,2.5,3.5,4.5] [--title text]"""
import csv, glob, math, os, re, sys
from PIL import Image, ImageDraw


def main():
    d, cs, out = sys.argv[1], sys.argv[2], sys.argv[3]
    offs = [float(x) for x in (sys.argv[sys.argv.index('--offs') + 1] if '--offs' in sys.argv else '0.3,0.6,1,1.5,2.5,3.5,4.5').split(',')]
    title = sys.argv[sys.argv.index('--title') + 1] if '--title' in sys.argv else os.path.basename(cs)
    rows = list(csv.DictReader(open(cs)))
    hits = []
    for r in rows:
        for t in r['events'].split():
            if t.startswith('p47i='):
                v = [float(x) for x in t[5:].split(';')]
                hits.append((float(r['t']), math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) / 100.0))
    shots = []
    for f in glob.glob(os.path.join(d, '*.png')):
        m = re.search(r'_(\d+\.\d+)\.png$', f)
        if m: shots.append((float(m.group(1)), f))
    shots.sort()
    if not hits or not shots:
        print('no hits / shots'); return 1
    cols = len(offs); tw = 1600 // cols; th = int(tw * 9 / 16); hh = 22
    sheet = Image.new('RGB', (tw * cols, hh + (th + 14) * len(hits)), (18, 18, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 4), title, fill=(255, 230, 120))
    for i, (th0, sp) in enumerate(hits):
        for j, o in enumerate(offs):
            t = th0 + o
            f = min(shots, key=lambda s: abs(s[0] - t))
            if abs(f[0] - t) > 0.11: continue
            im = Image.open(f[1]).convert('RGB').resize((tw, th))
            y = hh + i * (th + 14)
            sheet.paste(im, (j * tw, y + 14))
            r = min(rows, key=lambda r: abs(float(r['t']) - f[0]))
            vh = float(r.get('speed_h') or 0) / 100.0; vz = float(r.get('vz') or 0) / 100.0
            dr.text((j * tw + 4, y), f"{sp:.0f} m/s +{o:.1f}s vh {vh:.1f} vz {vz:.0f} cp{r.get('crash_phase', '')}", fill=(230, 230, 230))
    sheet.save(out)
    print(out, sheet.size)


if __name__ == '__main__':
    sys.exit(main())
