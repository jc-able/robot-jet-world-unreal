#!/usr/bin/env python3
"""Side-by-side look sheet (m3_capture): film (v5.3 follow-cam review) vs game take at matching moments.
Usage: look_sheet.py <film.mp4> <game_frames_dir> <out.png> "film_t:game_t:label" ...
Tiles: film | game pairs, 2 pairs per row, 400x225 each (sheet 1600 px wide). Each tile is labelled with its time and
its mean sRGB; game frames are the nearest PNG (<scenario>_TTTT.TT.png)."""
import glob, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageStat

film, gdir, out = sys.argv[1], sys.argv[2], sys.argv[3]
pairs = [p.split(':', 2) for p in sys.argv[4:]]
shots = []
for f in glob.glob(os.path.join(gdir, '*.png')):
    m = re.search(r'_(\d+\.\d+)\.png$', f)
    if m: shots.append((float(m.group(1)), f))
TW, TH, LH = 400, 225, 16
rows = (len(pairs) + 1) // 2
sheet = Image.new('RGB', (TW * 4, (TH + LH) * rows), (18, 18, 18))
d = ImageDraw.Draw(sheet)
tmp = tempfile.mkdtemp()
for k, (ft, gt, lab) in enumerate(pairs):
    ft, gt = float(ft), float(gt)
    fp = os.path.join(tmp, f'f{k}.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{ft:.3f}', '-i', film, '-frames:v', '1', fp], check=True)
    gtt, gp = min(shots, key=lambda s: abs(s[0] - gt))
    x0, y0 = (k % 2) * TW * 2, (k // 2) * (TH + LH)
    for j, (p, tag) in enumerate([(fp, f'FILM t={ft:.2f}'), (gp, f'GAME t={gtt:.2f}')]):
        im = Image.open(p).convert('RGB').resize((TW, TH), Image.LANCZOS)  # both sources are 16:9
        mean = [round(v) for v in ImageStat.Stat(im).mean]
        sheet.paste(im, (x0 + j * TW, y0 + LH))
        d.text((x0 + j * TW + 3, y0 + 2), f'{lab}  {tag}  mean {tuple(mean)}', fill=(255, 230, 0) if j == 0 else (120, 220, 255))
sheet.save(out)
print(out, sheet.size)
