#!/usr/bin/env python3
"""Lambo finish (transforms role): contact sheets of a rendered transform run (frames from run_game.sh -rjshots, labelled from the CSV).

  tf_sheets.py window <shots_dir> <csv> <out.jpg> <t0> <t1> [--cols 8] [--every 0] [--tile 200]
      every captured frame in [t0, t1] (or one per --every s), labelled t / mode / clip / clip_t / stages / StageFade
  tf_sheets.py swaps <shots_dir> <csv> <out.jpg> [--t0 0] [--t1 1e9] [--cols 4] [--tile 400]
      for every stage hand-over (rows showing two stages) the frame before, the overlap frames and the frame after (SPEC_LAMBO 4.4
      'solid overlap (31): 3 frames around each swap'); tiles labelled with both stages' StageFade

Frames are PNGs named <prefix>_<t>.png (ARJGameMode::Shot); the sheet is <= 1600 px wide (JPEG)."""
import csv, glob, os, re, sys
from PIL import Image, ImageDraw

MODES = {0: 'Robot', 1: 'Dash', 2: 'Fold', 5: 'Unfold', 6: 'Fall', 7: 'Land', 8: 'Crash', 10: 'Drive'}
BITS = {1: '43', 8: '34', 16: '32'}
FADE = {1: 'car_fade43', 8: 'car_fade34', 16: 'car_fade32'}


def arg(name, default, cast=str):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def frames(d):
    out = []
    for f in glob.glob(os.path.join(d, '*.png')):
        m = re.search(r'_(\d+\.\d+)\.png$', f)
        if m: out.append((float(m.group(1)), f))
    return sorted(out)


def row_at(rows, t):
    best = None
    for r in rows:
        if float(r['t']) <= t + 1e-4: best = r
        else: break
    return best


def label(r):
    if r is None: return ''
    m = int(float(r['mode'])); st = int(float(r['stages']))
    stg = '+'.join(BITS[b] for b in (1, 8, 16) if st & b)
    fd = ' '.join(f"{BITS[b]}:{float(r[FADE[b]]):.2f}" for b in (1, 8, 16) if st & b and FADE[b] in r)
    return f"t {float(r['t']):.3f} {MODES.get(m, m)} {r['clip'][:14]} {float(r['clip_t']):.3f}\nst {stg}  fade {fd}"


def sheet(items, out, cols, tile):
    if not items: print('no frames'); return 1
    th = int(tile * 9 / 16)
    rows_n = (len(items) + cols - 1) // cols
    img = Image.new('RGB', (tile * cols, (th + 26) * rows_n), (20, 20, 20))
    dr = ImageDraw.Draw(img)
    for k, (f, lab) in enumerate(items):
        x, y = (k % cols) * tile, (k // cols) * (th + 26)
        try:
            im = Image.open(f).convert('RGB').resize((tile, th))
            img.paste(im, (x, y + 26))
        except Exception as e:
            dr.text((x + 4, y + 40), str(e)[:40], fill=(255, 80, 80))
        dr.text((x + 3, y + 1), lab, fill=(255, 255, 140))
    img.save(out, quality=85)
    print(f'{out}: {len(items)} tiles')
    return 0


def main():
    mode, d, cpath, out = sys.argv[1:5]
    rows = list(csv.DictReader(open(cpath)))
    fr = frames(d)
    if mode == 'window':
        t0, t1 = float(sys.argv[5]), float(sys.argv[6])
        every = arg('--every', 0.0, float)
        items, nxt = [], -1e9
        for t, f in fr:
            if t0 <= t <= t1 and t >= nxt:
                items.append((f, label(row_at(rows, t)))); nxt = t + every if every > 0 else -1e9
        return sheet(items[:arg('--max', 64, int)], out, arg('--cols', 8, int), arg('--tile', 200, int))
    # swaps: frames whose row shows two stages, with the frame before and after each run of them
    t0, t1 = arg('--t0', 0.0, float), arg('--t1', 1e9, float)
    ft = [t for t, _ in fr]
    items = []
    k = 0
    while k < len(fr):
        t, f = fr[k]
        r = row_at(rows, t)
        two = r is not None and bin(int(float(r['stages']))).count('1') >= 2 and int(float(r['mode'])) in (2, 5, 8, 10) and t0 <= t <= t1
        if two:
            j = k
            while j < len(fr) and (lambda q: q is not None and bin(int(float(q['stages']))).count('1') >= 2)(row_at(rows, fr[j][0])): j += 1
            for m in range(max(k - 1, 0), min(j + 1, len(fr))):
                items.append((fr[m][1], label(row_at(rows, fr[m][0]))))
            k = j + 1
        else:
            k += 1
    return sheet(items[:arg('--max', 24, int)], out, arg('--cols', 4, int), arg('--tile', 400, int))


if __name__ == '__main__':
    sys.exit(main())
