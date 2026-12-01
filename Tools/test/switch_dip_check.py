#!/usr/bin/env python3
"""Lambo finish (world role): the render half of rule 41 (SPEC_LAMBO 3.9 / 4.4) on a rendered car_switch run. Every frame of each dip
is captured by ARJGameMode (shots dip<NN>_f<frame>_<t>.png); the CSV row carrying char_swap is the swap frame.
  - the swap frame is >= 95 % dark: >= 95 % of its pixels have luma <= 12 (of 255) and its mean luma <= 5 % of the brightest dip frame's
  - no frame brighter than the swap frame shows both robots: by the CSV (other_vis 0 outside the warm-up) and by eye on the strip
  - the first switch's frame cost: real_ms of the row after the first swap <= 33 ms (the rendered run's real time)
Writes <out>/dip_strip_<n>.jpg (the frames of each dip side by side, labelled with frame / luma / dark share) for the eye check.
Usage: switch_dip_check.py <frames dir> <csv> <out dir>   (exit 0 pass, 1 fail, 2 no dip frames)"""
import csv
import glob
import os
import re
import sys
from PIL import Image, ImageDraw


def luma_stats(path):
    im = Image.open(path).convert('L')
    im.thumbnail((640, 360))
    px = list(im.getdata())
    n = len(px)
    return sum(px) / n, sum(1 for p in px if p <= 12) / n


def main():
    d, csvp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    rows = list(csv.DictReader(open(csvp)))
    swaps = {}   # frame -> row
    for r in rows:
        if any(t.startswith('char_swap:') for t in r['events'].split()):
            swaps[int(r['frame'])] = r
    shots = {}
    for f in glob.glob(os.path.join(d, 'dip*_f*.png')):
        m = re.search(r'dip(\d+)_f(\d+)_', os.path.basename(f))
        if m:
            shots.setdefault(int(m.group(1)), []).append((int(m.group(2)), f))
    if not shots:
        print('no dip frames'); return 2
    ok = True
    for n, lst in sorted(shots.items()):
        lst.sort()
        stats = [(fr, f, *luma_stats(f)) for fr, f in lst]
        sw = [s for s in stats if s[0] in swaps]
        bright = max(s[2] for s in stats)
        if not sw:
            print(f'dip {n}: frames {[s[0] for s in stats]}: no swap frame among them (an aborted / denied switch?)')
            continue
        fr, f, mean, dark = sw[0]
        good = dark >= 0.95 and mean <= 0.05 * max(bright, 1.0)
        ok &= good
        print(f'dip {n}: swap frame {fr}: mean luma {mean:.1f}, dark share {100 * dark:.1f} % (>= 95), brightest dip frame mean {bright:.1f} -> {"PASS" if good else "FAIL"}; '
              + ', '.join(f'f{s[0]} {s[2]:.0f}/{100 * s[3]:.0f}%' for s in stats))
        tiles = [Image.open(s[1]).convert('RGB') for s in stats]
        w, h = 320, 180
        sheet = Image.new('RGB', (w * len(tiles), h + 18), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for k, (t, s) in enumerate(zip(tiles, stats)):
            t.thumbnail((w, h)); sheet.paste(t, (k * w, 18))
            dr.text((k * w + 4, 2), f'f{s[0]}{" SWAP" if s[0] in swaps else ""} L{s[2]:.0f} {100 * s[3]:.0f}%', fill=(255, 255, 0))
        sheet.thumbnail((1600, 400))
        sheet.save(os.path.join(out, f'dip_strip_{n:02d}.jpg'), quality=85)
    vis = [r['t'] for r in rows if r.get('warm') == '0' and r.get('other_vis') == '1']
    if vis:
        ok = False
    print(f'rows with both robots visible outside the warm-up: {len(vis)}')
    first = min(swaps) if swaps else None
    if first is not None:
        nxt = next((r for r in rows if int(r['frame']) == first + 1), None)
        ms = float(nxt['real_ms']) if nxt else float('nan')
        print(f'first switch frame cost {ms:.1f} ms (<= 33)')
        ok &= ms <= 33.0
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
