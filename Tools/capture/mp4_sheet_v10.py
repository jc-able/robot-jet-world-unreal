#!/usr/bin/env python3
"""v10 check: one labelled tile per 1/n of each take video, several takes stacked (<= 1600 px wide).
Usage: mp4_sheet_v10.py <out.png> <n_per_take> <take.mp4> [...]"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

out, n, vids = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
cols, tw, th = 8, 200, 113
rows_img = []
for v in vids:
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v]))
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            t = (i + 0.5) * dur / n
            p = os.path.join(td, f'{i}.png')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', v, '-frames:v', '1', '-vf', f'scale={tw}:{th}', p], check=True)
            im = Image.open(p).convert('RGB')
            ImageDraw.Draw(im).text((3, 2), f'{os.path.basename(v)[4:9]} {t:.1f}', fill='yellow')
            tiles.append(im)
    r = (n + cols - 1) // cols
    sheet = Image.new('RGB', (cols * tw, r * th))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    rows_img.append(sheet)
o = Image.new('RGB', (cols * tw, sum(s.height for s in rows_img)))
y = 0
for s in rows_img:
    o.paste(s, (0, y))
    y += s.height
o.save(out)
print(out, o.size)
